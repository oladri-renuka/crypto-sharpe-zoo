"""
Diagnostic, not pre-registered: break-even cost of each strategy, the
cost per unit of turnover at which its mean return is zero
(gross mean return / mean turnover).

Usage: python scripts/diag_breakeven.py
"""

import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    parts = []
    for tag in ["all", "surv"]:
        for freq in ["1d", "1h"]:
            ret_dir = ROOT / "data" / "returns"
            g = pd.read_parquet(ret_dir / f"{tag}_{freq}_gross.parquet")
            t = pd.read_parquet(ret_dir / f"{tag}_{freq}_turnover.parquet")
            parts.append(
                pd.DataFrame(
                    {
                        "tag": tag,
                        "breakeven_bp": g.mean() / t.mean() * 1e4,
                        "turnover_per_bar": t.mean(),
                        "gross_bp_per_bar": g.mean() * 1e4,
                    }
                )
            )
    out = pd.concat(parts)
    out.index.name = "strategy"
    out.to_csv(ROOT / "results" / "breakeven_costs.csv")
    alls = out[out["tag"] == "all"]
    fam = [s.split("_")[0] + "_" + s.split("_")[2] for s in alls.index]
    print(alls.groupby(fam).median(numeric_only=True).round(1))


if __name__ == "__main__":
    main()
