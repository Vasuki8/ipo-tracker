"""Find IPOs in NSE's daily price files and measure what happened next.

What this tests:
  * On a company's first trading day, NSE's price file gives the issue price
    as the "previous close". So NSE's own files are enough to list IPOs
    (including companies that later delisted), with issue price and
    listing-day prices.
  * Splits and bonuses come from NSE's corporate-action records (see
    nse_pr.py), because NSE did not adjust the previous close for them and a
    split changes the ISIN.

Usage:
  python -m pipeline.listings --year 2010
"""
from __future__ import annotations

import argparse
import re
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import bse_bhavcopy, checks, nse_bhavcopy, nse_pr

WORK_DIR = Path(__file__).resolve().parent.parent / "data" / "work"
SME_SERIES = {"SM", "ST", "SZ"}
HORIZONS = {"d30": 30, "d90": 90, "d180": 180, "d365": 365}
WARMUP_DAYS = 31
STALE_AFTER_DAYS = 10
# An overnight price move this large (either way) almost always means a
# split, bonus or consolidation. One with no recorded event is noted.
GAP_RATIO = 1.5

# A new listing counts as a likely IPO when its first-day "previous close" is a
# whole rupee (issue prices are), trading was heavy (IPO listing days are), and
# it is not a continuation of an existing company (rename, split). Demergers
# and direct listings of companies already traded on BSE usually fail one of
# these. A big first-day fall is sent for review: demergers tend to show one.
MIN_LISTING_VOLUME = {"Mainboard": 500_000, "SME": 1_000}
REVIEW_IF_GAIN_BELOW = -40.0
REVIEW_IF_GAIN_ABOVE = 300.0
RIGHTS_ENTITLEMENT = r"-RE\d*$"          # e.g. SADHNAN-RE, NGIL-RE2
FUND_NAME = r"(?:AMC|AML)\s*-|\bETF\b|\bBEES\b|MUTUAL FUND"  # e.g. "TATAAML-TATAGOLD"


# ---------------------------------------------------------------- identities

def key_column(prices: pd.DataFrame) -> pd.Series:
    """A raw identifier per row: the ISIN, or "SYM:<symbol>" in old files.

    When a window mixes files with and without ISIN, fill the gaps from the
    symbol's ISIN on later days so a company keeps one key across the change.
    """
    isin = prices["isin"]
    if isin.notna().all():
        return isin
    known = (prices[isin.notna()].sort_values("date")
             .drop_duplicates("symbol").set_index("symbol")["isin"])
    filled = isin.fillna(prices["symbol"].map(known))
    return filled.fillna("SYM:" + prices["symbol"])


def link_companies(prices: pd.DataFrame) -> pd.Series:
    """Map each raw key to a company id, joining keys that continue each other.

    Key B continues key A when A stops trading and B starts on the next
    trading day, and either the symbol is the same (a split changes the ISIN)
    or B's first previous close equals A's last close (a symbol rename in
    files without ISIN).
    """
    p = prices.sort_values("date")
    first = p.groupby("key").agg(first_date=("date", "first"), first_symbol=("symbol", "first"),
                                 first_prev=("prev_close", "first"))
    last = p.groupby("key").agg(last_date=("date", "last"), last_symbol=("symbol", "last"),
                                last_close=("close", "last"))
    days = np.sort(p["date"].unique())
    next_day = dict(zip(days[:-1], days[1:]))

    parent = {k: k for k in first.index}

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    starts = first.reset_index().groupby("first_date")
    for a, row in last.iterrows():
        nd = next_day.get(row["last_date"])
        if nd is None or nd not in starts.groups:
            continue
        cands = starts.get_group(nd)
        cands = cands[cands["key"] != a]
        same_symbol = cands[cands["first_symbol"] == row["last_symbol"]]
        same_price = cands[np.isclose(cands["first_prev"], row["last_close"])]
        match = same_symbol if len(same_symbol) == 1 else same_price if len(same_price) == 1 else None
        if match is not None:
            parent[root(match["key"].iloc[0])] = root(a)
    return pd.Series({k: root(k) for k in parent})


# ------------------------------------------------------------- new listings

def find_new_listings(prices: pd.DataFrame, year: int) -> pd.DataFrame:
    """prices must have "key" and "company" columns."""
    p = prices.sort_values("date")
    first = p.groupby("company", as_index=False).first()
    window_start = p["date"].min() + pd.Timedelta(days=WARMUP_DAYS)
    new = first[(first["date"] >= window_start) & (first["date"].dt.year == year)].copy()
    new = new.rename(columns={"date": "listing_date", "prev_close": "issue_price",
                              "open": "listing_open", "close": "listing_close",
                              "high": "listing_high", "low": "listing_low",
                              "volume": "listing_volume"})
    new["board"] = np.where(new["series"].isin(SME_SERIES), "SME", "Mainboard")
    new["issue_price_is_whole_rupee"] = (new["issue_price"] % 1 == 0)
    new["listing_gain_pct"] = (new["listing_close"] / new["issue_price"] - 1) * 100
    return classify(new.drop(columns=["value"]).reset_index(drop=True))


def classify(new: pd.DataFrame) -> pd.DataFrame:
    min_vol = new["board"].map(MIN_LISTING_VOLUME)
    reasons = []
    is_rights = new["symbol"].str.contains(RIGHTS_ENTITLEMENT, regex=True, na=False)
    is_fund = new["name"].str.upper().str.contains(FUND_NAME, regex=True, na=False)
    for row, mv, rights, fund in zip(new.itertuples(), min_vol, is_rights, is_fund):
        r = []
        if rights:
            r.append("rights entitlement")
        if fund:
            r.append("fund/ETF")
        if not row.issue_price_is_whole_rupee:
            r.append("prev close not a whole rupee")
        if row.listing_volume < mv:
            r.append("low first-day volume")
        reasons.append("; ".join(r))
    new["not_ipo_reasons"] = reasons
    new["likely_ipo"] = new["not_ipo_reasons"] == ""
    # SME IPOs could list at 4-5x before NSE capped SME listing-day prices in
    # March 2024, so the upper limit only flags mainboard listings.
    odd_gain = ((new["listing_gain_pct"] < REVIEW_IF_GAIN_BELOW)
                | ((new["board"] == "Mainboard") & (new["listing_gain_pct"] > REVIEW_IF_GAIN_ABOVE)))
    new["needs_review"] = new["likely_ipo"] & odd_gain
    return new


# ------------------------------------------------------- BSE confirmation

def confirm_on_bse(listings: pd.DataFrame, bse: pd.DataFrame, isin_map: pd.Series | None = None) -> pd.Series:
    """Check each NSE listing against BSE's files.

    An IPO normally starts trading on both exchanges the same day, and BSE's
    file shows a previous close of 0 on a share's first day. A company that
    was already trading on BSE is a direct listing on NSE, not an IPO.
    BSE's older files have no ISIN; scrip codes are mapped to ISINs from its
    newer files where possible (isin_map: from BSE's latest file), and compared
    on the issuer part of the ISIN (first 7 characters), which survives splits.
    Otherwise the match is by date, then BSE short name = NSE symbol or price.
    """
    isin_of = (bse.dropna(subset=["isin"]).drop_duplicates("symbol")
               .set_index("symbol")["isin"])
    if isin_map is not None:
        isin_of = isin_of.combine_first(isin_map)
    bse = bse.assign(isin=bse["isin"].fillna(bse["symbol"].map(isin_of)))
    bse["issuer"] = bse["isin"].str[:7]
    first = bse.sort_values("date").groupby("symbol", as_index=False).first()
    window_start = bse["date"].min() + pd.Timedelta(days=WARMUP_DAYS)
    new_on_bse = first[(first["date"] >= window_start) & (first["prev_close"] == 0)]
    seen_before = bse.dropna(subset=["issuer"]).groupby("issuer")["date"].min().to_dict()

    status = []
    for row in listings.itertuples():
        isin_ = row.isin if isinstance(row.isin, str) and row.isin.startswith("IN") else None
        if isin_ and isin_[:7] in seen_before:
            first_bse = seen_before[isin_[:7]]
            if first_bse < row.listing_date - pd.Timedelta(days=3):
                status.append("already traded on BSE")
            else:
                status.append("new on BSE same day")
            continue
        same = new_on_bse[(new_on_bse["date"] - row.listing_date).abs() <= pd.Timedelta(days=1)]
        if isin_:
            same = same[same["issuer"].isna()]  # an ISIN match would have been found above
        names = same["name"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
        if len(same) and (names == re.sub(r"[^A-Z0-9]", "", str(row.symbol).upper())).any():
            status.append("new on BSE same day (name match)")
            continue
        ratio = (same["close"] / row.listing_close - 1).abs()
        status.append("new on BSE same day (price match)" if len(ratio) and ratio.min() < 0.05
                      else "not found on BSE")
    return pd.Series(status, index=listings.index)


# ------------------------------------------------------------------ returns

def returns_after_listing(prices: pd.DataFrame, listings: pd.DataFrame,
                          actions: pd.DataFrame, indices: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split/bonus-adjusted returns from issue price, plus the events applied."""
    p = prices[prices["company"].isin(set(listings["company"]))].sort_values("date")
    by_company = {c: g for c, g in p.groupby("company")}
    last_date = prices["date"].max()
    out = listings.copy()
    applied = []

    # Corporate actions per company: match on any symbol the company traded under.
    company_events, company_gaps = {}, {}
    for c, g in by_company.items():
        syms = set(g["symbol"])
        ev = actions[actions["symbol"].isin(syms)
                     & (actions["ex_date"] > g["date"].min())
                     & (actions["ex_date"] <= g["date"].max() + pd.Timedelta(days=5))]
        company_events[c] = ev
        prev_close = g["close"].shift()
        jump = prev_close / g["open"]
        gaps = g[(jump > GAP_RATIO) | (jump < 1 / GAP_RATIO)]
        explained = [any((prev_d < e) & (e <= d) for e in ev["ex_date"])
                     for d, prev_d in zip(gaps["date"], g["date"].shift()[gaps.index])]
        company_gaps[c] = gaps.loc[[not x for x in explained], "date"]
        for e in ev.itertuples():
            before = g[g["date"] < e.ex_date]["close"]
            after = g[g["date"] >= e.ex_date]["close"]
            observed = before.iloc[-1] / after.iloc[0] if len(before) and len(after) else np.nan
            applied.append({"company": c, "symbol": e.symbol, "ex_date": e.ex_date,
                            "purpose": e.purpose, "factor": e.factor,
                            "observed_price_ratio": round(observed, 3)})

    for name, days in HORIZONS.items():
        rets, notes = [], []
        bench = {code: [] for code in indices.columns}
        for row in listings.itertuples():
            target = row.listing_date + pd.Timedelta(days=days)
            if target > last_date:
                rets.append(np.nan); notes.append("beyond data")
                for code in bench:
                    bench[code].append(np.nan)
                continue
            g = by_company[row.company]
            upto = g[g["date"] <= target]
            last = upto.iloc[-1]
            ev = company_events[row.company]
            factor = ev[(ev["ex_date"] > row.listing_date) & (ev["ex_date"] <= last["date"])]["factor"].prod()
            rets.append((last["close"] * factor / row.issue_price - 1) * 100)
            stale = (target - last["date"]).days
            note = [f"last trade {stale}d before"] if stale > STALE_AFTER_DAYS else []
            gaps = company_gaps[row.company]
            note += [f"unexplained price gap {d:%Y-%m-%d}" for d in gaps[gaps <= last["date"]]]
            notes.append("; ".join(note))
            for code in bench:
                s = indices[code].dropna()
                b0 = s[s.index < row.listing_date]
                b1 = s[s.index <= target]
                bench[code].append((b1.iloc[-1] / b0.iloc[-1] - 1) * 100 if len(b0) and len(b1) else np.nan)
        out[f"ret_{name}_pct"] = np.round(rets, 2)
        for code, vals in bench.items():
            out[f"{code.lower()}_{name}_pct"] = np.round(vals, 2)
        out[f"note_{name}"] = notes
    out["last_seen"] = out["company"].map(p.groupby("company")["date"].max())
    out["symbols"] = out["company"].map(p.groupby("company")["symbol"].agg(lambda s: " > ".join(dict.fromkeys(s))))
    return out, pd.DataFrame(applied)


# ---------------------------------------------------------------------- run

def run(year: int) -> pd.DataFrame:
    start, end = dt.date(year - 1, 12, 1), dt.date(year + 1, 12, 31)
    prices = nse_bhavcopy.load_range(start, end)
    prices["key"] = key_column(prices)
    prices["company"] = prices["key"].map(link_companies(prices))
    actions = nse_pr.load_corporate_actions(start, end)
    indices = nse_pr.load_index_closes(start, end)

    new = find_new_listings(prices, year)
    bse = bse_bhavcopy.load_range(start, dt.date(year, 12, 31))
    new["bse_status"] = confirm_on_bse(new, bse, bse_bhavcopy.latest_isin_map())
    new.loc[new["bse_status"] == "already traded on BSE", "likely_ipo"] = False
    new.loc[new["bse_status"] == "already traded on BSE", "not_ipo_reasons"] = "already traded on BSE"
    # Thinly traded SME shares can go a month or more without a trade, so a
    # share listed years ago can look new in our window. NSE's master list
    # gives the real listing date for companies still listed today.
    master = checks.master_list().drop_duplicates("isin").set_index("isin")["listed"]
    listed_earlier = new["isin"].map(master) < new["listing_date"] - pd.Timedelta(days=7)
    new.loc[listed_earlier, "likely_ipo"] = False
    new.loc[listed_earlier, "not_ipo_reasons"] = "listed on NSE earlier (NSE master list)"
    result, applied = returns_after_listing(prices, new[new["likely_ipo"]], actions, indices)

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    new.to_csv(WORK_DIR / f"nse_all_new_companies_{year}.csv", index=False)
    result.to_csv(WORK_DIR / f"nse_ipos_{year}.csv", index=False)
    applied.to_csv(WORK_DIR / f"nse_ipo_corporate_actions_{year}.csv", index=False)
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args(argv)
    res = run(args.year)
    print(res.groupby(["board", "needs_review", "bse_status"]).size().to_string())


if __name__ == "__main__":
    main()
