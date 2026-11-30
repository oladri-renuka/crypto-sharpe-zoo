"""
Search-adjusted sequential false discovery rate of a selected strategy
(López de Prado and Fabozzi 2026, "The False Discovery Rate in Finance:
Identification Failure and Search-Adjusted Estimation", SSRN 6450418,
Section 7).

Setting: K candidate strategies are tried and the one with the highest
standardized score (z-value) is selected. Under the null a score is
N(0, 1); under the alternative N(delta, 1). The paper's two status
models:

- Independent statuses: each candidate is null with probability pi0,
  independently (eqs. 43-45).
- Shared status: all K candidates are variants of one idea, null
  together with probability eta0 (eq. 46), optionally with
  equicorrelated sampling errors rho (eqs. 47-48) and an exact-score
  posterior (eq. 53).

Plus the approval threshold for a tolerated error q (eq. 49), and the
update of a selected strategy's null probability with an independent
validation score (eq. 52).

Import as:

import sharpe_zoo.sfdr as szsfdr
"""

import math

import numpy as np
import scipy.integrate
import scipy.optimize
import scipy.stats

_PHI = scipy.stats.norm.pdf
_CDF = scipy.stats.norm.cdf
_SF = scipy.stats.norm.sf


def q_independent(c: float, K: int, pi0: float, delta: float) -> float:
    """
    P[selected strategy is null | its score >= c], independent statuses
    (eq. 44): K pi0 int_c^inf f0(x) G(x)^(K-1) dx / (1 - G(c)^K), with
    G = pi0 F0 + (1 - pi0) F1.

    :param c: approval threshold on the selected z-score
    :param K: number of candidates searched
    :param pi0: prior probability that a candidate is null
    :param delta: mean score of a genuine candidate
    :return: selected-strategy SFDR
    """

    def G(x: float) -> float:
        return pi0 * _CDF(x) + (1 - pi0) * _CDF(x - delta)

    num = scipy.integrate.quad(
        lambda x: K * pi0 * _PHI(x) * G(x) ** (K - 1), c, np.inf
    )[0]
    # 1 - G(c)^K via logs, for large c.
    log_g = (
        math.log(G(c))
        if G(c) < 1
        else math.log1p(-(pi0 * _SF(c) + (1 - pi0) * _SF(c - delta)))
    )
    return num / -math.expm1(K * log_g)


def r_independent(x: float, pi0: float, delta: float) -> float:
    """
    P[selected strategy is null | its exact score = x], independent
    statuses (eq. 45). Does not depend on K: the common winning factor
    cancels.

    :return: exact-score posterior
    """
    f0 = pi0 * _PHI(x)
    return f0 / (f0 + (1 - pi0) * _PHI(x - delta))


def _max_tail(c: float, K: int, mu: float, rho: float) -> float:
    """
    P[max of K equicorrelated N(mu, 1) scores >= c] (eq. 48).
    """
    if rho >= 1:
        return float(_SF(c - mu))
    if rho <= 0:
        # 1 - F^K via logs: exact even when F is within 1e-16 of 1.
        return float(-np.expm1(K * scipy.stats.norm.logcdf(c - mu)))
    s = math.sqrt(rho)
    t = math.sqrt(1 - rho)
    return scipy.integrate.quad(
        lambda u: _PHI(u)
        * -np.expm1(K * scipy.stats.norm.logcdf((c - mu - s * u) / t)),
        -np.inf,
        np.inf,
    )[0]


def q_shared(
    c: float, K: int, eta0: float, delta: float, rho: float = 0.0
) -> float:
    """
    P[selected strategy is null | max score >= c] when all K candidates
    share one status (eq. 46), with equicorrelated sampling errors rho
    (eqs. 47-48).

    :param c: approval threshold
    :param K: number of variants of the idea
    :param eta0: prior probability that the idea is null
    :param delta: mean score of each variant if the idea is genuine
    :param rho: correlation of the variants' sampling errors
    :return: selected-strategy SFDR
    """
    a0 = _max_tail(c, K, 0.0, rho)
    a1 = _max_tail(c, K, delta, rho)
    return eta0 * a0 / (eta0 * a0 + (1 - eta0) * a1)


def r_shared(x: float, K: int, eta0: float, delta: float) -> float:
    """
    Exact winning-score posterior with a shared status and independent
    sampling errors (eq. 53).

    :return: P[null | max score = x]
    """
    w0 = eta0 * _PHI(x) * _CDF(x) ** (K - 1)
    w1 = (1 - eta0) * _PHI(x - delta) * _CDF(x - delta) ** (K - 1)
    return w0 / (w0 + w1)


def family_fdr(c: float, K: int, pi0: float, delta: float) -> float:
    """
    Family-level search-adjusted FDR (eqs. 10, 17, 18): P[all K candidates
    null | max score >= c], independent statuses.

    :return: family-level FDR
    """
    alpha = _SF(c)
    beta = _CDF(c - delta)
    alpha_k = 1 - (1 - alpha) ** K
    pi0_k = pi0**K
    beta_k = (
        (pi0 * (1 - alpha) + (1 - pi0) * beta) ** K - (pi0 * (1 - alpha)) ** K
    ) / (1 - pi0_k)
    return alpha_k * pi0_k / (alpha_k * pi0_k + (1 - beta_k) * (1 - pi0_k))


def threshold(q_fn, q: float, lo: float = -2.0, hi: float = 8.0) -> float:
    """
    Lowest cutoff c with q_fn(c) <= q (eq. 49), by root finding. Assumes
    q_fn decreases in c, as in the paper's examples and here.

    :param q_fn: c -> selected-strategy SFDR
    :param q: tolerated error
    :return: cutoff, or NaN if q is not reached in [lo, hi]
    """
    if q_fn(hi) > q:
        return float("nan")
    if q_fn(lo) <= q:
        return lo
    return float(scipy.optimize.brentq(lambda c: q_fn(c) - q, lo, hi))


def validation_update(r_d: float, y: float, delta_v: float) -> float:
    """
    Update a selected strategy's null probability with an independent
    validation score y (eq. 52). Validation score is N(0, 1) under the
    null and N(delta_v, 1) under the alternative.

    :param r_d: null probability after discovery (the prior here)
    :param y: validation z-score
    :param delta_v: mean validation score of a genuine strategy
    :return: posterior null probability
    """
    w0 = r_d * _PHI(y)
    return w0 / (w0 + (1 - r_d) * _PHI(y - delta_v))
