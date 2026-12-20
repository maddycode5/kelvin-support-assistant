"""Streamlit Community Cloud entry point. No shared review database."""

from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("app.py")), init_globals={"PUBLIC_DEMO": True})
