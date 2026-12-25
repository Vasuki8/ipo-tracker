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
        if url in (o.LIST_URL, o.FINAL_URL):
            return "".join(row.format(n, 21) for n in names).encode()
        return b"%PDF" + url.encode()

    def read(path):
        if b"Iota" in path.read_bytes():
            raise ValueError("2 e-mail addresses")
        return {"opens": "2026-12-22", "closes": "2026-12-24"}

    monkeypatch.setattr(o, "RAW", raw), monkeypatch.setattr(o, "SITE", tmp_path), monkeypatch.setattr(o, "PAUSE", 0)
    monkeypatch.setattr(o, "_get", get), monkeypatch.setattr(o, "read", read)
    (tmp_path / "ipos.json").write_text("[]")
    offers = lambda: [d["name"] for d in json.loads((tmp_path / "offers.json").read_text())["offers"]]
    o.fetch(), o.build()
    assert len(asked) == 12 and len(offers()) == 9

    for pdf in raw.glob("*.pdf"):
        pdf.unlink()
    asked.clear()
    names[0] = "Epsilon"  # a new prospectus pushes the oldest off SEBI's list
    o.fetch(), o.build()
    assert [u.rsplit("/", 1)[1] for u in asked[1:-1]] == ["Epsilon.pdf", "Iota.pdf"]  # one we couldn't read is tried again
    assert offers() == sorted(["Alpha", *names[:9]])


@pytest.mark.parametrize("text, found", [
    ("Bid Lot 98 Equity Shares of face value of ₹ 10/- each and in multiples of 98 Equity Shares of face value of ₹ 10/- each thereafter", {"lot": 98}),
    ("Bid Lot 35 Equity Shares of face value of ₹1 each and in multiples of 35 Equity Shares of face value of ₹1 each thereafter "
     "Cap Price The higher end of the Price Band being ₹ 425 per Equity Share, above which "
     "Floor Price The lower end of the Price Band being ₹ 404 per Equity Share", {"low": 404, "high": 425, "lot": 35}),
    ("Cap Price The higher end of the Price Band, i.e., ₹ 13 per Equity Share Floor Price The lower end of the Price Band, in this case ₹12 per "
     "Bid Lot 1,153 Equity Shares of face value of ₹1 each and in multiples of 1,153 Equity Shares", {"low": 12, "high": 13, "lot": 1153}),
    ("Floor Price The lower end of the Price Band, subject to any revision(s) thereto, not being less than the face value of Equity Shares, at or above "
     "which the Offer Price Price Band of a minimum price (Floor Price) of ₹163 and the maximum price (Cap Price) of ₹172.", {"low": 163, "high": 172}),
    ("Price Band Price band of a minimum price of ₹[●] per Equity Share (Floor Price) and the maximum price of ₹[●] per Equity Share", {}),
])
def test_price_band_in_a_final_prospectus(text, found):
    assert o.terms(text) == found


@pytest.mark.parametrize("figures", [(100, 104), (100, 121), (100, 106, 94), (100, 106, 142)])
def test_figures_sebis_rules_dont_allow(figures):
    with pytest.raises(ValueError):
        o.check(*figures)


@pytest.fixture
def one_ipo(tmp_path, monkeypatch):
    """Alpha has a prospectus and nothing else. Returns what the site would show for it."""
    monkeypatch.setattr(o, "RAW", tmp_path), monkeypatch.setattr(o, "SITE", tmp_path), monkeypatch.setattr(o, "PAUSE", 0)
    monkeypatch.setattr(o, "_india", lambda: "2026-12-25")
    (tmp_path / "ipos.json").write_text("[]")
    (tmp_path / "filings.json").write_text(json.dumps({"checked": "2026-12-24", "filings": [
        {"id": "alpha-rhp_1", "page": "p", "filed": "2026-12-21", "name": "Alpha Limited", "found": {"opens": "2026-12-28", "closes": "2026-12-30", "leads": []}}]}))

    def shown():
        o.build()
        return json.loads((tmp_path / "offers.json").read_text())["offers"][0].get("band")
    return shown


REPORTS = [["Paper", "https://www.paper.in/alpha"], ["Broker", "https://broker.com/alpha"]]


def test_a_price_band_needs_two_sites(one_ipo, capsys):
    assert one_ipo() is None
    assert "alpha-rhp_1 | Alpha | opens 2026-12-28" in capsys.readouterr().out
    for reports in (REPORTS[:1], [REPORTS[0], ["Paper again", "https://paper.in/beta"]], [REPORTS[0], ["Broker", "broker.com/alpha"]]):
        with pytest.raises(SystemExit):
            o.price("alpha-rhp_1", 100, 106, 141, reports)
    assert one_ipo() is None
    o.price("alpha-rhp_1", 100, 106, None, REPORTS)
    assert one_ipo() == {"low": 100, "high": 106, "from": [{"name": n, "url": u} for n, u in REPORTS]}
    assert "lot size only" in capsys.readouterr().out
    o.price("alpha-rhp_1", 100, 106, 141, REPORTS)
    assert one_ipo()["lot"] == 141
    assert "No price band wanted" in capsys.readouterr().out


def test_the_final_prospectus_wins(one_ipo, tmp_path, monkeypatch, capsys):
    o.price("alpha-rhp_1", 100, 106, 140, REPORTS)
    row = ("<tr role='row'><td>Dec 31, 2026</td><td><a href=\"https://www.sebi.gov.in/filings/public-issues/dec-2026/{0}-limited-prospectus_9.html\">"
           "{0} Limited - Prospectus</a></td></tr>")
    page = "".join(row.format(n) for n in ["Alpha", *(f"Other{chr(65 + i)}" for i in range(9))]).encode()
    asked = []

    def get(url):
        asked.append(url)
        return page if url == o.FINAL_URL else b"src='https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1.pdf'" if url.endswith("html") else b"%PDF"
    monkeypatch.setattr(o, "_get", get), monkeypatch.setattr(o, "read_final", lambda path: {"low": 100, "high": 106, "lot": 141})
    saved = json.loads((tmp_path / "filings.json").read_text())
    known = {f["id"]: f for f in saved["filings"]}
    o.finals(known)
    assert "NEWS REPORTS WERE WRONG: {'lot': 140}" in capsys.readouterr().out
    (tmp_path / "filings.json").write_text(json.dumps(saved))
    shown = one_ipo()
    assert shown["lot"] == 141 and shown["final"] and shown["from"][0]["url"].endswith("prospectus_9.html")
    o.finals(known)
    assert len(asked) == 4  # the list twice, its page and the document once
