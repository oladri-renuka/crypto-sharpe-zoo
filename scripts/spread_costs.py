"""
docs/05 part B: rerun the 204 daily strategies with each coin's own
estimated bid-ask spread as a cost, and check the spread estimator
against today's Binance quoted spreads.

Spread: EDGE estimator (Ardia, Guidotti, Kroencke 2024, JFE), package
`bidask` 2.1.0, on the previous 30 daily bars. Cost of a trade:
|change in weight| x (spread / 2 + 10 bp fee).

Usage: python scripts/spread_costs.py
"""

import logging
import math
import pathlib

import bidask
import numpy as np
import pandas as pd
import scipy.stats

import sharpe_zoo.binance as szbina
import sharpe_zoo.multitest as szmult
import sharpe_zoo.panel as szpane
import sharpe_zoo.sharpe as szshar
import sharpe_zoo.zoo as szzoo

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
_LOG = logging.getLogger("spread_costs")
WINDOW = 30
FEE = szzoo.COST_PER_TURNOVER


def edge_series(path: pathlib.Path) -> pd.Series:
    """
    Daily EDGE spread of one pair from its previous 30 bars (shifted one
    day, so the estimate on day t uses bars up to t-1 and is known at the
    close of t). Bars with zero volume are dropped first, as in panel.py.
    """
    df = pd.read_parquet(path)
    df = df[(df["quote_volume"] > 0) & (df["open_time"] < szbina.END)]
    df = df.set_index(df["open_time"].dt.tz_localize(None))
    if len(df) <= WINDOW:
        # Too few traded bars for one estimate; the coin median fills in.
        return pd.Series(np.nan, index=df.index, dtype=float)
    s = bidask.edge_rolling(df[["open", "high", "low", "close"]], window=WINDOW)
    return s.shift(1)


def spread_panel(symbols: pd.DataFrame, panel: szpane.Panel) -> pd.DataFrame:
    """
    Day x coin-segment spread, from the segment's Binance USDT pair. Days
    with no estimate get the coin's median estimate (docs/05).
    """
    raw = ROOT / "data" / "raw" / "1d_ohlc"
    by_base = {}
    for row in symbols.itertuples(index=False):
        path = raw / f"{row.symbol}.parquet"
        if path.exists():
            by_base[row.base] = edge_series(path)
    idx = (
        panel.ret.index.tz_localize(None)
        if panel.ret.index.tz
        else panel.ret.index
    )
    cols = {}
    for c in panel.ret.columns:
        base = c.split("#")[0]
        if base in by_base:
            cols[c] = by_base[base].reindex(idx)
    sp = pd.DataFrame(cols, index=idx).reindex(columns=panel.ret.columns)
    sp = sp.fillna(sp.median())
    # docs/05 change S-C1: a coin with no estimate on any day gets that
    # day's median across coins, so its trades are never free.
    n_empty = int(sp.isna().all().sum())
    sp = sp.apply(lambda col: col.fillna(sp.median(axis=1)))
    _LOG.info(
        "Coins with no spread estimate, filled with the day median: %d", n_empty
    )
    sp.index = panel.ret.index
    return sp


def check_against_quotes(symbols: pd.DataFrame) -> pd.DataFrame:
    """
    EDGE on each listed pair's last 30 daily bars vs its quoted spread
    from one bookTicker snapshot (docs/05).
    """
    bt = szbina.get_book_ticker(ROOT / "data" / "raw").set_index("symbol")
    raw = ROOT / "data" / "raw" / "1d_ohlc"
    rows = []
    for row in symbols[symbols["status"] == "TRADING"].itertuples(index=False):
        path = raw / f"{row.symbol}.parquet"
        if not path.exists() or row.symbol not in bt.index:
            continue
        df = pd.read_parquet(path)
        df = df[df["quote_volume"] > 0].tail(WINDOW)
        if len(df) < WINDOW:
            continue
        e = bidask.edge(df["open"], df["high"], df["low"], df["close"])
        rows.append(
            {
                "symbol": row.symbol,
                "edge_spread": e,
                "quoted_spread": float(bt.loc[row.symbol, "spread"]),
                "adv_usd": float(df["quote_volume"].mean()),
            }
        )
    out = pd.DataFrame(rows).dropna()
    out.attrs["fetched"] = bt.attrs["fetched"]
    return out


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    raw_dir = ROOT / "data" / "raw"
    symbols = szbina.get_symbols(raw_dir)
    chk = check_against_quotes(symbols)
    chk.to_csv(RES / "spread_check.csv", index=False)
    rho = scipy.stats.spearmanr(chk["edge_spread"], chk["quoted_spread"])[0]
    _LOG.info(
        "EDGE vs quoted (%d pairs, quotes at %s): Spearman %.2f, median "
        "EDGE %.1f bp, median quoted %.1f bp",
        len(chk),
        chk.attrs["fetched"],
        rho,
        chk["edge_spread"].median() * 1e4,
        chk["quoted_spread"].median() * 1e4,
    )
    long_d = szpane.load_long(raw_dir, "1d", symbols)
    stables = szpane.find_stablecoins(long_d)
    panel = szpane.build_daily(long_d, exclude=stables)
    del long_d
    spread = spread_panel(symbols, panel)
    cost_unit = spread / 2 + FEE
    specs = [s for s in szzoo.all_specs() if s.freq == "1d"]
    rows = []
    leg_spreads = []
    for survivors, tag in [(False, "all"), (True, "surv")]:
        signals = {}
        for sp in specs:
            key = (sp.family, sp.lookback)
            if key not in signals:
                signals = {
                    key: szzoo.compute_signal(sp.family, sp.lookback, panel)
                }
            uni = f"surv_{sp.universe}" if survivors else sp.universe
            w = szzoo.formation_weights(
                signals[key], panel.eligible[uni], sp.quantiles
            )
            res = szzoo.run_portfolio(w, panel.ret, sp.holding)
            cost = szzoo.coin_level_cost(
                w, sp.holding, cost_unit, res.gross.index
            )
            net = (res.gross - cost).astype(float)
            z, p, _ = szshar.p_value_hac(net.to_numpy())
            rows.append(
                {
                    "set": tag,
                    "strategy": sp.name,
                    "sr_ann_10bp": res.net.mean()
                    / res.net.std()
                    * math.sqrt(365),
                    "sr_ann_spread": net.mean() / net.std() * math.sqrt(365),
                    "cost_bp_per_day": cost.mean() * 1e4,
                    "flat_cost_bp_per_day": (res.gross - res.net).mean() * 1e4,
                    "z_hac": z,
                    "p_hac": p,
                }
            )
            if not survivors and sp.name == "VLM_L7d_H1d_all_q5":
                # docs/05 S1: spreads of the coins in the long leg.
                held = (w > 0).to_numpy()
                leg_spreads = spread.to_numpy()[held]
        _LOG.info("%s done", tag)
    tab = pd.DataFrame(rows).set_index(["set", "strategy"])
    for tag in ["all", "surv"]:
        t = tab.loc[tag]
        adj = szmult.adjust(t["p_hac"])
        tab.loc[(tag, slice(None)), "pass_hac"] = (t["p_hac"] < 0.025).to_numpy()
        tab.loc[(tag, slice(None)), "pass_hac_holm"] = adj["holm"].to_numpy()
        tab.loc[(tag, slice(None)), "pass_hac_bh"] = adj["fdr_bh"].to_numpy()
    tab.to_csv(RES / "spread_costs.csv")
    leg = pd.Series(leg_spreads[~np.isnan(leg_spreads)])
    pd.Series(
        {
            "edge_vs_quoted_spearman": rho,
            "n_pairs_checked": len(chk),
            "median_edge_bp_listed": chk["edge_spread"].median() * 1e4,
            "median_quoted_bp_listed": chk["quoted_spread"].median() * 1e4,
            "median_ratio_edge_to_quoted": (
                chk["edge_spread"] / chk["quoted_spread"]
            ).median(),
            "vlm_long_leg_median_spread_bp": leg.median() * 1e4,
            "vlm_long_leg_mean_spread_bp": leg.mean() * 1e4,
            "all_coins_median_spread_bp": float(
                np.nanmedian(spread.where(panel.eligible["all"]).to_numpy())
            )
            * 1e4,
        }
    ).to_csv(RES / "spread_summary.csv")
    _LOG.info("\n%s", pd.read_csv(RES / "spread_summary.csv", index_col=0))


if __name__ == "__main__":
    main()
