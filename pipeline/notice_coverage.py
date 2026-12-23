"""How much of a year's IPO class BSE's notices cover, and whether they agree
with the price files.

Needs the year's NSE IPO list (pipeline.listings), BSE price files, and BSE
notices from mid-December of the year before (anchor allocations for early
January listings are announced then).

Usage:
  python -m pipeline.notice_coverage --year 2024
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import subprocess
from pathlib import Path

import pandas as pd
import requests

from pipeline import bse_bhavcopy, bse_notices, checks
from pipeline.nse_bhavcopy import UA

ROOT = Path(__file__).resolve().parent.parent
WORK_DIR = ROOT / "data" / "work"


def bse_boards(listings: pd.DataFrame, new_bse: pd.DataFrame) -> pd.Series:
    """Board of each BSE listing: from the group it first traded in, else the group in its notice.

    BSE's price file goes first because a notice's group can't always be read: Tipco Engineering and
    Autofurnish (2026) are SME issues whose missing group used to make them mainboard. With neither
    source the board is "Unknown", never a guess.
    """
    traded = new_bse.drop_duplicates("symbol").set_index("symbol")["series"]
    group = listings["scrip_code"].map(traded).fillna(listings["group"])
    board = group.isin(bse_bhavcopy.SME_GROUPS).map({True: "SME", False: "Mainboard"})
    return board.where(group.notna(), "Unknown")


def bse_new_listings(year: int) -> pd.DataFrame:
    """Shares that first traded on BSE in the year with a previous close of 0."""
    bse = bse_bhavcopy.load_range(dt.date(year - 1, 12, 1), dt.date(year, 12, 31))
    first = bse.sort_values("date").groupby("symbol", as_index=False).first()
    new = first[(first["prev_close"] == 0) & (first["date"].dt.year == year)]
    return new.assign(sme=new["series"].isin(bse_bhavcopy.SME_GROUPS))


_OTHER_LISTING_KINDS = [  # checked in order against the listing notice that names the scrip code
    ("scheme of arrangement or demerger", r"schema\.asp|scheme of arrangement|demerg|amalgamat"),
    ("rights entitlement", r"rights entitlement|letters? of rights|rights renunciation"),
    ("new shares of a listed company", r"new securities|new equity shares"),
    ("bonus shares", r"\bbonus\b"),
    ("partly paid shares", r"partly paid"),
    ("fund units", r"\bETF\b|mutual fund|\bunits\b"),
    ("permitted or direct listing", r"IndoNext|permitted (?:category|to trade)|permission to trade|direct listing|"
                                    r"regional stock exchange|other stock exchange|^\W*(?:Sub\W*)?Trading in equity"),
    ("relisting", r"relist(?!ed scrips)|revocation of suspension"),  # IPO notices mention "Relisted Scrips"
    ("MENTIONS A PUBLIC ISSUE", r"public issue|initial public offer|\bIPO\b"),
]


def other_new_listings(year: int, new_bse: pd.DataFrame, listings: pd.DataFrame) -> pd.DataFrame:
    """BSE new listings without an IPO listing notice, each labelled by the first listing or
    trading notice that names its scrip code. Anything that mentions a public issue, or
    that no notice explains, needs a look by hand."""
    import re
    rest = new_bse[~new_bse["symbol"].astype(str).isin(set(listings["scrip_code"].dropna()))].copy()
    codes = set(rest["symbol"].astype(str))
    first_notice: dict[str, dict] = {}
    advance: dict[str, str] = {}
    unread: dict[str, str] = {}
    for notice in bse_notices.load_range(dt.date(year - 1, 10, 1), dt.date(year, 12, 31)):
        subject = notice["subject"]
        # Word boundaries keep out "Shortlisting of scrips" (surveillance notices, 2017).
        if (not re.search(r"\blisting|\btrading|permission to trade", subject, re.I)
                or re.search(r"delisting|discontinu", subject, re.I)):
            continue
        for code in set(re.findall(r"\b\d{6}\b", notice["subject"] + " " + notice["content"][:3000])) & codes:
            first_notice.setdefault(code, notice)
            # Since June 2016 BSE announces a listing "in due course" before the priced notice.
            if (re.search(r"in due course", notice["content"], re.I)
                    and re.match(r"\W*Listing of Equity Shares", subject, re.I)):
                advance.setdefault(code, notice["notice"])
            if re.search(r"allotment in the public issue|current public issue", notice["content"], re.I):
                unread.setdefault(code, notice["notice"])

    ipo_codes = pd.to_numeric(listings["scrip_code"], errors="coerce").dropna()
    first_ipo_code = int(ipo_codes.min()) if len(ipo_codes) else None
    names = dict(zip(rest["symbol"].astype(str), rest["name"].astype(str).str.strip()))
    series = dict(zip(rest["symbol"].astype(str), rest["series"].astype(str).str.strip()))
    # BSE also lists second codes of companies already trading, without a notice: "PVR LTD*"
    # (tiny volumes, a few days) or 632215 beside Axis Bank's 532215 (2013). They are recognised
    # by a same-named code trading that day at a close within 10%, or by the main code 100000
    # lower (an inference). Short names collide: the demerged "PANKAJ POLY" (2012) shares its
    # name with its parent but not its price.
    bse = bse_bhavcopy.load_range(dt.date(year, 1, 1), dt.date(year, 12, 31))
    norm = bse["name"].astype(str).str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    closes = list(zip(bse["date"], norm, bse["symbol"].astype(str), bse["close"]))
    traded_codes = set(bse["symbol"].astype(str))
    first_day = dict(zip(rest["symbol"].astype(str), rest["date"]))
    first_close = dict(zip(rest["symbol"].astype(str), rest["close"]))

    def second_code(code: str) -> bool:
        name = re.sub(r"[^A-Z0-9]", "", names[code].upper())
        same_name = any(d == first_day[code] and n == name and c != code
                        and abs(close / first_close[code] - 1) <= 0.10 for d, n, c, close in closes)
        return (names[code].endswith("*") or same_name
                or (code.startswith("6") and str(int(code) - 100000) in traded_codes))

    def kind(code: str) -> tuple[str, str]:
        # Either of these could be an IPO whose notice is missing or that the parser cannot read.
        if code in unread:
            return "MENTIONS A PUBLIC ISSUE", unread[code]
        if code in advance:
            return "ADVANCE NOTICE, no priced notice", advance[code]
        notice = first_notice.get(code)
        if notice is None:
            if second_code(code):
                return "second code of a listed company (by name or code)", ""
            # "EIHLR", "BAJFINANCER" (75xxxx) trade during that company's rights issue (by name);
            # since 2020 rights entitlements trade as series R ("GRASIM-RE").
            if series[code] == "R" or names[code].endswith("-RE"):
                return "rights entitlements (by series)", ""
            if code.startswith("75") and names[code].endswith("R"):
                return "rights letters (by name)", ""
            # No issue is priced below ₹1: "REHSPM" and four like it opened at ₹0.02–0.33 (2019).
            if first_close[code] < 1:
                return "first trade below ₹1 (too low for an issue)", ""
            # BSE issues codes in sequence, and each year's IPO codes start above the previous
            # year's (checked 2010-2016). A code below the year's first IPO code was issued in an
            # earlier year: closed-end fund units or an older company first trading now (2016).
            if first_ipo_code is not None and int(code) < first_ipo_code:
                return "code issued before this year's IPO codes", ""
            return "no notice names this code", ""
        # The subject names the kind of security more reliably than the body does.
        for text in (notice["subject"], notice["content"]):
            for label, pattern in _OTHER_LISTING_KINDS:
                if re.search(pattern, text, re.I | re.M):
                    return label, notice["notice"]
        # A listing notice that never mentions an issue is a company listed elsewhere joining BSE
        # (M.K. Exim, Satin Creditcare, 2015). Any mention of an issue is left for a look by hand,
        # in case it is an IPO notice the parser cannot read.
        if (bse_notices._LISTING_SUBJECT.match(notice["subject"])
                and not re.search(r"issue price|public issue|initial public|\bIPO\b(?! and other)", notice["content"], re.I)):
            return "listing without an issue (no price in the notice)", notice["notice"]
        # An old code resuming trade, e.g. after a suspension for unpaid fees (Spaceage, 2019).
        if first_ipo_code is not None and int(code) < first_ipo_code:
            return "code issued before this year's IPO codes", notice["notice"]
        return "other: " + notice["subject"][:60], notice["notice"]

    rest[["kind", "notice"]] = [kind(str(c)) for c in rest["symbol"]]
    return rest


def letter_text(url: str, session: requests.Session) -> str | None:
    """Text of an anchor allocation letter (downloaded if needed), or None if it isn't a PDF with text."""
    path = bse_notices.fetch_attachment(url, session)
    if path.read_bytes()[:4] != b"%PDF":
        return None
    text = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True).stdout
    return text if text.strip() else None


def match_anchors(anchors: pd.DataFrame, listings: pd.DataFrame, nse_names: pd.DataFrame | None = None) -> pd.Series:
    """ISIN for each anchor notice, by company name: the name in its BSE listing notice; failing that
    NSE's master list, for companies listed on NSE only (BSE Ltd, CDSL); failing that a listing
    notice's name spelt almost the same ("Loveable" and "Lovable Lingerie", "GNA" and "G N A Axles")."""
    by_key = listings.drop_duplicates("key").set_index("key")["isin"]
    by_prefix = (listings.assign(p=listings["key"].str.split().str[:3].str.join(" "))
                 .drop_duplicates("p", keep=False).set_index("p")["isin"])
    prefix = anchors["key"].str.split().str[:3].str.join(" ")
    isin = anchors["key"].map(by_key).fillna(prefix.map(by_prefix))
    if nse_names is not None:
        names = nse_names.assign(key=nse_names["name"].map(bse_notices.name_key)).drop_duplicates("key", keep=False)
        isin = isin.fillna(anchors["key"].map(names.set_index("key")["isin"]))
    compact = {k.replace(" ", ""): v for k, v in by_key.items()}
    for i in isin.index[isin.isna()]:
        close = difflib.get_close_matches(anchors.at[i, "key"].replace(" ", ""), compact, n=1, cutoff=0.93)
        if close:
            isin[i] = compact[close[0]]
    return isin


def run(year: int, letters: bool = True) -> pd.DataFrame:
    listings, anchors = bse_notices.ipo_notices(dt.date(year - 1, 12, 15), dt.date(year, 12, 31))
    listings = listings[pd.to_datetime(listings["listing_date"]).dt.year == year]
    anchors["isin"] = match_anchors(anchors, listings, checks.master_list())
    unmatched = anchors[anchors["isin"].isna()]
    if len(unmatched):  # offers that never listed, or listed outside this year
        print("Anchor notices matched to no listing: " + ", ".join(
            f"{r.company} ({r.notice})" for r in unmatched.itertuples()))
    # A correction can replace the letter without repeating the figures (Tree House, 2011).
    letters_by_isin = anchors.dropna(subset=["isin", "letter_url"]).groupby("isin")["letter_url"].last()
    # Keep the latest notice that gives the anchor shares: a follow-up may only attach the
    # company's letter (PNC Infratech, 2015), and a revision replaces the figures (IEX, 2017).
    anchors = (anchors.dropna(subset=["isin"]).assign(_has=lambda d: d["anchor_shares"].notna())
               .sort_values("_has", kind="stable").drop_duplicates("isin", keep="last").drop(columns="_has"))
    anchors["letter_url"] = anchors["isin"].map(letters_by_isin)
    # Notices are matched on the issuer part of the ISIN (first 7 characters): our IPO
    # list keeps a company's latest ISIN, which changes after a split (Bajaj Corp, 2010).
    listings["issuer"] = listings["isin"].str[:7]
    anchors["issuer"] = anchors["isin"].str[:7]

    # listings.py takes IPO status and issue price from these notices, so the checks below compare
    # against what NSE's price files say on their own (nse_base_price, nse_first_trade).
    ours = pd.read_csv(WORK_DIR / f"nse_ipos_{year}.csv", parse_dates=["listing_date", "nse_first_trade"])
    ours = ours[ours["likely_ipo"]].assign(issuer=lambda d: d["isin"].str[:7])
    excluded = pd.read_csv(WORK_DIR / f"nse_all_new_companies_{year}.csv", parse_dates=["nse_first_trade"])
    excluded = excluded[~excluded["likely_ipo"]].assign(issuer=lambda d: d["isin"].str[:7])
    excluded = excluded.drop_duplicates("issuer").set_index("issuer")
    new_bse = bse_new_listings(year)

    # One row per IPO: NSE IPOs, plus public issues listed on BSE only.
    nse = ours[["isin", "issuer", "symbol", "board", "listing_date", "issue_price", "nse_base_price",
                "nse_first_trade", "ipo_basis", "needs_review"]].assign(listed_on="NSE+BSE or NSE")
    bse_only = listings[~listings["issuer"].isin(set(ours["issuer"]))].copy()
    bse_only = pd.DataFrame({
        "isin": bse_only["isin"], "issuer": bse_only["issuer"], "symbol": bse_only["scrip_code"],
        "board": bse_boards(bse_only, new_bse),
        "listing_date": pd.to_datetime(bse_only["listing_date"]), "issue_price": None, "listed_on": "BSE only"})
    # An IPO notice for a company our NSE rules left out is a possible miss, not a BSE-only issue.
    on_nse = bse_only["issuer"].isin(excluded.index)
    bse_only.loc[on_nse, "listed_on"] = "NSE, excluded by our rules"
    bse_only.loc[on_nse, "symbol"] = bse_only.loc[on_nse, "issuer"].map(excluded["symbol"])
    for col in ("nse_base_price", "nse_first_trade"):
        bse_only[col] = bse_only["issuer"].map(excluded[col])
    bse_only["excluded_because"] = bse_only["issuer"].map(excluded["not_ipo_reasons"])
    ipos = pd.concat([nse, bse_only], ignore_index=True)
    ipos["needs_review"] = ipos["needs_review"].fillna(False).astype(bool)

    ln = listings.drop_duplicates("issuer").set_index("issuer")
    ipos["notice_isin"] = ipos["issuer"].map(ln["isin"])
    ipos["notice_issue_price"] = ipos["issuer"].map(ln["issue_price"])
    ipos["notice_listing_date"] = pd.to_datetime(ipos["issuer"].map(ln["listing_date"]))
    ipos["market_lot"] = ipos["issuer"].map(ln["market_lot"])
    ipos["scrip_code"] = ipos["issuer"].map(ln["scrip_code"])
    an = anchors.drop_duplicates("issuer").set_index("issuer")
    ipos["anchor_shares"] = ipos["issuer"].map(an["anchor_shares"])
    ipos["anchor_price"] = ipos["issuer"].map(an["anchor_price"])
    ipos["anchor_notice"] = ipos["issuer"].map(an["notice"])

    # BSE-only issues: check the notice against BSE's own price file.
    first_bse = new_bse.set_index("symbol")
    is_bse_only = ipos["listed_on"] == "BSE only"
    ipos.loc[is_bse_only, "first_bse_trade"] = ipos.loc[is_bse_only, "scrip_code"].map(first_bse["date"])
    ipos.loc[is_bse_only, "first_bse_open"] = ipos.loc[is_bse_only, "scrip_code"].map(first_bse["open"])
    ipos["listing_postponed"] = ipos["issuer"].map(ln["postponed"]).fillna(False).astype(bool)
    # A BSE-only issue with a listing notice but no trade never listed (e.g. Trafiksol,
    # whose listing BSE postponed). It is reported, not counted as an IPO.
    ipos["never_traded"] = is_bse_only & ipos["first_bse_trade"].isna()

    session = requests.Session()
    session.headers["User-Agent"] = UA
    managers = {}
    for issuer, url in an["letter_url"].dropna().items():
        if issuer not in set(ipos["issuer"]):
            continue
        if not letters and not bse_notices.attachment_path(url).exists():
            managers[issuer] = "(letter not downloaded)"
            continue
        text = letter_text(url, session)
        managers[issuer] = ("; ".join(bse_notices.lead_managers(text)) or "(not named in letter)") if text \
            else "(no text in letter)"
    ipos["lead_managers"] = ipos["issuer"].map(managers)

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ipos.to_csv(WORK_DIR / f"bse_notice_coverage_{year}.csv", index=False)
    report(ipos, new_bse, listings)
    other = other_new_listings(year, new_bse, listings)
    other.to_csv(WORK_DIR / f"bse_other_new_listings_{year}.csv", index=False)
    report_other_listings(other, len(new_bse))
    return ipos


def report(ipos: pd.DataFrame, new_bse: pd.DataFrame, listings: pd.DataFrame) -> None:
    never = ipos[ipos["never_traded"]]
    ipos = ipos[~ipos["never_traded"]]
    has_notice = ipos["notice_issue_price"].notna()

    # Our NSE list checked against the notices, before the coverage table.
    review = ipos[ipos["needs_review"]]
    if len(review):
        print(f"Flagged for review (big listing-day fall): {len(review)}; confirmed by a BSE IPO notice: "
              f"{int(review['notice_issue_price'].notna().sum())}")
        unconfirmed = review[review["notice_issue_price"].isna()]
        if len(unconfirmed):
            print("  no IPO notice (probably not an IPO): " + ", ".join(unconfirmed["symbol"].astype(str)))
    missing = ipos[(ipos["listed_on"] == "NSE+BSE or NSE") & (ipos["board"] == "Mainboard") & ~has_notice
                   & ~ipos["needs_review"]]
    if len(missing):
        print("Mainboard IPOs in our list with no BSE IPO notice: " + ", ".join(missing["symbol"].astype(str)))
    excluded = ipos[ipos["listed_on"] == "NSE, excluded by our rules"]
    if len(excluded):
        print("BSE IPO notices for companies our NSE rules left out:")
        print(excluded[["symbol", "board", "notice_listing_date", "nse_first_trade", "notice_issue_price",
                        "nse_base_price", "excluded_because"]].to_string(index=False))
    # The coverage table counts confirmed IPOs only.
    ipos = ipos[~ipos["needs_review"] | has_notice]
    has_notice = ipos["notice_issue_price"].notna()
    has_anchor = ipos["anchor_shares"].notna()
    named = ipos["lead_managers"].fillna("").str.len().gt(0) & ~ipos["lead_managers"].fillna("").str.startswith("(")
    groups = ipos.groupby(["listed_on", "board"])
    table = pd.DataFrame({
        "ipos": groups.size(),
        "listing_notice": has_notice.groupby([ipos["listed_on"], ipos["board"]]).sum(),
        "anchor_notice": has_anchor.groupby([ipos["listed_on"], ipos["board"]]).sum(),
        "lead_managers_named": named.groupby([ipos["listed_on"], ipos["board"]]).sum(),
    })
    print(table.to_string())

    nse = ipos[(ipos["listed_on"] != "BSE only") & has_notice]
    same_price = nse["notice_issue_price"] == nse["nse_base_price"]
    same_date = nse["notice_listing_date"] == nse["nse_first_trade"]
    print(f"\nNSE IPOs with a BSE listing notice: {len(nse)}")
    print(f"  issue price agrees with NSE's price files: {int(same_price.sum())}")
    print(f"  listing date agrees with NSE's first trade: {int(same_date.sum())}")
    differs = nse[~(same_price & same_date)]
    if len(differs):
        print(differs[["symbol", "notice_issue_price", "nse_base_price", "notice_listing_date", "nse_first_trade"]]
              .to_string(index=False))
    anchored = ipos[has_anchor & ipos["notice_issue_price"].notna()]
    ratio = anchored["anchor_price"] / anchored["notice_issue_price"]
    print(f"\nAnchor notices: {len(anchored)}; anchor price equals issue price: {int((ratio == 1).sum())}, "
          f"below: {int((ratio < 1).sum())} (anchors pay the difference), above: {int((ratio > 1).sum())}")
    # A price band's cap is at most 120% of its floor, so an anchor price more than 20% away
    # from the issue price means the band was cut after the anchor book (Claris Lifesciences, 2010:
    # anchors at 293, issue at 228; Adlabs, 2015: 221 and 180) or belongs to another offer.
    other_offer = anchored[(ratio > 1.2) | (ratio < 1 / 1.2)]
    if len(other_offer):
        print("  more than a price band apart (a band cut after the anchor book, or another offer):")
        print(other_offer[["symbol", "anchor_notice", "anchor_price", "notice_issue_price"]].to_string(index=False))

    bo = ipos[ipos["listed_on"] == "BSE only"]
    print(f"\nPublic issues listed on BSE only: {len(bo)} ({int((bo['board'] == 'SME').sum())} SME)")
    if len(never):
        print(f"  with a listing notice but no trade (not counted): {len(never)}; postponed by BSE: "
              f"{int(never['listing_postponed'].sum())}; ISINs {', '.join(never['isin'])}")
    print(f"  first BSE trade on the notice's listing date: "
          f"{int((bo['first_bse_trade'] == bo['notice_listing_date']).sum())}")
    gain = bo["first_bse_open"] / bo["notice_issue_price"] - 1
    print(f"  listing-day open vs issue price: median {gain.median():+.1%}, range {gain.min():+.1%} to {gain.max():+.1%}")
    sme_new = new_bse[new_bse["sme"]]
    covered = sme_new["symbol"].isin(set(listings["scrip_code"]))
    print(f"\nBSE SME new listings in the price files: {len(sme_new)}; with a public-issue listing notice: "
          f"{int(covered.sum())}")
    if (~covered).any():
        print(sme_new[~covered][["date", "symbol", "name", "series", "open"]].to_string(index=False))


def report_other_listings(other: pd.DataFrame, total: int) -> None:
    print(f"\nBSE new listings: {total}; without an IPO listing notice: {len(other)}")
    print("  " + ", ".join(f"{k}: {v}" for k, v in other["kind"].str.split(":").str[0].value_counts().items()))
    look = other[other["kind"].str.startswith(("MENTIONS", "ADVANCE", "no notice", "other"))]
    if len(look):
        print("  to check by hand:")
        print(look[["date", "symbol", "name", "series", "kind", "notice"]].to_string(index=False))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--no-letters", action="store_true",
                        help="don't download anchor letters, only read those already on disk")
    args = parser.parse_args(argv)
    run(args.year, letters=not args.no_letters)


if __name__ == "__main__":
    main()
