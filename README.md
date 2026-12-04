# Financial Data Validation & Reconciliation

A small Python project that checks the quality of daily stock price data (OHLCV) and
reconciles the same data coming from two different sources, the way an operations team
compares positions or prices between two systems.

It is a learning project built to practice data quality, data mapping and reconciliation.

## What it does

1. **Loads and maps data.** Each provider names columns differently (`Date` / `datetime`,
   `Ticker` / `symbol`, Polish Stooq headers). `loader.py` maps them to one standard schema:
   `date, ticker, open, high, low, close, volume`.
2. **Runs data quality checks** (`checks.py`):

   | Check | What it flags |
   |---|---|
   | `missing_value` | empty or unparseable fields |
   | `duplicate_row` | the same ticker and date more than once |
   | `ohlc_inconsistent` | high below open/close, low above open/close, prices ≤ 0 |
   | `negative_volume` | volume below zero |
   | `price_jump` | day-to-day close move above a threshold (default 20%), for review |
   | `date_gap` | more than 5 calendar days between trading days |

3. **Reconciles two sources** (`reconcile.py`). Every ticker and date gets one status:

   | Status | Meaning |
   |---|---|
   | `matched` | both sources agree within the tolerance (default 0.5%) |
   | `price_break` | both have the row but the close prices differ, or one close is empty |
   | `missing_in_a` / `missing_in_b` | the row exists in only one source |

4. **Writes a report** in `reports/`: issue lists per source, the full reconciliation table,
   a summary per ticker and a readable `report.md` with the breaks to investigate.

## Quick start (no internet needed)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

pytest -q                            # 12 tests
python make_sample_data.py           # synthetic data with deliberate problems
PYTHONPATH=src python -m recon.cli --a data/sample/source_a.csv --b data/sample/source_b.csv
```

On Windows PowerShell use `$env:PYTHONPATH="src"` before the last command.

The sample data is generated (not real prices) and contains planted problems: a missing close,
a duplicate row, a broken high, negative volume, a 35% jump, a gap of missing days, a 2% price
break and a row missing in one source. The report should find all of them.

## Run on real market data

```bash
python fetch_data.py --ticker AAPL --start 2024-01-01 --end 2024-12-31
PYTHONPATH=src python -m recon.cli \
    --a data/raw/aapl_yahoo.csv --b data/raw/aapl_stooq.csv \
    --name-a yahoo --name-b stooq --out reports/aapl
```

`fetch_data.py` downloads unadjusted prices from Yahoo Finance (via `yfinance`) and the CSV
export from Stooq. Providers change their access rules from time to time; if a download fails,
download the CSV manually from the website into `data/raw/`.

When you compare real sources, breaks are often not errors but differences in methodology,
for example adjusted vs unadjusted prices (splits, dividends), rounding, or a holiday present in
one calendar and not the other. Finding the reason for each break is the actual reconciliation work.

## Findings on real data

### Investigation: adjusted vs unadjusted prices

Reconciling Yahoo **adjusted** prices against Nasdaq **as-traded** prices (tolerance 0.1%) gave 169 price breaks and 82 matches out of 251 days.

The difference was not random: it stayed constant and then dropped in four steps.

| From date | Difference | Step | Apple ex-dividend date (Nasdaq) | Dividend |
|---|---|---|---|---|
| 2025-12-04 | 0.347% | | | |
| 2026-02-09 | 0.254% | -0.093% | 2026-02-09 | $0.26 |
| 2026-05-11 | 0.162% | -0.092% | 2026-05-11 | $0.27 |
| 2026-08-10 | 0.076% | -0.086% | 2026-08-10 | $0.27 |
| 2026-11-12 | 0.000% | -0.076% | 2026-11-12 | $0.27 |

Every step date matches an ex-dividend date from Nasdaq's dividend history. Adjusted prices are scaled down for every dividend paid later, so older dates differ more, and the difference disappears after the last dividend in the period. The step size is roughly the dividend divided by the share price before the ex-date, which is why it shrinks as the price rose during the year.

**Root cause:** a methodology difference (dividend-adjusted vs as-traded prices), not a data error.
**Lessons:** compare like with like (both sources must use the same price basis), and choose the tolerance carefully: with a 0.5% tolerance these differences would not have been detected at all.

## Project structure

```
src/recon/loader.py      column mapping and type cleaning
src/recon/checks.py      data quality checks
src/recon/reconcile.py   two-source reconciliation and summary
src/recon/cli.py         command line entry point and report
fetch_data.py            downloads real data from two sources
make_sample_data.py      synthetic data with known problems
tests/                   pytest tests for checks, mapping and reconciliation
.github/workflows/ci.yml runs tests and the sample pipeline on every push
```

## Concepts to be able to explain

- Why the same price can differ between two sources (adjustment, rounding, timing, calendars)
- What a tolerance is and why a reconciliation does not use exact equality for prices
- Why a price jump is flagged for review and not treated as an error automatically
- What an outer join is and how it finds rows missing in one source
- Why column mapping is a separate step before validation
