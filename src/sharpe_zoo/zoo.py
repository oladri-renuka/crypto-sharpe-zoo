"""
The pre-registered strategy zoo (docs/01, "Strategy zoo") and the
portfolio engine that turns a signal into a return series.

Import as:

import sharpe_zoo.zoo as szzoo
"""

import dataclasses
import itertools
import logging
from typing import Dict, Iterator, List, Optional

import numpy as np
import pandas as pd

import sharpe_zoo.panel as szpane

_LOG = logging.getLogger(__name__)

# Transaction cost per unit of turnover (docs/01): Binance spot taker fee
# for a regular account, 0.10%.
COST_PER_TURNOVER = 0.001


@dataclasses.dataclass(frozen=True)
class Spec:
    """
    One strategy of the zoo. Every field is a parameter choice and the
    combination counts as one hypothesis.
    """

    family: str
    lookback: int
    holding: int
    universe: str
    # Number of quantiles for cross-sectional sorts; 0 for `TSM`.
    quantiles: int

    @property
    def freq(self) -> str:
        return "1h" if self.family == "HREV" else "1d"

    @property
    def name(self) -> str:
        q = f"_q{self.quantiles}" if self.quantiles else ""
        unit = "h" if self.freq == "1h" else "d"
        return (
            f"{self.family}_L{self.lookback}{unit}_H{self.holding}{unit}"
            f"_{self.universe}{q}"
        )


# Look-backs and holding periods of docs/01.
LOOKBACKS = {
    "MOM": [7, 14, 21, 28, 56, 91],
    "REV": [1, 2, 3, 5],
    "VLM": [7, 28],
    "VOL": [7, 28, 91],
    "TSM": [7, 14, 28, 56],
    "HREV": [1, 3, 6, 12, 24],
}
HOLDINGS = {"1d": [1, 7, 28], "1h": [1, 6, 24]}
UNIVERSES = ["all", "top100"]
QUANTILES = [5, 10]


def all_specs() -> List[Spec]:
    """
    Enumerate the 264 strategies of docs/01.

    :return: specs in a fixed order
    """
    specs = []
    for family, lbs in LOOKBACKS.items():
        freq = "1h" if family == "HREV" else "1d"
        qs = [0] if family == "TSM" else QUANTILES
        for lb, h, u, q in itertools.product(lbs, HOLDINGS[freq], UNIVERSES, qs):
            specs.append(Spec(family, lb, h, u, q))
    return specs


def compute_signal(
    family: str, lookback: int, panel: szpane.Panel
) -> pd.DataFrame:
    """
    Signal at the close of each bar, oriented so that "high" is long.

    Directions are those of docs/01: momentum long past winners, reversal
    long past losers, volume and volatility long the low ones.

    :param family: strategy family
    :param lookback: look-back in bars
    :param panel: daily or hourly panel
    :return: bar x coin signal (NaN where undefined)
    """
    close = panel.close
    if family in ("MOM", "TSM"):
        return close / close.shift(lookback) - 1
    if family in ("REV", "HREV"):
        return -(close / close.shift(lookback) - 1)
    if family == "VLM":
        vol = panel.qvol.fillna(0).rolling(lookback, min_periods=lookback)
        return -np.log(vol.mean().where(lambda x: x > 0))
    if family == "VOL":
        std = panel.ret.rolling(lookback, min_periods=lookback).std()
        return -std
    raise ValueError(f"Unknown family {family}")


def formation_weights(
    signal: pd.DataFrame,
    eligible: pd.DataFrame,
    quantiles: int,
) -> pd.DataFrame:
    """
    Weights of the portfolio formed at each bar's close.

    Cross-sectional (`quantiles` > 0): +1 dollar equally across the top
    quantile and -1 dollar across the bottom quantile of the signal among
    eligible coins. Time series (`quantiles` = 0): sign(signal) / N_t.
    No portfolio (all zeros) when fewer than `MIN_COINS` coins have a
    signal; such bars are flagged NaN in the first column of `n_valid`.

    :param signal: bar x coin signal
    :param eligible: bar x coin bool universe
    :param quantiles: number of quantiles, or 0 for time series
    :return: bar x coin weights, with an attribute-free float32 frame
    """
    s = signal.where(eligible)
    valid = s.notna()
    n = valid.sum(axis=1)
    ok = n >= szpane.MIN_COINS
    if quantiles == 0:
        w = np.sign(s).div(n, axis=0)
    else:
        pct = s.rank(axis=1, pct=True, method="average")
        long = pct > 1 - 1 / quantiles
        short = pct <= 1 / quantiles
        w = long.div(long.sum(axis=1), axis=0) - short.div(
            short.sum(axis=1), axis=0
        )
    w = w.where(valid, 0.0).where(ok, 0.0).astype("float32")
    w.attrs["n_valid"] = n
    return w


@dataclasses.dataclass
class StrategyReturns:
    """
    Per-bar returns of one strategy over its sample.
    """

    gross: pd.Series
    net: pd.Series
    turnover: pd.Series


def run_portfolio(
    weights: pd.DataFrame, ret: pd.DataFrame, holding: int
) -> Optional[StrategyReturns]:
    """
    Hold `holding` overlapping sub-portfolios (Jegadeesh, Titman 1993) and
    measure the return in every bar.

    The weight held during bar t+1 is the average of the weights formed at
    the closes of bars t-H+1 .. t. A coin that does not trade in a bar
    (halted or delisted) earns 0 in it. The sample starts H-1 bars after
    the first bar with a portfolio, so every sub-portfolio is in place.

    :param weights: formation weights from `formation_weights`
    :param ret: bar x coin returns
    :param holding: holding period H in bars
    :return: returns, or None if no portfolio was ever formed
    """
    n_valid = weights.attrs["n_valid"]
    formed = n_valid >= szpane.MIN_COINS
    if not formed.any():
        return None
    w_eff = weights.rolling(holding, min_periods=1).sum() / holding
    r_next = ret.shift(-1).fillna(0.0)
    gross = (w_eff * r_next).sum(axis=1)
    turnover = w_eff.diff().abs().sum(axis=1)
    turnover.iloc[0] = w_eff.iloc[0].abs().sum()
    first = formed.to_numpy().argmax() + holding - 1
    # The return of the portfolio held after bar t is realized in bar t+1;
    # index it by that bar. The last bar has no next return.
    gross = gross.shift(1).iloc[first + 1 :]
    turnover = turnover.shift(1).iloc[first + 1 :]
    net = gross - COST_PER_TURNOVER * turnover
    return StrategyReturns(
        gross.astype(float), net.astype(float), turnover.astype(float)
    )


def coin_level_cost(
    weights: pd.DataFrame,
    holding: int,
    cost_per_unit: pd.DataFrame,
    index: pd.Index,
) -> pd.Series:
    """
    Trading cost when each coin has its own cost per unit traded
    (docs/05, part B): sum over coins of |change in held weight| x cost.
    Uses the same held weights and timing as `run_portfolio`, and returns
    the cost on the bars of `index` (its `gross` index).

    :param weights: formation weights from `formation_weights`
    :param holding: holding period H in bars
    :param cost_per_unit: bar x coin cost of trading one unit (e.g.
        spread / 2 + fee), known at the trade
    :param index: bars on which the strategy's returns are measured
    :return: cost per bar
    """
    w_eff = weights.rolling(holding, min_periods=1).sum() / holding
    dw = w_eff.diff().abs()
    dw.iloc[0] = w_eff.iloc[0].abs()
    cost = (dw * cost_per_unit.reindex_like(dw)).sum(axis=1)
    # Charged in the bar after the trade, as in `run_portfolio`.
    return cost.shift(1).reindex(index)


def run_zoo(
    panels: Dict[str, szpane.Panel],
    specs: List[Spec],
    *,
    survivors_only: bool = False,
) -> Iterator[tuple]:
    """
    Run every strategy, computing each signal once.

    :param panels: {"1d": daily panel, "1h": hourly panel}
    :param specs: strategies to run
    :param survivors_only: keep only coins listed on the download date
    :return: yields (spec, StrategyReturns)
    """
    keyed: Dict[tuple, List[Spec]] = {}
    for sp in specs:
        keyed.setdefault((sp.family, sp.lookback), []).append(sp)
    for (family, lookback), group in keyed.items():
        freq = group[0].freq
        panel = panels[freq]
        signal = compute_signal(family, lookback, panel)
        for universe in sorted({sp.universe for sp in group}):
            key = f"surv_{universe}" if survivors_only else universe
            elig = panel.eligible[key]
            for q in sorted({sp.quantiles for sp in group}):
                w = formation_weights(signal, elig, q)
                for sp in group:
                    if sp.universe != universe or sp.quantiles != q:
                        continue
                    out = run_portfolio(w, panel.ret, sp.holding)
                    _LOG.info(
                        "%s: %s bars",
                        sp.name,
                        0 if out is None else len(out.gross),
                    )
                    yield sp, out
