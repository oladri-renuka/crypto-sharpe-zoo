# Data: where it comes from and what was done to it

## Source

- Binance public market data, `https://data-api.binance.vision/api/v3`.
  Same data as `api.binance.com`, which returns HTTP 451 from the US. No
  key, no account, free.
- Pair list: `/exchangeInfo`, fetched 2026-11-29 23:43 UTC (server time,
  saved in `data/raw/exchangeInfo.json`). 748 pairs quoted in USDT: 531
  `TRADING`, 217 `BREAK` (delisted).
- Bars: `/klines`, intervals `1d` and `1h`, full history of each pair up
  to 2026-10-31 23:59 UTC. Delisted pairs keep their full history on
  this endpoint (checked on LUNAUSDT and FTTUSDT before the download).
- Downloaded 2026-11-29 by `scripts/download.py`: 748 daily files and
  748 hourly files (623 MB), one parquet file per pair, no request
  errors.

## Cleaning (docs/01 rules), what each rule did

| Rule | Daily | Hourly |
| :-- | --: | --: |
| Bars kept | 824,746 | 19,763,905 |
| Zero-volume bars dropped | 3 | 10,367 |
| Coin segments | 733 | 733 |
| Stablecoins dropped (90% of daily closes within 5% of $1) | 19 | same 19 |

- Stablecoins dropped (`results/stablecoins.csv`): BFUSD, BUSD, DAI,
  FDUSD, PAX, RLUSD, RWUSD, SUSD, TUSD, U, USD1, USDC, USDE, USDP, USDS,
  USDSB, USDSOLD, UST, XUSD. UST is on the list: it held $1 for most of
  its life and then collapsed in May 2022. The rule drops it whole.
- Token swaps (one-bar rise above 20x), split into new coin segments:
  COCOS 2021-01-23 (x1,295), DREP 2021-04-02 (x108), LUNA 2022-05-31
  (x177,400, the new Terra token listed under the old ticker). The same
  three breaks show up in the hourly data.
- Known redenominations (sources in `src/sharpe_zoo/panel.py`), break on
  the bar with the largest drop in the announced week: SUN 2021-06-18
  (x0.0012, 1:1000), QUICK 2023-07-21 (x0.0008, 1:1000), BNX 2023-02-22
  (x0.009, 1:100), VIDT 2022-11-09 (x0.051, announced 1:10; the extra
  fall is the market move that day).
- Kept as a real return: LUNA 2022-05-12, x0.0003 in one day (the Terra
  collapse).
- Large real moves checked by hand and kept: UNFI +452% on 2022-06-07
  ($650M traded that day, the UNFI short squeeze), DOGE +392% on
  2021-01-28, and 17 other daily moves above +200%, each with at least
  $53M traded that day.

## Universes

| Universe | Coins ever in it | Delisted | First day with 20 coins | Median coins per day |
| :-- | --: | --: | :-- | --: |
| All coins, `all` | 679 | 203 | 2019-02-15 | 308 |
| All coins, `top100` | 599 | 191 | 2019-02-15 | 100 |
| Survivors, `all` | 476 | 0 | 2019-03-30 | 176 |
| Survivors, `top100` | 413 | 0 | 2019-03-30 | 100 |

- Sample: 2019-02-16 to 2026-10-31 for all coins (2,815 days, 67,559
  hours); survivors start 2019-03-30 (2,772 days). Binance had fewer
  than 20 USDT pairs with $100,000 daily volume before February 2019, so
  2017 and 2018 are not in the sample.
- 30% of the coins (203 of 679) are delisted by the download date. On a
  median day, the survivor-only universe has 176 coins against 308.

## Limits

- USDT pairs only. A coin that traded only against BTC or BNB on
  Binance is not in the data.
- No market cap, so no size strategies (Binance has no supply data).
- Shorting: the long-short strategies need margin or futures, whose
  borrowing cost is not included.
- A delisted coin exits at its last Binance close. Binance announces
  delistings some days ahead, so an investor who reads announcements
  could sell near these prices. A backtest that misses the
  announcement would do worse.

## Data added for the validation (docs/05)

- **Binance daily open/high/low/close**, same 748 pairs, same end date,
  downloaded 2026-11-30 (`data/raw/1d_ohlc/`, `binance.get_ohlc_daily`).
  Used only for spread estimates.
- **Binance quoted spreads**: one snapshot of `/api/v3/ticker/bookTicker`
  at 2026-11-30 16:48 UTC (`data/raw/bookTicker.json`). Listed pairs
  only. Used only to check the spread estimator.
- **Spread estimates**: EDGE (Ardia, Guidotti, Kroencke 2024, Journal of
  Financial Economics) with the authors' package `bidask` 2.1.0 (MIT
  license, code read before use), 30-day rolling window on daily bars.
- **Coinbase**: Coinbase Exchange public API
  (`api.exchange.coinbase.com`), product list fetched 2026-11-30: 497
  USD products, 399 online and 98 delisted. Daily candles to
  2026-10-31, 497 files, no request errors (`data/raw_coinbase/`). After
  cleaning: 512,401 bars (10,602 zero-volume bars dropped), 482 coin
  segments, 9 stablecoins dropped (BUSD, DAI, GUSD, PAX, PYUSD, USD1,
  USDS, USDT, UST). 464 coins ever eligible, 81 delisted; first day with
  20 eligible coins 2020-09-17; median 35 coins a day.
