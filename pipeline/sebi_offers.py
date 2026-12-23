"""IPOs that are open or coming up, from the offer documents SEBI publishes.

    python -m pipeline.sebi_offers fetch    # SEBI's list of red herring prospectuses, and each one's short summary
    python -m pipeline.sebi_offers build    # site/sebi/offers.json

SEBI lists the newest 25 filings on one page, about a month's worth, mainboard only. We read that page and
no others: the site refuses automated requests for the rest. The price band isn't in these documents. It is
announced later, in newspaper advertisements.

filings.json remembers what each prospectus said, so a machine that has only that file downloads just the new ones.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from pipeline.export_site import clean_name, slugify
from pipeline.sebi_bulletin import _MONTHS, PAUSE, ROOT, SITE, Refused, _get, _key

RAW = ROOT / "data/raw/sebi_offers"
LIST_URL = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=11"
_COMPANY = re.compile(r"((?:\(?[A-Z][\w.&'’()-]*\s+|and\s+|&\s+){1,8}?(?:Limited|LIMITED|LLP))(?![a-z])")
# Words from the column headings above a name, which run into it once the table is plain text
_HEADINGS = {"name", "names", "logo", "logos", "contact", "person", "persons", "email", "telephone", "and", "of", "the", "brlm",
             "brlms", "book", "running", "lead", "manager", "managers", "registrar", "to", "offer", "issue", "closing", "date"}
# ... and words broken by stray spaces: 'CONT ACT PERS ON'
_HEADING = re.compile(r"[\s,/&-]*(?:" + "|".join(r"\s?".join(w) for w in sorted(_HEADINGS | {"e-mail"}, key=len, reverse=True)) + r")\b", re.I)
_SPELLING = {"Kfin Technologies": "KFin Technologies"}


def issuer(title: str) -> str:
    """'Oswal Cables Limited - Red Abridged Prospectus' -> 'Oswal Cables Limited'"""
    name = re.split(r"\s*[-–(]\s*(?:RHP|Red|Abridged)\b", title, flags=re.I)[0].strip(" -–")
    return re.sub(r"\bLimite$", "Limited", name)  # SEBI cuts long titles short


def filings(page: str) -> list[dict]:
    """Red herring prospectuses on SEBI's list. Corrections to one, and final prospectuses, are left out."""
    out = []
    for row in re.findall(r"<tr role='row'.*?</tr>", page, re.S):
        link = re.search(r'href="(https://www\.sebi\.gov\.in/filings/public-issues/[^"]+/([^"/]+)\.html)"[^>]*>(.*?)</a>', row, re.S)
        day = re.search(r"<td>([A-Z][a-z]{2} \d\d, \d{4})</td>", row)
        if not link or not day or not re.search(r"rhp|red-herring", link[2]) or re.search(r"addendum|corrigendum", link[2]):
            continue
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", link[3]))).strip()
        summary = [u for u in re.findall(r"https?://[^'\"<>]+?/sebi_data/commondocs/[^'\"<>]+", row) if u.lower().endswith(".pdf")]
        out.append({
            "id": link[2], "page": link[1], "filed": dt.datetime.strptime(day[1], "%b %d, %Y").date().isoformat(),
            "name": issuer(title),
            "summary": urllib.parse.quote(urllib.parse.unquote(html.unescape(summary[0])), safe=":/()") if summary else None,
        })
    return out


def _on(what: str, tight: str) -> str | None:
    """The date after 'OPENS ON' in text with its spaces taken out: PDF text breaks words ('Decembe r 21')."""
    m = re.search(what + r"[^A-Z]*(?:[A-Z]{3,6}DAY,?)?(" + "|".join(_MONTHS).upper() + r")[A-Z]*(\d{1,2}),?(20\d\d)", tight)
    return dt.date(int(m[3]), _MONTHS.index(m[1].lower()) + 1, int(m[2])).isoformat() if m else None


def dates(text: str) -> dict:
    tight = re.sub(r"\s+", "", text).upper()
    opens, closes = _on("OPENSON", tight), _on("(?<!OPENSAND)CLOSESON", tight)
    if not opens or not closes:
        return {}
    days = (dt.date.fromisoformat(closes) - dt.date.fromisoformat(opens)).days
    if not 0 < days <= 15:
        raise ValueError(f"Opens {opens}, closes {closes}")
    return {"opens": opens, "closes": closes}


_UNIT = {"million": 0.1, "lakh": 0.01, "crore": 1.0}


def size(text: str) -> dict:
    """New shares and existing shares on offer, in ₹ crore where the document gives an amount, else in shares."""
    tight = re.sub(r"\s+", "", text)
    m = re.search(r"(?:DETAILSOF(?:THE)?(?:OFFER|ISSUE)|TYPEFRESHISSUE).*?BEINGMADE", tight, re.I)
    if not m:
        return {}
    part = m[0]
    parts = re.findall(r"aggregating(?:upto|to)₹\s*(\[.\]|[\d,.]+)(million|lakh|crore)", part, re.I)
    counts = re.findall(r"(\[.\]|\d[\d,]*)equityshares", part, re.I)
    kind = "both" if re.search(r"freshissueandofferforsale", part, re.I) else "sale" if re.search(r"offerforsale(?:not|n\.?a)", part, re.I) else "fresh"
    which = {"both": ["fresh", "sale"], "sale": ["sale"], "fresh": ["fresh"]}[kind]
    out: dict = {"kind": kind}
    for i, key in enumerate(which):
        if i < len(parts) and "[" not in parts[i][0]:
            out[key] = round(float(parts[i][0].replace(",", "")) * _UNIT[parts[i][1].lower()], 2)
        elif i < len(counts) and "[" not in counts[i]:
            out[key + "Shares"] = int(counts[i].replace(",", ""))
    return out


def _companies(part: str) -> list[str]:
    part = re.sub(r"\((?:formerly|previously|erstwhile)[^)]*\)", " ", part, flags=re.I)
    while m := _HEADING.match(part):
        part = part[m.end():]
    out = []
    for m in _COMPANY.findall(part):
        words = m.split()
        while words and re.sub(r"[^a-z]", "", words[0].lower()) in _HEADINGS:
            words.pop(0)
        name = re.sub(r"\s+(?:Private|PRIVATE)$", "", clean_name(" ".join(words)))
        out.append(_SPELLING.get(name, name))
    return list(dict.fromkeys(out))


def people(text: str) -> dict:
    """Lead managers and registrar. Each lead manager has an e-mail address, which is how we count them."""
    text = re.sub(r"\s+", " ", text)
    m = re.search(r"BOOK RUNNING LEAD MANAGERS?\b(.*?)REGISTRAR TO THE (?:OFFER|ISSUE)\b(.*?)(?:BID\s?/|$)", text)
    if not m:
        return {"leads": []}
    leads, registrar = _companies(m[1]), _companies(m[2])
    if len(leads) != m[1].count("@"):
        raise ValueError(f"{m[1].count('@')} e-mail addresses but lead managers {leads}")
    return {"leads": leads, "registrar": registrar[0] if registrar else None}


def read(path: Path) -> dict:
    pages = PdfReader(path).pages
    text = "\n".join(pages[i].extract_text() or "" for i in range(min(4, len(pages))))
    return {**dates(text), **size(text), **people(text)}


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    try:
        found = filings(_get(LIST_URL).decode("utf-8", "replace"))
        if len(found) < 10:
            sys.exit(f"Only {len(found)} prospectuses on SEBI's list: its layout has probably changed. Stopping.")
        known_path = RAW / "filings.json"
        known = {f["id"]: f for f in json.loads(known_path.read_text())["filings"]} if known_path.exists() else {}
        known.update({f["id"]: {**known.get(f["id"], {}), **f} for f in found})
        for filing in found:
            path = RAW / f"{filing['id']}.pdf"
            if path.exists() or "found" in known[filing["id"]]:
                continue
            time.sleep(PAUSE)
            url = filing["summary"]
            if not url:  # a few have no short summary, so take the full document its page links to
                page = _get(filing["page"]).decode("utf-8", "replace")
                link = re.search(r"https?://[^'\"<> ]+/attachdocs/[^'\"<> ]+\.pdf", page, re.I)
                if not link:
                    print(f"{filing['id']}: no document on its page")
                    continue
                url = link[0]
                time.sleep(PAUSE)
            body = _get(url)
            if body[:4] != b"%PDF":
                sys.exit(f"{url} isn't a PDF. Stopping.")
            path.write_bytes(body)
            print(f"{filing['filed']} {filing['id']} {len(body):,} bytes", flush=True)
    except Refused as error:
        sys.exit(f"SEBI refused: {error}. Stopping.")
    india = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()
    known_path.write_text(json.dumps({"checked": india, "filings": sorted(known.values(), key=lambda f: (f["filed"], f["id"]))}, indent=1))


def build() -> None:
    pages = {_key(d["name"]): d["slug"] for d in json.loads((SITE / "ipos.json").read_text())}
    saved = json.loads((RAW / "filings.json").read_text())
    out, dropped = {}, []
    for filing in saved["filings"]:
        path = RAW / f"{filing['id']}.pdf"
        if path.exists():
            filing.pop("found", None)
            try:
                found = read(path)
                if "opens" not in found:
                    raise ValueError("no opening and closing dates")
            except (ValueError, PyPdfError) as error:
                dropped.append(f"{filing['id']}: {error}")
                continue
            filing["found"] = found
        elif "found" in filing:
            found = filing["found"]
        else:
            continue
        name = clean_name(filing["name"])
        d = {"slug": pages.get(_key(filing["name"]), slugify(name)), "name": name, "filed": filing["filed"], "page": filing["page"], **found}
        out[d["slug"]] = {k: v for k, v in d.items() if v is not None}  # a second prospectus replaces the first
    offers = sorted(out.values(), key=lambda d: (d["opens"], d["name"]))
    (SITE / "offers.json").write_text(json.dumps({"checked": saved["checked"]})[:-1] + ', "offers": [\n'
                                      + ",\n".join(json.dumps(d, ensure_ascii=False) for d in offers) + "\n]}\n")
    (RAW / "filings.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False))
    for line in dropped:
        print(f"Left out: {line}")
    print(f"{len(offers)} IPOs with dates, {len(dropped)} left out")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["fetch", "build"])
    fetch() if parser.parse_args(argv).step == "fetch" else build()


if __name__ == "__main__":
    main()
