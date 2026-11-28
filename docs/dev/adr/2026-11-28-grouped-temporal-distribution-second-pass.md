# Grouped temporal distribution by category in the second pass

Date: 2026-11-28. Status: proposed (lot 0 of the Deep Temporal Relations plan).
Contract: `docs/dev/scan/design.md` 20.47 (to be written in lot 3).

## Context

`temporal_distribution` (`design.md` 20.10) counts dates per day, month, or year for a
single column, and `date_stats` (`design.md` 20.45, ADR
`2026-11-25-numbers-by-date-part-second-pass`) summarizes numeric columns by period,
weekday, and hour. `date_stats` explicitly left out crossing a date column with a
category column (`design.md` 20.45 "Left out").

To plot category volumes over time (multi-series timelines) and measure temporal category
drift in `deep.json` and `tabalyst insights`, the JSON profile needs exact counts per
period and category across every row.

## Decision

- Add a directed `PairAnalyzer`, `grouped_temporal_distribution` (`field = date`,
  `partner = category`, matching `date_stats` orientation), in `scanner/planner/analyzers/`
  and `scanner/secondpass/`.
- Reuse the shared `CodeFeed` channels: `DateCoder` (`secondpass/datestats.py`) for the date
  column and `CategoryCoder` (`scanner/features.py`) for the category column, avoiding
  duplicate cell parsing across pairs.
- Determine granularity (`day` <= 732 days, `month` <= 60 years, else `year`) before reading
  from `TemporalFacts.span_days`, matching `temporal_distribution`.
- Cap category axes using the shared rule of `category_stats` (`design.md` 20.23): up to
  `max_categories` (default 30) plus `other`, or every value up to `max_distinct` (100)
  when the Scan holds the complete frequency table.
- Keep `deep.grouped_temporal.automatic_pairs = 0` by default; provide listing budget
  overrides under `insights.deep.grouped_temporal` (`max_candidates: 200`,
  `max_columns: 50`, `max_work: 5_000_000`, `list_unassociated: true`) following ADR
  `2026-11-26-insights-candidate-budgets` without changing result keys.
- Serialize `GroupedPeriodCounts` (`kind: "grouped_periods"`) with `categories: TableAxis`,
  sorted non-empty `periods`, per-category series aligned on `periods`, exclusions
  (`date_missing`, `category_missing`, `both_missing`, `ambiguous`, `unplaced`), and
  `TableAssociation` (Cramér's V over period × category).
- Support `source: "samples"` (`requires_source: false`) when the Scan holds a complete
  row sample covering both fields.

## Consequences

- Adds `kind: "grouped_periods"` to `AnalysisOutput`, sharing the `tabalyst.scan.deep` (7)
  and `tabalyst.report` (10) format revision bumps with `date_delta` (implemented in lots 2
  and 3).
- Memory per pair remains bounded and small (`periods × max_distinct` integer counters).
- Enables passive multi-series time charts in `tabalyst insights` (lot 4) without reading
  the source at render time.
