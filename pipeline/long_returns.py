"""Value of an IPO share from listing to the latest price file, and returns after 1, 3, 5 and 10 years.

listings.py follows each company for a year after listing. This follows it for as long as it trades.
Prices are adjusted for splits and bonuses, and for the events in EVENTS that NSE's corporate-action
files describe without a ratio (demergers, consolidations, capital reductions, large rights issues).

A company that stopped trading keeps its last price: near zero after an insolvency, near the exit
price after a buyout. It stays in every statistic.

Usage (after listings.py has run for each year):
  python -m pipeline.long_returns    # writes ipo_long_returns.csv, ipo_share_changes.csv, ipo_paths.pkl
"""
from __future__ import annotations

import argparse
import datetime as dt
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import nse_bhavcopy, nse_pr
from pipeline.listings import SME_IN_PRICE_FILES_FROM

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data" / "work"
CACHE = WORK / "cache"
FIRST_YEAR = 2010
YEARS = (1, 3, 5, 10)
BUY_AFTER_DAYS = (0, 30, 90, 180, 365)
HOLD_YEARS = (1, 3)
STOPPED_AFTER_DAYS = 60   # no trade for this long before the end of the data: it has stopped trading
ISIN_FROM = pd.Timestamp("2011-06-22")  # NSE's price files have no ISIN before this

# What a price jump meant, looked up in NSE's announcements (PR archive, "An" and "Bc" files).
#   adjust: the shareholder kept the difference (shares of the demerged company, or rights that
#           could be sold), so the fall on the day is added back, as index providers do.
#   factor: one old share became this many new ones.
#   ends:   old shares were cancelled or cut under an insolvency plan or capital reduction, on terms
#           we don't have. The path stops at the last price before it.
EVENTS = [
    ("INE087J", "2016-09-22", "adjust", "Demerger of Mandhana Retail"),
    ("INE474L", "2017-06-12", "adjust", "Demerger of Lasa Supergenerics"),
    ("INE220J", "2013-07-04", "adjust", "Demerger of Future Lifestyle Fashions"),
    ("INE521J", "2025-05-09", "adjust", "Demerger of the education business"),
    ("INE615P", "2025-04-15", "adjust", "Three-way demerger"),
    ("INE274V", "2025-09-24", "adjust", "Demerger of Shankara Buildpro"),
    ("INE332S", "2024-12-04", "adjust", "Demerger"),
    ("INE01KI", "2024-08-14", "adjust", "Rights issue"),
    ("INE0IGO", "2023-01-27", "adjust", "Rights issue"),
    ("INE0PTR", "2025-10-29", "adjust", "Rights issue"),
    ("INE00Y8", "2022-12-16", "adjust", "Rights issue (inferred: no announcement in the archive)"),
    ("INE0IQ0", "2026-10-06", "adjust", "Demerger of J.K. Shah Commerce Education"),
    ("INE0BZQ", "2026-08-24", "adjust", "Rights issue"),
    ("INE0PQK", "2026-03-18", "adjust", "Rights issue"),
    ("INE0YRN", "2026-02-27", "adjust", "Rights issue"),
    ("INE0U4H", "2026-08-31", "adjust", "Rights issue"),
    ("INE483S", "2026-10-19", "factor", "Consolidation, ten shares into one", 0.1),
    ("INE188Y", "2025-07-11", "factor", "Consolidation, ten shares into one", 0.1),
    ("INE866K", "2025-06-19", "ends", "Relisted after insolvency and a capital reduction"),
    ("INE900K", "2013-06-17", "ends", "Relisted after a capital reduction"),
    ("INE268L", "2024-09-10", "ends", "Capital reduction and consolidation"),
    ("INE899L", "2024-04-16", "ends", "Relisted after insolvency and a capital reduction"),
    ("INE382T", "2022-09-08", "ends", "Relisted after insolvency and a capital reduction"),
    ("INE070Y", "2024-12-30", "ends", "Relisted after insolvency and a capital reduction"),
    ("INE802W", "2022-10-27", "ends", "Relisted after insolvency and a capital reduction"),
]
GENUINE_JUMPS = {("INE335K", "2021-04-26")}  # Coffee Day: traded again after an eight-month suspension


# ------------------------------------------------------------------ loading

def _load_year(year: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """One year's prices, corporate actions and index closes, cached until its files change."""
    start, end = dt.date(year, 1, 1), dt.date(year, 12, 31)
    folder = ROOT / "data" / "raw"
    stamp = "-".join(str(sum(1 for _ in (folder / d / str(year)).glob("*.zip"))) for d in ("nse_bhavcopy", "nse_pr"))
    stamp += f"-{len(nse_pr.EXTRA_ACTIONS)}"
    path = CACHE / f"nse_{year}_{stamp}.pkl"
    if path.exists():
        return pd.read_pickle(path)  # written below by this function; never load one from anywhere else
    prices = nse_bhavcopy.load_range(start, end)
    if start < SME_IN_PRICE_FILES_FROM:
        sme_end = min(end, SME_IN_PRICE_FILES_FROM - dt.timedelta(days=1))
        prices = pd.concat([prices, nse_pr.load_sme_prices(start, sme_end)], ignore_index=True)
    prices = prices[prices["series"].isin(nse_bhavcopy.EQUITY_SERIES)
                    & ~prices["symbol"].str.contains(r"-RE\d?$", na=False)]  # rights entitlements
    prices = prices[["date", "symbol", "isin", "open", "close", "volume"]]
    out = prices, nse_pr.load_corporate_actions(start, end), nse_pr.load_index_closes(start, end)
    CACHE.mkdir(parents=True, exist_ok=True)
    for old in CACHE.glob(f"nse_{year}_*.pkl"):
        old.unlink()
    pd.to_pickle(out, path)
    return out


def load_all(last_year: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with ProcessPoolExecutor(3) as pool:
        parts = list(pool.map(_load_year, range(FIRST_YEAR, last_year + 1)))
    prices, actions, indices = (pd.concat(p) for p in zip(*parts))
    # Each year's index closes start with the last close of the year before, so those days come twice.
    indices = indices[~indices.index.duplicated()].sort_index()
    # A January ex-date announced in December is in both years' files.
    actions = actions.drop_duplicates(["symbol", "ex_date"], keep="last")
    return prices.reset_index(drop=True), actions.reset_index(drop=True), indices


# -------------------------------------------------------------------- paths

def adjusted_path(g: pd.DataFrame, actions: pd.DataFrame,
                  events: list[tuple]) -> tuple[pd.DataFrame, list[tuple], list[str]]:
    """Shares held per share bought, times price, for one company.

    g holds date, symbol, open and close in date order from listing. Returns date and value; the
    splits, bonuses and consolidations applied, as (date, new shares per old share); and a line for
    every jump that nothing explains.
    """
    g = g.reset_index(drop=True)
    for issuer, date, kind, what, *_ in events:
        if kind == "ends":
            g = g[g["date"] < pd.Timestamp(date)]
    factor = np.ones(len(g))
    applied = []
    before = g["close"].shift()
    fall = before / g["open"]
    explained = set()
    ours = actions[actions["symbol"].isin(set(g["symbol"])) & (actions["ex_date"] > g["date"].min())
                   & (actions["ex_date"] <= g["date"].max())]
    for e in ours.sort_values("ex_date").itertuples():
        i = int(g["date"].searchsorted(e.ex_date))
        if i == 0 or i >= len(g):
            continue
        if e.factor >= 1.4 and np.log(fall[i]) / np.log(e.factor) < 0.35:
            # The price didn't move that day: the record date was changed, by a day or two or for good.
            near = fall.iloc[max(1, i - 3):i + 4]
            i = int((near - e.factor).abs().idxmin())
            if np.log(near[i]) / np.log(e.factor) < 0.6 or g["date"][i] in set(ours["ex_date"]):
                continue  # never happened, or the new date has its own record (Cloud Tech, May 2023)
        factor[i:] *= e.factor
        applied.append((g["date"][i], e.factor))
        explained.add(i)
    for issuer, date, kind, what, *value in events:
        i = int(g["date"].searchsorted(pd.Timestamp(date)))
        if kind == "ends" or i == 0 or i >= len(g):
            continue
        factor[i:] *= value[0] if kind == "factor" else fall[i]
        if kind == "factor":
            applied.append((g["date"][i], value[0]))
        explained.add(i)
    open_to_doubt = g.index[((fall > 1.32) | (fall < 0.62)) & (before >= 2)]  # paise moves are ticks, not events
    doubts = [f"{g['symbol'][i]} {g['date'][i]:%Y-%m-%d} {before[i]} -> {g['open'][i]}" for i in open_to_doubt
              if not any(abs(i - k) <= 1 for k in explained)]
    return pd.DataFrame({"date": g["date"], "value": g["close"].to_numpy() * factor}), applied, doubts


def value_on(path: pd.DataFrame, day: pd.Timestamp) -> float:
    return float(path["value"].iloc[path["date"].searchsorted(day, side="right") - 1])


def close_on(bench: pd.Series, day: pd.Timestamp) -> float:
    return float(bench.iloc[bench.index.searchsorted(day, side="right") - 1])


def buying_later(path: pd.DataFrame, bench: pd.Series, listed: pd.Timestamp, data_end: pd.Timestamp) -> dict:
    """Returns from buying some days after listing (0: the first day's close) and holding 1 or 3 years."""
    out = {}
    for wait in BUY_AFTER_DAYS:
        bought = listed + pd.Timedelta(days=wait)
        for years in HOLD_YEARS:
            sold = bought + pd.DateOffset(years=years)
            # Nobody could buy after the last trade.
            ok = sold <= data_end and bought <= path["date"].iloc[-1]
            out[f"buy_{wait}d_hold_{years}y_pct"] = (
                value_on(path, sold) / value_on(path, bought) * 100 - 100 if ok else np.nan)
            out[f"nifty500_{wait}d_hold_{years}y_pct"] = (
                close_on(bench, sold) / close_on(bench, bought) * 100 - 100 if ok else np.nan)
    return out


def run(through: int | None = None) -> pd.DataFrame:
    """through: the last year of price files to use (default: all that are downloaded)."""
    years = sorted(int(f.stem[-4:]) for f in WORK.glob("nse_ipos_20[0-9][0-9].csv"))
    ipos = pd.concat([pd.read_csv(WORK / f"nse_ipos_{y}.csv", parse_dates=["listing_date"]).assign(year=y)
                      for y in years], ignore_index=True)
    prices, actions, indices = load_all(
        through or max(int(p.name) for p in nse_bhavcopy.RAW_DIR.glob("20[0-9][0-9]")))
    data_end = min(prices["date"].max(), indices.index.max())
    bench = indices["NIFTY500"].dropna()
    prices = prices[prices["date"] <= data_end]

    prices["issuer"] = prices["isin"].str[:7]
    ipos["issuer"] = ipos["isin"].str[:7]
    known = prices[prices["issuer"].isin(set(ipos["issuer"].dropna()))]
    by_issuer = dict(tuple(known.groupby("issuer")))
    symbols = {s for v in ipos["symbols"] for s in str(v).split(" > ")}
    early = prices[prices["isin"].isna() & prices["symbol"].isin(symbols)]
    by_symbol = dict(tuple(early.groupby("symbol")))

    rows, paths, splits, doubts = [], {}, [], []
    for r in ipos.itertuples():
        parts = [by_issuer[r.issuer]] if r.issuer in by_issuer else []
        if r.listing_date < ISIN_FROM:  # before ISINs: the symbols it used in its first year
            parts += [by_symbol[s] for s in str(r.symbols).split(" > ") if s in by_symbol]
        g = pd.concat(parts)
        g = g[(g["date"] >= r.listing_date)].sort_values(["date", "volume"]).drop_duplicates("date", keep="last")
        events = [e for e in EVENTS if e[0] == r.issuer]
        path, applied, doubt = adjusted_path(g, actions, events)
        splits += [(r.isin, *a) for a in applied]
        doubts += [d for d in doubt if (r.issuer, d.split()[1]) not in GENUINE_JUMPS]
        path["value"] *= r.held_per_share_bought / r.issue_price * 100  # Rs 100 at the issue price
        b0 = bench[bench.index < r.listing_date].iloc[-1]
        paths[r.isin] = path.assign(nifty500=(bench.reindex(path["date"], method="ffill") / b0 * 100).to_numpy())
        last_trade = path["date"].iloc[-1]
        stopped = (data_end - last_trade).days > STOPPED_AFTER_DAYS
        until = last_trade if stopped else data_end  # both sides of "since listing" end on the same day
        row = {"isin": r.isin, "symbol": r.symbol, "last_symbol": g["symbol"].iloc[-1], "last_trade": last_trade,
               "stopped": stopped,
               "events": "; ".join(f"{e[1]} {e[3]}" for e in events),
               "ret_now_pct": path["value"].iloc[-1] - 100, "nifty500_now_pct": close_on(bench, until) / b0 * 100 - 100}
        for n in YEARS:
            day = r.listing_date + (pd.Timedelta(days=365) if n == 1 else pd.DateOffset(years=n))
            ok = day <= data_end
            row[f"ret_{n}y_pct"] = value_on(path, day) - 100 if ok else np.nan
            row[f"nifty500_{n}y_pct"] = close_on(bench, day) / b0 * 100 - 100 if ok else np.nan
        row |= buying_later(path, bench, r.listing_date, data_end)
        rows.append(row)
    out = pd.DataFrame(rows)
    num = [c for c in out if c.endswith("_pct")]
    out[num] = out[num].round(2)
    out["data_end"] = data_end
    out.to_csv(WORK / "ipo_long_returns.csv", index=False)
    pd.DataFrame(splits, columns=["isin", "date", "factor"]).to_csv(WORK / "ipo_share_changes.csv", index=False)
    pd.to_pickle(paths, WORK / "ipo_paths.pkl")
    print(f"{len(out)} IPOs followed to {data_end:%Y-%m-%d}; {int(out['stopped'].sum())} have stopped trading")
    for d in doubts:
        print("Unexplained jump:", d)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--through", type=int, help="last year of price files to use")
    run(parser.parse_args().through)
