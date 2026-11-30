"""Streamlit glue: data loading, the global filter sidebar and small UI helpers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from . import domain
from .config import Settings, get_settings
from .data_generator import CRMDataset, read_csvs
from .database import build_database, read_dataset
from .filters import DashboardFilters, FilteredData, apply_filters
from .logging_setup import configure_logging, get_logger

log = get_logger(__name__)

DATE_PRESETS = ["Last 30 days", "Last 90 days", "Quarter to date", "Year to date", "Last 12 months", "Custom"]
CONTEXT_KEY = "crm_context"


@dataclass(frozen=True)
class AppContext:
    dataset: CRMDataset
    data: FilteredData
    filters: DashboardFilters
    settings: Settings
    as_of: date


@st.cache_data(show_spinner=False)
def _load_dataset(db_path: str, modified: float) -> CRMDataset:  # mtime busts the cache after a rebuild
    from pathlib import Path
    return read_dataset(Path(db_path))


def load_dataset(settings: Settings) -> CRMDataset:
    if not settings.db_path.exists():
        with st.spinner("First run: building the SQLite database from the sample CSVs..."):
            build_database(read_csvs(settings.sample_data_dir), settings.db_path)
    return _load_dataset(str(settings.db_path), settings.db_path.stat().st_mtime)


def preset_range(preset: str, as_of: date) -> tuple[date, date]:
    """Date range for a preset; the window ends the day before the data date (last full day)."""
    end = as_of - timedelta(days=1)
    if preset == "Last 30 days":
        return end - timedelta(days=29), end
    if preset == "Last 90 days":
        return end - timedelta(days=89), end
    if preset == "Quarter to date":
        quarter_start_month = 3 * ((as_of.month - 1) // 3) + 1
        return date(as_of.year, quarter_start_month, 1), end
    if preset == "Year to date":
        return date(as_of.year, 1, 1), end
    return end - timedelta(days=364), end


def _sidebar_filters(dataset: CRMDataset, as_of: date) -> DashboardFilters:
    reps = dataset.reps.sort_values("rep_name")
    with st.sidebar:
        st.markdown(f"### {domain.COMPANY_NAME}")
        st.caption(f"Sales CRM analytics · data as of **{as_of:%d %b %Y}** · synthetic demo data")

        preset = st.selectbox("Period", DATE_PRESETS, index=1, key="f_preset")
        if preset == "Custom":
            default = preset_range("Last 90 days", as_of)
            picked = st.date_input("Custom range", value=default, max_value=as_of, key="f_custom",
                                   format="DD/MM/YYYY")
            start, end = (picked if isinstance(picked, (list, tuple)) and len(picked) == 2 else default)
        else:
            start, end = preset_range(preset, as_of)
            st.caption(f"{start:%d %b %Y} – {end:%d %b %Y}")

        regions = st.multiselect("Region", domain.REGIONS, key="f_regions", placeholder="All regions")
        units = st.multiselect("Business unit", domain.BUSINESS_UNITS, key="f_units", placeholder="All units")
        mask = pd.Series(True, index=reps.index)
        if regions:
            mask &= reps["region"].isin(regions)
        if units:
            mask &= reps["business_unit"].isin(units)
        rep_pool = reps[mask]
        rep_labels = dict(zip(rep_pool["rep_id"], rep_pool["rep_name"]))
        if "f_reps" in st.session_state:  # drop reps hidden by a narrower region / unit choice
            st.session_state["f_reps"] = [r for r in st.session_state["f_reps"] if r in rep_labels]
        rep_ids = st.multiselect("Salesperson", list(rep_labels), format_func=rep_labels.get,
                                 key="f_reps", placeholder="All salespeople")

        if st.button("Reset filters", use_container_width=True):
            for key in ("f_preset", "f_custom", "f_regions", "f_units", "f_reps"):
                st.session_state.pop(key, None)
            st.rerun()

        with st.expander("How filters work"):
            st.markdown(
                "- **Region, business unit, salesperson** apply to every page.\n"
                "- **Period** applies to activities, deals created and deals closed in the range.\n"
                "- **Open pipeline** is always a snapshot as of the data date."
            )

    return DashboardFilters(start_date=start, end_date=end, rep_ids=tuple(rep_ids),
                            regions=tuple(regions), business_units=tuple(units))


def init_context() -> AppContext:
    settings = get_settings()
    configure_logging(settings.log_level)
    dataset = load_dataset(settings)
    as_of = date.fromisoformat(dataset.metadata["anchor_date"])
    filters = _sidebar_filters(dataset, as_of)
    data = apply_filters(dataset, filters, as_of)
    ctx = AppContext(dataset=dataset, data=data, filters=filters, settings=settings, as_of=as_of)
    st.session_state[CONTEXT_KEY] = ctx
    return ctx


def get_context() -> AppContext:
    ctx = st.session_state.get(CONTEXT_KEY)
    if ctx is None:  # page opened directly before the app shell ran
        ctx = init_context()
    return ctx


# ---------------------------------------------------------------- small helpers
def page_header(title: str, subtitle: str) -> None:
    st.title(title)
    st.caption(subtitle)


def empty_state(message: str = "No records match the current filters. Try widening the period or "
                              "clearing a filter in the sidebar.") -> None:
    st.info(message, icon=":material/filter_alt_off:")


def chart(fig, key: str) -> None:
    st.plotly_chart(fig, use_container_width=True, key=key,
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def lakhs(series: pd.Series) -> pd.Series:
    return (series / 1e5).round(2)


def download_button(df: pd.DataFrame, filename: str, label: str = "Download CSV") -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=filename,
                       mime="text/csv", icon=":material/download:")
