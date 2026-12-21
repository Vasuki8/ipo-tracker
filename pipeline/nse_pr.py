"""NSE's daily "PR" archive: corporate actions and index closes.

Each trading day NSE publishes PRddmmyy.zip at nsearchives.nseindia.com. It
holds, among other files:
  * Bc<date>.csv  - book closures / corporate actions with ex-dates and a
                    free-text PURPOSE ("BONUS 1:1", "FV SPLIT RS.10 TO RS.2")
  * Pd<date>.csv  - prices, including one row per NSE index

NSE did not adjust the previous close for splits in 2011, and a split changes
the ISIN, so split/bonus factors have to come from these records.

Usage:
  python -m pipeline.nse_pr fetch --start 2009-12-01 --end 2011-12-31
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import zipfile
from pathlib import Path

import pandas as pd

from pipeline.nse_bhavcopy import fetch_range

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "nse_pr"

# Index names changed over the years; map them to stable codes.
INDEX_CODES = {
    "S&P CNX Nifty": "NIFTY50", "CNX Nifty": "NIFTY50", "Nifty 50": "NIFTY50",
    "S&P CNX 500": "NIFTY500", "CNX 500": "NIFTY500", "Nifty 500": "NIFTY500",
}


def url_for(day: dt.date) -> str:
    return f"https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{day:%d%m%y}.zip"


def path_for(day: dt.date) -> Path:
    return RAW_DIR / f"{day:%Y}" / f"PR{day:%Y%m%d}.zip"


def _member(zf: zipfile.ZipFile, prefix: str) -> str | None:
    for name in zf.namelist():
        if name.lower().startswith(prefix.lower()) and name.lower().endswith(".csv"):
            return name
    return None


def _days(start: dt.date, end: dt.date):
    for i in range((end - start).days + 1):
        day = start + dt.timedelta(days=i)
        if path_for(day).exists():
            yield day


def load_corporate_actions(start: dt.date, end: dt.date) -> pd.DataFrame:
    frames = []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Bc")
            if name:
                frames.append(_read_bc(zf.read(name)))
    bc = pd.concat(frames, ignore_index=True)
    for c in ("SERIES", "SYMBOL", "PURPOSE", "EX_DT"):
        bc[c] = bc[c].str.strip()
    bc["ex_date"] = _parse_ex_date(bc["EX_DT"])
    bc = bc.dropna(subset=["ex_date"]).drop_duplicates(["SYMBOL", "ex_date", "PURPOSE"])
    bc["factor"] = bc["PURPOSE"].map(share_count_factor)
    out = bc[bc["factor"].notna()].rename(columns={"SYMBOL": "symbol", "PURPOSE": "purpose"})
    # The same event repeats across days' files and series (EQ/BE), sometimes
    # worded differently. Keep each distinct factor once per symbol and
    # ex-date, so a split and a bonus on the same day both count.
    out = out.drop_duplicates(["symbol", "ex_date", "factor"])
    return (out.groupby(["symbol", "ex_date"], as_index=False)
               .agg(purpose=("purpose", " + ".join), factor=("factor", "prod")))


def _parse_ex_date(text: pd.Series) -> pd.Series:
    """NSE wrote EX_DT as 15/10/2025 until 10-Oct-2025 and as 2025-10-15 from
    13-Oct-2025 (and as 02-05-2016 in one April 2016 file). Blank means no
    ex-date (meetings). Anything else that fails to parse is an error, so a
    future format change can't drop rows silently."""
    out = pd.to_datetime(text, format="%d/%m/%Y", errors="coerce")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
        out = out.fillna(pd.to_datetime(text, format=fmt, errors="coerce"))
    bad = text[out.isna() & (text != "")]
    if len(bad):
        raise ValueError(f"unrecognised EX_DT values: {bad.unique()[:5].tolist()}")
    return out


def _read_bc(raw: bytes) -> pd.DataFrame:
    """Parse a Bc file. PURPOSE is free text and sometimes contains commas,
    so every field after the ninth belongs to it."""
    lines = raw.decode("latin-1").splitlines()
    if not lines:  # e.g. 10 Jan 2022's file is empty
        return pd.DataFrame(columns=["SERIES", "SYMBOL", "PURPOSE", "EX_DT"], dtype=str)
    header = [c.strip() for c in lines[0].split(",")]
    n = len(header)
    rows = [line.split(",", n - 1) for line in lines[1:] if line.strip()]
    rows = [r + [""] * (n - len(r)) for r in rows]
    return pd.DataFrame(rows, columns=header, dtype=str)


_NUM = r"(\d+(?:\.\d+)?)"
SPLIT_RE = re.compile(r"(?:SPLIT|SPLT|SUB-?DIVISION|CONSOLIDATION|CONSOLDTN)\D*?" + _NUM + r"\D+?" + _NUM)
BONUS_RE = re.compile(r"BONUS\s*" + _NUM + r"\s*:\s*" + _NUM)


def share_count_factor(purpose: str) -> float | None:
    """How many shares one pre-event share becomes. None if not a split/bonus.

    "FV SPLIT RS.10 TO RS.2" -> 5.0; "BONUS 1:1" -> 2.0; "BONUS 1:2" -> 1.5
    (BONUS a:b means a new shares for every b held).
    """
    text = str(purpose).upper()
    factor = 1.0
    m = SPLIT_RE.search(text)
    if m:
        old_fv, new_fv = float(m.group(1)), float(m.group(2))
        if old_fv > 0 and new_fv > 0:
            factor *= old_fv / new_fv
    m = BONUS_RE.search(text)
    if m:
        new, held = float(m.group(1)), float(m.group(2))
        if held > 0:
            factor *= (new + held) / held
    return None if factor == 1.0 else factor


def load_index_closes(start: dt.date, end: dt.date) -> pd.DataFrame:
    rows = []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Pd")
            if not name:
                continue
            # A few 2018-19 files are not UTF-8.
            pd_file = pd.read_csv(io.BytesIO(zf.read(name)), dtype=str, encoding="latin-1")
        pd_file.columns = [c.strip() for c in pd_file.columns]
        idx = pd_file[pd_file["MKT"].str.strip() == "Y"]
        for _, r in idx.iterrows():
            code = INDEX_CODES.get(str(r["SECURITY"]).strip())
            if code:
                rows.append({"date": pd.Timestamp(day), "index": code,
                             "close": float(r["CLOSE_PRICE"])})
    out = pd.DataFrame(rows).drop_duplicates(["date", "index"])
    return out.pivot(index="date", columns="index", values="close").sort_index()


def load_sme_prices(start: dt.date, end: dt.date) -> pd.DataFrame:
    """SME rows from the Pd files, in nse_bhavcopy's columns. NSE's daily price files left SME
    shares out until 2 Nov 2012, which hides Thejo Engineering's listing (18 Sep 2012)."""
    frames = []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Pd")
            if not name:
                continue
            pd_file = pd.read_csv(io.BytesIO(zf.read(name)), dtype=str, encoding="latin-1")
        pd_file.columns = [c.strip() for c in pd_file.columns]
        rows = pd_file[pd_file["SERIES"].str.strip().isin(["SM", "ST", "SZ"])]
        df = pd.DataFrame({"date": pd.Timestamp(day), "symbol": rows["SYMBOL"].str.strip(),
                           "series": rows["SERIES"].str.strip(), "isin": pd.NA,
                           "name": rows["SECURITY"].str.strip()})
        for col, source in {"open": "OPEN_PRICE", "high": "HIGH_PRICE", "low": "LOW_PRICE", "close": "CLOSE_PRICE",
                            "prev_close": "PREV_CL_PR", "volume": "NET_TRDQTY", "value": "NET_TRDVAL"}.items():
            df[col] = pd.to_numeric(rows[source].str.strip(), errors="coerce")
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--start", type=dt.date.fromisoformat, required=True)
    f.add_argument("--end", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    print(fetch_range(args.start, args.end, url_for=url_for, path_for=path_for, raw_dir=RAW_DIR))


if __name__ == "__main__":
    main()
