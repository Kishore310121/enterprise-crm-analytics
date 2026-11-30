"""SQLite persistence: schema, loading and reading the CRM tables."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pandas as pd

from .data_generator import CRMDataset
from .logging_setup import get_logger

log = get_logger(__name__)

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sales_reps (
    rep_id           TEXT PRIMARY KEY,
    rep_name         TEXT NOT NULL,
    email            TEXT NOT NULL UNIQUE,
    region           TEXT NOT NULL,
    business_unit    TEXT NOT NULL,
    manager_name     TEXT NOT NULL,
    hire_date        TEXT NOT NULL,
    quarterly_quota  REAL NOT NULL CHECK (quarterly_quota > 0)
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id      TEXT PRIMARY KEY,
    account_name    TEXT NOT NULL UNIQUE,
    industry        TEXT NOT NULL,
    city            TEXT NOT NULL,
    region          TEXT NOT NULL,
    business_unit   TEXT NOT NULL,
    owner_rep_id    TEXT NOT NULL REFERENCES sales_reps(rep_id),
    employee_count  INTEGER,
    created_date    TEXT NOT NULL,
    account_status  TEXT NOT NULL CHECK (account_status IN ('Prospect', 'Customer', 'Churned'))
);

CREATE TABLE IF NOT EXISTS opportunities (
    opportunity_id       TEXT PRIMARY KEY,
    opportunity_name     TEXT NOT NULL,
    account_id           TEXT NOT NULL REFERENCES accounts(account_id),
    owner_rep_id         TEXT NOT NULL REFERENCES sales_reps(rep_id),
    business_unit        TEXT NOT NULL,
    region               TEXT NOT NULL,
    opportunity_type     TEXT NOT NULL,
    lead_source          TEXT NOT NULL,
    stage                TEXT NOT NULL,
    probability          INTEGER NOT NULL CHECK (probability BETWEEN 0 AND 100),
    amount               REAL NOT NULL CHECK (amount >= 0),
    created_date         TEXT NOT NULL,
    expected_close_date  TEXT NOT NULL,
    closed_date          TEXT,
    loss_reason          TEXT
);

CREATE TABLE IF NOT EXISTS activities (
    activity_id        TEXT PRIMARY KEY,
    opportunity_id     TEXT NOT NULL REFERENCES opportunities(opportunity_id),
    account_id         TEXT NOT NULL REFERENCES accounts(account_id),
    rep_id             TEXT NOT NULL REFERENCES sales_reps(rep_id),
    activity_type      TEXT NOT NULL,
    activity_datetime  TEXT NOT NULL,
    status             TEXT NOT NULL,
    duration_minutes   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS metadata (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_opp_owner   ON opportunities(owner_rep_id);
CREATE INDEX IF NOT EXISTS ix_opp_account ON opportunities(account_id);
CREATE INDEX IF NOT EXISTS ix_opp_stage   ON opportunities(stage);
CREATE INDEX IF NOT EXISTS ix_act_opp     ON activities(opportunity_id);
CREATE INDEX IF NOT EXISTS ix_act_rep_dt  ON activities(rep_id, activity_datetime);
"""

# insert order respects foreign keys
TABLE_ORDER = ["sales_reps", "accounts", "opportunities", "activities"]

DATE_COLUMNS = {
    "sales_reps": ["hire_date"],
    "accounts": ["created_date"],
    "opportunities": ["created_date", "expected_close_date", "closed_date"],
    "activities": ["activity_datetime"],
}


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _frames(dataset: CRMDataset) -> dict[str, pd.DataFrame]:
    return {
        "sales_reps": dataset.reps,
        "accounts": dataset.accounts,
        "opportunities": dataset.opportunities,
        "activities": dataset.activities,
    }


def _to_sql_ready(df: pd.DataFrame, date_cols: list[str]) -> pd.DataFrame:
    """Store dates as ISO-8601 text, which is the SQLite convention."""
    out = df.copy()
    for col in date_cols:
        values = pd.to_datetime(out[col])
        fmt = "%Y-%m-%d %H:%M:%S" if col.endswith("datetime") else "%Y-%m-%d"
        out[col] = values.dt.strftime(fmt).where(values.notna(), None)
    return out


def build_database(dataset: CRMDataset, db_path: Path) -> None:
    """(Re)create the SQLite database from a dataset in a single transaction."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_suffix(".tmp")
    tmp_path.unlink(missing_ok=True)
    with connect(tmp_path) as conn:
        conn.executescript(SCHEMA)
        for table in TABLE_ORDER:
            frame = _to_sql_ready(_frames(dataset)[table], DATE_COLUMNS[table])
            frame.to_sql(table, conn, if_exists="append", index=False)
        conn.executemany(
            "INSERT INTO metadata(key, value) VALUES (?, ?)",
            [(k, json.dumps(v)) for k, v in dataset.metadata.items()],
        )
        problems = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise ValueError(f"Foreign key violations while loading data: {problems[:5]}")
    tmp_path.replace(db_path)  # swap in only after a successful build
    log.info("Built database %s with %s", db_path, dataset.table_sizes())


def read_table(db_path: Path, table: str) -> pd.DataFrame:
    if table not in DATE_COLUMNS:
        raise ValueError(f"Unknown table {table!r}")
    with connect(db_path) as conn:
        df = pd.read_sql_query(f"SELECT * FROM {table}", conn)  # table name is whitelisted above
    for col in DATE_COLUMNS[table]:
        df[col] = pd.to_datetime(df[col])
    return df


def read_metadata(db_path: Path) -> dict:
    with connect(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM metadata").fetchall()
    return {key: json.loads(value) for key, value in rows}


def read_dataset(db_path: Path) -> CRMDataset:
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}. Run: python -m scripts.build_database")
    return CRMDataset(
        reps=read_table(db_path, "sales_reps"),
        accounts=read_table(db_path, "accounts"),
        opportunities=read_table(db_path, "opportunities"),
        activities=read_table(db_path, "activities"),
        metadata=read_metadata(db_path),
    )


def run_query(db_path: Path, sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a read-only parameterised query (used by docs/sql_examples.sql and tests)."""
    with connect(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)
