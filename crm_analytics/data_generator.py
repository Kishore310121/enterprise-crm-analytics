"""Deterministic synthetic CRM data generator.

Produces four related tables - sales reps, accounts, opportunities and activities -
that behave like a real B2B sales pipeline: deals age through stages, some go stale,
some slip past their expected close date, and demos are booked on the calendar.

Every value is generated from a seeded random number generator, so the same seed and
anchor date always produce the same dataset. No real company or person is represented.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import domain
from .logging_setup import get_logger

log = get_logger(__name__)

FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Sneha", "Arjun", "Kavya", "Rahul", "Meera",
    "Karthik", "Divya", "Siddharth", "Pooja", "Nikhil", "Ishita", "Varun", "Neha", "Aditya", "Riya",
    "Manish", "Shreya", "Harish", "Tanvi", "Deepak", "Lakshmi", "Suresh", "Nandini", "Gaurav", "Aisha",
]
LAST_NAMES = [
    "Sharma", "Iyer", "Reddy", "Nair", "Patel", "Gupta", "Menon", "Rao", "Das", "Kulkarni",
    "Singh", "Joshi", "Bose", "Pillai", "Mehta", "Banerjee", "Shetty", "Verma", "Chopra", "Krishnan",
]
ACCOUNT_PREFIXES = [
    "Apex", "Zenith", "Nimbus", "Vertex", "Orion", "Sapphire", "Crescent", "Summit", "Pinnacle",
    "Evergreen", "Horizon", "Quantum", "Bluepeak", "Silverline", "Redwood", "Northstar", "Trident",
    "Lotus", "Monsoon", "Saffron", "Indigo", "Granite", "Falcon", "Meridian", "Cobalt",
]
INDUSTRY_WORDS = {
    "Manufacturing": ["Industries", "Engineering", "Fabricators"],
    "Logistics": ["Logistics", "Freight", "Movers"],
    "Retail": ["Retail", "Mart", "Stores"],
    "Facilities Management": ["Facility Services", "Property Care", "Estates"],
    "Telecom": ["Telecom", "Networks", "Connect"],
    "Utilities": ["Power", "Energy", "Utilities"],
    "Construction": ["Infra", "Builders", "Constructions"],
    "Healthcare Services": ["Diagnostics", "Care Services", "MedEquip"],
    "Hospitality": ["Hotels", "Hospitality", "Resorts"],
    "Education": ["Learning", "Academies", "EduServices"],
}

# Per business unit: (median deal size in INR, median sales-cycle days, win rate, quarterly quota per rep)
BU_PROFILE = {
    "SMB": (150_000, 28, 0.34, 2_500_000),
    "Mid-Market": (600_000, 45, 0.28, 6_000_000),
    "Enterprise": (2_500_000, 80, 0.22, 15_000_000),
    "Partner Channel": (400_000, 40, 0.30, 4_000_000),
}


@dataclass(frozen=True)
class GeneratorConfig:
    anchor_date: date
    seed: int = 42
    n_reps: int = 24
    n_accounts: int = 400
    n_opportunities: int = 1200
    history_days: int = 365


@dataclass
class CRMDataset:
    reps: pd.DataFrame
    accounts: pd.DataFrame
    opportunities: pd.DataFrame
    activities: pd.DataFrame
    metadata: dict

    def table_sizes(self) -> dict[str, int]:
        return {
            "reps": len(self.reps),
            "accounts": len(self.accounts),
            "opportunities": len(self.opportunities),
            "activities": len(self.activities),
        }


def _business_time(rng: np.random.Generator, day: date) -> datetime:
    """A timestamp during working hours (09:00-18:30) on the given day."""
    minutes = int(rng.integers(9 * 60, 18 * 60 + 31))
    return datetime.combine(day, datetime.min.time()) + timedelta(minutes=minutes)


def _generate_reps(cfg: GeneratorConfig, rng: np.random.Generator) -> pd.DataFrame:
    names = rng.permutation([f"{f} {l}" for f in FIRST_NAMES for l in LAST_NAMES])
    managers = {region: names[i] for i, region in enumerate(domain.REGIONS)}
    rows = []
    for i in range(cfg.n_reps):
        region = domain.REGIONS[i % len(domain.REGIONS)]
        bu = domain.BUSINESS_UNITS[(i // len(domain.REGIONS)) % len(domain.BUSINESS_UNITS)]
        name = str(names[len(domain.REGIONS) + i])
        rows.append({
            "rep_id": f"REP-{i + 1:03d}",
            "rep_name": name,
            "email": name.lower().replace(" ", ".") + "@helixa.example",
            "region": region,
            "business_unit": bu,
            "manager_name": str(managers[region]),
            "hire_date": cfg.anchor_date - timedelta(days=int(rng.integers(120, 1500))),
            "quarterly_quota": BU_PROFILE[bu][3],
        })
    return pd.DataFrame(rows)


def _generate_accounts(cfg: GeneratorConfig, rng: np.random.Generator, reps: pd.DataFrame) -> pd.DataFrame:
    rows, used_names = [], set()
    for i in range(cfg.n_accounts):
        owner = reps.iloc[int(rng.integers(len(reps)))]
        industry = str(rng.choice(domain.INDUSTRIES))
        for _ in range(50):
            name = f"{rng.choice(ACCOUNT_PREFIXES)} {rng.choice(INDUSTRY_WORDS[industry])}"
            if name not in used_names:
                break
            name = f"{name} {owner['region']}"
            if name not in used_names:
                break
        used_names.add(name)
        rows.append({
            "account_id": f"ACC-{i + 1:04d}",
            "account_name": name,
            "industry": industry,
            "city": str(rng.choice(domain.CITIES_BY_REGION[owner["region"]])),
            "region": owner["region"],
            "business_unit": owner["business_unit"],
            "owner_rep_id": owner["rep_id"],
            "employee_count": int(rng.choice([25, 60, 150, 400, 1200, 5000])),
            "created_date": cfg.anchor_date - timedelta(days=int(rng.integers(30, 730))),
        })
    return pd.DataFrame(rows)


def _open_stage(progress: float) -> str:
    if progress < 0.2:
        return "Prospecting"
    if progress < 0.4:
        return "Qualification"
    if progress < 0.6:
        return "Demo Scheduled"
    if progress < 0.8:
        return "Proposal"
    return "Negotiation"


def _generate_opportunities(cfg: GeneratorConfig, rng: np.random.Generator, reps: pd.DataFrame,
                            accounts: pd.DataFrame) -> pd.DataFrame:
    reps_by_region = {r: reps[reps["region"] == r]["rep_id"].tolist() for r in domain.REGIONS}
    rows = []
    for i in range(cfg.n_opportunities):
        account = accounts.iloc[int(rng.integers(len(accounts)))]
        bu = account["business_unit"]
        median_amount, median_cycle, win_rate, _ = BU_PROFILE[bu]
        owner = account["owner_rep_id"] if rng.random() < 0.85 else str(rng.choice(reps_by_region[account["region"]]))

        # recent months carry more new deals than older ones
        age_days = int(cfg.history_days * (1 - rng.power(2.2)))
        created = cfg.anchor_date - timedelta(days=age_days)
        cycle = max(7, int(rng.lognormal(np.log(median_cycle), 0.45)))
        amount = round(float(rng.lognormal(np.log(median_amount), 0.55)), -3)
        opp_type = str(rng.choice(domain.OPPORTUNITY_TYPES, p=[0.6, 0.25, 0.15]))
        source = str(rng.choice(domain.LEAD_SOURCES, p=[0.3, 0.3, 0.15, 0.15, 0.1]))

        closes_on = created + timedelta(days=cycle)
        if closes_on <= cfg.anchor_date:
            won = rng.random() < win_rate
            stage = domain.WON_STAGE if won else domain.LOST_STAGE
            closed_date = closes_on
            expected_close = closes_on
            loss_reason = None if won else str(rng.choice(domain.LOSS_REASONS))
        else:
            stage = _open_stage(age_days / cycle)
            closed_date = None
            expected_close = closes_on
            loss_reason = None
            if rng.random() < 0.12:  # deal slipped: expected close date already passed
                expected_close = cfg.anchor_date - timedelta(days=int(rng.integers(1, 30)))

        rows.append({
            "opportunity_id": f"OPP-{i + 1:05d}",
            "opportunity_name": f"{account['account_name']} - {opp_type}",
            "account_id": account["account_id"],
            "owner_rep_id": owner,
            "business_unit": bu,
            "region": account["region"],
            "opportunity_type": opp_type,
            "lead_source": source,
            "stage": stage,
            "probability": domain.STAGE_PROBABILITY[stage],
            "amount": amount,
            "created_date": created,
            "expected_close_date": expected_close,
            "closed_date": closed_date,
            "loss_reason": loss_reason,
        })
    return pd.DataFrame(rows)


def _activity_row(rng, counter, opp, activity_type, when: datetime, status: str) -> dict:
    duration = {"Call": 15, "Email": 0, "Meeting": 45, "Demo": 60, "Follow-up": 10}[activity_type]
    if status == domain.ACTIVITY_COMPLETED and activity_type in ("Call", "Meeting", "Demo"):
        duration = int(duration * rng.uniform(0.6, 1.6))
    return {
        "activity_id": f"ACT-{counter:06d}",
        "opportunity_id": opp["opportunity_id"],
        "account_id": opp["account_id"],
        "rep_id": opp["owner_rep_id"],
        "activity_type": activity_type,
        "activity_datetime": when,
        "status": status,
        "duration_minutes": duration,
    }


def _generate_activities(cfg: GeneratorConfig, rng: np.random.Generator, opps: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    counter = 1
    past_types = ["Call", "Email", "Meeting", "Follow-up"]
    for _, opp in opps.iterrows():
        start = opp["created_date"]
        is_open = opp["stage"] in domain.OPEN_STAGES
        end = cfg.anchor_date if is_open else opp["closed_date"]
        # roughly 20% of open deals have gone quiet for a few weeks
        if is_open and rng.random() < 0.2:
            end = max(start, cfg.anchor_date - timedelta(days=int(rng.integers(15, 45))))
        span = max(1, (end - start).days)

        n_past = max(1, int(rng.poisson(span / 6)))
        for _ in range(min(n_past, 25)):
            day = start + timedelta(days=int(rng.integers(0, span + 1)))
            if day > cfg.anchor_date - timedelta(days=1) and is_open:
                day = cfg.anchor_date - timedelta(days=1)
            kind = str(rng.choice(past_types, p=[0.4, 0.35, 0.15, 0.10]))
            status = domain.ACTIVITY_NO_SHOW if kind == "Meeting" and rng.random() < 0.08 else domain.ACTIVITY_COMPLETED
            rows.append(_activity_row(rng, counter, opp, kind, _business_time(rng, day), status))
            counter += 1

        stage_index = domain.ALL_STAGES.index(opp["stage"])
        reached_demo = opp["stage"] == domain.WON_STAGE or (is_open and stage_index >= 3) or (
            opp["stage"] == domain.LOST_STAGE and rng.random() < 0.5)
        if reached_demo:  # deals past the demo stage had a demo
            day = start + timedelta(days=int(rng.integers(0, span + 1)))
            day = min(day, cfg.anchor_date - timedelta(days=1))
            status = domain.ACTIVITY_NO_SHOW if rng.random() < 0.06 else domain.ACTIVITY_COMPLETED
            rows.append(_activity_row(rng, counter, opp, "Demo", _business_time(rng, day), status))
            counter += 1

        if is_open:
            upcoming = []
            if opp["stage"] == "Demo Scheduled":
                upcoming.append(("Demo", int(rng.integers(0, 6))))
            if rng.random() < 0.45:
                upcoming.append((str(rng.choice(["Call", "Meeting", "Follow-up"])), int(rng.integers(0, 10))))
            for kind, offset in upcoming:
                when = _business_time(rng, cfg.anchor_date + timedelta(days=offset))
                rows.append(_activity_row(rng, counter, opp, kind, when, domain.ACTIVITY_SCHEDULED))
                counter += 1
    return pd.DataFrame(rows)


def _finalise_accounts(accounts: pd.DataFrame, opps: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    won_accounts = set(opps.loc[opps["stage"] == domain.WON_STAGE, "account_id"])
    status = np.where(accounts["account_id"].isin(won_accounts), "Customer", "Prospect")
    churned = (status == "Customer") & (rng.random(len(accounts)) < 0.06)
    status = np.where(churned, "Churned", status)
    return accounts.assign(account_status=status)


def generate_dataset(cfg: GeneratorConfig) -> CRMDataset:
    rng = np.random.default_rng(cfg.seed)
    reps = _generate_reps(cfg, rng)
    accounts = _generate_accounts(cfg, rng, reps)
    opps = _generate_opportunities(cfg, rng, reps, accounts)
    activities = _generate_activities(cfg, rng, opps)
    accounts = _finalise_accounts(accounts, opps, rng)
    metadata = {
        "company": domain.COMPANY_NAME,
        "anchor_date": cfg.anchor_date.isoformat(),
        "seed": cfg.seed,
        "generated_at": datetime.now().replace(microsecond=0).isoformat(),
        "note": "Synthetic data. No real company, person or customer record is represented.",
    }
    dataset = CRMDataset(reps, accounts, opps, activities, metadata)
    log.info("Generated dataset anchored on %s: %s", cfg.anchor_date, dataset.table_sizes())
    return dataset


def write_csvs(dataset: CRMDataset, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset.reps.to_csv(out_dir / "sales_reps.csv", index=False)
    dataset.accounts.to_csv(out_dir / "accounts.csv", index=False)
    dataset.opportunities.to_csv(out_dir / "opportunities.csv", index=False)
    dataset.activities.to_csv(out_dir / "activities.csv", index=False)
    (out_dir / "metadata.json").write_text(json.dumps(dataset.metadata, indent=2), encoding="utf-8")
    log.info("Wrote sample CSVs to %s", out_dir)


def read_csvs(in_dir: Path) -> CRMDataset:
    required = ["sales_reps.csv", "accounts.csv", "opportunities.csv", "activities.csv", "metadata.json"]
    missing = [name for name in required if not (in_dir / name).exists()]
    if missing:
        raise FileNotFoundError(f"Sample data incomplete in {in_dir}; missing: {', '.join(missing)}")
    return CRMDataset(
        reps=pd.read_csv(in_dir / "sales_reps.csv", parse_dates=["hire_date"]),
        accounts=pd.read_csv(in_dir / "accounts.csv", parse_dates=["created_date"]),
        opportunities=pd.read_csv(
            in_dir / "opportunities.csv",
            parse_dates=["created_date", "expected_close_date", "closed_date"],
        ),
        activities=pd.read_csv(in_dir / "activities.csv", parse_dates=["activity_datetime"]),
        metadata=json.loads((in_dir / "metadata.json").read_text(encoding="utf-8")),
    )
