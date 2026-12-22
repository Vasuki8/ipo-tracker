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


def _member(zf: zipfile.ZipFile, prefix: str, day: dt.date) -> str | None:
    """The archive's file with this prefix, if it is for this day. NSE's archive for 2 Jan 2018
    holds 2 Jan 2019's files; the one for 10 Jan 2013 keeps them in a folder."""
    for name in zf.namelist():
        base = name.rsplit("/", 1)[-1].lower()
        if base.startswith(prefix.lower()) and base.endswith(".csv"):
            digits = re.sub(r"\D", "", base)
            if digits in (f"{day:%d%m%y}", f"{day:%d%m%Y}"):
                return name
    return None


def _days(start: dt.date, end: dt.date):
    for i in range((end - start).days + 1):
        day = start + dt.timedelta(days=i)
        if path_for(day).exists():
            yield day


# Splits and bonuses NSE's Bc files leave out, found from a price drop our data could not explain.
EXTRA_ACTIONS = [
    # Board approval in PR20250211, record date in PR20250320; the share count doubled on 2 Apr 2025.
    ("SAHAJSOLAR", "2025-04-02", "BONUS 1:1 (from NSE's announcements)", 1.0, 2.0),
    # Inferred: opened at 91.10 after closing at 455, and the ISIN changed the next day, as it does in a split.
    ("DUGLOBAL", "2022-06-30", "FV SPLIT RS.10 TO RS.2 (inferred from price and ISIN)", 5.0, 1.0),
    # BSE notice 20241024-52: ten Re 1 shares for each Rs 10 share, record date 9 Nov 2024.
    ("MOTISONS", "2024-11-08", "FV SPLIT RS.10 TO RE.1 (from BSE's notice)", 10.0, 1.0),
    # Board approval in PR20230802, allotment in PR20230914; the price halved on 13 Sep 2023.
    ("INFINIUM", "2023-09-13", "BONUS 1:1 (from NSE's announcements)", 1.0, 2.0),
    # Board approval in PR20230427 (4,35,82,800 new shares on 1,45,27,600), record date in PR20230524.
    ("DUGLOBAL", "2023-06-02", "BONUS 3:1 (from NSE's announcements)", 1.0, 4.0),
    # Record date in PR20241017; the price fell to a tenth and the ISIN changed that day.
    ("WEL", "2024-11-12", "FV SPLIT RS.10 TO RE.1 (from NSE's announcements)", 10.0, 1.0),
]


def load_corporate_actions(start: dt.date, end: dt.date) -> pd.DataFrame:
    frames = []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Bc", day)
            if name:
                frames.append(_read_bc(zf.read(name)))
    bc = pd.concat(frames, ignore_index=True)
    for c in ("SERIES", "SYMBOL", "PURPOSE", "EX_DT"):
        bc[c] = bc[c].str.strip()
    bc["ex_date"] = _parse_ex_date(bc["EX_DT"])
    bc = bc.dropna(subset=["ex_date"]).drop_duplicates(["SYMBOL", "ex_date", "PURPOSE"])
    bc = bc.rename(columns={"SYMBOL": "symbol", "PURPOSE": "purpose"})
    bc[["split", "bonus"]] = [split_and_bonus(p) for p in bc["purpose"]]
    extra = pd.DataFrame(EXTRA_ACTIONS, columns=["symbol", "ex_date", "purpose", "split", "bonus"])
    extra["ex_date"] = pd.to_datetime(extra["ex_date"])
    extra = extra[extra["ex_date"].between(pd.Timestamp(start), pd.Timestamp(end))]
    return combine_actions(pd.concat([bc[["symbol", "ex_date", "purpose", "split", "bonus"]], extra],
                                     ignore_index=True))


def combine_actions(rows: pd.DataFrame) -> pd.DataFrame:
    """One factor per symbol and ex-date. The same event repeats across days' files and series
    (EQ/BE), sometimes worded differently, so a split and a bonus each count once; one of each
    on the same day both count, even with equal factors."""
    rows = rows[(rows["split"] != 1) | (rows["bonus"] != 1)]
    def combine(g: pd.DataFrame) -> pd.Series:
        splits, bonuses = set(g["split"]) - {1.0}, set(g["bonus"]) - {1.0}
        if len(splits) > 1 or len(bonuses) > 1:
            print(f"  {g.name[0]} {g.name[1]:%Y-%m-%d}: conflicting records {sorted(set(g['purpose']))}, using the last")
        split = next((x for x in reversed(g["split"].tolist()) if x != 1), 1.0)
        bonus = next((x for x in reversed(g["bonus"].tolist()) if x != 1), 1.0)
        return pd.Series({"purpose": " + ".join(dict.fromkeys(g["purpose"])), "factor": split * bonus})
    if rows.empty:
        return pd.DataFrame(columns=["symbol", "ex_date", "purpose", "factor"])
    return rows.groupby(["symbol", "ex_date"])[["purpose", "split", "bonus"]].apply(combine).reset_index()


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
# "FV SPLIT RS.10 TO RS.2", "SPL RS10TORE1", "FV-SPTLRS10TORS2", "STK SPT10 TO1", "SUB DIV FRM RS 10
# TO RS 2". "SPL" is also a special dividend ("SPL RS65"), so the short forms need the "TO".
SPLIT_RE = re.compile(r"(?:SPLIT|SPLT|SUB-?DIVISION|CONSOLIDATION|CONSOLDTN)[^\d/+]*?" + _NUM + r"\D+?" + _NUM
                      + r"|(?:SPL|SPTL|SPT|SUB[- ]?DIV)[^\d/+]*?" + _NUM + r"\D*?TO\D*?" + _NUM)
# "BONUS 1:1", "BONUS - 3:1", "BONUS @ 1:1", "BONUS ISSUE 1 : 1", "BON1:1". Not bonus debentures or
# preference shares ("BONUS DEB 1:1", "BONUS NCRPS1:10"), which don't change the share count.
BONUS_RE = re.compile(r"\bBON(?:US)?(?:\s+ISSUE)?\s*[-:@]?\s*" + _NUM + r"\s*:\s*" + _NUM)


def split_and_bonus(purpose: str) -> tuple[float, float]:
    """How many shares one share becomes through a split, and through a bonus (1.0 = neither).

    "FV SPLIT RS.10 TO RS.2" -> (5, 1); "BONUS 1:2" -> (1, 1.5), as BONUS a:b means a new
    shares for every b held.
    """
    text = str(purpose).upper()
    split = bonus = 1.0
    m = SPLIT_RE.search(text)
    if m and not re.search(r"WRNT|WARRANT", text):  # "SPLIT- 5 WRNT : 1 WRNT" splits a warrant
        old_fv, new_fv = (float(x) for x in m.groups() if x is not None)
        if old_fv > 0 and new_fv > 0:
            split = old_fv / new_fv
    m = BONUS_RE.search(text)
    if m:
        new, held = float(m.group(1)), float(m.group(2))
        if held > 0:
            bonus = (new + held) / held
    return split, bonus


def share_count_factor(purpose: str) -> float | None:
    """The combined factor, or None if the purpose is neither a split nor a bonus."""
    split, bonus = split_and_bonus(purpose)
    return None if split * bonus == 1.0 else split * bonus


def load_index_closes(start: dt.date, end: dt.date) -> pd.DataFrame:
    """Index closes by day. A day whose archive is unusable takes its close from the next day's
    "previous close", and so does the day before the first file (JSW Energy listed on it)."""
    rows, unusable = [], []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Pd", day)
            if not name:
                print(f"  no index file for {day} in NSE's archive of that day")
                unusable.append(day)
                continue
            # A few 2018-19 files are not UTF-8.
            pd_file = pd.read_csv(io.BytesIO(zf.read(name)), dtype=str, encoding="latin-1")
        pd_file.columns = [c.strip() for c in pd_file.columns]
        idx = pd_file[pd_file["MKT"].str.strip() == "Y"]
        for _, r in idx.iterrows():
            code = INDEX_CODES.get(str(r["SECURITY"]).strip())
            if code:
                rows.append({"date": pd.Timestamp(day), "index": code, "close": float(r["CLOSE_PRICE"]),
                             "prev": float(r["PREV_CL_PR"])})
    out = pd.DataFrame(rows).drop_duplicates(["date", "index"])
    closes = out.pivot(index="date", columns="index", values="close")
    prevs = out.pivot(index="date", columns="index", values="prev")
    fill = {prevs.index[0] - pd.Timedelta(days=1): prevs.iloc[0]} if len(prevs) else {}
    for day in map(pd.Timestamp, unusable):
        later = prevs[prevs.index > day]
        if len(later):
            fill[day] = later.iloc[0]
    if fill:
        closes = pd.concat([closes, pd.DataFrame(fill).T])
    return closes.rename_axis("date").sort_index()


def load_sme_prices(start: dt.date, end: dt.date) -> pd.DataFrame:
    """SME rows from the Pd files, in nse_bhavcopy's columns. NSE's daily price files left SME
    shares out until 2 Nov 2012, which hides Thejo Engineering's listing (18 Sep 2012)."""
    frames = []
    for day in _days(start, end):
        with zipfile.ZipFile(path_for(day)) as zf:
            name = _member(zf, "Pd", day)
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
