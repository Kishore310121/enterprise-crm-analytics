"""Global dashboard filters.

Semantics (shown to users in the sidebar too):
- Salesperson, region and business-unit filters apply to every table.
- The date range applies to *period* metrics: activities logged, deals created and
  deals closed within the range. Open pipeline is a snapshot as of the data date,
  because a pipeline snapshot is not a time series.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .data_generator import CRMDataset


@dataclass(frozen=True)
class DashboardFilters:
    start_date: date
    end_date: date
    rep_ids: tuple[str, ...] = field(default_factory=tuple)
    regions: tuple[str, ...] = field(default_factory=tuple)
    business_units: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.start_date > self.end_date:
            raise ValueError("Start date must be on or before end date")


@dataclass(frozen=True)
class FilteredData:
    reps: pd.DataFrame
    accounts: pd.DataFrame
    opportunities: pd.DataFrame
    activities: pd.DataFrame
    start: pd.Timestamp
    end: pd.Timestamp  # inclusive end-of-day
    as_of: pd.Timestamp

    @property
    def is_empty(self) -> bool:
        return self.opportunities.empty and self.activities.empty


def _keep(series: pd.Series, allowed: tuple[str, ...]) -> pd.Series:
    return series.isin(allowed) if allowed else pd.Series(True, index=series.index)


def apply_filters(dataset: CRMDataset, filters: DashboardFilters, as_of: date) -> FilteredData:
    reps = dataset.reps
    reps = reps[
        _keep(reps["rep_id"], filters.rep_ids)
        & _keep(reps["region"], filters.regions)
        & _keep(reps["business_unit"], filters.business_units)
    ]
    rep_ids = set(reps["rep_id"])

    opps = dataset.opportunities
    opps = opps[
        opps["owner_rep_id"].isin(rep_ids)
        & _keep(opps["region"], filters.regions)
        & _keep(opps["business_unit"], filters.business_units)
    ]

    accounts = dataset.accounts
    accounts = accounts[
        (accounts["owner_rep_id"].isin(rep_ids) | accounts["account_id"].isin(opps["account_id"]))
        & _keep(accounts["region"], filters.regions)
        & _keep(accounts["business_unit"], filters.business_units)
    ]

    activities = dataset.activities
    activities = activities[activities["opportunity_id"].isin(opps["opportunity_id"])]

    return FilteredData(
        reps=reps.reset_index(drop=True),
        accounts=accounts.reset_index(drop=True),
        opportunities=opps.reset_index(drop=True),
        activities=activities.reset_index(drop=True),
        start=pd.Timestamp(filters.start_date),
        end=pd.Timestamp(filters.end_date) + pd.Timedelta(hours=23, minutes=59, seconds=59),
        as_of=pd.Timestamp(as_of),
    )
