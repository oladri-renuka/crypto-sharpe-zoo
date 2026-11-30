"""
Diagnostic, not pre-registered: deflated Sharpe ratio of the best daily
strategy when the hourly `HREV` family is left out.

The DSR benchmark grows with the spread of SRs across the trials. HREV's
SRs (+21 gross to -4 net, annualized) dominate that spread, so the
pre-registered DSR mostly measures HREV. This recomputes it on the 204
daily strategies.

Usage: python scripts/diag_dsr.py
"""

import math
import pathlib

import numpy as np
import pandas as pd

import sharpe_zoo.sharpe as szshar

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    rows = []
    for tag in ["all", "surv"]:
        for kind in ["gross", "net"]:
            path = ROOT / "data" / "returns" / f"{tag}_1d_{kind}.parquet"
            d = pd.read_parquet(path).fillna(0.0)
            sr = d.mean() / d.std(ddof=1)
            best = sr.idxmax()
            m = szshar.get_moments(d[best].to_numpy())
            v = float(sr.var(ddof=1))
            k_eff = szshar.effective_rank(np.corrcoef(d.to_numpy().T))
            rows.append(
                {
                    "set": f"{tag}_{kind}",
                    "n_trials": len(sr),
                    "k_eff": k_eff,
                    "best": best,
                    "best_sr_ann": sr[best] * math.sqrt(365),
                    "emax_sr_ann_k_all": szshar.expected_max_sr(len(sr), v)
                    * math.sqrt(365),
                    "emax_sr_ann_k_eff": szshar.expected_max_sr(k_eff, v)
                    * math.sqrt(365),
                    "dsr_k_all": szshar.deflated_sr(m, len(sr), v),
                    "dsr_k_eff": szshar.deflated_sr(m, k_eff, v),
                }
            )
    out = pd.DataFrame(rows).set_index("set")
    out.to_csv(ROOT / "results" / "diag_dsr_daily.csv")
    print(out.round(3).T)


if __name__ == "__main__":
    main()
