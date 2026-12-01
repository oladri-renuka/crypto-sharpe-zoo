# Do crypto Sharpe ratios mean anything?

264 simple strategies on every Binance USDT coin, dead ones included,
2019 to 2026, tested with the usual t-test and with the corrections of
López de Prado and co-authors (2025, 2026).

Renuka Oladri, 2026-11-29, validation added 2026-11-30. Plans
committed before their data (`docs/01-preregistration.md`, commit
ed6e05a, 2026-11-29 18:42 EST; `docs/05-validation.preregistered.md`, commit
a0b8592, 2026-11-30 11:42 EST).

## Summary

- **The usual test:** 122 of 264 strategies (46%) have t > 1.96 on
  gross returns. 45 still do after a 10 bp trading cost.
- **Corrections for heavy tails and autocorrelation change almost
  nothing:** 123 pass the López de Prado, Lipton, Zoonekynd (2025) test
  gross, 49 net. The GARCH formula of López de Prado, Porcu,
  Zoonekynd, Engle (2026) cannot be used for 144 of 264 strategies
  (55%), because their fourth moment is infinite.
- **Corrections for the number of strategies tried do the work:** after
  costs, 31 pass Benjamini-Hochberg, 10 pass Holm, 12 pass Romano-Wolf.
  They come from 2 ideas: buy low-volume coins, buy low-volatility
  coins.
- **The tests are too generous on these data:** on 500 simulated zoos
  where every strategy has a true Sharpe ratio of 0, the naive test
  finds 17.3 strategies on average (6.6 expected), and Holm finds at
  least one in 22% of zoos (2.5% intended).
- **Survivorship does not inflate the count here; it changes which
  strategies look good.** Survivors only: 105 instead of 122 pass
  (gross), 33 instead of 45 (net). The low-volatility result halves,
  the low-volume result grows.
- **The two surviving ideas hold up in two checks written down in
  advance.** With each coin's real estimated bid-ask spread as a cost,
  all 12 stay profitable (net SR 1.05 to 1.65 a year). On Coinbase,
  another exchange with its own coins and volumes, all 12 are positive
  and 10 pass Holm. The search-adjusted probability that the best one is
  a false discovery (López de Prado and Fabozzi 2026) is at most 1.2%
  before Coinbase and 0.006% after.

So in the format of the plan: **X = 122 of N = 264 pass
with the usual test; Y = 114 survive the pre-registered correction
(gross), 31 after costs, 12 after a dependence-aware family-wise test;
and survivorship alone changes X by Z = -17.**

## 1. Why this matters

- The Sharpe ratio (SR) is mean return over volatility. Its t-statistic
  is SR times the square root of the number of returns. That rule
  assumes returns are independent and normal.
- Crypto returns are neither. In this sample the median kurtosis of a
  daily strategy is 8.0 (3 for a normal), and the largest one-day moves
  are +452% (UNFI, 2022-06-07) and -99.97% (LUNA, 2022-05-12).
- López de Prado, Lipton, Zoonekynd (2025) give the SR's variance under
  skewness, kurtosis and autocorrelation. López de Prado, Porcu,
  Zoonekynd, Engle (2026) give it under GARCH volatility clustering and
  show the usual inference fails when the fourth moment is infinite.
- López de Prado and Fabozzi (2026) argue most published finance
  findings are false because researchers try many specifications.
  Harvey, Liu, Zhu (2016) ask for t > 3.
- These tools have been shown on hedge fund and stock returns. This
  project applies them to a full crypto strategy zoo, with dead coins,
  where every variant tried is counted.

## 2. Data

- Binance public market data (`data-api.binance.vision`), free, no key.
  748 USDT pairs: 531 listed on 2026-11-29, 217 delisted. Daily and
  hourly bars to 2026-10-31.
- After dropping 19 stablecoins, fiat and leveraged tokens: 679 coins,
  203 of them delisted (30%). 824,746 daily and 19,763,905 hourly bars.
- Token swaps were split, not treated as returns (LUNA's new token,
  listed under the old ticker, would be a x177,400 day). Four known
  redenominations were split with a source. The LUNA collapse and the
  UNFI squeeze were checked and kept.
- Sample: 2019-02-16 to 2026-10-31 (2,815 days), from the first day
  with 20 coins over $100,000 of daily volume. Median 308 coins a day.
- Details and every cleaning count: `docs/02-data.md`.

## 3. The strategy zoo

Written down before any data (`docs/01-preregistration.md`). Each
parameter choice counts as a separate strategy.

| Family | Idea | Variants |
| :-- | :-- | --: |
| `MOM` | buy past winners, sell losers; 7 to 91 days | 72 |
| `REV` | buy past losers; 1 to 5 days | 48 |
| `VLM` | buy low dollar volume; 7 or 28 days | 24 |
| `VOL` | buy low volatility; 7, 28, 91 days | 36 |
| `TSM` | each coin long if up, short if down; 7 to 56 days | 24 |
| `HREV` | buy past losers, hourly; 1 to 24 hours | 60 |

- Every family is crossed with: holding period (1, 7, 28 days or 1, 6,
  24 hours), universe (all coins, or the 100 most traded), and quantile
  (top and bottom 20% or 10%). 264 in total.
- Long-short, equal weights, $1 per leg. Longer holding periods use
  overlapping portfolios (Jegadeesh, Titman 1993), which makes returns
  autocorrelated by construction.
- Costs: 10 bp per unit traded (Binance's taker fee). Borrowing cost for
  the short leg is not included.

## 4. Tests

Per strategy, one-sided at 2.5% (same rule as t > 1.96):

1. Naive t-test.
2. López de Prado, Lipton, Zoonekynd (2025): SR variance with skewness,
   kurtosis and lag-1 autocorrelation.
3. López de Prado, Porcu, Zoonekynd, Engle (2026), formula (22): SR
   variance under GARCH(1,1).
4. Stationary bootstrap (Politis, Romano 1994), block length from
   Politis and White (2004).

Across the zoo: Benjamini-Hochberg (BH), Benjamini-Yekutieli (BY), Holm,
White's Reality Check, Hansen's SPA, Romano-Wolf step-down, deflated
Sharpe ratio, and the 2025 posterior false discovery rate.

Code checks: 33 tests, including the 2025 paper's own numbers (SR
standard error 0.329 and 0.214, PSR 0.987, MinTRL 13.029, oFDR 0.306) and
a simulation of formula (22) (variance 0.000583 vs 0.000570 simulated).

## 5. Results

![Strategies passing each test, after costs](results/fig_funnel_net.png)

| Test | All coins, gross | All coins, net | Survivors, net |
| :-- | --: | --: | --: |
| Naive t > 1.96 | 122 | 45 | 33 |
| Naive t > 3 | 94 | 24 | 12 |
| 2025 test | 123 | 49 | 34 |
| GARCH formula (22), where it applies | 41 of 120 | 31 of 120 | 12 of 82 |
| Bootstrap | 123 | 48 | 31 |
| 2025 test + BH (Y) | 114 | 31 | 14 |
| 2025 test + Holm | 73 | 10 | 6 |
| Romano-Wolf | 75 | 12 | 5 |

Full table with every test and run: `docs/03-results.md`.

### 5.1 The corrections for tails and autocorrelation barely move

- What was done: test 2 on each strategy.
- Result: 123 passes vs 122 naive (gross), 49 vs 45 (net).
- Why: a daily strategy's SR is small, median 0.027 a day. The
  kurtosis term is (kurtosis - 1) / 4 times SR squared: 0.004 for
  SR = 0.05 and kurtosis 8. Lag-1 autocorrelation is near 0 (median
  0.015 for momentum). At SR = 0, the null of the test, skewness and
  kurtosis drop out of the formula.
- How sure: this follows from the formula, not from the sample. Heavy
  tails matter for confidence intervals around a high SR, not for
  testing SR = 0 at these SR levels.

### 5.2 The GARCH formula does not apply to most of the zoo

- What was done: GARCH(1,1) with skewed-t errors on each strategy, as
  in the authors' code.
- Result: D = 1 - alpha^2 kappa - 2 alpha beta - beta^2 is at or below 0
  for 144 of 264 strategies (55%): all 60 hourly, all 24 `TSM`, 58% of
  `REV`. Their returns have no finite fourth moment, and the 2026 paper
  shows root-T inference on the SR then fails.
- Where it applies (120 strategies), it removes 5 of 46 naive passes
  gross and 2 of 33 net.
- Bad news: for most crypto strategies, the newest closed-form tool
  gives no answer, and the remaining tools (tests 1, 2, 4) assume what
  the GARCH fit rejects.

### 5.3 Testing many strategies is the main problem

- After costs, 45 strategies pass naive; 31 pass BH; 10 pass BY or
  Holm; 12 pass Romano-Wolf.
- Reality Check vs SPA: White's test cannot reject after costs (p =
  0.27), because unscaled noisy strategies set its null. Hansen's
  studentized SPA rejects (p < 0.001).
- Deflated Sharpe ratio: the best daily strategy after costs
  (low volume, 7 days, SR 2.02 a year) is below the expected best of
  204 null strategies (2.23), DSR 0.29. With 15 effectively independent
  strategies, DSR 0.95, just under the 0.975 cut-off (diagnostic,
  `docs/03-results.md` D3).
- Posterior FDR (2025): if 5% of strategies are real, 24 of the 45
  naive passers after costs have more than a 5% chance of being false.

### 5.4 Even the corrected tests let through too many false strategies

![False positives on null zoos](results/fig_null_zoo.png)

- What was done (not pre-registered): 500 zoos built from the real
  daily returns with each mean removed, so every true SR is 0, then
  resampled together in 38-day blocks.
- Result: naive 17.3 false passes per zoo (6.6 if the test were exact);
  2025 test 16.0; 2025 test + Holm 3.3, with at least one false pass in
  22% of zoos instead of 2.5%.
- Where: hourly reversal (false-positive rate 29% per strategy at a
  1-hour hold). Daily strategies: median 3.2%.
- Why: the hourly reversal edge shrinks over time (6.3% a day in 2019,
  1.2% in 2024). A drifting mean acts like long memory: the variance of
  120-day sums is 58.6 times the iid value. A lag-1 correction cannot
  see it, and correlated strategies fail together (effective number of
  strategies 20 of 264).

### 5.5 The best-looking strategies are bid-ask bounce

- Hourly reversal: gross SR 8.4 a year on average. 56 of 60 pass the
  naive test and BH, 53 pass Holm, 50 pass Romano-Wolf. After 10 bp
  costs: average SR -3.9, none pass.
- What was done (not pre-registered): the same strategies, trading one
  bar after the signal. Binance closes are last trades, which jump
  between bid and ask; waiting one bar removes that bounce.
- Result: hourly profit falls from 11.2 to 3.8 bp an hour (-66%); 1-day
  reversal from 13.1 to 1.9 bp a day (-86%), and its naive passes from 8
  to 3. What remains breaks even at 2 to 3 bp of cost.
- So the zoo's highest t-statistics (up to 85.8, hourly reversal over
  1 hour) measure the bid-ask spread, not a tradable edge.

### 5.6 Survivorship moves results in both directions

![Sharpe ratio by family](results/fig_sr_by_family.png)

- Survivors only (476 coins listed today): 105 naive passes instead of
  122 gross (Z = -17), 33 instead of 45 net (Z = -12).
- Low volatility: mean SR 1.10 a year with dead coins, 0.55 without;
  naive passes 33 vs 12; after costs and BH 17 vs 0. Dead coins were
  volatile and fell, and the short leg earned on them.
- Low volume: SR 0.88 with dead coins, 1.02 without; passes 12 vs 17.
  Small coins that survived are the ones that did well.
- Momentum: -0.10 vs 0.00. No momentum strategy passes in either
  sample, in line with the factor_mirage project (weekly momentum near
  zero on all Binance coins).

### 5.7 What survives

- After costs, all coins, Romano-Wolf: 12 strategies, 2 ideas.
  - Buy low-volume coins, sell high-volume (`VLM`, all-coins universe
    only): net SR 1.44 to 2.02 a year, t 4.0 to 5.6.
  - Buy low 91-day volatility, sell high (`VOL`): net SR 1.16 to 1.76,
    t 3.2 to 4.8.
- Break-even cost: 85 to 362 bp per unit traded, 8 to 36 times the
  assumed fee.
- How sure: the low-volume result holds on survivors (5 pass
  Romano-Wolf) and matches Liu, Tsyvinski, Wu (2022). It lives in small
  coins (never in the top 100), where spreads and borrowing are costly
  and were not measured. The low-volatility result needs dead coins; it
  is gone on survivors.

### 5.8 The methods in the full 2026 papers give the same counts

Added after the results, once the full texts were available
(`docs/03-results.md` section 10).

- Every strategy's tail index is below 4 (median 3.1), so by this
  measure none has a finite fourth moment.
- The Newey-West Sharpe test of López de Prado and Porcu (2026) and the
  fractional Sharpe ratio of their GARCH paper (p = 1.25 by the paper's
  own rule) pass 49 to 50 strategies after costs, 31 to 33 after BH and
  11 after Holm: within 5 of the naive counts.
- Search-adjusted FDR (López de Prado and Fabozzi 2026, Section 7) for
  the selected strategy (low volume, 7 days, z = 5.46): null probability
  0.0006% to 1.2% over 24 stated models. Their approval cutoff for a 10%
  error in the strictest model is z = 4.04; 6 strategies clear it.

### 5.9 Real spreads and a second exchange

Pre-registered before their data (`docs/05`); results in
`docs/03-results.md` sections 11 and 12.

![The 12 survivors with real spreads and on Coinbase](results/fig_validation.png)

- **Spreads.** Each coin's spread estimated every day from its past 30
  daily bars (EDGE, Ardia, Guidotti, Kroencke 2024). Check against
  Binance quotes for 499 listed pairs: rank correlation 0.47, EDGE about
  twice the instant quote (29 vs 14 bp), so these costs are on the high
  side. The low-volume long leg pays a median 33.5 bp.
- Result: costs triple (7.2 bp a day instead of 2.3 for the best
  strategy), all 12 keep SR > 0 (1.05 to 1.65 a year) and pass the
  Newey-West test; 5 of the 204 daily strategies pass Holm. All 1-day
  reversal strategies lose (best -1.67).
- **Coinbase.** 497 USD products, 98 delisted, from 2020-09-17 (35 coins
  on a median day). Same Binance code.
- Result: all 12 have SR > 0, 10 pass Holm over the 12. The selected
  strategy: SR 1.90 (Binance 2.02), p = 6e-7. Low volatility is stronger
  on Coinbase than on Binance (all 7, mean 2.0 vs 1.4), so two
  predictions (weaker `VOL`, shrinkage on average) fail in the good
  direction. The 28-day low-volume variants halve (1.86 to 0.84).
- How sure: Coinbase covers the same days and many of the same coins,
  so it confirms the rules on another coin list, not in another period.

## 6. Predictions written before the data

| | Prediction | Result |
| :-- | :-- | :-- |
| P1 | More than 5% pass naive | 46%. Holds |
| P2 | Fewer pass the corrected test | 114 vs 122 gross. Holds, by 8 |
| P3 | GARCH condition fails for most hourly strategies | 60 of 60. Holds |
| P4 | Survivors raise the count (Z > 0) | Z = -17. Fails. Directions for momentum (up) and volatility (down) hold |
| P5 | No hourly reversal passes after costs | 0 of 60. Holds |
| S1 | Low-volume long leg spread above 30 bp | 33.5 bp. Holds |
| S2 | At least 6 of 12 stay positive with real spreads | 12 of 12. Holds |
| S3 | No 1-day reversal positive with real spreads | 0. Holds |
| V1 | Selected strategy passes on Coinbase | SR 1.90, p = 6e-7. Holds |
| V2 | At least 8 of 12 positive on Coinbase, 1 passes Holm | 12, 10. Holds |
| V3 | Low volatility weaker on Coinbase | Stronger in all 7. Fails |
| V4 | Average Sharpe shrinks on Coinbase | 1.67 vs 1.55. Fails |
| V5 | Search-adjusted null probability below 10% after Coinbase | 0.006% at most. Holds |

## 7. Lessons

- On crypto data the per-strategy corrections for tails and
  autocorrelation matter little for the test of SR = 0. Counting the
  strategies tried matters a lot.
- A t-statistic of 86 can be mostly microstructure. A one-bar delay and a
  realistic cost are worth more than any formula.
- Survivorship bias is not one number. It added to one premium and
  removed another in the same data, so "survivorship inflates results"
  is not a safe rule of thumb.
- The GARCH fourth-moment condition fails for most strategies here, and
  the tests that remain usable are too generous on null zoos. Results
  near the threshold (t of 2 to 3) should not be trusted on crypto.

## 8. Limits and next steps

- **GARCH fits depend on the machine.** A full rerun in Docker
  (Linux, OpenBLAS) reproduces every number to 1e-12 except the GARCH
  fits: 1 to 4 hourly fits per run move by more than 1% in alpha, and
  one strategy crosses D = 0 (182 vs 183 on survivors after costs). No
  headline count changes (`docs/06-reproducibility.md`).
- **Borrowing.** The short legs need margin or futures; borrowing cost
  is not included. Spreads and the 10 bp fee are.
- **Spread estimates.** EDGE is about twice the instant quoted spread on
  listed coins (rank correlation 0.47). Dead coins have no quotes to
  check against.
- **Not a new period.** Coinbase covers the same days, and many coins
  trade on both exchanges. The low-volume direction on Coinbase was
  already known from the factor_mirage project, so V1 was not blind.
- **USDT pairs on one main exchange.** Coins that only traded against
  BTC are missing; 2017 and 2018 are out of the sample.
- **Diagnostics after the results.** The null zoos, the one-bar skip,
  the break-even costs and the paper methods of section 5.8 were added
  after seeing the results and are labelled as such. The null zoo keeps
  each strategy's slow changes in mean, part of why tests look
  oversized; a fixed-mean null would be the next comparison.
- **Search-adjusted FDR inputs.** The prior null share and the true SR
  are not estimated; the result is reported over a stated range of them,
  as López de Prado and Fabozzi (2026, eq. 51) recommend.
- **Next:** a test in a new period. Fix the 12 strategies now and
  measure them from 2026-11-01 onward; with daily data, about a year is
  needed for a z of 2 at SR 2.

## How to reproduce

`./run_all.sh` (Python 3.13, `requirements.txt`), or the Dockerfile.
Every number above is in `results/`. Tests: `pytest`.

## References

- Bailey, López de Prado (2012), "The Sharpe Ratio Efficient Frontier",
  Journal of Risk 15(2).
- Bailey, López de Prado (2014), "The Deflated Sharpe Ratio", Journal of
  Portfolio Management 40(5).
- Benjamini, Hochberg (1995), JRSS B 57(1). Benjamini, Yekutieli (2001),
  Annals of Statistics 29(4). Holm (1979), Scandinavian Journal of
  Statistics 6(2). Storey (2002), JRSS B 64(3).
- Bianchi, Babiak, Dickerson (2022), "Trading Volume and Liquidity
  Provision in Cryptocurrency Markets", Journal of Banking and Finance
  142.
- Hansen (2005), "A Test for Superior Predictive Ability", JBES 23(4).
- Harvey, Liu, Zhu (2016), "...and the Cross-Section of Expected
  Returns", Review of Financial Studies 29(1).
- Jegadeesh, Titman (1993), Journal of Finance 48(1).
- Liu, Tsyvinski (2021), "Risks and Returns of Cryptocurrency", RFS
  34(6). Liu, Tsyvinski, Wu (2022), "Common Risk Factors in
  Cryptocurrency", Journal of Finance 77(2).
- López de Prado, Fabozzi (2026), "The False Discovery Rate in Finance:
  Identification Failure and Search-Adjusted Estimation", SSRN 6450418.
- López de Prado, Lipton, Zoonekynd (2025), "How to Use the Sharpe
  Ratio", SSRN 5520741.
- López de Prado, Porcu, Zoonekynd, Engle (2026), "Signal-to-Noise Ratio
  Inference under Volatility Clustering and Heavy Tails", SSRN 6568702.
- López de Prado, Porcu (2026), "On the Asymptotic Distribution of the
  Sharpe Ratio under Weak Dependence and Non-Gaussian Returns", SSRN
  6738258.
- Ardia, Guidotti, Kroencke (2024), "Efficient Estimation of Bid-Ask
  Spreads from Open, High, Low, and Close Prices", Journal of Financial
  Economics, doi 10.1016/j.jfineco.2024.103916.
- Newey, West (1994), "Automatic Lag Selection in Covariance Matrix
  Estimation", Review of Economic Studies 61(4).
- Moskowitz, Ooi, Pedersen (2012), "Time Series Momentum", JFE 104(2).
- Politis, Romano (1994), JASA 89(428). Politis, White (2004),
  Econometric Reviews 23(1).
- Romano, Wolf (2005), Econometrica 73(4).
- White (2000), "A Reality Check for Data Snooping", Econometrica 68(5).
- Ammann et al. (2022), "Survivorship and Delisting Bias in
  Cryptocurrency Markets", University of St. Gallen working paper.
