"""
Compare every CSV in results/ with the same file from the Docker run in
results_docker/: same rows, same columns, numbers equal to a relative
tolerance.

Usage: python scripts/compare_results.py [--rtol 1e-9]
"""

import argparse
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]


def compare(a: pd.DataFrame, b: pd.DataFrame, rtol: float) -> str:
    """
    Return "" if the two tables match, else a short reason.
    """
    if a.shape != b.shape:
        return f"shape {a.shape} vs {b.shape}"
    if list(a.columns) != list(b.columns):
        return "columns differ"
    for col in a.columns:
        x, y = a[col], b[col]
        xn = pd.to_numeric(x, errors="coerce")
        yn = pd.to_numeric(y, errors="coerce")
        if xn.notna().all() == x.notna().all() and xn.notna().any():
            if not np.allclose(xn, yn, rtol=rtol, atol=1e-12, equal_nan=True):
                d = np.nanmax(np.abs(xn - yn) / np.maximum(np.abs(xn), 1e-12))
                return f"{col}: max relative difference {d:.2e}"
        else:
            # Mixed columns (numbers and names, as in summary tables):
            # numbers compared numerically, text exactly, cell by cell.
            for u, v in zip(x, y):
                fu = pd.to_numeric(pd.Series([u]), errors="coerce").iloc[0]
                fv = pd.to_numeric(pd.Series([v]), errors="coerce").iloc[0]
                if pd.notna(fu) and pd.notna(fv):
                    if not np.isclose(fu, fv, rtol=rtol, atol=1e-12):
                        return f"{col}: {u} vs {v}"
                elif str(u) != str(v):
                    return f"{col}: text {u} vs {v}"
    return ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rtol", type=float, default=1e-9)
    args = ap.parse_args()
    local = ROOT / "results"
    docker = ROOT / "results_docker"
    n_ok = 0
    for path in sorted(local.glob("*.csv")):
        other = docker / path.name
        if not other.exists():
            print(f"MISSING in Docker run: {path.name}")
            continue
        reason = compare(pd.read_csv(path), pd.read_csv(other), args.rtol)
        if reason:
            print(f"DIFFERS {path.name}: {reason}")
        else:
            n_ok += 1
    print(f"{n_ok} of {len(list(local.glob('*.csv')))} files identical")


if __name__ == "__main__":
    main()
