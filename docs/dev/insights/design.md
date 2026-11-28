# Tabalyst Insights: design

Status: phase 1 (2026-11-25). ADR `2026-11-25-insights-reuses-report-chain`.

## 1. Purpose

Tabalyst Insights writes web pages to explore the columns of a dataset one by one. Phase 1
sets up the command, the files and the pages with what the report already prints. The next
phases build the column pages by type of column, with several Apache ECharts charts each.

## 2. Input and profile

- `tabalyst insights INPUT...` takes what `tabalyst report` takes (CSV, JSON, JSONL, Excel,
  scan documents with `--scan`) and runs the same chain: scan, second pass, profile.
- The second pass is always forced (`deep=True`): Insights writes the profile of
  `tabalyst report --deep`, with the candidate budgets of 2.1, never another
  document. The confirmation of a costly pass follows rule R1 (`--yes`, exit code `3`,
  `ConfirmationRequired`).
- `deep.mode: off` in the configuration is a `ConfigurationError`: the pages are built on
  the second pass, and silently writing them without it would break the promise above.
- The pages read the profile alone (`ReportProfile`, `dataset_views`), never the source.

### 2.1 Candidate budgets of Insights

Status: implemented (2026-11-26). ADR
`2026-11-26-insights-candidate-budgets`.

**Need.** A page shows a column against the other columns only for the pairs the second
pass computed. A forced pass selects every listed candidate within the memory budget, so
the listing budgets decide what a page can show. With the defaults, the insurance demo
lists 19 of the 51 defined category × number pairs (`deep.stats.max_candidates` 20), and
most numeric pages miss categories that explain them. The Report needs short lists; the
pages of Insights need every pair.

A second rule hides pairs whatever the budget: the exploration lists a `category_stats` pair
only when its corrected correlation ratio on the row sample is above 0 (20.23). With few
rows per group the correction brings it to 0. On the CRM demo (200,000 rows, 297 rows with
an amount in the sample), `city` (29 groups in the sample) and `province_code` (11) score 0
and are left out, while they explain 3.1% and 0.6% of the variance of the amount over the
whole file. Insights sets `list_unassociated`: those pairs are listed after the others,
within `max_candidates`.

**What changes, and only that.** Insights reads its own values for the settings that
decide which pairs are listed, never for a setting that changes a result:

| Setting for Insights | Report (`deep.`) | Insights default |
| --- | --- | --- |
| `insights.deep.stats.max_candidates` | 20 | 200 |
| `insights.deep.stats.max_columns` | 50 | 50 |
| `insights.deep.stats.max_work` | 1,000,000 | 5,000,000 |
| `insights.deep.stats.list_unassociated` | false | true |
| `insights.deep.date_stats.max_candidates` | 40 | 200 |

- These are exploration and listing settings: they are not part of the key of any result
  (design 20.4, CACHE-02). `max_categories`, `max_distinct`, `bins`,
  `date_stats.max_months` and every other key setting stay in `deep` alone, shared by
  Report and Insights.
- The object accepts only the five settings above (`extra="forbid"`). A key setting under
  `insights.deep` is a `ConfigurationError` that names the `deep` path to use instead,
  never a value silently ignored.
- For an Insights run, the effective settings are `deep` with these five values replaced.
  `tabalyst insights` reads `insights.deep` only; `tabalyst report`, `report --deep`,
  `report --details` and `tabalyst scan --deep` never read it.
- No new command-line option: an option for each budget would multiply the flags for a
  setting few runs change. The configuration file is the place.
- The cost stays explicit: more pairs feed the estimate, and a pass beyond the thresholds
  asks for confirmation (rule R1) as before. The `insurance-insights` demo computes 58
  `category_stats` pairs, all of the 60 possible but the 2 the sample cannot score; its 24
  `date_stats` pairs are listed under both budgets. The CRM demo goes from 10 to 24 pairs.

**The shared second-pass document.** Report and Insights of one source share
`<stem>.deep.json` beside the Scan. Checked in the code (2026-11-26):

- The base of a document (`PlanBase`) holds the hash of the Scan configuration, not of
  `deep`, so a run with other budgets stands on the same base.
- Results are reused by key (`reusable_results`). Since the four budgets are in no key, a
  Report run reuses every pair an Insights run computed, and the reverse.
- `write_deep` keeps the complete results of the stored document that the new plan did not
  select. A Report run after Insights keeps the extra pairs in the file, and the next
  Insights run reads nothing again.
- The profile of a run is built from its own outcome (`AnalysesBlock.deep`), not from the
  merged file, so `report.json` keeps the pairs of the Report plan whether Insights ran
  before or not.

A different key setting for each command would break all of this: each run would make the
other's results stale and replace them, so alternating the two commands would recompute
the same pairs every time. That is why only budgets differ.

**All the categories of a column.** `max_categories` (30, the rest is `other`) is a key
setting and stays common. A category the Scan lists in full keeps every value instead, up
to `max_distinct` (100), numeric or text, for both commands (Scan design 20.23): a city of
70 values gets 70 groups and no `other`. The budget is deterministic (the bound of a
category, in the memory estimate); Report prints at most 25 groups of a result, so its
tables keep their length, and stored results of a text category are computed again once.
A category the Scan lists only in part keeps its 30 most frequent values and `other`.

**Implementation.**

- `config.py`: `InsightsDeepStats`, `InsightsDeepDateStats`, `InsightsDeep` and
  `InsightsSettings` (`deep`), then `SettingsFile.insights`.
- `report_service.run_report_batch` (layout `insights`): `InsightsDeep.apply` puts the four
  values in the `deep` section the chain is planned and run with.
- Tests (`tests/report/test_insights_budgets.py`): a key setting under `insights.deep` is
  refused; a Report run after Insights reuses the shared pairs, lists its own 20 and leaves
  the others in the shared document.
- Public pages: `docs/en/reference/configuration.md` (the `insights` object) and
  `docs/en/insights/index.md`. The `insurance-insights` demo is regenerated.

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

### 4.4 Numeric column page

A column with a histogram in the second pass (and whose exposure is not `mask` or `hide`)
adds five sections after the Summary, built by `insights_numeric.numeric_dashboard` and
printed by the macro of `templates/insights_numeric.html`:

| Section | Content | Source in `analyses` |
| --- | --- | --- |
| `02 / Key figures` | total, mean and median, quartiles, high outliers, completeness, distinct | Scan numeric block, `numeric_shape` |
| `03 / Distribution` | histogram by equal widths, logarithmic and equal counts, with cumulative curve, median, mean, quartiles, fence at 1.5 IQR | `numeric_histogram`, `numeric_shape` |
| `04 / By category` | mean, median, total or count per category (every group of the result, in the order of the labels), and the distribution inside each category (each with its color on both charts up to
`insights.charts.max_colored_categories`, 20; beyond, bars of one color and the
distribution of the 20 largest); the titles name the number, the category and the measure; up to 6 category columns ranked by the share of the variance they explain | `category_stats` (`partner` is the column) |
| `05 / By date` | total, mean or count of the numbers by month, year, day of the week and hour of a date column, with a table per grouping; up to 6 date columns ranked by the share of the variance the periods explain | `date_stats` (`partner` is the column) |
| `06 / Detailed tables` | every class of every histogram | same as 03 |

- `05 / By date` is the macro `by_date` of `templates/insights_timeline.html`, built by
  `insights_timeline.timeline_views`, shared with the date page (4.5) with the sides
  reversed. The years of a month result are merged there (counts and extremes exact, the
  sum by `fsum`); a result already grouped by year has no month view.
- Every figure is in a table that reads without JavaScript. `static/insights.js` draws the
  charts from the JSON the page inlines once (`data-ins-data`), with the ECharts library
  pinned in `report_charts.ECHARTS`; without it a message points to the tables.
- A column or a category column that masks or hides its values is never drawn.
- A range slider under the axis selects part of a chart: always on the histograms, the
  distribution inside the largest categories and the records per period, on the bars by
  period beyond 40 of them, and on the bars by category when their names do not all fit.
  The table keeps every row.
- The bars by category show every group of the result, and their names all or none
  (`labelPlan`): a name cannot be guessed from its neighbours as a date can, so a skipped
  label would mislead. The width of the plot divided by the bars in view gives each bar a
  slot; the names show level when the widest (measured with a canvas, cut at 120 pixels
  with an ellipsis) fits the slot, at 35 degrees when the slot leaves 12 pixels between
  neighbouring names, and are hidden otherwise, with the slider and a hint under the axis
  (`Narrow the slider to read the names`). The plan is computed again on each move of the
  slider (`datazoom`) and each change of width; the tooltip names the bar in every case.
  The bars come in the order of the table (`natural_order`: the names, or the values of a
  numeric category); **Largest first** (`data-cat-sort`, `barGroups`) sorts them by the
  measure, the mean for `Mean and median`, with `other` last; it follows **Measure** and
  shows the slider from the start again. The table keeps its order.
  The bars by period and the distribution keep the labels ECharts spaces out
  (`hideOverlap`): their classes are in order, so a skipped label is read from its
  neighbours.
- The distribution inside the largest categories draws a number of few values value by
  value (`insights_numeric.value_classes`): when the Scan lists every value, fewer than
  the bins, each bin that holds one is labelled by it and the empty bins are left out.
  The page has no reader of the conventions of the source, so a value that is not a plain
  number (`1,5`) keeps the bins as they are.
- The distribution follows **Measure**: the share of the category (for `Mean and median`),
  the count or the total of each class. A class of one value gives an exact total (count
  times the value); a class of several, an estimate from its middle, and the caption says
  `total, est.`. **Log scale** applies to it too; on that scale the curves are straight and
  break at an empty class.
- The legend of the distribution stays when it fits on one line of the chart (measured
  with a canvas); otherwise a **Legend** button opens it in a box the reader drags by its
  handle. A bar or an entry of either legend highlights its curve on hover and hides or
  shows it on click (`cat.hidden`, kept until another column is chosen); the bars of a
  hidden curve fade, and a redraw keeps the range of the slider. The fit is
  measured again when the chart changes width. `max_colored_categories` reaches the page
  as `data-colored` on each `data-ins-scope` block.
- **Log scale** switches the bars by category and by period to a logarithmic axis that
  starts at the power of ten below the smallest bar; a figure of 0 or below has no bar.
- A click on a bar of the view by year opens the view by month (it has the slider beyond 12
  months) narrowed to the months of that year.

### 4.5 Date column page

A column with `temporal_distribution` in the second pass (and an exposure other than `mask`
or `hide`) adds `02 / Over time`, built by `insights_dates.date_dashboard`
(`templates/insights_dates.html`): the dates placed, first, last and periods, a chart of the
records per period, the same table, and for each numeric column of the dataset the exact
records shared with it (`missing_matrix`). The other date columns of the dataset are series
of the chart, unselected in the legend until the reader clicks them.

When `date_stats` crossed the column with numeric columns (its `field`; the number is the
`partner`), the page adds `Numbers over time` (`#by-date`): the `by_date` macro of 4.4 with
the date fixed and the numeric columns as the choice, ranked the same way.

When `grouped_temporal_distribution` (`grouped_periods`) crossed the column with category
columns (its `field`; the category is the `partner`), `insights_grouped_time.grouped_time_views`
adds `Over time by category` (`#grouped-time`, macro `by_grouped_time` of
`templates/insights_grouped_time.html`): up to 6 category columns ranked by Cramér's V, a
passive ECharts multi-series chart (lines or stacked bars, slider beyond 12 periods,
`max_colored_categories` and draggable **Legend** box when needed), and one accessible
`Period × Category` table per pair (up to `MAX_PERIODS` rows, 600).

When `date_delta` crossed the column with another date column (as `first` or `second`,
keeping the `first -> second` orientation of `second - first`), `insights_deltas.delta_views`
adds `Elapsed durations` (`#date-deltas`): up to 6 pairs, summary metrics (compared count,
negative/zero/positive shares, mean, median, range), an ECharts histogram (`DenseHistogram`
or `BinnedHistogram` with log-counts toggle and `0`/mean/median marks), and per-pair
accessible tables with quantiles and exclusions. Pairs with `compared == 0` or `min == max`
render cleanly without division by zero, and any pair whose partner has `mask` or `hide`
exposure is excluded.

### 4.6 Category column page

A column that `category_stats` crossed with numeric columns (its `field`; the numeric column
is the `partner`) adds `By category`, built by `insights_categories.category_dashboard`
and printed by the `by_category` macro of `templates/insights_numeric.html`, which the numeric
page uses too (section 04) with the sides reversed: here the category is fixed and the
numeric columns vary, ranked by the share of their variance the categories explain
(`insights_numeric.dimension_views`). Categories are ordered by `natural_order`. A category
column or a numeric column that masks or hides its values is never drawn.

When `grouped_temporal_distribution` (`grouped_periods`) crossed the column with date
columns (its `partner`; the date is the `field`), the page adds `Over time`
(`#category-over-time`), sharing `by_grouped_time` and `insights_grouped_time.grouped_time_views`
with the date page with the sides reversed: the date columns vary, ranked by Cramér's V.
A category column with `grouped_periods` and no numeric `category_stats` pairs still renders
`Over time`.

A column can be both (a numeric column of few values, `memory_gb`): the page then has the
numeric sections and `07 / As a category` (id `as-category`, followed by `08 / Over time` if
`grouped_periods` exists); section numbers across date, identifier, text and category blocks increment
sequentially and every section keeps a distinct `id`. Each block (numeric, date, identifier, text, category)
sits in a `data-ins-scope` element with its data and `static/insights.js`, which reads and
draws only inside its own block; the page loads the chart library once, before the blocks, and only
when at least one chart is present.

### 4.7 Text column page

Columns whose classification family is `text`, `contact`, `geographic`, `web_network` or `other`
(excluding `numeric`, `temporal`, `identifier` and pure `categorical` columns so existing
Category pages keep their structure) add up to six sections built by `insights_text.text_dashboard`
and printed by `templates/insights_text.html`. A `text` column that is also a category and
carries dedicated text/pattern/form analyses keeps its `By category` / `Over time` sections
after the Text block.

| Section (`id`) | Content | Source in `analyses` / `ColumnView` |
| --- | --- | --- |
| `Text overview` (`#text-overview`) | Key figures (values, distinct count, string length min/max/mean/median, words/lines/digits when `text_profile` exists, fingerprint uniqueness when `fingerprint_distinct` exists) | `column.string_profile`, `field.string_lengths`, `column.distinct`, `text_profile`, `fingerprint_distinct` |
| `Lengths & patterns` (`#text-lengths`) | Length distribution ECharts bar chart (`dataZoom` beyond 30 distinct lengths, `Log counts` toggle) + pattern coverage horizontal bar chart (`Occurrences` / `Distinct` toggle when `pattern_validation` exists, plus outside/excluded counts) and accessible tables | `length_distribution` or `field.string_lengths`, `pattern_validation` or `column.patterns` |
| `Text composition` (`#text-composition`) | Word, line and digit-share buckets (`Words / Lines / Digit share` selector) and Unicode script/category shares + top characters | `text_profile`, `character_profile` or `column.characters` |
| `Values & residuals` (`#text-values`) | Top frequent values (`exact_frequencies` or complete Scan frequencies), repeated values (`duplicates_report` / `duplicates_limited`), repeated long-text digests (`fingerprint_distinct`), and residuals by source/state (`residual_values`: `pattern:other`, `detector:invalid`, `detector:not_matched`, reasons, listed values) | `exact_frequencies`, `duplicates_report`, `fingerprint_distinct`, `residual_values` |
| `Sensitive forms` (`#sensitive-forms`) | For `exposure == "mask"` only: validated mask counts (`is_valid_forms_result`, respecting `min_count` floor with `other_forms`/`other_values`) and detector classes (`ip_address`, `phone`) | `sensitive_forms` |
| `Category cross-tabs` (`#text-relations`) | Cross-tabulations where a non-hidden category column crossed this column (`pattern`, `length`, `prefix`), ranked by corrected Cramér's V, stacked ECharts bars and contingency table | `category_crosstab` (`partner` is the column) |

- **Exposure (`mask` / `hide`)**: `hide` returns `None` (no text section or chart). `mask` suppresses
  all raw values, examples, lengths, patterns, character maps, digests and residuals; only a valid
  `FormsResult` (`sensitive_forms`) renders `#sensitive-forms`. Any `mask`/`hide` partner in
  `category_crosstab` is excluded.
- **Passivity & XSS**: Python pre-computes every label, count, share, cumulative share and tooltip
  summary; `static/insights.js` performs zero domain computation and HTML-escapes every data-derived
  string (`esc()`) inside ECharts tooltips while using `textContent`/`createTextNode` for DOM updates.
- **Degenerate cases**: fixed-length strings (single length bar), empty columns, `unique=True`
  (`fingerprint_distinct` or `duplicates_report`), `DuplicatesLimited`, `complete=False`
  (`untracked`/`too_long`), `counted == 0` crosstabs, or `FormsResult` with all forms under
  `min_count` render cleanly without division by zero.

### 4.8 Identifier column page

Columns with `classification.family == "identifier"` or `summary.identifier_uniqueness` add up to
three sections built by `insights_identifiers.identifier_dashboard` and printed by
`templates/insights_identifiers.html` (all section `id`s are prefixed `id-`, avoiding any collision
with `numeric` sections if an integer identifier was also histogrammed by `--deep`):

| Section (`id`) | Content | Source in `analyses` / `ColumnSummary` |
| --- | --- | --- |
| `Uniqueness` (`#id-uniqueness`) | Record & ID decomposition (`Source records N`, `Distinct IDs D`, `Explained by duplicate rows E/E_present`, `Residual among distinct records R_residual`, `Missing M` / `E_missing`), `near_unique` signal & tolerance gauge (case C), evidence and rejected proofs | `summary.identifier_uniqueness` (cases A–E) |
| `Duplicates` (`#id-duplicates`) | Repeated identifier values (`duplicates_report` / `duplicates_limited`, values suppressed under `mask`/`hide`) and whole-row copies (`duplicate_rows_count`) | `duplicates_report`, `duplicate_rows_count` |
| `Structure & forms` (`#id-structure`) | Outside `hide`: validated `sensitive_forms` under `mask`; when exposed: length distribution, pattern validation/discovery, residual values and `category_crosstab` pairs (`partner` is the column) | `sensitive_forms`, `length_distribution` / `field.string_lengths`, `pattern_validation` / `column.patterns`, `residual_values`, `category_crosstab` |

- **Exposure (`mask` / `hide`)**: `identifier_uniqueness` contains only integer counts, codes and
  SHA-256 digests (`docs/dev/report/identifier-uniqueness.md` T31) so `#id-uniqueness` remains
  visible under `mask` and `hide`. Under `hide`, `#id-duplicates` and `#id-structure` omit all
  values, forms, patterns and crosstabs (only `duplicate_rows_count` aggregate counts if present).
  Under `mask`, `duplicates_report` values and `residual_values` are withheld; only validated
  `sensitive_forms` may appear in `#id-structure`.
- **Null / failed safety**: `None` counts in `identifier_uniqueness` (cases D, E without
  `missing_id_copies`, or `failed`) are printed as `not established`, never `0`, and no misleading
  decomposition chart is drawn when `status == "failed"` or `raw.id_distinct is None`.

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

- Column pages by type of column (`numeric`, `date`, `category`, `text`, `identifier`) are implemented with Apache ECharts charts loaded conditionally from the CDN pinned in `report_charts.ECHARTS` (`docs/dev/report/chart-pages.md`), while every figure stays in an accessible HTML table that reads without JavaScript.
- The data of the charts comes from `analyses` and `summary` of the profile (histograms, frequencies, periods, `text_profile`, `fingerprint_distinct`, `length_distribution`, `pattern_validation`, `residual_values`, `sensitive_forms`, `category_crosstab`, `identifier_uniqueness`, duplicates), computed at render time.
- More pairs per page: the candidate budgets of Insights (2.1). All the categories of a text column (`deep.stats.max_categories`, 30) are still open; raising them would apply to the Report too. A numeric category keeps all its values.
