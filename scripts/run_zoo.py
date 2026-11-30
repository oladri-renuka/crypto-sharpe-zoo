"""
Build the daily and hourly panels and run the 264 strategies on all
coins and on survivors only. Writes per-bar returns to data/returns/ and
data descriptions to results/.

Usage: python scripts/run_zoo.py [--freq 1d|1h|both]
"""

import argparse
import gc
import logging
import pathlib

import pandas as pd

import sharpe_zoo.binance as szbina
import sharpe_zoo.panel as szpane
import sharpe_zoo.zoo as szzoo

ROOT = pathlib.Path(__file__).resolve().parents[1]
_LOG = logging.getLogger("run_zoo")


def describe_universe(p: szpane.Panel, freq: str) -> pd.DataFrame:
    """
    Count coins and delisted coins per universe, for the data section.
    """
    rows = []
    for name, el in p.eligible.items():
        ever = el.any()
        n_t = el.sum(axis=1)
        start = n_t.index[(n_t >= szpane.MIN_COINS).to_numpy().argmax()]
        rows.append(
            {
                "freq": freq,
                "universe": name,
                "coins_ever": int(ever.sum()),
                "delisted_ever": int(
                    (ever & ~p.is_survivor.fillna(False)).sum()
                ),
                "first_bar_20_coins": start,
                "median_coins_per_bar": float(n_t[n_t > 0].median()),
                "max_coins_per_bar": int(n_t.max()),
            }
        )
    return pd.DataFrame(rows)


def save_returns(panels: dict, specs: list, survivors: bool, tag: str) -> None:
    """
    Run the zoo on one universe and save gross, net and turnover.
    """
    out_dir = ROOT / "data" / "returns"
    out_dir.mkdir(parents=True, exist_ok=True)
    by_freq: dict = {}
    for sp, res in szzoo.run_zoo(panels, specs, survivors_only=survivors):
        if res is None:
            _LOG.warning("%s: no portfolio formed", sp.name)
            continue
        d = by_freq.setdefault(sp.freq, {"gross": {}, "net": {}, "turnover": {}})
        d["gross"][sp.name] = res.gross
        d["net"][sp.name] = res.net
        d["turnover"][sp.name] = res.turnover
    for freq, d in by_freq.items():
        for kind, cols in d.items():
            df = pd.DataFrame(cols)
            df.to_parquet(out_dir / f"{tag}_{freq}_{kind}.parquet")
            _LOG.info("Saved %s %s %s: %s", tag, freq, kind, df.shape)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    ap = argparse.ArgumentParser()
    ap.add_argument("--freq", default="both", choices=["1d", "1h", "both"])
    args = ap.parse_args()
    raw_dir = ROOT / "data" / "raw"
    res_dir = ROOT / "results"
    res_dir.mkdir(exist_ok=True)
    symbols = szbina.get_symbols(raw_dir)
    long_d = szpane.load_long(raw_dir, "1d", symbols)
    stables = szpane.find_stablecoins(long_d)
    _LOG.info("Stablecoins dropped (%d): %s", len(stables), sorted(stables))
    pd.Series(sorted(stables)).to_csv(res_dir / "stablecoins.csv", index=False)
    daily = szpane.build_daily(long_d, exclude=stables)
    del long_d
    panels = {"1d": daily}
    descr = [describe_universe(daily, "1d")]
    freqs = ["1d", "1h"] if args.freq == "both" else [args.freq]
    if "1h" in freqs:
        long_h = szpane.load_long(raw_dir, "1h", symbols)
        panels["1h"] = szpane.build_hourly(long_h, daily, exclude=stables)
        del long_h
        gc.collect()
        descr.append(describe_universe(panels["1h"], "1h"))
    pd.concat(descr).to_csv(res_dir / "universe.csv", index=False)
    specs = [s for s in szzoo.all_specs() if s.freq in freqs]
    _LOG.info("Running %d strategies", len(specs))
    for survivors, tag in [(False, "all"), (True, "surv")]:
        save_returns(panels, specs, survivors, tag)


if __name__ == "__main__":
    main()
