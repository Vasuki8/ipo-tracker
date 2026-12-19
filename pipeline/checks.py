"""Cross-checks for the IPO list built by listings.py.

Compares against NSE's master lists of currently listed companies (mainboard
EQUITY_L.csv and SME SME_EQUITY_L.csv), which carry a listing date. Those
lists only hold companies still listed today, so a company missing from them
may simply have delisted or moved board since.

Usage:
  python -m pipeline.checks --year 2024
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import requests

from pipeline.nse_bhavcopy import UA

ROOT = Path(__file__).resolve().parent.parent
LIST_DIR = ROOT / "data" / "raw" / "nse_lists"
LISTS = {
    "EQUITY_L.csv": "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
    "SME_EQUITY_L.csv": "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv",
}


def master_list() -> pd.DataFrame:
    LIST_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for name, url in LISTS.items():
        path = LIST_DIR / name
        if not path.exists():
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
            r.raise_for_status()
            path.write_bytes(r.content)
        df = pd.read_csv(path, dtype=str)
        df.columns = [c.strip().upper().replace(" ", "_") for c in df.columns]
        df = df.rename(columns={"ISIN_NUMBER": "isin", "SYMBOL": "symbol", "DATE_OF_LISTING": "listed",
                                "NAME_OF_COMPANY": "name", "SERIES": "series"})
        df["listed"] = pd.to_datetime(df["listed"].str.strip(), format="mixed", dayfirst=True)
        df["list_file"] = name
        frames.append(df[["symbol", "name", "series", "isin", "listed", "list_file"]])
    return pd.concat(frames, ignore_index=True)


def compare(year: int) -> None:
    ours = pd.read_csv(ROOT / "data" / "work" / f"nse_ipos_{year}.csv", parse_dates=["listing_date"])
    ours = ours[~ours["needs_review"]]
    master = master_list()
    m_year = master[master["listed"].dt.year == year]
    print(f"Our likely IPOs listed in {year}: {len(ours)} "
          f"(mainboard {int((ours.board == 'Mainboard').sum())}, SME {int((ours.board == 'SME').sum())})")
    print(f"NSE master lists, still-listed companies with listing date in {year}: {len(m_year)}")

    # Match on ISIN, or on any symbol the company traded under (a split since
    # listing changes the ISIN; a rename changes the symbol).
    by_isin = master.drop_duplicates("isin").set_index("isin")
    by_symbol = master.drop_duplicates("symbol").set_index("symbol")
    found = []
    for row in ours.itertuples():
        hit = by_isin.loc[row.isin] if row.isin in by_isin.index else None
        if hit is None:
            for sym in str(row.symbols).split(" > ")[::-1]:
                if sym in by_symbol.index:
                    hit = by_symbol.loc[sym]
                    break
        found.append(hit["listed"] if hit is not None else pd.NaT)
    ours = ours.assign(master_listed=found)
    same = ours["master_listed"] == ours["listing_date"]
    print(f"  ours found in today's master lists: {int(ours['master_listed'].notna().sum())}; "
          f"same listing date: {int(same.sum())}")
    diff = ours[ours["master_listed"].notna() & ~same]
    if len(diff):
        print("  listing date differs:")
        print(diff[["symbols", "listing_date", "master_listed"]].to_string(index=False))
    missing = ours[ours["master_listed"].isna()]
    print(f"  not in today's master lists (delisted, merged, renamed or moved board): {len(missing)}")
    if len(missing):
        print(missing[["symbols", "listing_date", "board", "last_seen"]].to_string(index=False))

    our_isins = set(ours["isin"])
    our_symbols = {s for syms in ours["symbols"] for s in str(syms).split(" > ")}
    extra = m_year[~m_year["isin"].isin(our_isins) & ~m_year["symbol"].isin(our_symbols)]
    allnew = pd.read_csv(ROOT / "data" / "work" / f"nse_all_new_companies_{year}.csv")
    reason_by_isin = allnew.dropna(subset=["isin"]).drop_duplicates("isin").set_index("isin")["not_ipo_reasons"]
    reason_by_sym = allnew.drop_duplicates("symbol").set_index("symbol")["not_ipo_reasons"]
    verdict = extra["isin"].map(reason_by_isin).fillna(extra["symbol"].map(reason_by_sym))
    extra = extra.assign(our_verdict=verdict.fillna("not new in our window (already traded)"))
    print(f"  in master list for {year} but not in our IPO list: {len(extra)}")
    print(extra.groupby("our_verdict").size().sort_values(ascending=False).to_string())
    return extra


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--year", type=int, required=True)
    compare(parser.parse_args(argv).year)


if __name__ == "__main__":
    main()
