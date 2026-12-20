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


def test_ex_date_reads_every_nse_format():
    got = nse_pr._parse_ex_date(pd.Series(["15/10/2025", "2025-10-15", "15-10-2025", ""]))
    assert got.iloc[0] == got.iloc[1] == got.iloc[2] == pd.Timestamp("2025-10-15")
    assert pd.isna(got.iloc[3])


def test_empty_bc_file():
    assert nse_pr._read_bc(b"").empty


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


def test_bse_split_joined_rows():
    from pipeline import bse_bhavcopy
    text = ("SC_CODE,SC_NAME,SC_GROUP,SC_TYPE,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,NO_TRADES,NO_OF_SHRS,NET_TURNOV,TDCLOINDI\n"
            "531358,CHOICE INT. ,X ,Q,152.50,156.80,150.55,153.05,155.00,152.45,77,16197,2504395.00,"
            "531359,SHRIRAM ASSE,XT,Q,98.20,105.00,98.20,104.40,101.85,102.70,15,188,19638.00,\n")
    lines = bse_bhavcopy._split_joined_rows(text).splitlines()
    assert len(lines) == 3
    assert lines[1].startswith("531358,") and lines[2].startswith("531359,")


def test_confirm_on_bse_uses_latest_isins_for_old_files():
    # Old BSE files have no ISIN. Dhanvarsha (2022) already traded on BSE as 540268, so
    # its NSE listing is a direct listing; USK was new on both exchanges the same day.
    day = pd.Timestamp("2022-05-10")
    rows = []
    for d in pd.bdate_range("2022-03-01", "2022-05-11"):
        rows.append({"date": d, "symbol": "540268", "name": "DHANVARSHA", "isin": pd.NA, "close": 88.0,
                     "prev_close": 88.0})
    rows += [{"date": day, "symbol": "543861", "name": "USK", "isin": pd.NA, "close": 33.39, "prev_close": 0.0}]
    bse = pd.DataFrame(rows)
    nse = pd.DataFrame({"symbol": ["DHANVARSHA", "USK"], "isin": ["INE615R01029", "INE0NIZ01013"],
                        "listing_date": [day, day], "listing_close": [89.9, 31.5]})
    isin_map = pd.Series({"540268": "INE615R01029"})
    got = listings.confirm_on_bse(nse, bse, isin_map).tolist()
    assert got == ["already traded on BSE", "new on BSE same day (name match)"]
