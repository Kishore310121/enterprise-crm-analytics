"""Capture README screenshots of every dashboard page.

Requires a running app (streamlit run app.py) and Playwright with a local Chrome:
    pip install playwright
    python -m scripts.take_screenshots --url http://localhost:8501
"""
from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
# (url path, file name, viewport height): Streamlit scrolls an inner container, so height sets the crop
PAGES = [
    ("", "01_morning_brief.png", 1650),
    ("pipeline", "02_opportunity_pipeline.png", 1900),
    ("agent_execution", "03_agent_execution.png", 1950),
    ("activities", "04_activity_tracking.png", 1500),
    ("accounts", "05_account_pipeline.png", 1500),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--channel", default="chrome", help="installed browser to drive: chrome or msedge")
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        for path, name, height in PAGES:
            page = browser.new_page(viewport={"width": 1440, "height": height}, device_scale_factor=1)
            page.goto(f"{args.url.rstrip('/')}/{path}", wait_until="networkidle")
            page.wait_for_selector("h1", timeout=30_000)
            page.wait_for_timeout(3500)  # let Plotly finish drawing
            page.screenshot(path=str(OUT_DIR / name))
            print(f"saved {name}")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
