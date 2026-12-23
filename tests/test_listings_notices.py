"""Tests for deciding IPO status and issue price from BSE's notices. Cases follow real listings."""
import datetime as dt
import zipfile

import pandas as pd
import pytest

from pipeline import listings, notice_coverage, nse_bhavcopy, nse_pr


def _new(symbol, isin, day, base, close, *, board="Mainboard", likely=True, reasons="", review=False,
         bse="new on BSE same day"):
    return {"symbol": symbol, "isin": isin, "listing_date": pd.Timestamp(day), "issue_price": base,
            "listing_open": close, "listing_high": close, "listing_low": close, "listing_close": close,
            "listing_volume": 1_000_000, "board": board, "likely_ipo": likely, "not_ipo_reasons": reasons,
            "needs_review": review, "bse_status": bse, "listing_gain_pct": (close / base - 1) * 100}


def _notice(isin, day, price, code="543000", number="20200101-1"):
    return {"isin": isin, "issuer": isin[:7], "listing_date": pd.Timestamp(day), "issue_price": price,
            "scrip_code": code, "notice": number}


NO_NOTICES = pd.DataFrame(columns=["isin", "issuer", "listing_date", "issue_price", "scrip_code", "notice"])
NO_BSE = pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"), "symbol": [], "open": [], "high": [], "low": [],
                       "close": [], "volume": []})


def _apply(new, notices=(), bse=NO_BSE, complete=True):
    notices = pd.DataFrame(list(notices)) if notices else NO_NOTICES
    return listings.apply_notices(pd.DataFrame([new]), notices, bse, complete).iloc[0]


def test_a_notice_restores_an_ipo_dropped_for_low_volume():
    row = _apply(_new("ORTEL", "INE849L01019", "2015-03-19", 181.0, 162.25, likely=False,
                      reasons="low first-day volume"), [_notice("INE849L01019", "2015-03-19", 181.0)])
    assert row["likely_ipo"] and row["not_ipo_reasons"] == "" and row["ipo_basis"] == "BSE IPO notice"


def test_the_notice_price_replaces_nses_first_price():
    row = _apply(_new("AUBANK", "INE949L01017", "2017-07-10", 525.0, 541.2),
                 [_notice("INE949L01017", "2017-07-10", 358.0)])
    assert (row["issue_price"], row["nse_base_price"]) == (358.0, 525.0)
    assert row["listing_gain_pct"] == pytest.approx(51.17, abs=0.01)


def test_a_mainboard_listing_without_a_notice_is_a_demerger():
    lasa = _new("LASA", "INE670X01014", "2017-09-21", 196.0, 147.2)
    row = _apply(lasa)
    assert not row["likely_ipo"] and row["not_ipo_reasons"] == "no BSE IPO notice"
    # Not decided while some of the year's notices are missing.
    assert _apply(lasa, complete=False)["likely_ipo"]


@pytest.mark.parametrize("board, bse", [("Mainboard", "not found on BSE"), ("SME", "not found on BSE")])
def test_nse_only_listings_keep_the_price_file_rules(board, bse):
    row = _apply(_new("CDSL", "INE736A01011", "2017-06-30", 149.0, 261.6, board=board, bse=bse))
    assert row["likely_ipo"] and row["ipo_basis"] == "NSE price files" and row["issue_price"] == 149.0


def test_a_price_match_alone_does_not_drop_a_listing():
    row = _apply(_new("X", "INE000A01010", "2017-06-30", 149.0, 261.6, bse="new on BSE same day (price match)"))
    assert row["likely_ipo"]


def test_listing_day_comes_from_bse_when_nse_starts_later():
    bse = pd.DataFrame({"date": pd.to_datetime(["2020-10-01", "2020-10-05"]), "symbol": ["543232", "543232"],
                        "open": [1518.0, 1421.5], "high": [1550.0, 1459.0], "low": [1306.2, 1377.0],
                        "close": [1401.6, 1401.15], "volume": [13180743, 595101]})
    row = _apply(_new("CAMS", "INE596I01012", "2020-10-05", 1401.6, 1401.4, likely=False,
                      reasons="already traded on BSE", bse="already traded on BSE"),
                 [_notice("INE596I01012", "2020-10-01", 1230.0, "543232")], bse)
    assert row["likely_ipo"] and row["listing_date"] == pd.Timestamp("2020-10-01")
    assert (row["listing_open"], row["listing_close"]) == (1518.0, 1401.6)
    assert row["nse_first_trade"] == pd.Timestamp("2020-10-05")


def test_a_notice_from_months_earlier_is_not_this_listing():
    row = _apply(_new("X", "INE000A01010", "2020-10-05", 50.0, 51.0, likely=False,
                      reasons="already traded on BSE"), [_notice("INE000A01010", "2020-01-10", 30.0)])
    assert not row["likely_ipo"] and row["issue_price"] == 50.0


def test_shares_given_to_allottees_before_trading_count_in_the_gain():
    row = _apply(_new("VASWANI", "INE590L01019", "2011-10-24", 44.3, 17.8, likely=False,
                      reasons="listed on NSE earlier (NSE master list)"),
                 [_notice("INE590L01019", "2011-10-24", 49.0)])
    assert row["listing_gain_pct"] == pytest.approx((17.8 * 1.25 / 49 - 1) * 100)


def _old_price_file(path, rows, isin=True):
    cols = "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES"
    text = cols + (",ISIN" if isin else "") + "\n"
    for symbol, code in rows:
        text += f"{symbol},EQ,1,1,1,1,1,1,1,1,X,1" + (f",{code}" if isin else "") + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("bhav.csv", text)


def test_first_seen_reads_files_with_and_without_isin(tmp_path, monkeypatch):
    monkeypatch.setattr(nse_bhavcopy, "RAW_DIR", tmp_path)
    _old_price_file(nse_bhavcopy.path_for(dt.date(2010, 1, 4)), [("OLD", ""), ("GONE", "")], isin=False)
    _old_price_file(nse_bhavcopy.path_for(dt.date(2011, 6, 22)), [("OLD", "INE111A01010")])
    # A symbol that stopped before ISINs began may be reused by another company years later.
    _old_price_file(nse_bhavcopy.path_for(dt.date(2015, 3, 2)), [("OLD", "INE111A01028"), ("GONE", "INE222B01012")])
    for _ in range(2):  # the second call reads the cache
        seen = nse_bhavcopy.first_seen()
        assert seen["INE111A"] == pd.Timestamp("2010-01-04")
        assert seen["INE222B"] == pd.Timestamp("2015-03-02")


def test_sme_prices_come_from_the_daily_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(nse_pr, "RAW_DIR", tmp_path)
    path = nse_pr.path_for(dt.date(2012, 9, 18))
    path.parent.mkdir(parents=True)
    head = ("MKT,SERIES,SYMBOL,SECURITY,PREV_CL_PR,OPEN_PRICE,HIGH_PRICE,LOW_PRICE,CLOSE_PRICE,NET_TRDVAL,NET_TRDQTY,"
            "IND_SEC,CORP_IND,TRADES,HI_52_WK,LO_52_WK\n")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("Pd180912.csv", head + "N,EQ,SBIN,STATE BANK,1,1,1,1,1,1,1,N, ,1,1,1\n"
                    "C,SM,THEJO,THEJO ENGINEERING LIMITED,       402.00,       403.00,       403.00,       403.00,"
                    "       403.00,                   846300.00,2100,N, ,7,       403.00,       403.00\n")
    got = nse_pr.load_sme_prices(dt.date(2012, 9, 1), dt.date(2012, 9, 30))
    assert got[["symbol", "prev_close", "close", "volume"]].values.tolist() == [["THEJO", 402.0, 403.0, 2100]]


def test_anchor_notices_match_by_near_spelling_and_nse_list():
    from pipeline import notice_coverage
    from pipeline.bse_notices import name_key
    anchors = pd.DataFrame({"company": ["Loveable Lingerie Limited", "GNA Axles Limited", "BSE Limited", "Never Listed Ltd"]})
    anchors["key"] = anchors["company"].map(name_key)
    notices = pd.DataFrame({"company": ["Lovable Lingerie Limited", "G N A Axles Limited"], "isin": ["INE597L01014", "INE934S01014"]})
    notices["key"] = notices["company"].map(name_key)
    nse = pd.DataFrame({"name": ["BSE Limited"], "isin": ["INE118H01025"]})
    got = notice_coverage.match_anchors(anchors, notices, nse)
    assert got.fillna("").tolist() == ["INE597L01014", "INE934S01014", "INE118H01025", ""]


def test_a_bse_listings_board_comes_from_the_group_it_traded_in():
    listed = pd.DataFrame({"scrip_code": ["544740", "544937", "545072", "545099"], "group": [None, "A", "M", None]})
    new_bse = pd.DataFrame({"symbol": ["544740", "544937"], "series": ["MT", "A"]})
    # Unread group but traded as SME (Tipco Engineering); mainboard (NSE); notice only; neither source.
    assert list(notice_coverage.bse_boards(listed, new_bse)) == ["SME", "Mainboard", "SME", "Unknown"]


def test_a_big_first_day_fall_is_flagged_unless_confirmed():
    rows = [_new("ARUNAYA", "INE0TTG01017", "2025-05-07", 58.0, 31.6, board="SME"),  # confirmed by hand
            _new("OTHER", "INE0ZZZ01010", "2025-05-07", 58.0, 31.6, board="SME")]
    new = listings.classify(pd.DataFrame(rows).assign(name="", issue_price_is_whole_rupee=True))
    assert new["likely_ipo"].all() and new["needs_review"].tolist() == [False, True]
