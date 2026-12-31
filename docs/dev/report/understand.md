# Report Understand: reading order and the `understand` block

Technical contract of the Report Understand work (lots U0 to U7). It is the
reference the next lots implement and the contract tests in
`tests/report/test_understand_contract.py` check. Maintainer documentation,
never published. Written in lot U0 (2026-12-17), implemented in lots U1 to U7
(2026-12-18).

Sources: the requirements specification `Cahier des charges Report Understand`
(criteria `CA-1` to `CA-8`, open points `O1` to `O5`) and the plan
`2026-12-17-report-understand-plan.md`, both in the private `tabalyst-gb`
repository (`KANBAN/04-SRS/2026-12-17-Report-Understand/`,
`KANBAN/05-PROGRESS/`). Neighbouring contracts: `summary-table.md` (section 20,
a Report that renders without computing), `insights-section.md`,
`relationships.md`, `identifier-uniqueness.md`. ADR:
`docs/dev/adr/2026-12-17-report-understand-first.md`.

## 1. Goal and scope

`report.html` opens on what the data is before what is wrong with it. The page
is reorganised in four groups, the Summary table is split in two, and four new
blocks (composition, highlights, distributions, preview) are added to the first
group.

Rule of the maintainer (2026-12-17): every computation, selection, ranking and
interpretation lives in `report.json`. The page prints what the document holds.
A computation may live in the template or in `reporting.py` only while a lot is
being validated visually; the lot is not done until it is moved into the
document with its tests.

Out of scope: a new analyzer, a new CLI option, a change to the Scan, a script
loaded by `report.html` (ADR `2026-11-11-report-chart-pages-echarts-cdn`),
recommended actions, an analytical role of columns, themes of findings. (Actions and
roles were opened on 2026-12-23 by another block, `guide`: contract `guide.md`; themes on 2026-12-31, its section 7.)

## 2. Decisions

| # | Decision | Where |
| --- | --- | --- |
| 1 | Four groups, in this order: `understand` (Understand your data), `quality` (Data quality), `analysis` (Detailed analysis), `reference` (Technical reference). | 3 |
| 2 | One HTML page; the existing detail pages and chart pages stay as they are. | 3 |
| 3 | Existing anchors keep pointing to the content they named (O5): `overview` is the Dataset overview, `summary` the Column overview, `sum-<id>` its rows, `sample` the Data preview. New anchors are listed in 3.2. | 3.2 |
| 4 | New dataset member `report.datasets[].understand`, filled by `report_summary.attach_summaries`, built by a new module `src/tabalyst/report_understand.py` (O3). | 4 |
| 5 | The member holds codes, numbers, column ids, accuracies and values already passed through the exposure. No sentence. Words are in `report_labels.py`. | 4 |
| 6 | Highlights are a closed list of codes in a fixed order, at most sixteen with eight shown first, no salience score (O4). | 5 |
| 7 | Distributions: at most twelve, six shown first; first up to two of categories, the main measure, the main date column, then the other categories, numeric and date columns in turn; bars are grouped in the document. A column whose exposure is `mask` or `hide` is never chosen (O2). | 6 |
| 8 | The technical type view stays in Dataset composition, under the families (O1). | 3.1 |
| 9 | The Column quality table opens on the segment **Quality issues** (flag `issue` of the rows: a column with an Error or an Issue, `table.issue_count`); **All** shows every column and Reset comes back to Quality issues (`tool_seg` default, `report.js`). | 3.1 |
| 10 | One revision bump of the Report profile, `format_revision` 10 to 11, for the next published version. | 8 |

Decisions 3, 4, 6, 7 and 8 answer the open points O1 to O5 of the specification
and are proposals until gate 0.

## 3. Reading order

### 3.1 Groups and sections

| Group | Section (title) | Anchor | Content | Origin in 0.8.5 | Lot |
| --- | --- | --- | --- | --- | --- |
| understand | Dataset overview | `overview` | Records, Columns, Data points, File size, Data completeness, Exact duplicate records; neutral colours | Overview, metrics row | U1, member U3 |
| understand | Dataset composition | `composition` (inside `overview`) | Key facts, Families, Technical types, in one grid under the figures (2026-12-19, opening dashboard as in 0.8.5; no entry of its own in the navigation) | Overview, Column types card | U1, member U3 |
| understand | Data highlights | `highlights` | 5.x items | new | U4 |
| understand | Key distributions | `distributions` | 6.x charts | new | U5 |
| understand | Column overview | `summary` | Column, Type family, Type, Overview, Details | Summary (5 of 8 columns) | U2 |
| understand | Data preview | `sample` | First rows, then the Start, Sampled and End rows | Data sample | U1, member U3 |
| quality | Quality overview | `quality` | Finding types card, Errors and Issues card | Overview, two cards | U1 |
| quality | Column quality | `column-quality` | Column, Missing, Errors, Issues, previews | Summary (3 of 8 columns) | U2 |
| quality | Observations | `observations` | unchanged | Observations | U1 |
| analysis | Columns | `columns` | unchanged | Columns | U1 |
| analysis | Structure | `structure` | unchanged (JSON sources) | Structure | U1 |
| analysis | Transformations | `transformations` | unchanged | Transformations | U1 |
| analysis | Numeric, Dates, Strings | `numeric`, `dates`, `strings` | unchanged | same | U1 |
| analysis | Detectors, Patterns | `detectors`, `patterns` | unchanged | same | U1 |
| analysis | Relationships, Insights | `relationships`, `insights` | unchanged | same | U1 |
| reference | Second pass | `second-pass` | unchanged | Second pass | U1 |
| reference | Limits | `limits` | unchanged | Limits | U1 |
| reference | Analysis settings | `settings` | unchanged | Analysis settings | U1 |

Every section of 0.8.5 has a place (CA-6). A section absent for a dataset stays
absent, as today (`sections`, `has_limits`, `v.rel.available`...). The list of
sections that a dataset shows is a page concern already decided in
`reporting.py`; it is not moved into the document by this work.

### 3.2 Anchors and links

- Kept: every anchor of 3.1 that existed in 0.8.5, with the multi-dataset
  prefix `px` as today.
- New: `composition`, `highlights`, `distributions`, `quality`,
  `column-quality`, and `q-<field id>` for the rows of Column quality.
- The "Affected columns" links of the Quality overview point to `q-<field id>`
  (they pointed to `sum-<field id>`).
- Column overview keeps the table id `summary-table`; Column quality is
  `quality-table`. The Details hover of Column overview lists no Error or Issue
  (`details_cell(..., findings=false)`). Tests that read the 0.8.5 table merge the
  two (`tests/scan/columns_table_helpers.columns_table`).
- Column pages link to the top of the report, to the row of the column in the
  Column overview (`sum-<id>`) and, for a column with an Error or an Issue, to
  its row in Column quality (`q-<id>`, shown by the default segment), with the
  dataset prefix of the report (`d1-`) when it has several datasets.

### 3.4 Column page

The column page follows the same reading order (U6): Understand data (Summary,
Values, Shape, Formats and patterns, Data sample), Data quality (Findings,
Cleaning), Technical reference (Limits, Scan evidence). Eyebrows read
`Understand / 01`, numbered among the blocks shown
(`reporting.COLUMN_READING_ORDER`). `column-page.md` 3 holds the layout. The
Tabalyst Insights pages and the chart pages keep their order: they are analysis
pages with no quality block, and the chart pages hold one section per dataset.

### 3.3 Navigation

- The side navigation shows four group headings, each a button that folds its
  sections (`aria-expanded`, keyboard, state kept in `localStorage` like the
  panels). The group headings carry no number. Sections are numbered within
  their group, among the sections the page shows (`reporting.section_numbers`,
  order `READING_ORDER`), so that no number is skipped: the eyebrow reads
  `Understand / 01`, the entry in the navigation shows `01`. The navigation names
  the first group "Understand data" and shortens its counters (`100.0K`, `1.2M`,
  filter `compact`), the full figure in a `title`.
- The counters next to each entry are kept. Counters of the Understand group
  never use the `attn` colour (CA-1).
- The Charts links stay last.

## 4. The `understand` member

`report.datasets[].understand`, model `DatasetUnderstand` in
`src/tabalyst/report_understand_models.py` (or `models.py` if small), `None`
only on older revisions (<= 10) or before `attach_summaries` fills it.

```json
{
  "rule_version": 2,
  "overview": {...},
  "composition": {...},
  "highlights": {...},
  "distributions": {...},
  "preview": {...}
}
```

`rule_version` names the rules of sections 5 and 6; a change of a threshold or
of the order bumps it. Version 2 (U7b, review of 2026-12-19): plain integers left out of
the further distributions, accuracy `approximate`, periods cut at the last year.

### 4.1 `overview`

| Field | Source | Note |
| --- | --- | --- |
| `records` | `summary.row_count` | |
| `columns` | `summary.column_count` | |
| `cells` | `summary.cell_count` | Data points |
| `present_cells` | `cell_count - missing_count` | |
| `missing_cells` | `summary.missing_count` | |
| `completeness` | `present_cells / cells`, 6 decimals, never rounded to 1 while a cell is missing nor to 0 while one is present (U7b); `null` when `cells == 0` | share in `[0, 1]` |
| `size_bytes` | `source.size_bytes` | `null` for a dataset that is not the whole source (JSON collection, Excel sheet) |
| `duplicate_records` | `{status, count}` from `summary.duplicate_row_status` and `duplicate_row_count` | `count` is a lower bound when `limited`, `null` when `disabled` |
| `empty_records` | `summary.empty_row_count` | |

### 4.2 `composition`

```json
{
  "families": [
    {"family": "categorical", "count": 15, "share": 0.4412,
     "types": [{"type": "enum", "count": 14, "column_ids": ["column_2"]}],
     "column_ids": ["column_2", "column_6"]}
  ],
  "technical": [{"type": "text", "count": 24, "share": 0.7059,
                 "types": [{"family": "categorical", "type": "enum", "count": 14,
                            "column_ids": ["column_2", "..."]}],
                 "declined": true}]
}
```

- Families ordered by `count` descending, then by the catalogue order of
  `scanner/classify/catalog.py`. Types the same way inside a family. Column ids
  in column position order.
- Every share of the member (`completeness`, families, technical types, the
  share of `category_concentration`, bars and `other`) is written by one rule,
  `_share`: 6 decimals (`SHARE_DECIMALS`), and a share that is neither 0 nor 1 is
  never rounded to 0 or 1 (review of 2026-12-19, bug 1: 0.99996 printed
  "100.00%" with missing cells). The page prints it with `share_text`, which
  writes `<0.01%` and `>99.99%` at the ends.
- `technical` is `summary.inferred_type_counts` with its shares, same order rule.
  Each entry declines its columns by classification type (`types`, the largest
  first, ties in family then catalogue order), so that the page shows, for
  example, Text as Enum, Short string, ID (Gregory, 2026-12-19). The page prints
  families and technical types in the 0.8.5 Column types style: a rule in the
  colour of the block, outlined chips, a chip of a technical type in the colour
  of its family.
- `declined` says whether the types of a technical type add anything: false when
  its only type has the code of the technical type (Boolean of type `boolean`,
  Integer of type `integer`, Date of type `date`), true otherwise (Integer as ID
  and Integer, Text as Short string alone). The page prints the line of chips only
  when it is true, so that a block never repeats its own name (Gregory,
  2026-12-19); its columns still open.
- A click on a family opens all its columns; a click on a type chip (a button
  inside the summary, `data-ct` on the chip and on each column) opens the family
  with the columns of that type only, and a second click closes it. The same
  holds for the types of a technical type (Gregory, 2026-12-19). `report.js`
  only shows and hides: the columns of each type come from the profile.
- The page prints family labels and colours (`family_labels`, `family_colors`); a
  family opens the list of its columns (names come from `columns[]`).

### 4.3 `preview`

```json
{"row_count": 5, "records": [1, 2, 3, 4, 5]}
```

The record numbers of the first `row_count` rows of the report row sample whose
`origins` holds `start`, in record order. Values are printed from the existing
row sample, already exposed. `row_count` is 5 (constant `PREVIEW_ROWS`). The
Data preview prints the rows of `records` first, then the other rows of the
sample in their order, and pages by `row_count` (U7). Its column headers carry
no attention colour: a `mixed` type is a neutral pill there (CA-1).

## 5. Data highlights

`highlights = {"max_items": 16, "shown_items": 8, "glance_items": 6, "items": [...], "withheld": [...]}`.

The Dataset overview shows the first `glance_items` as Key facts.

The first item of each code comes first, in code order. Then the further
candidates of each code follow in turn, one per code at a time, so that no code
fills the list: other identifiers, other date columns, other dominant values (by
share), equivalences past the first two, other determinations, and other
numeric columns of a measure type (`currency`, `quantity`, `percentage`,
`number`) under the code `measure` (title "Measure"). The page shows the first
`shown_items` cards and folds the others under "Show N more highlights" (U6,
Gregory). Column names in the sentences are printed as chips.

An item: `{code, column_ids, params, accuracy, target}`. `target` is the anchor
or detail page the item proves itself with (`{"section": "relationships"}` or
`{"column_id": "column_16"}`). `withheld` lists `{code, reason}` for a candidate
dropped by the exposure or the cap, so the choice can be audited.

Codes, in the order they are evaluated and printed. Each code gives one first
item; its further candidates follow as said above. The list stops at `max_items`.

| Order | Code | Rule | Params | Accuracy |
| --- | --- | --- | --- | --- |
| 1 | `record_identifier` | A column whose `summary.identifier_uniqueness` has `status == "complete"` and `interpretation` in `raw_unique`, `unique_after_row_deduplication`, `unique_among_present_ids`; the first by position. | `interpretation` | exact |
| 2 | `temporal_coverage` | The `temporal` column with the fewest missing values (tie: position) whose Overview facts hold an exact `date_minimum` and `date_maximum`. | `minimum`, `maximum`, `years` (whole years spanned, floor), `days` | exact |
| 3 | `category_concentration` | Among `categorical/enum` columns whose `summary.values` is `complete` with `3 <= distinct <= 50`, the one whose two most frequent values cover the largest share of the present values, if that share is `>= 0.5` (tie: position). | `values` (the two values, through the exposure), `share` | exact |
| 4 | `equivalent_columns` | Each `relations.equivalence_classes` entry, up to two items. | `cardinality` | exact |
| 5 | `determined_by` | The first `primary` table of `relations.categorical` with `relation_kind != "equivalence"`, `purity_forward == 1.0`, `stable`, not `low_signal`. | `feature`, `rows_examined` | exact |
| 6 | `main_measure` | The `numeric` column with minimum, median and maximum in its facts; types `currency`, `quantity`, `percentage`, `number` first, in that order, then `integer` (often a code or a count); then the fewest missing values, then position. | `minimum`, `median`, `maximum` | `approximate` when a fact is not exact (U7b: an estimated median is no lower bound); the card prints *est.*, never *at least* |
| 7 | `complete_columns` | Columns with `missing_count == 0`, when at least one. | `count`, `of` (column count) | exact |
| 8 | `constant_columns` | Columns of type `categorical/constant`, when at least one. | `count`, `of` | exact |
| 9 | `empty_columns` | Columns whose Overview kind is `empty`, when `summary.empty_column_count > 0`. | `count`, `of` | exact |

- A column whose exposure is `hide` never gives `values`; the item is dropped
  and recorded in `withheld` with reason `exposure`. `mask` gives the masks to
  `category_concentration`. For `temporal_coverage` and `main_measure`, whose
  parameters are values, a `mask` or `hide` column ranked first is recorded in
  `withheld` and the next exposed column is taken.
- Items past `max_items` are recorded in `withheld` with reason `cap`.
- The section is printed after Dataset composition, before the Column overview
  (Gregory, gate of U4: the long table came first otherwise), and only when it
  has an item; it is numbered among the sections shown.
- The wording is in `report_labels.py` (`HIGHLIGHT_TITLES`, `highlight_text`),
  English only, neutral tone (no red, no orange). Each card links to its column
  row (`sum-<id>`) or to its section.
- Thresholds are module constants listed in the module docstring.

## 6. Key distributions

`distributions = {"max_items": 12, "shown_items": 6, "items": [...], "skipped": [...]}`.

The page shows the first `shown_items` charts and folds the others under a
"Show more charts" button (U6, Gregory: six by default, up to twelve). Each item
carries the classification `family` of its column, so the bars take the stable
family colour of the design system.

Candidates, in the order printed:

1. **Categories** (up to two): `categorical/enum` columns, exposure not `mask`
   or `hide`, `summary.values` complete with `3 <= distinct <= 50`. The column of
   a `category_concentration` highlight may be chosen too: the highlight states a
   fact, the distribution shows it. Ranked by the fewest missing values, then the
   largest share shown by the five bars, then the most distinct values, then
   position (U5: ranking by distinct count first chose a code of 30 values with a
   third of its values in `other`).
2. **Numeric** (one): the column of `main_measure` when the second pass holds a
   complete `numeric_histogram` for it; otherwise skipped with reason
   `no_histogram`. Bins other than `linear` are skipped with `unequal_bins`.
3. **Temporal** (one): the column of `temporal_coverage`, by year from the
   Scan's `temporal.value.kinds[].years` (exact, first pass), all kinds summed.
   Skipped with `single_year` when the values fall in one year, `no_years`
   without years.
4. **Others**, up to `max_items`: the remaining categories in their rank, the
   numeric columns of a measure type (`currency`, `quantity`, `percentage`,
   `number`, in that order) with a complete linear histogram, and the date
   columns (fewest missing first), taken in turn, a category, a number, a date,
   so that every kind shows. A plain `integer` is never one of these others, as
   for the further highlights: it is as often a code (U7b: `street_number` and
   `unit_number` took two charts of the insurance demo). Masked and hidden
   columns are never chosen.

An item:

```json
{"column_id": "column_15", "kind": "categories", "total": 99996,
 "accuracy": "exact", "source": "scan", "period": null,
 "bars": [{"label": "Ontario", "start": null, "end": null,
           "count": 39000, "share": 0.39, "relative": 1.0}],
 "other": {"count": 7000, "share": 0.07, "values": 11}}
```

- `kind`: `categories`, `histogram` (bars carry `start` and `end`, label
  `null`), `periods` (label is the year, or `1940-1944`; `start` and `end` the
  first and last year).
- Categories: five most frequent values, then `other`; a single value left is a
  sixth bar, never an `other` of one value (Gregory, U5). Histogram: dense counts
  grouped into at most 12 ranges of equal width over `[min, max]`
  (`ceil((max - min + 1) / 12)` integers each); linear bins grouped by the first
  divisor of their number from `ceil(n / 12)` to twice that, otherwise by
  `ceil(n / 12)` with a shorter last bar. `equal_ranges` (histograms only) is
  `true` when every bar has the same width; the page says "equal ranges" only
  then, "ranges" otherwise (U7b). Periods: one bar per year, at most 30
  (beyond: grouped by 5 years from a multiple of 5, `period: "5y"`); the last
  period ends at the last year observed (`2025-2027`, never `2025-2029`, U7b).
- `share` of a bar is `count / total` with 6 decimals, so that a small share is
  never printed 0; `relative` is `count` over the largest count of the item, 4
  decimals, for the height or the length of the bar.
- `source` is `scan` or `second_pass`; `accuracy` is `exact`.
- `skipped` lists `{kind, column_id, reason}` for a candidate not drawn.
- The section follows Data highlights, before the Column overview (U5, with
  the highlights), and is printed only when it has an item.
- The page draws the bars with CSS (widths and heights from `relative`). No
  script, no library.

## 7. Rendering rules

- `report.html` reads `dataset.understand` and `table` only for the new
  sections. No sort, filter, threshold, sum or ratio for them in the template
  or in `reporting.py` (CA-3). Number formatting (`count`, `number`, percents)
  stays a template filter. A CSS length takes a bare number (`width`,
  `pct_width`), never the words of `pct` or `share`, whose `<0.01%` is no length
  (U7b). The navigation counters use `compact`: at most five characters, one
  decimal under 100 of a unit, none from 100, and the next unit when a figure
  rounds to 1000 (`999,960` is `1.0M`).
- Attention colour: the filter menu of a table colours a value only where its
  pill carries `attn` in the table; the Data preview has no mixed-type legend,
  its `mixed` pill being neutral (U7b, CA-1).
- The Understand group uses the neutral palette of the brand: blue, violet,
  cyan, turquoise. Red stays for Errors and orange for attention, both in the
  Data quality group only (CA-1).
- Desktop and mobile: no horizontal scroll for an output (CA-7).

## 8. Format and documentation

- `FORMAT_REVISION` of the Report: 10 to 11 (lot U3, first lot that adds a
  member). One bump for all of U3 to U5 since they ship in the same version.
- `docs/en/report/profile-changelog.md`: revision 11 entry. `json-profile.md`:
  the `understand` member. Schema in `src/tabalyst/schemas/` regenerated.
- `docs/en/report/read-report.md`: reordered in U1, completed in U2 to U5.

## 9. Contract tests

`tests/report/test_understand_contract.py`, marker `understand_lot("N")`,
enabled lot by lot in `tests/report/conftest.py` (`UNDERSTAND_ENABLED_LOTS`).

| Test | Lot |
| --- | --- |
| The navigation shows the four groups in order | U1 |
| Every 0.8.5 section anchor is still present (CA-6) | U1 |
| No `attn` class inside the Understand group | U1 |
| Column overview has no Errors or Issues column; Column quality has them | U2 |
| `understand.overview` matches the dataset summary and the source | U3 |
| Composition families sum to the column count and list every column once | U3 |
| Highlights follow the code order, are at most sixteen (eight shown), deterministic across runs | U4 |
| A `hide` column never gives values to a highlight or a distribution (CA-5) | U4, U5 |
| Distribution shares sum to 1 with `other`; at most twelve items, six shown | U5 |
| Rendering a document that holds `understand` never calls `report_understand` (CA-3) | U5 |
| The Data preview prints the records of `preview` first and pages by `row_count` | U7 |
| One test per bug of the review of 2026-12-19 (`test_understand_review_fixes.py`) | U7b |
