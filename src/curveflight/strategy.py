"""Butterfly spreads: trade the belly against its wings when their gap is stretched."""

from dataclasses import dataclass

import numpy as np

from .curve import Curve


@dataclass(frozen=True)
class Rules:
    lookback: int
    entry: float
    exit: float
    max_days: int
    loss_limit: float
    cost: float


@dataclass(frozen=True)
class Trade:
    signal: int  # day the rule fired, by row
    start: int  # day the position was opened, always the day after
    end: int
    side: int  # +1 gains when the gap widens, -1 when it narrows
    gross: float  # basis points
    why: str

    def net(self, cost: float) -> float:
        return self.gross - cost


def fly(curve: Curve, wings: tuple[float, float, float]) -> np.ndarray:
    """Belly yield minus the average of its wings, in basis points."""
    a, b, c = (curve.tenor(t) for t in wings)
    return np.round((b - (a + c) / 2) * 100, 6)


def zscore(x: np.ndarray, n: int) -> np.ndarray:
    """How far each day sits from the previous n days, in their standard deviations. Never looks ahead."""
    out = np.full(len(x), np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(x, n)[:-1]
    sd = windows.std(axis=1, ddof=1)
    out[n:] = np.where(sd > 0.3, (x[n:] - windows.mean(axis=1)) / np.where(sd > 0.3, sd, 1), 0)
    return np.round(out, 9)


def trades(x: np.ndarray, r: Rules, first: int = 0, last: int | None = None) -> list[Trade]:
    """Walk through the days once. A signal on one day is traded at the next day's close, in and out."""
    z, last = zscore(x, r.lookback), len(x) - 1 if last is None else last
    out, i = [], max(first, r.lookback)
    while i < last - 1:
        if not abs(z[i]) >= r.entry:
            i += 1
            continue
        side, start = -int(np.sign(z[i])), i + 1
        j, why = start, "end"
        while j < last:
            j += 1
            made = side * (x[j] - x[start])
            if j == last:
                break
            if made <= -r.loss_limit:
                why = "loss"
            elif -side * z[j] <= r.exit:
                why = "back"
            elif j - start >= r.max_days:
                why = "time"
            if why != "end":
                j += 1
                break
        out.append(Trade(i, start, j, side, round(float(side * (x[j] - x[start])), 6), why))
        i = j
    return out


def daily(x: np.ndarray, done: list[Trade], cost: float) -> np.ndarray:
    """Profit by day in basis points, with the cost charged on the day a trade closes."""
    p = np.zeros(len(x))
    for t in done:
        p[t.start + 1 : t.end + 1] += t.side * np.diff(x[t.start : t.end + 1])
        p[t.end] -= cost
    return p


def score(p: np.ndarray) -> float:
    """Yearly return divided by yearly risk (the Sharpe ratio, on basis points)."""
    sd = p.std(ddof=1)
    return 0.0 if sd == 0 else round(float(p.mean() / sd * np.sqrt(252)), 6)
