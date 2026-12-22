import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

st.set_page_config(layout="wide")

html = Path(__file__).with_name("fullscreen_map.html").read_text(encoding="utf-8")
components.html(html, height=950, scrolling=False)
