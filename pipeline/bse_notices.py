"""BSE's exchange notices: listing details, issue prices and anchor allocations.

BSE numbers its notices by day: 20241014-1, 20241014-2, ... Each has a page at
www.bseindia.com with its category, subject, text and attachments. A number
past the day's last notice returns an empty page, so a day is scanned until
several numbers in a row come back empty. Days without notices (weekends,
holidays) cost only those few requests.

Two notice types matter for IPOs:
- "Listing of Equity Shares of X", the version that gives the listing date:
  issue price, total shares listed (not the issue size), ISIN, scrip code, market lot (the lot size for
  SME issues) and allotment date.
- "Public Issue of X - Allocation to Anchor Investors": anchor shares and
  price, with the company's allocation letter attached (it names every anchor
  investor and the lead managers).

This address holds notices up to 13 March 2026. Later ones are PDFs at another
address: see bse_notice_pdfs.py, which saves them in the same form.

Usage:
  python -m pipeline.bse_notices fetch --start 2023-12-15 --end 2024-12-31
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import html
import itertools
import json
import re
import time
from pathlib import Path

import requests

from pipeline import bse_bhavcopy, nse_bhavcopy
from pipeline.nse_bhavcopy import DELAY_S, UA

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "bse_notices"
URL = "https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page={day:%Y%m%d}-{n}"
EMPTY_IN_A_ROW = 8      # numbering sometimes skips a number or two
MAX_PER_DAY = 400
# On 26 Aug 2014 and 12 May 2021 a gap longer than that came after the first few numbers. A weekday
# with so few notices is either a holiday, a one-hour Diwali session or such a gap: look further.
FEW_NOTICES = 10
LOOK_FURTHER_TO = 100
REFUSED = {403, 429}
NEW_SYSTEM = dt.date(2026, 3, 14)  # from this day BSE publishes notices as PDFs, at another address

_FIELDS = re.compile(r"Notice No\.\s*(\S+)\s*Notice Date\s*(.*?)\s*Category\s*(.*?)\s*Segment\s*(.*?)"
                     r"\s*Subject\s*(.*?)\s*Content\s*(.*)")
_ATTACHMENT = re.compile(r"href=['\"]?(https://www\.bseindia\.com/markets/MarketInfo/DownloadAttach\.aspx"
                         r"\?id=[^'\" >]+)['\"]?[^>]*>([^<]*)</a>")


def path_for(day: dt.date) -> Path:
    return RAW_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.jsonl.gz"


def page_text(page: str) -> str:
    body = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).replace("\xa0", " ").strip()


def parse_notice(page: str) -> dict | None:
    """Fields of a notice page, or None if the page is empty (no such notice)."""
    m = _FIELDS.search(page_text(page))
    if not m:
        return None
    number, date, category, segment, subject, content = m.groups()
    attachments = [{"name": html.unescape(name).strip(), "url": html.unescape(url)}
                   for url, name in _ATTACHMENT.findall(page)]
    subject = re.sub(r"\s*Attachments\s.*$", "", subject)  # attachment names follow the subject
    return {"notice": number, "date": date, "category": category, "segment": segment,
            "subject": subject, "content": content, "attachments": attachments}


def _get(session: requests.Session, url: str, missing: frozenset[int] = frozenset()) -> requests.Response:
    """Fetch a page, retrying dropped connections and server errors but never a refusal.
    A status in `missing` is an answer (no such notice), not an error."""
    for attempt in range(4):
        try:
            r = session.get(url, timeout=60)
        except requests.RequestException as exc:
            if attempt == 3:
                raise
            reason = type(exc).__name__
        else:
            if r.status_code == 200 or r.status_code in missing:
                return r
            reason = r.status_code
            if r.status_code in REFUSED:
                # A refusal or rate limit from the site means stop, not retry.
                raise SystemExit(f"Stopping: BSE refused {url} with {r.status_code}")
        print(f"  retrying after {reason}: {url}", flush=True)
        time.sleep(5 * 3 ** attempt)
    r.raise_for_status()
    return r


def _was_trading_day(day: dt.date) -> bool:
    """Whether either exchange has a price file for the day. Download those first."""
    return nse_bhavcopy.path_for(day).exists() or bse_bhavcopy.path_for(day).exists()


def scan_day(day: dt.date, ask) -> list:
    """Every notice of a day. ask(n) returns notice n, or None and what BSE sent instead."""
    found, empty = [], 0
    for n in range(1, MAX_PER_DAY):
        notice, instead = ask(n)
        if notice is None:
            empty += 1
            few = day.weekday() < 5 and len(found) < FEW_NOTICES
            if empty >= EMPTY_IN_A_ROW and (not few or n >= LOOK_FURTHER_TO):
                break
        else:
            empty = 0
            found.append(notice)
        time.sleep(DELAY_S)
    if not found and _was_trading_day(day):
        # Every trading day from 2010 to 2024 has notices. BSE moved its notices on 14 Mar 2026: this
        # address still answers 200 for later dates, but the pages are empty, and 31 trading days
        # were saved as having none before anyone noticed.
        raise SystemExit(f"Stopping: no notices on {day}, a trading day. BSE may have moved the page or "
                         f"stopped serving us. Last page began: {page_text(instead)[:200]!r}")
    return found


def fetch_day(day: dt.date, session: requests.Session) -> int:
    """Scan one day's notices and save them. Returns the number found."""
    target = path_for(day)
    if target.exists():
        return -1

    def ask(n):
        r = _get(session, URL.format(day=day, n=n))
        notice = parse_notice(r.text)
        return (None, r.text) if notice is None else ({**notice, "n": n, "html": r.text}, None)
    save_day(day, found := scan_day(day, ask))
    return len(found)


def save_day(day: dt.date, found: list[dict]) -> None:
    target = path_for(day)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        for notice in found:
            fh.write(json.dumps(notice, ensure_ascii=False) + "\n")
    tmp.rename(target)


def fetch_range(start: dt.date, end: dt.date) -> None:
    if end >= NEW_SYSTEM:
        raise SystemExit(f"Notices from {NEW_SYSTEM} on are PDFs: use python -m pipeline.bse_notice_pdfs")
    session = requests.Session()
    session.headers["User-Agent"] = UA
    day = start
    while day <= end:
        n = fetch_day(day, session)
        print(f"{day} {'cached' if n < 0 else n}", flush=True)
        day += dt.timedelta(days=1)


def load_range(start: dt.date, end: dt.date, with_html: bool = False) -> list[dict]:
    out = []
    day = start
    while day <= end:
        path = path_for(day)
        if path.exists():
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                for line in fh:
                    notice = json.loads(line)
                    if not with_html:
                        notice.pop("html", None)
                    notice["day"] = day
                    out.append(notice)
        day += dt.timedelta(days=1)
    return out


# ------------------------------------------------------------------ parsing

# Usually "Listing of Equity Shares of X"; sometimes just "Listing of X" (Nexxus Petro, Oct 2024).
# When a listing was held up, the price can come only in a later "Trading of Equity Shares of X"
# notice (Vaswani Industries, 2011, after a SAT order).
# Other listings also quote an issue price, so the short form must not name another kind
# of security: "new securities" (QIPs, preferential, ESOPs), rights, debt, bonus shares,
# or units of InvITs and REITs.
_LISTING_SUBJECT = re.compile(
    r"^\W*(?:Listing of (?:the\s+)?|Trading of (?=Equity Shares of))(?:Equity Shares of\s+|(?!new\b|partly\b|debt\b|bonus\b|units?\b|securit|\d)(?=\S))(.+?)\.?$",
    re.I)
_NOT_AN_IPO_SUBJECT = re.compile(
    r"Further Public Offer|rights issue|\bbonus\b|warrant|debenture|bonds?\b|Depository Receipts"
    r"|\bunits\b|\bETF\b"  # "Listing of additional units of IDBI Gold ETF" (2011)
    r"|roll\s?-?over|\bFMP\b|fixed maturity|\bfund\b"
    r"|commercial paper", re.I)  # "Listing of Commercial Paper of Larsen & Toubro Limited" (2020)  # "Listing of Roll Over of TATA MF FMP ..." (2014)
_POSTPONED_SUBJECT = re.compile(r"^Postponement in Listing of (?:Equity Shares of )?(.+?)\.?$", re.I)
# In 2026 some leave out the dash ("LIMITED Allocation", "LimitedAllocation") or "Public Issue of".
_ANCHOR_SUBJECT = re.compile(r"(?:\b(Public (?:SME )?Issue|IPO|FPO) of |^)(.+?)\s*[-–]*\s*(?:Revised?\s+)?"
                             r"(?<!update on )(?<!update in )Allocation to Anchor\b", re.I)
# Infrastructure and real estate investment trusts also have anchor books (IRB InvIT Fund,
# India Grid Trust, 2017); they are not company IPOs.
# "Embassy Office Parks REIT (the "Embassy REIT")" (2019) puts the word before a parenthesis.
_TRUST = re.compile(r"\b(?:InvIT|REIT)\b|\b(?:Trust|Fund)\s*$", re.I)
# BSE's pages sometimes break words with a space ("Tues day", "202 4"), so a
# date allows spaces inside the weekday, the month and the year.
# 2010 notices also write "May 21 st 2010" and leave out commas; 2017 has "March 2 1 , 2017"
# and allotment dates as "29/09/2017".
_DATE = r"([A-Za-z][A-Za-z ]*?)\s+(\d(?:\s?\d)?)\s*(?:st|nd|rd|th)?\s*,?\s*(\d[\d ]{2,4}?\d)\b"
_DATE_DAY_FIRST = r"(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]+)\s*,?\s*(\d[\d ]{2,4}?\d)\b"


def _num(text: str | None) -> float | None:
    return float(re.sub(r"[,\s]", "", text)) if text else None


def _search(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.I)
    return m.group(1).strip() if m else None


def _date_after(label: str, text: str) -> dt.date | None:
    """The date right after a label, written month first ("January 5, 2010") or,
    in some 2010 notices, day first ("25 th August, 2010")."""
    m = re.search(label + r"\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", text, re.I)
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    for pattern, order in ((_DATE, (0, 1, 2)), (_DATE_DAY_FIRST, (1, 0, 2))):
        m = re.search(label + r"\s*" + pattern, text, re.I)
        if not m:
            continue
        month, day, year = (m.group(i + 1).replace(" ", "") for i in order)
        try:
            return dt.datetime.strptime(f"{month} {day} {year}", "%B %d %Y").date()
        except ValueError:
            return None
    return None


def isin_is_valid(isin: str) -> bool:
    """Whether an ISIN's last digit is the check digit of the rest (true of every INE code in the price files)."""
    digits = "".join(str(int(c, 36)) for c in isin[:-1])
    total = sum(sum(divmod(int(c) * (2 if i % 2 == 0 else 1), 10)) for i, c in enumerate(reversed(digits)))
    return isin[-1].isdigit() and (total + int(isin[-1])) % 10 == 0


_LOOK_ALIKES = {a: pair for pair in ("0O", "1I", "5S", "8B", "2Z") for a in pair}


def repair_isin(read: str) -> str | None:
    """A company's equity ISIN as read from an image, with look-alike characters put right: the fewest
    changes that give INE + digit + 3 + "01" + digits and a valid check digit. None if two would do."""
    fits = re.compile(r"INE\d[0-9A-Z]{3}01\d{3}$")
    options: dict[int, list[str]] = {}
    for chars in itertools.product(*(_LOOK_ALIKES.get(c, c) for c in read[3:])):
        candidate = "INE" + "".join(chars)
        if fits.match(candidate) and isin_is_valid(candidate):
            options.setdefault(sum(a != b for a, b in zip(candidate, read)), []).append(candidate)
    best = options[min(options)] if options else []
    return best[0] if len(best) == 1 else None


def parse_listing(notice: dict) -> dict | None:
    """Details from a listing notice for an IPO, or None for any other notice
    (further public offers, rights issues and other listings included).

    Reads both layouts: 2024's ("Issue Price for the current Public issue Rs. 99",
    labelled fields) and 2010's ("Issue price: Rs. 490", scrip code and lot in a table)."""
    m = _LISTING_SUBJECT.match(notice["subject"])
    text = notice["content"]
    # Some issues are priced by investor category, and the first price given is taken:
    # "Issue Price: QIB & NII category : Rs. 985/-" (SKS Microfinance, 2010),
    # "Issue Price: QIB, HNI, Retail & L&T Shareholders - Rs. 52/-" (L&T Finance Holdings, 2011),
    # "Issue Price: QIB, HNI, Anchor Rs.135/- Retail Shareholders - Rs.129/-" (Tree House, 2011).
    # "QIB ,NII, RII, Eligible ICICI Bank Shareholders and Anchor Investor – Rs.334" (ICICI Prudential
    # Life, 2016) needs the long limit, and "RII*, Employee*" (2017) the asterisk; the class has no
    # digits or dots, so it can't run past the price.
    price = _search(r"Issue Price(?: for the current Public issue)?\s*:?\s*(?:[A-Za-z&,/ *]{1,120}?\s*[-:–]?\s*)?"
                    r"Rs\.?\s*([\d,]+(?:\.\d+)?)", text)
    # Most notices also split the price into face value and premium. The two agree in 402 of 403
    # notices from 2010-2016 and 2024; Thyrocare's (2016) says "Rs.10 /- per Equity Share (Face
    # Value of Rs.10/- and premium of Rs. 436/-)", and 446 is right, so the split wins.
    split = re.search(r"Face Value of Rs\.?\s*([\d.]+?)\.?\s*/?-?\s*(?:each\s*)?(?:and|with) (?:a\s*)?premium of R[se]\.?\s*"
                      r"([\d,]+(?:\.\d+)?)", text, re.I)
    if price is not None and split:
        total = float(split.group(1)) + float(split.group(2).replace(",", ""))
        if abs(total - _num(price)) > 0.01:
            price = f"{total:g}"
    if not m or price is None or _NOT_AN_IPO_SUBJECT.search(notice["subject"]):
        return None
    # A listed company's preferential allotment can carry an IPO-like subject (SVP Global, 2014).
    if re.search(r"on a preferential basis", text, re.I):
        return None
    isin = _search(r"ISIN No\.?\s*:?\s*((?:[A-Z0-9]\s?){12})", text)  # "I NE509K01011" happens
    if not isin:  # 2020 notices drop the "No": "ISIN INE018E01016" (case-sensitive, to skip words)
        isin_match = re.search(r"\bISIN\s*:?\s*(I\s?N(?:\s?[A-Z0-9]){10})\b", text)
        isin = isin_match.group(1) if isin_match else None
    isin = isin.replace(" ", "") if isin else None
    isin = isin if isin and isin.startswith("IN") else None
    if isin and isin.startswith("INE") and notice.get("from_image"):
        isin = repair_isin(isin)
    if isin and not isin.startswith("INE"):  # e.g. Social Stock Exchange instruments (INS...)
        return None
    # Some SME notices drop the "Market Lot" label and leave the number after the ISIN.
    lot = (_search(r"Market Lot\s*:?\s*([\d,]+)", text)
           or _search(r"ISIN(?: No\.?)?\s*IN[A-Z0-9]{10}\s*([\d,]+)\s*Issue Price", text))
    # Older notices put the lot in a sentence: "in unit market lot (i.e. one share)" for the
    # main board, "in minimum market lot (i.e. 4000 equity shares)" for SME issues (2012).
    lot = lot or _search(r"minimum market lot\s*\(\s*i\.\s*e\.,?\s*([\d,]+)\s*equity shares", text)
    if lot is None and re.search(r"\bunit market lot\b", text, re.I):
        lot = "1"
    # In 2010 the scrip code sits in a table row after the "Scrip Code" header.
    if notice.get("from_image"):  # Tesseract can read 5 as $ ("Scrip Code $44731")
        text = re.sub(r"(Scrip Code\s*)[$S](\d{5})\b", r"\g<1>5\2", text)
    scrip = (_search(r"Scrip Code\s*:?\s*(\d{6})", text)
             or _search(r"Scrip Code\b.{0,400}?\b(5\d{5})\b", text))
    # "1 ,55,26,400 equity shares" (Channel Nine, 2013), "equity shares of face value of Rs", "of Re. 1"
    shares = (_search(r"No\. of Securities\s*([\d,]+)", text)
              or _search(r"\b((?:\d{1,2}\s*,\s*)*\d[\d,]{3,})\s*e\s?quity\s*shares of (?:face value of\s*)?R[se]\b", text))
    listed = _date_after(r"(?:effective from|with effect from)\s+[A-Za-z ]+?day\s*,?", text)
    allotted = _date_after(r"Date of Allotment(?: in the public issue)?\s*:?", text)
    # A January listing with last year's date typed for the listing (Fabino Life Sciences, 2022).
    issued = re.match(r"(\d{4})(\d\d)(\d\d)-", notice["notice"])
    if listed and issued and 340 <= (dt.date(*map(int, issued.groups())) - listed).days <= 366:
        listed = listed.replace(year=listed.year + 1)
    # A January listing with last year's date typed for the allotment. BSE corrected Apollo Micro
    # Systems' (2018) in notice 20180123-4; Manoj Ceramic's (2024) is the same slip.
    if listed and allotted and 360 <= (listed - allotted).days <= 385:
        allotted = allotted.replace(year=allotted.year + 1)
    return {
        "company": m.group(1).strip(),
        "notice": notice["notice"],
        "listing_date": listed,
        "group": (_search(r"in the list of\s*['‘’]?\s*([A-Z]{1,2})\s*['‘’]?\s*Group", text)
                  or _search(r"\bin Group\s*['‘’]?\s*([A-Z]{1,2})\b", text)),  # Vaswani, 2011
        "issue_price": _num(price),
        "shares": _num(shares),
        "scrip_code": scrip,
        "isin": isin,
        "market_lot": _num(lot),
        "allotment_date": allotted,
    }


# Yes Bank's follow-on offer (2020): nothing in the anchor notice says so, only the listing notice.
_FOLLOW_ON_ANCHORS = {"20200714-49"}


def parse_anchor(notice: dict) -> dict | None:
    """Anchor allocation from a notice, or None for any other notice (follow-on offers, trusts and
    depository receipts included)."""
    m = _ANCHOR_SUBJECT.search(notice["subject"])
    if not m or re.search(r"\bFPO\b|\bFurther Public\b", notice["subject"], re.I) or _TRUST.search(m.group(2).strip()):
        return None
    text = notice["content"]
    if notice["notice"] in _FOLLOW_ON_ANCHORS or re.search(r"\bIDRs?\s+have\s+been\s+subscribed", text):
        return None
    # IEX (2017) attached a corrigendum before the letter.
    letters = [a["url"] for a in notice["attachments"]
               if len(notice["attachments"]) == 1 or "corrigendum" not in a.get("name", "").lower()]
    return {
        "company": m.group(2).strip(),
        "notice": notice["notice"],
        # "6,13, 200 equity shares have been subscribed" (Shri Balaji Valve, 2023)
        # "1,26,48,000.00 Equity Shares have been subscribed" (Skyways Air, 2026)
        "anchor_shares": _num(_search(r"(\d[\d,]*(?:,\s\d{3})*(?:\.0+)?)\s*e\s?quity\s+shares\s+have\s+been\s+subscribed", text)
                              or _search(r"subscribed to\s*([\d,]+)\s*e\s?quity\s+shares", text)),
        "anchor_price": _num(_search(r"subscribed[^.]*?at\s*Rs\.?\s*([\d,]+(?:\.\d+)?)", text)),
        "letter_url": next(iter(letters), None),
    }


def confirm_isin(row: dict) -> dict:
    """A listing notice read from an image, with the ISIN BSE's price file gives its scrip code on the
    listing date. Reports a notice it can't confirm: its scrip code or date may be misread."""
    day = row["listing_date"]
    if day is None or not row["scrip_code"] or not bse_bhavcopy.path_for(day).exists():
        print(f"Not confirmed against price files: {row['company']} ({row['notice']}, {day}, {row['scrip_code']})")
        return row
    prices = bse_bhavcopy.load_range(day, day)
    match = prices.loc[prices["symbol"].astype(str) == row["scrip_code"], "isin"]
    if match.empty:
        print(f"Scrip code {row['scrip_code']} did not trade on {day}: {row['company']} ({row['notice']})")
        return row
    if match.iloc[0] != row["isin"]:
        print(f"ISIN of {row['company']} ({row['notice']}): read {row['isin']}, BSE's price file has {match.iloc[0]}")
    return {**row, "isin": match.iloc[0]}


def ipo_notices(start: dt.date, end: dt.date) -> tuple["pd.DataFrame", "pd.DataFrame"]:
    """Parsed listing notices (IPOs only) and anchor notices in a date range. A listing
    is marked postponed if BSE later announced a postponement for the same company."""
    import pandas as pd
    listings, anchors, postponed = [], [], set()
    for notice in load_range(start, end):
        if (row := parse_listing(notice)) is not None:
            listings.append(confirm_isin(row) if notice.get("from_image") else row)
        if (m := _POSTPONED_SUBJECT.match(notice["subject"])) is not None:
            postponed.add(name_key(m.group(1)))
        if (row := parse_anchor(notice)) is not None:
            row["notice_day"] = notice["day"]
            anchors.append(row)
    listing_cols = ["company", "notice", "listing_date", "group", "issue_price", "shares", "scrip_code", "isin",
                    "market_lot", "allotment_date"]
    anchor_cols = ["company", "notice", "anchor_shares", "anchor_price", "letter_url", "notice_day"]
    # Built with fixed columns so a range with no such notices still gives usable frames.
    listings = pd.DataFrame(listings, columns=listing_cols).drop_duplicates("notice")
    anchors = pd.DataFrame(anchors, columns=anchor_cols).drop_duplicates("notice")
    for df in (listings, anchors):
        df["key"] = df["company"].map(name_key)
    listings["postponed"] = listings["key"].isin(postponed)
    return listings, anchors


def name_key(name: str) -> str:
    """Company name reduced for matching across notices ("Ltd." vs "Limited")."""
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in {"limited", "ltd", "the", "private", "pvt"})


ATTACH_DIR = ROOT / "data" / "raw" / "bse_notice_attachments"


def attachment_path(url: str) -> Path:
    """Where an attachment is kept: files are named by notice and attachment id."""
    if m := re.search(r"id=([\d-]+)&attachedId=([0-9a-f-]+)", url):
        return ATTACH_DIR / f"{m.group(1)}_{m.group(2)}"
    # From 14 March 2026: ".../Notices/Attach/Annexures$05b4e641-0ab7-4f38-8e80-463a596c9044.zip"
    return ATTACH_DIR / re.search(r"\$([0-9a-f-]{36})", url).group(1)


def fetch_attachment(url: str, session: requests.Session) -> Path:
    """Download a notice attachment once."""
    target = attachment_path(url)
    if not target.exists():
        r = _get(session, url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(r.content)
        time.sleep(DELAY_S)
    return target


_BRLM = r"(?:book running lead managers?|brlms?|lead managers?)"
_LEAD_MANAGER_PATTERNS = [
    # "in consultation with the BRLMs to the Offer, namely A, B and C, has finalized"
    re.compile(r"in consultation (?:with\s+)?(?:the\s+)?" + _BRLM + r"(?:\s+to the (?:offer|issue))?\s*,\s*"
               r"(?:i\.e\.,?|namely,?)?\s*(.{1,500}?),?\s+(?:has|have|had)\s+finali[sz]ed", re.I),
    # "in consultation with A, B and C ("Book Running Lead Managers")"
    re.compile(r"in consultation (?:with\s+)?(?:the\s+)?(?:" + _BRLM + r",?\s*(?:namely\s*)?)?(.{1,500}?)\s*"
               r"\(\s*(?:the|(?:together|collectively),?(?:\s*the)?)?[^A-Za-z]*" + _BRLM + r"\b", re.I),
    # "in consultation with A, B and C, has finalized"
    re.compile(r"in consultation (?:with\s+)?(.{1,500}?),?\s+(?:has|have|had)\s+finali[sz]ed", re.I),
]
_COMPANY = re.compile(r"(?:^|,|\band\b)\s*(?:and\s+)?(.+?\b(?:limited|ltd\.?|llp))(?=\s*(?:,|\band\b|$))", re.I)


def lead_managers(letter_text: str) -> list[str]:
    """Lead managers named in a company's anchor allocation letter. Many letters
    only say "in consultation with the Book Running Lead Managers", which gives []."""
    text = re.sub(r"\s+", " ", letter_text)
    for pattern in _LEAD_MANAGER_PATTERNS:
        m = pattern.search(text)
        if m:
            names = re.sub(r"\(+\s*(?:formerly|earlier)[^)]*\)+", "", m.group(1), flags=re.I)
            names = re.split(r"\s*\(\s*(?:together|collectively|the)\b", names, flags=re.I)[0]
            found = [name.strip(" ,") for name in _COMPANY.findall(names)]
            # Text pulled from two-column scans comes out jumbled; a name that starts
            # with punctuation or holds quotes is not a real name.
            found = [n for n in found if re.match(r"[A-Za-z0-9]", n) and not re.search(r"[\"“”]", n)]
            if found:
                return found
    return []


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--start", type=dt.date.fromisoformat, required=True)
    f.add_argument("--end", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    fetch_range(args.start, args.end)


if __name__ == "__main__":
    main()
