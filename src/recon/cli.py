"""Command line entry point.

Example:
    python -m recon.cli --a data/sample/source_a.csv --b data/sample/source_b.csv --out reports
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .checks import run_all_checks
from .loader import load_prices
from .reconcile import reconcile, summarize


def build_report(issues_a, issues_b, recon, name_a: str, name_b: str) -> str:
    lines = ["# Data Quality & Reconciliation Report", ""]
    for name, issues in [(name_a, issues_a), (name_b, issues_b)]:
        lines.append(f"## Data quality: {name}")
        if issues.empty:
            lines.append("No issues found.")
        else:
            lines.append(f"{len(issues)} issue(s):")
            lines.append("")
            for check, count in issues["check"].value_counts().items():
                lines.append(f"- {check}: {count}")
        lines.append("")

    lines.append("## Reconciliation")
    counts = recon["status"].value_counts()
    total = len(recon)
    for status in ["matched", "price_break", "missing_in_a", "missing_in_b"]:
        n = int(counts.get(status, 0))
        lines.append(f"- {status}: {n} ({n / total:.1%})" if total else f"- {status}: 0")
    breaks = recon[recon["status"] != "matched"].copy()
    if not breaks.empty:
        breaks["date"] = breaks["date"].dt.strftime("%Y-%m-%d")
        breaks["rel_diff"] = breaks["rel_diff"].map(lambda v: "" if pd.isna(v) else f"{v:.2%}")
        lines += ["", "### Breaks to investigate (first 20)", ""]
        lines.append(breaks.head(20).to_markdown(index=False) if _has_tabulate() else breaks.head(20).to_string(index=False))
    return "\n".join(lines) + "\n"


def _has_tabulate() -> bool:
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Validate and reconcile daily stock prices from two sources.")
    p.add_argument("--a", required=True, help="CSV file from the first source")
    p.add_argument("--b", required=True, help="CSV file from the second source")
    p.add_argument("--name-a", default="source_a")
    p.add_argument("--name-b", default="source_b")
    p.add_argument("--ticker", default=None, help="Ticker to use if the files have no ticker column")
    p.add_argument("--tolerance", type=float, default=0.005, help="Relative close-price tolerance (0.005 = 0.5%%)")
    p.add_argument("--jump-threshold", type=float, default=0.20, help="Flag daily moves above this (0.20 = 20%%)")
    p.add_argument("--out", default="reports", help="Output folder")
    args = p.parse_args(argv)

    a = load_prices(args.a, ticker=args.ticker)
    b = load_prices(args.b, ticker=args.ticker)

    issues_a = run_all_checks(a, jump_threshold=args.jump_threshold)
    issues_b = run_all_checks(b, jump_threshold=args.jump_threshold)
    recon = reconcile(a, b, tolerance=args.tolerance, name_a=args.name_a, name_b=args.name_b)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    issues_a.to_csv(out / f"issues_{args.name_a}.csv", index=False)
    issues_b.to_csv(out / f"issues_{args.name_b}.csv", index=False)
    recon.to_csv(out / "reconciliation.csv", index=False)
    summarize(recon).to_csv(out / "reconciliation_summary.csv", index=False)
    report = build_report(issues_a, issues_b, recon, args.name_a, args.name_b)
    (out / "report.md").write_text(report, encoding="utf-8")

    print(report)
    print(f"Files written to: {out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
