import datetime as dt

import pytest

from pipeline import sebi_bulletin as b

HEAD = [
    ("Table 3: Company-Wise Capital Raised through Public and Rights Issues (Equity)\n(During the month of October 2026)",),
    ("Sl.No.", "Name of the Issuer/Company", "Date of Listing", "Type of Issue", "Number of Shares issued", "Face Value (₹)",
     "Premium Value (₹)", "Issue Price (₹)", "Amount raised (₹ crore)", None, None, "Oversubscribed (no. of times)",
     "Allocation in Net offer to public & Others (No. of shares)", None, None, None, "Net Offer to Public (No. of shares)"),
    (None,) * 8 + ("Fresh", "OFS", "Total", None, "QIB", "NII", "RII", "Reservation", None),
]
JIO = (50, "Jio Platforms Limited", dt.datetime(2026, 10, 28), "IPO", 270000000, 10, 1109, 1119, 30187.65, 0, 30187.65, 22.2069,
       121481893, 36444569, 85037327, 27036211, 242963789)
ACE = (8, " AceVector  Limited ", "05/10/2026", "IPO", 131250000, 1, 31, 32, 287, 133, 420, 5.74, 98437500, 19687500, 13125000, 0, 131250000)
RIGHTS = (52, "Century Extrusions Ltd.", dt.datetime(2026, 10, 29), "Rights", 30000000, 1, 14, 15, 45, 0, 45, 1.08, 0, 0, 0, 0, 0)
NOTE = ("Source: BSE and NSE",) + (None,) * 16


def row(**change):
    r = b.read_table(HEAD + [JIO])[0]
    return {**r, **change}


def test_reads_the_table_by_its_headings():
    rows = b.read_table(HEAD + [JIO, ACE, RIGHTS, NOTE])
    assert [r["name"] for r in rows] == ["Jio Platforms Limited", "AceVector Limited", "Century Extrusions Ltd."]
    assert rows[1]["listed"] == "2026-10-05"  # some editions write the date as text, day first
    assert (rows[0]["issue"], rows[0]["fresh"], rows[0]["ofs"], rows[0]["times"], rows[0]["other"]) == (1119, 30187.65, 0, 22.2069, 27036211)


def test_a_moved_column_is_still_read_and_a_missing_one_stops_the_build():
    swap = lambda r: r[:11] + (None,) + r[11:] if len(r) > 11 else r
    assert b.read_table([swap(r) for r in HEAD] + [swap(JIO)])[0] == b.read_table(HEAD + [JIO])[0]
    broken = [HEAD[0], tuple("?" if c == "Premium Value (₹)" else c for c in HEAD[1]), HEAD[2]]
    with pytest.raises(ValueError, match="premium"):
        b.read_table(broken + [JIO])


def test_other_sheets_are_skipped():
    assert b.read_table([("Table 4: Offers closed",), ("Sl.No", "Target Company")]) is None


@pytest.mark.parametrize("title, month", [
    ("... (Equity) (During the month of October 2024)", "2024-10"), ("... (During November 2026)", "2026-11"), ("Something else", None)])
def test_month_from_the_title(title, month):
    assert b.title_month([(title, None)]) == month


def test_month_from_the_address():
    assert b.edition_month("sebi-bulletin-march2026_100626") == (2026, 3)
    assert b.edition_month("sebi-bulletin-jun-2026_102586") == (2026, 6)
    assert b.month_before(2025, 1) == "2024-12"


def test_boards():
    assert b.board("IPO") == ("Mainboard", None)
    assert b.board("NSE SME IPO") == ("SME", "NSE")
    assert b.board("BSE SME") == ("SME", "BSE")
    assert b.board("Rights") is None and b.board("FPO") is None
    with pytest.raises(ValueError):
        b.board("Preferential")


def test_a_good_row_has_no_problems():
    assert b.problems(row(), "2026-10") == []


def test_problems_are_named():
    text = " ".join(b.problems(row(premium=1100, fresh=100, times=0, listed="2026-09-28"), "2026-10"))
    for word in ("in the edition for 2026-10", "is not the issue price", "is not the total", "times subscribed"):
        assert word in text


def test_figures_that_contradict_the_row_are_blanked():
    assert b.distrust(row())["qib"] == 121481893
    assert b.distrust(row(rii=9e9))["qib"] is None            # bids received typed in place of shares
    assert b.distrust(row(qib=0, nii=0, rii=0, other=0))["rii"] is None
    assert b.distrust(row(shares=1000))["shares"] is None
    assert b.distrust(row(times=0))["times"] is None


def test_anchor_shares_are_added_back_only_where_the_edition_leaves_them_out():
    shares = 100_000_000
    r = row(total=1000.0, fresh=1000.0, issue=100.0, shares=shares, qib=20e6, nii=15e6, rii=35e6, other=0.0)
    assert b.without_anchors([r, r, row()]) and not b.without_anchors([row(), row(), r])
    fixed = b.distrust(r, no_anchors=True)
    assert fixed["qib"] == 50e6 and fixed["anchors_added"]
    assert b.distrust(r, no_anchors=False)["qib"] is None
    # The gap is more than anchors may take, so it isn't only them
    assert b.distrust({**r, "qib": 5e6, "nii": 25e6}, no_anchors=True)["qib"] is None


def test_an_ipo_in_two_editions_keeps_the_later():
    old, new = row(month="2026-09", times=1), row(month="2026-10", times=2)
    merged, notes = b.merge([new, old])
    assert [r["times"] for r in merged] == [2] and len(notes) == 1


KNOWN = {"names": {}, "hide": {}}


def test_site_records():
    extra = {"board": "Mainboard", "platform": None, "month": "2026-10", "edition": "https://example.test"}
    jio = {**row(), **extra}
    out = b.site_records([jio], KNOWN)[0]
    assert out["slug"] == "jio-platforms" and out["name"] == "Jio Platforms" and out["issue"] == 1119 and "platform" not in out
    hidden = b.site_records([jio], {"names": {}, "hide": {"jio-platforms": {"listed": "why"}}})[0]
    assert (hidden["listed"], hidden["listedDoubt"]) == ("2026-10-01", True)
    with pytest.raises(SystemExit, match="aren't in the data"):
        b.site_records([jio], {"names": {"Nobody": "X"}, "hide": {}})
    twice = b.site_records([jio, {**jio, "listed": "2027-01-04", "issue": 5.0}], KNOWN)
    assert [d["slug"] for d in twice] == ["jio-platforms-2026", "jio-platforms-2027"]


def test_editions_on_the_list_page():
    page = ("<tr role='row'><td>Dec 23, 2026</td><td><a href=\"https://www.sebi.gov.in/reports-and-statistics/publications/dec-2026/"
            "sebi-bulletin-december-2026_106440.html\">x</a> <a href='https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/A B_p.xlsx'>"
            "</a></td></tr>")
    assert b.editions(page) == [{
        "slug": "sebi-bulletin-december-2026_106440", "published": "2026-12-23",
        "url": "https://www.sebi.gov.in/reports-and-statistics/publications/dec-2026/sebi-bulletin-december-2026_106440.html",
        "excel": "https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/A%20B_p.xlsx"}]


def test_months_a_build_would_drop():
    assert b.lost(["2024-10", "2024-11"], ["2024-11", "2024-12"]) == ["2024-10"]
    assert b.lost(["2024-10"], ["2024-10", "2024-11"]) == []


def test_news_of_a_new_or_late_edition():
    def edition(name, day):
        return {"slug": f"sebi-bulletin-{name}_1", "published": day, "url": "https://x/" + name}
    old, new = edition("december-2026", "2026-12-23"), edition("january-2027", "2027-01-25")
    assert b.news([old], [old], dt.date(2027, 1, 4)) == "Nothing new: the site has every edition up to 2026-12."
    assert b.news([old, new], [old], dt.date(2027, 2, 4)) == "New: sebi-bulletin-january-2027_1, published 2027-01-25, https://x/january-2027"
    assert b.news([old], [old], dt.date(2027, 2, 4)) == "Late: SEBI hasn't published the edition for 2027-01. The newest is 2026-12."
