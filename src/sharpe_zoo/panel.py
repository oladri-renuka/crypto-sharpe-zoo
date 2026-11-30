"""
Clean the raw Binance bars and build wide panels (bar x coin) of close,
return, dollar volume and eligibility, following docs/01 "Cleaning
rules" and "Universes".

Import as:

import sharpe_zoo.panel as szpane
"""

import dataclasses
import logging
import pathlib
from typing import Dict, List, Optional, Set

import numpy as np
import pandas as pd

import sharpe_zoo.binance as szbina

_LOG = logging.getLogger(__name__)

# Bases that are fiat currencies or gold tokens, not crypto risk assets.
# Dollar stablecoins are found from prices (`find_stablecoins`).
NON_CRYPTO_BASES = {
    "EUR",
    "GBP",
    "AUD",
    "BRL",
    "TRY",
    "RUB",
    "UAH",
    "NGN",
    "BIDR",
    "IDRT",
    "BKRW",
    "ZAR",
    "JPY",
    "MXN",
    "ARS",
    "COP",
    "PLN",
    "RON",
    "CZK",
    "PAXG",
    "XAUT",
}
# Binance leveraged tokens (BTCUP, ETHBEAR, ...) are rebalanced
# derivatives, not coins.
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")
# Redenominations that lower the price (more new tokens per old token),
# keyed by Binance base asset and the Sunday ending the week of the swap.
# Each was checked against an exchange or project announcement on
# 2026-11-27 for the factor_mirage project (docs/01 there). The break is
# put on the bar with the largest one-bar drop inside that week.
KNOWN_REDENOMINATIONS = {
    "SUN": pd.Timestamp("2021-06-20", tz="UTC"),  # 1:1000, sun.io
    "BNX": pd.Timestamp("2023-02-26", tz="UTC"),  # 1:100, BinaryX vote
    "QUICK": pd.Timestamp("2023-07-23", tz="UTC"),  # 1:1000, Binance
    "VIDT": pd.Timestamp("2022-11-13", tz="UTC"),  # 1:10, Cointree
}
# docs/01 constants.
MAX_GAP = pd.Timedelta(30, "D")
MAX_UP_RATIO = 20.0
MIN_AGE_DAYS = 30
ADV_WINDOW_DAYS = 30
MIN_ADV_USD = 100_000.0
TOP_N = 100
MIN_COINS = 20


def is_leveraged_token(base: str) -> bool:
    """
    Tell whether a base asset is a Binance leveraged token.

    :param base: e.g. "BTCUP"
    :return: True for BTCUP, ETHDOWN, ...; False for JUP, SUP (fewer than
        3 letters before the suffix)
    """
    return any(
        base.endswith(s) and len(base) - len(s) >= 3 for s in LEVERAGED_SUFFIXES
    )


def split_segments(
    bars: pd.DataFrame, base: str, bar_len: pd.Timedelta
) -> pd.DataFrame:
    """
    Assign each bar of one pair to a coin segment and compute returns.

    A new segment starts after a gap longer than `MAX_GAP`, at a one-bar
    rise above `MAX_UP_RATIO`, and at a known redenomination.

    :param bars: bars of one pair with `open_time`, `close`, `volume`,
        `quote_volume`, sorted
    :param base: base asset
    :param bar_len: bar length (1 day or 1 hour)
    :return: bars with `coin` (segment id) and `ret`
    """
    df = bars.copy()
    ratio = df["close"] / df["close"].shift(1)
    gap = df["open_time"].diff() > MAX_GAP
    jump = ratio > MAX_UP_RATIO
    brk = gap | jump
    if base in KNOWN_REDENOMINATIONS:
        week_end = KNOWN_REDENOMINATIONS[base]
        in_week = (df["open_time"] > week_end - pd.Timedelta(7, "D")) & (
            df["open_time"] < week_end + pd.Timedelta(1, "D")
        )
        if in_week.any():
            i = ratio[in_week].idxmin()
            brk.loc[i] = True
            _LOG.info(
                "%s: redenomination break at %s (ratio %.5f)",
                base,
                df.loc[i, "open_time"],
                ratio.loc[i],
            )
    for i in df.index[jump]:
        _LOG.info(
            "%s: up-move break at %s (x%.1f)",
            base,
            df.loc[i, "open_time"],
            ratio.loc[i],
        )
    big_drop = (ratio < 1 / MAX_UP_RATIO) & ~brk
    for i in df.index[big_drop]:
        _LOG.info(
            "%s: kept as real return at %s (x%.5f)",
            base,
            df.loc[i, "open_time"],
            ratio.loc[i],
        )
    seg = brk.astype(int).cumsum()
    df["coin"] = np.where(seg > 0, base + "#" + seg.astype(str), base)
    df["ret"] = ratio - 1
    # The first bar of each segment has no return.
    df.loc[brk | (df.index == df.index[0]), "ret"] = np.nan
    return df


def load_long(
    raw_dir: pathlib.Path,
    interval: str,
    symbols: pd.DataFrame,
) -> pd.DataFrame:
    """
    Load and clean the bars of every pair into one long table.

    :param raw_dir: raw cache directory
    :param interval: "1d" or "1h"
    :param symbols: output of `binance.get_symbols()`
    :return: columns `time`, `coin`, `base`, `close`, `ret`, `qvol`,
        `is_survivor`
    """
    bar_len = pd.Timedelta(1, "D") if interval == "1d" else pd.Timedelta(1, "h")
    parts: List[pd.DataFrame] = []
    n_zero = 0
    for row in symbols.itertuples(index=False):
        if row.base in NON_CRYPTO_BASES or is_leveraged_token(row.base):
            continue
        path = raw_dir / interval / f"{row.symbol}.parquet"
        bars = pd.read_parquet(path)
        bars = bars[bars["open_time"] < szbina.END]
        # Zero-volume bars are emitted while a pair is halted.
        zero = (bars["volume"] <= 0) | (bars["quote_volume"] <= 0)
        n_zero += int(zero.sum())
        bars = bars[~zero].sort_values("open_time").reset_index(drop=True)
        if len(bars) < 2:
            continue
        df = split_segments(bars, row.base, bar_len)
        df["base"] = row.base
        df["is_survivor"] = row.status == "TRADING"
        df = df[
            [
                "open_time",
                "coin",
                "base",
                "close",
                "ret",
                "quote_volume",
                "is_survivor",
            ]
        ]
        parts.append(df)
    out = pd.concat(parts, ignore_index=True)
    out = out.rename(columns={"open_time": "time", "quote_volume": "qvol"})
    # Categoricals keep the 23-million-row hourly table small.
    out["coin"] = out["coin"].astype("category")
    out["base"] = out["base"].astype("category")
    _LOG.info(
        "%s: %d bars, %d coin segments, %d zero-volume bars dropped",
        interval,
        len(out),
        out["coin"].nunique(),
        n_zero,
    )
    return out[["time", "coin", "base", "close", "ret", "qvol", "is_survivor"]]


def find_stablecoins(
    daily: pd.DataFrame, *, band: float = 0.05, share: float = 0.9
) -> Set[str]:
    """
    Find dollar stablecoins: at least `share` of daily closes within `band`
    of $1 (docs/01). Their ~0 returns would make "low volatility" look
    like a factor.

    :param daily: long daily table from `load_long`
    :return: set of base assets
    """
    near = (daily["close"] - 1).abs() <= band
    frac = near.groupby(daily["base"], observed=True).mean()
    return set(frac[frac >= share].index)


@dataclasses.dataclass
class Panel:
    """
    Wide panels, one row per bar and one column per coin segment.
    """

    # Close carried forward over bars without trading (for signals).
    close: pd.DataFrame
    # Return realized in the bar; NaN when the coin did not trade.
    ret: pd.DataFrame
    # Dollar volume; 0 when the coin did not trade.
    qvol: pd.DataFrame
    # Universe membership at the close of each bar.
    eligible: Dict[str, pd.DataFrame]
    # Column -> True if its pair is listed on the download date.
    is_survivor: pd.Series


def _wide(long: pd.DataFrame, col: str, index: pd.DatetimeIndex) -> pd.DataFrame:
    """
    Put one column of the long table on a bar x coin grid.

    Uses direct array indexing instead of `pivot`: the hourly table has
    about 23 million rows and `pivot` needs several times that memory.

    :param long: long table with `time`, categorical `coin`, `col`
    :param col: column to spread
    :param index: full, regular time grid
    :return: bar x coin float32 frame, NaN where there is no bar
    """
    coins = long["coin"].cat.categories
    step = index[1] - index[0]
    rows = ((long["time"] - index[0]) // step).to_numpy()
    keep = (rows >= 0) & (rows < len(index))
    arr = np.full((len(index), len(coins)), np.nan, dtype="float32")
    codes = long["coin"].cat.codes.to_numpy()
    arr[rows[keep], codes[keep]] = long[col].to_numpy()[keep]
    return pd.DataFrame(arr, index=index, columns=coins)


def _ffill_within_life(close_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Carry the last close over bars without trading, but not past the last
    bar of the coin segment (a dead coin has no price afterwards).

    :param close_raw: bar x coin closes, NaN where there is no bar
    :return: filled closes
    """
    has = close_raw.notna().to_numpy()
    n = len(has)
    last_pos = n - 1 - has[::-1].argmax(axis=0)
    after_end = np.arange(n)[:, None] > last_pos[None, :]
    return close_raw.ffill().mask(after_end)


def daily_eligibility(
    close: pd.DataFrame,
    qvol: pd.DataFrame,
    traded: pd.DataFrame,
    is_survivor: pd.Series,
) -> Dict[str, pd.DataFrame]:
    """
    Universe rules of docs/01 on the daily grid.

    Eligible at day t: traded on day t, at least 30 days since the first
    bar of its segment, and 30-day average dollar volume >= $100,000
    (days without trading count as zero volume). `top100` keeps the 100
    eligible coins with the highest 30-day average.

    The survivor versions apply the same rules to listed-today coins only,
    so `surv_top100` ranks among survivors (what a study that downloads
    today's listed coins would do).

    :return: {"all", "top100", "surv_all", "surv_top100"} -> bool panel
    """
    first = close.notna().idxmax()
    age_days = (
        close.index.to_numpy()[:, None] - first.to_numpy()[None, :]
    ) / np.timedelta64(1, "D")
    adv = qvol.fillna(0).rolling(ADV_WINDOW_DAYS, min_periods=1).mean()
    elig = traded & (age_days >= MIN_AGE_DAYS) & (adv >= MIN_ADV_USD)
    surv = is_survivor.reindex(close.columns).fillna(False).to_numpy(bool)
    out = {}
    for prefix, mask in [("", None), ("surv_", surv)]:
        el = elig if mask is None else elig & mask[None, :]
        rank = adv.where(el).rank(axis=1, ascending=False, method="first")
        out[f"{prefix}all"] = el
        out[f"{prefix}top100"] = el & (rank <= TOP_N)
    return out


def build_daily(long: pd.DataFrame, exclude: Optional[Set[str]] = None) -> Panel:
    """
    Build the daily panel.

    :param long: long daily table from `load_long`
    :param exclude: base assets to drop (stablecoins)
    :return: panel
    """
    if exclude:
        long = long[~long["base"].isin(exclude)]
    long = long.assign(coin=long["coin"].cat.remove_unused_categories())
    index = pd.date_range(
        long["time"].min(), szbina.END - pd.Timedelta(1, "D"), freq="D"
    )
    close_raw = _wide(long, "close", index)
    traded = close_raw.notna()
    ret = _wide(long, "ret", index)
    qvol = _wide(long, "qvol", index)
    close = _ffill_within_life(close_raw)
    surv = (
        long.groupby("coin", observed=True)["is_survivor"]
        .first()
        .reindex(close.columns)
    )
    eligible = daily_eligibility(close, qvol, traded, surv)
    return Panel(close, ret, qvol, eligible, surv)


def build_hourly(
    long: pd.DataFrame, daily: Panel, exclude: Optional[Set[str]] = None
) -> Panel:
    """
    Build the hourly panel. Eligibility at hour h uses the daily rules as
    of the previous full UTC day (known at h) and requires a trade in
    hour h.

    :param long: long hourly table from `load_long`
    :param daily: daily panel (its eligibility is reused)
    :param exclude: base assets to drop (stablecoins)
    :return: panel
    """
    if exclude:
        long = long[~long["base"].isin(exclude)]
    long = long.assign(coin=long["coin"].cat.remove_unused_categories())
    index = pd.date_range(
        long["time"].min(), szbina.END - pd.Timedelta(1, "h"), freq="h"
    )
    close_raw = _wide(long, "close", index)
    traded = close_raw.notna()
    ret = _wide(long, "ret", index)
    qvol = _wide(long, "qvol", index)
    close = _ffill_within_life(close_raw)
    prev_day = index.floor("D") - pd.Timedelta(1, "D")
    missing = set(close.columns) - set(daily.close.columns)
    if missing:
        # Segments split only at hourly resolution have no daily
        # eligibility and are left out.
        _LOG.warning("Hourly segments not in daily panel: %s", sorted(missing))
    eligible = {}
    for name, el in daily.eligible.items():
        el_h = el.reindex(columns=close.columns, fill_value=False)
        el_h = el_h.reindex(prev_day, fill_value=False)
        el_h.index = index
        eligible[name] = el_h.fillna(False).astype(bool) & traded
    surv = (
        long.groupby("coin", observed=True)["is_survivor"]
        .first()
        .reindex(close.columns)
    )
    return Panel(close, ret, qvol, eligible, surv)
