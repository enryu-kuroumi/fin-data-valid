"""Create a small synthetic dataset with known, deliberate problems.

It lets anyone run the project and the tests without internet access.
The prices are generated, not real market data.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def make(out: str = "data/sample", seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-02", periods=60)
    rows = []
    for ticker, start in [("AAA", 100.0), ("BBB", 50.0)]:
        close = start * np.cumprod(1 + rng.normal(0, 0.01, len(dates)))
        open_ = close * (1 + rng.normal(0, 0.003, len(dates)))
        high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, len(dates)))
        low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, len(dates)))
        volume = rng.integers(100_000, 1_000_000, len(dates))
        for i, d in enumerate(dates):
            rows.append([d.date(), ticker, open_[i], high[i], low[i], close[i], volume[i]])

    cols = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
    a = pd.DataFrame(rows, columns=cols).round({"Open": 2, "High": 2, "Low": 2, "Close": 2})
    b = a.copy()

    # --- Deliberate problems in source A ---
    a.loc[5, "Close"] = np.nan                                  # missing value
    a = pd.concat([a, a.iloc[[10]]], ignore_index=True)         # duplicate row
    a.loc[15, "High"] = a.loc[15, "Low"] - 1                    # high below low/close
    a.loc[20, "Volume"] = -500                                  # negative volume
    a.loc[25, "Close"] = round(a.loc[25, "Close"] * 1.35, 2)    # 35% jump (and a break vs B)
    a.loc[25, "High"] = max(a.loc[25, "High"], a.loc[25, "Close"])
    a = a.drop(index=[30, 31, 32, 33, 34, 35, 36, 37])          # gap in dates (also missing in A)

    # --- Differences in source B ---
    b.loc[40, "Close"] = round(b.loc[40, "Close"] * 1.02, 2)    # 2% price break
    b.loc[40, "High"] = max(b.loc[40, "High"], b.loc[40, "Close"])
    b.loc[70, "Close"] = round(b.loc[70, "Close"] + 0.01, 2)    # tiny diff, within tolerance
    b.loc[70, "High"] = max(b.loc[70, "High"], b.loc[70, "Close"])
    b = b.drop(index=[90])                                       # missing in B

    path = Path(out)
    path.mkdir(parents=True, exist_ok=True)
    a.to_csv(path / "source_a.csv", index=False)
    # Source B uses different column names, to practice data mapping
    b.rename(columns={"Date": "datetime", "Ticker": "symbol"}).to_csv(path / "source_b.csv", index=False)
    print(f"Sample data written to {path.resolve()}")


if __name__ == "__main__":
    make()
