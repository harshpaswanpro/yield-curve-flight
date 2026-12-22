"""Write docs/index.html: one self-contained page where the yields are a landscape."""

import json
from datetime import date
from pathlib import Path

import numpy as np

from .curve import TENORS, Curve
from .study import name


def packed(curve: Curve) -> list[str]:
    """Each tenor as day-to-day changes in basis points, which is a third of the size. '_' means not published."""
    out = []
    for col in np.round(curve.yields * 100).T:
        last, parts = 0, []
        for v in col:
            if np.isnan(v):
                parts.append("_")
            else:
                parts.append(str(int(v) - last))
                last = int(v)
        out.append(",".join(parts))
    return out


def stops(curve: Curve) -> list[dict]:
    """Places worth visiting. Every figure in the text is read from the data, never typed in."""
    two, ten, bill = curve.tenor(2), curve.tenor(10), curve.tenor(0.25)

    def at(day: str) -> int:
        d = date.fromisoformat(day)
        return next(i for i, x in enumerate(curve.days) if x >= d)

    def drop(x: np.ndarray, i: int) -> str:
        return f"{x[i - 1] - x[i]:.2f}"

    a94, b94, end22, inv = at("1994-01-03"), at("1995-01-03") - 1, at("2022-12-30"), int(np.argmin(np.round(ten - two, 6)))
    low, q08, q09, svb = int(np.argmin(ten)), at("2008-09-17"), at("2009-03-18"), at("2023-03-13")
    y00, end, start22 = at("2000-12-01"), len(ten) - 1, at("2022-01-03")
    rows = [
        (0, "The start", f"January 1990. Every rate from 6 months to 30 years sits near 8%, and the 10-year pays {ten[0]:.2f}%."),
        (b94, "The 1994 climb", f"The 2-year rate went from {two[a94]:.2f}% to {two[b94]:.2f}% in one year. Bond prices fall when rates rise."),
        (y00, "Upside down", f"Late 2000. Two years pays {two[y00]:.2f}% and ten years pays {ten[y00]:.2f}%. A recession began in 2001."),
        (q08, "Rush for safety", f"Two days after Lehman Brothers failed, the 3-month rate fell {drop(bill, q08)} points in a day, to {bill[q08]:.2f}%."),
        (q09, "The Fed buys bonds", f"The Fed said it would buy long-term Treasuries. The 10-year fell {drop(ten, q09)} points that day, its biggest fall."),
        (low, "The lowest point", f"The 10-year touches {ten[low]:.2f}%, the lowest in this data. Short rates are almost at sea level."),
        ((start22 + end22) // 2, "The wall", f"In 2022 the 2-year went from {two[start22]:.2f}% to {two[end22]:.2f}%, its biggest rise in any year here."),
        (svb, "One wild Monday", f"After Silicon Valley Bank failed, the 2-year fell {drop(two, svb)} points in a day, its biggest one-day drop here."),
        (inv, "Deepest inversion", f"The 10-year pays {two[inv] - ten[inv]:.2f} points less than the 2-year. The land slopes down to the right."),
        (end, "The edge of the data", f"The last day in the file. The 2-year pays {two[end]:.2f}% and the 10-year {ten[end]:.2f}%."),
    ]
    return [{"i": i, "name": n, "text": t} for i, n, t in sorted(rows)]


def page_data(curve: Curve, cfg: dict, study: dict, now: list[dict]) -> dict:
    first = curve.days[0]
    return {
        "first": first.isoformat(),
        "steps": ",".join(str((b - a).days) for a, b in zip(curve.days, curve.days[1:], strict=False)),
        "tenors": list(TENORS),
        "years": list(TENORS.values()),
        "yields": packed(curve),
        "stops": stops(curve),
        "flies": [{"name": name(w), "at": [list(TENORS.values()).index(t) for t in w]} for w in cfg["flies"]],
        "rules": {k: study["rules"][k] for k in ("lookback", "entry", "exit", "max_days", "loss_limit", "cost")},
        "split": study["data"]["split"],
        "tried": study["tried"],
        "early": study["early"],
        "late": study["late"],
        "costs": study["costs"],
        "now": now,
    }


def write_page(out: Path, data: dict) -> None:
    template = Path(__file__).with_name("flight.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("the page template has no single data slot")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
