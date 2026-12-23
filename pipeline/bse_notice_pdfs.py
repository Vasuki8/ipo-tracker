"""BSE's exchange notices from 14 March 2026, when BSE began publishing each as a PDF.

Numbering is as before (20260423-27), and a number that doesn't exist answers
404. `fetch` saves every PDF of a day in one zip. `read` turns the zips into
the files bse_notices.load_range reads, so the rest of the pipeline sees no
difference.

The first page is text: number, date, subject. The body is usually text too,
but its tables come out column by column (see rejoin_columns). A few listing
notices (6 of the first 120) are images of a page at 72 dpi, so those are read
with Tesseract. Its misreads are caught later: the issue price must equal face
value plus premium, and the ISIN, scrip code and listing date must match BSE's
price files (bse_notices.confirm_isin).

`read` needs the pdftotext and tesseract programs.

Usage:
  python -m pipeline.bse_notice_pdfs fetch --start 2026-03-14 --end 2026-12-21
  python -m pipeline.bse_notice_pdfs read --start 2026-03-14 --end 2026-12-21
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import os
import re
import subprocess
import urllib.parse
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import requests
from PIL import Image
from pypdf import PdfReader

from pipeline import bse_notices
from pipeline.nse_bhavcopy import UA

ROOT = Path(__file__).resolve().parent.parent
PDF_DIR = ROOT / "data" / "raw" / "bse_notice_pdfs"
URL = "https://www.bseindia.com/downloads/UploadDocs/Notices/{day:%Y%m%d}-{n}/{day:%Y%m%d}-{n}.pdf"
MISSING = frozenset({404})


def zip_for(day: dt.date) -> Path:
    return PDF_DIR / f"{day:%Y}" / f"{day:%Y%m%d}.zip"


def fetch_day(day: dt.date, session: requests.Session) -> int:
    """Save one day's PDFs. Returns the number found, or -1 if the day is already saved."""
    target = zip_for(day)
    if target.exists():
        return -1

    def ask(n):
        r = bse_notices._get(session, URL.format(day=day, n=n), missing=MISSING)
        if r.status_code in MISSING:
            return None, r.text
        if not r.content.startswith(b"%PDF"):
            # Neither a notice nor "no such notice": don't guess which.
            raise SystemExit(f"Stopping: {r.url} is not a PDF. It began: "
                             f"{bse_notices.page_text(r.text)[:200]!r}")
        return (n, r.content), None
    found = bse_notices.scan_day(day, ask)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, content in found:
            z.writestr(f"{day:%Y%m%d}-{n}.pdf", content)
    tmp.rename(target)
    return len(found)


def fetch_range(start: dt.date, end: dt.date) -> None:
    if start < bse_notices.NEW_SYSTEM:
        raise SystemExit(f"Notices before {bse_notices.NEW_SYSTEM} are web pages: use python -m pipeline.bse_notices")
    session = requests.Session()
    session.headers["User-Agent"] = UA
    day = start
    while day <= end:
        n = fetch_day(day, session)
        print(f"{day} {'cached' if n < 0 else n}", flush=True)
        day += dt.timedelta(days=1)


# ------------------------------------------------------------------ reading

_HEADER = re.compile(r"Notice No\.\s*(\S+)\s*Notice Date\s*(.*?)\s*Category\s*(.*?)\s*Segment\s*(.*?)"
                     r"\s*Department\s*(.*?)\s*Subject\s*(.*?)\s*Attachments\s*(.*)")
# Reading an image takes seconds, so only notices the pipeline uses are read that way.
_WORTH_READING = re.compile(r"\blisting\b|\btrading of equity\b|\banchor\b|\bpublic (?:sme )?issue\b|\bIPO\b", re.I)
_PAGE_IMAGE = (500, 700)  # an image at least this size is a page; smaller ones are logos and signatures


def parse_header(text: str, links: list[str]) -> dict | None:
    """The fields of a notice from the PDF's text. `links` are the attachment addresses."""
    m = _HEADER.search(re.sub(r"\s+", " ", text))
    if not m:
        return None
    number, date, category, segment, _department, subject, rest = m.groups()
    # ".../Attach/Annexures$05b4e641-....zip": the name comes before the $.
    attachments = [{"name": urllib.parse.unquote(url.rsplit("/", 1)[1]).split("$")[0], "url": url} for url in links]
    return {"notice": number, "date": date, "category": category, "segment": segment, "subject": subject,
            "content": re.sub(r"^No Attachment\s*", "", rest), "attachments": attachments}


def _spans(mask: np.ndarray, shortest: int) -> list[tuple[int, int]]:
    """First and last row of each ruled line: rows with an unbroken dark run of at least `shortest`."""
    lines: list[list[int]] = []
    for i, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
        if len(edges) and (edges[1::2] - edges[::2]).max() >= shortest:
            if lines and i - lines[-1][1] <= 2:
                lines[-1][1] = i
            else:
                lines.append([i, i])
    return [(a, b) for a, b in lines]


def layout(image: Image.Image) -> list[list[tuple[int, int, int, int]]]:
    """The page from top to bottom as rows of boxes: a table row gives one box per cell, and the
    text between tables one box. Tesseract garbles cells when it sees the ruled lines."""
    dark = np.asarray(image.convert("L")) < 140
    height, width = dark.shape
    rules = _spans(dark, width // 4)
    rows, done = [], 0
    for (top, inner_top), (inner_bottom, _) in zip(rules, rules[1:]):
        band = dark[inner_top + 1:inner_bottom]
        if not 8 <= len(band) <= height // 3:
            continue
        sides = _spans(band.T, int(len(band) * 0.95))
        cells = [(left + 1, inner_top + 1, right, inner_bottom)
                 for (_, left), (right, _) in zip(sides, sides[1:]) if right - left > 8]
        if not cells:
            continue
        if top - done > 10:
            rows.append([(0, done, width, top)])
        rows.append(cells)
        done = inner_bottom + 1
    rows.append([(0, done, width, height)])
    return rows


def _tesseract(image: Image.Image) -> str:
    big = image.convert("L").resize((image.width * 4, image.height * 4), Image.LANCZOS)
    page = Image.new("L", (big.width + 40, big.height + 40), 255)
    page.paste(big, (20, 20))
    png = io.BytesIO()
    page.save(png, "PNG", dpi=(300, 300))
    # One thread each: tesseract's own threads wait on each other and crawl when the machine is busy.
    out = subprocess.run(["tesseract", "-", "-", "--psm", "6"], input=png.getvalue(), capture_output=True, check=True,
                         env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    return re.sub(r"\s+", " ", out.stdout.decode()).strip()


def read_image(image: Image.Image) -> str:
    return "\n".join(" ".join(_tesseract(image.crop(box)) for box in row) for row in layout(image))


_LABELS = ("Scrip Code", "ISIN No.", "Market Lot", "Issue Price for the current Public issue",
           "Date of Allotment in the public issue:")
_VALUES = re.compile(r"\b(\d{6})\s+(INE[A-Z0-9]{9})\s+([\d,]+)\s+(Rs\.?\s*[\d,.]+/?-?\s*per share\s*\([^()]{1,100}\))"
                     r"\s*([A-Z][a-z]+ \d{1,2}, \d{4})")


def rejoin_columns(text: str) -> str:
    """Listing details as "label value". They are a two-column table, and most PDFs give the left
    column's text before the right's: "Scrip Code ISIN No. Market Lot ... 544829 INE640G01020 1".
    Some scatter the labels, so only the values, always in the same order, are relied on."""
    values = _VALUES.search(text)
    if not values:
        return text
    before = text[:values.start()]
    for label in _LABELS:
        before = re.sub(re.escape(label).replace(r"\.", r"\.?").replace(":", ":?"), " ", before, flags=re.I)
    rejoined = " ".join(f"{label} {value}" for label, value in zip(_LABELS, values.groups()))
    return f"{before}{rejoined}{text[values.end():]}"


def read_pdf(content: bytes) -> dict | None:
    """A notice in the form bse_notices.parse_notice gives, or None if the PDF has no notice header."""
    text = subprocess.run(["pdftotext", "-", "-"], input=content, capture_output=True, check=True).stdout.decode()
    pages = PdfReader(io.BytesIO(content)).pages
    links = [str(uri) for page in pages for a in page.get("/Annots") or []
             if "/Notices/Attach/" in (uri := (a.get_object().get("/A") or {}).get("/URI") or "")]
    notice = parse_header(text, links)
    if notice and _WORTH_READING.search(notice["subject"]):
        images = [i.image for page in pages for i in page.images
                  if i.image.width >= _PAGE_IMAGE[0] and i.image.height >= _PAGE_IMAGE[1]]
        if images:
            notice["content"] = re.sub(r"\s+", " ", " ".join([notice["content"], *map(read_image, images)])).strip()
            notice["from_image"] = True
        else:
            # Some PDFs lose the letters that were typeset joined: "e ective from", "e\ufb00ec ve from".
            text = re.sub(r"\be(?:ff|\ufb00|\s)ec(?:ti|\s)ve\b", "effective", notice["content"])
            notice["content"] = rejoin_columns(text)
    return notice


def read_day(day: dt.date) -> str:
    """Write one day's notices where load_range looks for them. Returns a line for the log."""
    found, unread = [], []
    with zipfile.ZipFile(zip_for(day)) as z:
        for name in z.namelist():
            notice = read_pdf(z.read(name))
            if notice is None:
                unread.append(name)
            else:
                found.append({**notice, "n": int(name.split("-")[1][:-4])})
    bse_notices.save_day(day, found)
    return (f"{day} {len(found)} notices, {sum('from_image' in n for n in found)} read from images"
            + (f"; no header in {', '.join(unread)}" if unread else ""))


def read_range(start: dt.date, end: dt.date, again: bool = False) -> None:
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    days = [d for d in days if zip_for(d).exists() and (again or not bse_notices.path_for(d).exists())]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for line in pool.map(read_day, days):
            print(line, flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "read"):
        p = sub.add_parser(name)
        p.add_argument("--start", type=dt.date.fromisoformat, required=True)
        p.add_argument("--end", type=dt.date.fromisoformat, required=True)
    p.add_argument("--again", action="store_true", help="read days again that were already read")
    args = parser.parse_args(argv)
    if args.cmd == "fetch":
        fetch_range(args.start, args.end)
    else:
        read_range(args.start, args.end, args.again)


if __name__ == "__main__":
    main()
