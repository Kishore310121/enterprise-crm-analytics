# Architecture notes

## Request flow

1. `streamlit run app.py` runs `app.py` on every interaction.
2. `ui.init_context()`:
   - loads settings from the environment (`config.py`)
   - builds `data/crm.db` from `data/sample/*.csv` if it doesn't exist yet
   - reads the four tables into DataFrames, cached with `st.cache_data` and keyed on the
     database file's modified time, so a rebuild invalidates the cache automatically
   - renders the sidebar filters and applies them once (`filters.apply_filters`)
   - stores the result in `st.session_state` as an `AppContext`
3. `st.navigation` runs the selected page in `views/`. Each page reads the shared context, calls
   functions in `metrics.py` and renders tables and `charts.py` figures.

## Design decisions

| Decision | Why |
|---|---|
| Metrics are pure functions with no Streamlit imports | They can be unit-tested with hand-built tables whose answers are known |
| Filters are applied once, in one module | Every page agrees on what "South, SMB, last 90 days" means |
| Snapshot vs period metrics are kept separate | A pipeline snapshot should not change when you move the date range |
| SQLite with PK/FK/CHECK constraints, and a `foreign_key_check` after load | Bad data fails the build rather than reaching a chart |
| The database is built into a temp file, then swapped in | A failed rebuild never leaves a half-written database |
| The generator is seeded and anchored on a date | Reproducible demos and stable tests |
| Fixed colour per entity (unit, region, activity type) | A filter never repaints a series, so colours keep their meaning |
| Money shown in Indian notation (₹ L / ₹ Cr) | Matches how Indian sales teams read numbers |

## Error handling and logging

- Configuration errors (for example a non-integer threshold in `.env`) raise a clear
  `ValueError` that names the variable.
- Missing sample files raise `FileNotFoundError` listing the files that are missing. The app
  shows the fix command instead of a stack trace.
- The build CLI logs each step and returns a non-zero exit code on failure (`scripts/build_database.py`).
- Every page has an empty state for filters that match nothing.

## Extending

- **New metric:** add a function to `metrics.py` with a test, then call it from a view.
- **New page:** add `views/<name>.py` and register it in `app.py`.
- **Real data source:** replace `read_csvs` with a loader that returns a `CRMDataset`. Nothing
  downstream needs to change.
