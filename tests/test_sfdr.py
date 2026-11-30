"""
Known-answer tests for sharpe_zoo.sfdr: Tables 5, 6 and 7 and Section
7.6.1 of López de Prado and Fabozzi (2026), SSRN 6450418. Their example:
null scores N(0, 1), genuine N(2, 1), marginal null probability 0.90,
cutoff 1.6449, tolerance q = 10%.
"""

import pytest
import scipy.stats

import sharpe_zoo.sfdr as szsfdr

# The paper's cutoff is Phi^-1(0.95), printed as 1.6449.
C = float(scipy.stats.norm.ppf(0.95))
P0 = 0.90
D = 2.0


@pytest.mark.parametrize(
    "K, shared_fdr, shared_c, indep_fdr, indep_c",
    [
        (1, 0.4133, 2.7865, 0.4133, 2.7865),
        (5, 0.6720, 2.9735, 0.3851, 2.7759),
        (10, 0.7832, 3.1065, 0.3503, 2.7619),
        (20, 0.8524, 3.2635, 0.2859, 2.7305),
    ],
)
def test_table5(K, shared_fdr, shared_c, indep_fdr, indep_c) -> None:
    assert szsfdr.q_shared(C, K, P0, D) == pytest.approx(shared_fdr, abs=5e-5)
    assert szsfdr.q_independent(C, K, P0, D) == pytest.approx(
        indep_fdr, abs=5e-5
    )
    c_s = szsfdr.threshold(lambda c: szsfdr.q_shared(c, K, P0, D), 0.10)
    c_i = szsfdr.threshold(lambda c: szsfdr.q_independent(c, K, P0, D), 0.10)
    assert c_s == pytest.approx(shared_c, abs=5e-4)
    assert c_i == pytest.approx(indep_c, abs=5e-4)


def test_family_level_k10() -> None:
    # Section 7.6.1: family-level error 20.45% at K = 10.
    assert szsfdr.family_fdr(C, 10, P0, D) == pytest.approx(0.2045, abs=5e-5)


@pytest.mark.parametrize(
    "rho, fdr, c10",
    [
        (0.0, 0.7832, 3.1065),
        (0.5, 0.6976, 3.2300),
        (0.9, 0.5625, 3.1361),
        (1.0, 0.4133, 2.7865),
    ],
)
def test_table6(rho, fdr, c10) -> None:
    assert szsfdr.q_shared(C, 10, P0, D, rho) == pytest.approx(fdr, abs=5e-5)
    c = szsfdr.threshold(lambda x: szsfdr.q_shared(x, 10, P0, D, rho), 0.10)
    assert c == pytest.approx(c10, abs=5e-4)


def test_uncertain_budget() -> None:
    # Section 7.6.2: cutoff 3.2 gives 5.10% to 11.86% over K = 1..20;
    # 3.2635 meets 10% for every K in that range.
    q = [szsfdr.q_shared(3.2, k, P0, D) for k in range(1, 21)]
    assert min(q) == pytest.approx(0.0510, abs=5e-5)
    assert max(q) == pytest.approx(0.1186, abs=5e-5)
    assert max(szsfdr.q_shared(3.2635, k, P0, D) for k in range(1, 21)) <= 0.10


def test_table7() -> None:
    assert szsfdr.q_shared(3.2, 10, P0, D) == pytest.approx(0.0804, abs=5e-5)
    r = szsfdr.r_shared(3.2, 10, P0, D)
    assert r == pytest.approx(0.2481, abs=5e-5)
    assert szsfdr.validation_update(r, 2.0, 2.0) == pytest.approx(
        0.0427, abs=5e-5
    )
    assert szsfdr.r_independent(3.2, P0, D) == pytest.approx(0.0995, abs=5e-5)
