"""
Diagnostic, not pre-registered: are the short-horizon reversal profits
bid-ask bounce?

Binance closes are last-trade prices. A coin whose last trade hit the
bid looks like it fell, and its next trade at the ask looks like a
rebound, without any price change a trader could capture. A reversal
strategy traded at the same close then "earns" the spread. The usual
check is to wait one bar between the signal and the trade: bounce
profits vanish, real reversal mostly does not.

This reruns `REV` (daily) and `HREV` (hourly), all coins, gross, with a
one-bar skip, and writes their Sharpe ratios next to the no-skip ones.

Usage: python scripts/diag_skip.py
"""

import logging
import math
import pathlib

import pandas as pd

import sharpe_zoo.binance as szbina
import sharpe_zoo.panel as szpane
import sharpe_zoo.zoo as szzoo

ROOT = pathlib.Path(__file__).resolve().parents[1]
_LOG = logging.getLogger("diag_skip")
BARS_PER_YEAR = {"1d": 365, "1h": 365 * 24}


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    raw_dir = ROOT / "data" / "raw"
    symbols = szbina.get_symbols(raw_dir)
    long_d = szpane.load_long(raw_dir, "1d", symbols)
    stables = szpane.find_stablecoins(long_d)
    daily = szpane.build_daily(long_d, exclude=stables)
    del long_d
    long_h = szpane.load_long(raw_dir, "1h", symbols)
    hourly = szpane.build_hourly(long_h, daily, exclude=stables)
    del long_h
    panels = {"1d": daily, "1h": hourly}
    specs = [s for s in szzoo.all_specs() if s.family in ("REV", "HREV")]
    rows = []
    cache: dict = {}
    for sp in specs:
        panel = panels[sp.freq]
        key = (sp.family, sp.lookback)
        if key not in cache:
            cache = {key: szzoo.compute_signal(sp.family, sp.lookback, panel)}
        signal = cache[key]
        elig = panel.eligible[sp.universe]
        w = szzoo.formation_weights(signal, elig, sp.quantiles)
        for skip in [0, 1]:
            # Trade at the close one bar after the signal.
            ws = w.shift(skip).fillna(0.0)
            ws.attrs["n_valid"] = w.attrs["n_valid"].shift(skip).fillna(0)
            res = szzoo.run_portfolio(ws, panel.ret, sp.holding)
            g = res.gross
            rows.append(
                {
                    "strategy": sp.name,
                    "skip": skip,
                    "sr_ann": g.mean()
                    / g.std()
                    * math.sqrt(BARS_PER_YEAR[sp.freq]),
                    "mean_bp_per_bar": g.mean() * 1e4,
                    "t_naive": g.mean() / g.std() * math.sqrt(len(g)),
                }
            )
        _LOG.info("%s done", sp.name)
    out = pd.DataFrame(rows)
    wide = out.pivot(index="strategy", columns="skip")
    wide.columns = [f"{a}_skip{b}" for a, b in wide.columns]
    wide.to_csv(ROOT / "results" / "diag_skip.csv")
    _LOG.info("\n%s", wide.round(2))


if __name__ == "__main__":
    main()
