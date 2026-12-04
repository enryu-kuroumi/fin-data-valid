"""Download the same daily prices from public sources to reconcile them.

Yahoo Finance (via the yfinance package):
  - <ticker>_yahoo.csv      unadjusted prices (as traded)
  - <ticker>_yahoo_adj.csv  prices adjusted for dividends and splits
Stooq CSV export (may fail: the site can block automated downloads).

Usage:
    python fetch_data.py --ticker AAPL --start 2025-12-01 --end 2026-12-05

If a download fails, download the CSV manually from the website and put it in data/raw/.
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd


def _download_yahoo(ticker: str, start: str, end: str) -> pd.DataFrame:
    import yfinance as yf

    df = yf.download(ticker, start=start, end=end, auto_adjust=False, progress=False)
    if df.empty:
        raise RuntimeError("Yahoo Finance returned no data")
    if isinstance(df.columns, pd.MultiIndex):  # newer yfinance versions
        df.columns = df.columns.get_level_values(0)
    return df.reset_index()


def to_unadjusted(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    df = raw[["Date", "Open", "High", "Low", "Close", "Volume"]].copy()
    df.insert(1, "Ticker", ticker.upper())
    return df


def to_adjusted(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Scale open/high/low/close by Adj Close / Close, so the whole row stays consistent."""
    df = raw[["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]].copy()
    factor = df["Adj Close"] / df["Close"]
    for col in ["Open", "High", "Low", "Close"]:
        df[col] = (df[col] * factor).round(4)
    df = df.drop(columns="Adj Close")
    df.insert(1, "Ticker", ticker.upper())
    return df


def fetch_stooq(ticker: str, start: str, end: str) -> pd.DataFrame:
    symbol = ticker.lower() if "." in ticker else f"{ticker.lower()}.us"
    d1, d2 = start.replace("-", ""), end.replace("-", "")
    url = f"https://stooq.com/q/d/l/?s={symbol}&d1={d1}&d2={d2}&i=d"
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as resp:
        text = resp.read().decode("utf-8")
    if not text.lower().startswith("date"):
        raise RuntimeError(f"Stooq did not return CSV data (got: {text[:80]!r})")
    df = pd.read_csv(io.StringIO(text))
    df.insert(1, "Ticker", ticker.upper())
    return df


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ticker", default="AAPL")
    p.add_argument("--start", default="2024-01-01")
    p.add_argument("--end", default="2024-12-31")
    p.add_argument("--out", default="data/raw")
    p.add_argument("--skip-stooq", action="store_true", help="Do not try to download from Stooq")
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t = args.ticker.lower()

    try:
        raw = _download_yahoo(args.ticker, args.start, args.end)
        for suffix, frame in [("yahoo", to_unadjusted(raw, args.ticker)), ("yahoo_adj", to_adjusted(raw, args.ticker))]:
            path = out / f"{t}_{suffix}.csv"
            frame.to_csv(path, index=False)
            print(f"{suffix}: {len(frame)} rows -> {path}")
    except Exception as exc:
        print(f"yahoo: download failed ({exc})")

    if not args.skip_stooq:
        try:
            df = fetch_stooq(args.ticker, args.start, args.end)
            path = out / f"{t}_stooq.csv"
            df.to_csv(path, index=False)
            print(f"stooq: {len(df)} rows -> {path}")
        except Exception as exc:
            print(f"stooq: download failed ({exc}). Download the CSV manually into {out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())