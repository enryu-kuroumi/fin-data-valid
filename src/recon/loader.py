"""Load daily price data from CSV into one standard format.

Standard columns: date, ticker, open, high, low, close, volume.
Different providers name columns differently, so we map them here (data mapping).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

STANDARD_COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]

COLUMN_MAP = {
    "date": "date",
    "datetime": "date",
    "data": "date",
    "ticker": "ticker",
    "symbol": "ticker",
    "open": "open",
    "otwarcie": "open",
    "high": "high",
    "najwyzszy": "high",
    "low": "low",
    "najnizszy": "low",
    "close": "close",
    "close/last": "close",  # Nasdaq export
    "zamkniecie": "close",
    "volume": "volume",
    "wolumen": "volume",
}


def normalize(df: pd.DataFrame, ticker: str | None = None) -> pd.DataFrame:
    """Rename provider columns to the standard schema and fix types."""
    renamed = {}
    for col in df.columns:
        key = str(col).strip().lower().replace(" ", "_")
        if key in COLUMN_MAP:
            renamed[col] = COLUMN_MAP[key]
    out = df.rename(columns=renamed)

    if "ticker" not in out.columns:
        if ticker is None:
            raise ValueError("No ticker column in the file: pass ticker=...")
        out["ticker"] = ticker

    missing = [c for c in STANDARD_COLUMNS if c not in out.columns]
    if missing:
        raise ValueError(f"Missing columns after mapping: {missing}")

    out = out[STANDARD_COLUMNS].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    out["ticker"] = out["ticker"].astype(str).str.upper().str.strip()
    for col in ["open", "high", "low", "close", "volume"]:
        # Some exports write prices as "$189.50" or "1,234,567"
        if not pd.api.types.is_numeric_dtype(out[col]):
            out[col] = out[col].astype(str).str.replace(r"[$,\s]", "", regex=True)
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def load_prices(path: str | Path, ticker: str | None = None) -> pd.DataFrame:
    """Read a CSV file and return it in the standard schema."""
    return normalize(pd.read_csv(path), ticker=ticker)