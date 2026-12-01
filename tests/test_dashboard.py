from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest


def test_fred_read_timeout_uses_snapshot_and_renders():
    st.cache_data.clear()
    entrypoint = Path(__file__).resolve().parents[1] / "app.py"
    try:
        with patch("parity.download", side_effect=TimeoutError("FRED read timed out")) as fetch:
            app = AppTest.from_file(str(entrypoint)).run()
            assert not app.exception
            assert any("Bundled FRED snapshot" in item.value for item in app.caption)
            assert len(app.tabs) == 4
            assert {metric.label: metric.value for metric in app.metric}["Currency misalignment"] == "15.06%"
            app.run()
            assert not app.exception
            fetch.assert_called_once()
    finally:
        st.cache_data.clear()
