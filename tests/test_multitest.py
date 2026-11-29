"""
Tests for sharpe_zoo.multitest on simulated zoos with known truth.
"""

import numpy as np
import pandas as pd

import sharpe_zoo.multitest as szmult


def test_bh_known_answer() -> None:
    # BH at one-sided 2.5% on 4 p-values: thresholds k/4 * 0.025.
    p = pd.Series([0.001, 0.012, 0.02, 0.9], index=list("abcd"))
    out = szmult.adjust(p)
    # 0.02 > 3/4 * 0.025 = 0.01875, 0.012 <= 2/4 * 0.025 = 0.0125.
    assert out["fdr_bh"].tolist() == [True, True, False, False]
    # Holm: 0.001 <= 0.025/4; 0.012 > 0.025/3.
    assert out["holm"].tolist() == [True, False, False, False]


def test_bootstrap_tests_null_and_signal() -> None:
    rng = np.random.default_rng(0)
    T = 1500
    null = pd.DataFrame(rng.standard_t(4, (T, 30)) * 0.01)
    res = szmult.bootstrap_tests(null, block=5, n_reps=500)
    assert res.reality_check_p > 0.05
    assert res.stepm == []
    zoo = null.copy()
    zoo[0] = zoo[0] + 0.003  # SR about 0.2 per day
    res = szmult.bootstrap_tests(zoo, block=5, n_reps=500)
    assert res.reality_check_p < 0.01
    assert res.spa_p < 0.01
    assert res.stepm == [0]
