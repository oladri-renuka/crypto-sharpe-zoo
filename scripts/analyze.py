"""
Run every test of docs/01 on the saved strategy returns.

For each universe (all coins, survivors only) and cost setting (gross,
net of 10 bp): per-strategy tests 1 to 4, the multiple-testing
corrections, and the joint bootstrap tests. Writes results/ CSV files.

Usage: python scripts/analyze.py [--reps 2000]
"""

import argparse
import concurrent.futures
import logging
import math
import pathlib
import zlib
from typing import Dict

import numpy as np
import pandas as pd
import scipy.stats

import sharpe_zoo.multitest as szmult
import sharpe_zoo.sharpe as szshar

ROOT = pathlib.Path(__file__).resolve().parents[1]
_LOG = logging.getLogger("analyze")
# One-sided level matching |t| > 1.96 (docs/01, C2).
ALPHA_1S = 0.025
BARS_PER_YEAR = {"1d": 365, "1h": 365 * 24}
# docs/01 C1: true-strategy SR for the posterior FDR, daily units.
SR1_DAILY = 1 / math.sqrt(365)


def test_one(args: tuple) -> Dict:
    """
    Tests 1 to 4 of docs/01 for one strategy.

    :param args: (name, freq, returns array, n bootstrap resamples)
    :return: one row of results
    """
    name, freq, r, n_reps = args
    m = szshar.get_moments(r)
    g = szshar.fit_garch(r)
    var_g = szshar.sr_variance_garch(m.sr, m.T, skew=m.skew, g=g)
    block = szshar.block_length(r)
    # crc32, not hash(): str hashes change between Python processes.
    seed = zlib.crc32(name.encode())
    row = {
        "strategy": name,
        "freq": freq,
        "T": m.T,
        "sr": m.sr,
        "sr_ann": m.sr * math.sqrt(BARS_PER_YEAR[freq]),
        "mean_ann": m.mean * BARS_PER_YEAR[freq],
        "skew": m.skew,
        "kurt": m.kurt,
        "rho": m.rho,
        "t_naive": szshar.naive_t(m),
        "p_naive": float(scipy.stats.norm.sf(szshar.naive_t(m))),
        "p_ldp": szshar.p_value_ldp(m, at="estimate"),
        "p_ldp_null": szshar.p_value_ldp(m, at="null"),
        "garch_alpha": g.alpha,
        "garch_beta": g.beta,
        "garch_kappa": g.kappa,
        "garch_D": g.D,
        "garch_converged": g.converged,
        "p_garch": szshar.p_one_sided(m.sr, 0.0, var_g)
        if var_g == var_g
        else np.nan,
        "block": block,
        "p_boot": szshar.p_value_bootstrap(
            r, n_reps=n_reps, seed=seed, block=block
        ),
        # Same resamples (same seed); docs/01 C3.
        "p_boot_se": szshar.p_value_bootstrap(
            r, n_reps=n_reps, seed=seed, block=block, kind="se"
        ),
    }
    return row


def load_returns(tag: str, kind: str) -> Dict[str, pd.DataFrame]:
    """
    Load the saved returns of one universe and cost setting.
    """
    out = {}
    for freq in ["1d", "1h"]:
        path = ROOT / "data" / "returns" / f"{tag}_{freq}_{kind}.parquet"
        if path.exists():
            out[freq] = pd.read_parquet(path)
    return out


def to_daily_grid(rets: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Put every strategy on one UTC-day grid (docs/01, C1): hourly returns
    summed by day; 0 before a strategy's first return.
    """
    frames = []
    if "1d" in rets:
        frames.append(rets["1d"])
    if "1h" in rets:
        h = rets["1h"]
        frames.append(h.groupby(h.index.floor("D")).sum(min_count=1))
    daily = pd.concat(frames, axis=1)
    return daily.fillna(0.0)


def joint_tests(daily: pd.DataFrame, n_reps: int) -> Dict:
    """
    Reality Check, SPA, Romano-Wolf, DSR and effective number of trials on
    the daily grid.
    """
    blocks = [szshar.block_length(daily[c].to_numpy()) for c in daily]
    block = float(np.median(blocks))
    bt = szmult.bootstrap_tests(daily, block=block, n_reps=n_reps)
    sr = daily.mean() / daily.std(ddof=1)
    best = sr.idxmax()
    m_best = szshar.get_moments(daily[best].to_numpy())
    C = np.corrcoef(daily.to_numpy().T)
    k_eff = szshar.effective_rank(C)
    v = float(sr.var(ddof=1))
    return {
        "joint_block": block,
        "reality_check_p": bt.reality_check_p,
        "spa_p": bt.spa_p,
        "stepm_count": len(bt.stepm),
        "stepm": ";".join(map(str, bt.stepm)),
        "best": best,
        "best_sr_ann_daily": float(sr[best] * math.sqrt(365)),
        "sr_var_daily": v,
        "k_eff": k_eff,
        "dsr_k_all": szshar.deflated_sr(m_best, len(sr), v),
        "dsr_k_eff": szshar.deflated_sr(m_best, k_eff, v),
        "emax_sr_ann_k_all": szshar.expected_max_sr(len(sr), v) * math.sqrt(365),
        "emax_sr_ann_k_eff": szshar.expected_max_sr(k_eff, v) * math.sqrt(365),
    }


def posterior_fdr(daily: pd.DataFrame, pi0: float) -> pd.DataFrame:
    """
    oFDR of each strategy on the daily grid for the docs/01 priors.
    """
    rows = {}
    priors = {"p05": 0.05, "p10": 0.10, "p25": 0.25, "storey": 1 - pi0}
    for c in daily:
        m = szshar.get_moments(daily[c].to_numpy())
        rows[c] = {
            f"ofdr_{k}": (
                szshar.ofdr(
                    m.sr,
                    m.T,
                    sr1=SR1_DAILY,
                    p_h1=p,
                    skew=m.skew,
                    kurt=m.kurt,
                    rho=m.rho,
                )
                if p > 0
                else 1.0
            )
            for k, p in priors.items()
        }
    return pd.DataFrame(rows).T


def analyze_set(tag: str, kind: str, n_reps: int, pool) -> tuple:
    """
    All tests for one universe and cost setting.
    """
    rets = load_returns(tag, kind)
    jobs = []
    for freq, df in rets.items():
        for c in df.columns:
            r = df[c].dropna().to_numpy()
            jobs.append((c, freq, r, n_reps))
    rows = list(pool.map(test_one, jobs, chunksize=1))
    tab = pd.DataFrame(rows).set_index("strategy")
    tab["family"] = [s.split("_")[0] for s in tab.index]
    tab["pass_naive"] = tab["p_naive"] < ALPHA_1S
    tab["p_boot_raw"] = tab["p_boot"] < ALPHA_1S
    # docs/01 C3: the percentile bootstrap p-value has a floor of
    # 1 / (reps + 1), so corrections use the bootstrap-SE version.
    for col in ["p_naive", "p_ldp", "p_ldp_null", "p_garch", "p_boot_se"]:
        adj = szmult.adjust(tab[col])
        tab[f"{col}_bh"] = adj["fdr_bh"]
        tab[f"{col}_by"] = adj["fdr_by"]
        tab[f"{col}_holm"] = adj["holm"]
        tab[f"{col}_raw"] = tab[col] < ALPHA_1S
    # Looser BH at 5% on one-sided p-values (docs/01, C2).
    tab["p_ldp_bh5"] = szmult.adjust(tab["p_ldp"], alpha=0.10)["fdr_bh"]
    daily = to_daily_grid(rets)
    joint = joint_tests(daily, n_reps)
    tab["stepm"] = tab.index.isin(joint["stepm"].split(";"))
    pi0 = szshar.storey_pi0(tab["p_ldp"].dropna())
    tab = tab.join(posterior_fdr(daily, pi0))
    summary = {
        "set": f"{tag}_{kind}",
        "N": len(tab),
        "X_naive": int(tab["pass_naive"].sum()),
        "naive_bh": int(tab["p_naive_bh"].sum()),
        # Harvey, Liu, Zhu (2016) hurdle, for reference.
        "naive_t3": int((tab["t_naive"] > 3).sum()),
        "ldp_raw": int(tab["p_ldp_raw"].sum()),
        "ldp_null_raw": int(tab["p_ldp_null_raw"].sum()),
        "garch_raw": int(tab["p_garch_raw"].sum()),
        "boot_raw": int(tab["p_boot_raw"].sum()),
        "Y_ldp_bh": int(tab["p_ldp_bh"].sum()),
        "ldp_bh5": int(tab["p_ldp_bh5"].sum()),
        "ldp_by": int(tab["p_ldp_by"].sum()),
        "ldp_holm": int(tab["p_ldp_holm"].sum()),
        "garch_bh": int(tab["p_garch_bh"].sum()),
        "boot_se_raw": int(tab["p_boot_se_raw"].sum()),
        "boot_se_bh": int(tab["p_boot_se_bh"].sum()),
        "boot_se_holm": int(tab["p_boot_se_holm"].sum()),
        "n_garch_D_le0": int((tab["garch_D"] <= 0).sum()),
        "n_garch_D_le0_1h": int(
            ((tab["garch_D"] <= 0) & (tab["freq"] == "1h")).sum()
        ),
        "n_1h": int((tab["freq"] == "1h").sum()),
        "pi0_storey": pi0,
        **{k: v for k, v in joint.items() if k != "stepm"},
    }
    return tab, summary


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2000)
    args = ap.parse_args()
    res_dir = ROOT / "results"
    summaries = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
        for tag in ["all", "surv"]:
            for kind in ["gross", "net"]:
                _LOG.info("Analyzing %s %s", tag, kind)
                tab, summ = analyze_set(tag, kind, args.reps, pool)
                tab.to_csv(res_dir / f"tests_{tag}_{kind}.csv")
                summaries.append(summ)
                _LOG.info("%s", summ)
    pd.DataFrame(summaries).set_index("set").T.to_csv(res_dir / "summary.csv")


if __name__ == "__main__":
    main()
