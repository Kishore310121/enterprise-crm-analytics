"""Render every page headlessly and fail on any Streamlit exception."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from crm_analytics.data_generator import write_csvs

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["views/morning_brief.py", "views/pipeline.py", "views/agent_execution.py",
         "views/activities.py", "views/accounts.py"]


@pytest.fixture
def app_env(dataset, tmp_path, monkeypatch):
    write_csvs(dataset, tmp_path / "sample")
    monkeypatch.setenv("CRM_SAMPLE_DATA_DIR", str(tmp_path / "sample"))
    monkeypatch.setenv("CRM_DB_PATH", str(tmp_path / "crm.db"))  # built on first run
    monkeypatch.chdir(ROOT)


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(app_env, page):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    at.switch_page(page).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.title, "page should render a title"


def test_filter_with_no_matches_shows_empty_state(app_env):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    at.multiselect(key="f_regions").select("East").run()
    at.multiselect(key="f_units").select("Enterprise").run()
    # the 8-rep test dataset has no Enterprise reps, so nothing matches
    assert not at.exception
    assert at.session_state["crm_context"].data.is_empty
    assert any("No records match" in info.value for info in at.info)
