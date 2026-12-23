import json

import pytest

from pipeline import sebi_offers as o

ANJALI = """DETAILS OF THE OFFER TO THE PUBLIC Type Fresh Issue size Offer for Sale size Fresh Issue and Offer for Sale Up to [●] equity shares of
face value of ₹5 each aggregating up to ₹ 9,250.00 million Up to [●] equity shares of face value of ₹5 each aggregating up to ₹ 1,750.00 million
Up to [●] equity shares aggregating up to ₹ 11,000.00 million The Offer is being made pursuant to Regulation 6(1)
BOOK RUNNING LEAD MANAGERS NAME AND LOGO OF THE BOOK RUNNING LEAD MANAGERS CONT ACT PERS ON TELEPHONE AND E-MAIL IIFL Capital Services Limited
Y ogesh Malpani / Pawan Kumar Jain T el: +91 22 4646 4728 E-mail: a.ipo@iiflca p.com Axis Capital Limited Pavan Naik E-mail: a@axiscap.in
REGISTRAR TO THE OFFER NAME AND LOGO OF REGISTRAR CONTACT PERSON TELEPHONE AND E-MAIL MUFG Intime India Private Limited (Formerly Link Intime
India Private Limited) Shanti Gopalkrishnan Email: a.ipo@in.mpms.mufg.com BID/OFFER PERIOD ANCHOR INVESTOR BIDDING DATE Thursday, December 17, 2026
BID/OFFER OPENS ON Friday, December 18, 2026 BID/OFFER CLOSES ON(1) Tuesday, December 22, 2026 (1) UPI mandate end time"""


def test_reads_a_summary():
    assert o.dates(ANJALI) == {"opens": "2026-12-18", "closes": "2026-12-22"}
    assert o.size(ANJALI) == {"kind": "both", "fresh": 925.0, "sale": 175.0}
    assert o.people(ANJALI) == {"leads": ["IIFL Capital Services", "Axis Capital"], "registrar": "MUFG Intime India"}


@pytest.mark.parametrize("text, opens, closes", [
    # broken words, and footnote marks after the date
    ("BID/ ISSUE PERIOD Monday, Decembe r 21, 2026 BID/ISSU E OPENS ON Tuesday, December 22, 2026 BID/ISSUE CLOSES ON** Thursday, December 24, 2026^",
     "2026-12-22", "2026-12-24"),
    ("BID/OFFER OPENS ON Monday, December 28, 2026 BID/ OFFER CLOSES ON Wednesday, December 30,2026 ^", "2026-12-28", "2026-12-30"),
    # the anchor investors' day also "opens and closes on" a date
    ("ANCHOR INVESTOR BID/ OFFER PERIOD OPENS AND CLOSES ON* Wednesday, December 16, 2026 BID/ OFFER OPENS ON Thursday, December 17, 2026 "
     "BID/ OFFER CLOSES ON Monday, December 21, 2026^", "2026-12-17", "2026-12-21"),
    ("OFFER OPENS ON FRIDAY, DECEMBER 11, 2026 BID/ OFFER CLOSES ON TUESDAY DECEMBER 15, 2026*", "2026-12-11", "2026-12-15")])
def test_dates_as_written(text, opens, closes):
    assert o.dates(text) == {"opens": opens, "closes": closes}


def test_dates_that_make_no_sense_are_refused():
    assert o.dates("BID/OFFER OPENS ON [●] BID/OFFER CLOSES ON [●]") == {}
    with pytest.raises(ValueError):
        o.dates("OPENS ON Friday, December 18, 2026 CLOSES ON Tuesday, December 15, 2026")


def test_size_in_shares_when_the_amount_is_blank():
    text = ("DETAILS OF THE OFFER TYPE Offer for Sale Not applicable Offer for Sale of up to 86,418,887 Equity Shares of face value of ₹1 each "
            "aggregating up to ₹[●] million The Offer is being made")
    assert o.size(text) == {"kind": "sale", "saleShares": 86418887}
    text = ("DETAILS OF THE PUBLIC OFFER TYPE FRESH ISSUE SIZE OFFER FOR SALE SIZE Fresh Issue and Offer for Sale Up to 2,12,00,000 Equity Shares of "
            "face value ₹10 each aggregating up to ₹[●] Lakhs Up to 52,00,000 Equity Shares aggregating up to ₹[●] Lakhs This Offer is being made")
    assert o.size(text) == {"kind": "both", "freshShares": 21200000, "saleShares": 5200000}
    assert o.size("DETAILS OF THE ISSUE TYPE FRESH ISSUE SIZE Fresh Issue [●] Equity Shares aggregating up to ₹ 33,500.00 million Not Applicable "
                  "The Issue is being made") == {"kind": "fresh", "fresh": 3350.0}


def test_a_lead_manager_we_failed_to_read_stops_that_ipo():
    with pytest.raises(ValueError, match="2 e-mail"):
        o.people("BOOK RUNNING LEAD MANAGERS JM Financial Limited x@jmfl.com something unreadable y@z.com REGISTRAR TO THE OFFER KFin")


@pytest.mark.parametrize("title, name", [
    ("Oswal Cables Limited - Red Abridged Prospectus", "Oswal Cables Limited"), ("Veritas Finance Limited- RHP", "Veritas Finance Limited"),
    ("Gujarat Victory Forgings Limited – Abridged Prospectus", "Gujarat Victory Forgings Limited"),
    ("Sagar Defence Engineering Limite - Abridged Prospectus", "Sagar Defence Engineering Limited")])
def test_issuer(title, name):
    assert o.issuer(title) == name


def test_the_list_page():
    row = ("<tr role='row'><td>Dec 21, 2026</td><td><a href=\"https://www.sebi.gov.in/filings/public-issues/dec-2026/{0}.html\" target=_blank>"
           "Oswal Cables Limited - RHP</a><a href='https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/O%20C_p.pdf'></a></td></tr>")
    out = o.filings(row.format("oswal-cables-limited-rhp_1") + row.format("addendum-to-rhp-of-x_2") + row.format("x-limited-prospectus_3"))
    assert [(f["id"], f["filed"], f["name"], f["summary"]) for f in out] == [
        ("oswal-cables-limited-rhp_1", "2026-12-21", "Oswal Cables Limited", "https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/O%20C_p.pdf")]


def test_only_new_prospectuses_are_downloaded(tmp_path, monkeypatch):
    """A machine that has filings.json but none of the documents keeps the older IPOs and asks SEBI only for new ones."""
    row = ("<tr role='row'><td>Dec {1}, 2026</td><td><a href=\"https://www.sebi.gov.in/filings/public-issues/dec-2026/{0}-limited-rhp_1.html\">"
           "{0} Limited - RHP</a><a href='https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/{0}.pdf'></a></td></tr>")
    names = ["Alpha", "Beta", "Gamma", "Delta", "Kappa", "Sigma", "Omega", "Theta", "Zeta", "Iota"]
    asked, raw = [], tmp_path / "raw"

    def get(url):
        asked.append(url)
        return "".join(row.format(n, 21) for n in names).encode() if url == o.LIST_URL else b"%PDF" + url.encode()

    def read(path):
        if b"Iota" in path.read_bytes():
            raise ValueError("2 e-mail addresses")
        return {"opens": "2026-12-22", "closes": "2026-12-24"}

    monkeypatch.setattr(o, "RAW", raw), monkeypatch.setattr(o, "SITE", tmp_path), monkeypatch.setattr(o, "PAUSE", 0)
    monkeypatch.setattr(o, "_get", get), monkeypatch.setattr(o, "read", read)
    (tmp_path / "ipos.json").write_text("[]")
    offers = lambda: [d["name"] for d in json.loads((tmp_path / "offers.json").read_text())["offers"]]
    o.fetch(), o.build()
    assert len(asked) == 11 and len(offers()) == 9

    for pdf in raw.glob("*.pdf"):
        pdf.unlink()
    asked.clear()
    names[0] = "Epsilon"  # a new prospectus pushes the oldest off SEBI's list
    o.fetch(), o.build()
    assert [u.rsplit("/", 1)[1] for u in asked[1:]] == ["Epsilon.pdf", "Iota.pdf"]  # one we couldn't read is tried again
    assert offers() == sorted(["Alpha", *names[:9]])
