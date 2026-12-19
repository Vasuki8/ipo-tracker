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
import zipfile
from pathlib import Path

import pandas as pd

from pipeline.nse_bhavcopy import COLUMNS, UDIFF_START, fetch_range

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "bse_bhavcopy"
BASE = "https://www.bseindia.com/download/BhavCopy/Equity/"
NON_EQUITY_GROUPS = {"F", "G", "IF", "E"}  # debt, govt securities, InvITs/funds, ETFs
SME_GROUPS = {"M", "MT", "MS"}


def url_for(day: dt.date) -> str:
    if day >= UDIFF_START:
        return f"{BASE}BhavCopy_BSE_CM_0_0_0_{day:%Y%m%d}_F_0000.CSV"
    return f"{BASE}EQ{day:%d%m%y}_CSV.ZIP"


def path_for(day: dt.date) -> Path:
    ext = "csv" if day >= UDIFF_START else "zip"
    return RAW_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.{ext}"


def load_day(day: dt.date) -> pd.DataFrame | None:
    path = path_for(day)
    if not path.exists():
        return None
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as zf:
            raw = pd.read_csv(io.BytesIO(zf.read(zf.namelist()[0])), dtype=str)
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
