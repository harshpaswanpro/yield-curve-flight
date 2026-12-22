"""Choose the rules on the early years, then test them once on the later years."""

from dataclasses import asdict, replace
from datetime import date

import numpy as np

from . import strategy as st
from .curve import Curve


def rules(cfg: dict, lookback: int, entry: float) -> st.Rules:
    return st.Rules(lookback, entry, cfg["exit"], cfg["max_days"], cfg["loss_limit_bp"], cfg["cost_bp"])


def name(wings) -> str:
    return "-".join(str(w) for w in wings)


def cut_at(curve: Curve, cfg: dict) -> int:
    day = cfg["split"] if isinstance(cfg["split"], date) else date.fromisoformat(cfg["split"])
    return next(i for i, d in enumerate(curve.days) if d >= day)


def book(curve: Curve, cfg: dict, r: st.Rules, first: int, last: int) -> tuple[dict[str, list[st.Trade]], np.ndarray]:
    """Run every butterfly between two rows. Returns the trades and the pooled daily profit."""
    all_trades, total = {}, np.zeros(last - first)
    for wings in cfg["flies"]:
        x = st.fly(curve, wings)[:last]
        done = st.trades(x, r, first)
        all_trades[name(wings)] = done
        total += st.daily(x, done, r.cost)[first:]
    return all_trades, total


def choose(curve: Curve, cfg: dict) -> tuple[st.Rules, list[dict]]:
    """Try the whole grid on the early years only and keep the best score."""
    cut, tried = cut_at(curve, cfg), []
    for lookback in cfg["grid"]["lookback"]:
        for entry in cfg["grid"]["entry"]:
            done, total = book(curve, cfg, rules(cfg, lookback, entry), 0, cut)
            tried.append({"lookback": lookback, "entry": entry, "score": round(st.score(total), 2), "trades": sum(map(len, done.values()))})
            tried[-1]["_exact"] = st.score(total)
    best = max(tried, key=lambda t: t["_exact"])
    for t in tried:
        del t["_exact"]
    return rules(cfg, best["lookback"], best["entry"]), tried


def describe(done: dict[str, list[st.Trade]], total: np.ndarray, cost: float) -> dict:
    flat = [t for d in done.values() for t in d]
    net, curve = np.array([t.net(cost) for t in flat]), np.cumsum(total)
    return {
        "trades": len(flat),
        "score": round(st.score(total), 2),
        "total_bp": round(float(net.sum()), 1),
        "gross_per_trade": round(float(np.mean([t.gross for t in flat])), 2),
        "net_per_trade": round(float(net.mean()), 2),
        "won": round(float((net > 0).mean()), 3),
        "worst_fall_bp": round(float((np.maximum.accumulate(np.maximum(curve, 0)) - curve).max()), 1),
        "days_held": round(float(np.mean([t.end - t.start for t in flat])), 1),
    }


def coin_flip(done: dict[str, list[st.Trade]], cost: float, n: int, seed: int) -> float:
    """Share of random directions, at the same times, that earn at least as much."""
    gross = np.array([t.gross for d in done.values() for t in d])
    sides = np.random.default_rng(seed).choice([-1.0, 1.0], size=(n, len(gross)))
    return round(float(((sides @ gross) >= gross.sum() - 1e-6).mean()), 3)


def spread_of_yearly(total: np.ndarray, days: list[date], n: int, seed: int) -> list[float]:
    """95% range for profit in a year, resampling whole months so that joined-up trades stay together."""
    months = np.array([d.year * 12 + d.month for d in days])
    sums = np.array([total[months == m].sum() for m in np.unique(months)])
    picks = np.random.default_rng(seed).integers(0, len(sums), size=(n, len(sums)))
    return [round(float(v), 1) for v in np.percentile(sums[picks].mean(axis=1) * 12, [2.5, 97.5])]


def run(curve: Curve, cfg: dict) -> dict:
    cut, end = cut_at(curve, cfg), len(curve.days)
    best, tried = choose(curve, cfg)
    early, early_total = book(curve, cfg, best, 0, cut)
    late, late_total = book(curve, cfg, best, cut, end)
    days = curve.days[cut:]
    years = sorted({d.year for d in days})
    by_year = {y: round(float(late_total[[d.year == y for d in days]].sum()), 1) for y in years}
    costs = []
    for c in cfg["costs_to_try"]:
        done, total = book(curve, cfg, replace(best, cost=c), cut, end)
        costs.append({"cost": c, "score": round(st.score(total), 2), "total_bp": describe(done, total, c)["total_bp"]})
    return {
        "data": {"days": end, "first": curve.days[0].isoformat(), "last": curve.days[-1].isoformat(), "split": curve.days[cut].isoformat()},
        "rules": asdict(best),
        "tried": tried,
        "early": describe(early, early_total, best.cost),
        "late": {
            **describe(late, late_total, best.cost),
            "per_year_bp": round(float(late_total.sum() / len(late_total) * 252), 1),
            "per_year_range": spread_of_yearly(late_total, days, cfg["shuffles"], cfg["seed"]),
            "coin_flip": coin_flip(late, best.cost, cfg["shuffles"], cfg["seed"]),
            "by_year": by_year,
            "by_fly": {k: {"trades": len(v), "net_bp": round(sum(t.net(best.cost) for t in v), 1)} for k, v in late.items()},
            "ended": {w: sum(t.why == w for d in late.values() for t in d) for w in ("back", "time", "loss", "end")},
        },
        "costs": costs,
        "_late": late,
        "_total": late_total,
    }


def today(curve: Curve, cfg: dict, r: st.Rules) -> list[dict]:
    """Where each butterfly stands on the last day in the file."""
    out = []
    for wings in cfg["flies"]:
        x = st.fly(curve, wings)
        z = float(st.zscore(x, r.lookback)[-1])
        call = "stay out" if abs(z) < r.entry else "expect it to narrow" if z > 0 else "expect it to widen"
        out.append({"day": curve.days[-1].isoformat(), "butterfly": name(wings), "gap_bp": round(float(x[-1]), 1), "stretch": round(z, 2), "rule_says": call})
    return out
