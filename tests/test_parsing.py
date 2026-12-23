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
    ("BONUS - 3:1", 4.0),                   # Inventure, 2012
    ("BONUS @ 1:1", 2.0),
    ("BON1:1/FV SPL RS.10TORE.1", 20.0),
    ("BON 1:1/SPLIT RS10 TO RS5", 4.0),
    ("DIV-RS 2/FV-SPTLRS10TORS2", 5.0),
    ("SUB DIV FRM RS 10 TO RS 2", 5.0),
    ("SPLIT- 5 WRNT : 1 WRNT", None),       # a warrant, not the share
    ("SCH AGMT-BONUS NCRPS1:10", None),     # preference shares
    ("AGM/DIV-RS3/BON DEB 1:1", None),      # debentures
    ("DIV-FIN RS.13+SPL RS.7.50", None),    # special dividend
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


def test_a_split_and_a_bonus_on_one_day_both_count():
    day = pd.Timestamp("2022-09-01")
    rows = pd.DataFrame([("X", day, "FV SPLIT RS.10 TO RS.5", 2.0, 1.0), ("X", day, "BONUS 1:1", 1.0, 2.0),
                         ("X", day, "BON 1:1/SPLIT RS10TORS5", 2.0, 2.0), ("Y", day, "AGM", 1.0, 1.0)],
                        columns=["symbol", "ex_date", "purpose", "split", "bonus"])
    got = nse_pr.combine_actions(rows)
    assert got[["symbol", "factor"]].values.tolist() == [["X", 4.0]]


def _prices(closes, days):
    return pd.DataFrame({"date": days, "symbol": "X", "company": "X", "open": closes, "close": closes})


def test_a_recorded_bonus_the_price_does_not_show_is_not_applied():
    # NSE's files keep a moved ex-date next to the real one.
    days = pd.bdate_range("2022-01-03", periods=260)
    closes = [100.0 if d < pd.Timestamp("2022-06-15") else 50.0 for d in days]
    listing = pd.DataFrame({"company": ["X"], "listing_date": [days[0]], "issue_price": [100.0],
                            "held_per_share_bought": [1.0]})
    actions = pd.DataFrame({"symbol": "X", "ex_date": pd.to_datetime(["2022-06-01", "2022-06-15"]),
                            "purpose": "BONUS 1:1", "factor": 2.0})
    index = pd.DataFrame({"NIFTY50": 1.0}, index=pd.date_range("2021-12-01", "2023-01-31"))
    out, applied = listings.returns_after_listing(_prices(closes, days), listing, actions, index)
    assert applied["applied"].tolist() == [False, True]
    assert out["ret_d180_pct"].iloc[0] == 0 and out["note_d180"].iloc[0] == ""


def test_sessions_missing_finds_a_gap():
    from pipeline import nse_bhavcopy
    rows = []
    for s in range(150):
        rows += [("2024-03-01", s, 0.0, 10.0), ("2024-03-04", s, 11.0, 12.0), ("2024-03-05", s, 12.0, 13.0)]
    p = pd.DataFrame(rows, columns=["date", "symbol", "prev_close", "close"]).assign(series="EQ")
    p["date"] = pd.to_datetime(p["date"])
    assert nse_bhavcopy.sessions_missing(p) == [pd.Timestamp("2024-03-04")]


def test_archive_file_for_another_day_is_not_used(tmp_path):
    import datetime as dt
    import zipfile
    path = tmp_path / "PR.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("Pd020119.csv", "")
        zf.writestr("nupr100113/Bc100113.csv", "")
    with zipfile.ZipFile(path) as zf:
        assert nse_pr._member(zf, "Pd", dt.date(2018, 1, 2)) is None
        assert nse_pr._member(zf, "Bc", dt.date(2013, 1, 10)) == "nupr100113/Bc100113.csv"


def test_a_company_that_stopped_trading_on_bse_keeps_its_isin(tmp_path, monkeypatch):
    from pipeline import bse_bhavcopy
    monkeypatch.setattr(bse_bhavcopy, "RAW_DIR", tmp_path)
    header = "TradDt,FinInstrmTp,FinInstrmId,ISIN\n"
    for day, rows in {"20250101": "x,STK,500001,INE000A01011\nx,STK,500002,INE000B01019\n",
                      "20261221": "x,STK,500001,INE000A01029\n"}.items():  # one split, one delisted
        (tmp_path / day[:4]).mkdir()
        (tmp_path / day[:4] / f"{day}.csv").write_text(header + rows)
    assert bse_bhavcopy.isin_map().to_dict() == {"500001": "INE000A01029", "500002": "INE000B01019"}
