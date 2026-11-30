"""
Download daily and hourly klines for every Binance USDT spot pair,
including delisted ones.

Source: `data-api.binance.vision/api/v3`, Binance's public market data
mirror (same data as `api.binance.com`, which returns HTTP 451 from the
US).

- `/exchangeInfo` lists every spot symbol Binance has had, with status
  `TRADING` (listed now) or `BREAK` (delisted or halted).
- `/klines` still returns the full history of a delisted pair.

Raw bars are cached as one parquet file per (interval, symbol), so a
rerun only fetches what is missing.

Import as:

import sharpe_zoo.binance as szbina
"""

import concurrent.futures
import json
import logging
import pathlib
import time
from typing import Dict, List

import pandas as pd
import requests

_LOG = logging.getLogger(__name__)

BASE_URL = "https://data-api.binance.vision/api/v3"
QUOTE = "USDT"
# End of the sample (docs/01): last full month before the download.
END = pd.Timestamp("2026-11-01", tz="UTC")
# Binance returns at most 1000 bars per call.
_LIMIT = 1000
# A kline call costs 2 weight; the limit is 6000 weight a minute. With 8
# workers and this pause we stay near 1,000 calls (2,000 weight) a
# minute, a third of the limit.
_SLEEP_SEC = 0.4
# Columns of a Binance kline row, in the order Binance returns them.
KLINE_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "n_trades",
    "taker_buy_base",
    "taker_buy_quote",
    "ignore",
]


def _get_json(url: str, params: Dict, n_retries: int = 6) -> object:
    """
    Get a JSON response, backing off on rate limits and network errors.

    :param url: endpoint URL
    :param params: query parameters
    :param n_retries: attempts before giving up
    :return: decoded JSON
    """
    for attempt in range(n_retries):
        try:
            resp = requests.get(url, params=params, timeout=30)
        except requests.RequestException as e:
            _LOG.warning("Network error %s (attempt %d)", e, attempt + 1)
            time.sleep(2**attempt)
            continue
        if resp.status_code in (418, 429):
            # Binance asks clients to wait `Retry-After` seconds.
            wait = int(resp.headers.get("Retry-After", 10 * 2**attempt))
            _LOG.warning("Rate limited, sleeping %d s", wait)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"Failed after {n_retries} attempts: {url} {params}")


def get_symbols(raw_dir: pathlib.Path) -> pd.DataFrame:
    """
    Get every USDT spot pair, listed or delisted, caching the response.

    The cached file also records when it was fetched: "listed now" in the
    survivorship test means listed at that time.

    :param raw_dir: directory for the raw cache
    :return: one row per pair with `symbol`, `base`, `status`
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / "exchangeInfo.json"
    if not path.exists():
        data = _get_json(f"{BASE_URL}/exchangeInfo", {"permissions": "SPOT"})
        _write_atomic(path, json.dumps(data).encode())
    data = json.loads(path.read_text())
    _LOG.info(
        "exchangeInfo server time %s",
        pd.Timestamp(data["serverTime"], unit="ms", tz="UTC"),
    )
    rows = [
        {"symbol": s["symbol"], "base": s["baseAsset"], "status": s["status"]}
        for s in data["symbols"]
        if s["quoteAsset"] == QUOTE
    ]
    return pd.DataFrame(rows)


def get_klines(
    symbol: str, interval: str, raw_dir: pathlib.Path
) -> pd.DataFrame:
    """
    Get the full bar history of one pair up to `END`, cached as parquet.

    :param symbol: e.g. "LUNAUSDT"
    :param interval: "1d" or "1h"
    :param raw_dir: directory for the raw cache
    :return: columns `open_time` (UTC), `close`, `volume`, `quote_volume`,
        `n_trades`
    """
    out_dir = raw_dir / interval
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{symbol}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    end_ms = int(END.timestamp() * 1000) - 1
    start_ms = 0
    rows: List[list] = []
    while True:
        batch = _get_json(
            f"{BASE_URL}/klines",
            {
                "symbol": symbol,
                "interval": interval,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": _LIMIT,
            },
        )
        time.sleep(_SLEEP_SEC)
        rows.extend(batch)
        if len(batch) < _LIMIT:
            break
        # Next call starts right after the last bar's open time.
        start_ms = batch[-1][0] + 1
    df = pd.DataFrame(rows, columns=KLINE_COLUMNS)
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    for col in ["close", "volume", "quote_volume"]:
        df[col] = df[col].astype(float)
    df["n_trades"] = df["n_trades"].astype("int64")
    df = df[["open_time", "close", "volume", "quote_volume", "n_trades"]]
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)
    return df


def prefetch(
    symbols: List[str],
    interval: str,
    raw_dir: pathlib.Path,
    n_workers: int = 8,
) -> None:
    """
    Download missing klines for many pairs in parallel.

    :param symbols: pairs to fetch
    :param interval: "1d" or "1h"
    :param raw_dir: directory for the raw cache
    :param n_workers: parallel requests
    """
    out_dir = raw_dir / interval
    missing = [s for s in symbols if not (out_dir / f"{s}.parquet").exists()]
    _LOG.info(
        "%s: fetching %d of %d pairs", interval, len(missing), len(symbols)
    )
    with concurrent.futures.ThreadPoolExecutor(n_workers) as pool:
        futures = {
            pool.submit(get_klines, s, interval, raw_dir): s for s in missing
        }
        for i, fut in enumerate(concurrent.futures.as_completed(futures)):
            fut.result()
            if i % 50 == 0:
                _LOG.info("%s: %d / %d done", interval, i, len(missing))


def _write_atomic(path: pathlib.Path, data: bytes) -> None:
    """
    Write a file so a crash never leaves a half-written cache entry.

    :param path: destination
    :param data: content
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def get_ohlc_daily(symbol: str, raw_dir: pathlib.Path) -> pd.DataFrame:
    """
    Get the full daily open/high/low/close history of one pair up to `END`,
    cached as parquet in `raw_dir/1d_ohlc`. Used for spread estimates
    (docs/05); the main panels use `get_klines`.

    :param symbol: e.g. "LUNAUSDT"
    :param raw_dir: directory for the raw cache
    :return: columns `open_time` (UTC), `open`, `high`, `low`, `close`,
        `quote_volume`
    """
    out_dir = raw_dir / "1d_ohlc"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{symbol}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    end_ms = int(END.timestamp() * 1000) - 1
    start_ms = 0
    rows: List[list] = []
    while True:
        batch = _get_json(
            f"{BASE_URL}/klines",
            {
                "symbol": symbol,
                "interval": "1d",
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": _LIMIT,
            },
        )
        time.sleep(_SLEEP_SEC)
        rows.extend(batch)
        if len(batch) < _LIMIT:
            break
        start_ms = batch[-1][0] + 1
    df = pd.DataFrame(rows, columns=KLINE_COLUMNS)
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    cols = ["open", "high", "low", "close", "quote_volume"]
    for col in cols:
        df[col] = df[col].astype(float)
    df = df[["open_time"] + cols]
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)
    return df


def get_book_ticker(raw_dir: pathlib.Path) -> pd.DataFrame:
    """
    Snapshot of the best bid and ask of every listed pair
    (`/api/v3/ticker/bookTicker`), cached with its fetch time. Used only
    to check the spread estimator (docs/05).

    :param raw_dir: directory for the raw cache
    :return: columns `symbol`, `bid`, `ask`, `spread` (ask / mid - bid /
        mid), and the fetch time in `attrs["fetched"]`
    """
    path = raw_dir / "bookTicker.json"
    if not path.exists():
        data = {
            "fetched": pd.Timestamp.now(tz="UTC").isoformat(),
            "rows": _get_json(f"{BASE_URL}/ticker/bookTicker", {}),
        }
        _write_atomic(path, json.dumps(data).encode())
    data = json.loads(path.read_text())
    df = pd.DataFrame(data["rows"])
    df["bid"] = df["bidPrice"].astype(float)
    df["ask"] = df["askPrice"].astype(float)
    df = df[(df["bid"] > 0) & (df["ask"] > 0)]
    mid = (df["bid"] + df["ask"]) / 2
    df["spread"] = (df["ask"] - df["bid"]) / mid
    out = df[["symbol", "bid", "ask", "spread"]].reset_index(drop=True)
    out.attrs["fetched"] = data["fetched"]
    return out
