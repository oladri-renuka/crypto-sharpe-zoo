# Do crypto Sharpe ratios mean anything?

264 simple crypto strategies (momentum, reversal, volume, volatility,
time-series momentum, hourly reversal) on every Binance USDT coin,
delisted ones included, 2019 to 2026. Each is tested with the usual
t-test, with the Sharpe ratio corrections of López de Prado and
co-authors (2025, 2026), with a bootstrap, and with corrections for the
number of strategies tried. The zoo, the tests and the predictions were
committed before any data was loaded.

Full write-up: [REPORT.md](REPORT.md).

## Results

All coins, 2,815 days, N = 264 strategies:
- Naive t > 1.96: 122 gross, 45 after a 10 bp cost.
- Heavy tails and autocorrelation (López de Prado, Lipton, Zoonekynd
  2025): 123 gross, 49 net. Almost no change.
- GARCH formula (López de Prado, Porcu, Zoonekynd, Engle 2026): does not
  apply to 144 of 264 strategies (infinite fourth moment).
- After costs and multiple testing: 31 pass Benjamini-Hochberg, 10 pass
  Holm, 12 pass Romano-Wolf. Two ideas remain: buy low-volume coins,
  buy low-volatility coins (net SR 1.2 to 2.0 a year).
- Hourly reversal has t up to 86 gross and loses money after costs;
  most of it is bid-ask bounce.
- On 500 null zoos built from the real returns, Holm makes at least one
  false discovery 22% of the time (2.5% intended).

Survivors only (476 coins listed today):
- 105 naive passes gross (Z = -17), 33 net (Z = -12).
- Low-volatility premium halves (SR 1.10 to 0.55 a year); low-volume
  premium grows (0.88 to 1.02).

## Limitation

- The full texts of the 2026 papers were not read (SSRN blocks
  automated access). Formula (22) comes from the authors' public code;
  the López de Prado and Fabozzi (2026) search-adjusted FDR estimator is
  not reproduced.

## Layout

| Path | What |
| :-- | :-- |
| `REPORT.md` | Paper-style write-up |
| `docs/00-literature_review.md` | Papers used, how each was read (code, abstract), what is new |
| `docs/01-preregistration.md` | Zoo, tests, headline numbers and predictions, committed before any price data; changes C1 to C3 logged |
| `docs/02-data.md` | Source, cleaning counts, universes, limits |
| `docs/03-results.md` | Every test in every run, predictions, and the diagnostics added after the results (D1 to D3) |
| `src/sharpe_zoo/binance.py` | Download every USDT pair, delisted included, daily and hourly |
| `src/sharpe_zoo/panel.py` | Cleaning rules, coin segments, eligibility, survivor universes |
| `src/sharpe_zoo/zoo.py` | The 264 strategies and the portfolio engine |
| `src/sharpe_zoo/sharpe.py` | Naive t, 2025 variance, GARCH formula (22), stationary bootstrap, DSR, oFDR |
| `src/sharpe_zoo/multitest.py` | BH, BY, Holm, Reality Check, SPA, Romano-Wolf |
| `scripts/` | One script per step: download, run_zoo, analyze, plot; diagnostics null_zoo, diag_skip, diag_dsr, diag_breakeven, diag_drift (not pre-registered) |
| `results/` | Every number in the report: `summary.csv`, `tests_*.csv`, `null_zoo*.csv`, figures |
| `tests/` | 33 known-answer tests, including the 2025 paper's own numbers |

## How to run

With Python 3.13:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
./run_all.sh
```

The first run downloads about 700 MB from Binance (about 45 minutes).
Or with Docker (Python 3.13.9, same versions as `requirements.txt`):

```bash
docker build -t sharpe-zoo:v1 .
```

```bash
docker run --rm -v "$PWD/results:/app/results" sharpe-zoo:v1
```
