"""Three still charts for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .curve import Curve  # noqa: E402

INK, SOFT, BLUE, RED = "#26223a", "#77738a", "#2a78d6", "#d4452f"
plt.rcParams.update({
    "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT, "axes.edgecolor": "#cfccd8",
    "axes.spines.top": False, "axes.spines.right": False, "svg.hashsalt": "curveflight", "figure.facecolor": "white",
})


def save(fig, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=130, metadata={"Software": None})
    plt.close(fig)


def draw(curve: Curve, study: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(curve.days, curve.tenor(2), color=RED, lw=1.4)
    ax.plot(curve.days, curve.tenor(10), color=BLUE, lw=1.4)
    ax.set_ylim(0, 10)
    ax.set_ylabel("yield, %")
    ax.set_title("36 years of US rates: 2-year (red) and 10-year (blue)", loc="left")
    ax.text(curve.days[int(np.argmax(curve.days >= np.datetime64("1996-06-01")))], 7.3, "10-year", color=INK)
    ax.text(curve.days[int(np.argmax(curve.days >= np.datetime64("2002-06-01")))], 0.5, "2-year", color=INK)
    save(fig, out / "rates.png")

    fig, ax = plt.subplots(figsize=(9, 4))
    years = list(study["late"]["by_year"])
    values = list(study["late"]["by_year"].values())
    bars = ax.bar(range(len(years)), values, tick_label=years, width=0.6, color=[BLUE if v >= 0 else RED for v in values])
    ax.bar_label(bars, [f"{v:+.0f}" for v in values], padding=3, color=INK, fontsize=10)
    ax.axhline(0, color=SOFT, lw=0.8)
    ax.set_ylabel("basis points after costs")
    ax.set_title("Profit by year in the years the rules had never seen", loc="left")
    save(fig, out / "by_year.png")

    fig, ax = plt.subplots(figsize=(9, 3.6))
    costs = study["costs"]
    bars = ax.bar([f"{c['cost']:g} bp" for c in costs], [c["score"] for c in costs], width=0.5, color=[BLUE if c["score"] >= 0 else RED for c in costs])
    ax.bar_label(bars, [f"{c['score']:+.2f}" for c in costs], padding=3, color=INK)
    ax.axhline(0, color=SOFT, lw=0.8)
    ax.margins(y=0.18)
    ax.set_xlabel("cost of one trade, in and out")
    ax.set_ylabel("score (return / risk)")
    ax.set_title("A small rise in cost is enough to turn the profit into a loss", loc="left")
    save(fig, out / "costs.png")
