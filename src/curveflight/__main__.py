"""curveflight run: check the data, choose the rules, test them, write the results and the page."""

import argparse
import csv
import json
import logging
import sys
from pathlib import Path

import yaml

from . import charts, site, study
from .curve import load

log = logging.getLogger("curveflight")


def write_trades(path: Path, curve, done: dict, cost: float) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["butterfly", "signal", "opened", "closed", "view", "gross_bp", "net_bp", "closed_because"])
        rows = [(curve.days[t.start], k, t) for k, v in done.items() for t in v]
        for _, k, t in sorted(rows, key=lambda r: (r[0], r[1])):
            view = "widen" if t.side > 0 else "narrow"
            w.writerow([k, curve.days[t.signal], curve.days[t.start], curve.days[t.end], view, f"{t.gross:g}", f"{t.net(cost):g}", t.why])


def run(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    curve = load(root / "data" / "yields.csv")
    log.info("%d days checked, %s to %s", len(curve.days), curve.days[0], curve.days[-1])
    found = study.run(curve, cfg)
    late, _ = found.pop("_late"), found.pop("_total")
    r = study.rules(cfg, found["rules"]["lookback"], found["rules"]["entry"])
    now = study.today(curve, cfg, r)
    out = root / "results"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(json.dumps({**found, "now": now}, indent=1) + "\n", encoding="utf-8", newline="\n")
    write_trades(out / "trades.csv", curve, late, r.cost)
    charts.draw(curve, found, root / "assets")
    site.write_page(root / "docs" / "index.html", site.page_data(curve, cfg, found, now))
    log.info("rules chosen on the early years: %d days, entry at %.1f", r.lookback, r.entry)
    log.info("score %.2f before the split, %.2f after it", found["early"]["score"], found["late"]["score"])
    return found


def main() -> None:
    p = argparse.ArgumentParser(prog="curveflight", description=__doc__)
    p.add_argument("command", choices=["run"])
    p.add_argument("--root", type=Path, default=Path.cwd(), help="folder with config.yml and data/")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    try:
        run(a.root)
    except (OSError, ValueError) as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
