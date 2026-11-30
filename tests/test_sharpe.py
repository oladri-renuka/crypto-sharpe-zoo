"""
Known-answer tests for sharpe_zoo.sharpe.

The numeric example of López de Prado, Lipton, Zoonekynd (2025) is a
hedge fund with monthly mean 3.6%, std 7.9%, skewness -2.448, kurtosis
10.164, T = 24 months. Expected values are those printed by the
`test_*` functions of the paper's code (github.com/zoonek/2025-sharpe-
ratio, functions.py, commit 6199ecb).
"""

import math

import numpy as np
import pytest
import scipy.stats

import sharpe_zoo.sharpe as szshar

SR_EX = 0.036 / 0.079
G3_EX = -2.448
G4_EX = 10.164


def test_sr_variance_paper_example() -> None:
    v = szshar.sr_variance(SR_EX, 24, skew=G3_EX, kurt=G4_EX)
    assert round(math.sqrt(v), 3) == 0.329
    v_normal = szshar.sr_variance(SR_EX, 24)
    assert round(math.sqrt(v_normal), 3) == 0.214


def test_psr_paper_example() -> None:
    # The paper's PSR evaluates the variance at SR0.
    v0 = szshar.sr_variance(0.0, 24, skew=G3_EX, kurt=G4_EX)
    assert round(szshar.psr(SR_EX, 0.0, v0), 3) == 0.987
    v1 = szshar.sr_variance(0.1, 24, skew=G3_EX, kurt=G4_EX)
    assert round(szshar.psr(SR_EX, 0.1, v1), 3) == 0.939


def test_min_track_record_length_paper_example() -> None:
    mtrl = szshar.min_track_record_length(
        SR_EX, 0.0, skew=G3_EX, kurt=G4_EX, alpha=0.05
    )
    assert round(mtrl, 3) == 13.029


def test_ofdr_paper_example() -> None:
    out = szshar.ofdr(SR_EX, 24, sr1=0.5, p_h1=0.05, skew=G3_EX, kurt=G4_EX)
    assert round(out, 3) == 0.306


def test_sr_variance_autocorrelation_matches_simulation() -> None:
    # AR(1) normal returns: the variance at SR = 0 is (1 + rho) / (1 - rho)
    # / T; check by simulation.
    rng = np.random.default_rng(1)
    rho, T, n = 0.4, 500, 4000
    e = rng.standard_normal((n, T))
    x = np.empty_like(e)
    x[:, 0] = e[:, 0] / math.sqrt(1 - rho**2)
    for t in range(1, T):
        x[:, t] = rho * x[:, t - 1] + e[:, t]
    sr = x.mean(axis=1) / x.std(axis=1, ddof=1)
    mc = sr.var()
    formula = szshar.sr_variance(0.0, T, rho=rho)
    assert formula == pytest.approx((1 + rho) / (1 - rho) / T)
    assert mc == pytest.approx(formula, rel=0.06)


def test_garch_formula_reduces_to_iid() -> None:
    g = szshar.GarchFit(alpha=0.0, beta=0.0, kappa=6.0, D=1.0, converged=True)
    v = szshar.sr_variance_garch(0.2, 100, skew=-0.5, g=g)
    assert v == pytest.approx(szshar.sr_variance(0.2, 100, skew=-0.5, kurt=6))


def test_garch_formula_nan_without_fourth_moment() -> None:
    g = szshar.GarchFit(alpha=0.2, beta=0.8, kappa=4.0, D=-0.1, converged=True)
    assert math.isnan(szshar.sr_variance_garch(0.1, 100, skew=0.0, g=g))


def _simulate_garch(
    n: int, T: int, sr: float, alpha: float, beta: float, df: float, seed: int
) -> np.ndarray:
    """
    Simulate n GARCH(1,1) paths with standardized Student-t innovations,
    unit unconditional variance and mean `sr`.
    """
    rng = np.random.default_rng(seed)
    burn = 500
    z = rng.standard_t(df, size=(n, T + burn)) / math.sqrt(df / (df - 2))
    omega = 1 - alpha - beta
    h = np.ones(n)
    y = np.empty((n, T + burn))
    for t in range(T + burn):
        y[:, t] = math.sqrt(1) * np.sqrt(h) * z[:, t]
        h = omega + alpha * y[:, t] ** 2 + beta * h
    return y[:, burn:] + sr


def test_garch_formula_matches_simulation() -> None:
    # Known parameters, D well above 0 (near D = 0 the Monte Carlo variance
    # converges very slowly, as the 2026 paper notes). Formula (22) with
    # the true parameters must match the simulated variance of the SR, and
    # be closer to it than the iid formula with the returns' kurtosis.
    alpha, beta, df, sr, T = 0.10, 0.70, 10.0, 0.3, 2000
    kappa = 3 + 6 / (df - 4)
    y = _simulate_garch(8000, T, sr, alpha, beta, df, seed=2)
    srs = y.mean(axis=1) / y.std(axis=1, ddof=1)
    mc = srs.var()
    D = 1 - alpha**2 * kappa - 2 * alpha * beta - beta**2
    assert D == pytest.approx(0.33)
    g = szshar.GarchFit(alpha, beta, kappa, D, True)
    formula = szshar.sr_variance_garch(sr, T, skew=0.0, g=g)
    iid = szshar.sr_variance(
        sr, T, kurt=float(np.mean(scipy.stats.kurtosis(y, axis=1, fisher=False)))
    )
    assert mc == pytest.approx(formula, rel=0.04)
    assert abs(mc / iid - 1) > abs(mc / formula - 1)


def test_fit_garch_recovers_parameters() -> None:
    y = _simulate_garch(1, 20000, 0.0, 0.08, 0.88, 8.0, seed=3)[0]
    g = szshar.fit_garch(y)
    assert g.alpha == pytest.approx(0.08, abs=0.02)
    assert g.beta == pytest.approx(0.88, abs=0.03)
    assert g.converged


def test_bootstrap_indices_block_length() -> None:
    rng = np.random.default_rng(4)
    idx = szshar.stationary_bootstrap_indices(10000, 3, 20.0, rng)
    assert idx.shape == (3, 10000)
    assert idx.min() >= 0 and idx.max() < 10000
    # Mean run length of consecutive indices is close to the block mean.
    jumps = np.sum(np.diff(idx, axis=1) % 10000 != 1, axis=1)
    mean_len = 10000 / (jumps + 1)
    assert np.all(np.abs(mean_len - 20) < 3)


def test_block_sum_bootstrap_matches_explicit_resample() -> None:
    # The fast SR from block sums must equal the SR of the explicitly
    # concatenated resample built from the same blocks.
    r = np.random.default_rng(9).standard_normal(300)
    starts, lengths = szshar.stationary_bootstrap_blocks(
        300, 5, 7.0, np.random.default_rng(10)
    )
    fast = szshar.bootstrap_sr(r, 5, 7.0, np.random.default_rng(10))
    for i in range(5):
        x = np.concatenate(
            [
                r[(s + np.arange(n)) % 300]
                for s, n in zip(starts[i], lengths[i])
                if n > 0
            ]
        )
        assert len(x) == 300
        assert fast[i] == pytest.approx(x.mean() / x.std(ddof=1))


def test_bootstrap_size_under_null() -> None:
    # Fat-tailed iid returns with true SR 0: the 2.5% one-sided test
    # should reject about 2.5% of the time.
    rng = np.random.default_rng(5)
    n_sim, T = 300, 500
    rej = 0
    for i in range(n_sim):
        r = rng.standard_t(5, size=T)
        rej += szshar.p_value_bootstrap(r, n_reps=400, seed=i) < 0.025
    assert rej / n_sim < 0.06


def test_bootstrap_power() -> None:
    rng = np.random.default_rng(6)
    r = rng.standard_normal(2000) + 0.15
    assert szshar.p_value_bootstrap(r, n_reps=500) < 0.01


def test_bootstrap_se_matches_iid_formula() -> None:
    # iid normal returns: the bootstrap SE z-test should give about the
    # naive p-value, and can go far below 1 / (n_reps + 1).
    rng = np.random.default_rng(11)
    r = rng.standard_normal(5000) + 0.08
    p_se = szshar.p_value_bootstrap(r, n_reps=2000, block=1.0, kind="se")
    m = szshar.get_moments(r)
    p_naive = 1 - scipy.stats.norm.cdf(szshar.naive_t(m))
    assert p_se < 1 / 2001
    assert math.log(p_se) == pytest.approx(math.log(p_naive), rel=0.15)


def test_expected_max_sr_matches_simulation() -> None:
    rng = np.random.default_rng(7)
    K, var = 100, 0.01
    mc = (rng.standard_normal((20000, K)) * math.sqrt(var)).max(axis=1).mean()
    assert szshar.expected_max_sr(K, var) == pytest.approx(mc, rel=0.02)


def test_effective_rank() -> None:
    assert szshar.effective_rank(np.eye(5)) == pytest.approx(5)
    assert szshar.effective_rank(np.ones((5, 5))) == pytest.approx(1)


def test_storey_pi0_uniform() -> None:
    p = np.random.default_rng(8).random(10000)
    assert szshar.storey_pi0(p) == pytest.approx(1.0, abs=0.03)


def test_p_value_ldp_null_form_ignores_tails() -> None:
    m = szshar.Moments(
        T=100, mean=0.1, std=1.0, sr=0.1, skew=-2.0, kurt=20.0, rho=0.0
    )
    p_null = szshar.p_value_ldp(m, at="null")
    assert p_null == pytest.approx(1 - scipy.stats.norm.cdf(0.1 * 10))
    # At the estimate, negative skew and fat tails raise the variance.
    assert szshar.p_value_ldp(m, at="estimate") > p_null


def test_ofdr_no_underflow_for_huge_sr() -> None:
    # Both tail probabilities are below 1e-300 here; the result must still
    # be a number in [0, 1].
    out = szshar.ofdr(0.5, 3000, sr1=0.05, p_h1=0.1)
    assert 0.0 <= out <= 1.0
    assert out < 1e-6


def test_hac_iid_normal_matches_mertens() -> None:
    # iid normal returns: V = 1 + SR^2 / 2 (both 2026 papers' benchmark).
    rng = np.random.default_rng(12)
    r = rng.standard_normal(200000) * 0.01 + 0.002
    _, _, V = szshar.p_value_hac(r)
    sr = r.mean() / r.std()
    assert V == pytest.approx(1 + sr**2 / 2, rel=0.03)


def test_hac_catches_autocorrelation() -> None:
    # AR(1) with rho = 0.5 and mean 0: V = (1 + rho) / (1 - rho) = 3.
    rng = np.random.default_rng(13)
    e = rng.standard_normal(200000)
    x = np.empty_like(e)
    x[0] = e[0]
    for t in range(1, len(e)):
        x[t] = 0.5 * x[t - 1] + e[t]
    _, _, V = szshar.p_value_hac(x)
    assert V == pytest.approx(3.0, rel=0.08)


def test_fractional_p2_equals_hac() -> None:
    r = np.random.default_rng(14).standard_t(5, 3000) * 0.02 + 0.003
    _, z_p, p_p = szshar.p_value_fractional(r, 2.0)
    z_h, p_h, _ = szshar.p_value_hac(r)
    assert z_p == pytest.approx(z_h, rel=1e-9)
    assert p_p == pytest.approx(p_h, rel=1e-9)


def test_fractional_size_under_infinite_fourth_moment() -> None:
    # Student t with 3 degrees of freedom: finite variance, infinite fourth
    # moment. True mean 0: the p = 1.25 test rejects about 2.5% of the time.
    rng = np.random.default_rng(15)
    rej = sum(
        szshar.p_value_fractional(rng.standard_t(3, 2000), 1.25)[2] < 0.025
        for _ in range(400)
    )
    assert rej / 400 < 0.05


def test_hill_tail_index_student_t() -> None:
    # Student t with nu degrees of freedom has tail index nu.
    r = np.random.default_rng(16).standard_t(3, 400000)
    assert szshar.hill_tail_index(r, frac=0.01) == pytest.approx(3.0, rel=0.1)
