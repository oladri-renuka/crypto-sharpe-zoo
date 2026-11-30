"""
Known-answer tests for sharpe_zoo.panel and sharpe_zoo.zoo on small
hand-made panels.
"""

import numpy as np
import pandas as pd
import pytest

import sharpe_zoo.panel as szpane
import sharpe_zoo.zoo as szzoo


def _bars(closes, start="2021-01-01", freq="D", gaps=None) -> pd.DataFrame:
    t = pd.date_range(start, periods=len(closes), freq=freq, tz="UTC")
    if gaps:
        t = t + pd.to_timedelta(
            np.cumsum([gaps.get(i, 0) for i in range(len(t))]), "D"
        )
    return pd.DataFrame(
        {"open_time": t, "close": closes, "volume": 1.0, "quote_volume": 1.0}
    )


def test_zoo_has_264_strategies() -> None:
    specs = szzoo.all_specs()
    assert len(specs) == 264
    assert len({s.name for s in specs}) == 264
    fam = pd.Series([s.family for s in specs]).value_counts()
    assert fam["MOM"] == 72 and fam["TSM"] == 24 and fam["HREV"] == 60


def test_leveraged_tokens() -> None:
    assert szpane.is_leveraged_token("BTCUP")
    assert szpane.is_leveraged_token("ETHBEAR")
    assert not szpane.is_leveraged_token("JUP")
    assert not szpane.is_leveraged_token("SUP")


def test_split_segments_jump_gap_and_real_crash() -> None:
    # Bar 3: x100 jump (token swap) -> new segment.
    # Bar 6: -99.9% drop -> kept as a real return.
    # Bar 8: 40-day gap -> new segment.
    closes = [1.0, 1.1, 1.0, 100.0, 101.0, 100.0, 0.1, 0.11, 0.12]
    bars = _bars(closes, gaps={8: 40})
    out = szpane.split_segments(bars, "ABC", pd.Timedelta(1, "D"))
    assert list(out["coin"]) == ["ABC"] * 3 + ["ABC#1"] * 5 + ["ABC#2"]
    assert np.isnan(out["ret"].iloc[3]) and np.isnan(out["ret"].iloc[8])
    assert out["ret"].iloc[6] == pytest.approx(0.1 / 100 - 1)


def _panel(n_days=60, n_coins=25, seed=0) -> szpane.Panel:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-01", periods=n_days, freq="D")
    cols = [f"C{i}" for i in range(n_coins)]
    ret = pd.DataFrame(rng.normal(0, 0.05, (n_days, n_coins)), idx, cols)
    close = (1 + ret).cumprod()
    qvol = pd.DataFrame(1e6, idx, cols)
    traded = close.notna()
    surv = pd.Series(True, cols)
    el = szpane.daily_eligibility(close, qvol, traded, surv)
    return szpane.Panel(close, ret, qvol, el, surv)


def test_eligibility_age_and_volume() -> None:
    p = _panel()
    p.qvol.iloc[:, 0] = 1e3
    el = szpane.daily_eligibility(
        p.close, p.qvol, p.close.notna(), p.is_survivor
    )
    # Age: first 30 days not eligible.
    assert not el["all"].iloc[29].any() and el["all"].iloc[30, 1:].all()
    # Volume below $100k never eligible.
    assert not el["all"]["C0"].any()


def test_top100_ranks_among_survivors() -> None:
    idx = pd.date_range("2021-01-01", periods=40, freq="D")
    cols = [f"C{i}" for i in range(150)]
    close = pd.DataFrame(1.0, idx, cols)
    # C0..C49 have the highest volume but are dead today.
    qvol = pd.DataFrame(1e6, idx, cols)
    qvol.iloc[:, :50] = 1e8
    surv = pd.Series([i >= 50 for i in range(150)], cols)
    el = szpane.daily_eligibility(close, qvol, close.notna(), surv)
    assert el["top100"].iloc[-1].sum() == 100
    assert el["top100"].iloc[-1, :50].all()
    assert el["surv_top100"].iloc[-1].sum() == 100
    assert not el["surv_top100"].iloc[-1, :50].any()


def test_formation_weights_quintiles() -> None:
    idx = pd.date_range("2021-01-01", periods=1, freq="D")
    cols = [f"C{i}" for i in range(25)]
    sig = pd.DataFrame([np.arange(25.0)], idx, cols)
    elig = pd.DataFrame(True, idx, cols)
    w = szzoo.formation_weights(sig, elig, 5).iloc[0]
    assert w.iloc[-5:].tolist() == pytest.approx([0.2] * 5)
    assert w.iloc[:5].tolist() == pytest.approx([-0.2] * 5)
    assert w.iloc[5:20].abs().sum() == 0
    # Weights are float32 to fit the hourly panel in memory.
    assert w.sum() == pytest.approx(0, abs=1e-6)


def test_formation_weights_need_min_coins() -> None:
    idx = pd.date_range("2021-01-01", periods=1, freq="D")
    cols = [f"C{i}" for i in range(19)]
    sig = pd.DataFrame([np.arange(19.0)], idx, cols)
    w = szzoo.formation_weights(sig, pd.DataFrame(True, idx, cols), 5)
    assert w.abs().sum().sum() == 0


def test_tsm_weights() -> None:
    idx = pd.date_range("2021-01-01", periods=1, freq="D")
    cols = [f"C{i}" for i in range(20)]
    sig = pd.DataFrame([[1.0] * 15 + [-1.0] * 5], idx, cols)
    w = szzoo.formation_weights(sig, pd.DataFrame(True, idx, cols), 0).iloc[0]
    assert w.iloc[0] == pytest.approx(1 / 20)
    assert w.iloc[-1] == pytest.approx(-1 / 20)


def test_run_portfolio_hand_computed() -> None:
    # One coin long, one short, constant weights; H = 1.
    idx = pd.date_range("2021-01-01", periods=5, freq="D")
    ret = pd.DataFrame(
        {"A": [0, 0.1, 0.2, -0.1, 0.05], "B": [0, 0.0, 0.1, 0.1, 0.0]}, idx
    )
    w = pd.DataFrame({"A": 1.0, "B": -1.0}, idx).astype("float32")
    w.attrs["n_valid"] = pd.Series(25, idx)
    out = szzoo.run_portfolio(w, ret, 1)
    assert out.gross.index[0] == idx[1]
    assert out.gross.tolist() == pytest.approx([0.1, 0.1, -0.2, 0.05])
    # Turnover: 2 at the first formation, then 0.
    assert out.turnover.tolist() == pytest.approx([2, 0, 0, 0])
    assert out.net.iloc[0] == pytest.approx(0.1 - 2 * szzoo.COST_PER_TURNOVER)


def test_run_portfolio_overlapping_holding() -> None:
    # Weight on A formed only at day 0, H = 2: held during days 1 and 2 at
    # half size. The sample starts after both sub-portfolios exist.
    idx = pd.date_range("2021-01-01", periods=4, freq="D")
    ret = pd.DataFrame({"A": [0, 0.1, 0.1, 0.1]}, idx)
    w = pd.DataFrame({"A": [1.0, 0.0, 0.0, 0.0]}, idx).astype("float32")
    w.attrs["n_valid"] = pd.Series(25, idx)
    out = szzoo.run_portfolio(w, ret, 2)
    assert out.gross.index[0] == idx[2]
    assert out.gross.tolist() == pytest.approx([0.05, 0.0])


def test_halted_coin_earns_zero() -> None:
    idx = pd.date_range("2021-01-01", periods=3, freq="D")
    ret = pd.DataFrame({"A": [0, np.nan, 0.3]}, idx)
    w = pd.DataFrame({"A": [1.0, 0.0, 0.0]}, idx).astype("float32")
    w.attrs["n_valid"] = pd.Series(25, idx)
    out = szzoo.run_portfolio(w, ret, 1)
    assert out.gross.iloc[0] == 0.0


def test_signal_directions() -> None:
    p = _panel()
    mom = szzoo.compute_signal("MOM", 7, p)
    rev = szzoo.compute_signal("REV", 7, p)
    assert np.allclose(mom.dropna(), -rev.dropna())
    vol = szzoo.compute_signal("VOL", 7, p)
    # Long low volatility: the signal is minus the std.
    assert (vol.dropna() <= 0).all().all()


def test_coin_level_cost_matches_flat_cost() -> None:
    # With the same cost for every coin, the coin-level cost equals the
    # flat cost x turnover of run_portfolio.
    p = _panel()
    sig = szzoo.compute_signal("MOM", 7, p)
    w = szzoo.formation_weights(sig, p.eligible["all"], 5)
    out = szzoo.run_portfolio(w, p.ret, 7)
    flat = pd.DataFrame(szzoo.COST_PER_TURNOVER, p.ret.index, p.ret.columns)
    cost = szzoo.coin_level_cost(w, 7, flat, out.gross.index)
    assert np.allclose(out.gross - cost, out.net, atol=1e-7)
