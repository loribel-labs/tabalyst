# Tabalyst Insights reuses the chain of the Report and its page parts

Date: 2026-11-25. Status: proposed (Insights, phase 1). The maintainer chose the inputs, the
file names and a public command; the shared chain and macros are the proposal.

## Context

Tabalyst Insights is a new command that writes a main page with every column and a page for
each column, to be enriched with charts by type of column. It must read the same JSON as
`tabalyst report --deep`, take the same inputs and options, and look exactly like the report
with `--details`. Copying the batch of `generate_reports` (about 250 lines of planning,
confirmation and writing) or the templates of the report would make the two drift apart.

## Decision

- **One chain.** `report_service.run_report_batch(layout=)` holds the batch of
  `generate_reports` and of `generate_insights`. The layout chooses the file names
  (`.insights` suffix), forces the second pass and selects the pages that
  `service._write_report` renders. The JSON profile, the overwrite checks and the execution
  history stay common. `generate_reports` keeps its signature.
- **No collision.** Insights writes `<stem>.insights.html` and `<stem>.insights.json`, never
  the files of the report nor a source.
- **Shared macros.** The blocks Insights shows are moved out of `report.html` and
  `column.html` into `report_parts.html` and `column_parts.html` and imported by both
  products. The report renders the same bytes, blank lines aside.
- **Second pass required.** `deep.mode: off` is an error for Insights, not a silent fallback.

## Consequences

- A change of the Columns table, of the dataset header or of the column summary reaches both
  products; a test of the report covers Insights' parts too.
- Insights pages are new templates (`insights_index.html`, `insights_column.html`): the
  coming chart sections by type of column do not touch the report.
- Options added to `tabalyst report` must be considered for `tabalyst insights` (same
  service, separate CLI adapter).
