# The data

`yields.csv` holds one row for each trading day from 2 January 1990 to 21 December 2026 (9,248 days). Each column is a loan length, and each value is the yearly rate in percent.

**Source:** US Department of the Treasury, [Daily Treasury Par Yield Curve Rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve). It is public US government data. I joined the 1990 to 2024 archive file with the 2025 and 2026 files, downloaded on 23 December 2026.

**What I changed**
- Kept the ten loan lengths with a long history and dropped the 1, 1.5, 2 and 4-month columns.
- Dropped 11 October 2010, a market holiday with an empty row.
- Put the dates in order and wrote them as year-month-day.

**What to know before using it**
- The 20-year rate starts in October 1993. The 30-year rate is missing from February 2002 to February 2006, when the Treasury did not sell that bond. These cells are left empty, and the page draws that land in grey.
- These are rates read off a fitted curve, not prices at which anyone traded.
- Rates are rounded to 0.01%, so a butterfly gap can only move in steps of half a basis point.
