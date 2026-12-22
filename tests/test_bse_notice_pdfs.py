import datetime as dt
import shutil

import pandas as pd
import pytest
from PIL import Image, ImageDraw, ImageFont

from pipeline import bse_notice_pdfs, bse_notices

HEADER = """NOTICE
Notice No.

20260423-27

Notice Date

23 Apr 2026

Category

Company related

Segment

SME

Department

DCS-Listing

Subject

Listing of Equity Shares of MEHUL TELECOM
LIMITED

Attachments

%s
"""
ANNEXURES = ("https://www.bseindia.com/Downloads/UploadDocs/Notices/Attach/"
             "Annexures$05b4e641-0ab7-4f38-8e80-463a596c9044.zip")


def test_parse_header():
    n = bse_notice_pdfs.parse_header(HEADER % "No Attachment" + "\nTo\nAll Members", [])
    assert (n["notice"], n["date"], n["segment"]) == ("20260423-27", "23 Apr 2026", "SME")
    assert n["subject"] == "Listing of Equity Shares of MEHUL TELECOM LIMITED"  # a subject can wrap
    assert (n["content"], n["attachments"]) == ("To All Members", [])
    n = bse_notice_pdfs.parse_header(HEADER % "Annexures", [ANNEXURES])
    assert n["attachments"] == [{"name": "Annexures", "url": ANNEXURES}]
    assert bse_notices.attachment_path(ANNEXURES).name == "05b4e641-0ab7-4f38-8e80-463a596c9044"
    assert bse_notice_pdfs.parse_header("something else", []) is None


ROWS = [("Name of the Company", "MEHUL TELECOM LIMITED"), ("Scrip Code", "544751"), ("ISIN No.", "INE1K0V01011"),
        ("Market Lot", "1200"),
        ("Issue Price for the current Public\nissue", "Rs. 98/- per share (Face Value of Rs. 10/-\nand premium of Rs. 88/-)"),
        ("Date of Allotment in the public issue:", "April 22, 2026")]


def _page():
    """A listing notice as BSE sends it: a 72 dpi page with a ruled two-column table."""
    big = 4  # drawn large and shrunk, for soft edges like the real ones
    image = Image.new("L", (595 * big, 842 * big), 255)
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(size=10 * big)

    def write(x, y, text):
        draw.multiline_text((x * big, y * big), text, fill=0, font=font, spacing=5 * big)
    write(58, 110, "Trading Members of the Exchange are hereby informed that effective from\n"
                   "Friday, April 24, 2026, the Equity Shares of MEHUL TELECOM LIMITED shall be\n"
                   "listed and admitted to dealings on the Exchange in the list of 'MT' Group")
    y = 180
    for label, value in ROWS:
        height = 17 * (1 + value.count("\n"))
        for x0, x1 in ((58, 240), (240, 453)):
            draw.rectangle((x0 * big, y * big, x1 * big, (y + height) * big), outline=0, width=big)
        write(62, y + 2, label)
        write(244, y + 2, value)
        y += height
    write(58, y + 20, "a) Trading Members may note that securities will only be traded in Dematerialised form.")
    return image.resize((595, 842), Image.LANCZOS)


def test_layout_splits_the_table_into_cells():
    rows = bse_notice_pdfs.layout(_page())
    assert [len(r) for r in rows] == [1, 2, 2, 2, 2, 2, 2, 1]
    label, value = rows[2]
    assert label[2] <= 241 and value[0] >= 240  # split at the rule between the columns


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="needs tesseract")
def test_listing_notice_read_from_an_image():
    text = " ".join(bse_notice_pdfs.read_image(_page()).split())
    notice = {**bse_notice_pdfs.parse_header(HEADER % "Annexures", [ANNEXURES]), "content": text, "from_image": True}
    got = bse_notices.parse_listing(notice)
    assert (got["issue_price"], got["isin"], got["scrip_code"]) == (98, "INE1K0V01011", "544751")
    assert (got["listing_date"], got["allotment_date"]) == (dt.date(2026, 4, 24), dt.date(2026, 4, 22))
    assert (got["market_lot"], got["group"]) == (1200, "MT")


def test_repair_isin():
    assert bse_notices.repair_isin("INE1KOVO1011") == "INE1K0V01011"  # zeros read as O (Mehul Telecom)
    assert bse_notices.repair_isin("INE1K0V01011") == "INE1K0V01011"
    assert bse_notices.repair_isin("INE0O9T01021") == "INE0O9T01021"  # a real O stays
    assert bse_notices.repair_isin("INE1K0V01012") is None            # wrong check digit, nothing to swap


def test_confirm_isin_takes_the_price_files_word(tmp_path, monkeypatch, capsys):
    prices = pd.DataFrame({"symbol": [544751], "isin": ["INE1K0V01011"]})
    monkeypatch.setattr(bse_notices.bse_bhavcopy, "path_for", lambda day: tmp_path)
    monkeypatch.setattr(bse_notices.bse_bhavcopy, "load_range", lambda start, end: prices)
    row = {"company": "MEHUL TELECOM LIMITED", "notice": "20260423-27", "listing_date": dt.date(2026, 4, 24),
           "scrip_code": "544751", "isin": "INE1KOV01012"}
    assert bse_notices.confirm_isin(row)["isin"] == "INE1K0V01011"
    assert "read INE1KOV01012" in capsys.readouterr().out
    assert bse_notices.confirm_isin({**row, "scrip_code": "544757"})["isin"] == "INE1KOV01012"
    assert "did not trade" in capsys.readouterr().out
