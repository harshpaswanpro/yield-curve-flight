# Butterfly over the yield curve

> **Does a popular bond trade still pay?** Not enough. After costs it could be zero, so I would not trade it.

[![tests](https://github.com/harshpaswanpro/yield-curve-flight/actions/workflows/ci.yml/badge.svg)](https://github.com/harshpaswanpro/yield-curve-flight/actions/workflows/ci.yml)

36 years of US interest rates as a landscape you can fly over, and an honest test of a common trading idea: **butterfly spreads that return to normal**.

**[Open the live page](https://harshpaswanpro.github.io/yield-curve-flight/)**

![A tour of the page](assets/tour.gif)

## The result in one minute

A butterfly compares one interest rate with the average of a shorter one and a longer one. When that gap is stretched, the idea says it will go back to normal.

I tried nine sets of rules on 1990 to 2012, kept the best, and then tested it **once** on 2013 to 2026.

| | 1990 to 2012 (used to choose) | 2013 to 2026 (never seen) |
|---|---|---|
| Score (return / risk) | 0.44 | **0.18** |
| Trades | 360 | 239 |
| Profit per trade before costs | 1.20 bp | 0.70 bp |
| Profit per trade after costs | 0.70 bp | 0.20 bp |
| Worst fall | 46 bp | 58 bp |

1 bp is 0.01%.

**I would not trade this.** The gap does tend to return: random bets at the same moments never earned as much in 2,000 tries. But the move is small, and costs take most of it. The likely yearly profit runs from -4.9 to +11.2 bp, so it could be zero. At 1 bp a trade it loses money.

![Score at different costs](assets/costs.png)
![Profit by year](assets/by_year.png)

![2-year and 10-year rates since 1990](assets/rates.png)

## What you can do on the page

- **Fly.** Height is the rate, left is a 3-month loan, right is a 30-year loan. Ten stops cover 2008, the near-zero years, the 2022 climb and more. The butterfly's wings lift or drop with the real gap between the 2, 5 and 10-year rates.
- **Trade in the fog.** You land on a real day with the date hidden and the future covered. Choose a side, watch the days appear, and close when you like. The rule plays the same trade.
- **Test the rules.** Move five sliders and 36 years of trades are run again in your browser. It counts your tries, because searching harder makes past results look better than they are.
- **Speed maths.** 30 questions in 6 minutes, with a quick method for each one you miss.

It works with a keyboard, on a phone, and with reduced motion turned on. The 3D is plain WebGL with no libraries.

## How the test stays fair

1. **No peeking.** A signal is measured against earlier days only and traded at the next day's close, going in and coming out. A test scrambles the future and checks that closed trades do not change.
2. **Rules chosen first.** Another test replaces every later rate with noise and checks that the same rules are chosen.
3. **Limits on every trade.** Close when the gap is normal again, after 20 days, or after losing 8 bp.
4. **Costs included.** 0.5 bp a trade, with results shown from 0 to 1.5 bp.
5. **A likely range, not one number.** Whole months are resampled 2,000 times.

## What this does not show

- These are rates from a curve the Treasury fits, not prices you could trade at. Some of the return to normal may come from that fitting.
- Rates are rounded to 0.01%. A typical signal is only about 3 bp from its usual level, so rounding matters.
- It ignores the interest earned or paid while holding a trade, and the real cost of three legs could be above 0.5 bp.
- Four butterflies share some of the same rates, so 239 trades are fewer than 239 independent bets.

This is a study, not investment advice.

## Run it

```bash
pip install -e ".[dev]"
curveflight run     # checks the data, runs the study, writes results/, assets/ and docs/index.html
pytest              # 35 tests
```

Or with Docker: `docker build -t curveflight . && docker run --rm curveflight`

Every assumption is in [`config.yml`](config.yml).

| Path | What it holds |
|---|---|
| `src/curveflight/curve.py` | Loads the rates and stops on missing, repeated or impossible values |
| `src/curveflight/strategy.py` | The gap, the signal and the trades |
| `src/curveflight/study.py` | Choosing the rules, the later test, costs and the likely range |
| `src/curveflight/site.py`, `flight.html` | The 3D page |
| `results/summary.json`, `results/trades.csv` | Every number above, and all 239 trades |
| `data/` | The rates and [where they came from](data/README.md) |

GitHub runs the code checks and tests on Python 3.11 and 3.13 on each push. The page repeats the strategy in JavaScript. I compared the two on 48 sets of rules and periods, and all 20,091 trades matched.

Data: US Department of the Treasury, daily par yield curve rates, 2 January 1990 to 21 December 2026.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
