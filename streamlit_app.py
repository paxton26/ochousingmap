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
<p>The Orange County Housing Need &amp; Environmental Burden Map compares CalEnviroScreen (CES) 5.0 and the Housing Need Indicator by census tract. Orange circles show affordable units.</p>
<p>CES is shown by color family: green is low environmental burden, yellow is medium, and red is high. Within each family, lighter shades show lower housing need and more vivid shades show higher need.</p>
<p><strong>How the Housing Need Score was created</strong></p>
<p><strong>Need score = 0.40 × Rent burden + 0.25 × (1 − Income percentile) + 0.35 × Poverty percentile</strong></p>
<p>Inputs use a 0–1 scale. Rent burden receives the largest weight because it captures housing costs relative to income. Poverty reflects economic hardship. Income is reversed so lower incomes increase the score. The weights reflect the priorities of this indicator. Higher scores indicate greater housing need. CES is classified separately.</p>
<p><strong>Weight sensitivity check</strong></p>
<p>For 595 tracts, four alternatives kept 89.7%–95.1% in the same need category. Spearman rank correlations with the published scores ranged from 0.980 to 0.995. The broad ranking is stable, while some tract classifications depend on the weights.</p>
<p>Larger orange circles represent more affordable units in a tract. Circles are placed at tract centers.</p>
<p><strong>How the bivariate score is calculated</strong></p>
<p><strong>Bivariate bin = 3 × CES bin + Need bin</strong></p>
<p>Each bin is 0 for low, 1 for medium, or 2 for high. The result ranges from 0 to 8 and selects a cell in the legend.</p>
<p><strong>Sources</strong></p>
<p><a href="https://oehha.ca.gov/calenviroscreen" target="_blank" rel="noopener">CalEnviroScreen</a> and Census housing data.</p>
<p>Affordable units come from the <a href="https://housing.oc.gov/page/affordable-housing-rental-list" target="_blank" rel="noopener">OC Affordable Rental Housing List</a> and <a href="https://www.treasurer.ca.gov/ctcac/history" target="_blank" rel="noopener">California Tax Credit Allocation Committee project lists</a> (1989–2025 YTD).</p>
</details>
"""
if 'id="rent-weight"' not in html:
    if 'class="map-guide"' in html:
        html = html.replace("</details>", controls + "</details>", 1)
    else:
        panel = full_guide.replace("</details>", controls + "</details>")
        insert_at = html.rfind("</div>")
        html = html[:insert_at] + panel + html[insert_at:]
if 'id="panel-toggle"' not in html:
    toggle = '<button type="button" class="panel-toggle" id="panel-toggle" aria-expanded="true">Hide map panel</button>'
    html = html.replace('<div class="layer-controls">', '<div class="layer-controls">' + toggle, 1)
html = html.replace("</head>", """<style>
.layer-controls{max-height:calc(100vh - 64px);overflow-y:auto}
.map-guide{border-top:1px solid #ddd;margin-top:12px;padding-top:10px;max-width:310px;font:12px/1.45 Arial,sans-serif;color:#2d2d2d}
.map-guide summary{font-weight:600;cursor:pointer}.map-guide p{margin:8px 0}.map-guide a{color:#1a5276}
.weight-controls{border-top:1px solid #ddd;margin-top:12px;padding-top:10px;font:12px/1.45 Arial,sans-serif}
.weight-controls p{margin:5px 0;color:#555}.weight-controls label{display:block;margin:7px 0}
.weight-controls output{float:right;font-weight:600}.weight-controls input{display:block;width:100%;margin:4px 0;accent-color:#1a5276}
.weight-controls button{border:1px solid #ccd4db;background:#f4f6f8;border-radius:5px;padding:6px 9px;cursor:pointer}
.panel-toggle{display:block;width:100%;margin:0 0 10px;padding:7px 9px;border:1px solid #ccd4db;border-radius:5px;background:#f4f6f8;color:#222;font:600 12px Arial,sans-serif;text-align:left;cursor:pointer}
.layer-controls.collapsed{min-width:0;width:138px;overflow:hidden}
.layer-controls.collapsed>:not(.panel-toggle){display:none}
</style></head>""")
slider_script = r"""
      const cesByIndex = new Map(data.map((d,i) => [i, Math.floor(Number(d.bin)/3)]));
      window.updateNeedWeights = function() {
        const raw = [Number(document.getElementById("rent-weight").value), Number(document.getElementById("income-weight").value), Number(document.getElementById("poverty-weight").value)];
        const total = raw.reduce((a,b) => a+b, 0), result = document.getElementById("weight-result");
        if (!total) { result.textContent = "Set at least one weight above zero."; return; }
        const w = raw.map(x => x/total);
        ["rent","income","poverty"].forEach((name,i) => document.getElementById(name+"-weight-value").textContent = (w[i]*100).toFixed(1)+"%");
        const valid = data.map((d,i)=>({d,i})).filter(x => x.d.bin >= 0 && x.d.rent != null && x.d.income != null && x.d.poverty != null);
        const scores = valid.map(x => w[0]*Number(x.d.rent)+w[1]*(1-Number(x.d.income))+w[2]*Number(x.d.poverty));
        const order = scores.map((score,i)=>({score,i})).sort((a,b)=>a.score-b.score), bins = new Array(scores.length);
        order.forEach((x,rank)=>bins[x.i]=Math.min(2,Math.floor(rank*3/scores.length)));
        const byIndex = new Map(valid.map((x,j)=>[x.i,bins[j]]));
        tracts.eachLayer(layer => { const i=layer.feature.properties._index, d=data[i]; if(d.bin<0 || !byIndex.has(i)) return; const b=cesByIndex.get(i)*3+byIndex.get(i); d.bin=b; layer.setStyle({fillColor:colors[b]}); });
        result.textContent = "Weights total 100%. Tract colors reflect these settings.";
      };
      ["rent-weight","income-weight","poverty-weight"].forEach(id=>document.getElementById(id).addEventListener("input",window.updateNeedWeights));
      document.getElementById("reset-weights").addEventListener("click",()=>{["rent-weight","income-weight","poverty-weight"].forEach(id=>document.getElementById(id).value=33);window.updateNeedWeights();});
      window.updateNeedWeights();
      const panel=document.querySelector(".layer-controls"), panelToggle=document.getElementById("panel-toggle");
      panelToggle.addEventListener("click",()=>{const collapsed=panel.classList.toggle("collapsed");panelToggle.textContent=collapsed?"Show map panel":"Hide map panel";panelToggle.setAttribute("aria-expanded",String(!collapsed));});
"""
if "window.updateNeedWeights = function()" not in html:
    slider_init = "    document.addEventListener('DOMContentLoaded', function() {" + slider_script + "    });" + chr(10)
    html = html.replace("    fitMap();", slider_init + "    fitMap();", 1)
components.html(html, height=950, scrolling=False)
