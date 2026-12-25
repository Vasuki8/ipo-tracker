"""Rows here are invented, in the layout of SEBI's tables."""
import io

import pytest
from openpyxl import Workbook

from pipeline import sebi_handbook as h

# total, public, rights, listed companies, IPOs: a number of issues and an amount for each
GOOD = "1993-94 10 1,000 7 900 3 100 6 400 4 600 2 50 8 950"


def test_a_row_counts_only_if_its_columns_add_up():
    assert h.yearly(GOOD) == {1993: {"n": 4, "raised": 600}}
    assert h.yearly(GOOD.replace(" 6 400 ", " 5 400 ")) == {}
    assert h.yearly(GOOD.replace(" 6 400 ", " 6 410 ")) == {}
    assert h.yearly("1993-94 4 600") == {}


def test_amounts_may_be_out_by_rounding():
    assert h.yearly(GOOD.replace("1,000", "1,001"))[1993]["raised"] == 600


def test_months_run_from_april_to_march():
    row = "3 30 2 20 1 10 1 10 2 20"
    names = [f"{m}-{11 if i > 2 else 12}" for i, m in enumerate(h._MONTHS)]
    text = "\n".join(f"{n} {row}" for n in names) + f"\nApr-12 {row}\nMar-11 {row}"
    assert h.from_months(text, 2011) == {"n": 24, "raised": 240}
    with pytest.raises(ValueError, match="Mar-12"):
        h.from_months(text.replace("Mar-12", "Mar-13"), 2011)


def test_sme_table_is_read_from_its_heading_on():
    text = "2012-13 9 99\nIssues Listed on SME Platform\n2012-13 5 50\n2013-14 6 60\n2012-13 1 2 3"
    assert h.sme_before_2013(text) == {2012: {"n": 5, "raised": 50}, 2013: {"n": 6, "raised": 60}}


def test_sheet_takes_a_count_and_the_amount_beside_it():
    book = Workbook()
    for row in (["Year", "Mainboard", None, "SME"], ["2020-21", 3, 300.5, 2, 20], ["2020-21*", 9, 9, 9, 9], ["Note: x"]):
        book.active.append(row)
    book.save(data := io.BytesIO())
    assert h.sheet(data.getvalue(), {"mainboard": 1, "sme": 3}) == {2020: {"mainboard": {"n": 3, "raised": 300.5}, "sme": {"n": 2, "raised": 20}}}


def _years():
    c = lambda n: {"n": n, "raised": n * 10.0}  # noqa: E731
    old = {e: {y: c(10) for y in range(1993, 2014)} for e in ("2009", "2012", "2014")}
    return h.years(old, c(7), c(4), {y: {"all": c(20)} for y in range(2010, 2021)}, {y: {"sme": c(15)} for y in range(2012, 2021)},
                   {y: {"mainboard": c(5), "sme": c(6), "all": c(11)} for y in range(2011, 2026)})


def test_each_year_comes_from_the_edition_chosen_for_it():
    rows = {r["fy"]: r for r in _years()}
    assert {y: rows[y]["source"] for y in (1999, 2000, 2011, 2012, 2013, 2019, 2020)} == {
        1999: "2009", 2000: "2012", 2011: "2012", 2012: "2014", 2013: "2020", 2019: "2020", 2020: "2025"}
    assert rows[2011]["all"]["n"] == 7 and "sme" not in rows[2011]
    assert rows[2012]["mainboard"] == {"n": 6, "raised": 60} and rows[2013]["mainboard"]["n"] == 5
    assert h.problems(list(rows.values())) == []


def test_a_missing_year_or_a_wrong_sum_stops_it():
    rows = _years()
    assert h.problems(rows[:5] + rows[6:]) == ["a year is missing"]
    rows[-1]["sme"] = {"n": 7, "raised": 60}
    assert h.problems(rows) == ["2025: mainboard and SME don't add up to the total"]
