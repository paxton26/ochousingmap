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

components.html(html, height=950, scrolling=False)
