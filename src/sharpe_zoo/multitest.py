"""
Multiple-testing corrections over the whole zoo (docs/01, "Multiple
testing").

References:
- Benjamini, Hochberg (1995), JRSS B 57(1).
- Benjamini, Yekutieli (2001), Annals of Statistics 29(4).
- Holm (1979), Scandinavian Journal of Statistics 6(2).
- White (2000), "A Reality Check for Data Snooping", Econometrica 68(5).
- Hansen (2005), "A Test for Superior Predictive Ability", JBES 23(4).
- Romano, Wolf (2005), "Stepwise Multiple Testing as Formalized Data
  Snooping", Econometrica 73(4).
The bootstrap tests use `arch.bootstrap` (K. Sheppard), with losses equal
to minus the strategy returns and a zero-return benchmark.

Import as:

import sharpe_zoo.multitest as szmult
"""

import dataclasses
import logging
from typing import Dict

import arch.bootstrap
import numpy as np
import pandas as pd
import statsmodels.stats.multitest as smm

_LOG = logging.getLogger(__name__)


def adjust(p: pd.Series, alpha: float = 0.05) -> pd.DataFrame:
    """
    Benjamini-Hochberg, Benjamini-Yekutieli and Holm on one set of p-values.

    The p-values are one-sided at the docs/01 level: a strategy passes
    when its adjusted p-value is below `alpha` / 2 = 2.5%, which matches
    the two-sided 5% convention of the naive |t| > 1.96 rule.

    Note: docs/01 says "Benjamini and Hochberg at q = 5%". With one-sided
    p-values and the |t| > 1.96 convention this is q = 2.5% on one-sided
    p-values, the same as q = 5% on two-sided p-values for the strategies
    with SR > 0.

    :param p: one-sided p-values indexed by strategy
    :param alpha: two-sided level
    :return: one column of pass/fail per method
    """
    out = {}
    for method in ["fdr_bh", "fdr_by", "holm"]:
        ok = p.notna()
        rej = pd.Series(False, index=p.index)
        rej[ok] = smm.multipletests(p[ok], alpha=alpha / 2, method=method)[0]
        out[method] = rej
    return pd.DataFrame(out)


@dataclasses.dataclass
class BootstrapResults:
    """
    Results of the bootstrap data-snooping tests.
    """

    # White's Reality Check p-value for "the best strategy beats zero".
    reality_check_p: float
    # Hansen's SPA p-value (consistent version).
    spa_p: float
    # Strategies that Romano-Wolf step-down finds beating zero.
    stepm: list


def bootstrap_tests(
    daily: pd.DataFrame,
    *,
    block: float,
    n_reps: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> BootstrapResults:
    """
    Reality Check, SPA and Romano-Wolf step-down on the zoo.

    White's RC is the non-studentized SPA "upper" p-value (every strategy
    recentred at its mean, as in White 2000). SPA uses Hansen's studentized
    "consistent" p-value. StepM is studentized, family-wise level `alpha`
    two-sided, i.e. one-sided `alpha` / 2.

    :param daily: day x strategy returns on a common grid (no NaN)
    :param block: mean block length of the stationary bootstrap
    :param n_reps: bootstrap resamples
    :param seed: random seed
    :param alpha: two-sided level
    :return: results
    """
    losses = -daily.to_numpy()
    bench = np.zeros(len(daily))
    rc = arch.bootstrap.SPA(
        bench,
        losses,
        reps=n_reps,
        block_size=max(1, int(round(block))),
        bootstrap="stationary",
        studentize=False,
        seed=seed,
    )
    rc.compute()
    spa = arch.bootstrap.SPA(
        bench,
        losses,
        reps=n_reps,
        block_size=max(1, int(round(block))),
        bootstrap="stationary",
        studentize=True,
        seed=seed,
    )
    spa.compute()
    stepm = arch.bootstrap.StepM(
        bench,
        pd.DataFrame(losses, columns=daily.columns),
        size=alpha / 2,
        reps=n_reps,
        block_size=max(1, int(round(block))),
        bootstrap="stationary",
        studentize=True,
        seed=seed,
    )
    stepm.compute()
    return BootstrapResults(
        reality_check_p=float(rc.pvalues["upper"]),
        spa_p=float(spa.pvalues["consistent"]),
        stepm=list(stepm.superior_models),
    )


def counts(table: pd.DataFrame, cols: Dict[str, str]) -> pd.Series:
    """
    Count strategies passing each test.

    :param table: one row per strategy, bool columns
    :param cols: label -> column name
    :return: label -> count
    """
    return pd.Series({k: int(table[v].sum()) for k, v in cols.items()})
