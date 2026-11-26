# Tabalyst Insights: design

Status: phase 1 (2026-11-25). ADR `2026-11-25-insights-reuses-report-chain`.

## 1. Purpose

Tabalyst Insights writes web pages to explore the columns of a dataset one by one. Phase 1
sets up the command, the files and the pages with what the report already prints. The next
phases build the column pages by type of column, with several Apache ECharts charts each.

## 2. Input and profile

- `tabalyst insights INPUT...` takes what `tabalyst report` takes (CSV, JSON, JSONL, Excel,
  scan documents with `--scan`) and runs the same chain: scan, second pass, profile.
- The second pass is always forced (`deep=True`): Insights reads the profile of
  `tabalyst report --deep`, never another document. The confirmation of a costly pass follows
  rule R1 (`--yes`, exit code `3`, `ConfirmationRequired`).
- `deep.mode: off` in the configuration is a `ConfigurationError`: the pages are built on
  the second pass, and silently writing them without it would break the promise above.
- The pages read the profile alone (`ReportProfile`, `dataset_views`), never the source.

## 3. Files

| Source | Main page | Profile | Column pages |
| --- | --- | --- | --- |
| `data.csv`, `data.json`, `data.xlsx` | `data.insights.html` | `data.insights.json` | `data.insights/col-NN-<slug>.html` |
| `--all-collections` | `shop.<slug>.insights.html` | `shop.<slug>.insights.json` | `shop.<slug>.insights/` |
| `-o out.html` | `out.html` | `out.json` | `out/` |

- The suffix `.insights` keeps every file apart from those of `tabalyst report` and from the
  source (a JSON source `data.json` and its profile `data.insights.json`).
- `executions.json` is shared with the other commands of the folder.
- The column pages are named by `reporting.column_pages`, as the `--details` pages of the
  report. With `--force`, the pages of columns the source lost are removed; only a page whose
  generator is `Tabalyst Insights column` (or a report column page) is ever removed.

## 4. Pages

### 4.1 Main page (`templates/insights_index.html`)

- The shell of the report: brand `Tabalyst Insights`, dataset selector, theme and print
  buttons, footer, `report.js`, `theme.css`.
- The header of a dataset (`dataset_header`, eyebrow `Dataset insights`).
- One section, `01 / Structure`: the Columns table of the report (`columns_panel`), each
  column name linking to its page.
- `<meta name="generator" content="Tabalyst Insights">`.

### 4.2 Column page (`templates/insights_column.html`)

- The header of the column page of the report (`column_header`, eyebrow
  `Column insights`): name, position, path, rows, previous and next column, a link back to
  all the columns, the type strip and the flags. The flags are not links (no Findings
  section yet).
- One section, `01 / Summary`: the summary of the column page of the report
  (`column_summary`), built by `report_column_page.column_page`.
- `<meta name="generator" content="Tabalyst Insights column">`.

### 4.3 Shared parts

The report and Insights print the same blocks from the same macros, so that a change of the
report reaches Insights:

- `templates/report_parts.html`: the table tools and cells, the dataset header and the
  Columns panel, shared by `report.html` and `insights_index.html`.
- `templates/column_parts.html`: the header and the summary of a column page, shared by
  `column.html` and `insights_column.html`.

Moving them out of `report.html` and `column.html` changed no byte of the rendered pages
other than blank lines.

## 5. Code

- `insights_service.generate_insights`: the public boundary (exported by `tabalyst`).
- `report_service.run_report_batch(layout=)`: the batch shared with `generate_reports`;
  `layout` chooses the names (`insights_name`, `collection_insights_name`), the label of the
  overwrite check and the second pass.
- `service.write_scanned_report(layout=)` and `_write_report(layout=)`: the same JSON,
  checks and history, with the pages of the layout.
- `reporting.render_insights_report` and `render_insights_column`.
- `cli/insights.py`: the command; it prints with `cli.report.print_batch_result`.

## 6. Next phases

- Column pages by type of column (numeric, date, text, category, identifier), each with
  several Apache ECharts charts. They will load the library from the CDN pinned in
  `report_charts.ECHARTS`, as the chart pages of the report do
  (`docs/dev/report/chart-pages.md`), and keep every figure in a table that reads without
  JavaScript.
- The data of the charts comes from `analyses` of the profile (histograms, frequencies,
  periods), computed at render time.
