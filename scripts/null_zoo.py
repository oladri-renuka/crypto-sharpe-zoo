"""
False-positive rate of each test on zoos where every true SR is zero.

Not pre-registered: a check of the tests, run after the main analysis.

Each strategy's daily returns (all coins, gross) are demeaned, so every
true SR is exactly 0. Joint stationary-bootstrap resamples (same rows for
all strategies) keep the real tails, volatility clustering, serial
correlation and the correlation between strategies. On each simulated
zoo the naive test and the 2025 test are run alone and with BH and Holm.
GARCH and per-strategy bootstrap tests are left out (264 fits per zoo).

Usage: python scripts/null_zoo.py [--n-zoos 500]
"""

import argparse
import logging
import pathlib

import numpy as np
import pandas as pd
import scipy.stats

import sharpe_zoo.multitest as szmult
import sharpe_zoo.sharpe as szshar

ROOT = pathlib.Path(__file__).resolve().parents[1]
_LOG = logging.getLogger("null_zoo")
ALPHA_1S = 0.025


def daily_grid(tag: str, kind: str) -> pd.DataFrame:
    """
    Same daily grid as scripts/analyze.py (docs/01, C1).
    """
    d = pd.read_parquet(ROOT / "data" / "returns" / f"{tag}_1d_{kind}.parquet")
    h = pd.read_parquet(ROOT / "data" / "returns" / f"{tag}_1h_{kind}.parquet")
    h = h.groupby(h.index.floor("D")).sum(min_count=1)
    return pd.concat([d, h], axis=1).fillna(0.0)


def p_values(x: np.ndarray) -> tuple:
    """
    Naive and 2025 (Wald) one-sided p-values for each column of x.
    """
    T = x.shape[0]
    mean = x.mean(axis=0)
    std = x.std(axis=0, ddof=1)
    sr = mean / std
    p_naive = scipy.stats.norm.sf(sr * np.sqrt(T))
    skew = scipy.stats.skew(x, axis=0)
    kurt = scipy.stats.kurtosis(x, axis=0, fisher=False)
    xc = x - mean
    rho = (xc[1:] * xc[:-1]).sum(axis=0) / (xc**2).sum(axis=0)
    var = np.array(
        [
            szshar.sr_variance(s, T, skew=g3, kurt=g4, rho=r)
            for s, g3, g4, r in zip(sr, skew, kurt, rho)
        ]
    )
    p_ldp = scipy.stats.norm.sf(sr / np.sqrt(var))
    return p_naive, p_ldp


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-zoos", type=int, default=500)
    args = ap.parse_args()
    daily = daily_grid("all", "gross")
    x0 = (daily - daily.mean()).to_numpy()
    T, N = x0.shape
    block = float(np.median([szshar.block_length(x0[:, j]) for j in range(N)]))
    _LOG.info("T=%d N=%d block=%.1f", T, N, block)
    rng = np.random.default_rng(2026)
    rows = []
    # Per-strategy count of single-test false positives across zoos.
    hits = {"naive": np.zeros(N), "ldp": np.zeros(N)}
    for i in range(args.n_zoos):
        idx = szshar.stationary_bootstrap_indices(T, 1, block, rng)[0]
        x = x0[idx]
        p_naive, p_ldp = p_values(x)
        row = {"zoo": i}
        for name, p in [("naive", p_naive), ("ldp", p_ldp)]:
            adj = szmult.adjust(pd.Series(p))
            row[f"{name}_raw"] = int((p < ALPHA_1S).sum())
            hits[name] += p < ALPHA_1S
            row[f"{name}_bh"] = int(adj["fdr_bh"].sum())
            row[f"{name}_holm"] = int(adj["holm"].sum())
        rows.append(row)
        if i % 50 == 0:
            _LOG.info("zoo %d: %s", i, row)
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    df.to_csv(out / "null_zoo.csv", index=False)
    summ = pd.DataFrame(
        {
            "mean_false_positives": df.drop(columns="zoo").mean(),
            "share_zoos_with_any": (df.drop(columns="zoo") > 0).mean(),
            "p95_false_positives": df.drop(columns="zoo").quantile(0.95),
        }
    )
    summ.loc["expected_raw_if_exact"] = [N * ALPHA_1S, np.nan, np.nan]
    summ.to_csv(out / "null_zoo_summary.csv")
    per = pd.DataFrame(
        {f"size_{k}": v / args.n_zoos for k, v in hits.items()},
        index=daily.columns,
    )
    per.index.name = "strategy"
    per.to_csv(out / "null_zoo_per_strategy.csv")
    _LOG.info("\n%s", summ)


if __name__ == "__main__":
    main()
