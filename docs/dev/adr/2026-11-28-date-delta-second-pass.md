# Date delta distribution between two date columns in the second pass

Date: 2026-11-28. Status: proposed (lot 0 of the Deep Temporal Relations plan).
Contract: `docs/dev/scan/design.md` 20.46 (to be written in lot 3).

## Context

`date_order` (`docs/dev/scan/design.md` 20.38) counts, for a pair of date columns of a
dataset, how many records have the first date on or before the second, equal, or after it,
and lists the first broken records. However, it records nothing about the **magnitude** of
the elapsed durations (`second - first`): median turnaround, spread, negative lag
distribution, or long tails.

Computing exact or bounded duration histograms requires both columns on every record:

- **The Scan** reads each column independently and cannot compute row-level differences.
- **The Report** reads `analyses` alone and never reads the source.
- **The second pass** already replays both date columns per record via `DateSide` and
  `instant_key` (`scanner/secondpass/orders.py`).

## Decision

- Add a directed `PairAnalyzer`, `date_delta` (`first` -> `second`, measuring
  `second - first`), in `scanner/planner/analyzers/` and `scanner/secondpass/`.
- Reuse `orders.explore_dataset` on the row sample for pairs of the same `temporal_kind`
  (`date`, `datetime_naive`, `datetime_aware`), omitting `mask`/`hide` and repeated paths,
  plus explicit `AnalysisRequest` queries.
- Keep `deep.date_delta.automatic_pairs = 0` by default (matching `date_stats`, ADR
  `2026-11-25-numbers-by-date-part-second-pass`): runs under `--deep`, `--details`,
  `tabalyst insights`, or explicit requests, never automatically on `tabalyst report`.
- Express deltas in exact integer `"days"` when `temporal_kind == "date"`, and `"seconds"`
  when `temporal_kind` is `"datetime_naive"` or `"datetime_aware"`.
- Maintain bounded memory in a single source pass without knowing delta bounds beforehand:
  count distinct deltas in an exact table up to `deep.date_delta.max_values` (default
  `100_000`), emitting a `DenseHistogram` for small integer day spans (`<= 65_536`) or a
  `BinnedHistogram` from the table, and falling back to the power-of-two `Grid` (as
  `numeric_shape`, `design.md` 20.24) beyond `max_values` so counts and moments stay exact
  and quantiles carry certain bounds.
- Serialize `DateDeltaResult` (`kind: "date_delta"`) with `compared`,
  `excluded` (`DateOrderExclusions`), sign counts (`negative`, `zero`, `positive`),
  `numeric` (`NumericStats`), `quantiles`, `histogram`, and any `DateResolution` applied.

## Consequences

- Adds `kind: "date_delta"` to `AnalysisOutput`, bumping `tabalyst.scan.deep`
  `FORMAT_REVISION` (6 -> 7) and `tabalyst.report` `FORMAT_REVISION` (9 -> 10), with
  matching schema updates (`scripts/scan_schema.py`) and changelogs (implemented in lots
  1 and 3).
- `tabalyst report` without `--deep` keeps the exact same plan and runtime as before.
- Masked or hidden date columns remain excluded from exploration and results.
