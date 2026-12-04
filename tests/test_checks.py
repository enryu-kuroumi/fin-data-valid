import pandas as pd

from recon.checks import (
    check_date_gaps,
    check_duplicates,
    check_missing_values,
    check_negative_volume,
    check_ohlc_consistency,
    check_price_jumps,
    run_all_checks,
)
from recon.loader import normalize


def make_df(rows):
    return normalize(
        pd.DataFrame(rows, columns=["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"])
    )


GOOD = [
    ["2024-01-02", "AAA", 10, 11, 9, 10.5, 1000],
    ["2024-01-03", "AAA", 10.5, 11, 10, 10.8, 1200],
    ["2024-01-04", "AAA", 10.8, 11.2, 10.6, 11.0, 900],
]


def test_clean_data_has_no_issues():
    assert run_all_checks(make_df(GOOD)).empty


def test_missing_value_is_flagged():
    rows = GOOD + [["2024-01-05", "AAA", 11, 11.5, 10.9, None, 800]]
    issues = check_missing_values(make_df(rows))
    assert len(issues) == 1
    assert "close" in issues.iloc[0]["detail"]


def test_duplicates_are_flagged():
    issues = check_duplicates(make_df(GOOD + [GOOD[0]]))
    assert len(issues) == 2  # both copies are reported


def test_high_below_close_is_flagged():
    rows = GOOD + [["2024-01-05", "AAA", 11, 10.5, 10.4, 11.2, 800]]
    issues = check_ohlc_consistency(make_df(rows))
    assert len(issues) == 1
    assert "high" in issues.iloc[0]["detail"]


def test_negative_volume_is_flagged():
    rows = GOOD + [["2024-01-05", "AAA", 11, 11.5, 10.9, 11.1, -5]]
    assert len(check_negative_volume(make_df(rows))) == 1


def test_price_jump_is_flagged():
    rows = GOOD + [["2024-01-05", "AAA", 14, 14.5, 13.9, 14.3, 800]]  # +30%
    issues = check_price_jumps(make_df(rows), threshold=0.2)
    assert len(issues) == 1


def test_small_move_is_not_a_jump():
    assert check_price_jumps(make_df(GOOD), threshold=0.2).empty


def test_date_gap_is_flagged():
    rows = GOOD + [["2024-01-20", "AAA", 11, 11.5, 10.9, 11.1, 800]]
    assert len(check_date_gaps(make_df(rows), max_gap_days=5)) == 1


def test_mapping_of_different_column_names():
    raw = pd.DataFrame(
        [["2024-01-02", "aaa", 1, 2, 0.5, 1.5, 10]],
        columns=["datetime", "symbol", "Open", "High", "Low", "Close", "Volume"],
    )
    df = normalize(raw)
    assert list(df.columns) == ["date", "ticker", "open", "high", "low", "close", "volume"]
    assert df.iloc[0]["ticker"] == "AAA"
