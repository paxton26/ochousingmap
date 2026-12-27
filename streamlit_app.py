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

guide = """
<details class="map-guide" open>
  <summary>About this map</summary>
  <p>The Orange County Housing Need &amp; Environmental Burden Map compares CalEnviroScreen (CES) 5.0 and the Housing Need Indicator by census tract. Orange circles show affordable units.</p>
  <p>CES is shown by color family. Green represents low environmental burden, yellow represents medium burden, and red represents high burden.</p>
  <p>Within each color family, lighter shades show lower housing need and more vivid shades show higher need.</p>
  <p><strong>How the Housing Need Score was created</strong></p>
  <p><strong>Need score = 0.40 × Rent burden + 0.25 × (1 − Income percentile) + 0.35 × Poverty percentile</strong></p>
  <p>Inputs use a 0–1 scale. Rent burden receives the largest weight because it captures housing costs relative to income. Poverty reflects economic hardship. Income is reversed so lower incomes increase the score. These weights reflect the priorities of this indicator. Higher scores indicate greater housing need.</p>
  <p>CES is classified separately. The need score is grouped into low, medium and high need for the map.</p>
  <p><strong>Weight sensitivity check</strong></p>
  <p>For 595 tracts, I recalculated the score with four alternatives and reclassified each result into thirds. Equal weights kept 92.8% of tracts in the same need category (43 changed). Giving rent burden 50% kept 95.1% (29 changed). Giving poverty 50% kept 90.4% (57 changed). Giving income 40% kept 89.7% (61 changed). Spearman rank correlations with the published scores ranged from 0.980 to 0.995.</p>
  <p>The broad ranking is stable across these alternatives, while some tract classifications depend on the weights. These illustrative alternatives do not establish one uniquely correct weighting scheme.</p>
  <p>Larger orange circles represent more affordable units in a tract. Smaller circles represent fewer units. Circles are placed at tract centers.</p>
  <p><strong>How the bivariate score is calculated</strong></p>
  <p><strong>Bivariate bin = 3 × CES bin + Need bin</strong></p>
  <p>Each bin is coded 0 for low, 1 for medium, or 2 for high. The resulting value ranges from 0 to 8 and selects a cell in the legend.</p>
  <p>Tract 06059001403 in Brea has bin 0, with low CES and low housing need. Tract 06059001201 in La Habra has bin 8, with high CES and high housing need.</p>
  <p><strong>Sources</strong></p>
  <p><a href="https://oehha.ca.gov/calenviroscreen" target="_blank" rel="noopener">CalEnviroScreen</a> and Census housing data.</p>
  <p>Affordable unit counts are compiled from the <a href="https://housing.oc.gov/page/affordable-housing-rental-list" target="_blank" rel="noopener">OC Affordable Rental Housing List</a> and the <a href="https://www.treasurer.ca.gov/ctcac/history" target="_blank" rel="noopener">California Tax Credit Allocation Committee project lists</a> (1989–2025 YTD).</p>
</details>
"""
if 'class="map-guide"' not in html:
    head, tail = html.rsplit("</div>", 1)
    html = head + guide + "</div>" + tail
html = html.replace("</head>", "<style>.layer-controls{max-height:calc(100vh - 64px);overflow-y:auto}.map-guide{border-top:1px solid #ddd;margin-top:12px;padding-top:10px;max-width:310px;font:13px/1.5 Arial,sans-serif;color:#2d2d2d}.map-guide summary{font-weight:600;cursor:pointer}.map-guide p{margin:8px 0}.map-guide a{color:#1a5276}</style></head>")
components.html(html, height=950, scrolling=False)
