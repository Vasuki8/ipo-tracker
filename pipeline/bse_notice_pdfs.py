"""BSE's exchange notices from 14 March 2026, when BSE began publishing each as a PDF.

Numbering is as before (20260423-27), and a number that doesn't exist answers
404. `fetch` saves every PDF of a day in one zip.

Usage:
  python -m pipeline.bse_notice_pdfs fetch --start 2026-03-14 --end 2026-12-21
"""
from __future__ import annotations

import argparse
import datetime as dt
import zipfile
from pathlib import Path

import requests

from pipeline import bse_notices
from pipeline.nse_bhavcopy import UA

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "data" / "raw" / "bse_notice_pdfs"
URL = "https://www.bseindia.com/downloads/UploadDocs/Notices/{day:%Y%m%d}-{n}/{day:%Y%m%d}-{n}.pdf"
MISSING = frozenset({404})


def zip_for(day: dt.date) -> Path:
    return PDF_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.zip"


def fetch_day(day: dt.date, session: requests.Session) -> int:
    """Save one day's PDFs. Returns the number found, or -1 if the day is already saved."""
    target = zip_for(day)
    if target.exists():
        return -1

    def ask(n):
        r = bse_notices._get(session, URL.format(day=day, n=n), missing=MISSING)
        if r.status_code in MISSING:
            return None, r.text
        if not r.content.startswith(b"%PDF"):
            # Neither a notice nor "no such notice": don't guess which.
            raise SystemExit(f"Stopping: {r.url} is not a PDF. It began: "
                             f"{bse_notices.page_text(r.text)[:200]!r}")
        return (n, r.content), None
    found = bse_notices.scan_day(day, ask)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, content in found:
            z.writestr(f"{day:%Y%m%d}-{n}.pdf", content)
    tmp.rename(target)
    return len(found)


def fetch_range(start: dt.date, end: dt.date) -> None:
    if start < bse_notices.NEW_SYSTEM:
        raise SystemExit(f"Notices before {bse_notices.NEW_SYSTEM} are web pages: use python -m pipeline.bse_notices")
    session = requests.Session()
    session.headers["User-Agent"] = UA
    day = start
    while day <= end:
        n = fetch_day(day, session)
        print(f"{day} {'cached' if n < 0 else n}", flush=True)
        day += dt.timedelta(days=1)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch")
    p.add_argument("--start", type=dt.date.fromisoformat, required=True)
    p.add_argument("--end", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    fetch_range(args.start, args.end)


if __name__ == "__main__":
    main()
