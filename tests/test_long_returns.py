"""Paths of an IPO share's value: splits, moved record dates, demergers and insolvencies."""
import pandas as pd

from pipeline.long_returns import adjusted_path, buying_later, value_on


def _prices(closes, start="2024-01-01"):
    dates = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({"date": dates, "symbol": "ACME", "open": closes, "close": closes})


def _actions(*rows):
    return pd.DataFrame([("ACME", pd.Timestamp(d), f) for d, f in rows], columns=["symbol", "ex_date", "factor"])


def test_split_leaves_the_value_unchanged():
    path, applied, doubts = adjusted_path(_prices([100, 100, 20, 20]), _actions(("2024-01-03", 5.0)), [])
    assert path["value"].tolist() == [100, 100, 100, 100] and doubts == []
    assert applied == [(pd.Timestamp("2024-01-03"), 5.0)]


def test_unrecorded_fall_is_reported():
    _, _, doubts = adjusted_path(_prices([100, 100, 20, 20]), _actions(), [])
    assert doubts == ["ACME 2024-01-03 100.0 -> 20"]


def test_record_date_moved_by_two_days():
    path, applied, doubts = adjusted_path(_prices([100, 100, 100, 100, 50]), _actions(("2024-01-03", 2.0)), [])
    assert path["value"].tolist() == [100] * 5 and doubts == []


def test_moved_date_with_its_own_record_counts_once():
    actions = _actions(("2024-01-03", 4.0), ("2024-01-05", 4.0))
    path, _, _ = adjusted_path(_prices([100, 100, 100, 100, 25]), actions, [])
    assert path["value"].tolist() == [100] * 5


def test_cancelled_split_is_not_applied():
    path, _, _ = adjusted_path(_prices([100] * 8), _actions(("2024-01-04", 2.0)), [])
    assert path["value"].tolist() == [100] * 8


def test_demerger_adds_back_the_fall_and_nothing_more():
    path, _, _ = adjusted_path(_prices([100, 100, 60, 66]), _actions(), [("X", "2024-01-03", "adjust", "Demerger")])
    assert path["value"].round(6).tolist() == [100, 100, 100, 110]


def test_insolvency_stops_the_path_at_the_last_old_price():
    path, applied, doubts = adjusted_path(_prices([100, 2, 300]), _actions(), [("X", "2024-01-03", "ends", "Relisted")])
    assert path["value"].tolist() == [100, 2]
    assert value_on(path, pd.Timestamp("2030-01-01")) == 2


def test_consolidation():
    path, applied, doubts = adjusted_path(_prices([10, 10, 100]), _actions(), [("X", "2024-01-03", "factor", "10 to 1", 0.1)])
    assert path["value"].tolist() == [10, 10, 10] and doubts == []


def test_buying_later_uses_the_close_on_the_day_and_the_benchmark_over_the_same_days():
    days = pd.date_range("2020-01-01", "2024-12-31")
    path = pd.DataFrame({"date": days, "value": 100.0})
    path.loc[days >= "2020-01-31", "value"] = 200.0   # doubled on day 30
    path.loc[days >= "2021-01-30", "value"] = 300.0
    bench = pd.Series(range(1000, 1000 + len(days)), index=days, dtype=float)
    out = buying_later(path, bench, pd.Timestamp("2020-01-01"), days[-1])
    assert out["buy_0d_hold_1y_pct"] == 100
    assert out["buy_30d_hold_1y_pct"] == 50
    assert round(out["nifty500_30d_hold_1y_pct"], 3) == round((1396 / 1030 - 1) * 100, 3)


def test_buying_later_is_blank_when_nobody_could_buy_or_the_year_isnt_over():
    days = pd.date_range("2024-01-01", "2024-03-01")
    path = pd.DataFrame({"date": days, "value": 100.0})
    bench = pd.Series(1.0, index=pd.date_range("2024-01-01", "2025-06-01"))
    out = buying_later(path, bench, days[0], bench.index[-1])
    assert out["buy_0d_hold_1y_pct"] == 0           # stopped trading, still counted at its last price
    assert pd.isna(out["buy_90d_hold_1y_pct"])      # no longer traded by then
    assert pd.isna(out["buy_0d_hold_3y_pct"])
