from __future__ import annotations

import pandas as pd

ISSUE_COLUMNS = ["date", "ticker", "check", "detail"]


def _issues(rows: pd.DataFrame, check: str, detail: pd.Series | str) -> pd.DataFrame:
    if rows.empty:
        return pd.DataFrame(columns=ISSUE_COLUMNS)
    out = pd.DataFrame({"date": rows["date"], "ticker": rows["ticker"], "check": check})
    out["detail"] = detail if isinstance(detail, str) else detail.loc[rows.index].astype(str)
    return out[ISSUE_COLUMNS]


def check_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    mask = df.isna().any(axis=1)
    detail = df.isna().apply(lambda r: "missing: " + ", ".join(r.index[r]), axis=1)
    return _issues(df[mask], "missing_value", detail)


def check_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    mask = df.duplicated(subset=["ticker", "date"], keep=False) & df["date"].notna()
    return _issues(df[mask], "duplicate_row", "same ticker and date appear more than once")


def check_ohlc_consistency(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["open", "high", "low", "close"])
    bad_high = d["high"] < d[["open", "close"]].max(axis=1)
    bad_low = d["low"] > d[["open", "close"]].min(axis=1)
    non_positive = (d[["open", "high", "low", "close"]] <= 0).any(axis=1)
    mask = bad_high | bad_low | non_positive
    detail = pd.Series("", index=d.index)
    detail[bad_high] += "high below open/close; "
    detail[bad_low] += "low above open/close; "
    detail[non_positive] += "non-positive price; "
    return _issues(d[mask], "ohlc_inconsistent", detail.str.strip("; "))


def check_negative_volume(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["volume"])
    return _issues(d[d["volume"] < 0], "negative_volume", d["volume"].map(lambda v: f"volume={v}"))


def check_price_jumps(df: pd.DataFrame, threshold: float = 0.20) -> pd.DataFrame:
    d = df.dropna(subset=["date", "close"]).sort_values(["ticker", "date"]).copy()
    d["prev_close"] = d.groupby("ticker")["close"].shift(1)
    d["change"] = d["close"] / d["prev_close"] - 1
    flagged = d[d["change"].abs() > threshold]
    detail = flagged.apply(
        lambda r: f"close {r['prev_close']:.2f} -> {r['close']:.2f} ({r['change']:+.1%})", axis=1
    ) if not flagged.empty else ""
    return _issues(flagged, "price_jump", detail)


def check_date_gaps(df: pd.DataFrame, max_gap_days: int = 5) -> pd.DataFrame:
    d = df.dropna(subset=["date"]).drop_duplicates(["ticker", "date"]).sort_values(["ticker", "date"]).copy()
    d["prev_date"] = d.groupby("ticker")["date"].shift(1)
    d["gap"] = (d["date"] - d["prev_date"]).dt.days
    flagged = d[d["gap"] > max_gap_days]
    detail = flagged.apply(
        lambda r: f"{int(r['gap'])} days since {r['prev_date'].date()}", axis=1
    ) if not flagged.empty else ""
    return _issues(flagged, "date_gap", detail)


def run_all_checks(df: pd.DataFrame, jump_threshold: float = 0.20) -> pd.DataFrame:
    results = [
        check_missing_values(df),
        check_duplicates(df),
        check_ohlc_consistency(df),
        check_negative_volume(df),
        check_price_jumps(df, threshold=jump_threshold),
        check_date_gaps(df),
    ]
    results = [r for r in results if not r.empty]
    if not results:
        return pd.DataFrame(columns=ISSUE_COLUMNS)
    return pd.concat(results, ignore_index=True).sort_values(["ticker", "date", "check"]).reset_index(drop=True)