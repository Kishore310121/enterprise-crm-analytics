"""Build the SQLite database the dashboard reads.

Usage (from the project root):
    python -m scripts.build_database                  # load the committed sample CSVs
    python -m scripts.build_database --regenerate     # new synthetic data anchored on today
    python -m scripts.build_database --regenerate --anchor-date 2026-11-30 --seed 7
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from crm_analytics.config import get_settings
from crm_analytics.data_generator import GeneratorConfig, generate_dataset, read_csvs, write_csvs
from crm_analytics.database import build_database
from crm_analytics.logging_setup import configure_logging, get_logger


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--regenerate", action="store_true",
                        help="generate fresh synthetic data and overwrite the sample CSVs")
    parser.add_argument("--anchor-date", type=date.fromisoformat, default=None,
                        help="the 'today' of the generated data (YYYY-MM-DD); default: today")
    parser.add_argument("--seed", type=int, default=42, help="random seed for reproducible data")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level)
    log = get_logger("build_database")

    try:
        if args.regenerate:
            cfg = GeneratorConfig(anchor_date=args.anchor_date or date.today(), seed=args.seed)
            dataset = generate_dataset(cfg)
            write_csvs(dataset, settings.sample_data_dir)
        else:
            dataset = read_csvs(settings.sample_data_dir)
        build_database(dataset, settings.db_path)
    except (FileNotFoundError, ValueError) as exc:
        log.error("Database build failed: %s", exc)
        return 1
    log.info("Done. Start the dashboard with: streamlit run app.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
