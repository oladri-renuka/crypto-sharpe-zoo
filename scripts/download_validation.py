"""
Downloads for docs/05: Binance daily open/high/low/close, one snapshot of
Binance quoted spreads, and Coinbase daily candles for every USD
product.

Usage: python scripts/download_validation.py
"""

import concurrent.futures
import logging
import pathlib

import sharpe_zoo.binance as szbina
import sharpe_zoo.coinbase as szcoin

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    raw = ROOT / "data" / "raw"
    # Binance quoted spreads, once, on the download day.
    bt = szbina.get_book_ticker(raw)
    logging.info("bookTicker: %d pairs at %s", len(bt), bt.attrs["fetched"])
    symbols = szbina.get_symbols(raw)
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        futs = [
            pool.submit(szbina.get_ohlc_daily, s, raw) for s in symbols["symbol"]
        ]
        for i, f in enumerate(concurrent.futures.as_completed(futs)):
            f.result()
            if i % 100 == 0:
                logging.info("Binance OHLC %d / %d", i, len(futs))
    cb_raw = ROOT / "data" / "raw_coinbase"
    products = szcoin.get_usd_products(cb_raw)
    logging.info(
        "Coinbase USD products: %s", products["status"].value_counts().to_dict()
    )
    szcoin.prefetch(products["id"].tolist(), cb_raw)
    logging.info("Done")


if __name__ == "__main__":
    main()
