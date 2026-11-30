"""Sales metrics as pure functions over pandas DataFrames.

Nothing here touches Streamlit or the database, so every metric is unit-testable.
Definitions are documented in docs/metric-definitions.md.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import domain

DAYS_PER_QUARTER = 91


# ---------------------------------------------------------------- helpers
def open_opportunities(opps: pd.DataFrame) -> pd.DataFrame:
    return opps[opps["stage"].isin(domain.OPEN_STAGES)]


def closed_in_period(opps: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    closed = opps[opps["stage"].isin(domain.CLOSED_STAGES)]
    return closed[closed["closed_date"].between(start, end)]


def created_in_period(opps: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    return opps[opps["created_date"].between(start, end)]


def activities_in_period(activities: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    return activities[activities["activity_datetime"].between(start, end)]


def safe_ratio(numerator: float, denominator: float) -> float | None:
    return None if not denominator else numerator / denominator


def format_inr(value: float | None) -> str:
    """Compact Indian notation: ₹1.2Cr, ₹45.0L, ₹8.5K."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1e7:
        return f"{sign}{domain.CURRENCY_SYMBOL}{value / 1e7:.2f}Cr"
    if value >= 1e5:
        return f"{sign}{domain.CURRENCY_SYMBOL}{value / 1e5:.1f}L"
    if value >= 1e3:
        return f"{sign}{domain.CURRENCY_SYMBOL}{value / 1e3:.1f}K"
    return f"{sign}{domain.CURRENCY_SYMBOL}{value:,.0f}"


def format_pct(value: float | None) -> str:
    return "-" if value is None else f"{value:.0%}"


# ---------------------------------------------------------------- KPIs
@dataclass(frozen=True)
class PipelineKPIs:
    open_count: int
    open_value: float
    weighted_value: float
    new_pipeline_value: float
    new_count: int
    won_count: int
    won_value: float
    lost_count: int
    win_rate: float | None
    avg_won_deal: float | None
    avg_cycle_days: float | None


def pipeline_kpis(opps: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> PipelineKPIs:
    open_ = open_opportunities(opps)
    closed = closed_in_period(opps, start, end)
    won = closed[closed["stage"] == domain.WON_STAGE]
    lost = closed[closed["stage"] == domain.LOST_STAGE]
    created = created_in_period(opps, start, end)
    cycle = (won["closed_date"] - won["created_date"]).dt.days
    return PipelineKPIs(
        open_count=len(open_),
        open_value=float(open_["amount"].sum()),
        weighted_value=float((open_["amount"] * open_["probability"] / 100).sum()),
        new_pipeline_value=float(created["amount"].sum()),
        new_count=len(created),
        won_count=len(won),
        won_value=float(won["amount"].sum()),
        lost_count=len(lost),
        win_rate=safe_ratio(len(won), len(won) + len(lost)),
        avg_won_deal=float(won["amount"].mean()) if len(won) else None,
        avg_cycle_days=float(cycle.mean()) if len(won) else None,
    )


# ---------------------------------------------------------------- pipeline
def stage_funnel(opps: pd.DataFrame) -> pd.DataFrame:
    """Open pipeline by stage, in stage order, including empty stages."""
    open_ = open_opportunities(opps)
    grouped = open_.groupby("stage").agg(deals=("opportunity_id", "count"), value=("amount", "sum"))
    funnel = grouped.reindex(domain.OPEN_STAGES, fill_value=0).reset_index()
    funnel["weighted_value"] = funnel["value"] * funnel["stage"].map(domain.STAGE_PROBABILITY) / 100
    return funnel


def pipeline_by(opps: pd.DataFrame, dimension: str) -> pd.DataFrame:
    open_ = open_opportunities(opps)
    out = (open_.groupby(dimension)
           .agg(deals=("opportunity_id", "count"), value=("amount", "sum"))
           .sort_values("value", ascending=False)
           .reset_index())
    return out


def monthly_bookings(opps: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Won value and deal count per calendar month, with empty months kept as zero."""
    won = closed_in_period(opps, start, end)
    won = won[won["stage"] == domain.WON_STAGE]
    months = pd.period_range(start.to_period("M"), end.to_period("M"), freq="M")
    grouped = won.groupby(won["closed_date"].dt.to_period("M")).agg(
        won_value=("amount", "sum"), won_deals=("opportunity_id", "count"))
    out = grouped.reindex(months, fill_value=0).rename_axis("month").reset_index()
    out["month"] = out["month"].dt.to_timestamp()
    return out


def loss_reasons(opps: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    lost = closed_in_period(opps, start, end)
    lost = lost[lost["stage"] == domain.LOST_STAGE]
    return (lost.groupby("loss_reason").agg(deals=("opportunity_id", "count"), value=("amount", "sum"))
            .sort_values("deals", ascending=False).reset_index())


# ---------------------------------------------------------------- activity
def last_completed_activity(activities: pd.DataFrame, as_of: pd.Timestamp) -> pd.Series:
    """Latest completed activity timestamp per opportunity, up to the as-of date."""
    done = activities[(activities["status"] == domain.ACTIVITY_COMPLETED)
                      & (activities["activity_datetime"] < as_of)]
    return done.groupby("opportunity_id")["activity_datetime"].max()


def next_scheduled_activity(activities: pd.DataFrame, as_of: pd.Timestamp) -> pd.Series:
    upcoming = activities[(activities["status"] == domain.ACTIVITY_SCHEDULED)
                          & (activities["activity_datetime"] >= as_of)]
    return upcoming.groupby("opportunity_id")["activity_datetime"].min()


def demos_between(activities: pd.DataFrame, opps: pd.DataFrame, reps: pd.DataFrame, accounts: pd.DataFrame,
                  start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Demo calendar with account, rep and deal context, sorted by time."""
    demos = activities[(activities["activity_type"] == "Demo")
                       & activities["activity_datetime"].between(start, end)]
    out = (demos
           .merge(opps[["opportunity_id", "opportunity_name", "stage", "amount"]], on="opportunity_id", how="left")
           .merge(accounts[["account_id", "account_name", "city"]], on="account_id", how="left")
           .merge(reps[["rep_id", "rep_name"]], on="rep_id", how="left")
           .sort_values("activity_datetime"))
    return out[["activity_datetime", "account_name", "city", "opportunity_name", "stage", "amount",
                "rep_name", "status"]].reset_index(drop=True)


def activity_trend(activities: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp,
                   freq: str = "W-MON") -> pd.DataFrame:
    """Completed activities per period and type (long format, zero-filled)."""
    done = activities_in_period(activities, start, end)
    done = done[done["status"] == domain.ACTIVITY_COMPLETED]
    if done.empty:
        return pd.DataFrame(columns=["period", "activity_type", "count"])
    grouped = (done.groupby([pd.Grouper(key="activity_datetime", freq=freq, label="left", closed="left"),
                             "activity_type"]).size().unstack(fill_value=0))
    grouped = grouped.reindex(columns=domain.ACTIVITY_TYPES, fill_value=0)
    out = grouped.stack().rename("count").reset_index()
    return out.rename(columns={"activity_datetime": "period"})


def activity_mix(activities: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    period = activities_in_period(activities, start, end)
    period = period[period["status"] != domain.ACTIVITY_SCHEDULED]
    table = pd.crosstab(period["activity_type"], period["status"])
    for col in (domain.ACTIVITY_COMPLETED, domain.ACTIVITY_NO_SHOW):
        if col not in table.columns:
            table[col] = 0
    table = table.reindex(domain.ACTIVITY_TYPES, fill_value=0)[[domain.ACTIVITY_COMPLETED, domain.ACTIVITY_NO_SHOW]]
    return table.reset_index().rename_axis(None, axis=1)


# ---------------------------------------------------------------- attention list
def attention_items(opps: pd.DataFrame, activities: pd.DataFrame, as_of: pd.Timestamp,
                    stale_days: int = 14, closing_soon_days: int = 7) -> pd.DataFrame:
    """Open deals that need a rep's attention today, with every reason that applies."""
    open_ = open_opportunities(opps).copy()
    if open_.empty:
        return open_.assign(reasons=pd.Series(dtype=str), days_since_activity=pd.Series(dtype=float))
    last = last_completed_activity(activities, as_of)
    open_["last_activity"] = open_["opportunity_id"].map(last)
    reference = open_["last_activity"].fillna(open_["created_date"])
    open_["days_since_activity"] = (as_of - reference).dt.days

    overdue = open_["expected_close_date"] < as_of
    stale = open_["days_since_activity"] > stale_days
    closing = (~overdue
               & (open_["expected_close_date"] <= as_of + pd.Timedelta(days=closing_soon_days))
               & open_["stage"].isin(["Proposal", "Negotiation"]))

    reasons = pd.DataFrame({
        "Past expected close date": overdue,
        f"No activity in {stale_days}+ days": stale,
        f"Closing within {closing_soon_days} days": closing,
    })
    open_["reasons"] = reasons.apply(lambda row: ", ".join(row.index[row.values]), axis=1)
    flagged = open_[open_["reasons"] != ""]
    # most money at risk first
    return flagged.sort_values(["amount"], ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- reps
def rep_scorecard(reps: pd.DataFrame, opps: pd.DataFrame, activities: pd.DataFrame,
                  start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """One row per rep: execution (activity) and outcome (pipeline, bookings, quota) metrics."""
    period_acts = activities_in_period(activities, start, end)
    done = period_acts[period_acts["status"] == domain.ACTIVITY_COMPLETED]
    act_counts = done.pivot_table(index="rep_id", columns="activity_type", values="activity_id",
                                  aggfunc="count", fill_value=0)
    act_counts = act_counts.reindex(columns=domain.ACTIVITY_TYPES, fill_value=0)
    no_shows = period_acts[period_acts["status"] == domain.ACTIVITY_NO_SHOW].groupby("rep_id").size()

    open_ = open_opportunities(opps).groupby("owner_rep_id")["amount"].sum()
    closed = closed_in_period(opps, start, end)
    won = closed[closed["stage"] == domain.WON_STAGE].groupby("owner_rep_id")["amount"].agg(["sum", "count"])
    lost = closed[closed["stage"] == domain.LOST_STAGE].groupby("owner_rep_id").size()
    created = created_in_period(opps, start, end).groupby("owner_rep_id").size()

    days = (end.normalize() - start.normalize()).days + 1
    card = reps[["rep_id", "rep_name", "region", "business_unit", "quarterly_quota"]].set_index("rep_id")
    card["activities"] = act_counts.sum(axis=1).reindex(card.index, fill_value=0)
    for kind in domain.ACTIVITY_TYPES:
        card[kind.lower().replace("-", "_") + "s"] = act_counts[kind].reindex(card.index, fill_value=0)
    card["no_shows"] = no_shows.reindex(card.index, fill_value=0)
    card["deals_created"] = created.reindex(card.index, fill_value=0)
    card["open_pipeline"] = open_.reindex(card.index, fill_value=0.0)
    card["won_value"] = won["sum"].reindex(card.index, fill_value=0.0) if not won.empty else 0.0
    card["won_deals"] = won["count"].reindex(card.index, fill_value=0) if not won.empty else 0
    card["lost_deals"] = lost.reindex(card.index, fill_value=0)
    decided = card["won_deals"] + card["lost_deals"]
    card["win_rate"] = np.where(decided > 0, card["won_deals"] / decided.where(decided > 0, 1), np.nan)
    card["period_quota"] = card["quarterly_quota"] * days / DAYS_PER_QUARTER
    card["quota_attainment"] = card["won_value"] / card["period_quota"]
    card = card.drop(columns=["quarterly_quota"])
    return card.reset_index().sort_values("won_value", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- accounts
def account_pipeline(accounts: pd.DataFrame, opps: pd.DataFrame, activities: pd.DataFrame,
                     reps: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Account-level roll-up: open pipeline, lifetime bookings and engagement recency."""
    open_ = open_opportunities(opps)
    open_agg = open_.groupby("account_id").agg(
        open_deals=("opportunity_id", "count"),
        open_value=("amount", "sum"),
        weighted_value=("amount", lambda s: float((s * open_.loc[s.index, "probability"] / 100).sum())),
    )
    won = opps[opps["stage"] == domain.WON_STAGE].groupby("account_id")["amount"].sum().rename("lifetime_won")
    done = activities[(activities["status"] == domain.ACTIVITY_COMPLETED) & (activities["activity_datetime"] < as_of)]
    last = done.groupby("account_id")["activity_datetime"].max().rename("last_activity")
    upcoming = activities[(activities["status"] == domain.ACTIVITY_SCHEDULED)
                          & (activities["activity_datetime"] >= as_of)]
    nxt = upcoming.groupby("account_id")["activity_datetime"].min().rename("next_activity")

    out = (accounts.set_index("account_id")
           .join([open_agg, won, last, nxt])
           .reset_index()
           .merge(reps[["rep_id", "rep_name"]], left_on="owner_rep_id", right_on="rep_id", how="left")
           .drop(columns=["rep_id"]))
    out[["open_deals"]] = out[["open_deals"]].fillna(0).astype(int)
    out[["open_value", "weighted_value", "lifetime_won"]] = out[
        ["open_value", "weighted_value", "lifetime_won"]].fillna(0.0)
    out["days_since_activity"] = (as_of - out["last_activity"]).dt.days
    return out.sort_values("open_value", ascending=False).reset_index(drop=True)
