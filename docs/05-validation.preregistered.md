# Pre-registration 2: Coinbase validation and real spread costs

Written 2026-11-30, before downloading any Coinbase price or any Binance
open/high/low price. Committed to git before those downloads. Nothing
above the "Changes" section is edited afterwards.

## What I already knew when writing this

- All Binance results of `docs/03-results.md`: which strategies pass,
  their Sharpe ratios, turnovers and break-even costs.
- Coinbase product list only: 497 USD products, 98 delisted (fetched
  2026-11-30, no prices).
- From the factor_mirage project (2026-11-29): on Coinbase weekly data
  2021-2026, low dollar volume predicted higher next-week returns (t =
  -3.06 for the volume slope), and survivor momentum did not replicate.
  So the volume direction on Coinbase is not a blind test. The 91-day
  volatility strategies and the exact daily rules are.
- Today's Binance quoted spreads were not looked at.

## A. Coinbase

Why: a second exchange with its own listing and delisting decisions and
its own volumes. Not independent of Binance: the days are the same, and
coins listed on both move together. It tests the rules on a different
universe, not in a different period.

Data rules:
- Coinbase Exchange public API (`api.exchange.coinbase.com`), every
  product quoted in USD with status `online` or `delisted`. Daily
  candles (`granularity=86400`, UTC days) up to 2026-10-31.
- Dollar volume = base volume x close.
- Cleaning and universe rules identical to Binance (`panel.py`, docs/01):
  stablecoins from prices, 20x one-day rise starts a new segment, 30-day
  gap starts a new segment, 30 days of age, $100,000 30-day average
  volume, `all` and `top100`, at least 20 coins.
- Survivors: status `online` on the download date.

Strategies: the 204 daily strategies of docs/01, unchanged. Costs 10 bp
per unit of turnover, as on Binance.

Primary set: the 12 strategies that passed Romano-Wolf on Binance after
costs, all coins (`docs/03-results.md` section 7). Primary test: the
Newey-West Sharpe test (`sharpe.p_value_hac`, López de Prado and Porcu
2026), one-sided; Holm over the 12 at 2.5%.

| ID | Prediction |
| :-- | :-- |
| V1 | `VLM_L7d_H1d_all_q5` (the selected Binance strategy) has net SR > 0 on Coinbase with one-sided p < 2.5% |
| V2 | At least 8 of the 12 have net SR > 0 on Coinbase, and at least 1 passes Holm |
| V3 | At least 5 of the 7 `VOL_L91d` strategies have a lower net SR on Coinbase than on Binance |
| V4 | Average Coinbase net SR of the 12 is below their average Binance net SR (shrinkage after selection) |

Search-adjusted validation (López de Prado and Fabozzi 2026, eq. 52):
the selected strategy's null probability after the Binance search is the
prior; the Coinbase z-score updates it. Model set: independent and
shared statuses; K = 264 and K = effective number; prior null share
0.5, 0.75, 0.9; true SR 0.5 and 1.0 a year.
- V5: after the Coinbase update, the largest null probability over the
  model set is below 10%.

## B. Real spread costs on Binance

The 10 bp cost leaves out the bid-ask spread, which is largest for the
low-volume coins the `VLM` strategies buy.

Method:
- Spread of each coin on each day: EDGE estimator of Ardia, Guidotti,
  Kroencke (2024, Journal of Financial Economics), from the open, high,
  low and close of the previous 30 daily bars (known at the trade), with
  the authors' package `bidask` 2.1.0. Days with no estimate use the
  coin's median estimate.
- Cost of a trade: |change in weight| x (spread / 2 + 10 bp fee), per
  coin.
- Check of the estimator: EDGE on each listed coin's last 30 daily bars
  vs its Binance quoted spread from `/api/v3/ticker/bookTicker`, taken
  once on the download day. Reported as a rank correlation and median
  ratio; not used to change the costs.
- All 204 daily strategies, all coins and survivors. Hourly strategies
  are not rerun: none passes at 10 bp already.

| ID | Prediction |
| :-- | :-- |
| S1 | The median EDGE spread of coins in the `VLM` long leg (lowest volume) is above 30 bp |
| S2 | At least 6 of the 12 strategies still have net SR > 0 with spread costs, and at least 1 passes the Newey-West test at 2.5% |
| S3 | No `REV` strategy with a 1-day hold has net SR > 0 with spread costs |

## Changes

- S-C1 (2026-11-30, after a crash of the first spread run and before
  any strategy result with spread costs): a coin with no EDGE estimate
  on any day would have traded for free. Such coins get that day's
  median spread across coins. The count is in `logs/spread_costs.log`.
  The estimator check (EDGE vs quoted spreads) had already printed:
  rank correlation 0.47 over 499 pairs, median EDGE 29.1 bp vs median
  quoted 13.8 bp. Costs are not rescaled to the quotes.
