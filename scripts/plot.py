"""
Figures for REPORT.md, from results/*.csv.

Colors: reference palette of the dataviz method, categorical slot 1
(blue, all coins) and slot 2 (orange, survivors only); text in neutral
ink, never the series color.

Usage: python scripts/plot.py
"""

import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
INK = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e4e3df"
SURFACE = "#fcfcfb"

plt.rcParams.update(
    {
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK2,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "text.color": INK,
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)

# Rows of the funnel figure: label -> summary.csv row.
FUNNEL = [
    ("Naive t > 1.96", "X_naive"),
    ("2025 test (tails, autocorrelation)", "ldp_raw"),
    ("GARCH formula (22)", "garch_raw"),
    ("Bootstrap", "boot_raw"),
    ("Naive t > 3 (Harvey et al.)", "naive_t3"),
    ("2025 test + BH (Y)", "Y_ldp_bh"),
    ("2025 test + BY", "ldp_by"),
    ("2025 test + Holm", "ldp_holm"),
    ("Romano-Wolf step-down", "stepm_count"),
]


def funnel(summary: pd.DataFrame, kind: str) -> None:
    """
    Strategies passing each test, all coins vs survivors only.
    """
    labels = [lab for lab, _ in FUNNEL]
    a = [int(float(summary.loc[k, f"all_{kind}"])) for _, k in FUNNEL]
    s = [int(float(summary.loc[k, f"surv_{kind}"])) for _, k in FUNNEL]
    n = int(float(summary.loc["N", f"all_{kind}"]))
    y = np.arange(len(labels))
    h = 0.36
    fig, ax = plt.subplots(figsize=(7.0, 4.2), layout="constrained")
    ax.barh(y - h / 2 - 0.01, a, h, color=BLUE, label="All coins (with dead)")
    ax.barh(y + h / 2 + 0.01, s, h, color=ORANGE, label="Survivors only")
    for yi, v in zip(y, a):
        ax.text(v + 1, yi - h / 2, str(v), va="center", fontsize=8, color=INK)
    for yi, v in zip(y, s):
        ax.text(v + 1, yi + h / 2, str(v), va="center", fontsize=8, color=INK2)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel(f"Strategies that pass, out of {n}")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right")
    title = "gross returns" if kind == "gross" else "after 10 bp costs"
    ax.set_title(f"How many strategies pass each test ({title})", loc="left")
    fig.savefig(RES / f"fig_funnel_{kind}.png", dpi=200)
    plt.close(fig)


def sr_by_family() -> None:
    """
    Mean annualized SR per family, all coins vs survivors (gross).
    """
    a = pd.read_csv(RES / "tests_all_gross.csv", index_col=0)
    s = pd.read_csv(RES / "tests_surv_gross.csv", index_col=0)
    fam = ["MOM", "REV", "VLM", "VOL", "TSM", "HREV"]
    ma = a.groupby("family")["sr_ann"].mean().reindex(fam)
    ms = s.groupby("family")["sr_ann"].mean().reindex(fam)
    y = np.arange(len(fam))
    fig, ax = plt.subplots(figsize=(6.0, 3.2), layout="constrained")
    ax.hlines(y, ma, ms, color=GRID, linewidth=2)
    ax.scatter(
        ma,
        y,
        s=40,
        color=BLUE,
        zorder=3,
        label="All coins (with dead)",
        edgecolor=SURFACE,
        linewidth=1.5,
    )
    ax.scatter(
        ms,
        y,
        s=40,
        color=ORANGE,
        zorder=3,
        label="Survivors only",
        edgecolor=SURFACE,
        linewidth=1.5,
    )
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.set_yticks(y, fam)
    ax.invert_yaxis()
    ax.set_xlabel("Mean annualized Sharpe ratio of the family's strategies")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="best")
    ax.set_title("Sharpe ratio by family, gross", loc="left")
    fig.savefig(RES / "fig_sr_by_family.png", dpi=200)
    plt.close(fig)


def null_zoo() -> None:
    """
    False positives per null zoo for each test.
    """
    path = RES / "null_zoo_summary.csv"
    if not path.exists():
        return
    summ = pd.read_csv(path, index_col=0)
    rows = [
        ("Naive t > 1.96", "naive_raw"),
        ("2025 test", "ldp_raw"),
        ("Naive + BH", "naive_bh"),
        ("2025 test + BH", "ldp_bh"),
        ("Naive + Holm", "naive_holm"),
        ("2025 test + Holm", "ldp_holm"),
    ]
    vals = [summ.loc[k, "mean_false_positives"] for _, k in rows]
    exp = summ.loc["expected_raw_if_exact", "mean_false_positives"]
    y = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(6.0, 3.0), layout="constrained")
    ax.barh(y, vals, 0.55, color=BLUE)
    for yi, v in zip(y, vals):
        ax.text(v + 0.1, yi, f"{v:.1f}", va="center", fontsize=8, color=INK)
    ax.axvline(exp, color=INK2, linewidth=1, linestyle=":")
    ax.text(
        exp,
        len(rows) - 0.4,
        f" {exp:.1f}: single test, if exact",
        fontsize=8,
        color=INK2,
        va="bottom",
    )
    ax.set_yticks(y, [lab for lab, _ in rows])
    ax.invert_yaxis()
    ax.set_xlabel("Average false discoveries per zoo (every true SR = 0)")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(
        "False positives on null zoos built from the real returns\n"
        "(with BH or Holm the target is close to 0)",
        loc="left",
    )
    fig.savefig(RES / "fig_null_zoo.png", dpi=200)
    plt.close(fig)


def validation() -> None:
    """
    The 12 strategies that pass Romano-Wolf after costs on Binance: net SR
    at 10 bp, with real spread costs, and on Coinbase at 10 bp.
    """
    path = RES / "coinbase_twelve.csv"
    if not path.exists():
        return
    cb = pd.read_csv(path, index_col=0)
    sp = pd.read_csv(RES / "spread_costs.csv", index_col=[0, 1]).loc["all"]
    cb = cb.sort_values("sr_binance")
    y = np.arange(len(cb))
    GREEN = "#1baf7a"
    fig, ax = plt.subplots(figsize=(7.0, 4.4), layout="constrained")
    ax.hlines(
        y,
        0,
        cb[["sr_binance", "sr_coinbase"]].max(axis=1),
        color=GRID,
        linewidth=1,
    )
    ax.scatter(
        cb["sr_binance"],
        y,
        s=42,
        color=BLUE,
        zorder=3,
        edgecolor=SURFACE,
        linewidth=1.5,
        label="Binance, 10 bp",
    )
    ax.scatter(
        sp.loc[cb.index, "sr_ann_spread"],
        y,
        s=42,
        color=GREEN,
        zorder=3,
        edgecolor=SURFACE,
        linewidth=1.5,
        marker="s",
        label="Binance, real spreads + 10 bp",
    )
    ax.scatter(
        cb["sr_coinbase"],
        y,
        s=42,
        color=ORANGE,
        zorder=3,
        edgecolor=SURFACE,
        linewidth=1.5,
        marker="D",
        label="Coinbase, 10 bp",
    )
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.set_yticks(y, cb.index)
    ax.set_xlabel("Net annualized Sharpe ratio")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.4, -0.12),
        ncol=3,
        fontsize=8,
    )
    ax.set_title(
        "The 12 survivors: real spread costs and a second exchange", loc="left"
    )
    fig.savefig(RES / "fig_validation.png", dpi=200)
    plt.close(fig)


def main() -> None:
    summary = pd.read_csv(RES / "summary.csv", index_col=0)
    for kind in ["gross", "net"]:
        funnel(summary, kind)
    sr_by_family()
    null_zoo()
    validation()


if __name__ == "__main__":
    main()
