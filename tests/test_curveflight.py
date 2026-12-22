import csv
import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
import yaml

from curveflight import site, study
from curveflight import strategy as st
from curveflight.curve import TENORS, Curve, load

ROOT = Path(__file__).parents[1]
CFG = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))
R = st.Rules(lookback=20, entry=2.0, exit=0.5, max_days=10, loss_limit=8, cost=0.5)


@pytest.fixture(scope="session")
def curve():
    return load(ROOT / "data" / "yields.csv")


@pytest.fixture(scope="session")
def found(curve):
    return study.run(curve, CFG)


def small(tmp_path, change=lambda rows: rows):
    rows = [["date", *TENORS]] + [[f"2020-01-{d:02d}", *["1.50"] * len(TENORS)] for d in range(1, 6)]
    p = tmp_path / "y.csv"
    with p.open("w", newline="") as f:
        csv.writer(f).writerows(change(rows))
    return p


# ---- the data ----
def test_data_is_complete(curve):
    assert len(curve.days) == 9248 and curve.days[0] == date(1990, 1, 2) and curve.days[-1] == date(2026, 12, 21)
    assert max(b - a for a, b in zip(curve.days, curve.days[1:], strict=False)) <= timedelta(days=5)


def test_known_days(curve):
    day = curve.days.index(date(2023, 3, 13))
    assert curve.tenor(2)[day - 1] - curve.tenor(2)[day] == pytest.approx(0.57)
    assert np.nanmin(curve.tenor(10)) == 0.52


def test_good_file_loads(tmp_path):
    assert len(load(small(tmp_path)).days) == 5


@pytest.mark.parametrize("row, col, value, message", [
    (2, 0, "2020-01-01", "repeated or out of order"),
    (3, 4, "", "2y is missing"),
    (3, 4, "150", "not a believable yield"),
    (3, 4, "-5", "not a believable yield"),
    (3, 4, "n/a", "could not convert"),
])
def test_bad_rows_are_refused(tmp_path, row, col, value, message):
    def change(rows):
        rows[row][col] = value
        return rows
    with pytest.raises(ValueError, match=message):
        load(small(tmp_path, change))


def test_missing_column_is_refused(tmp_path):
    with pytest.raises(ValueError, match="expected the columns"):
        load(small(tmp_path, lambda rows: [r[:-1] for r in rows]))


def test_unpublished_long_rates_are_allowed(tmp_path):
    def change(rows):
        rows[1][-1] = ""
        return rows
    assert np.isnan(load(small(tmp_path, change)).yields[0, -1])


# ---- the strategy ----
def test_fly_is_belly_minus_wings():
    y = np.full((1, len(TENORS)), 4.0)
    y[0, list(TENORS).index("5y")] = 4.10
    y[0, list(TENORS).index("10y")] = 4.04
    assert st.fly(Curve([date(2020, 1, 1)], y), (2, 5, 10))[0] == 8.0


def test_zscore_by_hand():
    x = np.array([0.0, 2, 4, 6, 10])
    assert st.zscore(x, 4)[4] == pytest.approx((10 - 3) / np.std([0, 2, 4, 6], ddof=1))
    assert np.isnan(st.zscore(x, 4)[:4]).all()


def test_flat_history_gives_no_signal():
    assert st.zscore(np.array([5.0] * 30 + [9.0]), 20)[-1] == 0


def wobble(jump, after):
    base = np.tile([0.0, 1.0], 15)
    return np.concatenate([base, [jump], after])


def test_trade_opens_the_day_after_the_signal():
    t = st.trades(wobble(6, [5, 3, 1, 0.5, 0.5, 0.5]), R)[0]
    assert (t.signal, t.start, t.side) == (30, 31, -1)


def test_trade_closes_the_day_after_the_gap_is_normal():
    x = wobble(6, [5, 3, 0.5, 0.0, 1.0, 0.5])
    t = st.trades(x, R)[0]
    assert t.why == "back" and t.end == 34 and t.gross == x[31] - x[34] == 5


def test_low_gap_is_bought():
    t = st.trades(wobble(-6, [-5, -3, 0.5, 0.0, 1.0]), R)[0]
    assert t.side == 1 and t.gross == 5


def test_loss_limit():
    t = st.trades(wobble(6, [6, 9, 15, 16, 16, 16]), R)[0]
    assert t.why == "loss" and t.end == 34 and t.gross == -10


def test_time_limit():
    t = st.trades(wobble(6, [6 + (i % 2) * 0.1 + i * 0.7 for i in range(30)]), st.Rules(20, 2, -9, 10, 99, 0.5))[0]
    assert t.why == "time" and t.end - t.start == 11


def test_trades_never_overlap(curve):
    done = st.trades(st.fly(curve, (2, 5, 10)), R)
    assert all(b.start > a.end for a, b in zip(done, done[1:], strict=False)) and len(done) > 200


def test_no_peeking(curve):
    """Changing the future must not change any trade that has already closed."""
    x = st.fly(curve, (2, 3, 5))[:3000]
    later = x.copy()
    later[2000:] += np.random.default_rng(1).normal(0, 20, 1000)
    a = [t for t in st.trades(x, R) if t.end < 2000]
    assert a and a == [t for t in st.trades(later, R) if t.end < 2000]


def test_daily_profit_adds_up(curve):
    x = st.fly(curve, (5, 7, 10))
    done = st.trades(x, R)
    assert st.daily(x, done, 0.5).sum() == pytest.approx(sum(t.net(0.5) for t in done))


def test_score_by_hand():
    p = np.array([1.0, 3.0])
    assert st.score(p) == pytest.approx(2 / np.std(p, ddof=1) * np.sqrt(252), abs=1e-6) and st.score(np.zeros(5)) == 0


# ---- the study ----
def test_rules_are_chosen_without_the_later_years(curve):
    cut = study.cut_at(curve, CFG)
    y = curve.yields.copy()
    y[cut:] = np.round(y[cut:] + np.random.default_rng(3).normal(0, 0.3, y[cut:].shape), 2)
    assert study.choose(Curve(curve.days, y), CFG) == study.choose(curve, CFG)


def test_best_rules_have_the_best_early_score(found):
    assert found["early"]["score"] == max(t["score"] for t in found["tried"]) and len(found["tried"]) == 9


def test_later_trades_start_after_the_split(curve, found):
    cut = study.cut_at(curve, CFG)
    assert curve.days[cut] == date(2013, 1, 2) and all(t.signal >= cut for d in found["_late"].values() for t in d)


def test_totals_agree(found):
    late = found["late"]
    assert sum(late["by_year"].values()) == pytest.approx(late["total_bp"])
    assert sum(f["net_bp"] for f in late["by_fly"].values()) == pytest.approx(late["total_bp"])
    assert sum(late["ended"].values()) == late["trades"] == sum(f["trades"] for f in late["by_fly"].values())


def test_higher_cost_never_helps(found):
    totals = [c["total_bp"] for c in found["costs"]]
    assert totals == sorted(totals, reverse=True)


def test_the_honest_result(found):
    """The README says the edge may be luck. This fails if the numbers stop supporting that."""
    low, high = found["late"]["per_year_range"]
    assert low < 0 < high and found["late"]["score"] < found["early"]["score"]
    assert next(c for c in found["costs"] if c["cost"] == 1)["score"] < 0


def test_same_answer_twice(curve, found):
    assert study.run(curve, CFG)["late"] == found["late"]


def test_unknown_split_day(curve):
    with pytest.raises(StopIteration):
        study.cut_at(curve, {"split": "2099-01-01"})


# ---- the page ----
def test_yields_survive_packing(curve):
    for col, text in zip(curve.yields.T, site.packed(curve), strict=True):
        last, out = 0, []
        for p in text.split(","):
            if p == "_":
                out.append(np.nan)
            else:
                last += int(p)
                out.append(last / 100)
        np.testing.assert_allclose(out, col, atol=1e-9)


def test_stops_are_in_order_and_true(curve):
    s = site.stops(curve)
    assert [x["i"] for x in s] == sorted(x["i"] for x in s) and s[0]["i"] == 0 and s[-1]["i"] == len(curve.days) - 1
    move = np.diff(curve.tenor(2))
    assert s[7]["i"] == int(np.argmin(np.round(move, 6))) + 1
    assert s[4]["i"] == int(np.argmin(np.round(np.diff(curve.tenor(10)), 6))) + 1
    rise = {}
    for d, v in zip(curve.days, curve.tenor(2), strict=True):
        rise.setdefault(d.year, [v, v])[1] = v
    assert max(rise, key=lambda y: rise[y][1] - rise[y][0]) == 2022


def test_page_has_one_data_slot_and_nothing_from_outside():
    html = (ROOT / "src" / "curveflight" / "flight.html").read_text(encoding="utf-8")
    assert html.count("/*DATA*/null") == 1 and not re.search(r'(src|href)="https?:', html)


def test_full_run(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "config.yml").write_bytes((ROOT / "config.yml").read_bytes())
    (tmp_path / "data" / "yields.csv").write_bytes((ROOT / "data" / "yields.csv").read_bytes())
    r = subprocess.run([sys.executable, "-m", "curveflight", "run", "--root", str(tmp_path)], capture_output=True, text=True, cwd=ROOT / "src")
    assert r.returncode == 0, r.stdout + r.stderr
    s = json.loads((tmp_path / "results" / "summary.json").read_text())
    rows = list(csv.DictReader((tmp_path / "results" / "trades.csv").open()))
    assert len(rows) == s["late"]["trades"] and sum(float(x["net_bp"]) for x in rows) == pytest.approx(s["late"]["total_bp"])
    assert (tmp_path / "docs" / "index.html").read_bytes() == (ROOT / "docs" / "index.html").read_bytes()


def test_missing_data_is_a_clear_error(tmp_path):
    (tmp_path / "config.yml").write_bytes((ROOT / "config.yml").read_bytes())
    r = subprocess.run([sys.executable, "-m", "curveflight", "run", "--root", str(tmp_path)], capture_output=True, text=True, cwd=ROOT / "src")
    assert r.returncode == 1 and "yields.csv" in r.stdout and "Traceback" not in r.stderr
