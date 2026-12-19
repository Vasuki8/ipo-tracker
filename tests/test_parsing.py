"""Unit tests for the parsing rules the IPO list depends on."""
import pandas as pd
import pytest

from pipeline import listings, nse_pr


@pytest.mark.parametrize("purpose, factor", [
    ("FV SPLIT RS.10 TO RS.2", 5.0),
    ("FV SPLT FRM RS 5 TO RE 1", 5.0),
    ("FVSPLT FRM RS 10 TO RE 1", 10.0),
    ("FV SPLIT RS.5/- TO RS.2/-", 2.5),
    ("BONUS 1:1", 2.0),
    ("BONUS 1:2", 1.5),
    ("BONUS 3:2", 2.5),
    ("BONUS 4:1", 5.0),
    ("DIVIDEND - RS 2 PER SHARE", None),
    ("ANNUAL GENERAL MEETING", None),
])
def test_share_count_factor(purpose, factor):
    assert nse_pr.share_count_factor(purpose) == factor


def test_ex_date_reads_both_nse_formats():
    got = nse_pr._parse_ex_date(pd.Series(["15/10/2025", "2025-10-15", ""]))
    assert got.iloc[0] == got.iloc[1] == pd.Timestamp("2025-10-15")
    assert pd.isna(got.iloc[2])


def test_ex_date_rejects_unknown_format():
    with pytest.raises(ValueError):
        nse_pr._parse_ex_date(pd.Series(["15-Oct-2025"]))


def test_bc_purpose_keeps_commas():
    raw = (b"SERIES,SYMBOL,SECURITY,RECORD_DT,BC_STRT_DT,BC_END_DT,EX_DT,ND_STRT_DT,ND_END_DT,PURPOSE\n"
           b"EQ,ABC,Abc Ltd,,,,01/02/2024,,,BONUS 1:1, DIVIDEND RS 2\n")
    bc = nse_pr._read_bc(raw)
    assert bc.loc[0, "PURPOSE"] == "BONUS 1:1, DIVIDEND RS 2"


@pytest.mark.parametrize("symbol, is_rights", [("ABC-RE", True), ("ABC-RE1", True), ("ABCRE", False)])
def test_rights_entitlement_pattern(symbol, is_rights):
    assert bool(pd.Series([symbol]).str.contains(listings.RIGHTS_ENTITLEMENT).iloc[0]) == is_rights


@pytest.mark.parametrize("name, is_fund", [
    ("TATAAML-TATAGOLD", True),
    ("NIPPON INDIA ETF NIFTY BEES", True),
    ("BRAINBEES SOLUTIONS LIMITED", False),  # FirstCry, a real IPO
    ("HYUNDAI MOTOR INDIA LTD", False),
])
def test_fund_name_pattern(name, is_fund):
    assert bool(pd.Series([name]).str.contains(listings.FUND_NAME).iloc[0]) == is_fund
