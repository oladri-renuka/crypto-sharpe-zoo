"""
Download daily and hourly klines for every Binance USDT pair into
data/raw/.

Usage: python scripts/download.py
"""

import logging
import pathlib

import sharpe_zoo.binance as szbina

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    raw_dir = ROOT / "data" / "raw"
    symbols = szbina.get_symbols(raw_dir)
    logging.info(
        "%d USDT pairs: %s", len(symbols), symbols["status"].value_counts()
    )
    for interval in ["1d", "1h"]:
        # 16 workers at ~1.8 s per call is ~530 calls (1,070 weight) a
        # minute, under a fifth of the 6,000 weight/minute limit.
        szbina.prefetch(
            symbols["symbol"].tolist(), interval, raw_dir, n_workers=16
        )


if __name__ == "__main__":
    main()
