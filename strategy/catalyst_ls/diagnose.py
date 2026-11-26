"""Relax one rule at a time and count trades, to show which rule is blocking the strategy."""
from __future__ import annotations

from . import backtest, config, metrics
from .screen import Screener

# (label, overrides). Each variant changes only what it names; the last combines the biggest relaxations.
VARIANTS = [
    ("As configured", {}),
    ("Revenue growth year-on-year instead of quarter-on-quarter", {"long.revenue_growth_basis": "yoy"}),
    ("No pairing: longs and shorts trade independently", {"portfolio.require_pair": False}),
    ("Catalyst optional (adds to score only)", {"catalysts.require_for_long": False, "catalysts.require_for_short": False}),
    ("Catalyst window 60 days instead of 30", {"catalysts.lookback_days": 60}),
    ("Long drawdown 10% instead of 15%", {"long.min_drawdown_from_high": 0.10}),
    ("Exit only when fundamentals fail", {"portfolio.exit_mode": "fundamentals"}),
    ("YoY revenue + no pairing + catalyst optional", {
        "long.revenue_growth_basis": "yoy", "portfolio.require_pair": False,
        "catalysts.require_for_long": False, "catalysts.require_for_short": False}),
]


def run(u, panel, cfg, rf, start, end, insider_fetch=None, variants=VARIANTS, log=None) -> list[dict]:
    rows = []
    for label, overrides in variants:
        vcfg = config.with_overrides(cfg, **{k.replace(".", "__"): v for k, v in overrides.items()})
        if log:
            log(f"  variant: {label}")
        screener = Screener(u, panel.features(vcfg), vcfg, insider_fetch=insider_fetch)
        res = backtest.run(screener, panel.adj_open, panel.adj_close, vcfg, rf, start, end)
        ts = metrics.trade_stats(res.trades)
        _, fs = metrics.funnel_summary(res.signals)
        st = metrics.stats(metrics.strategy_returns(res, vcfg), rf if rf is not None and not rf.empty else vcfg["costs"]["fallback_risk_free"])
        rows.append({
            "variant": label, "overrides": overrides,
            "trades": ts.get("trades", 0), "long_trades": ts.get("long_trades", 0), "short_trades": ts.get("short_trades", 0),
            "weeks": fs.get("weeks", 0), "weeks_with_long": fs.get("weeks_with_long", 0),
            "weeks_with_short": fs.get("weeks_with_short", 0), "weeks_with_both": fs.get("weeks_with_both", 0),
            "total_return": st.get("total_return"), "sharpe": st.get("sharpe"), "max_drawdown": st.get("max_drawdown"),
        })
    return rows


def markdown(rows: list[dict]) -> str:
    def f(x, pct=False):
        if x is None or x != x:
            return "n/a"
        return f"{x:+.1%}" if pct else f"{x:.2f}"
    lines = ["# Which rule is blocking trades", "",
             "Each row relaxes one rule and re-runs the same backtest. A big jump in trades means that rule was the bottleneck.", "",
             "| Variant | Trades (L/S) | Weeks with long / short / both | Total return | Sharpe | Max DD |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['variant']} | {r['trades']} ({r['long_trades']}/{r['short_trades']}) | "
                     f"{r['weeks_with_long']} / {r['weeks_with_short']} / {r['weeks_with_both']} of {r['weeks']} | "
                     f"{f(r['total_return'], True)} | {f(r['sharpe'])} | {f(r['max_drawdown'], True)} |")
    return "\n".join(lines) + "\n"
