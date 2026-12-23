#!/usr/bin/env python3
"""
Orange County Affordable Housing Need Map Generator

Generates a fullscreen interactive map with:
- Bivariate choropleth: Housing Need Score × CalEnviroScreen 5.0
- Affordable housing locations (circles sized by units)
- City boundaries
- Layer toggle controls and bivariate legend

Data sources:
- HousingCentersOCFinalData_updated.xlsx (All_Tracts_Scores sheet for pre-computed scores)
- oc_tracts.geojson (tract boundaries)
- oc_cities.geojson (city boundaries)
- ces50_oc.json (CES 5.0 percentiles)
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
CES_PATH = os.path.join(BASE_DIR, "ces50_oc.json")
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
    ces_bin_col = col_map.get("CES Bin (0=Low,1=Med,2=High)")
    affordable_col = col_map.get("Affordable Units")
    programs_col = col_map.get("Programs")
    underserved_col = col_map.get("Underserved")
    rent_burden_col = col_map.get("Rent Burden %")
    income_pct_col = col_map.get("Median HH Income Percentile")
    poverty_pct_col = col_map.get("Poverty Line Percentile")
    ces_pct_col = col_map.get("CalEnviroScreen 5.0 Percentile")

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
            "ces_bin": number(sheet.cell(row=row_idx, column=ces_bin_col + 1).value),
            "units": number(sheet.cell(row=row_idx, column=affordable_col + 1).value) or 0,
            "programs": str(sheet.cell(row=row_idx, column=programs_col + 1).value or "None").strip(),
            "underserved": str(sheet.cell(row=row_idx, column=underserved_col + 1).value or "No").strip() == "Yes",
            "rent_burden_pct": number(sheet.cell(row=row_idx, column=rent_burden_col + 1).value),
            "income_pct": number(sheet.cell(row=row_idx, column=income_pct_col + 1).value),
            "poverty_pct": number(sheet.cell(row=row_idx, column=poverty_pct_col + 1).value),
            "ces_pct": number(sheet.cell(row=row_idx, column=ces_pct_col + 1).value),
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
    """3x3 bivariate color matrix: CES (rows) x Housing Need (cols)."""
    return [
        ["#e8f5e9", "#a5d6a7", "#66bb6a"],   # CES Low: Need Low, Med, High
        ["#fff9c4", "#ffeb3b", "#fdd835"],   # CES Med: Need Low, Med, High
        ["#ffccbc", "#ff8a65", "#ef5350"],   # CES High: Need Low, Med, High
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

    with open(CES_PATH, "r") as stream:
        ces50 = json.load(stream)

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
    tract_ces_pct = []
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
            tract_ces_pct.append(None)
            tract_cities.append("Unknown")
            tract_programs.append("No Data")
            tract_units.append(0)
            tract_underserved.append(False)
            tract_poverty_pct.append(None)
            tract_income_pct.append(None)
            tract_rent_burden_pct.append(None)
        else:
            tract_ids.append(geoid)
            bin_val = score_data["bivariate_bin"]
            tract_bins.append(bin_val if bin_val is not None else -1)
            tract_scores.append(score_data["score"])
            tract_cities.append(score_data["city"])
            tract_programs.append(score_data["programs"])
            tract_units.append(score_data["units"])
            tract_underserved.append(score_data["underserved"])
            tract_ces_pct.append(score_data["ces_pct"])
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
         "score": tract_scores[i], "ces": tract_ces_pct[i],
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
          ["CES Percentile",d.ces],["Poverty Percentile",d.poverty],["Income Percentile",d.income],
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
</style>
<div class="layer-controls">
    <h4>Map Layers</h4>
    <div class="layer-toggle">
        <input type="checkbox" id="toggle-choropleth" checked onchange="toggleLayer(0, this.checked)">
        <div class="color-indicator" style="background: linear-gradient(135deg, #e8f5e9 0%, #ef5350 100%);"></div>
        <label for="toggle-choropleth">Housing Need × CES 5.0</label>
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
                <th class="axis-label">CES 5.0 ↓<br>Need →</th>
                <th>Low Need</th>
                <th>Med Need</th>
                <th>High Need</th>
            </tr>
            <tr>
                <td class="axis-label">Low CES</td>
                <td class="color-cell" style="background: #e8f5e9;"></td>
                <td class="color-cell" style="background: #a5d6a7;"></td>
                <td class="color-cell" style="background: #66bb6a;"></td>
            </tr>
            <tr>
                <td class="axis-label">Med CES</td>
                <td class="color-cell" style="background: #fff9c4;"></td>
                <td class="color-cell" style="background: #ffeb3b;"></td>
                <td class="color-cell" style="background: #fdd835;"></td>
            </tr>
            <tr>
                <td class="axis-label">High CES</td>
                <td class="color-cell" style="background: #ffccbc;"></td>
                <td class="color-cell" style="background: #ff8a65;"></td>
                <td class="color-cell" style="background: #ef5350;"></td>
            </tr>
        </table>
        <div class="legend-note">
            Green = Low burden/need · Red = High burden/need
        </div>
    </div>
</div>

'''

    html += legend_html + '\n</body></html>'

    with open(OUTPUT_PATH, "w") as f:
        f.write(html)

    print(f"Added layer toggles and legend to {OUTPUT_PATH}")
    print("Done!")


if __name__ == "__main__":
    main()
