# Results

All numbers come from `results/` (files named in each section).
Sample: 2019-02-16 to 2026-10-31, 2,815 days and 67,559 hours, all
coins; survivors from 2019-03-30 (2,772 days). N = 264 strategies per
run. "Passes" means one-sided p < 2.5%, the same rule as t > 1.96.

## 1. Headline numbers (pre-registered definitions)

Gross returns, all coins (`results/summary.csv`):

| Number | Value |
| :-- | --: |
| N | 264 |
| X: naive t > 1.96 | 122 (46%) |
| Y: 2025 test, then Benjamini-Hochberg | 114 (43%) |
| Z for X: survivors minus all coins | 105 - 122 = **-17** |
| Z for Y | 90 - 114 = **-24** |

The pre-registered headline uses gross returns. 56 of the 122 are
hourly reversal strategies whose profit is mostly bid-ask bounce
(section 6), so the after-cost numbers below are the ones to read.

## 2. Every test, all four runs

| Test | All, gross | Survivors, gross | All, net | Survivors, net |
| :-- | --: | --: | --: | --: |
| Naive t > 1.96 | 122 | 105 | 45 | 33 |
| Naive t > 3 (Harvey, Liu, Zhu 2016) | 94 | 66 | 24 | 12 |
| 2025 test, variance at estimate (test 2) | 123 | 105 | 49 | 34 |
| 2025 test, variance at SR = 0 | 123 | 107 | 49 | 34 |
| GARCH formula (22) (test 3) | 41 | 14 | 31 | 12 |
| Bootstrap, percentile (test 4) | 123 | 103 | 48 | 31 |
| Bootstrap, SE z-test (C3) | 124 | 102 | 50 | 32 |
| Naive + BH | 109 | 83 | 31 | 12 |
| **2025 test + BH (Y)** | **114** | **90** | **31** | **14** |
| 2025 test + BH at 5% | 121 | 100 | 34 | 15 |
| 2025 test + BY | 95 | 64 | 10 | 7 |
| 2025 test + Holm | 73 | 56 | 10 | 6 |
| GARCH + BH | 37 | 7 | 26 | 7 |
| Bootstrap SE + BH | 117 | 86 | 29 | 13 |
| Bootstrap SE + Holm | 72 | 54 | 12 | 6 |
| Romano-Wolf step-down | 75 | 53 | 12 | 5 |
| Reality Check p (best beats 0) | 0.000 | 0.000 | 0.268 | 0.404 |
| Hansen SPA p | 0.000 | 0.000 | 0.000 | 0.002 |

Notes:
- GARCH counts are out of the strategies where formula (22) applies
  (D > 0): 120 of 264 (all, gross). For the other 144 it is undefined,
  not failed.
- Reality Check vs SPA after costs: White's test is not studentized,
  so the noisiest strategies (hourly reversal, net SR about -4) set its
  null distribution and it cannot reject (p = 0.27). Hansen's
  studentized SPA rejects (p < 0.001). This is the case Hansen (2005)
  built SPA for.

Per family, naive passes and Y (`results/tests_*.csv`):

| Family (strategies) | Naive, gross all / surv | Y, gross all / surv | Naive, net all / surv | Y, net all / surv |
| :-- | --: | --: | --: | --: |
| `MOM` (72) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `REV` (48) | 8 / 6 | 7 / 5 | 0 / 0 | 0 / 0 |
| `VLM` (24) | 12 / 17 | 12 / 14 | 12 / 15 | 12 / 12 |
| `VOL` (36) | 33 / 12 | 28 / 3 | 25 / 7 | 17 / 0 |
| `TSM` (24) | 13 / 14 | 11 / 13 | 8 / 11 | 2 / 2 |
| `HREV` (60) | 56 / 56 | 56 / 55 | 0 / 0 | 0 / 0 |

## 3. What each correction did

- **2025 test (skewness, kurtosis, lag-1 autocorrelation): almost
  nothing.** 123 vs 122 passes (gross), 49 vs 45 (net). Daily SRs are
  small (median |SR| 0.027 a day, median kurtosis 8.0), and the tail
  terms scale with
  SR squared: for SR = 0.05 and kurtosis 8, (kurtosis - 1) / 4 * SR^2 =
  0.004, so the variance moves by 0.4%. Lag-1 autocorrelation is near 0
  (median 0.015 for `MOM`, -0.011 for `VOL`). At SR = 0 skewness and
  kurtosis drop out of the formula entirely.
- **GARCH formula (22): fails to apply to most of the zoo.** D <= 0
  (infinite fourth moment) for 144 of 264 strategies (55%): all 60
  hourly, all 24 `TSM`, 58% of `REV`, 31% of `MOM`, 25% of `VLM`, 11% of
  `VOL`. Median fitted alpha 0.08 to 0.29, beta 0.71 to 0.89,
  innovation kurtosis 6.1 to 14.9. Where it applies, it removes few
  strategies: 46 naive passes become 41 (gross), 33 become 31 (net).
- **Bootstrap: agrees with the naive test.** 123 vs 122 (gross), 48 vs
  45 (net). Median Politis-White block 21 to 45 days for daily
  strategies, 266 hours for hourly.
- **Multiple testing does the work.** After costs: 45 naive passes, 31
  after BH, 10 after Holm or BY, 12 after Romano-Wolf. BY (any
  dependence) cuts BH's 31 to 10.

## 4. Posterior false discovery rate (2025 oFDR)

True-strategy SR = 1.0 a year (docs/01, C1). Daily grid.

| Run | Naive passers with oFDR > 5% at a 5% prior | Y with oFDR > 5% at a 5% prior |
| :-- | --: | --: |
| All, gross | 29 of 122 | 21 of 114 |
| All, net | 24 of 45 | 10 of 31 |
| Survivors, gross | 37 of 105 | 22 of 90 |
| Survivors, net | 20 of 33 | 1 of 14 |

- Storey pi0 from the test 2 p-values: 0.54 gross, so about 46% of
  strategies have a real gross edge. Net: 1.0, but this is the cap.
  61% of net SRs are negative, so more than half the one-sided p-values
  are above 0.5 by construction, and the estimate carries no
  information about the share of true strategies.

## 5. Deflated Sharpe ratio

Pre-registered (all 264 strategies, daily grid):

| Run | Best | Best SR, a year | E[max SR], K = 264 | DSR, K = 264 | K effective | DSR, K effective |
| :-- | :-- | --: | --: | --: | --: | --: |
| All, gross | `HREV_L1h_H1h_all_q5` | 21.5 | 11.9 | 1.00 | 20.2 | 1.00 |
| All, net | `VLM_L7d_H1d_all_q5` | 2.02 | 7.3 | 0.00 | 20.2 | 0.00 |
| Survivors, net | `VLM_L7d_H1d_all_q5` | 1.73 | 8.5 | 0.00 | 19.0 | 0.00 |

The DSR benchmark grows with the spread of SRs across trials, and the
hourly family (SR +21 gross, -4 net) dominates that spread. See
diagnostic D3 for the 204 daily strategies alone.

## 6. Diagnostics (not pre-registered, run after the main results)

**D1. Null zoos** (`results/null_zoo*.csv`, `scripts/null_zoo.py`). 500
zoos: each strategy's daily returns demeaned (true SR = 0 by
construction), then resampled jointly with the stationary bootstrap
(block 38 days). Keeps tails, clustering, serial and cross correlation.

| Test | Mean false discoveries per zoo | Zoos with at least 1 |
| :-- | --: | --: |
| Naive t > 1.96 | 17.3 (6.6 if exact) | 79% |
| 2025 test | 16.0 | 77% |
| Naive + BH | 7.9 | 35% |
| 2025 test + BH | 5.8 | 24% |
| Naive + Holm | 5.3 | 34% (target 2.5%) |
| 2025 test + Holm | 3.3 | 22% (target 2.5%) |

- The single-test false-positive rate per strategy: median 3.2%
  (target 2.5%); hourly reversal 29% (1-hour hold), 19% (6 hours),
  9.5% (24 hours); `VOL` 1.3% to 1.5%; `REV` 1-day 5.0%.
- Why: the hourly reversal edge shrinks over time (mean 635 bp a day in
  2019, 119 in 2024; `HREV_L1h_H1h_all_q5`). A drifting mean acts like
  long memory: the variance of 120-day sums is 58.6 times 120 days of
  variance, and daily autocorrelation is 0.54 to 0.61 at lags 1 to 5.
  Neither the naive t nor a lag-1 correction sees that.
- False discoveries come in clusters, because strategies are correlated
  (effective number of strategies 20 out of 264). When one zoo draws a
  lucky stretch for reversal, dozens of reversal variants pass at once,
  which is why Holm's family-wise rate is 22% instead of 2.5%.

**D2. Bid-ask bounce** (`results/diag_skip.csv`, `scripts/diag_skip.py`).
Reversal strategies rerun with the trade one bar after the signal (all
coins, gross). Median per family:

| Family | Profit, no skip | Profit, 1-bar skip | Naive passes, no skip / skip |
| :-- | --: | --: | --: |
| `HREV`, 1-hour hold | 11.2 bp an hour | 3.8 bp an hour | 20 / 20 |
| `HREV`, 6-hour hold | 3.3 bp an hour | 1.5 bp an hour | 20 / 16 |
| `HREV`, 24-hour hold | 0.9 bp an hour | 0.3 bp an hour | 16 / 14 |
| `REV`, 1-day hold | 13.1 bp a day | 1.9 bp a day | 8 / 3 |

- Waiting one bar removes 66% of hourly reversal profit and 86% of
  daily 1-day reversal profit. What is left still passes the naive test
  for hourly strategies, but its break-even cost is 2.2 to 2.9 bp per
  unit of turnover, a quarter of Binance's 10 bp taker fee.
- Break-even costs without skip (`results/breakeven_costs.csv`):
  median 7.0 bp for hourly reversal, 5.6 bp for 1-day reversal.

**D3. DSR on daily strategies only** (`results/diag_dsr_daily.csv`). 204
strategies, best is `VLM_L7d_H1d_all_q5` in all four runs.

| Run | Best SR, a year | E[max], K = 204 | DSR, K = 204 | K effective | E[max], K eff | DSR, K eff |
| :-- | --: | --: | --: | --: | --: | --: |
| All, gross | 2.24 | 2.04 | 0.71 | 15.4 | 1.32 | 1.00 |
| All, net | 2.02 | 2.23 | 0.29 | 15.4 | 1.43 | 0.95 |
| Survivors, net | 1.73 | 1.92 | 0.30 | 14.3 | 1.21 | 0.93 |

- With 204 trials the best daily strategy does not beat the expected
  maximum of 204 null strategies after costs (DSR 0.29). With the 15
  effectively independent strategies it comes close (0.95, cut-off
  0.975).
- E[max] uses the spread of SRs across trials, which here includes
  strategies that really lose (`REV` net -0.7 a year). That makes DSR
  stricter than a pure-null benchmark would be.

## 7. What survives

After costs, all coins, Romano-Wolf (12 strategies). Holm and BY pass
the same 10 strategies: 7 of these 12, plus 3 more `VLM` variants with
a 7-day hold. The 5 `VOL` strategies from 3.19 to 3.59 below pass
Romano-Wolf but not Holm.

| Strategy | Net SR, a year | t | Break-even cost (bp per turnover) |
| :-- | --: | --: | --: |
| `VLM_L7d_H1d_all_q5` | 2.02 | 5.62 | 102 |
| `VLM_L28d_H1d_all_q5` | 1.86 | 5.17 | 205 |
| `VLM_L7d_H1d_all_q10` | 1.83 | 5.09 | 85 |
| `VOL_L91d_H1d_top100_q10` | 1.76 | 4.84 | 218 |
| `VLM_L28d_H1d_all_q10` | 1.71 | 4.76 | 161 |
| `VOL_L91d_H7d_top100_q10` | 1.66 | 4.55 | 329 |
| `VLM_L7d_H7d_all_q5` | 1.44 | 4.00 | 115 |
| `VOL_L91d_H1d_all_q10` | 1.31 | 3.59 | 158 |
| `VOL_L91d_H28d_top100_q10` | 1.31 | 3.58 | 362 |
| `VOL_L91d_H1d_top100_q5` | 1.30 | 3.56 | 142 |
| `VOL_L91d_H1d_all_q5` | 1.27 | 3.48 | 142 |
| `VOL_L91d_H7d_all_q10` | 1.16 | 3.19 | 230 |

- Two ideas, not twelve: long low-volume coins (`VLM`, only in the
  `all` universe, never in `top100`) and long low 91-day volatility.
- On survivors only, 5 strategies survive Romano-Wolf, all `VLM`.
  Survivors remove the whole low-volatility result.
- oFDR at a 5% prior: 0.0001 to 0.034 for these 12.

## 8. Survivorship

- Survivors give fewer passes, not more: Z = -17 (naive, gross), -12
  (naive, net), -24 (Y, gross), -17 (Y, net).
- The bias goes both ways by family (mean SR a year, gross, all coins
  vs survivors):
  - `VOL` (long low volatility) 1.10 vs 0.55, naive passes 33 vs 12.
    The dead coins were volatile and fell, so the short leg earned on
    them. Without them the premium halves.
  - `VLM` (long low volume) 0.88 vs 1.02, passes 12 vs 17. Low-volume
    coins that survived are the ones that did well.
  - `MOM` -0.10 vs 0.00; `TSM` 0.69 vs 0.76; `REV` 0.03 vs -0.11;
    `HREV` 8.35 vs 6.96.

## 9. Predictions (docs/01)

| | Prediction | Result | Verdict |
| :-- | :-- | :-- | :-- |
| P1 | X / N above 5% | 122 / 264 = 46% | Holds |
| P2 | Y < X | 114 < 122 gross; 31 < 45 net | Holds, but by 8 gross |
| P3 | D <= 0 for more than half the hourly strategies | 60 of 60 | Holds |
| P4 | Survivors raise `MOM`, lower `VOL`, so Z > 0 | `MOM` -0.10 to 0.00, `VOL` 1.10 to 0.55, but Z = -17 | Fails on Z |
| P5 | No `HREV` passes BH after 10 bp | 0 of 60 | Holds |

## 10. Methods from the full 2026 papers (added after the results, docs/01 C5)

`results/paper_tests_*.csv`, `results/sfdr_*.csv`,
`scripts/paper_tests.py`.

- Formula (22) of the authors' code is equation (4.15) of López de
  Prado, Porcu, Zoonekynd, Engle (2026), term by term.
- Hill tail index (top 5% of |returns|): below 4 for all 264 strategies
  in every run (median 3.1, minimum 2.46). By this measure no strategy
  has a finite fourth moment, a stronger statement than the GARCH
  condition (144 of 264).
- Fractional Sharpe test (their Section 6). The paper's rule (one p for
  all strategies, 2p below the smallest tail index minus 0.5) gives
  p = 1.25.

| Test, net of 10 bp, all coins | Alone | BH | Holm |
| :-- | --: | --: | --: |
| Naive t | 45 | 31 | 10 |
| 2025 test | 49 | 31 | 10 |
| Newey-West (López de Prado, Porcu 2026) | 50 | 31 | 11 |
| Fractional, p = 1.25 | 49 | 33 | 11 |
| Fractional, p = 1.5 | 49 | 33 | 11 |
| Fractional, p = 1.75 | 50 | 32 | 11 |

- Same picture on survivors (35, 14, 5 for Newey-West) and gross (124,
  113, 73). Changing how the scale or the variance of the SR is
  estimated changes no count by more than 5 here.

Search-adjusted FDR of the selected strategy (López de Prado and Fabozzi
2026, Section 7). Selected = highest Newey-West z. Model set: K = 264 or
20 (effective number), prior null share 0.5, 0.75, 0.9, true SR 0.5 or
1.0 a year (24 models). Mean correlation between strategies 0.063.

| Run | Selected | z | Null probability, threshold event (eq. 44, 46) | Exact-score posterior (eq. 45, 53) | Cutoff for 10%, worst model | Strategies above it |
| :-- | :-- | --: | :-- | :-- | --: | --: |
| All, net | `VLM_L7d_H1d_all_q5` | 5.46 | 0.0006% to 0.92% | 0.001% to 1.2% | 4.04 | 6 |
| Survivors, net | `VLM_L7d_H1d_all_q5` | 4.72 | 0.002% to 2.8% | 0.01% to 39% | 4.06 | 3 |
| All, gross | `HREV_L1h_H1h_all_q10` | 37.4 | below 1e-21 | below 1e-21 | 4.04 | 68 |

- The 39% is the shared-status model (all 264 variants true or false
  together), prior null share 0.9, true SR 0.5 a year: on survivors the
  best strategy alone does not settle the question under the strictest
  model.
- Under independent statuses the cutoff for 10% is often below any z
  (the winner of a large search with a 10% or higher prior of genuine
  candidates is rarely null), as the paper notes; the shared-status
  model sets the 4.04.
- The six above 4.04 (all coins, net): `VLM_L7d_H1d_all_q5` 5.46,
  `VOL_L91d_H1d_top100_q10` 5.36, `VLM_L28d_H1d_all_q5` 5.23,
  `VLM_L7d_H1d_all_q10` 5.06, `VOL_L91d_H7d_top100_q10` 4.73,
  `VLM_L28d_H1d_all_q10` 4.63.

## 11. Real spread costs (pre-registered in docs/05, part B)

`results/spread_costs.csv`, `results/spread_summary.csv`,
`results/spread_check.csv`, `scripts/spread_costs.py`.

- Estimator check: EDGE on the last 30 daily bars vs Binance quoted
  spreads at 2026-11-30 16:48 UTC, 499 listed pairs. Rank correlation
  0.47; median EDGE 29.1 bp, median quoted 13.8 bp (ratio 1.99). EDGE
  measures the spread paid over a day, the quote is one instant, so the
  costs below are likely on the high side.
- Median EDGE spread of eligible coins: 28.7 bp. In the long leg of
  `VLM_L7d_H1d_all_q5`: median 33.5 bp, mean 39.6 bp.
- 18 coin segments had no estimate on any day and took the day's median
  (change S-C1).

The 12 Romano-Wolf strategies, all coins, cost = |trade| x (spread / 2 +
10 bp):

| Strategy | Net SR, 10 bp | Net SR, spreads | Cost a day, 10 bp | Cost a day, spreads | Newey-West z |
| :-- | --: | --: | --: | --: | --: |
| `VLM_L7d_H1d_all_q5` | 2.02 | 1.56 | 2.3 bp | 7.2 bp | 4.24 |
| `VLM_L28d_H1d_all_q5` | 1.86 | 1.65 | 1.0 bp | 3.2 bp | 4.63 |
| `VLM_L7d_H1d_all_q10` | 1.83 | 1.32 | 3.2 bp | 9.9 bp | 3.62 |
| `VOL_L91d_H1d_top100_q10` | 1.76 | 1.61 | 1.8 bp | 5.0 bp | 4.91 |
| `VLM_L28d_H1d_all_q10` | 1.71 | 1.46 | 1.4 bp | 4.6 bp | 3.93 |
| `VOL_L91d_H7d_top100_q10` | 1.66 | 1.56 | 1.0 bp | 2.9 bp | 4.45 |
| `VLM_L7d_H7d_all_q5` | 1.44 | 1.15 | 1.4 bp | 4.5 bp | 3.20 |
| `VOL_L91d_H1d_all_q10` | 1.31 | 1.13 | 1.4 bp | 4.1 bp | 3.28 |
| `VOL_L91d_H28d_top100_q10` | 1.31 | 1.24 | 0.6 bp | 1.8 bp | 3.27 |
| `VOL_L91d_H1d_top100_q5` | 1.30 | 1.13 | 1.6 bp | 4.4 bp | 3.00 |
| `VOL_L91d_H1d_all_q5` | 1.27 | 1.08 | 1.1 bp | 3.4 bp | 2.98 |
| `VOL_L91d_H7d_all_q10` | 1.16 | 1.05 | 0.8 bp | 2.4 bp | 2.99 |

- All 204 daily strategies with spread costs, Newey-West test: all coins
  34 pass alone, 22 BH, 5 Holm (`VLM_L7d_H1d_all_q5`,
  `VLM_L28d_H1d_all_q5`, `VLM_L28d_H1d_all_q10`,
  `VOL_L91d_H1d_top100_q10`, `VOL_L91d_H7d_top100_q10`); survivors 26,
  6, 3 (all `VLM`).
- 1-day reversal: best net SR with spreads -1.67 a year; none positive.

| ID | Prediction | Result | Verdict |
| :-- | :-- | :-- | :-- |
| S1 | Median spread in the `VLM` long leg above 30 bp | 33.5 bp | Holds |
| S2 | At least 6 of 12 keep SR > 0, at least 1 passes Newey-West | 12 of 12, all 12 pass | Holds |
| S3 | No 1-day `REV` with SR > 0 | best -1.67 | Holds |

## 12. Coinbase (pre-registered in docs/05, part A)

`results/coinbase_*.csv`, `scripts/coinbase_validation.py`.

- 497 USD products (98 delisted), 512,401 daily bars after dropping
  10,602 zero-volume bars, 482 coin segments, 9 stablecoins.
- 464 coins ever eligible, 81 of them delisted. First day with 20
  eligible coins: 2020-09-17 (Binance: 2019-02-15). Median 35 coins a
  day, so `top100` is the same as `all` most days.
- Same days as Binance for 2020-2026, and most coins trade on both: this
  tests the rules on another exchange's coin list and volumes, not in
  another period.

The 12, net of 10 bp, all coins:

| Strategy | SR Binance | SR Coinbase | z Coinbase | Holm (12) |
| :-- | --: | --: | --: | :-- |
| `VLM_L7d_H1d_all_q5` | 2.02 | 1.90 | 4.86 | yes |
| `VLM_L7d_H7d_all_q5` | 1.44 | 1.01 | 2.52 | yes |
| `VLM_L7d_H1d_all_q10` | 1.83 | 1.45 | 3.83 | yes |
| `VLM_L28d_H1d_all_q5` | 1.86 | 0.84 | 2.15 | no |
| `VLM_L28d_H1d_all_q10` | 1.71 | 0.83 | 1.99 | no |
| `VOL_L91d_H1d_all_q5` | 1.27 | 2.19 | 5.72 | yes |
| `VOL_L91d_H1d_all_q10` | 1.31 | 2.10 | 5.05 | yes |
| `VOL_L91d_H7d_all_q10` | 1.16 | 1.57 | 3.87 | yes |
| `VOL_L91d_H1d_top100_q5` | 1.30 | 2.11 | 5.45 | yes |
| `VOL_L91d_H1d_top100_q10` | 1.76 | 2.34 | 6.03 | yes |
| `VOL_L91d_H7d_top100_q10` | 1.66 | 1.87 | 4.52 | yes |
| `VOL_L91d_H28d_top100_q10` | 1.31 | 1.88 | 4.56 | yes |

| ID | Prediction | Result | Verdict |
| :-- | :-- | :-- | :-- |
| V1 | Selected strategy SR > 0, p < 2.5% | SR 1.90, p = 6e-7 | Holds |
| V2 | At least 8 of 12 SR > 0, at least 1 passes Holm | 12 of 12, 10 pass Holm | Holds |
| V3 | At least 5 of 7 `VOL` weaker on Coinbase | 0 of 7; all stronger | Fails |
| V4 | Mean SR lower on Coinbase | 1.67 vs 1.55 | Fails |
| V5 | Null probability after the Coinbase update below 10% for every model | at most 0.006% | Holds |

- V3 and V4 fail in the good direction: the low-volatility strategies
  are stronger on Coinbase, and there is no shrinkage on average. The
  `VLM` variants with a 28-day look-back do shrink (1.86 to 0.84).
- Not pre-registered, from the same run (`results/coinbase_tests.csv`):
  - Survivorship on Coinbase moves the same way as on Binance: `VOL`
    mean net SR 1.41 all coins vs 1.13 survivors; `VLM` 0.28 vs 0.53.
  - Short-term reversal passes on Coinbase at 10 bp (24 of 48 `REV`,
    mean net SR 1.06) but not on Binance. Coinbase's fees for most
    accounts are well above 10 bp, and section 6 showed reversal profits
    on Binance are mostly bid-ask bounce, so this is not read as a
    finding.
  - Momentum loses on Coinbase too (mean net SR -1.65).
