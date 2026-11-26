from catalyst_ls import backtest, config, diagnose, metrics, synthetic
from catalyst_ls.screen import FUNNEL_KEYS, Screener


def _cfg():
    return config.with_overrides(config.load(), long__revenue_growth_basis="yoy")


def test_funnel_counts_every_gate_and_is_cumulative():
    idx, panel, u = synthetic.example_scenario()
    cfg = _cfg()
    s = Screener(u, panel.features(cfg), cfg)
    longs, shorts = s.screen(idx[synthetic.GAP + 3])
    f = s.last_funnel
    assert set(FUNNEL_KEYS) <= set(f)
    assert f["universe"] >= f["has_price"] >= f["has_fundamentals"] >= f["size_and_liquidity"] == 10
    assert f["long_growth"] >= f["long_growth_cash"] >= f["long_setup"] >= f["long_with_catalyst"] == len(longs) == 1
    assert f["short_deterioration"] >= f["short_setup"] >= f["short_with_catalyst"] == len(shorts) == 1


def test_pairing_blocks_trades_when_one_side_is_empty():
    idx, panel, u = synthetic.example_scenario()
    u.companies["BBB"].events = []          # short loses its catalyst
    cfg = _cfg()
    rows = diagnose.run(u, panel, cfg, None, idx[300], idx[-1], variants=[
        ("base", {}), ("no pair", {"portfolio.require_pair": False}),
        ("catalyst optional", {"catalysts.require_for_short": False})])
    by = {r["variant"]: r for r in rows}
    assert by["base"]["trades"] == 0 and by["base"]["weeks_with_long"] > 0 and by["base"]["weeks_with_both"] == 0
    assert by["no pair"]["long_trades"] == 1 and by["no pair"]["short_trades"] == 0
    assert by["catalyst optional"]["trades"] == 2
    assert "Which rule is blocking trades" in diagnose.markdown(rows)


def test_funnel_summary_in_report():
    idx, panel, u = synthetic.example_scenario()
    cfg = _cfg()
    res = backtest.run(Screener(u, panel.features(cfg), cfg), panel.adj_open, panel.adj_close, cfg, None, idx[300], idx[-1])
    table, summary = metrics.funnel_summary(res.signals)
    assert summary["weeks_with_both"] > 0 and table.loc["universe", "avg_per_week"] == 10
    assert "Where candidates drop out" in metrics.report(res, {}, 0.03, cfg)
