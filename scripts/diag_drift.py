"""
Diagnostic, not pre-registered: does the hourly reversal edge drift over
time, and how much long memory does that create in its daily returns?

For `HREV_L1h_H1h_all_q5` (gross, summed to UTC days): mean and SR by
year, variance ratios Var(k-day sum) / (k Var(day)), autocorrelations.

Usage: python scripts/diag_drift.py
"""

import math
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
STRATEGY = "HREV_L1h_H1h_all_q5"


def main() -> None:
    h = pd.read_parquet(ROOT / "data" / "returns" / "all_1h_gross.parquet")
    x = h[STRATEGY].dropna()
    x = x.groupby(x.index.floor("D")).sum()
    g = x.groupby(x.index.year)
    by_year = pd.DataFrame(
        {
            "mean_bp_per_day": g.mean() * 1e4,
            "sr_ann": g.mean() / g.std() * math.sqrt(365),
        }
    )
    xc = x - x.mean()
    vr = {}
    for k in [1, 5, 20, 60, 120]:
        s = xc.rolling(k).sum()[k - 1 :: k]
        vr[f"vr_{k}"] = s.var() / (k * xc.var())
    acf = {f"acf_{lag}": xc.autocorr(lag) for lag in range(1, 6)}
    by_year.to_csv(ROOT / "results" / "diag_drift_by_year.csv")
    pd.Series({**vr, **acf}).to_csv(ROOT / "results" / "diag_drift_memory.csv")
    print(by_year.round(2))
    print(pd.Series({**vr, **acf}).round(3))


if __name__ == "__main__":
    main()
