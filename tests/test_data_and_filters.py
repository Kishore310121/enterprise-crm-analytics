from datetime import date

import pandas as pd
import pytest

from crm_analytics import domain
from crm_analytics.data_generator import GeneratorConfig, generate_dataset, read_csvs, write_csvs
from crm_analytics.database import build_database, read_dataset, run_query
from crm_analytics.filters import DashboardFilters, apply_filters
from tests.conftest import AS_OF


def test_generator_is_deterministic():
    cfg = GeneratorConfig(anchor_date=AS_OF, seed=3, n_reps=4, n_accounts=20, n_opportunities=40)
    a, b = generate_dataset(cfg), generate_dataset(cfg)
    pd.testing.assert_frame_equal(a.opportunities, b.opportunities)
    pd.testing.assert_frame_equal(a.activities, b.activities)


def test_generated_data_is_internally_consistent(dataset):
    opps, acts = dataset.opportunities, dataset.activities
    assert opps["opportunity_id"].is_unique and acts["activity_id"].is_unique
    assert set(opps["account_id"]) <= set(dataset.accounts["account_id"])
    assert set(acts["opportunity_id"]) <= set(opps["opportunity_id"])
    assert opps["stage"].isin(domain.ALL_STAGES).all()
    assert (opps["probability"] == opps["stage"].map(domain.STAGE_PROBABILITY)).all()

    closed = opps[opps["stage"].isin(domain.CLOSED_STAGES)]
    assert closed["closed_date"].notna().all()
    assert (pd.to_datetime(closed["closed_date"]) <= pd.Timestamp(AS_OF)).all()
    assert opps.loc[opps["stage"].isin(domain.OPEN_STAGES), "closed_date"].isna().all()
    assert opps.loc[opps["stage"] == domain.LOST_STAGE, "loss_reason"].notna().all()

    scheduled = acts[acts["status"] == domain.ACTIVITY_SCHEDULED]
    assert (scheduled["activity_datetime"] >= pd.Timestamp(AS_OF)).all()
    done = acts[acts["status"] != domain.ACTIVITY_SCHEDULED]
    assert (done["activity_datetime"] < pd.Timestamp(AS_OF)).all()


def test_csv_and_sqlite_round_trip(dataset, tmp_path):
    write_csvs(dataset, tmp_path / "csv")
    from_csv = read_csvs(tmp_path / "csv")
    db = tmp_path / "crm.db"
    build_database(from_csv, db)
    loaded = read_dataset(db)
    assert loaded.table_sizes() == dataset.table_sizes()
    assert loaded.metadata["anchor_date"] == AS_OF.isoformat()
    won = run_query(db, "SELECT COUNT(*) AS n FROM opportunities WHERE stage = ?", (domain.WON_STAGE,))
    assert won["n"].iloc[0] == (dataset.opportunities["stage"] == domain.WON_STAGE).sum()


def test_read_csvs_reports_missing_files(tmp_path):
    with pytest.raises(FileNotFoundError, match="sales_reps.csv"):
        read_csvs(tmp_path)


def test_filters_by_region_and_unit_apply_to_every_table(dataset):
    f = DashboardFilters(date(2026, 9, 1), date(2026, 11, 30), regions=("South",), business_units=("SMB",))
    data = apply_filters(dataset, f, AS_OF)
    assert set(data.reps["region"]) <= {"South"}
    assert set(data.opportunities["region"]) <= {"South"}
    assert set(data.opportunities["business_unit"]) <= {"SMB"}
    assert set(data.activities["opportunity_id"]) <= set(data.opportunities["opportunity_id"])
    assert data.end == pd.Timestamp("2026-11-30 23:59:59")


def test_rep_filter(dataset):
    rep = dataset.reps["rep_id"].iloc[0]
    data = apply_filters(dataset, DashboardFilters(date(2026, 1, 1), date(2026, 11, 30), rep_ids=(rep,)), AS_OF)
    assert set(data.opportunities["owner_rep_id"]) == {rep}


def test_filters_reject_inverted_range():
    with pytest.raises(ValueError):
        DashboardFilters(date(2026, 12, 1), date(2026, 11, 1))
