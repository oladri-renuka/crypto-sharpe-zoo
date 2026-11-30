"""
Daily history of every Coinbase USD product, listed or delisted
(docs/05, part A).

Source: Coinbase Exchange public market data API,
`api.exchange.coinbase.com` (no key).
- `GET /products` lists products with status `online` or `delisted`.
- `GET /products/{id}/candles?granularity=86400` still returns daily
  candles for delisted products (checked in the factor_mirage project on
  TRIBE-USD and IDEX-USD). Each call returns at most 300 candles; rows
  are `[time, low, high, open, close, volume]`, volume in the base coin.

Import as:

import sharpe_zoo.coinbase as szcoin
"""

import concurrent.futures
import json
import logging
import pathlib
import time
from typing import List

import pandas as pd
import requests

import sharpe_zoo.binance as szbina

_LOG = logging.getLogger(__name__)

BASE_URL = "https://api.exchange.coinbase.com"
# Coinbase allows 10 public requests a second per IP. 3 workers with a
# 0.4 s pause make at most about 7 a second.
_N_WORKERS = 3
_SLEEP_SEC = 0.4
# Coinbase Exchange opened in January 2015.
FIRST_DAY = pd.Timestamp("2015-01-01", tz="UTC")
WINDOW_DAYS = 300
CANDLE_COLUMNS = ["time", "low", "high", "open", "close", "volume"]


def _get_json(url: str, params: dict, n_retries: int = 6) -> object:
    """
    Get a JSON response, backing off on rate limits and server errors.
    """
    for attempt in range(n_retries):
        try:
            resp = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            _LOG.warning("Network error %s (attempt %d)", e, attempt + 1)
            time.sleep(2**attempt)
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(2**attempt)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"Failed after {n_retries} attempts: {url} {params}")


def get_usd_products(raw_dir: pathlib.Path) -> pd.DataFrame:
    """
    Get all USD-quoted products, online and delisted, caching the response
    with its fetch time (survivor = `online` at that time).

    :param raw_dir: directory for the raw cache
    :return: one row per product with `id`, `base`, `status`
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / "products.json"
    if not path.exists():
        data = {
            "fetched": pd.Timestamp.now(tz="UTC").isoformat(),
            "products": _get_json(f"{BASE_URL}/products", {}),
        }
        path.write_text(json.dumps(data))
    data = json.loads(path.read_text())
    _LOG.info("Coinbase products fetched %s", data["fetched"])
    rows = [
        {"id": p["id"], "base": p["base_currency"], "status": p["status"]}
        for p in data["products"]
        if p["quote_currency"] == "USD"
    ]
    return pd.DataFrame(rows)


def get_daily_candles(product: str, raw_dir: pathlib.Path) -> pd.DataFrame:
    """
    Full daily history of one product up to `binance.END`, cached as
    parquet. Walks back in 300-day windows and stops after the first empty
    window once data has been seen (or at `FIRST_DAY`).

    :param product: e.g. "BTC-USD"
    :param raw_dir: directory for the raw cache
    :return: columns `open_time` (UTC day), `open`, `high`, `low`,
        `close`, `volume` (base coin)
    """
    out_dir = raw_dir / "candles_1d"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{product}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    rows: List[list] = []
    end = szbina.END
    seen = False
    while end > FIRST_DAY:
        start = end - pd.Timedelta(WINDOW_DAYS, "D")
        batch = _get_json(
            f"{BASE_URL}/products/{product}/candles",
            {
                "granularity": 86400,
                "start": start.isoformat(),
                # Coinbase's end is inclusive; stop one second before END.
                "end": (end - pd.Timedelta(1, "s")).isoformat(),
            },
        )
        time.sleep(_SLEEP_SEC)
        if batch:
            rows.extend(batch)
            seen = True
        elif seen:
            break
        end = start
    df = pd.DataFrame(rows, columns=CANDLE_COLUMNS)
    df["open_time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.drop(columns="time").drop_duplicates("open_time")
    df = df[df["open_time"] < szbina.END].sort_values("open_time")
    df = df[["open_time", "open", "high", "low", "close", "volume"]]
    df = df.astype(
        {c: float for c in ["open", "high", "low", "close", "volume"]}
    )
    tmp = path.with_suffix(".parquet.tmp")
    df.reset_index(drop=True).to_parquet(tmp, index=False)
    tmp.replace(path)
    return df


def prefetch(products: List[str], raw_dir: pathlib.Path) -> None:
    """
    Download missing products in parallel.
    """
    out_dir = raw_dir / "candles_1d"
    missing = [p for p in products if not (out_dir / f"{p}.parquet").exists()]
    _LOG.info(
        "Coinbase: fetching %d of %d products", len(missing), len(products)
    )
    with concurrent.futures.ThreadPoolExecutor(_N_WORKERS) as pool:
        futs = [pool.submit(get_daily_candles, p, raw_dir) for p in missing]
        for i, f in enumerate(concurrent.futures.as_completed(futs)):
            f.result()
            if i % 50 == 0:
                _LOG.info("Coinbase: %d / %d done", i, len(missing))
