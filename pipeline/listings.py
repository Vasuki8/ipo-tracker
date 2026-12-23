"""Find IPOs in NSE's daily price files and measure what happened next.

What this tests:
  * On a company's first trading day, NSE's price file gives the issue price
    as the "previous close". So NSE's own files are enough to list IPOs
    (including companies that later delisted), with issue price and
    listing-day prices.
  * Splits and bonuses come from NSE's corporate-action records (see
    nse_pr.py), because NSE did not adjust the previous close for them and a
    split changes the ISIN.
  * BSE publishes a listing notice for every IPO it lists. Where one exists it
    decides that a listing is an IPO, and at what price: the price files alone
    confuse IPOs with demergers and miss thinly traded ones (apply_notices).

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

from pipeline import bse_bhavcopy, bse_notices, checks, nse_bhavcopy, nse_pr

WORK_DIR = Path(__file__).resolve().parent.parent / "data" / "work"
SME_SERIES = {"SM", "ST", "SZ"}
HORIZONS = {"d30": 30, "d90": 90, "d180": 180, "d365": 365}
# A share first trading this close to its NSE listing started on both exchanges together.
SAME_LISTING_DAYS = 3
STALE_AFTER_DAYS = 10
# An overnight price move this large (either way) almost always means a
# split, bonus or consolidation. One with no recorded event is noted.
GAP_RATIO = 1.5
# A recorded split or bonus must show in the price. Below this fraction of the expected move (in
# logs) it did not happen on that date: NSE's files keep an ex-date that was later moved.
EVENT_SEEN = 0.35
EVENT_MIN_FACTOR = 1.4  # smaller events are lost in ordinary price moves

# A new listing counts as a likely IPO when its first-day "previous close" is a
# whole rupee (issue prices are), trading was heavy (IPO listing days are), and
# it is not a continuation of an existing company (rename, split). Demergers
# and direct listings of companies already traded on BSE usually fail one of
# these. A big first-day fall is sent for review: demergers tend to show one.
MIN_LISTING_VOLUME = {"Mainboard": 500_000, "SME": 1_000}
REVIEW_IF_GAIN_BELOW = -40.0
REVIEW_IF_GAIN_ABOVE = 300.0
RIGHTS_ENTITLEMENT = r"-RE\d*$"          # e.g. SADHNAN-RE, NGIL-RE2
NOTICE_MATCH_DAYS = (-3, 10)  # NSE's first trade minus the notice's listing date (CAMS: 4 days later)
SME_IN_PRICE_FILES_FROM = dt.date(2012, 11, 2)
# Bonus shares given to IPO allottees before trading began, as shares held per share bought.
# Vaswani Industries (2011): the tribunal (SAT) let it list after a 1-for-4 bonus to allottees
# only (BSE notices 20110919-31 and 20110923-13).
PRE_LISTING_BONUS = {"INE590L": 1.25}
# Flagged for a big first-day fall, then confirmed from outside. NSE-only SME IPOs have no BSE
# notice that could clear the flag.
# Arunaya Organics: Business Standard, 7 May 2025: issue price 58, listed at 30.10, 48% below.
CONFIRMED_IPOS = {"INE0TTG"}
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
    new = first[first["date"].dt.year == year].copy()  # prices start a month before the year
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
    # Fund units have ISINs starting INF. NSE's files before July 2024 carry no names.
    is_fund = (new["name"].str.upper().str.contains(FUND_NAME, regex=True, na=False)
               | new["isin"].str.startswith("INF", na=False))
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
    new["needs_review"] = new["likely_ipo"] & odd_gain & ~new["isin"].str[:7].isin(CONFIRMED_IPOS)
    return new


# ------------------------------------------------------------ BSE notices

def ipo_listing_notices(year: int) -> tuple[pd.DataFrame, bool]:
    """BSE's IPO listing notices for a year, and whether every day's notices are downloaded."""
    start, end = dt.date(year - 1, 12, 15), dt.date(year, 12, 31)
    days = (start + dt.timedelta(days=i) for i in range((end - start).days + 1))
    complete = all(bse_notices.path_for(d).exists() for d in days)
    notices, _ = bse_notices.ipo_notices(start, end)
    notices = notices.dropna(subset=["isin", "listing_date"])
    return notices.assign(issuer=notices["isin"].str[:7],
                          listing_date=pd.to_datetime(notices["listing_date"])), complete


def apply_notices(new: pd.DataFrame, notices: pd.DataFrame, bse: pd.DataFrame, complete: bool) -> pd.DataFrame:
    """Let BSE's IPO listing notices settle what is an IPO, and its issue price.

    With a notice it is an IPO, whatever the price-file rules said. Without one, a mainboard
    share that started on BSE the same day is not: it is a demerger or another kind of
    listing (Lasa Supergenerics, 2017). That second rule needs a complete set of notices.
    Listings NSE has alone (BSE Ltd and CDSL, 2017; NSE Emerge) have no notice and keep the
    price-file rules.

    The price files' own values stay in nse_base_price and nse_first_trade. They differ from
    the notice when NSE set its first price some other way (AU Small Finance Bank, 2017:
    pre-open price 525, issue price 358) or began trading later than BSE (CAMS, 2020).
    """
    new = new.copy()
    new["nse_base_price"], new["nse_first_trade"] = new["issue_price"], new["listing_date"]
    new["ipo_basis"] = np.where(new["likely_ipo"], "NSE price files", "")
    new["notice"] = pd.Series(pd.NA, index=new.index, dtype="string")
    new["held_per_share_bought"] = 1.0
    issuer = new["isin"].str[:7]
    by_issuer = dict(tuple(notices.groupby("issuer")))
    first_bse = bse.sort_values("date").drop_duplicates("symbol").set_index("symbol")
    for i in new.index:
        found = by_issuer.get(issuer[i])
        if found is not None:
            days = (new.at[i, "nse_first_trade"] - found["listing_date"]).dt.days
            found = found[days.between(*NOTICE_MATCH_DAYS)]  # a held-up listing can have two notices
        if found is not None and len(found):
            notice = found.iloc[-1]
            new.at[i, "likely_ipo"], new.at[i, "needs_review"] = True, False
            new.at[i, "not_ipo_reasons"] = ""
            new.at[i, "ipo_basis"], new.at[i, "notice"] = "BSE IPO notice", notice["notice"]
            new.at[i, "issue_price"] = notice["issue_price"]
            new.at[i, "held_per_share_bought"] = PRE_LISTING_BONUS.get(issuer[i], 1.0)
            code = notice["scrip_code"]
            if (notice["listing_date"] < new.at[i, "nse_first_trade"] and code in first_bse.index
                    and first_bse.at[code, "date"] == notice["listing_date"]):
                new.at[i, "listing_date"] = notice["listing_date"]
                for ours, theirs in {"listing_open": "open", "listing_high": "high", "listing_low": "low",
                                     "listing_close": "close", "listing_volume": "volume"}.items():
                    new.at[i, ours] = first_bse.at[code, theirs]
        elif (complete and new.at[i, "board"] == "Mainboard" and new.at[i, "likely_ipo"]
              and new.at[i, "bse_status"] in ("new on BSE same day", "new on BSE same day (name match)")):
            new.at[i, "likely_ipo"], new.at[i, "needs_review"] = False, False
            new.at[i, "not_ipo_reasons"], new.at[i, "ipo_basis"] = "no BSE IPO notice", ""
    new["listing_gain_pct"] = (new["listing_close"] * new["held_per_share_bought"] / new["issue_price"] - 1) * 100
    return new


# ------------------------------------------------------- BSE confirmation

def confirm_on_bse(listings: pd.DataFrame, bse: pd.DataFrame, isin_map: pd.Series | None = None) -> pd.Series:
    """Check each NSE listing against BSE's files.

    An IPO normally starts trading on both exchanges the same day, and BSE's
    file shows a previous close of 0 on a share's first day. A company that
    was already trading on BSE is a direct listing on NSE, not an IPO.
    BSE's older files have no ISIN; scrip codes are mapped to ISINs from its
    newer files where possible (bse_bhavcopy.isin_map), and compared
    on the issuer part of the ISIN (first 7 characters), which survives splits.
    Otherwise the match is by date, then BSE short name = NSE symbol or price. A price match
    alone is weak: it is not used for SME shares (NSE Emerge IPOs list on NSE only, and all six
    such matches in 2010-2020 were unrelated companies) and never decides IPO status.
    """
    isin_of = (bse.dropna(subset=["isin"]).drop_duplicates("symbol")
               .set_index("symbol")["isin"])
    if isin_map is not None:
        isin_of = isin_of.combine_first(isin_map)
    bse = bse.assign(isin=bse["isin"].fillna(bse["symbol"].map(isin_of)))
    bse["issuer"] = bse["isin"].str[:7]
    first = bse.sort_values("date").groupby("symbol", as_index=False).first()
    window_start = pd.Timestamp(listings["listing_date"].min().year, 1, 1)
    new_on_bse = first[(first["date"] >= window_start) & (first["prev_close"] == 0)]
    seen_before = bse.dropna(subset=["issuer"]).groupby("issuer")["date"].min().to_dict()

    status = []
    for row in listings.itertuples():
        isin_ = row.isin if isinstance(row.isin, str) and row.isin.startswith("IN") else None
        if isin_ and isin_[:7] in seen_before:
            first_bse = seen_before[isin_[:7]]
            if first_bse < row.listing_date - pd.Timedelta(days=SAME_LISTING_DAYS):
                status.append("already traded on BSE")
            elif first_bse > row.listing_date + pd.Timedelta(days=SAME_LISTING_DAYS):
                status.append("joined BSE later")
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
        if row.board == "SME":
            status.append("not found on BSE")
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
        observed = pd.Series(index=ev.index, dtype=float)
        for e in ev.itertuples():
            before, after = g[g["date"] < e.ex_date]["close"], g[g["date"] >= e.ex_date]["close"]
            if len(before) and len(after):
                observed[e.Index] = before.iloc[-1] / after.iloc[0]
        expected = np.log(ev["factor"].astype(float))
        moved = np.log(observed) / expected
        ev = ev.assign(observed=observed, applied=~((expected.abs() >= np.log(EVENT_MIN_FACTOR)) & (moved < EVENT_SEEN)))
        for e in ev[~ev["applied"]].itertuples():
            print(f"  {e.symbol}: not applying {e.purpose} on {e.ex_date:%Y-%m-%d}, price moved x{e.observed:.2f}")
        for e in ev[ev["applied"] & ((ev["observed"] / ev["factor"] - 1).abs() > 0.35)].itertuples():
            print(f"  {e.symbol}: check {e.purpose} on {e.ex_date:%Y-%m-%d}, price moved x{e.observed:.2f}")
        applied += [{"company": c, "symbol": e.symbol, "ex_date": e.ex_date, "purpose": e.purpose, "factor": e.factor,
                     "observed_price_ratio": round(e.observed, 3), "applied": e.applied} for e in ev.itertuples()]
        ev = ev[ev["applied"]]
        company_events[c] = ev
        prev_close = g["close"].shift()
        jump = prev_close / g["open"]
        gaps = g[(jump > GAP_RATIO) | (jump < 1 / GAP_RATIO)]
        explained = [any((prev_d < e) & (e <= d) for e in ev["ex_date"])
                     for d, prev_d in zip(gaps["date"], g["date"].shift()[gaps.index])]
        company_gaps[c] = gaps.loc[[not x for x in explained], "date"]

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
            rets.append((last["close"] * factor * row.held_per_share_bought / row.issue_price - 1) * 100)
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
    return out, pd.DataFrame(applied, columns=["company", "symbol", "ex_date", "purpose", "factor",
                                               "observed_price_ratio", "applied"])


# ---------------------------------------------------------------------- run

def warn_about_gaps(prices: pd.DataFrame, bse: pd.DataFrame) -> None:
    """Say so when a trading day is missing from the files."""
    for day in nse_bhavcopy.sessions_missing(prices):
        print(f"NSE's previous closes on {day:%Y-%m-%d} don't match the last file: a session before it is missing")
    nse_days = set(prices.loc[prices["date"] <= bse["date"].max(), "date"])
    for day in sorted(nse_days ^ set(bse["date"])):
        print(f"{day:%Y-%m-%d} is missing from {'BSE' if day in nse_days else 'NSE'}'s price files")


def run(year: int) -> pd.DataFrame:
    # A little past the last anniversary: 31 December can be a holiday, and is then not the last file.
    start, end = dt.date(year - 1, 12, 1), dt.date(year + 2, 1, 10)
    prices = nse_bhavcopy.load_range(start, end)
    if start < SME_IN_PRICE_FILES_FROM:
        prices = pd.concat([prices, nse_pr.load_sme_prices(start, SME_IN_PRICE_FILES_FROM - dt.timedelta(days=1))],
                           ignore_index=True)
    prices["key"] = key_column(prices)
    prices["company"] = prices["key"].map(link_companies(prices))
    actions = nse_pr.load_corporate_actions(start, end)
    indices = nse_pr.load_index_closes(start, end)

    new = find_new_listings(prices, year)
    bse = bse_bhavcopy.load_range(start, dt.date(year, 12, 31))
    warn_about_gaps(prices, bse)
    new["bse_status"] = confirm_on_bse(new, bse, bse_bhavcopy.isin_map())
    new.loc[new["bse_status"] == "already traded on BSE", "likely_ipo"] = False
    new.loc[new["bse_status"] == "already traded on BSE", "not_ipo_reasons"] = "already traded on BSE"
    # Thinly traded SME shares can go a month or more without a trade, so a
    # share listed years ago can look new in our window. NSE's master list
    # gives the real listing date for companies still listed today.
    master = checks.master_list().drop_duplicates("isin").set_index("isin")["listed"]
    listed_earlier = new["isin"].map(master) < new["listing_date"] - pd.Timedelta(days=7)
    new.loc[listed_earlier, "likely_ipo"] = False
    new.loc[listed_earlier, "not_ipo_reasons"] = "listed on NSE earlier (NSE master list)"
    # The master list shows the date of a company's current board, so it misses a thinly traded
    # SME share that has since moved to the main board (OPAL looked new in 2017, 2018 and 2019).
    traded_earlier = new["isin"].str[:7].map(nse_bhavcopy.first_seen()) < new["listing_date"]
    new.loc[traded_earlier, "likely_ipo"] = False
    new.loc[traded_earlier, "not_ipo_reasons"] = "traded on NSE earlier (price files)"
    new.loc[~new["likely_ipo"], "needs_review"] = False
    notices, complete = ipo_listing_notices(year)
    if not complete:
        print(f"BSE notices for {year} are not all downloaded: demergers may be counted as IPOs")
    new = apply_notices(new, notices, bse, complete)
    dropped = new[new["not_ipo_reasons"] == "no BSE IPO notice"]
    if len(dropped):  # an IPO whose notice we failed to read would show up here
        print("Not counted, for lack of a BSE IPO notice: " + ", ".join(dropped["symbol"]))
    alone = new[new["likely_ipo"] & (new["board"] == "Mainboard") & (new["ipo_basis"] != "BSE IPO notice")]
    if len(alone):
        print("Mainboard, counted on NSE's price files alone: "
              + ", ".join(f"{r.symbol} ({r.bse_status})" for r in alone.itertuples()))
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
    print(res.groupby(["board", "ipo_basis", "needs_review"]).size().to_string())


if __name__ == "__main__":
    main()
