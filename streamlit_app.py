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
<button type="button" id="reset-weights">Reset to equal weights</button><p id="weight-result">Need categories use equal weights.</p></section>
"""
if 'id="rent-weight"' not in html:
    html = html.replace("</details>", controls + "</details>", 1)
html = html.replace("</head>", """<style>
.layer-controls{max-height:calc(100vh - 64px);overflow-y:auto}
.weight-controls{border-top:1px solid #ddd;margin-top:12px;padding-top:10px;font:12px/1.45 Arial,sans-serif}
.weight-controls p{margin:5px 0;color:#555}.weight-controls label{display:block;margin:7px 0}
.weight-controls output{float:right;font-weight:600}.weight-controls input{display:block;width:100%;margin:4px 0;accent-color:#1a5276}
.weight-controls button{border:1px solid #ccd4db;background:#f4f6f8;border-radius:5px;padding:6px 9px;cursor:pointer}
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
"""
if "window.updateNeedWeights = function()" not in html:
    html = html.replace("    fitMap();", slider_script + chr(10) + "    fitMap();", 1)
components.html(html, height=950, scrolling=False)
