"""Download and normalise BSE daily equity price files ("bhavcopy").

Files come from www.bseindia.com/download/BhavCopy/Equity/, which serves them
openly. (BSE's JSON API at api.bseindia.com refuses cloud servers.)

  * old format EQddmmyy_CSV.ZIP until 2024-07-05: scrip code, no ISIN
  * UDiFF CSV from 2024-07-08: has ISIN

"symbol" in the normalised output is BSE's numeric scrip code, which stays the
same when a company is renamed.

Usage:
  python -m pipeline.bse_bhavcopy fetch --start 2009-12-01 --end 2010-12-31
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import re
import zipfile
from pathlib import Path

import pandas as pd

from pipeline.nse_bhavcopy import COLUMNS, UDIFF_START, fetch_range

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "bse_bhavcopy"
BASE = "https://www.bseindia.com/download/BhavCopy/Equity/"
NON_EQUITY_GROUPS = {"F", "G", "IF", "E"}  # debt, govt securities, InvITs/funds, ETFs
# "TS" is the Start-Up platform of BSE SME: "Alphalogic Techsys Limited (BSE Start-Up)" (2019), lots of ₹1-1.3 lakh.
SME_GROUPS = {"M", "MT", "MS", "TS"}


def url_for(day: dt.date) -> str:
    if day >= UDIFF_START:
        return f"{BASE}BhavCopy_BSE_CM_0_0_0_{day:%Y%m%d}_F_0000.CSV"
    return f"{BASE}EQ{day:%d%m%y}_CSV.ZIP"


def path_for(day: dt.date) -> Path:
    ext = "csv" if day >= UDIFF_START else "zip"
    return RAW_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.{ext}"


def _split_joined_rows(text: str) -> str:
    """Put back line breaks BSE sometimes leaves out (29 Dec 2021: two records on
    one line). A record starts with a 6-digit scrip code whose type, three fields
    later, is a single letter such as Q."""
    lines = text.splitlines()
    if not lines:
        return text
    n = len(lines[0].split(","))
    out = [lines[0]]
    for line in lines[1:]:
        fields = line.split(",")
        while len(fields) > n:
            cut = next((i for i in range(n - 2, len(fields) - 3)
                        if re.fullmatch(r"\d{6}", fields[i].strip()) and re.fullmatch(r"[A-Z]", fields[i + 3].strip())),
                       None)
            if cut is None:
                break
            out.append(",".join(fields[:cut]))
            fields = fields[cut:]
        out.append(",".join(fields))
    return "\n".join(out) + "\n"


def load_day(day: dt.date) -> pd.DataFrame | None:
    path = path_for(day)
    if not path.exists():
        return None
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as zf:
            text = _split_joined_rows(zf.read(zf.namelist()[0]).decode("latin-1"))
            raw = pd.read_csv(io.StringIO(text), dtype=str)
    else:
        raw = pd.read_csv(path, dtype=str)
    raw.columns = [c.strip() for c in raw.columns]
    if "TckrSymb" in raw.columns:
        raw = raw[raw["FinInstrmTp"].str.strip() == "STK"]
        df = pd.DataFrame({
            "symbol": raw["FinInstrmId"], "series": raw["SctySrs"], "isin": raw["ISIN"],
            "name": raw["FinInstrmNm"], "open": raw["OpnPric"], "high": raw["HghPric"],
            "low": raw["LwPric"], "close": raw["ClsPric"], "prev_close": raw["PrvsClsgPric"],
            "volume": raw["TtlTradgVol"], "value": raw["TtlTrfVal"],
        })
    else:
        raw = raw[raw["SC_TYPE"].str.strip() == "Q"]
        df = pd.DataFrame({
            "symbol": raw["SC_CODE"], "series": raw["SC_GROUP"], "isin": pd.NA,
            "name": raw["SC_NAME"], "open": raw["OPEN"], "high": raw["HIGH"], "low": raw["LOW"],
            "close": raw["CLOSE"], "prev_close": raw["PREVCLOSE"],
            "volume": raw["NO_OF_SHRS"], "value": raw["NET_TURNOV"],
        })
    for col in ("symbol", "series", "isin", "name"):
        df[col] = df[col].astype("string").str.strip()
    df = df[~df["series"].isin(NON_EQUITY_GROUPS)].copy()
    for col in ("open", "high", "low", "close", "prev_close", "volume", "value"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df.insert(0, "date", pd.Timestamp(day))
    return df[COLUMNS]


def isin_map() -> pd.Series:
    """Scrip code -> ISIN from every BSE file that has ISINs (UDiFF, from July 2024), the newest first.
    BSE's older files have no ISIN; this fills it in for companies that still traded then. All files
    count, not only the newest, so a company that stops trading does not lose its ISIN."""
    codes = [pd.read_csv(path, dtype=str, usecols=["FinInstrmTp", "FinInstrmId", "ISIN"])
             for path in sorted(RAW_DIR.glob("*/*.csv"), reverse=True)]
    if not codes:
        return pd.Series(dtype="string")
    codes = pd.concat(codes).dropna(subset=["ISIN"])
    codes = codes[codes["FinInstrmTp"].str.strip() == "STK"].drop_duplicates("FinInstrmId")
    return codes.set_index(codes["FinInstrmId"].str.strip())["ISIN"].str.strip().astype("string")


def load_range(start: dt.date, end: dt.date) -> pd.DataFrame:
    frames = [f for f in (load_day(start + dt.timedelta(days=i))
                          for i in range((end - start).days + 1)) if f is not None]
    return pd.concat(frames, ignore_index=True)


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
