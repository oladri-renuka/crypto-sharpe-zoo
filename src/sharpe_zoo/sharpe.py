"""
Sharpe ratio inference for one strategy: naive t-test, non-normal and
autocorrelated returns, GARCH volatility clustering, and a model-free
stationary bootstrap.

All Sharpe ratios are per bar (per day or per hour), not annualized.

References:
- López de Prado, Lipton, Zoonekynd (2025), "How to Use the Sharpe
  Ratio", SSRN 5520741. Variance of the SR under skewness,
  kurtosis and AR(1) autocorrelation; PSR; MinTRL; posterior FDR.
- Bailey, López de Prado (2012), "The Sharpe Ratio Efficient Frontier",
  Journal of Risk 15(2). Original PSR with the variance at the estimate.
- López de Prado, Porcu, Zoonekynd, Engle (2026), "Signal-to-Noise Ratio
  Inference under Volatility Clustering and Heavy Tails", SSRN 6568702.
  Formula (22): SR variance under GARCH(1,1).
- Politis, Romano (1994), "The Stationary Bootstrap", JASA 89(428).
- Politis, White (2004), "Automatic Block-Length Selection for the
  Dependent Bootstrap", Econometric Reviews 23(1), with the correction
  of Patton, Politis, White (2009).

Import as:

import sharpe_zoo.sharpe as szshar
"""

import dataclasses
import logging
import math
import warnings
from typing import Optional

import arch
import arch.bootstrap
import arch.covariance.kernel
import numpy as np
import scipy.stats

_LOG = logging.getLogger(__name__)


@dataclasses.dataclass
class Moments:
    """
    Sample statistics of a return series that the SR tests need.
    """

    T: int
    mean: float
    std: float
    sr: float
    # Skewness and non-excess kurtosis (3 for a normal distribution).
    skew: float
    kurt: float
    # Lag-1 autocorrelation.
    rho: float


def get_moments(r: np.ndarray) -> Moments:
    """
    Compute the statistics used by every test.

    The standard deviation uses T - 1 (the usual t-test); skewness and
    kurtosis are the plain sample moments, as in the 2025 paper's code.

    :param r: returns, one per bar, no NaN
    :return: moments
    """
    r = np.asarray(r, dtype=float)
    T = len(r)
    mean = r.mean()
    std = r.std(ddof=1)
    sr = mean / std
    skew = float(scipy.stats.skew(r))
    kurt = float(scipy.stats.kurtosis(r, fisher=False))
    rho = float(np.corrcoef(r[1:], r[:-1])[0, 1])
    return Moments(T, mean, std, sr, skew, kurt, rho)


def naive_t(m: Moments) -> float:
    """
    t-statistic of the mean return, assuming iid normal returns.

    :param m: moments
    :return: t = SR * sqrt(T)
    """
    return m.sr * math.sqrt(m.T)


def sr_variance(
    sr: float,
    T: int,
    *,
    skew: float = 0.0,
    kurt: float = 3.0,
    rho: float = 0.0,
) -> float:
    """
    Asymptotic variance of the estimated SR (López de Prado, Lipton,
    Zoonekynd 2025).

    Var = [a - b * skew * SR + c * (kurt - 1) / 4 * SR^2] / T, with
    returns AR(1) with coefficient rho:
    a = 1 + 2 rho / (1 - rho),
    b = 1 + rho / (1 - rho) + rho^2 / (1 - rho^2),
    c = 1 + 2 rho^2 / (1 - rho^2).
    With rho = 0 this is the iid formula of Mertens (2002).

    :param sr: Sharpe ratio at which the variance is evaluated
    :param T: number of returns
    :param skew: skewness of returns
    :param kurt: non-excess kurtosis of returns
    :param rho: lag-1 autocorrelation of returns
    :return: variance
    """
    B = rho / (1 - rho)
    C = rho**2 / (1 - rho**2)
    a = 1 + 2 * B
    b = 1 + B + C
    c = 1 + 2 * C
    return (a - b * skew * sr + c * (kurt - 1) / 4 * sr**2) / T


def psr(sr: float, sr0: float, variance: float) -> float:
    """
    Probabilistic Sharpe ratio: P[true SR > sr0] in the normal
    approximation. The one-sided p-value of H0: SR = sr0 is 1 - PSR.

    :param sr: estimated SR
    :param sr0: SR under the null
    :param variance: variance of the SR estimate
    :return: PSR
    """
    if not variance > 0:
        return float("nan")
    return float(scipy.stats.norm.cdf((sr - sr0) / math.sqrt(variance)))


def p_one_sided(sr: float, sr0: float, variance: float) -> float:
    """
    One-sided p-value of H0: SR = sr0 against SR > sr0, i.e. 1 - PSR.

    Uses the normal survival function, which keeps precision for very
    small p-values where 1 - cdf rounds to 0.

    :param sr: estimated SR
    :param sr0: SR under the null
    :param variance: variance of the SR estimate
    :return: p-value, NaN if the variance is not positive
    """
    if not variance > 0:
        return float("nan")
    return float(scipy.stats.norm.sf((sr - sr0) / math.sqrt(variance)))


def min_track_record_length(
    sr: float,
    sr0: float,
    *,
    skew: float = 0.0,
    kurt: float = 3.0,
    rho: float = 0.0,
    alpha: float = 0.05,
) -> float:
    """
    Number of returns needed for the SR to be significantly above sr0 at
    level alpha (2025 paper; variance at sr0, as in its code).

    :return: minimum T
    """
    v1 = sr_variance(sr0, 1, skew=skew, kurt=kurt, rho=rho)
    return v1 * (scipy.stats.norm.ppf(1 - alpha) / (sr - sr0)) ** 2


def p_value_ldp(m: Moments, *, at: str = "estimate") -> float:
    """
    One-sided p-value of H0: SR = 0 with the 2025 variance.

    :param m: moments
    :param at: "estimate" evaluates the variance at the estimated SR
        (Wald form, Bailey and López de Prado 2012; primary test of
        docs/01). "null" evaluates it at SR = 0 (form in the 2025
        paper's code), where skewness and kurtosis drop out and only
        autocorrelation remains.
    :return: p-value
    """
    sr_at = m.sr if at == "estimate" else 0.0
    var = sr_variance(sr_at, m.T, skew=m.skew, kurt=m.kurt, rho=m.rho)
    return p_one_sided(m.sr, 0.0, var)


@dataclasses.dataclass
class GarchFit:
    """
    GARCH(1,1) parameters used by formula (22).
    """

    alpha: float
    beta: float
    # Non-excess kurtosis of the standardized innovations.
    kappa: float
    # D = 1 - alpha^2 kappa - 2 alpha beta - beta^2. D > 0 is needed for
    # a finite fourth moment of returns.
    D: float
    converged: bool


def fit_garch(r: np.ndarray) -> GarchFit:
    """
    Fit a GARCH(1,1) with skewed-t innovations to demeaned returns.

    Same specification as the authors' code (`arch_model(y, vol="Garch",
    p=1, q=1, dist="skewt", mean="Zero", rescale=True)`): the mean is
    removed first, and the kurtosis is that of the fitted standardized
    innovations, not of the returns.

    :param r: returns
    :return: fitted parameters
    """
    y = np.asarray(r, dtype=float)
    y = y - y.mean()
    model = arch.arch_model(
        y, vol="Garch", p=1, q=1, dist="skewt", mean="Zero", rescale=True
    )
    with warnings.catch_warnings():
        # `arch` warns when it rescales or when the optimizer ends at a
        # boundary; convergence is recorded in `converged` instead.
        warnings.simplefilter("ignore")
        res = model.fit(disp="off")
    z = res.resid / res.conditional_volatility
    alpha = float(res.params["alpha[1]"])
    beta = float(res.params["beta[1]"])
    kappa = float(scipy.stats.kurtosis(z, fisher=False, nan_policy="omit"))
    D = 1 - alpha**2 * kappa - 2 * alpha * beta - beta**2
    return GarchFit(alpha, beta, kappa, D, res.convergence_flag == 0)


def sr_variance_garch(sr: float, T: int, *, skew: float, g: GarchFit) -> float:
    """
    SR variance under GARCH(1,1), formula (22) of López de Prado, Porcu,
    Zoonekynd, Engle (2026).

    Var = [1 - SR (1 - beta) / (1 - phi) skew
           + SR^2 (kappa - 1) / 4 (1 - beta)^2 (1 + phi) / ((1 - phi) D)]
          / T, with phi = alpha + beta.

    With alpha = beta = 0 it reduces to the iid formula. When D <= 0 the
    fourth moment is infinite, root-T inference on the SR does not hold
    (the paper's necessity result), and NaN is returned.

    :param sr: SR at which the variance is evaluated
    :param T: number of returns
    :param skew: skewness of the returns (not of the innovations)
    :param g: GARCH fit
    :return: variance, or NaN when D <= 0 or phi >= 1
    """
    phi = g.alpha + g.beta
    if g.D <= 0 or phi >= 1:
        return float("nan")
    term1 = sr * (1 - g.beta) / (1 - phi) * skew
    term2 = (
        sr**2
        * (g.kappa - 1)
        / 4
        * (1 - g.beta) ** 2
        * (1 + phi)
        / ((1 - phi) * g.D)
    )
    return (1 - term1 + term2) / T


def stationary_bootstrap_indices(
    T: int, n_reps: int, block: float, rng: np.random.Generator
) -> np.ndarray:
    """
    Resampling indices of the stationary bootstrap (Politis, Romano 1994).

    Each resample is built from blocks with geometric lengths of mean
    `block`, starting at uniform positions and wrapping around the end.
    Vectorized: a new block starts at bar t with probability 1 / block.

    :param T: series length
    :param n_reps: number of resamples
    :param block: mean block length
    :param rng: random generator
    :return: integer array of shape (n_reps, T)
    """
    p_new = min(1.0, 1.0 / block)
    new = rng.random((n_reps, T)) < p_new
    new[:, 0] = True
    # Position of the latest block start at or before each bar.
    t = np.broadcast_to(np.arange(T), (n_reps, T))
    last_start = np.maximum.accumulate(np.where(new, t, 0), axis=1)
    starts = rng.integers(0, T, size=(n_reps, T))
    # The start index drawn at the block's first bar applies to the block.
    start_of_block = np.take_along_axis(starts, last_start, axis=1)
    return (start_of_block + (t - last_start)) % T


def block_length(r: np.ndarray) -> float:
    """
    Politis-White (2004) mean block length for the stationary bootstrap,
    from `arch.bootstrap.optimal_block_length` (includes the 2009
    correction).

    :param r: returns
    :return: block length, at least 1
    """
    # Squared returns also carry the volatility clustering; take the
    # longer of the two so the blocks keep both kinds of dependence.
    b_r = arch.bootstrap.optimal_block_length(r)["stationary"].iloc[0]
    b_r2 = arch.bootstrap.optimal_block_length(r**2)["stationary"].iloc[0]
    return float(max(1.0, b_r, b_r2))


def stationary_bootstrap_blocks(
    T: int, n_reps: int, block: float, rng: np.random.Generator
) -> tuple:
    """
    Draw the blocks of stationary-bootstrap resamples: geometric lengths
    with mean `block`, uniform starts, last block cut so each resample has
    exactly T bars. Same distribution as `stationary_bootstrap_indices`.

    :return: (starts, lengths), each (n_reps, n_blocks); unused blocks
        have length 0
    """
    p_new = min(1.0, 1.0 / block)
    # Enough blocks that their total length passes T with near certainty;
    # topped up below if not.
    n_blocks = int(np.ceil(T * p_new * 1.5 + 10 * np.sqrt(T * p_new) + 10))
    lengths = rng.geometric(p_new, size=(n_reps, n_blocks))
    while np.any(lengths.sum(axis=1) < T):
        extra = rng.geometric(p_new, size=(n_reps, n_blocks))
        lengths = np.concatenate([lengths, extra], axis=1)
    starts = rng.integers(0, T, size=lengths.shape)
    end = np.cumsum(lengths, axis=1)
    begin = end - lengths
    # Cut each resample at T bars.
    lengths = np.clip(np.minimum(end, T) - begin, 0, None)
    return starts, lengths


def bootstrap_sr(
    r: np.ndarray, n_reps: int, block: float, rng: np.random.Generator
) -> np.ndarray:
    """
    Sharpe ratios of stationary-bootstrap resamples, from block sums.

    A resample is a chain of blocks, so its sum and sum of squares are
    sums of block sums, read from cumulative sums of the series repeated
    twice (blocks wrap around the end). This is O(number of blocks)
    instead of O(T) per resample.

    :param r: returns
    :param n_reps: number of resamples
    :param block: mean block length
    :param rng: random generator
    :return: resampled SRs, shape (n_reps,)
    """
    T = len(r)
    starts, lengths = stationary_bootstrap_blocks(T, n_reps, block, rng)
    # A block can be at most T bars long, so two copies cover every wrap.
    lengths = np.minimum(lengths, T)
    x2 = np.concatenate([r, r])
    c1 = np.concatenate([[0.0], np.cumsum(x2)])
    c2 = np.concatenate([[0.0], np.cumsum(x2**2)])
    s1 = (c1[starts + lengths] - c1[starts]).sum(axis=1)
    s2 = (c2[starts + lengths] - c2[starts]).sum(axis=1)
    mean = s1 / T
    var = (s2 - T * mean**2) / (T - 1)
    return mean / np.sqrt(var)


def p_value_bootstrap(
    r: np.ndarray,
    *,
    n_reps: int = 2000,
    seed: int = 0,
    block: Optional[float] = None,
    kind: str = "percentile",
) -> float:
    """
    One-sided p-value of H0: SR = 0 from the stationary bootstrap.

    :param r: returns
    :param n_reps: number of resamples
    :param seed: random seed
    :param block: mean block length; Politis-White if None
    :param kind: "percentile" (docs/01): the resampled SR* minus the
        estimate approximates the estimate minus the true SR, so
        p = P*[SR* - SR_hat >= SR_hat]; its smallest value is
        1 / (n_reps + 1). "se" (docs/01, C3): z-test with the bootstrap
        standard error, p = 1 - Phi(SR_hat / sd(SR*)), which has no such
        floor and is the one used inside multiple-testing corrections.
    :return: p-value
    """
    r = np.asarray(r, dtype=float)
    if block is None:
        block = block_length(r)
    rng = np.random.default_rng(seed)
    sr_hat = r.mean() / r.std(ddof=1)
    sr_star = bootstrap_sr(r, n_reps, block, rng)
    if kind == "se":
        se = sr_star.std(ddof=1)
        return float(scipy.stats.norm.sf(sr_hat / se))
    # The +1 terms keep the p-value above zero (Davison, Hinkley 1997).
    n_extreme = np.sum(sr_star - sr_hat >= sr_hat)
    return float((n_extreme + 1) / (n_reps + 1))


def long_run_variance(x: np.ndarray) -> float:
    """
    Long-run variance of a series: Bartlett (Newey-West) kernel with the
    Newey-West (1994) automatic bandwidth, from `arch.covariance.kernel`.

    :param x: series (centered inside)
    :return: long-run variance
    """
    k = arch.covariance.kernel.Bartlett(np.asarray(x, dtype=float))
    return float(k.cov.long_run[0, 0])


def p_value_hac(r: np.ndarray) -> tuple:
    """
    One-sided p-value of H0: SR = 0 with the long-run (HAC) variance of
    López de Prado and Porcu (2026), "On the Asymptotic Distribution of
    the Sharpe Ratio under Weak Dependence and Non-Gaussian Returns",
    SSRN 6738258, eqs. (4), (10), (11).

    V = grad' Omega grad, Omega the long-run covariance of
    u_t = (R_t - mu, (R_t - mu)^2 - sigma^2), grad = (1 / sigma,
    -mu / (2 sigma^3)). Equivalently V is the long-run variance of the
    influence series grad' u_t, used here. No AR(1) or GARCH model is
    assumed. Not pre-registered (docs/01, C5).

    :param r: returns
    :return: (z-statistic, p-value, V)
    """
    r = np.asarray(r, dtype=float)
    T = len(r)
    mu = r.mean()
    x = r - mu
    # Method-of-moments variance (divide by T), as in the paper's eq. (2).
    s2 = np.mean(x**2)
    s = math.sqrt(s2)
    infl = x / s - mu / (2 * s**3) * (x**2 - s2)
    V = long_run_variance(infl)
    z = (mu / s) * math.sqrt(T) / math.sqrt(V)
    return z, float(scipy.stats.norm.sf(z)), V


def p_value_fractional(r: np.ndarray, p: float) -> tuple:
    """
    One-sided p-value of H0: SR_p = 0 for the fractional signal-to-noise
    ratio SR_p = mu / (E|R - mu|^p)^(1/p) of López de Prado, Porcu,
    Zoonekynd, Engle (2026), SSRN 6568702, Section 6, Theorem 6.2.

    The paper's remedy when the fourth moment is infinite: for 1 < p < 2
    the scale needs only E|R|^(2p) < infinity. V_p = grad' B Sigma B'
    grad (eqs. 6.4, 6.5), computed as the long-run variance of the
    influence series
    m^(-1/p) X_t - mu / p m^(-1/p - 1) (|X_t|^p - m_p - q_p X_t),
    with X = R - mu and q_p = E[p X |X|^(p-2)] (the centering term of
    eq. 6.3). SR_p = 0 exactly when the mean is 0, so it tests the same
    null as the Sharpe ratio with a scale less driven by extremes. Not
    pre-registered (docs/01, C5).

    :param r: returns
    :param p: exponent in (1, 2]; p = 2 gives `p_value_hac`
    :return: (SR_p, z-statistic, p-value)
    """
    r = np.asarray(r, dtype=float)
    T = len(r)
    mu = r.mean()
    x = r - mu
    ax = np.abs(x)
    m = np.mean(ax**p)
    q = np.mean(p * x * ax ** (p - 2)) if p != 2 else 0.0
    a1 = m ** (-1 / p)
    a2 = -mu / p * m ** (-1 / p - 1)
    infl = a1 * x + a2 * (ax**p - m - q * x)
    V = long_run_variance(infl)
    sr_p = mu / m ** (1 / p)
    z = sr_p * math.sqrt(T) / math.sqrt(V)
    return sr_p, z, float(scipy.stats.norm.sf(z))


def hill_tail_index(r: np.ndarray, frac: float = 0.05) -> float:
    """
    Hill estimator of the tail index of |R - mean|, using the largest
    `frac` share of observations (same 5% choice as the 2026 paper's
    code, `estimate_tail_index`).

    :param r: returns
    :param frac: share of observations in the tail
    :return: tail index (a finite fourth moment needs more than 4)
    """
    a = np.sort(np.abs(np.asarray(r) - np.mean(r)))[::-1]
    k = max(int(frac * len(a)), 2)
    top = a[:k]
    return float(1 / np.mean(np.log(top / top[-1])))


def expected_max_sr(n_trials: float, variance: float) -> float:
    """
    Expected maximum of n_trials SR estimates under the null that all true
    SRs are zero (Bailey, López de Prado 2014, eq. for E[max]).

    E[max] = sqrt(V) [(1 - g) Phi^-1(1 - 1/K) + g Phi^-1(1 - 1/(K e))],
    g = Euler-Mascheroni constant.

    :param n_trials: number of independent trials K
    :param variance: variance of the SRs across trials
    :return: expected maximum SR
    """
    K = n_trials
    g = np.euler_gamma
    z1 = scipy.stats.norm.ppf(1 - 1 / K)
    z2 = scipy.stats.norm.ppf(1 - 1 / (K * math.e))
    return math.sqrt(variance) * ((1 - g) * z1 + g * z2)


def deflated_sr(m: Moments, n_trials: float, variance: float) -> float:
    """
    Deflated Sharpe ratio of the best of n_trials strategies (Bailey,
    López de Prado 2014): PSR with the benchmark set to the expected
    maximum SR under the null, and the variance at the estimate.

    :param m: moments of the best strategy
    :param n_trials: number of independent trials
    :param variance: variance of the SRs across trials
    :return: DSR (probability that the best SR is above the benchmark)
    """
    sr0 = expected_max_sr(n_trials, variance)
    # Bailey-López de Prado use T - 1 in the denominator.
    var = sr_variance(m.sr, m.T - 1, skew=m.skew, kurt=m.kurt)
    return psr(m.sr, sr0, var)


def effective_rank(C: np.ndarray) -> float:
    """
    Effective number of independent strategies from their correlation
    matrix: exp of the entropy of the normalized eigenvalues (Roy,
    Vetterli 2007), as suggested in the 2025 paper.

    :param C: correlation matrix
    :return: effective rank, between 1 and the matrix size
    """
    ev = np.linalg.eigvalsh(C)
    ev = ev[ev > 1e-12]
    p = ev / ev.sum()
    return float(math.exp(-np.sum(p * np.log(p))))


def ofdr(
    sr: float,
    T: int,
    *,
    sr1: float,
    p_h1: float,
    skew: float = 0.0,
    kurt: float = 3.0,
    rho: float = 0.0,
) -> float:
    """
    Posterior probability that a strategy is null given its observed SR
    or higher (2025 paper, "oFDR"): Bayes' rule with a prior share p_h1
    of true strategies whose SR is sr1, and the null SR 0.

    oFDR = p0 (1 - p_h1) / (p0 (1 - p_h1) + p1 p_h1), with
    p0 = P[SR_hat >= sr | SR = 0], p1 = P[SR_hat >= sr | SR = sr1], each
    with the variance at its own hypothesis (as in the paper's code).

    :return: posterior probability of the null
    """
    v0 = sr_variance(0.0, T, skew=skew, kurt=kurt, rho=rho)
    v1 = sr_variance(sr1, T, skew=skew, kurt=kurt, rho=rho)
    # Log tail probabilities: for a very high SR both p0 and p1 round to 0
    # in plain floating point.
    log_p0 = scipy.stats.norm.logsf(sr / math.sqrt(v0))
    log_p1 = scipy.stats.norm.logsf((sr - sr1) / math.sqrt(v1))
    odds = math.exp(log_p1 - log_p0) * p_h1 / (1 - p_h1)
    return 1 / (1 + odds)


def storey_pi0(p: np.ndarray, lam: float = 0.5) -> float:
    """
    Share of true nulls estimated from p-values (Storey 2002):
    pi0 = #{p > lam} / ((1 - lam) m), capped at 1.

    :param p: p-values
    :param lam: tuning value
    :return: pi0
    """
    p = np.asarray(p)
    return float(min(1.0, np.mean(p > lam) / (1 - lam)))
