"""Load the Treasury's daily par yields and refuse anything that looks wrong."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

TENORS = {"3m": 0.25, "6m": 0.5, "1y": 1, "2y": 2, "3y": 3, "5y": 5, "7y": 7, "10y": 10, "20y": 20, "30y": 30}
NEEDED = ("6m", "1y", "2y", "3y", "5y", "7y", "10y")


@dataclass(frozen=True)
class Curve:
    days: list[date]
    yields: np.ndarray  # one row a day, one column a tenor, in percent; NaN where nothing was published

    def tenor(self, years: float) -> np.ndarray:
        return self.yields[:, list(TENORS.values()).index(years)]


def load(path: Path) -> Curve:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or set(rows[0]) != {"date", *TENORS}:
        raise ValueError(f"{path.name}: expected the columns date, {', '.join(TENORS)}")
    days, values = [], []
    for n, row in enumerate(rows, 2):
        day = date.fromisoformat(row["date"])
        if days and day <= days[-1]:
            raise ValueError(f"line {n}: {day} is repeated or out of order")
        line = [float(row[t]) if row[t] else np.nan for t in TENORS]
        for t, v in zip(TENORS, line, strict=True):
            if np.isnan(v) and t in NEEDED:
                raise ValueError(f"line {n}: {t} is missing")
            if not np.isnan(v) and not -1 <= v <= 20:
                raise ValueError(f"line {n}: {t} is {v}, which is not a believable yield")
        days.append(day)
        values.append(line)
    return Curve(days, np.array(values))
