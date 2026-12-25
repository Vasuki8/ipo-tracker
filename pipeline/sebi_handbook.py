"""IPOs in each financial year since 1993-94, from SEBI's Handbook of Statistics.

    python -m pipeline.sebi_handbook fetch
    python -m pipeline.sebi_handbook build

Run once: these are past years. The website adds the years after the last one here from its own list of IPOs.
SEBI's website asks for permission by email before its material is reproduced, so site/sebi/history.json isn't
in git and a public build leaves the page out.

No single edition covers every year, and the editions disagree in places. Which one is used, and why:

- 1993-94 to 2012-13: the 2009 edition to 1999-2000, then the 2012 and 2014 ones, which correct a misprint in
  the 2009 edition's row for 2008-09. Their tables don't say which date they go by. Later
  editions recount 2010-11 and 2011-12 at 51 and 27 IPOs, where these have 53 and 34. We couldn't find out why,
  and kept the figures SEBI published at the time.
- 2011-12: that yearly table counts bonds sold by companies new to the market as IPOs (54, more money than all
  the year's share issues together), so this adds up the same edition's monthly table instead.
- 2013-14 to 2019-20: the 2020 edition, which goes by listing date. The 2025-26 edition mixes two dates for
  2018-19 and 2019-20 and so loses IPOs: 123 and 58, where this one has 136 and 60.
- From 2020-21: the 2025-26 edition, also by listing date.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

from pipeline.sebi_bulletin import PAUSE, Refused, _get

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw/sebi_handbook"
OUT = ROOT / "site/sebi/history.json"
_SITE = "https://www.sebi.gov.in"
_2025 = _SITE + "/sebi_data/hbs2025-26/annual/Table%201%20Resource%20Mobilisaion%20through%20Public%20and%20Rights%20issues%20(Equity%20Issue)_Y.xlsx"
FILES = {
    "2009.pdf": _SITE + "/sebi_data/attachdocs/1288678534212.pdf",
    "2012.pdf": _SITE + "/sebi_data/attachdocs/1389094067302.pdf",
    "2014.pdf": _SITE + "/sebi_data/attachdocs/1434443549912.pdf",
    "2020-all.xlsx": _SITE + "/sebi_data/commondocs/may-2021/Table%201%20Resources%20A_p.xlsx",
    "2020-sme.xlsx": _SITE + "/sebi_data/commondocs/may-2021/Table%205%20Resources%20A_p.xlsx",
    "2025-all.xlsx": _2025,
}
# Where a reader can open each edition
PAGES = {
    "2009": ("Handbook of Statistics on the Indian Securities Market 2009", _SITE + "/reports/handbook-of-statistics/mar-2010/handbook-of-statistics-on-the-indian-securities-market-2009_2883.html"),
    "2012": ("Handbook of Statistics on Indian Securities Market 2012", _SITE + "/reports/handbook-of-statistics/apr-2013/handbook-of-statistics-on-indian-securities-market-2012_24663.html"),
    "2014": ("Handbook of Statistics on Indian Securities Market 2014", _SITE + "/reports/handbook-of-statistics/jun-2015/handbook-of-statistics-on-indian-securities-market-2014_29987.html"),
    "2020": ("Handbook of Statistics 2020", _SITE + "/reports-and-statistics/publications/may-2021/handbook-of-statistics-2020_50238.html"),
    "2025": ("Handbook of Statistics 2025-26", _SITE + "/reports-and-statistics/publications/aug-2026/handbook-of-statistics-2025-26_103700.html"),
}
# The tables are near the front, and reading a whole PDF is slow
LAST_PAGE = {"2009.pdf": 40, "2012.pdf": 100, "2014.pdf": 40}
_YEAR = r"((?:19|20)\d\d)-\d\d"
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _numbers(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def adds_up(row: list[float]) -> bool:
    """Total = public + rights = listed companies + IPOs, each as a number of issues and an amount."""
    if len(row) < 10:
        return False
    n, amount, *rest = row[:10]
    pairs = [(rest[i], rest[i + 1]) for i in range(0, 8, 2)]
    return all(a[0] + b[0] == n and abs(a[1] + b[1] - amount) <= 2 for a, b in (pairs[:2], pairs[2:]))


def yearly(text: str) -> dict[int, dict]:
    """IPOs in the old editions' yearly table. A row is used only if its columns add up."""
    out: dict[int, dict] = {}
    for line in text.splitlines():
        if (m := re.match(rf"\s*{_YEAR}\s+(.*)", line)) and adds_up(row := _numbers(m[2])):
            out.setdefault(int(m[1]), {"n": int(row[8]), "raised": row[9]})
    return out


def from_months(text: str, year: int) -> dict:
    """The same for April to March, added up from the monthly table."""
    found: dict[str, list[float]] = {}
    for line in text.splitlines():
        if (m := re.match(r"\s*([A-Z][a-z]{2})-(\d\d)\s+(.*)", line)) and m[1] in _MONTHS and adds_up(row := _numbers(m[3])):
            found.setdefault(f"{m[1]}-{m[2]}", row)
    wanted = [f"{m}-{(year + (i < 3)) % 100:02}" for i, m in enumerate(_MONTHS)]
    if missing := [m for m in wanted if m not in found]:
        raise ValueError(f"no usable row for {', '.join(missing)}")
    return {"n": int(sum(found[m][8] for m in wanted)), "raised": sum(found[m][9] for m in wanted)}


def sme_before_2013(text: str) -> dict[int, dict]:
    """The 2014 edition's short table of IPOs on the SME platforms: a year, a number and an amount."""
    table = text.split("Issues Listed on SME Platform", 1)[1]
    return {int(m[1]): {"n": int(m[2]), "raised": float(m[3])}
            for m in re.finditer(rf"(?m)^\s*{_YEAR}\s+(\d+)\s+(\d+)\s*$", table)}


def sheet(data: bytes, columns: dict[str, int]) -> dict[int, dict]:
    """A yearly Excel table: for each name, the column with the number of IPOs. The amount is in the next one."""
    out = {}
    for row in load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True):
        if m := re.fullmatch(_YEAR, str(row[0] or "").strip()):
            out[int(m[1])] = {k: {"n": int(row[c]), "raised": float(row[c + 1])} for k, c in columns.items()}
    return out


def less(a: dict, b: dict) -> dict:
    return {"n": a["n"] - b["n"], "raised": a["raised"] - b["raised"]}


def years(old: dict[str, dict[int, dict]], year_2011: dict, sme_2012: dict, book_2020: dict, sme_2020: dict, book_2025: dict) -> list[dict]:
    out = []
    for year in range(1993, 2013):
        edition = "2009" if year < 2000 else "2012" if year < 2012 else "2014"
        row = {"fy": year, "all": year_2011 if year == 2011 else old[edition][year], "source": edition}
        if year == 2012:
            row |= {"mainboard": less(row["all"], sme_2012), "sme": sme_2012}
        out.append(row)
    for year in range(2013, 2020):
        total, sme = book_2020[year]["all"], sme_2020[year]["sme"]
        out.append({"fy": year, "all": total, "source": "2020", "mainboard": less(total, sme), "sme": sme})
    for year in range(2020, max(book_2025) + 1):
        out.append({"fy": year, "source": "2025", **book_2025[year]})
    return out


def problems(rows: list[dict]) -> list[str]:
    out = []
    if [r["fy"] for r in rows] != list(range(1993, 1993 + len(rows))):
        out.append("a year is missing")
    for r in rows:
        for part in ("all", "mainboard", "sme"):
            if part in r and (r[part]["n"] < 1 or r[part]["raised"] <= 0):
                out.append(f"{r['fy']}: {part} is {r[part]}")
        if "sme" in r and (r["mainboard"]["n"] + r["sme"]["n"] != r["all"]["n"]
                           or abs(r["mainboard"]["raised"] + r["sme"]["raised"] - r["all"]["raised"]) > 1):
            out.append(f"{r['fy']}: mainboard and SME don't add up to the total")
    return out


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        path = RAW / name
        if path.exists():
            continue
        try:
            path.write_bytes(_get(url))
        except Refused as error:
            sys.exit(f"SEBI refused: {error}. Stopping.")
        print(name, path.stat().st_size, flush=True)
        time.sleep(PAUSE)


def build() -> None:
    def text(name: str, heading: str) -> str:
        pages = (p.extract_text() or "" for p in PdfReader(RAW / name).pages[:LAST_PAGE[name]])
        return "\n".join(p for p in pages if heading in p)

    primary = "Resources Mobilised from the Primary Market"
    old = {y: yearly(text(f"{y}.pdf", primary)) for y in ("2009", "2012", "2014")}
    parts = {"mainboard": 3, "sme": 5, "all": 7}
    rows = years(
        old, from_months(text("2012.pdf", primary), 2011), sme_before_2013(text("2014.pdf", "Issues Listed on SME Platform"))[2012],
        sheet((RAW / "2020-all.xlsx").read_bytes(), {"all": 9}), sheet((RAW / "2020-sme.xlsx").read_bytes(), {"sme": 1}),
        sheet((RAW / "2025-all.xlsx").read_bytes(), parts))
    if wrong := problems(rows):
        sys.exit("Stopping:\n" + "\n".join(wrong))
    for r in rows:
        for part in ("all", "mainboard", "sme"):
            if part in r:
                r[part]["raised"] = round(r[part]["raised"], 1)
    used = {r["source"] for r in rows}
    OUT.write_text(json.dumps({"years": rows, "sources": {k: {"name": n, "url": u} for k, (n, u) in PAGES.items() if k in used}}, indent=1) + "\n")
    print(f"{len(rows)} years, {rows[0]['fy']} to {rows[-1]['fy']}, in {OUT.relative_to(ROOT)}")
    for r in rows:
        print(r["fy"], *(f"{p} {r[p]['n']} {r[p]['raised']:,.0f}" for p in ("all", "mainboard", "sme") if p in r), "from", r["source"], sep="  ")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["fetch", "build"])
    {"fetch": fetch, "build": build}[parser.parse_args(argv).step]()


if __name__ == "__main__":
    main()
