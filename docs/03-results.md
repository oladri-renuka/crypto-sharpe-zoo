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
