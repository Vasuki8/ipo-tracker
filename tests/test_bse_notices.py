"""Unit tests for parsing BSE notices. Texts follow real notices from October 2024."""
import datetime as dt
import zipfile

import pytest
import requests

from pipeline import bse_notice_pdfs, bse_notices

LISTING_PAGE = """<table>
<tr><td>Notice No.</td><td>20241010-39</td></tr>
<tr><td>Notice Date</td><td>10 Oct 2024</td></tr>
<tr><td>Category</td><td>Company related</td></tr>
<tr><td>Segment</td><td>Equity</td></tr>
<tr><td>Subject</td><td>Listing of Equity Shares of Khyati Global Ventures Limited</td></tr>
<tr><td>Attachments</td><td><a class ='tablebluelink ' href=https://www.bseindia.com/markets/MarketInfo/DownloadAttach.aspx?id=20241010-39&attachedId=c06466b2-06e0-4fd9-8ab7-2675fa410978 target='_self' >Annexure II.pdf</a> ;</td></tr>
<tr><td>Content</td><td>Trading Members of the Exchange are hereby informed that effective from Friday,
October 11, 2024 , the Equity Shares of Khyati Global Ventures Limited shall be listed and admitted to
dealings on the Exchange in the list of 'MT' Group of Securities. No. of Securities 6978100 Equity Shares
of Rs.10/- each fully paid up Scrip Code 544270 ISIN No. INE0S9501014 Market Lot 1200
Issue Price for the current Public issue Rs. 99/- per share (Face Value of Rs. 10/- and premium of Rs. 89/-)
Date of Allotment in the public issue: October 9, 2024 Pari Pasu Yes</td></tr>
</table>"""

EMPTY_PAGE = """<table><tr><td>Notice No.</td><td></td></tr><tr><td>Subject</td><td></td></tr></table>"""


def test_parse_notice_reads_fields_and_attachments():
    n = bse_notices.parse_notice(LISTING_PAGE)
    assert n["notice"] == "20241010-39"
    assert n["category"] == "Company related"
    assert n["subject"] == "Listing of Equity Shares of Khyati Global Ventures Limited"
    assert n["attachments"] == [{
        "name": "Annexure II.pdf",
        "url": "https://www.bseindia.com/markets/MarketInfo/DownloadAttach.aspx?id=20241010-39"
               "&attachedId=c06466b2-06e0-4fd9-8ab7-2675fa410978"}]


def test_parse_notice_returns_none_past_the_last_number():
    assert bse_notices.parse_notice(EMPTY_PAGE) is None


def test_parse_listing():
    row = bse_notices.parse_listing(bse_notices.parse_notice(LISTING_PAGE))
    assert row == {
        "company": "Khyati Global Ventures Limited", "notice": "20241010-39",
        "listing_date": dt.date(2024, 10, 11), "group": "MT", "issue_price": 99.0, "shares": 6978100.0,
        "scrip_code": "544270", "isin": "INE0S9501014", "market_lot": 1200.0,
        "allotment_date": dt.date(2024, 10, 9)}


def test_parse_listing_skips_the_advance_notice_without_a_price():
    notice = {"notice": "20241010-1", "subject": "Listing of Equity Shares of Khyati Global Ventures Limited",
              "content": "shall be listed and admitted to dealings on the Exchange in due course.",
              "attachments": []}
    assert bse_notices.parse_listing(notice) is None


def test_parse_anchor():
    notice = {"notice": "20241014-51",
              "subject": "Public Issue of Hyundai Motor India Limited- Allocation to Anchor Investors",
              "content": "under Anchor Investors (AIs) portion in the Public Issue of Hyundai Motor India Limited, "
                         "4,24,24,890 equity shares have been subscribed today at Rs. 1960 /- per equity share.",
              "attachments": [{"name": "letter.pdf", "url": "https://example/x"}]}
    row = bse_notices.parse_anchor(notice)
    assert row["company"] == "Hyundai Motor India Limited"
    assert row["anchor_shares"] == 42424890.0
    assert row["anchor_price"] == 1960.0
    assert row["letter_url"] == "https://example/x"


def test_lead_managers_keeps_and_inside_a_name():
    text = ('The IPO Committee, in consultation with Kotak Mahindra Capital Company Limited, HSBC Securities '
            'and Capital Markets (India) Private Limited, and Morgan Stanley India Company Private Limited '
            '("Book Running Lead Managers"), has finalized allocation')
    assert bse_notices.lead_managers(text) == [
        "Kotak Mahindra Capital Company Limited",
        "HSBC Securities and Capital Markets (India) Private Limited",
        "Morgan Stanley India Company Private Limited"]


def test_lead_managers_other_wordings():
    assert bse_notices.lead_managers(
        'in consultation with the Book Running Lead Managers, namely Axis Capital Limited and '
        'ICICI Securities Limited (the "BRLMs")') == ["Axis Capital Limited", "ICICI Securities Limited"]
    assert bse_notices.lead_managers('in consultation with Hem Securities Limited ("Book Running Lead Manager")') \
        == ["Hem Securities Limited"]
    assert bse_notices.lead_managers("allocation was finalised by the Board") == []


def test_name_key():
    assert bse_notices.name_key("Garuda Construction & Engineering Ltd.") == \
        bse_notices.name_key("GARUDA CONSTRUCTION AND ENGINEERING LIMITED")


def _listing(subject: str, content: str) -> dict:
    return {"notice": "x", "subject": subject, "content": content, "attachments": []}


def test_parse_listing_reads_dates_with_words_broken_by_spaces():
    # Medi Assist, 19 Jan 2024: BSE's page splits "Tuesday" and sometimes the year.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Medi Assist Healthcare Services Limited",
        "effective from Tues day, January 23, 202 4 , the equity shares shall be listed in the list of 'B ' "
        "Group of Securities. Scrip Code 544088 ISIN No. INE456Z01021 Market Lot 1 Issue Price for the current "
        "Public issue Rs. 418/- per share Date of Allotment in the public issue: Janu ary 18, 2024 Pari Pasu Yes"))
    assert row["listing_date"] == dt.date(2024, 1, 23)
    assert row["allotment_date"] == dt.date(2024, 1, 18)
    assert row["group"] == "B"


def test_parse_listing_reads_a_lot_size_without_its_label():
    # Piotex, 16 May 2024: the "Market Lot" label is missing; the number follows the ISIN.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of PIOTEX INDUSTRIES LIMITED",
        "effective from Friday, May 17, 2024 , Scrip Code 544178 ISIN No. INE0R4W01015 1200 Issue Price for "
        "the current Public issue Rs. 94/- per share"))
    assert row["market_lot"] == 1200.0


def test_parse_listing_skips_further_public_offers():
    assert bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Vodafone Idea Limited pursuant to Further Public Offer",
        "Issue Price for the current Public issue Rs. 11/- per share")) is None


def test_parse_anchor_subject_wordings():
    content = "12,141,102 equity shares have been subscribed at Rs. 452 /- per equity share."
    row = bse_notices.parse_anchor(_listing("IPO of INDEGENE LIMITED - Allocation to Anchor Investors", content))
    assert row["company"] == "INDEGENE LIMITED"
    assert row["anchor_price"] == 452.0
    assert bse_notices.parse_anchor(
        _listing("FPO of VODAFONE IDEA LIMITED -Allocation to Anchor Investors", content)) is None
    # Mamata Machinery, 18 Dec 2024: "E quity" split by a space.
    assert bse_notices.parse_anchor(_listing(
        "Public Issue of MAMATA MACHINERY LIMITED- Allocation to Anchor Investors",
        "22,04,113 E quity Shares have been subscribed today at Rs. 243 /- per equity share."))["anchor_shares"] \
        == 2204113.0
    # Northern Arc, 13 Sep 2024: the subject stops at "Anchor".
    assert bse_notices.parse_anchor(_listing(
        "Public Issue of Northern Arc Capital Limited - Allocation to Anchor", content))["company"] \
        == "Northern Arc Capital Limited"


def test_lead_managers_named_after_the_brlm_label():
    # SAI Life Sciences, Dec 2024: names follow "to the Offer, namely,", with a "formerly" note.
    assert bse_notices.lead_managers(
        "in consultation with the book running lead managers to the Offer, namely, Kotak Mahindra Capital "
        "Company Limited, IIFL Capital Services Limited (Formerly known as IIFL Securities Limited), Jefferies "
        "India Private Limited and Morgan Stanley India Company Private Limited (together, the “Book Running "
        "Lead Managers”), has finalized allocation") == [
        "Kotak Mahindra Capital Company Limited", "IIFL Capital Services Limited",
        "Jefferies India Private Limited", "Morgan Stanley India Company Private Limited"]
    # Kross, Sep 2024: one lead manager after the label, no closing label.
    assert bse_notices.lead_managers(
        "in consultation with the Book Running Lead Manager to the Offer, Equirus Capital Private Limited, "
        "has finalized allocation") == ["Equirus Capital Private Limited"]


def test_lead_managers_without_a_label():
    # TBO Tek, May 2024.
    assert bse_notices.lead_managers(
        "in consultation with Axis Capital Limited, Goldman Sachs (India) Securities Private Limited and JM "
        "Financial Limited, has finalized allocation") == [
        "Axis Capital Limited", "Goldman Sachs (India) Securities Private Limited", "JM Financial Limited"]


def test_lead_managers_generic_or_jumbled_text_gives_none():
    assert bse_notices.lead_managers(
        "in consultation with the Book Running Lead Managers to the Offer, has finalized allocation") == []
    assert bse_notices.lead_managers(
        'consultation ("Book Running Limited Markets Capital SBI and Limited Management Securities Limited, '
        "has finalized allocation") == []


def test_parse_listing_short_subject_and_non_equity():
    content = ("effective from Friday, October 4, 2024 , Scrip Code 544265 ISIN No. INE0QUL01011 Market Lot 1200 "
               "Issue Price for the current Public issue Rs. 105/- per share")
    # Nexxus Petro, 3 Oct 2024: the subject leaves out "Equity Shares of".
    assert bse_notices.parse_listing(_listing("Listing of Nexxus Petro Industries Limited", content))["isin"] \
        == "INE0QUL01011"
    # Social Stock Exchange instruments have an INS... ISIN and are not IPOs.
    assert bse_notices.parse_listing(_listing(
        "Listing of Zero Coupon Zero Principal instrument of X", content.replace("INE0QUL01011", "INS0TYR12015"))) \
        is None


GODREJ_2010 = (
    "Trading Members of the Exchange are hereby informed that effective from Tuesday, January 5, 2010 the equity "
    "shares of Godrej Properties Limited are listed and admitted to dealings on the Exchange in the list of B Group. "
    "Name of the company Securities Market Lot Scrip Code Godrej Properties Limited 6,98,50,009 Equity shares of "
    "Rs.10/- each fully paid-up. Distinctive numbers: (1 to 6,98,50,009) One Share 533150 Registered Office : "
    "Godrej Bhavan, 4th Floor, 4A, Home Street , Fort, Mumbai 400 001 Abbreviated Name on BOLT System GODREJ PROP "
    "Scrip ID on BOLT System GODREJPRP ISIN No. INE484J01019 Issue price: Rs. 490 Per share (Face Value of Rs. 10/- "
    "and Premium of Rs. 480) Date of Allotment: December 23, 2009")


def test_parse_listing_2010_layout():
    # Godrej Properties, 30 Dec 2009: scrip code in a table row, group without quotes.
    row = bse_notices.parse_listing(_listing("Listing of Equity Shares of Godrej Properties Limited", GODREJ_2010))
    assert row == {
        "company": "Godrej Properties Limited", "notice": "x", "listing_date": dt.date(2010, 1, 5), "group": "B",
        "issue_price": 490.0, "shares": 69850009.0, "scrip_code": "533150", "isin": "INE484J01019",
        "market_lot": None, "allotment_date": dt.date(2009, 12, 23)}


def test_parse_listing_skips_other_listings_that_quote_an_issue_price():
    for subject in ["Listing of new securities of Bajaj Electricals Limited",
                    "Listing of Partly paid-up Equity Shares (Rights issue) of City Union Bank Limited",
                    "Listing of New Equity Shares of ICICI Bank Ltd. (Scrip Code: 532174)",
                    "Listing of Debt securities of ABK Consultants Private Limited",
                    "Listing of Units of BHARAT HIGHWAYS INVIT"]:
        assert bse_notices.parse_listing(_listing(subject, GODREJ_2010)) is None, subject


def test_parse_listing_2010_date_and_price_variants():
    base = ("Scrip Code 533228 ISIN No. INE180K01011 Issue price: Rs. 110 Per share "
            "Date of Allotment in the public issue: 20 th August 2010 1. Trading Members")
    cases = {
        "effective from Friday, May 21 st 2010; the equity shares": dt.date(2010, 5, 21),    # Jaypee Infratech
        "effective from Wednesday July 21 st 2010, the equity shares": dt.date(2010, 7, 21),  # HMVL
        "effective from Wednesday 25 th August, 2010, the equity shares": dt.date(2010, 8, 25),  # Prakash Steelage
        "effective from Thursday 09 th September 2010, the equity shares": dt.date(2010, 9, 9),  # Gujarat Pipavav
    }
    for text, expected in cases.items():
        row = bse_notices.parse_listing(_listing("Listing of Equity Shares of X Limited", text + " " + base))
        assert row["listing_date"] == expected, text
        assert row["allotment_date"] == dt.date(2010, 8, 20)


def test_parse_listing_2010_category_price_heading_and_spaced_isin():
    # SKS Microfinance, Aug 2010: different prices by investor category; the first is taken.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of SKS Microfinance Limited",
        "ISIN No. INE180K01011 Issue Price: QIB & NII category : Rs. 985/- per share. Retail category : Rs. 935/-"))
    assert row["issue_price"] == 985.0
    # Technofab, Jul 2010: the subject starts with ":" and the ISIN has a space in it.
    row = bse_notices.parse_listing(_listing(
        ": Listing of Equity Shares of Technofab Engineering Limited",
        "ISIN No. I NE509K01011 Issue price: Rs. 240 Per share"))
    assert row["company"] == "Technofab Engineering Limited"
    assert row["isin"] == "INE509K01011"
    # Standard Chartered's Indian Depository Receipts (Jun 2010) are not an IPO.
    assert bse_notices.parse_listing(_listing(
        "Listing of Indian Depository Receipts (IDRs) of Standard Chartered PLC",
        "ISIN No. INE028L21018 Issue price: Rs. 104")) is None


def test_parse_listing_2011_category_prices_trading_notice_and_unit_lot():
    # L&T Finance Holdings, Aug 2011: categories, then " - Rs."; the first price is taken.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of L&T Finance Holdings Limited",
        "ISIN No. INE498L01015 Issue Price: QIB, HNI, Retail & L&T Shareholders - Rs. 52/- "
        "Anchor Investors – Rs. 56/- Employees – Rs. 50/- Date of Allotment in the public issue: August 06, 2011 "
        "Trades effected in this scrip will be in unit market lot (i.e. one share)."))
    assert row["issue_price"] == 52.0
    assert row["market_lot"] == 1.0
    # Tree House, Aug 2011: categories run straight into "Rs.".
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Tree House Education & Accessories Limited",
        "ISIN No. INE040M01013 Issue Price: QIB, HNI, Anchor Rs.135/- Retail Shareholders - Rs.129/-"))
    assert row["issue_price"] == 135.0
    # Vaswani Industries, Oct 2011: held up by a SAT order, priced only in the later trading notice.
    row = bse_notices.parse_listing(_listing(
        "Trading of Equity Shares of Vaswani Industries Limited",
        "I) Equity Shares – Initial Public Offer The under mentioned new securities of Vaswani Industries "
        "Limited (Scrip Code: 533576) are permitted to trade with effect from Monday, October 24, 2011 in Group B. "
        "ISIN No. INE590L01019 Issue Price: Rs. 49/- per share"))
    assert (row["company"], row["issue_price"], row["listing_date"]) == (
        "Vaswani Industries Limited", 49.0, dt.date(2011, 10, 24))
    # Exchange-traded fund units quote a price too, but are not an IPO.
    assert bse_notices.parse_listing(_listing(
        "Listing of additional units of IDBI Mutual Fund – IDBI Gold ETF (IDBIGOLD) (Scrip Code: 533719)",
        "Issue Price: Rs. 2901.5624")) is None


def test_parse_listing_2012_sme_lot_in_a_sentence():
    # BCB Finance, Mar 2012: the SME lot is given only in the trading sentence.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of BCB Finance Limited",
        "ISIN No. INE164L01015 Issue Price: Rs. 25/- per share Trades effected in this scrip will be in "
        "minimum market lot (i.e. 4000 equity shares) and the same shall be modified by the Exchange"))
    assert row["market_lot"] == 4000.0
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Bronze Infra-Tech Limited",
        "ISIN No. INE164L01015 Issue Price: Rs. 15/- Trades effected in this scrip will be in "
        "minimum market lot (i.e. 8,000 equity shares)"))
    assert row["market_lot"] == 8000.0


def test_parse_listing_skips_fund_rollovers_and_preferential_allotments():
    assert bse_notices.parse_listing(_listing(
        "Listing of Roll Over of TATA MF FMP Series 44 Scheme B", "Issue Price Rs. 10")) is None
    assert bse_notices.parse_listing(_listing(
        "Listing of ICICI Prudential FMP Series 70-366 D Plan I after roll over", "Issue Price Rs. 10")) is None
    # SVP Global Ventures, Sep 2014: the subject reads like an IPO listing.
    assert bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of SVP Global Ventures Ltd Limited.",
        "with effect from Monday, September 22, 2014 Security Details 500,000 equity shares of Rs.10/- each "
        "issued at a premium of Re.230/- per share to Promoters and Other than Promoters on a preferential "
        "basis. Date of Allotment 28/05/2014 Issue Price Rs. 240/-")) is None


def test_parse_listing_2016_long_categories_and_price_typo():
    # ICICI Prudential Life, Sep 2016: a long list of investor categories before the price.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of ICICI Prudential Life Insurance Company Limited",
        "ISIN No. INE726G01019 Issue Price: QIB ,NII, RII, Eligible ICICI Bank Shareholders and Anchor "
        "Investor – Rs.334 /- per Equity Share (Face Value of Rs.10/- and premium of Rs. 324/-)"))
    assert row["issue_price"] == 334.0
    # Thyrocare, May 2016: the stated price is the face value by mistake; face value plus premium is right.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Thyrocare Technologies Limited",
        "ISIN No. INE594H01019 Issue Price: QIB ,NII, RII and Anchor Investor – Rs.10 /- per Equity Share "
        "(Face Value of Rs.10/- and premium of Rs. 436/-)"))
    assert row["issue_price"] == 446.0


def test_parse_listing_2017_variants():
    # Avenue Supermarts, Mar 2017: a space inside the day ("March 2 1 , 2017").
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Avenue Supermarts Limited",
        "effective from Tuesday , March 2 1 , 2017, the Equity Shares of Avenue Supermarts Limited shall be listed "
        "ISIN No. INE192R01011 Issue Price: Rs. 299/- per share"))
    assert row["listing_date"] == dt.date(2017, 3, 21)
    # Trident Texofab, Oct 2017: numeric allotment date and "with Premium".
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Trident Texofab Limited",
        "ISIN No. INE071Y01013 Issue Price: Rs.30/- per share (Face Value of Rs.10/- with Premium of Rs.20/-) "
        "Date of Allotment in the public issue: 29/09/2017 1. Trading Members"))
    assert (row["issue_price"], row["allotment_date"]) == (30.0, dt.date(2017, 9, 29))
    # Matrimony.com, Sep 2017: asterisks in the investor categories.
    row = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of Matrimony.com Limited",
        "ISIN No. INE866R01028 Issue Price: QIB ,NII, RII*, Employee* and Anchor Investor – Rs.985/- per Equity "
        "Share (Face Value of Rs. 5/- and premium of Rs. 980/-)"))
    assert row["issue_price"] == 985.0


def test_parse_anchor_2017_revision_and_trusts():
    notice = {"notice": "x", "attachments": [],
              "subject": "Public Issue of Indian Energy Exchange Limited - Revise Allocation to Anchor Investors",
              "content": "As per the revised allocation, 11 Als have subscribed to 7,89,120 equity shares at "
                         "Rs. 1,650/- per equity share."}
    row = bse_notices.parse_anchor(notice)
    assert (row["anchor_shares"], row["anchor_price"]) == (789120.0, 1650.0)
    for subject in ["Public Issue of IRB InvIT Fund - Allocation to Anchor Investors",
                    "Public Issue of India Grid Trust - Allocation to Anchor Investors",
                    "Public Issue of BHARAT HIGHWAYS INVIT-Allocation to Anchor Investors",
                    "Public Issue of Embassy Office Parks REIT (the “Embassy REIT”)- Allocation to Anchor Investors"]:
        assert bse_notices.parse_anchor({**notice, "subject": subject}) is None, subject


def test_parse_listing_2020_isin_without_no_and_commercial_paper():
    # UTI AMC, Oct 2020: "ISIN INE094J01016" with no "No.".
    n = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of UTI Asset Management Company Limited",
        "effective from Monday, October 12, 2020, the Equity Shares of UTI Asset Management Company Limited shall "
        "be listed and admitted to dealings on the Exchange in the list of 'B' Group of Securities. No. of "
        "Securities 126,787,254 Equity Shares of Rs.10/- each fully paid up Scrip Code 543238 ISIN INE094J01016 "
        "Market Lot 1 Issue Price for the current Public issue Rs. 554/- per share (Face Value of Rs. 10/- and "
        "premium of Rs. 544/-) Date of Allotment in the public issue October 08, 2020"))
    assert n["company"] == "UTI Asset Management Company Limited"
    assert (n["isin"], n["market_lot"], n["issue_price"]) == ("INE094J01016", 1, 554)
    # A lower-case "isin" in running text is not read as one.
    n = bse_notices.parse_listing(_listing(
        "Listing of Equity Shares of X Limited",
        "effective from Monday, October 12, 2020 Scrip Code 543238 the isin in the depository records Market Lot 1 "
        "Issue Price for the current Public issue Rs. 554/- per share"))
    assert n["isin"] is None
    assert bse_notices.parse_listing(_listing(
        "Listing of Commercial Paper of Larsen & Toubro Limited",
        "effective from Wednesday, March 25, 2020 Scrip Code 718627 Market Lot 1 Issue Price Rs. 484692/-")) is None


def test_parse_anchor_public_sme_issue():
    # Prevest Denpro, Sep 2021.
    n = bse_notices.parse_anchor({
        "notice": "20210914-18", "attachments": [],
        "subject": "Public SME Issue of Prevest Denpro Limited- Allocation to Anchor Investors",
        "content": "under Anchor Investors (AIs) portion in the Public Issue, 9,02,400 equity shares have been "
                   "subscribed today at Rs.84/- per equity share."})
    assert (n["company"], n["anchor_shares"], n["anchor_price"]) == ("Prevest Denpro Limited", 902400, 84)


class _FakeSession:
    """Answers with the given status codes in turn and counts the requests."""
    def __init__(self, *codes):
        self.codes, self.calls = list(codes), 0

    def get(self, url, timeout):
        self.calls += 1
        r = requests.Response()
        r.status_code = self.codes.pop(0)
        return r


@pytest.mark.parametrize("code", [403, 429])
def test_get_stops_at_the_first_refusal(code, monkeypatch):
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    session = _FakeSession(code, 200)
    with pytest.raises(SystemExit):
        bse_notices._get(session, "https://example.invalid/")
    assert session.calls == 1


def test_get_retries_a_server_error(monkeypatch):
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    session = _FakeSession(503, 200)
    assert bse_notices._get(session, "https://example.invalid/").status_code == 200
    assert session.calls == 2


def test_parse_listing_shares_wordings_group_and_mistyped_year():
    def shares(text):
        return bse_notices.parse_listing(_listing("Listing of Equity Shares of X Limited", text + " Issue Price Rs. 50/-"))["shares"]
    assert shares("1 ,55,26,400 equity shares of Rs. 10/- each fully paid up") == 15526400  # Channel Nine, 2013
    assert shares("169,843,538 Equity Shares of face value of Rs.1/- each") == 169843538    # L&T Infotech, 2016
    assert shares("134,811,530 Equity Shares of Re. 1 each") == 134811530                   # Varroc, 2018
    n = bse_notices.parse_listing(_listing(  # Apollo Micro Systems; BSE corrected the year in 20180123-4
        "Listing of Equity Shares of Apollo Micro Systems Limited",
        "with effect from Monday, January 22, 2018 in Group B Issue Price Rs. 275/- "
        "Date of Allotment in the public issue: January 18, 2017"))
    assert (n["group"], n["allotment_date"]) == ("B", dt.date(2018, 1, 18))


def test_parse_listing_with_last_years_date():
    # Fabino Life Sciences: notice of 12 Jan 2022, "effective from Thursday January 13, 2021".
    notice = _listing("Listing of Equity Shares of Fabino Life Sciences Limited",
                      "effective from Thursday January 13, 2021, the Equity Shares shall be listed Issue Price Rs. 36/-")
    assert bse_notices.parse_listing({**notice, "notice": "20220112-10"})["listing_date"] == dt.date(2022, 1, 13)
    assert bse_notices.parse_listing({**notice, "notice": "20210112-10"})["listing_date"] == dt.date(2021, 1, 13)


def _anchor(subject, content, attachments=()):
    return bse_notices.parse_anchor({"notice": "20200101-1", "subject": subject, "content": content,
                                     "attachments": [{"name": n, "url": n} for n in attachments]})


def test_parse_anchor_spaced_number_follow_ons_and_corrigendum():
    text = "6,13, 200 equity shares have been subscribed today at Rs. 100/- per equity share."  # Shri Balaji Valve
    n = _anchor("Public Issue of X Limited- Allocation to Anchor Investors", text,
                ["X_Corrigendum_Notice.pdf", "X_Intimation.pdf"])  # IEX, 2017
    assert (n["anchor_shares"], n["letter_url"]) == (613200, "X_Intimation.pdf")
    assert _anchor("Public Issue of TATA Steel Limited (FPO) - Allocation to Anchor Investors", text) is None
    assert _anchor("Further Public Issue of Adani Enterprises Limited- Allocation to Anchor Investors", text) is None
    assert _anchor("Public Issue of Standard Chartered PLC - Allocation to Anchor Investors",
                   "3,60,00,000 IDRs have been subscribed today at Rs.104/- per IDR.") is None


@pytest.mark.parametrize("day, numbers, expected", [
    (dt.date(2014, 8, 26), [1, *range(20, 60)], 41),  # a gap after the first notice
    (dt.date(2014, 8, 30), [1, 2], 2),                # a Saturday is not searched further
])
def test_fetch_day_looks_past_a_gap_on_a_short_weekday(day, numbers, expected, tmp_path, monkeypatch):
    asked = []

    def fake_get(session, url):
        n = int(url.rsplit("-", 1)[1])
        asked.append(n)
        r = requests.Response()
        r._content = str(n).encode()
        return r
    monkeypatch.setattr(bse_notices, "RAW_DIR", tmp_path)
    monkeypatch.setattr(bse_notices, "_get", fake_get)
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    monkeypatch.setattr(bse_notices, "parse_notice", lambda text: {"notice": text} if int(text) in numbers else None)
    assert bse_notices.fetch_day(day, None) == expected
    assert max(asked) <= bse_notices.LOOK_FURTHER_TO


@pytest.mark.parametrize("traded", [True, False])
def test_fetch_day_stops_when_a_trading_day_has_no_notices(traded, tmp_path, monkeypatch):
    def fake_get(session, url):
        r = requests.Response()
        r._content = b"<html>Something else</html>"
        return r
    day = dt.date(2026, 3, 16)
    monkeypatch.setattr(bse_notices, "RAW_DIR", tmp_path / "notices")
    monkeypatch.setattr(bse_notices.nse_bhavcopy, "RAW_DIR", tmp_path / "nse")
    monkeypatch.setattr(bse_notices.bse_bhavcopy, "RAW_DIR", tmp_path / "bse")
    monkeypatch.setattr(bse_notices, "_get", fake_get)
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    if traded:
        prices = bse_notices.nse_bhavcopy.path_for(day)
        prices.parent.mkdir(parents=True)
        prices.touch()
        with pytest.raises(SystemExit, match="Something else"):
            bse_notices.fetch_day(day, None)
        assert not bse_notices.path_for(day).exists()  # nothing saved, so a later run asks again
    else:
        assert bse_notices.fetch_day(day, None) == 0   # a holiday
        assert bse_notices.path_for(day).exists()


def _pdf_day(monkeypatch, tmp_path, answers):
    """Run bse_notice_pdfs.fetch_day against {number: (status, body)}; other numbers answer 404."""
    def request(session, url, missing=frozenset()):
        r = requests.Response()
        r.status_code, r._content = answers.get(int(url.rsplit("-", 1)[1][:-4]), (404, b"not found"))
        r.url = url
        return r
    monkeypatch.setattr(bse_notice_pdfs, "PDF_DIR", tmp_path / "pdfs")
    monkeypatch.setattr(bse_notices.nse_bhavcopy, "RAW_DIR", tmp_path / "nse")
    monkeypatch.setattr(bse_notices.bse_bhavcopy, "RAW_DIR", tmp_path / "bse")
    monkeypatch.setattr(bse_notices, "_get", request)
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    return bse_notice_pdfs.fetch_day(dt.date(2026, 3, 14), None)


def test_pdf_notices_are_saved_as_sent(tmp_path, monkeypatch):
    assert _pdf_day(monkeypatch, tmp_path, {1: (200, b"%PDF-1"), 3: (200, b"%PDF-3")}) == 2
    with zipfile.ZipFile(bse_notice_pdfs.zip_for(dt.date(2026, 3, 14))) as z:
        assert z.namelist() == ["20260314-1.pdf", "20260314-3.pdf"]
        assert z.read("20260314-3.pdf") == b"%PDF-3"


def test_pdf_fetch_stops_on_a_page_that_is_not_a_notice(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="is not a PDF"):
        _pdf_day(monkeypatch, tmp_path, {1: (200, b"<html>Home</html>")})
    assert not bse_notice_pdfs.zip_for(dt.date(2026, 3, 14)).exists()


def test_get_takes_a_404_as_an_answer_only_when_told_to(monkeypatch):
    monkeypatch.setattr(bse_notices.time, "sleep", lambda s: None)
    session = _FakeSession(404)
    assert bse_notices._get(session, "https://example.invalid/", missing=frozenset({404})).status_code == 404
    assert session.calls == 1


def test_anchor_subjects_without_a_dash_or_without_public_issue_of():
    text = "1,26,48,000.00 Equity Shares have been subscribed today at Rs. 138/- per equity share."
    for subject, company in [
        ("Public Issue of MILLWORKS TECHNOLOGIES LIMITED Allocation to Anchor Investors", "MILLWORKS TECHNOLOGIES LIMITED"),
        ("Public Issue of GOLDLINE PHARMACEUTICAL LIMITEDAllocation to Anchor Investors", "GOLDLINE PHARMACEUTICAL LIMITED"),
        ("AMIR CHAND JAGDISH KUMAR (EXPORTS) LIMITED- Allocation to Anchor Investors", "AMIR CHAND JAGDISH KUMAR (EXPORTS) LIMITED"),
    ]:
        row = bse_notices.parse_anchor({"notice": "20260713-25", "subject": subject, "content": text, "attachments": []})
        assert (row["company"], row["anchor_shares"], row["anchor_price"]) == (company, 12648000, 138)


def test_an_update_to_an_anchor_allocation_is_not_a_second_one():
    for subject in ("Public Issue of Xtranet Technologies Limited - update on Allocation to Anchor Investors",
                    "Public Issue of SBI Cards and Payment Services Limited- Update in Allocation to Anchor Investors"):
        assert bse_notices.parse_anchor({"notice": "20260723-39", "subject": subject, "content": "", "attachments": []}) is None


def test_scrip_code_whose_5_was_read_as_a_dollar_sign():
    text = ("effective from Thursday, March 19, 2026, the equity shares shall be listed. Scrip Code $44731 ISIN No. "
            "INE313L01016 Market Lot 1 Issue Price for the current Public Issue Rs. 122/- per share")
    row = bse_notices.parse_listing({"notice": "20260318-26", "subject": "Listing of Equity Shares of RAJPUTANA STAINLESS LIMITED",
                           "content": text, "from_image": True})
    assert row["scrip_code"] == "544731"
