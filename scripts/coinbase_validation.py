"""
docs/05 part A: run the 204 daily strategies on Coinbase USD products
(listed and delisted) with the Binance code unchanged, and check
predictions V1 to V5.

Usage: python scripts/coinbase_validation.py
"""

import logging
import math
import pathlib

import numpy as np
import pandas as pd

import sharpe_zoo.coinbase as szcoin
import sharpe_zoo.multitest as szmult
import sharpe_zoo.panel as szpane
import sharpe_zoo.sfdr as szsfdr
import sharpe_zoo.sharpe as szshar
import sharpe_zoo.zoo as szzoo

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
CB_RAW = ROOT / "data" / "raw_coinbase"
_LOG = logging.getLogger("coinbase_validation")
SELECTED = "VLM_L7d_H1d_all_q5"


def to_binance_format(products: pd.DataFrame) -> pd.DataFrame:
    """
    Write each product's candles in the layout `panel.load_long` reads
    (`raw/1d/{symbol}.parquet` with `open_time`, `close`, `volume`,
    `quote_volume`), dollar volume = base volume x close (docs/05).

    :return: symbols frame with `symbol`, `base`, `status` (Binance
        labels: `TRADING` for online, `BREAK` for delisted)
    """
    out_dir = CB_RAW / "1d"
    out_dir.mkdir(parents=True, exist_ok=True)
    for pid in products["id"]:
        df = pd.read_parquet(CB_RAW / "candles_1d" / f"{pid}.parquet")
        df = df.assign(quote_volume=df["volume"] * df["close"])
        df[["open_time", "close", "volume", "quote_volume"]].to_parquet(
            out_dir / f"{pid}.parquet", index=False
        )
    return pd.DataFrame(
        {
            "symbol": products["id"],
            "base": products["base"],
            "status": np.where(
                products["status"] == "online", "TRADING", "BREAK"
            ),
        }
    )


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    products = szcoin.get_usd_products(CB_RAW)
    symbols = to_binance_format(products)
    long_d = szpane.load_long(CB_RAW, "1d", symbols)
    stables = szpane.find_stablecoins(long_d)
    _LOG.info("Coinbase stablecoins (%d): %s", len(stables), sorted(stables))
    panel = szpane.build_daily(long_d, exclude=stables)
    del long_d
    uni = []
    for name, el in panel.eligible.items():
        n_t = el.sum(axis=1)
        ok = n_t >= szpane.MIN_COINS
        uni.append(
            {
                "universe": name,
                "coins_ever": int(el.any().sum()),
                "delisted_ever": int(
                    (el.any() & ~panel.is_survivor.fillna(False)).sum()
                ),
                "first_day_20_coins": n_t.index[ok.to_numpy().argmax()]
                if ok.any()
                else None,
                "median_coins": float(n_t[n_t > 0].median()),
            }
        )
    pd.DataFrame(uni).to_csv(RES / "coinbase_universe.csv", index=False)
    specs = [s for s in szzoo.all_specs() if s.freq == "1d"]
    rows = []
    for survivors, tag in [(False, "all"), (True, "surv")]:
        for sp, res in szzoo.run_zoo(
            {"1d": panel}, specs, survivors_only=survivors
        ):
            if res is None:
                continue
            for kind in ["gross", "net"]:
                r = getattr(res, kind).dropna().to_numpy()
                m = szshar.get_moments(r)
                z, p, _ = szshar.p_value_hac(r)
                rows.append(
                    {
                        "set": tag,
                        "kind": kind,
                        "strategy": sp.name,
                        "T": m.T,
                        "first_day": res.gross.index[0],
                        "sr_ann": m.sr * math.sqrt(365),
                        "t_naive": szshar.naive_t(m),
                        "z_hac": z,
                        "p_hac": p,
                    }
                )
    tab = pd.DataFrame(rows)
    tab.to_csv(RES / "coinbase_tests.csv", index=False)
    # Predictions on the 12 Binance survivors (net, all coins).
    bn = pd.read_csv(RES / "tests_all_net.csv", index_col=0)
    twelve = list(bn.index[bn["stepm"]])
    cb = tab[(tab["set"] == "all") & (tab["kind"] == "net")].set_index(
        "strategy"
    )
    cmp = pd.DataFrame(
        {
            "sr_binance": bn.loc[twelve, "sr_ann"],
            "sr_coinbase": cb.reindex(twelve)["sr_ann"],
            "z_coinbase": cb.reindex(twelve)["z_hac"],
            "p_coinbase": cb.reindex(twelve)["p_hac"],
        }
    )
    cmp["holm"] = szmult.adjust(cmp["p_coinbase"])["holm"]
    cmp.to_csv(RES / "coinbase_twelve.csv")
    vol = [s for s in twelve if s.startswith("VOL_L91d")]
    sel = cb.loc[SELECTED]
    # V5: update the Binance discovery posterior with the Coinbase z.
    sf = pd.read_csv(RES / "sfdr_all_net.csv")
    upd = []
    for row in sf.itertuples(index=False):
        delta_v = row.sr1_ann / math.sqrt(365) * math.sqrt(sel["T"])
        for model, r_d in [
            ("independent", row.r_indep),
            ("shared", row.r_shared),
        ]:
            upd.append(
                {
                    "K": row.K,
                    "pi0": row.pi0,
                    "sr1_ann": row.sr1_ann,
                    "model": model,
                    "prior_after_binance": r_d,
                    "delta_v": delta_v,
                    "z_coinbase": sel["z_hac"],
                    "posterior": szsfdr.validation_update(
                        r_d, sel["z_hac"], delta_v
                    ),
                }
            )
    upd = pd.DataFrame(upd)
    upd.to_csv(RES / "coinbase_sfdr_update.csv", index=False)
    pred = pd.Series(
        {
            "V1_selected_sr_ann": sel["sr_ann"],
            "V1_selected_p": sel["p_hac"],
            "V1_holds": bool(sel["sr_ann"] > 0 and sel["p_hac"] < 0.025),
            "V2_n_positive_of_12": int((cmp["sr_coinbase"] > 0).sum()),
            "V2_n_holm_of_12": int(cmp["holm"].sum()),
            "V2_holds": bool(
                (cmp["sr_coinbase"] > 0).sum() >= 8 and cmp["holm"].sum() >= 1
            ),
            "V3_n_vol_lower_of_7": int(
                (cmp.loc[vol, "sr_coinbase"] < cmp.loc[vol, "sr_binance"]).sum()
            ),
            "V3_holds": bool(
                (cmp.loc[vol, "sr_coinbase"] < cmp.loc[vol, "sr_binance"]).sum()
                >= 5
            ),
            "V4_mean_sr_binance": cmp["sr_binance"].mean(),
            "V4_mean_sr_coinbase": cmp["sr_coinbase"].mean(),
            "V4_holds": bool(
                cmp["sr_coinbase"].mean() < cmp["sr_binance"].mean()
            ),
            "V5_max_posterior": upd["posterior"].max(),
            "V5_holds": bool(upd["posterior"].max() < 0.10),
            "coinbase_daily_naive_pass_all_net": int(
                (cb["t_naive"] > 1.96).sum()
            ),
            "coinbase_daily_naive_pass_all_gross": int(
                (
                    tab[(tab["set"] == "all") & (tab["kind"] == "gross")][
                        "t_naive"
                    ]
                    > 1.96
                ).sum()
            ),
        }
    )
    pred.to_csv(RES / "coinbase_predictions.csv")
    _LOG.info("\n%s\n%s", cmp.round(3), pred)


if __name__ == "__main__":
    main()
