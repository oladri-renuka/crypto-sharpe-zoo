# Pre-registration: strategy zoo, tests and predictions

Written 2026-11-29, before any price data was downloaded or loaded. The
only data touched before this file: the list of Binance USDT pairs and
their status (748 pairs, 217 delisted), and two API calls that checked a
delisted pair (LUNAUSDT, FTTUSDT) still returns daily and hourly bars.

Any change after this commit is logged in the "Changes" section at the
end, with the date and the reason. Nothing above that section is edited.

## Question

How many simple crypto strategies look significant with the usual
Sharpe ratio t-test, how many still do after tests that allow for heavy
tails, autocorrelation, volatility clustering and the number of
strategies tried, and how much does using only today's surviving coins
add?

## Data

- Source: Binance public market data, `data-api.binance.vision/api/v3`
  (same data as `api.binance.com`, which is blocked from the US).
- Pairs: every spot pair quoted in USDT, listed or delisted
  (`exchangeInfo` status `TRADING` or `BREAK`).
- Bars: daily (`1d`) and hourly (`1h`) klines, open time in UTC.
- Period: first Binance bar (2017-08-17) to 2026-10-31 23:59 UTC, the
  end of the last full month before the download.
- Price: bar close. Dollar volume: bar `quote_volume` (USDT).

## Cleaning rules

- Drop bars with zero volume (Binance keeps emitting flat bars while a
  pair is halted).
- Drop base assets that are not crypto risk assets: dollar stablecoins
  (at least 90% of daily closes within 5% of $1), fiat and gold tokens,
  and Binance leveraged tokens (`UP`, `DOWN`, `BULL`, `BEAR` suffix with
  at least 3 letters before it). Same rules as `factor_mirage`.
- Returns are close to close between consecutive bars of the same pair.
  A gap of more than 30 days starts a new coin segment (the pair was
  relisted, often as a different token).
- A one-bar price rise of more than 20x is a token swap, not a return:
  it starts a new coin segment. One-bar drops are kept as real returns
  (LUNA in May 2022 is real) unless a redenomination is confirmed by an
  exchange or project announcement; each such case is logged with its
  source.
- A coin that is delisted exits at its last close. No extra loss is
  added: Binance announces delistings ahead of time, so holders could
  sell at the last traded prices.

## Universes

At each rebalance time t, a coin is eligible if it has at least 30 days
of history and its average daily dollar volume over the past 30 days is
at least $100,000. Two universe rules, both counted as parameters:

- `all`: every eligible coin.
- `top100`: the 100 eligible coins with the highest 30-day dollar
  volume.

A portfolio is formed only when at least 20 coins are eligible.
Earlier dates are left out of the sample.

Survivorship comparison: the same zoo is run again on **survivors
only**, the coins whose USDT pair is `TRADING` on the download date,
with their full history. This is what a study that downloads "all
coins listed today" sees.

## Strategy zoo

Directions are fixed from the literature before seeing data; each
strategy is tested one-sided, H1: Sharpe ratio > 0.

Signals (computed with data up to the close of bar t, traded at that
close):

| Family | Signal | Direction | Look-backs L | Source of the idea |
| :-- | :-- | :-- | :-- | :-- |
| `MOM` | past L-day return | long high | 7, 14, 21, 28, 56, 91 days | Liu, Tsyvinski, Wu (2022), 1 to 4 week momentum |
| `REV` | past L-day return | long low | 1, 2, 3, 5 days | Bianchi, Babiak, Dickerson (2022), short-term reversal |
| `VLM` | average dollar volume over L days | long low | 7, 28 days | Liu, Tsyvinski, Wu (2022), volume factor |
| `VOL` | std of daily returns over L days | long low | 7, 28, 91 days | Liu, Tsyvinski, Wu (2022), volatility factor |
| `TSM` | sign of own past L-day return | long if up, short if down | 7, 14, 28, 56 days | Moskowitz, Ooi, Pedersen (2012); Liu and Tsyvinski (2021) |
| `HREV` | past L-hour return (hourly data) | long low | 1, 3, 6, 12, 24 hours | short-term reversal at hourly frequency |

Portfolio rules:

- Cross-sectional families (`MOM`, `REV`, `VLM`, `VOL`, `HREV`): equal
  weight long the top quantile and short the bottom quantile, +1 and -1
  dollar per leg. Quantiles: 5 or 10 (a parameter).
- `TSM`: weight sign(signal) / N_t on each of the N_t eligible coins.
- Holding period H: 1, 7, 28 days for daily families; 1, 6, 24 hours
  for `HREV`. When H > 1 the portfolio holds H overlapping
  sub-portfolios, each formed on a different bar, with 1/H of the
  capital each (Jegadeesh and Titman 1993). Returns are measured every
  bar, so a strategy with H > 1 has autocorrelated returns by
  construction.
- Rebalance at every bar (daily or hourly).

Count of strategies (each combination is one hypothesis):

| Families | Signals | H | Universes | Quantiles | Strategies |
| :-- | --: | --: | --: | --: | --: |
| `MOM`, `REV`, `VLM`, `VOL` | 15 | 3 | 2 | 2 | 180 |
| `TSM` | 4 | 3 | 2 | 1 | 24 |
| `HREV` | 5 | 3 | 2 | 2 | 60 |
| Total | | | | | **264** |

Each of the 264 is run on all coins and on survivors only.

Costs: the main tests use gross returns, as most published crypto
factor papers do. A second run subtracts 10 bp per unit of turnover
(Binance spot taker fee for a regular account is 0.10%). Short legs on
spot need margin borrowing, whose cost is not included.

## Tests

For each strategy, with returns r_1..r_T per bar, SR = mean / std (per
bar, not annualized). All tests are one-sided at 2.5%, which matches
the usual two-sided 5% rule |t| > 1.96.

1. **Naive.** t = SR * sqrt(T). Significant if t > 1.96. This assumes
   independent, normal returns.
2. **Non-normal, autocorrelated (primary).** López de Prado, Lipton and
   Zoonekynd (2025), "How to Use the Sharpe Ratio":
   Var(SR) = [a - b * g3 * SR + c * (g4 - 1) / 4 * SR^2] / T, with g3
   the skewness, g4 the (non-excess) kurtosis, rho the lag-1
   autocorrelation of returns, a = 1 + 2 rho / (1 - rho),
   b = 1 + rho / (1 - rho) + rho^2 / (1 - rho^2),
   c = 1 + 2 rho^2 / (1 - rho^2). p = 1 - Phi(SR / sqrt(Var)).
   Main version: variance at the estimated SR (Wald form, as in the
   original probabilistic Sharpe ratio of Bailey and López de Prado
   2012). Also reported: variance at SR0 = 0 (the form in the 2025
   paper's code), where skewness and kurtosis drop out.
3. **Volatility clustering.** López de Prado, Porcu, Zoonekynd and
   Engle (2026), formula (22): with a GARCH(1,1) fit (alpha, beta,
   phi = alpha + beta), innovation kurtosis kappa and return skewness
   g3, Var(SR) = [1 - SR (1 - beta) / (1 - phi) g3 + SR^2 (kappa - 1) /
   4 (1 - beta)^2 (1 + phi) / ((1 - phi) D)] / T, with
   D = 1 - alpha^2 kappa - 2 alpha beta - beta^2. GARCH fitted with
   `arch` (zero mean, skewed t, rescaled), as in the authors' code.
   When D <= 0 the fourth moment is infinite and the formula does not
   apply; the strategy is flagged, and the share flagged is reported.
4. **Model-free check.** Stationary bootstrap (Politis and Romano 1994)
   with the Politis and White (2004) block length, 2,000 resamples,
   p-value of SR > 0 from the resampled SR around the estimate.

Multiple testing, over the 264 strategies of a run:

- Benjamini and Hochberg (1995) at q = 5% on the p-values of test 2
  (primary), and on tests 1, 3, 4 for comparison.
- Benjamini and Yekutieli (2001), valid under any dependence.
- Holm (1979), family-wise error 5%.
- White (2000) Reality Check and Hansen (2005) SPA on the best
  strategy, and Romano and Wolf (2005) step-down for the set of
  strategies that beat zero, all with the stationary bootstrap
  (`arch.bootstrap`), 2,000 resamples.
- Deflated Sharpe ratio (Bailey and López de Prado 2014) of the best
  strategy, with the number of trials K = 264 and K = the effective
  number of independent strategies (effective rank of the correlation
  matrix, Roy and Vetterli 2007).
- Posterior false discovery rate given the prior share of true
  strategies (López de Prado, Lipton, Zoonekynd 2025, oFDR), reported for
  a prior of 5%, 10% and 25% true strategies, and for the share implied
  by Storey (2002) pi0 from the p-values.

## Headline numbers (defined now)

- **N** = 264.
- **X** = strategies with naive t > 1.96, gross, all coins.
- **Y** = strategies that pass Benjamini-Hochberg at 5% on the primary
  p-values (test 2), gross, all coins.
- **Z** = X on survivors minus X on all coins (and the same for Y).
- Also reported: Romano-Wolf count, Holm count, Reality Check p-value,
  DSR of the best strategy, all costs-included counts.

## Predictions (written now, checked later whatever the outcome)

- P1: X / N is above 5% (more than chance would give).
- P2: Y < X.
- P3: for more than half of the hourly strategies, D <= 0 (GARCH
  fourth moment infinite), so formula (22) does not apply.
- P4: survivors only raise the average Sharpe ratio of `MOM` and lower
  it for `VOL` (dead coins were volatile and fell), so Z > 0.
- P5: after 10 bp costs, no `HREV` strategy passes Benjamini-Hochberg.

## Changes

- C1 (2026-11-29, while the download ran, before any price was loaded).
  Details the text above left open, fixed now:
  - Joint tests (Reality Check, SPA, Romano-Wolf, DSR, effective rank)
    need one time grid. Hourly strategy returns are summed to UTC days;
    a strategy before its first return counts as 0. Per-strategy tests
    stay on each strategy's own bars.
  - Posterior FDR needs the SR of a true strategy: annualized 1.0, in
    daily units 1 / sqrt(365) = 0.052, on the daily grid.
  - Bootstrap mean block length: the larger of the Politis-White
    lengths of the returns and of the squared returns, so blocks keep
    both serial correlation and volatility clustering. Same block length
    for the joint tests: the median over strategies.
  - Overlapping holding periods give MA(H-1) autocorrelation, not
    AR(1). Test 2 uses the lag-1 autocorrelation as the paper does;
    test 4 (bootstrap) does not depend on that assumption.
- C2 (2026-11-29, same time, before any price was loaded). The text
  says both "Benjamini-Hochberg at q = 5%" and "all tests one-sided at
  2.5%". Resolved as: every correction (BH, BY, Holm, Romano-Wolf) runs
  on one-sided p-values at 2.5%, the same convention as the naive
  t > 1.96. BH at 5% on one-sided p-values is also reported, as a
  looser version. Y uses 2.5%.
- C3 (2026-11-29, after a smoke run of the daily strategies with 200
  resamples, before the hourly data or the full run). With R
  resamples, the test 4 p-value cannot go below 1 / (R + 1): 0.0005 for
  R = 2,000. Holm's first threshold for 264 tests is
  0.025 / 264 = 0.000095, so test 4 could never pass Holm, and could
  pass BH only in blocks of tied p-values, whatever the data. The smoke
  run showed exactly this (BH on test 4 passed 46 strategies in one set
  and 0 in the others, all tied at the floor). Change: test 4 is
  reported both ways. The pre-registered percentile p-value is kept for
  single tests. Inside every multiple-testing correction, test 4 uses a
  z-test with the bootstrap standard error of the SR,
  p = 1 - Phi(SR / sd(SR*)), same resamples and block length. No other
  test or count is changed.
- C4 (2026-11-29, after the first full run crashed, before any result
  was read). For strategies with a very high SR, 1 - Phi(z) rounds to 0
  and the posterior FDR divided 0 by 0. All one-sided p-values now use
  the normal survival function, and the posterior FDR uses log tail
  probabilities. No p-value above 1e-15 changes. A test checks the case
  (`test_ofdr_no_underflow_for_huge_sr`).
- Diagnostics D1 to D3 in `docs/03-results.md` (null zoos, one-bar
  skip, DSR without the hourly family) and the break-even and drift
  scripts were added after the results. They are labelled as not
  pre-registered and do not change X, Y or Z.
- C5 (2026-11-30, after all results; the full texts of SSRN 6568702,
  6738258 and 6450418 were obtained). Added, labelled as not
  pre-registered: the Newey-West Sharpe test (López de Prado and Porcu
  2026, eq. 10), the fractional Sharpe test (López de Prado, Porcu,
  Zoonekynd, Engle 2026, Section 6), and the selected-strategy search-
  adjusted FDR (López de Prado and Fabozzi 2026, Section 7). Formula
  (22) of the code is equation (4.15) of the paper and matches term by
  term. X, Y and Z are unchanged. A second pre-registration for the
  Coinbase and spread tests is `docs/05-validation.preregistered.md`.
