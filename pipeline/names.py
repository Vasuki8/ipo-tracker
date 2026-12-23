"""Company names from NSE's announcement archive.

The price files give SME companies a shortened upper-case name ("AGARWAL TOUGH GLASS IND L").
Announcements in the PR archive give the full one ("Agarwal Toughened Glass India Limited").

  names_seen(2010, 2026)   # symbol, name, first and last day the name was used
"""
from __future__ import annotations

import datetime as dt
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from pipeline import nse_pr

CACHE = Path(__file__).resolve().parent.parent / "data" / "work" / "cache"
# "Kotak Mahindra Bank Limited    KOTAKBANK : Updates ..." at the start of a line. From October 2025
# one space separates the name from the symbol, so the name has to end like a company's.
_LINE = re.compile(r"^(\S[^:]{2,90}?(?:\s(?=\s)|\b(?:limited|ltd\.?|corporation|company)(?=\s)))\s+"
                   r"([A-Z0-9&-]{1,12})\s*:", re.I)


def parse_line(line: str) -> tuple[str, str] | None:
    m = _LINE.match(line)
    if not m or m[1].startswith("COMPANY NAME") or m[2] != m[2].upper():
        return None
    return m[2], re.sub(r"\s+", " ", m[1]).strip()


def _year(year: int) -> pd.DataFrame:
    files = sorted((nse_pr.RAW_DIR / str(year)).glob("*.zip"))
    path = CACHE / f"company_names_{year}_{len(files)}.csv"
    if path.exists():
        return pd.read_csv(path, parse_dates=["first", "last"], keep_default_na=False)
    seen: dict[tuple[str, str], list[dt.date]] = {}
    for f in files:
        day = dt.datetime.strptime(f.stem, "PR%Y%m%d").date()
        with zipfile.ZipFile(f) as zf:
            members = [m for m in zf.namelist() if re.match(r"an\d+\.txt$", m.rsplit("/", 1)[-1], re.I)]
            if not members:
                raise SystemExit(f"{f} has no announcements: it came from a backup, which leaves them out. "
                                 f"Delete {f.parent} and download {year} again with pipeline.nse_pr.")
            for member in members:
                for line in zf.read(member).decode("latin-1").splitlines():
                    if hit := parse_line(line):
                        seen.setdefault(hit, [day, day])[1] = day
    out = pd.DataFrame([(*k, *v) for k, v in seen.items()], columns=["symbol", "name", "first", "last"])
    CACHE.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return pd.read_csv(path, parse_dates=["first", "last"], keep_default_na=False)


def names_seen(first_year: int, last_year: int) -> pd.DataFrame:
    with ProcessPoolExecutor(3) as pool:
        d = pd.concat(pool.map(_year, range(first_year, last_year + 1)))
    return d.groupby(["symbol", "name"], as_index=False).agg(first=("first", "min"), last=("last", "max"))
