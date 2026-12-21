# Keryx Node Sentinel – Copyright (c) 2026 RaRan88 – MIT License (see LICENSE)
"""The new dashboard: a small FastAPI server plus our own web page (static/). Runs next to the Streamlit app for now."""
# the shared modules use Streamlit's cache decorators; outside of Streamlit these work, but print a warning each
from streamlit.logger import set_log_level

set_log_level("ERROR")
