"""Write the files the website is built from.

  site/data/ipos.json    one record per IPO
  site/data/paths.json   weekly value of Rs 100 at the issue price, next to the Nifty 500, per IPO
  site/data/meta.json    dates and counts for the page footers and the methodology page

The files are not committed: the repo is public, and whether the site may republish exchange data
is not settled. Run after listings.py and notice_coverage.py for each year, and long_returns.py:

  python -m pipeline.export_site
"""
from __future__ import annotations

import datetime as dt
import json
import re
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

from pipeline import long_returns, names
from pipeline.listings import ipo_listing_notices

WORK = long_returns.WORK
OUT = long_returns.ROOT / "site" / "data"

_SMALL = {"and", "of", "the", "for", "in", "on", "to"}
# Abbreviations the sources sometimes write in capitals only, or title-case ("Cnc")
_KEEP_UPPER = {"BSE", "CNC", "DOMS", "EMS", "EPACK", "EPC", "ESAF", "EV", "FMCG", "GPS", "HVAC", "HVAX", "II", "III",
               "IKIO", "IRM", "IT", "KHFM", "KPIT", "LED", "LPG", "MOIL", "MSTC", "NSE", "OSFM", "PVC", "QMS", "RITES",
               "RNFI", "SIS", "SME", "TBO", "TGIF", "TV", "UK", "US", "USA", "WOL"}


_FIXES = {"Nirman Agri Gentics": "Nirman Agri Genetics", "WOL 3d India": "WOL 3D India"}


def clean_name(raw: str) -> str:
    """"SILVER TOUCH TECHNOLOGIES LTD." -> "Silver Touch Technologies": no legal suffix, no shouting."""
    s = re.sub(r"\s*\((?:formerly|previously|erstwhile)\b.*$", "", raw.strip(), flags=re.I)
    s = re.sub(r"\s*\((?:BSE )?(?:SME|start-?up)[^)]*\)\s*$", "", s, flags=re.I)
    s = re.sub(r"[\s,]*\b(?:pvt\.?\s+)?(?:limited|ltd|l)\.?$", "", s, flags=re.I).strip(" .,-")
    s = re.sub(r"\bLimied$", "", re.sub(r"\s+", " ", s)).strip().replace(" AND ", " and ")
    if s == s.upper() or s.replace(" and ", " ").isupper():
        s = s.upper()
        words = []
        for i, w in enumerate(s.split(" ")):
            letters = re.sub(r"[^A-Z]", "", w)
            initials = "." in w[:-1] or len(letters) <= 1 or not re.search(r"[AEIOUY]", letters)
            if i and w.lower() in _SMALL:
                words.append(w.lower())
            elif letters in _KEEP_UPPER or initials and len(letters) <= 4:
                words.append(w)
            else:
                words.append(re.sub(r"[A-Z]+", lambda m: m[0].capitalize(), w))
        s = " ".join(words)
    return re.sub(r"\b[A-Z][a-z]+\b", lambda m: m[0].upper() if m[0].upper() in _KEEP_UPPER - {"IT", "US"} else m[0], s)


def slugify(name: str) -> str:
    s = re.sub(r"['\u2019.]", "", name.lower().replace("&", " and "))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def unique_slugs(d: pd.DataFrame) -> list[str]:
    """The name alone if only one IPO has it, else with the listing year, else with the date."""
    base = d["name"].map(slugify)
    by_year = base + "-" + d["listed"].str[:4]
    out = base.where(~base.duplicated(keep=False), by_year)
    out = out.where(~out.duplicated(keep=False), base + "-" + d["listed"])
    if out.duplicated().any():
        raise SystemExit(f"Two IPOs share a page address: {sorted(out[out.duplicated()])}")
    return out.tolist()


def _key(s: str) -> str:
    s = re.sub(r"\((?:india|i)\)|\bindia\b", "", clean_name(s).lower().replace("&", "and"))
    return re.sub(r"[^a-z0-9]", "", s)


def misspelt(a: str, b: str) -> bool:
    """The same name with a typing slip in one of them."""
    a, b = _key(a), _key(b)
    return a != b and SequenceMatcher(None, a, b).ratio() >= 0.93


def same_name(a: str, b: str) -> bool:
    """The same words, apart from typing slips, spelling of "and" and shortened forms."""
    ka, kb = _key(a), _key(b)
    return ka.startswith(kb) or kb.startswith(ka) or misspelt(a, b)


def _year(year: int) -> pd.DataFrame:
    nse = pd.read_csv(WORK / f"nse_ipos_{year}.csv")
    cov = pd.read_csv(WORK / f"bse_notice_coverage_{year}.csv")
    cov = cov[~cov["never_traded"]]
    notices, _ = ipo_listing_notices(year)
    notices = notices.drop_duplicates("isin", keep="last").set_index("isin")

    on_bse = cov[cov["listed_on"] != "BSE only"].drop_duplicates("isin").set_index("isin")
    a = pd.DataFrame({
        "isin": nse["isin"], "symbol": nse["symbol"], "raw_name": nse["name"], "board": nse["board"],
        "listed": nse["listing_date"].str[:10], "issue": nse["issue_price"], "open": nse["listing_open"],
        "close": nse["listing_close"], "gain": nse["listing_gain_pct"], "notice": nse["notice"]})
    a["exchange"] = ["NSE and BSE" if pd.notna(p) else "NSE" for p in a["isin"].map(on_bse["notice_issue_price"])]
    only = cov[cov["listed_on"] == "BSE only"]
    b = pd.DataFrame({
        "isin": only["notice_isin"], "board": only["board"], "listed": only["notice_listing_date"].str[:10],
        "issue": only["notice_issue_price"], "open": only["first_bse_open"], "exchange": "BSE"})
    b["notice"] = b["isin"].map(notices["notice"])
    d = pd.concat([a, b], ignore_index=True)
    more = cov.assign(key=cov["isin"].fillna(cov["notice_isin"])).drop_duplicates("key").set_index("key")
    for ours, theirs in (("bseCode", "scrip_code"), ("lot", "market_lot"), ("anchorShares", "anchor_shares"),
                         ("anchorPrice", "anchor_price"), ("anchorNotice", "anchor_notice")):
        d[ours] = d["isin"].map(more[theirs])
    d["notice_name"] = d["isin"].map(notices["company"])
    return d.assign(year=year)


def _names(d: pd.DataFrame, seen: pd.DataFrame) -> pd.DataFrame:
    """The name at the IPO, and today's name where it differs."""
    by_symbol = dict(tuple(seen.sort_values("first").groupby("symbol")))
    full, now = [], []
    for r in d.itertuples():
        g = by_symbol.get(r.symbol)
        early = None
        if g is not None:
            near = g[g["last"] >= pd.Timestamp(r.listed)]
            early = near["name"].iloc[0] if len(near) else None
        notice = r.notice_name if isinstance(r.notice_name, str) else None
        if notice and notice != notice.upper():
            # BSE's notices have a few typing slips ("Nirman Agri Gentics"); NSE's spelling wins then.
            name = early if early and early != early.upper() and misspelt(early, notice) else notice
        else:
            name = early or notice or r.raw_name
        full.append(_FIXES.get(clean_name(name), name))
        g = by_symbol.get(r.last_symbol)
        latest = g.sort_values("last")["name"].iloc[-1] if g is not None else None
        now.append(clean_name(latest) if latest and not same_name(latest, name) else None)
    return d.assign(name=[clean_name(n) for n in full], nameNow=now)


def _weekly(path: pd.DataFrame, listed: pd.Timestamp) -> dict:
    """Last close of each week. Starts at 100 (the issue price) the day before listing."""
    last = path.groupby(path["date"].dt.to_period("W")).tail(1)
    last = pd.concat([path.head(1), last]).drop_duplicates("date")
    return {"d": [-1, *((last["date"] - listed).dt.days.tolist())],
            "v": [100, *last["value"].round(1).tolist()], "b": [100, *last["nifty500"].round(1).tolist()]}


def _record(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        if v is None or v is pd.NA or isinstance(v, float) and v != v:
            continue
        if hasattr(v, "item"):
            v = v.item()
        out[k] = int(v) if isinstance(v, float) and v.is_integer() else v
    return out


def run() -> None:
    long = pd.read_csv(WORK / "ipo_long_returns.csv", parse_dates=["last_trade", "data_end"])
    data_end = long["data_end"].iloc[0]
    years = sorted(int(f.stem[-4:]) for f in WORK.glob("bse_notice_coverage_20[0-9][0-9].csv"))
    with ProcessPoolExecutor(3) as pool:
        d = pd.concat(pool.map(_year, years), ignore_index=True)
    d = d.sort_values(["listed", "isin"]).reset_index(drop=True)
    if d["isin"].duplicated().any():
        raise SystemExit(f"Listed twice: {d.loc[d['isin'].duplicated(), 'isin'].tolist()}")
    missing = set(d.loc[d["symbol"].notna(), "isin"]) - set(long["isin"])
    if missing:
        raise SystemExit(f"Run long_returns.py again: no returns for {sorted(missing)}")

    short = pd.concat([pd.read_csv(WORK / f"nse_ipos_{y}.csv") for y in years]).set_index("isin")
    d = d.merge(long.drop(columns=["symbol", "data_end"]), on="isin", how="left")
    d = _names(d, names.names_seen(min(years), data_end.year))
    d["slug"] = unique_slugs(d)
    changes = pd.read_csv(WORK / "ipo_share_changes.csv")
    changes = {k: [[r.date[:10], round(r.factor, 4)] for r in g.itertuples()] for k, g in changes.groupby("isin")}

    records = []
    for r in d.to_dict("records"):
        out = {k: r[k] for k in ("slug", "name", "nameNow", "year", "listed", "exchange", "board", "symbol", "isin",
                                 "issue", "open", "close", "lot", "anchorShares", "anchorPrice", "anchorNotice", "notice")}
        out["bseCode"] = str(int(r["bseCode"])) if r["bseCode"] == r["bseCode"] else None
        out["gain"] = r["gain"]
        if r["isin"] in short.index:
            s = short.loc[r["isin"]]
            for h in (30, 90, 180):
                out[f"r{h}d"], out[f"n{h}d"] = s[f"ret_d{h}_pct"], s[f"nifty500_d{h}_pct"]
            for h in ("1y", "3y", "5y", "10y"):
                out[f"r{h}"], out[f"n{h}"] = r[f"ret_{h}_pct"], r[f"nifty500_{h}_pct"]
            out["rNow"], out["nNow"] = r["ret_now_pct"], r["nifty500_now_pct"]
            for w in long_returns.BUY_AFTER_DAYS:
                for h in long_returns.HOLD_YEARS:
                    out[f"buy{w}h{h}"], out[f"idx{w}h{h}"] = r[f"buy_{w}d_hold_{h}y_pct"], r[f"nifty500_{w}d_hold_{h}y_pct"]
            if r["stopped"]:
                out["lastTrade"] = f"{r['last_trade']:%Y-%m-%d}"
            events = [[date, kind, what] for issuer, date, kind, what, *_ in long_returns.EVENTS
                      if r["isin"].startswith(issuer)]
            if events:
                out["events"] = events
            if r["last_symbol"] != r["symbol"]:
                out["symbolNow"] = r["last_symbol"]
            out["shareChanges"] = changes.get(r["isin"])
        records.append(_record({k: round(v, 2) if isinstance(v, float) else v for k, v in out.items()}))

    paths = pd.read_pickle(WORK / "ipo_paths.pkl")  # written by long_returns.py on this machine
    weekly = {r["slug"]: _weekly(paths[r["isin"]], pd.Timestamp(r["listed"])) for r in records if r["isin"] in paths}
    meta = {"dataEnd": f"{data_end:%Y-%m-%d}", "built": f"{dt.date.today()}", "firstYear": min(years), "lastYear": max(years)}

    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("ipos", records), ("paths", weekly), ("meta", meta)):
        (OUT / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))
        print(f"{name}.json {(OUT / f'{name}.json').stat().st_size / 1e6:.1f} MB")
    print(f"{len(records)} IPOs, {min(years)}-{max(years)}, returns to {meta['dataEnd']}")


if __name__ == "__main__":
    run()
