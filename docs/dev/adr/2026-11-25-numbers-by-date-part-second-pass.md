# The numbers of a column by part of a date are an analysis of the second pass

Date: 2026-11-25. Status: accepted (implemented with the Insights sections). The maintainer asked for counts and sums of the numeric
columns by year, year-month and day of the week in `insights.json`; the place and the shape
of the analysis are the proposal. Contract: `docs/dev/scan/design.md` 20.45.

## Context

Insights wants, for a numeric column, its count and sum by value of a category and by part
of a date. The first already exists: `category_stats` (20.23) writes, per category, the
count, sum, mean, spread and quantiles over every row. The second does not: `datetime_parts`
(20.25) counts the dates by year-month, day of the week and hour, with no number attached.

Three places could compute it:

- **The Scan.** It reads each column alone with bounded memory and keeps a sample; an exact
  sum by period needs both columns of every row. `tabalyst scan` must stay the fast first
  pass and is never automatic.
- **Insights.** It reads the profile alone, never the source (ADR
  `2026-11-25-insights-reuses-report-chain`); it cannot sum what no analysis wrote.
- **The second pass.** It already reads pairs of columns over every row, with shared feeds,
  checks against the Scan, a cost model and a confirmation.

## Decision

- A new directed `PairAnalyzer`, `date_stats` (date then number), in the second pass. It
  reuses the number feed of the correlations, the moments and partial sums of
  `category_stats` and the reading of the dates of `datetime_parts`, through a new shared
  `DateCoder` read through the `CodeFeed` of the tables.
- Groups by year-month (by year beyond `deep.date_stats.max_months`), day of the week and
  hour, each with count, sum, mean, spread, extremes and signs. No histogram or quantile per
  period.
- Never automatic (utility 40, `deep.date_stats.automatic_pairs` 0, no exploration on the row sample):
  `report --deep`, `report --details` and `tabalyst insights` run the listed pairs, bounded
  by `deep.date_stats.max_candidates`.
- The years of a month result are merged at render time, as the counts per year of
  `datetime_parts` are.

## Consequences

- A new kind in `analyses`: second-pass format revision 6, Report profile revision 7, two
  schemas and both format changelogs change.
- `tabalyst report` without `--deep` gives the same plan as before.
- A forced second pass on a wide file with many dates and numbers reads more pairs; the
  candidate budget bounds it and the estimate shows it before a costly run.
- Insights can draw sums and means over time on the date and numeric column pages.
- The limits of `category_stats` (20 pairs, 30 categories) stay as they are; widening them
  for Insights is a separate choice.
