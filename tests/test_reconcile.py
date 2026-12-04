import pandas as pd

from recon.loader import normalize
from recon.reconcile import reconcile, summarize

COLS = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]


def df(rows):
    return normalize(pd.DataFrame(rows, columns=COLS))


A = df([
    ["2024-01-02", "AAA", 10, 11, 9, 10.00, 100],
    ["2024-01-03", "AAA", 10, 11, 9, 10.50, 100],
    ["2024-01-04", "AAA", 10, 11, 9, 10.80, 100],
    ["2024-01-05", "AAA", 10, 11, 9, 11.00, 100],
])

B = df([
    ["2024-01-02", "AAA", 10, 11, 9, 10.00, 100],   # matched
    ["2024-01-03", "AAA", 10, 11, 9, 10.51, 100],   # 0.1% diff -> within tolerance
    ["2024-01-04", "AAA", 10, 11, 9, 11.20, 100],   # ~3.7% diff -> break
    ["2024-01-08", "AAA", 10, 11, 9, 11.10, 100],   # only in B
])


def status_of(recon, date):
    return recon.loc[recon["date"] == pd.Timestamp(date), "status"].item()


def test_categories():
    recon = reconcile(A, B, tolerance=0.005)
    assert status_of(recon, "2024-01-02") == "matched"
    assert status_of(recon, "2024-01-03") == "matched"
    assert status_of(recon, "2024-01-04") == "price_break"
    assert status_of(recon, "2024-01-05") == "missing_in_b"
    assert status_of(recon, "2024-01-08") == "missing_in_a"


def test_tolerance_changes_result():
    recon = reconcile(A, B, tolerance=0.05)
    assert status_of(recon, "2024-01-04") == "matched"


def test_summary_counts_every_row():
    recon = reconcile(A, B)
    summary = summarize(recon)
    assert summary.drop(columns="ticker").to_numpy().sum() == len(recon) == 5
