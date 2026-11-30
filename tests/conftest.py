from datetime import date

import pandas as pd
import pytest

from crm_analytics.data_generator import GeneratorConfig, generate_dataset

AS_OF = date(2026, 12, 1)


@pytest.fixture(scope="session")
def dataset():
    """A small, deterministic dataset shared by tests."""
    return generate_dataset(GeneratorConfig(anchor_date=AS_OF, seed=7, n_reps=8, n_accounts=60,
                                            n_opportunities=200))


@pytest.fixture
def as_of():
    return pd.Timestamp(AS_OF)


def make_opps(rows):
    """Build an opportunities frame from minimal dicts, filling sensible defaults."""
    defaults = {
        "account_id": "ACC-1", "owner_rep_id": "REP-1", "business_unit": "SMB", "region": "North",
        "opportunity_type": "New Business", "lead_source": "Inbound", "probability": 10,
        "closed_date": pd.NaT, "loss_reason": None,
    }
    frame = pd.DataFrame([{**defaults, **row} for row in rows])
    for col in ("created_date", "expected_close_date", "closed_date"):
        frame[col] = pd.to_datetime(frame[col])
    frame["opportunity_name"] = frame["opportunity_id"]
    return frame


def make_activities(rows):
    defaults = {"account_id": "ACC-1", "rep_id": "REP-1", "duration_minutes": 15}
    frame = pd.DataFrame([{**defaults, **row} for row in rows])
    frame["activity_datetime"] = pd.to_datetime(frame["activity_datetime"])
    return frame
