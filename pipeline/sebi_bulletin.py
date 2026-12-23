"""IPO records from SEBI's monthly Bulletin.

Each Bulletin has a table, "Company-Wise Capital Raised through Public and Rights Issues (Equity)", with
one row per issue. SEBI prints in every edition that it "has no objection to the material published herein
being reproduced, provided an acknowledgement of the same is made".

    python -m pipeline.sebi_bulletin check    # has SEBI published an edition the site lacks?
    python -m pipeline.sebi_bulletin fetch    # the editions on SEBI's list page, as Excel files
    python -m pipeline.sebi_bulletin build    # site/sebi/ipos.json and meta.json

Only the first page of SEBI's list (the 25 newest editions) is used. The site refuses automated requests
for the other pages, and we don't work around that. An edition that was on the first page once stays in
sebi_editions.json, so it can still be downloaded after it drops off. Older Excel files can be put in
data/raw/sebi_bulletin by hand; `build` reads every .xlsx there.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from openpyxl import load_workbook

from pipeline.export_site import clean_name, slugify

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/sebi_bulletin"
SITE = ROOT / "site/sebi"
LIST_URL = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=4&ssid=80&smid=107"
AGENT = "ipo-tracker-research/0.1 (data feasibility test)"
PAUSE = 1.5


# Months are named in the edition's address; the table covers the month before.
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]

# Hand-kept corrections, each with its reason. See the file's own notes.
KNOWN = Path(__file__).with_name("sebi_known_issues.json")
# Every edition seen on SEBI's list so far, with its addresses.
EDITIONS = Path(__file__).with_name("sebi_editions.json")


class Refused(Exception):
    """SEBI's site said no. Never retried."""


def _get(url: str, tries: int = 4) -> bytes:
    """One polite download. A transfer that breaks off is resumed; a refusal is not retried."""
    body = b""
    for attempt in range(tries):
        request = urllib.request.Request(url, headers={"User-Agent": AGENT})
        if body:
            request.add_header("Range", f"bytes={len(body)}-")
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                if body and reply.status != 206:
                    body = b""
                size = reply.headers.get("Content-Length")
                want = len(body) + int(size) if size else None
                while chunk := reply.read1(1 << 16):
                    body += chunk
            if want is None or len(body) == want:
                return body
        except urllib.error.HTTPError as error:
            raise Refused(f"{error.code} for {url}") from error
        except OSError:
            pass
        print(f"  broke off at {len(body)} bytes, attempt {attempt + 1}", flush=True)
        time.sleep(PAUSE * 2)
    raise OSError(f"incomplete after {tries} attempts: {url}")


def editions(page: str) -> list[dict]:
    """The editions on SEBI's list page: slug, date published, page address and Excel address."""
    out = []
    for row in re.findall(r"<tr role='row'.*?</tr>", page, re.S):
        link = re.search(r'href="(https://www\.sebi\.gov\.in/reports-and-statistics/publications/[^"]+/([^"/]+)\.html)"', row)
        day = re.search(r"<td>([A-Z][a-z]{2} \d\d, \d{4})</td>", row)
        sheets = [u for u in re.findall(r"https?://[^'\"<>]+?/sebi_data/commondocs/[^'\"<>]+", row) if ".xls" in u.lower()]
        if link and day and sheets:
            out.append({
                "slug": link[2], "url": link[1],
                "published": dt.datetime.strptime(day[1], "%b %d, %Y").date().isoformat(),
                "excel": urllib.parse.quote(urllib.parse.unquote(html.unescape(sheets[0])), safe=":/"),
            })
    return out


def _listed() -> list[dict]:
    try:
        found = editions(_get(LIST_URL).decode("utf-8", "replace"))
    except Refused as error:
        sys.exit(f"SEBI refused: {error}. Stopping.")
    if len(found) < 20:
        sys.exit(f"Only {len(found)} editions on SEBI's list page: its layout has probably changed. Stopping.")
    return found


def news(found: list[dict], known: list[dict], today: dt.date) -> str:
    """What SEBI has published that the site doesn't have yet, and whether last month's edition is late."""
    new = [e for e in found if e["slug"] not in {k["slug"] for k in known}]
    out = [f"New: {e['slug']}, published {e['published']}, {e['url']}" for e in sorted(new, key=lambda e: e["published"])]
    year, month = max(edition_month(e["slug"]) for e in found + known)
    if f"{year}-{month:02}" < (due := month_before(today.year, today.month)):
        out.append(f"Late: SEBI hasn't published the edition for {due}. The newest is {year}-{month:02}.")
    return "\n".join(out) or f"Nothing new: the site has every edition up to {year}-{month:02}."


def check() -> None:
    """Asks SEBI for its list page only, and changes nothing."""
    india = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
    print(news(_listed(), json.loads(EDITIONS.read_text()), india))


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    found = _listed()
    known = {e["slug"]: e for e in json.loads(EDITIONS.read_text()) + found}
    wanted = sorted(known.values(), key=lambda e: e["published"])
    EDITIONS.write_text(json.dumps(wanted, indent=1) + "\n")
    for edition in wanted:
        path = RAW / f"{edition['slug']}.xlsx"
        if path.exists():
            continue
        time.sleep(PAUSE)
        try:
            body = _get(edition["excel"])
        except Refused as error:
            sys.exit(f"SEBI refused: {error}. Stopping.")
        if body[:2] != b"PK":
            sys.exit(f"{edition['excel']} isn't an Excel file. Stopping.")
        path.write_bytes(body)
        print(f"{edition['published']} {edition['slug']} {len(body):,} bytes", flush=True)


def edition_month(slug: str) -> tuple[int, int]:
    """'sebi-bulletin-march2026_100626' -> (2026, 3)"""
    m = re.search(r"bulletin-([a-z]{3})[a-z]*-?(\d{4})", slug)
    if not m:
        raise ValueError(f"No month in {slug}")
    return int(m[2]), _MONTHS.index(m[1]) + 1


def month_before(year: int, month: int) -> str:
    return f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02}"


def _number(cell) -> float | None:
    if isinstance(cell, (int, float)) and not isinstance(cell, bool):
        return float(cell)
    text = str(cell or "").replace(",", "").strip()
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def _date(cell) -> str | None:
    if isinstance(cell, dt.datetime):
        return cell.date().isoformat()
    m = re.fullmatch(r"\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\s*", str(cell or ""))
    return dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat() if m else None


_COLUMNS = {
    "name": r"name of the issuer", "listed": r"date of listing", "type": r"type of issue", "shares": r"number of shares issued",
    "face": r"face value", "premium": r"premium", "issue": r"issue price", "fresh": r"^fresh", "ofs": r"^ofs",
    "total": r"^total", "times": r"oversubscribed", "qib": r"^qib", "nii": r"^nii", "rii": r"^rii",
    "other": r"^(?:reservation|others)", "net": r"^net offer to public",
}


def read_table(rows: list[tuple]) -> list[dict] | None:
    """The company-wise table on one sheet, or None if the sheet holds something else.

    Columns are found by their headings, which sit on two rows, so a column SEBI adds or moves is
    either read correctly or stops the build."""
    top = next((i for i, r in enumerate(rows[:6]) if any("name of the issuer" in str(c).lower() for c in r)), None)
    if top is None or not any("issue price" in str(c).lower() for c in rows[top]):
        return None
    at: dict[str, int] = {}
    for row in rows[top:top + 2]:
        for i, cell in enumerate(row):
            text = re.sub(r"\s+", " ", str(cell or "")).strip().lower()
            for key, pattern in _COLUMNS.items():
                if key not in at and re.search(pattern, text):
                    at[key] = i
                    break
    if missing := set(_COLUMNS) - set(at):
        raise ValueError(f"No column for {sorted(missing)}")
    out = []
    for row in rows[top + 2:]:
        cell = {k: row[i] if i < len(row) else None for k, i in at.items()}
        if not isinstance(cell["name"], str) or not cell["type"]:
            continue
        out.append({
            "name": re.sub(r"\s+", " ", cell["name"]).strip(), "listed": _date(cell["listed"]), "listed_as_written": str(cell["listed"]),
            "type": re.sub(r"\s+", " ", str(cell["type"])).strip(),
            **{k: _number(cell[k]) for k in _COLUMNS if k not in ("name", "listed", "type")},
        })
    return out


def title_month(rows: list[tuple]) -> str | None:
    """'... (During the month of October 2024)' -> '2024-10'"""
    title = " ".join(str(c) for r in rows[:2] for c in r if c)
    m = re.search(r"during (?:the month of )?([a-z]{3})[a-z]*[ ,'-]+(\d{4})", title, re.I)
    return f"{m[2]}-{_MONTHS.index(m[1].lower()) + 1:02}" if m else None


def read_edition(path: Path) -> dict[str, list[dict]]:
    """The company-wise tables in one edition, by month. Most have one; December 2024's has two."""
    book = load_workbook(path, read_only=True, data_only=True)
    out = {}
    try:
        for sheet in book.worksheets:
            if hasattr(sheet, "iter_rows"):
                rows = list(sheet.iter_rows(max_row=400, max_col=24, values_only=True))
                if table := read_table(rows):
                    month = title_month(rows) or month_before(*edition_month(path.stem))
                    if month in out and out[month] != table:
                        raise ValueError(f"Two different tables for {month} in {path.name}")
                    out[month] = table
    finally:
        book.close()
    if not out:
        raise ValueError(f"No company-wise table in {path.name}")
    return out


def board(kind: str) -> tuple[str, str | None] | None:
    """('SME', 'NSE') and so on; None for rights issues and follow-on offers."""
    kind = kind.upper()
    if "RIGHT" in kind or "FPO" in kind:
        return None
    if "SME" in kind:
        return "SME", "NSE" if "NSE" in kind else "BSE" if "BSE" in kind else None
    if kind == "IPO":
        return "Mainboard", None
    raise ValueError(f"Unknown type of issue: {kind!r}")


def problems(r: dict, month: str) -> list[str]:
    """What doesn't add up in one of SEBI's rows."""
    out = []
    if not r["listed"] or not r["listed"].startswith(month):
        out.append(f"listed {r['listed_as_written']}, in the edition for {month}")
    if None in (r["face"], r["premium"], r["issue"]) or abs(r["face"] + r["premium"] - r["issue"]) > 0.01:
        out.append(f"face value {r['face']} + premium {r['premium']} is not the issue price {r['issue']}")
    if None in (r["fresh"], r["ofs"], r["total"]) or abs(r["fresh"] + r["ofs"] - r["total"]) > max(0.1, 0.005 * r["total"]):
        out.append(f"fresh {r['fresh']} + sale {r['ofs']} is not the total {r['total']}")
    if r["shares"] and r["issue"] and r["total"] and abs(r["shares"] * r["issue"] / 1e7 / r["total"] - 1) > 0.03:
        out.append(f"{r['shares']:,.0f} shares at {r['issue']} is {r['shares'] * r['issue'] / 1e7:,.2f} crore, not {r['total']}")
    if not r["times"]:
        out.append(f"times subscribed is {r['times']}")
    parts = [r["qib"], r["nii"], r["rii"]]
    if None in parts or not sum(parts):
        out.append(f"no split between investor groups: {parts}")
    elif r["shares"] and sum(parts) + (r["other"] or 0) > r["shares"] * 1.01:
        out.append(f"investor groups add up to {sum(parts) + (r['other'] or 0):,.0f} of {r['shares']:,.0f} shares")
    return out


def groups_share(r: dict) -> float:
    """The shares SEBI gives for each group, added up, as a part of the whole issue."""
    return sum(r[k] or 0 for k in ("qib", "nii", "rii", "other")) / (r["total"] * 1e7 / r["issue"])


def without_anchors(rows: list[dict]) -> bool:
    """Does this edition leave the anchor investors' shares out of the figure for institutions?

    Some do (listings of March, July and September 2026). Anchors may take up to 60% of the institutions'
    part, and in those editions the groups fall short of the issue by exactly that: 70% of a normal issue,
    55% of one with three quarters set aside for institutions."""
    shares = sorted(groups_share(r) for r in rows)
    return shares[len(shares) // 2] < 0.8


def distrust(r: dict, no_anchors: bool = False) -> dict:
    """The row without the figures that contradict the rest of it. A blank is better than a wrong number."""
    r = dict(r)
    whole = r["total"] * 1e7 / r["issue"]
    if r["shares"] and abs(r["shares"] / whole - 1) > 0.03:
        r["shares"] = None  # the amount agrees with fresh + sale, so the share count is the odd one out
    if r["qib"] is None and r["nii"] and r["rii"]:
        r["qib"] = 0.0
    if no_anchors and r["qib"] and 0.5 < groups_share(r) < 0.8:
        anchors = whole * (1 - groups_share(r))
        if anchors / (r["qib"] + anchors) < 0.62:
            r["qib"], r["anchors_added"] = float(round(r["qib"] + anchors)), True
    if None in (r["qib"], r["nii"], r["rii"]) or not 0.8 <= groups_share(r) <= 1.02:
        r["qib"] = r["nii"] = r["rii"] = r["other"] = None
    if not r["times"]:
        r["times"] = None
    return r


def collect() -> tuple[list[dict], list[str], dict[str, str]]:
    """Every IPO in the editions on disk, what doesn't add up, and the edition each month came from."""
    listed = {e["slug"]: e["url"] for e in json.loads(EDITIONS.read_text())}
    records, notes, source = [], [], {}
    for path in sorted(RAW.glob("*.xlsx"), key=lambda p: edition_month(p.stem)):
        for month, table in read_edition(path).items():
            source[month] = listed[path.stem]
            rows = [(r, kind) for r in table if (kind := board(r["type"]))]
            no_anchors = without_anchors([r for r, _ in rows])
            for r, kind in rows:
                notes += [f"{month} {r['name']}: {problem}" for problem in problems(r, month)]
                records.append({**distrust(r, no_anchors), "board": kind[0], "platform": kind[1], "month": month,
                                "edition": listed[path.stem]})
    return records, notes, dict(sorted(source.items()))


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", clean_name(name).lower().replace("&", "and"))


def merge(records: list[dict]) -> tuple[list[dict], list[str]]:
    """One record per IPO. An IPO that SEBI prints in two editions keeps the later one, which is the correction."""
    out: dict[tuple, dict] = {}
    notes = []
    for r in sorted(records, key=lambda r: r["month"]):
        key = (_key(r["name"]), r["issue"])
        if key in out:
            notes.append(f"{r['name']}: in the editions for {out[key]['month']} and {r['month']}; kept the later")
        out[key] = r
    return list(out.values()), notes


def site_records(records: list[dict], known: dict) -> list[dict]:
    """The site's own shape: short keys, crore to two decimals, blanks left out."""
    plain = [clean_name(r["name"]).replace(" And ", " and ") for r in records]
    names = [known["names"].get(n, n) for n in plain]
    base = [slugify(n) for n in names]
    slugs = [b if base.count(b) == 1 else f"{b}-{r['listed'][:4]}" for b, r in zip(base, records)]
    if len(set(slugs)) != len(slugs):
        raise SystemExit(f"Two IPOs share a page address: {sorted({s for s in slugs if slugs.count(s) > 1})}")
    out = []
    for name, slug, r in zip(names, slugs, records):
        hide = known["hide"].get(slug, {})
        d = {
            "slug": slug, "name": name, "listed": r["listed"], "board": r["board"], "platform": r["platform"],
            "issue": r["issue"], "face": r["face"], "shares": r["shares"], "fresh": round(r["fresh"], 2), "ofs": round(r["ofs"], 2),
            "total": round(r["total"], 2), "times": r["times"] and round(r["times"], 2),
            "qib": r["qib"], "nii": r["nii"], "rii": r["rii"], "other": r["other"],
            "anchorsAdded": r.get("anchors_added"), "source": r["edition"],
        }
        if "listed" in hide:
            d["listed"], d["listedDoubt"] = r["month"] + "-01", True
        for field in hide:
            if field != "listed":
                d[field] = None
        out.append({k: int(v) if isinstance(v, float) and v.is_integer() else v for k, v in d.items() if v is not None})
    if unused := set(known["hide"]) - set(slugs) | set(known["names"]) - set(plain):
        raise SystemExit(f"{KNOWN.name} names IPOs that aren't in the data: {sorted(unused)}")
    return sorted(out, key=lambda d: (d["listed"], d["slug"]))


def lost(before: list[str], now: list[str]) -> list[str]:
    """Months the site has that a new build would drop, for example because a file is missing here."""
    return [m for m in before if m not in now]


def build() -> None:
    records, notes, source = collect()
    records, repeats = merge(records)
    ipos = site_records(records, json.loads(KNOWN.read_text()))
    months = list(source)
    every = [f"{y}-{m:02}" for y in range(int(months[0][:4]), int(months[-1][:4]) + 1) for m in range(1, 13)]
    if gaps := [m for m in every if months[0] <= m <= months[-1] and m not in source]:
        raise SystemExit(f"No table for {gaps}")
    meta = SITE / "meta.json"
    if meta.exists() and (gone := lost([e["month"] for e in json.loads(meta.read_text())["editions"]], months)):
        raise SystemExit(f"This build would drop {gone}. Run `fetch` to get the missing editions back.")
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "ipos.json").write_text("[\n" + ",\n".join(json.dumps(d, ensure_ascii=False) for d in ipos) + "\n]\n")
    meta.write_text(json.dumps({
        "first": months[0], "last": months[-1], "editions": [{"month": m, "url": u} for m, u in source.items()],
    }, indent=1) + "\n")
    print("\n".join(notes + repeats))
    print(f"{len(ipos)} IPOs listed {months[0]} to {months[-1]}; {len(notes)} rows to look at, {len(repeats)} repeats")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["check", "fetch", "build"])
    {"check": check, "fetch": fetch, "build": build}[parser.parse_args(argv).step]()


if __name__ == "__main__":
    main()
