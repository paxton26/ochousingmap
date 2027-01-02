from pathlib import Path
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(layout="wide")

if "CARTO_API_KEY" not in st.secrets:
    st.error("Add CARTO_API_KEY to Streamlit Secrets to display the map.")
    st.stop()

key = quote(str(st.secrets["CARTO_API_KEY"]), safe="")
html = Path(__file__).with_name("fullscreen_map.html").read_text(encoding="utf-8")
for style in ("light_nolabels", "light_only_labels"):
    url = f"https://basemaps.cartocdn.com/{style}/{{z}}/{{x}}/{{y}}.png"
    html = html.replace(url, f"{url}?key={key}")

controls = """
<section class="weight-controls" aria-label="Housing need score weights">
<strong>Explore score weights</strong><p>Adjust the indicators. Their weights are scaled to total 100%.</p>
<label>Rent burden <output id="rent-weight-value">33.3%</output><input id="rent-weight" type="range" min="0" max="100" value="33"></label>
<label>Lower income <output id="income-weight-value">33.3%</output><input id="income-weight" type="range" min="0" max="100" value="33"></label>
<label>Poverty <output id="poverty-weight-value">33.3%</output><input id="poverty-weight" type="range" min="0" max="100" value="33"></label>
<button type="button" id="reset-weights">Reset to equal weights</button><p id="weight-result">Need categories use equal weights.</p>
</section>
"""
full_guide = """
<details class="map-guide" open><summary>About this map</summary>
<p>The Orange County Housing Need &amp; Pollution Burden Map compares CalEnviroScreen (CES) 5.0 Pollution Burden Percentile with the Housing Need Indicator by census tract. Orange circles show affordable units.</p>
<p>Green indicates lower, yellow medium, and red higher Pollution Burden Percentile. Within each color family, lighter shades show lower housing need and more vivid shades show higher need. Pollution Burden is the environmental axis; the overall CES score is not used here because it also incorporates population characteristics.</p>
<p><strong>How the Housing Need Score was created</strong></p>
<p><strong>Need score = 0.40 × Rent burden + 0.25 × (1 − Income percentile) + 0.35 × Poverty percentile</strong></p>
<p>Inputs use a 0–1 scale. Rent burden receives the largest weight because it captures housing costs relative to income. Poverty reflects economic hardship. Income is reversed so lower incomes increase the score. The weights reflect the priorities of this indicator. Higher scores indicate greater housing need. This keeps socioeconomic measures in the housing need axis and uses CES Pollution Burden Percentile for the environmental axis, reducing overlap between the two axes.</p>
<p><strong>Weight sensitivity check</strong></p>
<p>For 595 tracts, four alternatives kept 89.7%–95.1% in the same need category. Spearman rank correlations with the published scores ranged from 0.980 to 0.995. The broad ranking is stable, while some tract classifications depend on the weights.</p>
<p><strong>Pollution weighting sensitivity check</strong></p>
<p>I compared two combined scores using the same 595 tracts: (1) equal weights for rent burden, inverse income percentile, poverty percentile, and Pollution Burden percentile (25% each); and (2) a 50/50 split between the existing Housing Need Score and Pollution Burden percentile. Inputs were normalized to 0–1, and each score was ranked into three nearly equal groups to match the map. 462 tracts (77.6%) stayed in the same group, 133 changed groups, and 62 changed whether they were in the high group. The rankings had a Spearman correlation of 0.933.</p>
<p><strong>Equal-four score</strong> = 0.25 × Rent burden + 0.25 × (1 − Income percentile) + 0.25 × Poverty percentile + 0.25 × Pollution Burden percentile</p>
<p><strong>Balanced-domain score</strong> = 0.50 × Housing Need Score + 0.50 × Pollution Burden percentile</p>
<p>Equal weights on four indicators give socioeconomic need 75% of the total weight and pollution 25%. The 50/50 domain model gives the full socioeconomic score half and pollution half. The map keeps these as separate axes; these combined scores are a sensitivity check. If “fourths” means four percentile categories, that would require a 4×4 legend instead of the current 3×3 legend.</p>
<p>Larger orange circles represent more affordable units in a tract. Circles are placed at tract centers.</p>
<p><strong>How the bivariate score is calculated</strong></p>
<p><strong>Bivariate bin = 3 × Pollution Burden bin + Need bin</strong></p>
<p>Pollution Burden percentile is grouped into low (&lt;33.33), medium (33.33–&lt;66.67), and high (≥66.67). Need scores are grouped into three equal-sized categories. Each bin is 0, 1, or 2. The result ranges from 0 to 8 and selects a cell in the legend.</p>
<p><strong>Sources</strong></p>
<p><a href="https://oehha.ca.gov/calenviroscreen" target="_blank" rel="noopener">CalEnviroScreen</a> and Census housing data.</p>
<p>Affordable units come from the <a href="https://housing.oc.gov/page/affordable-housing-rental-list" target="_blank" rel="noopener">OC Affordable Rental Housing List</a> and <a href="https://www.treasurer.ca.gov/ctcac/history" target="_blank" rel="noopener">California Tax Credit Allocation Committee project lists</a> (1989–2025 YTD).</p>
</details>
"""
if 'id="rent-weight"' not in html:
    if 'class="map-guide"' in html:
        html = html.replace("</details>", controls + "</details>", 1)
    else:
        panel_insert = full_guide.replace("</details>", controls + "</details>")
        insert_at = html.rfind("</div>")
        html = html[:insert_at] + panel_insert + html[insert_at:]

if 'id="panel-toggle"' not in html:
    toggle_button = '<button type="button" class="panel-toggle" id="panel-toggle" aria-expanded="true">Hide map panel</button>'
    html = html.replace('<div class="layer-controls">', '<div class="layer-controls">' + toggle_button, 1)

html = html.replace(
    "</head>",
    """<style>
.layer-controls{max-height:calc(100vh - 64px);overflow-y:auto}
.weight-controls{border-top:1px solid #ddd;margin-top:12px;padding-top:10px;font:12px/1.45 Arial,sans-serif}
.weight-controls p{margin:5px 0;color:#555}
.weight-controls label{display:block;margin:7px 0}
.weight-controls output{float:right;font-weight:600}
.weight-controls input{display:block;width:100%;margin:4px 0;accent-color:#1a5276}
.weight-controls button{border:1px solid #ccd4db;background:#f4f6f8;border-radius:5px;padding:6px 9px;cursor:pointer}
.panel-toggle{display:block;width:100%;margin:0 0 10px;padding:7px 9px;border:1px solid #ccd4db;border-radius:5px;background:#f4f6f8;color:#222;font:600 12px Arial,sans-serif;text-align:left;cursor:pointer}
.layer-controls.collapsed{min-width:0;width:138px;overflow:hidden}
.layer-controls.collapsed>:not(.panel-toggle){display:none}
</style></head>""",
)

slider_script = r"""
    const pollutionByIndex = new Map(data.map((d, i) => [i, Number(d.pollutionBin)]));
    window.updateNeedWeights = function() {
      const raw = [
        Number(document.getElementById("rent-weight").value),
        Number(document.getElementById("income-weight").value),
        Number(document.getElementById("poverty-weight").value)
      ];
      const total = raw.reduce((a, b) => a + b, 0);
      const result = document.getElementById("weight-result");
      if (!total) {
        result.textContent = "Set at least one weight above zero.";
        return;
      }
      const weights = raw.map(x => x / total);
      ["rent", "income", "poverty"].forEach((name, i) => {
        document.getElementById(name + "-weight-value").textContent =
          (weights[i] * 100).toFixed(1) + "%";
      });
      const valid = data.map((d, i) => ({d, i})).filter(x =>
        x.d.bin >= 0 && x.d.rent != null && x.d.income != null && x.d.poverty != null);
      const scores = valid.map(x => weights[0] * Number(x.d.rent) +
        weights[1] * (1 - Number(x.d.income)) + weights[2] * Number(x.d.poverty));
      const order = scores.map((score, i) => ({score, i})).sort((a, b) => a.score - b.score);
      const needBins = new Array(scores.length);
      order.forEach((x, rank) => needBins[x.i] = Math.min(2, Math.floor(rank * 3 / scores.length)));
      const needByIndex = new Map(valid.map((x, j) => [x.i, needBins[j]]));
      tracts.eachLayer(layer => {
        const i = layer.feature.properties._index;
        const d = data[i];
        if (d.bin < 0 || !needByIndex.has(i)) return;
        const newBin = pollutionByIndex.get(i) * 3 + needByIndex.get(i);
        d.bin = newBin;
        layer.setStyle({fillColor: colors[newBin]});
      });
      result.textContent = "Weights total 100%. Tract colors reflect these settings.";
    };
    ["rent-weight", "income-weight", "poverty-weight"].forEach(id =>
      document.getElementById(id).addEventListener("input", window.updateNeedWeights));
    document.getElementById("reset-weights").addEventListener("click", () => {
      ["rent-weight", "income-weight", "poverty-weight"].forEach(id =>
        document.getElementById(id).value = 33);
      window.updateNeedWeights();
    });
    window.updateNeedWeights();
    const panel = document.querySelector(".layer-controls");
    const panelToggle = document.getElementById("panel-toggle");
    panelToggle.addEventListener("click", () => {
      const collapsed = panel.classList.toggle("collapsed");
      panelToggle.textContent = collapsed ? "Show map panel" : "Hide map panel";
      panelToggle.setAttribute("aria-expanded", String(!collapsed));
    });
"""
if "window.updateNeedWeights = function()" not in html:
    slider_init = "    document.addEventListener(\'DOMContentLoaded\', function() {" + slider_script + "    });" + chr(10)
    html = html.replace("    fitMap();", slider_init + "    fitMap();", 1)

components.html(html, height=950, scrolling=False)
