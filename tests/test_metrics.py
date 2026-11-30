import math

import pandas as pd
import pytest

from crm_analytics import domain, metrics
from tests.conftest import make_activities, make_opps

START = pd.Timestamp("2026-10-01")
END = pd.Timestamp("2026-11-30 23:59:59")


@pytest.fixture
def opps():
    return make_opps([
        {"opportunity_id": "O1", "stage": "Prospecting", "probability": 10, "amount": 100_000,
         "created_date": "2026-11-10", "expected_close_date": "2026-12-20"},
        {"opportunity_id": "O2", "stage": "Negotiation", "probability": 80, "amount": 500_000,
         "created_date": "2026-09-01", "expected_close_date": "2026-12-04"},
        {"opportunity_id": "O3", "stage": "Proposal", "probability": 60, "amount": 300_000,
         "created_date": "2026-08-01", "expected_close_date": "2026-11-15"},  # overdue
        {"opportunity_id": "O4", "stage": domain.WON_STAGE, "probability": 100, "amount": 200_000,
         "created_date": "2026-09-20", "expected_close_date": "2026-10-20", "closed_date": "2026-10-20"},
        {"opportunity_id": "O5", "stage": domain.LOST_STAGE, "probability": 0, "amount": 50_000,
         "created_date": "2026-10-05", "expected_close_date": "2026-11-05", "closed_date": "2026-11-05",
         "loss_reason": "Price"},
        {"opportunity_id": "O6", "stage": domain.WON_STAGE, "probability": 100, "amount": 999_000,
         "created_date": "2026-05-01", "expected_close_date": "2026-06-01", "closed_date": "2026-06-01"},  # outside
    ])


def test_pipeline_kpis(opps):
    k = metrics.pipeline_kpis(opps, START, END)
    assert k.open_count == 3
    assert k.open_value == 900_000
    assert k.weighted_value == pytest.approx(100_000 * 0.1 + 500_000 * 0.8 + 300_000 * 0.6)
    assert (k.won_count, k.lost_count) == (1, 1)  # O6 closed outside the period
    assert k.won_value == 200_000
    assert k.win_rate == pytest.approx(0.5)
    assert k.avg_cycle_days == 30
    assert k.new_count == 2 and k.new_pipeline_value == 150_000  # O1 and O5


def test_pipeline_kpis_with_no_closed_deals_has_no_win_rate(opps):
    k = metrics.pipeline_kpis(opps, pd.Timestamp("2026-12-02"), pd.Timestamp("2026-12-03"))
    assert k.win_rate is None and k.avg_won_deal is None and k.avg_cycle_days is None


def test_stage_funnel_keeps_every_open_stage_in_order(opps):
    funnel = metrics.stage_funnel(opps)
    assert funnel["stage"].tolist() == domain.OPEN_STAGES
    assert funnel.set_index("stage").loc["Qualification", "deals"] == 0
    assert funnel.set_index("stage").loc["Negotiation", "weighted_value"] == pytest.approx(400_000)


def test_monthly_bookings_zero_fills_empty_months(opps):
    out = metrics.monthly_bookings(opps, START, END)
    assert out["month"].dt.month.tolist() == [10, 11]
    assert out["won_value"].tolist() == [200_000, 0]


def test_attention_items_flags_each_reason(opps, as_of):
    acts = make_activities([
        {"activity_id": "A1", "opportunity_id": "O1", "activity_type": "Call",
         "activity_datetime": "2026-11-29 10:00", "status": domain.ACTIVITY_COMPLETED},
        {"activity_id": "A2", "opportunity_id": "O2", "activity_type": "Call",
         "activity_datetime": "2026-11-28 10:00", "status": domain.ACTIVITY_COMPLETED},
        {"activity_id": "A3", "opportunity_id": "O3", "activity_type": "Call",
         "activity_datetime": "2026-10-01 10:00", "status": domain.ACTIVITY_COMPLETED},
    ])
    flagged = metrics.attention_items(opps, acts, as_of, stale_days=14, closing_soon_days=7).set_index("opportunity_id")
    assert "O1" not in flagged.index  # active and not closing soon
    assert flagged.loc["O2", "reasons"] == "Closing within 7 days"
    assert "Past expected close date" in flagged.loc["O3", "reasons"]
    assert "No activity in 14+ days" in flagged.loc["O3", "reasons"]
    assert flagged.index.tolist() == ["O2", "O3"]  # largest amount first


def test_attention_items_uses_created_date_when_no_activity(opps, as_of):
    empty = make_activities([{"activity_id": "X", "opportunity_id": "none", "activity_type": "Call",
                              "activity_datetime": "2026-01-01", "status": domain.ACTIVITY_COMPLETED}])
    flagged = metrics.attention_items(opps, empty, as_of).set_index("opportunity_id")
    assert flagged.loc["O2", "days_since_activity"] == (as_of - pd.Timestamp("2026-09-01")).days


def test_scheduled_activity_does_not_count_as_engagement(opps, as_of):
    acts = make_activities([{"activity_id": "A1", "opportunity_id": "O3", "activity_type": "Demo",
                             "activity_datetime": "2026-12-01 11:00", "status": domain.ACTIVITY_SCHEDULED}])
    assert metrics.last_completed_activity(acts, as_of).empty
    assert metrics.next_scheduled_activity(acts, as_of).loc["O3"] == pd.Timestamp("2026-12-01 11:00")


def test_rep_scorecard_prorates_quota_and_handles_reps_without_deals(opps):
    reps = pd.DataFrame([
        {"rep_id": "REP-1", "rep_name": "A", "region": "North", "business_unit": "SMB", "quarterly_quota": 910_000},
        {"rep_id": "REP-2", "rep_name": "B", "region": "North", "business_unit": "SMB", "quarterly_quota": 910_000},
    ])
    acts = make_activities([
        {"activity_id": "A1", "opportunity_id": "O1", "activity_type": "Call",
         "activity_datetime": "2026-11-01 10:00", "status": domain.ACTIVITY_COMPLETED},
        {"activity_id": "A2", "opportunity_id": "O1", "activity_type": "Meeting",
         "activity_datetime": "2026-11-02 10:00", "status": domain.ACTIVITY_NO_SHOW},
    ])
    card = metrics.rep_scorecard(reps, opps, acts, START, END).set_index("rep_id")
    days = 61
    assert card.loc["REP-1", "period_quota"] == pytest.approx(910_000 * days / 91)
    assert card.loc["REP-1", "won_value"] == 200_000
    assert card.loc["REP-1", "calls"] == 1 and card.loc["REP-1", "no_shows"] == 1
    assert card.loc["REP-1", "win_rate"] == pytest.approx(0.5)
    assert card.loc["REP-2", "won_value"] == 0 and math.isnan(card.loc["REP-2", "win_rate"])


def test_activity_trend_is_zero_filled_by_type():
    acts = make_activities([
        {"activity_id": "A1", "opportunity_id": "O1", "activity_type": "Call",
         "activity_datetime": "2026-11-03 10:00", "status": domain.ACTIVITY_COMPLETED},
        {"activity_id": "A2", "opportunity_id": "O1", "activity_type": "Email",
         "activity_datetime": "2026-11-04 10:00", "status": domain.ACTIVITY_SCHEDULED},
    ])
    trend = metrics.activity_trend(acts, START, END)
    assert set(trend["activity_type"]) == set(domain.ACTIVITY_TYPES)
    assert trend["count"].sum() == 1  # scheduled activity is not "completed"


@pytest.mark.parametrize("value, expected", [
    (25_000_000, "₹2.50Cr"), (450_000, "₹4.5L"), (8_500, "₹8.5K"), (999, "₹999"), (None, "-"), (-200_000, "-₹2.0L"),
])
def test_format_inr(value, expected):
    assert metrics.format_inr(value) == expected
