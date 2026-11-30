# Enterprise CRM & Sales Analytics

A working sales-analytics dashboard for a B2B sales team: morning brief, opportunity pipeline,
agent execution, activity tracking and account pipeline, with global filters for period,
salesperson, region and business unit.

Built with **Python · Streamlit · Pandas · Plotly · SQLite**, on fully **synthetic data** for a
fictional company, *Helixa Cloud*.

[![tests](https://github.com/Kishore310121/enterprise-crm-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/Kishore310121/enterprise-crm-analytics/actions/workflows/tests.yml)

![Morning Brief](docs/screenshots/01_morning_brief.png)

> **About this project.** In my role as a Product Associate I work on CRM implementations on a
> low-code platform, including configuring sales dashboards with business stakeholders. This
> repository is an **independent re-build** of that kind of reporting, written from scratch in
> Python to show how the metrics, data model and filters work under the hood. It contains no
> employer or client code, data, screenshots or configuration. See
> [docs/case-study.md](docs/case-study.md) for the business context.

---

## Problem statement

Sales managers usually work with a CRM that stores everything but answers little. Each morning
they need to know:

- How much pipeline is open, and how much of it is realistic?
- Which demos are on today's calendar?
- Which deals are slipping: past their close date, gone quiet, or about to close?
- Which salespeople are active, and is that activity turning into bookings?
- Which accounts carry the most pipeline, and when were they last contacted?

## Business use case

| Persona | Question | Page |
|---|---|---|
| Sales manager | What needs my attention before the 10 am stand-up? | Morning Brief |
| Sales head | Is the funnel healthy? Are we winning, and why do we lose? | Opportunity Pipeline |
| Team lead | Who is doing the work, and who is converting it? | Agent Execution |
| Sales ops | What is the activity volume, mix, no-show rate and upcoming schedule? | Activity Tracking |
| Account owner | Which accounts have open pipeline and when did we last engage them? | Account Pipeline |

## Features

- **Morning Brief:** open and weighted pipeline, today's demos, a 7-day demo calendar, and a
  "needs attention" list where each flagged deal shows its reason: past expected close, no
  activity in 14+ days, or closing within 7 days.
- **Opportunity Pipeline:** stage funnel, bookings by month, pipeline by business unit and
  region, loss reasons, and a searchable deal list with CSV export.
- **Agent Execution:** team bookings against pro-rated quota, quota-attainment ranking, an
  effort-vs-outcome scatter, a full scorecard, and a per-salesperson drill-down.
- **Activity Tracking:** weekly activity by type, mix and attendance (no-shows), upcoming
  schedule, and a filterable activity log.
- **Account Pipeline:** account roll-up (open, weighted and lifetime-won value, last and next
  activity), search, status filter, and an Account 360 view.
- **Global filters:** period presets (30/90 days, QTD, YTD, 12 months, custom), region, business
  unit and salesperson. The salesperson list narrows to match the region and unit chosen.
- **Clear empty and loading states**, with configurable business rules in `.env`.

| | |
|---|---|
| ![Pipeline](docs/screenshots/02_opportunity_pipeline.png) | ![Agent Execution](docs/screenshots/03_agent_execution.png) |
| ![Activity Tracking](docs/screenshots/04_activity_tracking.png) | ![Account Pipeline](docs/screenshots/05_account_pipeline.png) |

## Architecture

```mermaid
flowchart LR
    G[data_generator.py<br/>seeded synthetic data] -->|CSV| S[(data/sample/*.csv)]
    S -->|build_database| DB[(SQLite<br/>crm.db)]
    DB -->|read_dataset| F[filters.py<br/>global filters]
    F --> M[metrics.py<br/>pure pandas functions]
    M --> C[charts.py<br/>Plotly figures]
    M --> V[views/*.py<br/>Streamlit pages]
    C --> V
```

The layers are kept separate on purpose:

| Layer | Responsibility | Depends on Streamlit? |
|---|---|---|
| `data_generator.py` | Deterministic synthetic reps, accounts, opportunities and activities | No |
| `database.py` | SQLite schema (PK/FK/CHECK constraints, indexes), atomic rebuild, typed reads | No |
| `filters.py` | One definition of what each filter means, applied to every table | No |
| `metrics.py` | Every KPI as a pure function, unit-tested | No |
| `charts.py` | Plotly builders with one visual style and fixed colours per entity | No |
| `ui.py`, `views/` | Layout, widgets, caching, empty states | Yes |

More detail: [docs/architecture.md](docs/architecture.md) ·
metric definitions: [docs/metric-definitions.md](docs/metric-definitions.md).

### Data model

```mermaid
erDiagram
    sales_reps ||--o{ accounts : owns
    sales_reps ||--o{ opportunities : owns
    accounts ||--o{ opportunities : has
    opportunities ||--o{ activities : logs
    sales_reps {
        text rep_id PK
        text region
        text business_unit
        real quarterly_quota
    }
    accounts {
        text account_id PK
        text owner_rep_id FK
        text account_status
    }
    opportunities {
        text opportunity_id PK
        text account_id FK
        text owner_rep_id FK
        text stage
        real amount
        date expected_close_date
        date closed_date
    }
    activities {
        text activity_id PK
        text opportunity_id FK
        text activity_type
        datetime activity_datetime
        text status
    }
```

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12 |
| UI | Streamlit 1.67 (multipage with `st.navigation`) |
| Data | Pandas, NumPy, SQLite |
| Charts | Plotly |
| Testing | pytest, Streamlit `AppTest` (headless page rendering), GitHub Actions |
| Tooling | python-dotenv, Playwright (screenshots only) |

## Project structure

```
enterprise-crm-analytics/
├── app.py                     # Streamlit entry point and navigation
├── crm_analytics/
│   ├── config.py              # settings from environment variables
│   ├── domain.py              # stages, units, regions, activity types
│   ├── data_generator.py      # seeded synthetic data + CSV read/write
│   ├── database.py            # SQLite schema, build, read
│   ├── filters.py             # global filter semantics
│   ├── metrics.py             # KPI functions (no UI code)
│   ├── charts.py              # Plotly figure builders
│   ├── ui.py                  # sidebar, caching, shared UI helpers
│   └── logging_setup.py
├── views/                     # one file per dashboard page
├── scripts/
│   ├── build_database.py      # CLI: load sample CSVs or regenerate data
│   └── take_screenshots.py    # README screenshots via Playwright
├── data/sample/               # committed synthetic CSVs + metadata.json
├── docs/                      # case study, architecture, metrics, SQL examples, screenshots
├── tests/                     # unit tests + headless page smoke tests
├── .env.example
└── requirements.txt / requirements-dev.txt
```

## Getting started

Requires Python 3.12.

```bash
git clone https://github.com/Kishore310121/enterprise-crm-analytics.git
cd enterprise-crm-analytics
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py
```

On the first run the app builds `data/crm.db` from the committed sample CSVs, then opens at
http://localhost:8501.

### Configuration

Copy `.env.example` to `.env` to override the defaults. No credentials are needed.

| Variable | Default | Purpose |
|---|---|---|
| `CRM_DB_PATH` | `data/crm.db` | SQLite file the dashboard reads |
| `CRM_SAMPLE_DATA_DIR` | `data/sample` | Folder with the sample CSVs |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `STALE_OPPORTUNITY_DAYS` | `14` | Days without activity before a deal counts as quiet |
| `CLOSING_SOON_DAYS` | `7` | Window for "closing soon" alerts |

### Regenerating the data

The sample data is anchored on 1 Dec 2026, so "today" in the dashboard is that date.
To generate a fresh dataset anchored on today:

```bash
python -m scripts.build_database --regenerate                 # anchor = today, seed 42
python -m scripts.build_database --regenerate --seed 7 --anchor-date 2026-12-01
```

## Sample data

`data/sample/` holds four related CSVs: 24 sales reps, 400 accounts, 1,200 opportunities and
about 8,500 activities. They are generated by `crm_analytics/data_generator.py`, which models:

- deal size, sales-cycle length and win rate per business unit
- deals moving through stages over their cycle, with about 12% slipping past their close date
- about 20% of open deals going quiet
- demos booked for deals in the Demo Scheduled stage, plus meeting no-shows

All names, companies and figures are invented, and email addresses use the reserved
`.example` domain.

## Testing

```bash
pip install -r requirements-dev.txt
pytest -q
```

There are 28 tests:
- **Metric unit tests** on small hand-built tables with known answers: KPIs, win rate, funnel,
  zero-filled months, attention rules, quota pro-rating, INR formatting.
- **Data tests**: deterministic generation, referential integrity, closed/open/scheduled date
  rules, and a CSV → SQLite → DataFrame round trip.
- **Filter tests**: semantics and validation.
- **Headless smoke tests** that render all five pages with Streamlit `AppTest` and check the
  empty state when no data matches the filters.

CI runs the suite on every push (`.github/workflows/tests.yml`).

## Future improvements

- Stage-history table to measure stage conversion and time-in-stage, not just a snapshot
- Forecast categories (commit / best case / pipeline) and forecast-vs-actual
- Role-based views, so a salesperson sees only their own book
- Swap SQLite for PostgreSQL and expose the metrics through a small FastAPI service
- Scheduled e-mail of the Morning Brief

## License

MIT. See [LICENSE](LICENSE).
