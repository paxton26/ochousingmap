#!/usr/bin/env python3
"""
Orange County Affordable Housing Need Map Generator

Generates a fullscreen interactive map with:
- Bivariate choropleth: Housing Need Score × Pollution Burden percentile
- Affordable housing locations (circles sized by units)
- City boundaries
- Layer toggle controls and bivariate legend

Data sources:
- HousingCentersOCFinalData_updated.xlsx (All_Tracts_Scores sheet for pre-computed scores)
- oc_tracts.geojson (tract boundaries)
- oc_cities.geojson (city boundaries)
- pollution_burden_oc.json (CES 5.0 Pollution Burden percentiles)
- tract_centroids.json (tract centers for markers)

Output: fullscreen_map.html
"""

import json
import os
from collections import defaultdict

import openpyxl
import plotly.graph_objects as go

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

XLSX_PATH = os.path.join(BASE_DIR, "HousingCentersOCFinalData_updated.xlsx")
GEOJSON_PATH = os.path.join(BASE_DIR, "oc_tracts.geojson")
POLLUTION_PATH = os.path.join(BASE_DIR, "pollution_burden_oc.json")
TRACT_CENTROIDS_PATH = os.path.join(BASE_DIR, "tract_centroids.json")
CITY_BOUNDARIES_PATH = os.path.join(BASE_DIR, "oc_cities.geojson")
OUTPUT_PATH = os.path.join(BASE_DIR, "fullscreen_map.html")


def clean_tract(value):
    """Clean tract code to 6-digit format."""
    text = str(value).strip()
    if "." in text:
        text = text.split(".")[0]
    return text.zfill(6)


def number(value):
    """Safely convert to float."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_all_tracts_scores():
    """Load pre-computed housing scores from All_Tracts_Scores sheet."""
    workbook = openpyxl.load_workbook(XLSX_PATH, data_only=True)
    sheet = workbook["All_Tracts_Scores"]
    headers = [cell.value for cell in sheet[1]]

    col_map = {}
    for i, h in enumerate(headers):
        if h:
            col_map[str(h).strip()] = i

    tract_col = col_map.get("Census Tract")
    city_col = col_map.get("City")
    score_col = col_map.get("Housing Need Score")
    bivariate_bin_col = col_map.get("Bivariate Bin")
    bivariate_color_col = col_map.get("Bivariate Color")
    need_bin_col = col_map.get("Need Bin (0=Low,1=Med,2=High)")
    affordable_col = col_map.get("Affordable Units")
    programs_col = col_map.get("Programs")
    underserved_col = col_map.get("Underserved")
    rent_burden_col = col_map.get("Rent Burden %")
    income_pct_col = col_map.get("Median HH Income Percentile")
    poverty_pct_col = col_map.get("Poverty Line Percentile")

    scores = {}
    for row_idx in range(2, sheet.max_row + 1):
        tract_raw = sheet.cell(row=row_idx, column=tract_col + 1).value
        if not tract_raw:
            continue
        tract = clean_tract(tract_raw)
        geoid = "06059" + tract

        scores[tract] = {
            "city": str(sheet.cell(row=row_idx, column=city_col + 1).value or "Unknown").strip(),
            "score": number(sheet.cell(row=row_idx, column=score_col + 1).value) or 0,
            "bivariate_bin": number(sheet.cell(row=row_idx, column=bivariate_bin_col + 1).value),
            "bivariate_color": str(sheet.cell(row=row_idx, column=bivariate_color_col + 1).value or ""),
            "need_bin": number(sheet.cell(row=row_idx, column=need_bin_col + 1).value),
            "units": number(sheet.cell(row=row_idx, column=affordable_col + 1).value) or 0,
            "programs": str(sheet.cell(row=row_idx, column=programs_col + 1).value or "None").strip(),
            "underserved": str(sheet.cell(row=row_idx, column=underserved_col + 1).value or "No").strip() == "Yes",
            "rent_burden_pct": number(sheet.cell(row=row_idx, column=rent_burden_col + 1).value),
            "income_pct": number(sheet.cell(row=row_idx, column=income_pct_col + 1).value),
            "poverty_pct": number(sheet.cell(row=row_idx, column=poverty_pct_col + 1).value),
        }

    return scores


def load_short_tab_properties():
    """Load individual property locations from Excel Short sheet."""
    with open(TRACT_CENTROIDS_PATH, "r") as stream:
        tract_centroids = json.load(stream)

    workbook = openpyxl.load_workbook(XLSX_PATH, data_only=True)
    sheet = workbook["Short"]
    raw_headers = [cell.value for cell in sheet[1]]
    headers = []
    project_type_count = 0
    for header in raw_headers:
        if header == "Project Type":
            project_type_count += 1
            headers.append("Project Type" if project_type_count == 1 else "Housing Subtype")
        else:
            headers.append(header)

    properties = []
    for values in sheet.iter_rows(min_row=2, values_only=True):
        row = dict(zip(headers, values))
        if not row.get("Property Name") or not row.get("Census Tract"):
            continue

        tract = clean_tract(row["Census Tract"])
        lat, lon = tract_centroids.get(tract, (None, None))
        if lat is None or lon is None:
            continue

        affordable = number(row.get("Affordable Units")) or 0
        total = number(row.get("Total Units")) or 0

        properties.append({
            "name": str(row.get("Property Name") or "Unknown").strip(),
            "city": str(row.get("City") or "Unknown").strip(),
            "tract": tract,
            "address": str(row.get("Address") or "").strip() if row.get("Address") else None,
            "project_type": str(row.get("Project Type") or "").strip() if row.get("Project Type") else None,
            "housing_subtype": str(row.get("Housing Subtype") or "").strip() if row.get("Housing Subtype") else None,
            "total_units": total,
            "affordable_units": affordable,
            "lat": lat,
            "lon": lon,
        })

    return properties


def build_bivariate_colors():
    """3x3 bivariate color matrix: Pollution Burden (rows) x Need (cols)."""
    return [
        ["#e8f5e9", "#a5d6a7", "#66bb6a"],   # Pollution low: Need low, med, high
        ["#fff9c4", "#ffeb3b", "#fdd835"],   # Pollution medium: Need low, med, high
        ["#ffccbc", "#ff8a65", "#ef5350"],   # Pollution high: Need low, med, high
    ]


def build_city_lines(city_geojson):
    """Extract city boundary lines from GeoJSON."""
    city_line_lats = []
    city_line_lons = []

    for feature in city_geojson.get("features", []):
        geom = feature.get("geometry")
        if geom and geom["type"] in ("Polygon", "MultiPolygon"):
            if geom["type"] == "Polygon":
                for ring in geom["coordinates"]:
                    lons = [c[0] for c in ring]
                    lats = [c[1] for c in ring]
                    city_line_lons.extend(lons)
                    city_line_lats.extend(lats)
                    city_line_lons.append(None)
                    city_line_lats.append(None)
            elif geom["type"] == "MultiPolygon":
                for polygon in geom["coordinates"]:
                    for ring in polygon:
                        lons = [c[0] for c in ring]
                        lats = [c[1] for c in ring]
                        city_line_lons.extend(lons)
                        city_line_lats.extend(lats)
                        city_line_lons.append(None)
                        city_line_lats.append(None)

    return city_line_lats, city_line_lons


def main():
    print("Loading data...")

    with open(GEOJSON_PATH, "r") as stream:
        tract_geojson = json.load(stream)

    with open(POLLUTION_PATH, "r") as stream:
        pollution_by_geoid = json.load(stream)

    with open(CITY_BOUNDARIES_PATH, "r") as stream:
        city_geojson = json.load(stream)

    scores = load_all_tracts_scores()
    short_properties = load_short_tab_properties()

    print(f"  Loaded {len(scores)} tracts from All_Tracts_Scores")
    print(f"  Loaded {len(short_properties)} properties from Short sheet")

    # Build tract arrays for bivariate choropleth - use ALL tracts from GeoJSON
    tract_ids = []
    tract_bins = []
    tract_scores = []
    tract_cities = []
    tract_programs = []
    tract_units = []
    tract_underserved = []
    tract_pollution_pct = []
    tract_pollution_bins = []
    tract_poverty_pct = []
    tract_income_pct = []
    tract_rent_burden_pct = []

    bivariate_colors = build_bivariate_colors()

    for feature in tract_geojson.get("features", []):
        props = feature.get("properties", {})
        tract = clean_tract(props.get("TRACTCE", props.get("TRACT", "")))
        geoid = "06059" + tract

        score_data = scores.get(tract)

        if score_data is None:
            tract_ids.append(geoid)
            tract_bins.append(-1)
            tract_scores.append(0)
            tract_pollution_pct.append(None)
            tract_pollution_bins.append(-1)
            tract_cities.append("Unknown")
            tract_programs.append("No Data")
            tract_units.append(0)
            tract_underserved.append(False)
            tract_poverty_pct.append(None)
            tract_income_pct.append(None)
            tract_rent_burden_pct.append(None)
        else:
            tract_ids.append(geoid)
            pollution_pct = number(pollution_by_geoid.get(geoid))
            pollution_bin = 0 if pollution_pct is not None and pollution_pct < 33.333333 else (1 if pollution_pct is not None and pollution_pct < 66.666667 else (2 if pollution_pct is not None else -1))
            need_bin = int(score_data["need_bin"]) if score_data["need_bin"] is not None else -1
            tract_bins.append(pollution_bin * 3 + need_bin if pollution_bin >= 0 and need_bin >= 0 else -1)
            tract_scores.append(score_data["score"])
            tract_cities.append(score_data["city"])
            tract_programs.append(score_data["programs"])
            tract_units.append(score_data["units"])
            tract_underserved.append(score_data["underserved"])
            tract_pollution_pct.append(pollution_pct)
            tract_pollution_bins.append(pollution_bin)
            tract_poverty_pct.append(score_data["poverty_pct"])
            tract_income_pct.append(score_data["income_pct"])
            tract_rent_burden_pct.append(score_data["rent_burden_pct"])

    print(f"  Total tracts in choropleth: {len(tract_ids)}")
    print(f"  Tracts with data: {sum(1 for b in tract_bins if b >= 0)}")
    print(f"  Tracts without data: {sum(1 for b in tract_bins if b < 0)}")

    # Aggregate properties by tract for circle markers
    props_by_tract = defaultdict(list)
    for prop in short_properties:
        props_by_tract[prop["tract"]].append(prop)

    # Build circle data using the centroids from tract_centroids.json
    circle_lats = []
    circle_lons = []
    circle_sizes = []
    circle_colors = []
    circle_hover = []

    with open(TRACT_CENTROIDS_PATH, "r") as f:
        tract_centroids = json.load(f)

    for tract, props in props_by_tract.items():
        lat, lon = tract_centroids.get(tract, (props[0]["lat"], props[0]["lon"]))

        total_affordable = sum(p["affordable_units"] for p in props)
        total_units = sum(p["total_units"] for p in props)
        prop_count = len(props)
        city = props[0]["city"]

        size = max(10, min(40, 10 + total_affordable * 0.15))

        circle_lats.append(lat)
        circle_lons.append(lon)
        circle_sizes.append(size)
        circle_colors.append("#D95A00")
        circle_hover.append(
            f"<b>Tract {tract}</b><br>"
            f"City: {city}<br>"
            f"Properties: {prop_count}<br>"
            f"Total Units: {total_units:,}<br>"
            f"Affordable Units: {total_affordable:,}"
        )

    # City boundaries
    city_line_lats, city_line_lons = build_city_lines(city_geojson)

    # Leaflet uses browser SVG paths for the data and raster tiles for the basemap.
    marker_data = [
        {"lat": lat, "lon": lon, "size": size, "hover": hover}
        for lat, lon, size, hover in zip(circle_lats, circle_lons, circle_sizes, circle_hover)
    ]
    tract_data = [
        {"id": tract_ids[i], "bin": tract_bins[i], "city": tract_cities[i],
         "score": tract_scores[i], "pollution": tract_pollution_pct[i],
         "pollutionBin": tract_pollution_bins[i],
         "poverty": tract_poverty_pct[i], "income": tract_income_pct[i],
         "rent": tract_rent_burden_pct[i], "units": tract_units[i],
         "programs": tract_programs[i], "underserved": tract_underserved[i]}
        for i in range(len(tract_ids))
    ]

    def js_json(value):
        return json.dumps(value, ensure_ascii=True, allow_nan=False, default=str).replace("<", chr(92) + "u003c")

    template = r'''<!DOCTYPE html><html><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
    html,body { margin:0; background:#e4e8ea; font-family:Arial,sans-serif; }
    #housing-map { width:100%; height:900px; }
    .leaflet-tooltip { font:13px/1.5 Arial,sans-serif; background:#25333d; color:white; border:0; border-radius:6px; padding:9px 12px; }
    .leaflet-tooltip-top:before { border-top-color:#25333d; }
    .leaflet-control-attribution { font-size:10px; }
    .map-reset { background:white; border:1px solid #bbb; border-radius:4px; padding:7px 10px; cursor:pointer; }
    </style></head><body><div id="housing-map"></div>
    <script>
    const features = __FEATURES__;
    const data = __DATA__;
    const markers = __MARKERS__;
    const colors = __COLORS__;
    const map = L.map("housing-map", {preferCanvas:false}).setView([33.74,-117.87],9);
    L.tileLayer("https://basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}.png", {
      maxZoom:19, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
    }).addTo(map);
    map.createPane("labels");
    map.getPane("labels").style.zIndex=650;
    map.getPane("labels").style.pointerEvents="none";
    L.tileLayer("https://basemaps.cartocdn.com/light_only_labels/{z}/{x}/{y}.png", {
      pane:"labels", maxZoom:19
    }).addTo(map);
    const safe = x => String(x ?? "No data").replace(/[&<>"']/g, c => ({
      "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
    })[c]);
    function detail(rows) {
      return rows.map(([k,v],i) => (i===0 ? "<b>"+safe(v)+"</b>" : safe(k)+": "+safe(v))).join("<br>");
    }
    const tracts = L.geoJSON(features, {
      style: f => {
        const b = data[f.properties._index].bin;
        return {color:"#777",weight:0.55,opacity:0.8,fillColor:b>=0 && b<9 ? colors[b] : "#ddd",fillOpacity:0.60};
      },
      onEachFeature: (f,l) => {
        const d=data[f.properties._index];
        const content=detail([["","Tract "+d.id],["City",d.city],["Housing Need Score",d.score],
          ["Pollution Burden Percentile",d.pollution],["Poverty Percentile",d.poverty],["Income Percentile",d.income],
          ["Rent Burden Percentile",d.rent],["Affordable Units",d.units],["Programs",d.programs],
          ["Underserved",d.underserved ? "Yes" : "No"]]);
        l.bindTooltip(content,{sticky:true});
        l.bindPopup(content);
        l.on("mouseover",()=>l.setStyle({weight:1.6,color:"#34495e"}));
        l.on("mouseout",()=>tracts.resetStyle(l));
      }
    }).addTo(map);
    const homes = L.layerGroup().addTo(map);
    markers.forEach(d => {
      const content=d.hover.split("<br>").map(x => x.replace(/<\/?b>/g,"")).map(safe).join("<br>");
      L.circleMarker([d.lat,d.lon],{radius:d.size/2, color:"#fff",weight:0.7,
        fillColor:"#d95a00",fillOpacity:0.87}).bindTooltip(content,{sticky:true}).bindPopup(content).addTo(homes);
    });
    const cities = L.geoJSON(__CITIES__, {interactive:false,style:{color:"#1a5276",weight:1.5,fill:false}}).addTo(map);
    const mapLayers = [tracts,homes,cities];
    function toggleLayer(i,visible) { if (visible) mapLayers[i].addTo(map); else map.removeLayer(mapLayers[i]); }
    function fitMap() {
      const wide=map.getSize().x>750;
      map.fitBounds(tracts.getBounds(),{paddingTopLeft:[25,25],paddingBottomRight:[wide?275:25,30],maxZoom:12});
    }
    fitMap();
    const reset=L.control({position:"bottomleft"});
    reset.onAdd=() => {
      const button=L.DomUtil.create("button","map-reset");
      button.textContent="Reset view";
      L.DomEvent.disableClickPropagation(button);
      L.DomEvent.on(button,"click",fitMap);
      return button;
    };
    reset.addTo(map);
    </script>'''
    for i, feature in enumerate(tract_geojson["features"]):
        feature.setdefault("properties", {})["_index"] = i
    html = (template.replace("__FEATURES__", js_json(tract_geojson))
            .replace("__DATA__", js_json(tract_data))
            .replace("__MARKERS__", js_json(marker_data))
            .replace("__COLORS__", js_json([c for row in bivariate_colors for c in row]))
            .replace("__CITIES__", js_json(city_geojson)))

    legend_html = '''
<style>
:root {
    --font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    --font-size-base: 13px;
    --font-size-sm: 11px;
    --font-size-xs: 10px;
    --font-size-title: 14px;
    --color-text: #2d2d2d;
    --color-text-muted: #666;
    --color-border: #d0d0d0;
    --color-bg: rgba(255, 255, 255, 0.97);
    --shadow: 0 2px 12px rgba(0,0,0,0.12);
    --radius: 8px;
    --spacing: 8px;
    --spacing-lg: 12px;
}

.layer-controls {
    position: fixed;
    max-height: calc(100vh - 64px);
    overflow-y: auto;
    z-index: 1000;
    top: 20px;
    right: 20px;
    z-index: 1000;
    background: var(--color-bg);
    border-radius: var(--radius);
    padding: var(--spacing-lg) var(--spacing-lg);
    box-shadow: var(--shadow);
    font-family: var(--font-family);
    font-size: var(--font-size-base);
    line-height: 1.4;
    border: 1px solid var(--color-border);
    min-width: 240px;
    backdrop-filter: blur(4px);
}

.layer-controls h4 {
    margin: 0 0 var(--spacing-lg) 0;
    font-size: var(--font-size-title);
    font-weight: 600;
    color: var(--color-text);
    letter-spacing: -0.01em;
}

.layer-toggle {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: var(--spacing) 0;
    cursor: pointer;
    transition: opacity 0.15s ease;
}

.layer-toggle:hover {
    opacity: 0.85;
}

.layer-toggle input[type="checkbox"] {
    width: 18px;
    height: 18px;
    accent-color: #1A5276;
    cursor: pointer;
    flex-shrink: 0;
}

.layer-toggle label {
    cursor: pointer;
    color: var(--color-text);
    font-weight: 500;
    font-size: var(--font-size-base);
    line-height: 1.4;
    user-select: none;
}

.layer-toggle .color-indicator {
    width: 16px;
    height: 16px;
    border-radius: 3px;
    border: 1px solid var(--color-border);
    flex-shrink: 0;
}

.layer-controls hr {
    margin: var(--spacing-lg) 0;
    border: none;
    border-top: 1px solid var(--color-border);
}

.bivariate-legend {
    font-size: var(--font-size-sm);
}

.bivariate-legend table {
    border-collapse: collapse;
    width: 100%;
    font-family: var(--font-family);
}

.bivariate-legend th, .bivariate-legend td {
    padding: 6px 4px;
    text-align: center;
    border: 1px solid var(--color-border);
    font-family: var(--font-family);
}

.bivariate-legend th {
    font-weight: 600;
    background: #fafafa;
    font-size: var(--font-size-xs);
    color: var(--color-text);
    padding: 6px 4px;
}

.bivariate-legend td {
    font-size: var(--font-size-sm);
}

.bivariate-legend .color-cell {
    width: 32px;
    height: 32px;
    border-radius: 3px;
    border: 1px solid var(--color-border);
}

.bivariate-legend .axis-label {
    font-weight: 500;
    color: var(--color-text);
    font-size: var(--font-size-xs);
    padding: 6px 8px !important;
    background: #fafafa;
    white-space: nowrap;
}

.bivariate-legend .legend-title {
    font-weight: 600;
    font-size: var(--font-size-sm);
    color: var(--color-text);
    margin-bottom: var(--spacing);
    text-align: center;
}

.bivariate-legend .legend-note {
    font-size: var(--font-size-xs);
    color: var(--color-text-muted);
    margin-top: var(--spacing);
    text-align: center;
    line-height: 1.4;
}
.map-guide {
    border-top: 1px solid var(--color-border);
    margin-top: 12px;
    padding-top: 10px;
    max-width: 310px;
    color: var(--color-text);
    font-size: 13px;
    line-height: 1.5;
}
.map-guide summary { font-weight: 600; cursor: pointer; }
.map-guide p { margin: 8px 0; }
.map-guide .formula {
    background: #f1f4f6;
    border-radius: 5px;
    padding: 8px;
    font-weight: 600;
}
.map-guide a { color: #1a5276; }
</style>
<div class="layer-controls">
    <h4>Map Layers</h4>
    <div class="layer-toggle">
        <input type="checkbox" id="toggle-choropleth" checked onchange="toggleLayer(0, this.checked)">
        <div class="color-indicator" style="background: linear-gradient(135deg, #e8f5e9 0%, #ef5350 100%);"></div>
        <label for="toggle-choropleth">Housing Need × Pollution Burden</label>
    </div>
    <div class="layer-toggle">
        <input type="checkbox" id="toggle-circles" checked onchange="toggleLayer(1, this.checked)">
        <div class="color-indicator" style="background: #D95A00;"></div>
        <label for="toggle-circles">Affordable Housing Locations</label>
    </div>
    <div class="layer-toggle">
        <input type="checkbox" id="toggle-cities" checked onchange="toggleLayer(2, this.checked)">
        <div class="color-indicator" style="background: #1A5276;"></div>
        <label for="toggle-cities">City Boundaries</label>
    </div>
    <hr>
    <div class="bivariate-legend">
        <div class="legend-title">Bivariate Legend</div>
        <table>
            <tr>
                <th class="axis-label">Pollution Burden ↓<br>Need →</th>
                <th>Low Need</th>
                <th>Med Need</th>
                <th>High Need</th>
            </tr>
            <tr>
                <td class="axis-label">Low Pollution</td>
                <td class="color-cell" style="background: #e8f5e9;"></td>
                <td class="color-cell" style="background: #a5d6a7;"></td>
                <td class="color-cell" style="background: #66bb6a;"></td>
            </tr>
            <tr>
                <td class="axis-label">Med Pollution</td>
                <td class="color-cell" style="background: #fff9c4;"></td>
                <td class="color-cell" style="background: #ffeb3b;"></td>
                <td class="color-cell" style="background: #fdd835;"></td>
            </tr>
            <tr>
                <td class="axis-label">High Pollution</td>
                <td class="color-cell" style="background: #ffccbc;"></td>
                <td class="color-cell" style="background: #ff8a65;"></td>
                <td class="color-cell" style="background: #ef5350;"></td>
            </tr>
        </table>
        <div class="legend-note">
            Color = Pollution Burden · Shade = Housing need
        </div>
    </div>
    <details class="map-guide" open>
        <summary>About this map</summary>
        <p>The Orange County Housing Need &amp; Pollution Burden Map compares
        CalEnviroScreen (CES) 5.0 Pollution Burden Percentile with the Housing Need Indicator by census tract.
        Orange circles show affordable units.</p>
        <p>Green represents lower, yellow medium, and red higher Pollution Burden Percentile.
        Pollution Burden Percentile is the environmental axis. Overall CES is not used
        because its score also incorporates population characteristics.</p>
        <p>The Housing Need Indicator uses Census housing data, including rent burden,
        household income, and poverty. Within each color family, lighter shades
        show lower housing need and more vivid shades show higher need.</p>
        <p><strong>How the Housing Need Score was created</strong></p>
        <p class="formula">Need score = 0.40 × Rent burden + 0.25 × (1 − Income percentile)
        + 0.35 × Poverty percentile</p>
        <p>Inputs are on a 0–1 scale. Rent burden receives the largest weight
        because it reflects housing costs relative to income. Poverty captures
        economic hardship, and the income percentile is reversed so lower
        incomes increase the score. The weights reflect the priorities of this
        indicator. Higher scores signal greater housing need.</p>
        <p>Need scores are grouped into three equal-sized categories for the map.
        Keeping income and poverty in the housing need axis while using Pollution
        Burden Percentile for the environmental axis reduces overlap between axes.</p>
        <p><strong>Weight sensitivity check</strong></p>
        <p>For 595 tracts, I recalculated the score with four alternatives and
        reclassified each result into thirds. Equal weights kept 92.8% of
        tracts in the same need category (43 changed). Giving rent burden 50%
        kept 95.1% (29 changed). Giving poverty 50% kept 90.4% (57 changed).
        Giving income 40% kept 89.7% (61 changed). Spearman rank correlations
        with the published scores ranged from 0.980 to 0.995.</p>
        <p>The broad ranking is stable across these alternatives, while some
        tract classifications depend on the weights. These illustrative
        alternatives do not establish one uniquely correct weighting scheme.</p>
        <p><strong>Pollution weighting sensitivity check</strong></p>
        <p>I compared two combined scores using the same 595 tracts: (1) equal
        weights for rent burden, inverse income percentile, poverty percentile,
        and Pollution Burden percentile (25% each); and (2) a 50/50 split between
        the existing Housing Need Score and Pollution Burden percentile. Inputs
        were normalized to 0–1, and each score was ranked into three nearly equal
        groups to match the map. 462 tracts (77.6%) stayed in the same group,
        133 changed groups, and 62 changed whether they were in the high group.
        The rankings had a Spearman correlation of 0.933.</p>
        <p class="formula">Equal-four = 0.25 × Rent burden + 0.25 × (1 − Income percentile)
        + 0.25 × Poverty percentile + 0.25 × Pollution Burden percentile</p>
        <p class="formula">Balanced-domain = 0.50 × Housing Need Score
        + 0.50 × Pollution Burden percentile</p>
        <p>Equal weights on four indicators give socioeconomic need 75% of the
        total weight and pollution 25%. The 50/50 domain model gives the full
        socioeconomic score half and pollution half. The map keeps these as
        separate axes; these combined scores are a sensitivity check. If
        “fourths” means four percentile categories, that would require a 4×4
        legend instead of the current 3×3 legend.</p>
        <p>Larger orange circles represent more affordable units in a tract.
        Smaller circles represent fewer units. Circles are placed at tract centers.</p>
        <p><strong>How the bivariate score is calculated</strong></p>
        <p class="formula">Bivariate bin = 3 × Pollution Burden bin + Need bin</p>
        <p>Pollution Burden percentile is grouped into low (&lt;33.33), medium
        (33.33–&lt;66.67), and high (≥66.67). Need scores are grouped into three equal-sized
        categories. Each bin is coded 0 for low, 1 for medium, or 2 for high.
        The resulting value ranges from 0 to 8 and selects a cell in the legend.</p>
        <p><strong>Sources</strong></p>
        <p><a href="https://oehha.ca.gov/calenviroscreen" target="_blank" rel="noopener">CalEnviroScreen 5.0</a>
        (including the <a href="https://data.ca.gov/@california-office-of-environmental-health-hazard-assessment/calenviroscreen-5-0" target="_blank" rel="noopener">official results dataset</a>)
        and Census housing data.</p>
        <p>Affordable unit counts are compiled from the
        <a href="https://housing.oc.gov/page/affordable-housing-rental-list" target="_blank" rel="noopener">OC Affordable Rental Housing List</a>
        and the
        <a href="https://www.treasurer.ca.gov/ctcac/history" target="_blank" rel="noopener">California Tax Credit Allocation Committee project lists</a>
        (1989–2025 YTD).</p>
    </details>
</div>

'''

    html += legend_html + '\n</body></html>'

    with open(OUTPUT_PATH, "w") as f:
        f.write(html)

    print(f"Added layer toggles and legend to {OUTPUT_PATH}")
    print("Done!")


if __name__ == "__main__":
    main()
