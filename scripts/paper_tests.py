"""
Tests from the full texts of the 2026 papers, added after the results
(docs/01, C5; not pre-registered):

1. Newey-West Sharpe test (López de Prado and Porcu 2026, eq. 10).
2. Fractional Sharpe test (López de Prado, Porcu, Zoonekynd, Engle 2026,
   Section 6) on the paper's grid p in {1.25, 1.5, 1.75, 2}, and at one
   common p chosen by the paper's rule: below half the smallest Hill tail
   index over the strategies, with a margin of 0.5.
3. Selected-strategy search-adjusted FDR (López de Prado and Fabozzi
   2026, Section 7) for the strategy with the highest Newey-West z, over
   a stated model set (eq. 51).

Usage: python scripts/paper_tests.py
"""

import concurrent.futures
import itertools
import logging
import math
import pathlib

import numpy as np
import pandas as pd

import sharpe_zoo.multitest as szmult
import sharpe_zoo.sfdr as szsfdr
import sharpe_zoo.sharpe as szshar

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
_LOG = logging.getLogger("paper_tests")
P_GRID = [1.25, 1.5, 1.75, 2.0]
ALPHA_1S = 0.025
# Model set for the search-adjusted FDR (eq. 51), same as docs/05.
PI0S = [0.5, 0.75, 0.9]
SR1_ANN = [0.5, 1.0]


def test_one(args: tuple) -> dict:
    """
    Newey-West, fractional and tail-index results for one strategy.
    """
    name, r = args
    z_h, p_h, V = szshar.p_value_hac(r)
    row = {
        "strategy": name,
        "T": len(r),
        "z_hac": z_h,
        "p_hac": p_h,
        "V_hac": V,
        "tail_index": szshar.hill_tail_index(r),
    }
    for p in P_GRID:
        sr_p, z_p, pv = szshar.p_value_fractional(r, p)
        row[f"z_frac_{p}"] = z_p
        row[f"p_frac_{p}"] = pv
    return row


def run_set(tag: str, kind: str, pool) -> pd.DataFrame:
    """
    Per-strategy tests for one universe and cost setting.
    """
    jobs = []
    for freq in ["1d", "1h"]:
        df = pd.read_parquet(
            ROOT / "data" / "returns" / f"{tag}_{freq}_{kind}.parquet"
        )
        jobs += [(c, df[c].dropna().to_numpy()) for c in df]
    tab = pd.DataFrame(pool.map(test_one, jobs, chunksize=2)).set_index(
        "strategy"
    )
    tab["family"] = [s.split("_")[0] for s in tab.index]
    return tab


def common_p(tail_min: float, margin: float = 0.5) -> float:
    """
    The paper's rule: one p for all strategies with 2p <= tail_min -
    margin; the largest grid value that satisfies it, else the smallest.
    """
    ok = [p for p in P_GRID if 2 * p <= tail_min - margin]
    return max(ok) if ok else P_GRID[0]


def selected_sfdr(tab: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """
    Null probability of the strategy with the highest Newey-West z, over
    the model set of docs/05.
    """
    best = tab["z_hac"].idxmax()
    z = float(tab.loc[best, "z_hac"])
    T = int(tab.loc[best, "T"])
    C = np.corrcoef(daily.to_numpy().T)
    k_eff = szshar.effective_rank(C)
    rho = float(C[np.triu_indices_from(C, 1)].mean())
    # Days in the best strategy's sample; hourly strategies use hours.
    rows = []
    for K, pi0, sr1 in itertools.product(
        [len(tab), round(k_eff)], PI0S, SR1_ANN
    ):
        bars = 365 if T < 20000 else 365 * 24
        delta = sr1 / math.sqrt(bars) * math.sqrt(T)
        rows.append(
            {
                "best": best,
                "z": z,
                "K": K,
                "pi0": pi0,
                "sr1_ann": sr1,
                "delta": delta,
                "rho_mean": rho,
                "q_indep": szsfdr.q_independent(z, K, pi0, delta),
                "r_indep": szsfdr.r_independent(z, pi0, delta),
                "q_shared": szsfdr.q_shared(z, K, pi0, delta, 0.0),
                "q_shared_rho": szsfdr.q_shared(z, K, pi0, delta, max(rho, 0.0)),
                "r_shared": szsfdr.r_shared(z, K, pi0, delta),
                "c10_shared_rho": szsfdr.threshold(
                    lambda c: szsfdr.q_shared(c, K, pi0, delta, max(rho, 0.0)),
                    0.10,
                ),
                "c10_indep": szsfdr.threshold(
                    lambda c: szsfdr.q_independent(c, K, pi0, delta), 0.10
                ),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    summary = {}
    with concurrent.futures.ProcessPoolExecutor(8) as pool:
        for tag, kind in itertools.product(["all", "surv"], ["gross", "net"]):
            tab = run_set(tag, kind, pool)
            p_star = common_p(float(tab["tail_index"].min()))
            for col in ["p_hac"] + [f"p_frac_{p}" for p in P_GRID]:
                adj = szmult.adjust(tab[col])
                tab[f"{col}_raw"] = tab[col] < ALPHA_1S
                tab[f"{col}_bh"] = adj["fdr_bh"]
                tab[f"{col}_holm"] = adj["holm"]
            tab.to_csv(RES / f"paper_tests_{tag}_{kind}.csv")
            d = pd.read_parquet(
                ROOT / "data" / "returns" / f"{tag}_1d_{kind}.parquet"
            )
            h = pd.read_parquet(
                ROOT / "data" / "returns" / f"{tag}_1h_{kind}.parquet"
            )
            daily = pd.concat(
                [d, h.groupby(h.index.floor("D")).sum(min_count=1)], axis=1
            ).fillna(0.0)
            sf = selected_sfdr(tab, daily)
            sf.to_csv(RES / f"sfdr_{tag}_{kind}.csv", index=False)
            s = {
                "tail_index_min": float(tab["tail_index"].min()),
                "tail_index_median": float(tab["tail_index"].median()),
                "share_tail_below_4": float((tab["tail_index"] < 4).mean()),
                "common_p": p_star,
            }
            for col in ["p_hac"] + [f"p_frac_{p}" for p in P_GRID]:
                for suf in ["raw", "bh", "holm"]:
                    s[f"{col}_{suf}"] = int(tab[f"{col}_{suf}"].sum())
            s["sfdr_best"] = sf["best"].iloc[0]
            s["sfdr_best_z"] = float(sf["z"].iloc[0])
            for c in [
                "q_indep",
                "r_indep",
                "q_shared",
                "q_shared_rho",
                "r_shared",
            ]:
                s[f"{c}_min"] = float(sf[c].min())
                s[f"{c}_max"] = float(sf[c].max())
            s["c10_sup"] = float(sf[["c10_shared_rho", "c10_indep"]].max().max())
            s["n_z_above_c10_sup"] = int((tab["z_hac"] >= s["c10_sup"]).sum())
            summary[f"{tag}_{kind}"] = s
            _LOG.info("%s %s: %s", tag, kind, s)
    pd.DataFrame(summary).to_csv(RES / "paper_tests_summary.csv")


if __name__ == "__main__":
    main()
