from __future__ import annotations

import pandas as pd


def reconcile(
    a: pd.DataFrame,
    b: pd.DataFrame,
    tolerance: float = 0.005,
    name_a: str = "source_a",
    name_b: str = "source_b",
) -> pd.DataFrame:
    keys = ["ticker", "date"]
    left = a.dropna(subset=["date"]).drop_duplicates(keys)[keys + ["close"]]
    right = b.dropna(subset=["date"]).drop_duplicates(keys)[keys + ["close"]]

    merged = left.merge(right, on=keys, how="outer", suffixes=("_a", "_b"), indicator=True)
    merged["abs_diff"] = (merged["close_a"] - merged["close_b"]).abs()
    merged["rel_diff"] = merged["abs_diff"] / merged["close_b"].abs()

    merged["status"] = "matched"
    merged.loc[merged["_merge"] == "left_only", "status"] = "missing_in_b"
    merged.loc[merged["_merge"] == "right_only", "status"] = "missing_in_a"
    both = merged["_merge"] == "both"
    merged.loc[both & (merged["rel_diff"] > tolerance), "status"] = "price_break"
    merged.loc[both & merged["rel_diff"].isna(), "status"] = "price_break"

    out = merged.drop(columns="_merge").rename(
        columns={"close_a": f"close_{name_a}", "close_b": f"close_{name_b}"}
    )
    return out.sort_values(keys).reset_index(drop=True)


def summarize(recon: pd.DataFrame) -> pd.DataFrame:
    return (
        recon.groupby(["ticker", "status"]).size().unstack(fill_value=0).reset_index()
    )