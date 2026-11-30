# Reproducibility: full run in Docker

Run on 2026-11-30: `docker build -t sharpe-zoo:v2 .` (Python 3.13.9,
`requirements.txt`), then `./run_all.sh` inside the container with the
raw data mounted read-only and outputs written to `results_docker/`.
Every step ran: 50 tests passed, panels and 264 strategies, all tests,
diagnostics, paper methods, spread costs, Coinbase, figures. Exit code 0.

Comparison with the local run (`scripts/compare_results.py`, output in
`results/docker_comparison.txt`): 26 of 32 result files identical to a
relative tolerance of 1e-9.

The 6 others differ only through the GARCH fits:
- Every other number (returns, SRs, skewness, kurtosis, autocorrelation,
  block lengths, all p-values of tests 1, 2 and 4, posterior FDRs, null
  zoos, paper methods, spread costs, Coinbase) agrees to a relative
  difference of at most 1.3e-12.
- GARCH(1,1) estimates: per run, 1 to 4 of the 264 fits differ by more
  than 1% in alpha, all of them hourly strategies (about 67,000 hours).
  The largest alpha difference is 55%; GARCH p-values differ by at most
  0.00006.
- One count changes: survivors, net, `HREV_L3h_H24h_top100_q10` has
  D = +0.002 locally and -0.139 in Docker, so D <= 0 for 182 vs 183
  strategies, and one GARCH + BY decision flips. X, Y, Z, every
  BH/BY/Holm/Romano-Wolf count, and the GARCH pass counts are the same.
- Why: numpy in the container uses OpenBLAS; the local numpy does not.
  The GARCH optimizer then stops at slightly different points where the
  likelihood is nearly flat (long hourly series with alpha + beta near
  1). This is a property of the GARCH fit, not of the data or the code:
  the GARCH-based test should not be trusted near D = 0, as López de
  Prado, Porcu, Zoonekynd, Engle (2026) also warn.
