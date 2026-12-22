"""Download and normalise NSE daily equity price files ("bhavcopy").

Uses only the files NSE publishes openly at nsearchives.nseindia.com. The main
www.nseindia.com site and its JSON endpoints refuse requests from cloud servers
(Akamai "Access Denied"), and this module does not try to get around that.

Two formats exist:
  * old CSV, published until 2024-07-05; has no ISIN column before ~2011
  * UDiFF CSV, published from 2024-07-08; always has ISIN

Usage:
  python -m pipeline.nse_bhavcopy fetch --start 2009-12-01 --end 2011-12-31
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw" / "nse_bhavcopy"
UA = "ipo-tracker-research/0.1 (data feasibility test)"
UDIFF_START = dt.date(2024, 7, 8)
DELAY_S = 0.5

# Series that hold ordinary equity shares (mainboard and SME).
# Weekend days the exchanges traded on: Diwali sessions, Budget days and system drills. Found from
# the price files themselves: on the next weekday, most shares' previous close differs from the
# last close we hold. sessions_missing() repeats that check so a new one is noticed.
WEEKEND_SESSIONS = {dt.date.fromisoformat(d) for d in (
    "2010-02-06", "2012-01-07", "2012-03-03", "2012-04-28", "2012-09-08", "2013-05-11", "2013-11-03",
    "2014-03-22", "2015-02-28", "2016-10-30", "2019-10-27", "2020-02-01", "2020-11-14", "2023-11-12",
    "2024-01-20", "2024-03-02", "2024-05-18", "2025-02-01", "2026-02-01", "2026-11-08")}
RETRY_MISSING_FOR_DAYS = 10  # a file not there yet may still be published

EQUITY_SERIES = {"EQ", "BE", "BZ", "SM", "ST", "SZ"}

COLUMNS = ["date", "symbol", "series", "isin", "name", "open", "high", "low",
           "close", "prev_close", "volume", "value"]


def url_for(day: dt.date) -> str:
    if day >= UDIFF_START:
        return ("https://nsearchives.nseindia.com/content/cm/"
                f"BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip")
    mon = day.strftime("%b").upper()
    return ("https://nsearchives.nseindia.com/content/historical/EQUITIES/"
            f"{day:%Y}/{mon}/cm{day:%d}{mon}{day:%Y}bhav.csv.zip")


def path_for(day: dt.date) -> Path:
    return RAW_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.zip"


def fetch_range(start: dt.date, end: dt.date, url_for=None, path_for=None,
                raw_dir: Path | None = None) -> dict:
    """Download every weekday and special weekend session in [start, end]. Returns counts by outcome.

    url_for/path_for/raw_dir default to NSE; the BSE module passes its own.
    """
    url_for = url_for or globals()["url_for"]
    path_for = path_for or globals()["path_for"]
    raw_dir = raw_dir or RAW_DIR
    session = requests.Session()
    session.headers["User-Agent"] = UA
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    counts = {"downloaded": 0, "cached": 0, "no_file": 0, "error": 0}
    day = start
    while day <= end:
        key = day.isoformat()
        if day.weekday() >= 5 and day not in WEEKEND_SESSIONS:
            day += dt.timedelta(days=1)
            continue
        target = path_for(day)
        if target.exists() or manifest.get(key) == "no_file":
            counts["cached"] += 1
            day += dt.timedelta(days=1)
            continue
        status = None
        for attempt in range(3):
            try:
                r = session.get(url_for(day), timeout=60)
                status = r.status_code
            except requests.RequestException as exc:
                status = f"exc:{type(exc).__name__}"
                time.sleep(5 * (attempt + 1))
                continue
            # NSE answers a missing file with 404; BSE answers with its home
            # page (200, text/html). Both mean holiday or not published.
            is_html = "text/html" in r.headers.get("Content-Type", "")
            is_data = r.content[:2] == b"PK" or (target.suffix.lower() == ".csv" and not is_html)
            if status == 200 and is_data:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(r.content)
                manifest[key] = "ok"
                counts["downloaded"] += 1
                break
            if status == 404 or (status == 200 and is_html):
                if (dt.date.today() - day).days > RETRY_MISSING_FOR_DAYS:
                    manifest[key] = "no_file"
                counts["no_file"] += 1
                break
            if status in (403, 429):
                # A refusal or rate limit from the site means stop, not retry.
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                manifest_path.write_text(json.dumps(manifest, indent=0, sort_keys=True))
                raise SystemExit(f"Stopping: {url_for(day)} answered {status}")
            time.sleep(5 * (attempt + 1))
        else:
            manifest[key] = f"error:{status}"
            counts["error"] += 1
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=0, sort_keys=True))
        time.sleep(DELAY_S)
        day += dt.timedelta(days=1)
    return counts


def _read_zip_csv(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as zf:
        name = zf.namelist()[0]
        return pd.read_csv(io.BytesIO(zf.read(name)), dtype=str)


def load_day(day: dt.date) -> pd.DataFrame | None:
    """Return one day's equity rows in a common schema, or None if no file."""
    path = path_for(day)
    if not path.exists():
        return None
    raw = _read_zip_csv(path)
    raw.columns = [c.strip() for c in raw.columns]
    if "TckrSymb" in raw.columns:  # UDiFF
        raw = raw[raw["FinInstrmTp"].str.strip() == "STK"]
        df = pd.DataFrame({
            "symbol": raw["TckrSymb"], "series": raw["SctySrs"], "isin": raw["ISIN"],
            "name": raw["FinInstrmNm"], "open": raw["OpnPric"], "high": raw["HghPric"],
            "low": raw["LwPric"], "close": raw["ClsPric"], "prev_close": raw["PrvsClsgPric"],
            "volume": raw["TtlTradgVol"], "value": raw["TtlTrfVal"],
        })
    else:  # old format
        df = pd.DataFrame({
            "symbol": raw["SYMBOL"], "series": raw["SERIES"],
            "isin": raw["ISIN"] if "ISIN" in raw.columns else pd.NA,
            "name": pd.NA, "open": raw["OPEN"], "high": raw["HIGH"], "low": raw["LOW"],
            "close": raw["CLOSE"], "prev_close": raw["PREVCLOSE"],
            "volume": raw["TOTTRDQTY"], "value": raw["TOTTRDVAL"],
        })
    for col in ("symbol", "series", "isin", "name"):
        df[col] = df[col].astype("string").str.strip()
    df = df[df["series"].isin(EQUITY_SERIES)].copy()
    for col in ("open", "high", "low", "close", "prev_close", "volume", "value"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df.insert(0, "date", pd.Timestamp(day))
    return df[COLUMNS]


def load_range(start: dt.date, end: dt.date) -> pd.DataFrame:
    frames = []
    day = start
    while day <= end:
        frame = load_day(day)
        if frame is not None:
            frames.append(frame)
        day += dt.timedelta(days=1)
    return pd.concat(frames, ignore_index=True)


def sessions_missing(prices: pd.DataFrame) -> list[pd.Timestamp]:
    """Days whose previous closes don't match the last closes we hold, which means a trading
    session between the two is missing. Normally over 95% match; after a gap, under 20% do."""
    p = prices[prices["series"] == "EQ"].sort_values("date")
    last = p.groupby("symbol")["close"].shift()
    known = last.notna()
    same = (p.loc[known, "prev_close"] - last[known]).abs() < 0.005
    share = same.groupby(p.loc[known, "date"]).agg(["mean", "size"])
    return list(share.index[(share["mean"] < 0.7) & (share["size"] >= 100)])


def first_seen() -> pd.Series:
    """First day each company (ISIN issuer prefix) appears in any downloaded price file.

    Files before 22 Jun 2011 have no ISIN; a symbol there is given the ISIN it carries
    when ISINs start, unless it had stopped trading by then. Cached until the files change.
    """
    files = sorted(RAW_DIR.glob("*/*.zip")) + sorted(RAW_DIR.glob("*/*.csv"))
    stamp = f"{len(files)} files, {sum(f.stat().st_size for f in files)} bytes, to {max(f.stem for f in files)}"
    cache = RAW_DIR / "first_seen.csv"
    if cache.exists():
        with cache.open() as fh:
            if fh.readline().strip() == f"# {stamp}":
                out = pd.read_csv(fh, parse_dates=["first_seen"])
                return out.set_index("issuer")["first_seen"]
    by_issuer: dict[str, pd.Timestamp] = {}
    by_symbol: dict[str, pd.Timestamp] = {}
    isins_start = None
    for day in sorted(dt.datetime.strptime(f.stem, "%Y%m%d").date() for f in files):
        df = load_day(day)
        if df is None or not len(df):
            continue
        has_isin = df["isin"].notna()
        if not has_isin.any():
            for symbol in df["symbol"]:
                by_symbol.setdefault(symbol, pd.Timestamp(day))
            continue
        isins_start = isins_start or day
        for symbol, isin in zip(df["symbol"][has_isin], df["isin"][has_isin]):
            seen = by_symbol.pop(symbol, None) if (day - isins_start).days <= 60 else None
            by_issuer.setdefault(isin[:7], seen or pd.Timestamp(day))
    out = pd.Series(by_issuer, name="first_seen").rename_axis("issuer")
    with cache.open("w") as fh:
        fh.write(f"# {stamp}\n")
        out.reset_index().to_csv(fh, index=False)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--start", type=dt.date.fromisoformat, required=True)
    f.add_argument("--end", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    if args.cmd == "fetch":
        print(fetch_range(args.start, args.end))


if __name__ == "__main__":
    main()
