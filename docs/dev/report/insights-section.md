# Insights Section in Tabalyst Report (JSON-first and Lightweight HTML)

Status: contract completed through lots 0–3 (2026-11-27) of the Insights section lightweighting plan
(`tabalyst-gb`, `KANBAN/06-DONE/2026-11-27-tabalyst-report-insights-lightweight-plan.md`).
Decision record: ADR `2026-11-27-report-insights-summary`.
Contract tests: `tests/report/test_insights_section_contract.py` (enabled lot by lot via `ENABLED_LOTS`).
Maintainer documentation, never published.

## 1. Purpose and scope

Tabalyst Scan's second pass computes detailed per-column and dataset-level analyses (`measures`,
`shape`, `parts`, `residuals`, `duplicates`, `categories`, `drift`, `missing`, `structure`,
`texts`, `forms`). Prior to revision 9 of the Report profile (`tabalyst.report`), `report.html`
renders `13 / Insights` directly from `dataset_insights(analyses, ...)` using
`DISPLAY_LIMITS["insights"] = 25` **per family**, expanding up to 25 full `<article class="ins">`
cards per family (every fact list, horizontal bar chart, and sub-table) while nothing about the
salience or summary of those insights is serialized under `report.datasets[]`.

As a result:

1. On wide datasets (`insurance-customers --deep`, `computers-3k-extended-units --deep`,
   `crm --deep`), `#insights` inflates `report.html` by `150 KB` to `432 KB` (`241` to `948` table
   rows) by duplicating full column-scoped cards (`scope == "both"`) that already live on
   `col-NN-*.html` (`--details`) and in `tabalyst insights`.
2. Truncation (`shown_cards(..., 25)`) cuts by family appearance order (Scan column order) rather
   than objective signal strength, silently dropping columns past index 25 (e.g., 16 `shape` and 69
   `drift` cards on `computers-3k-extended-units`).
3. JSON consumers (`tabalyst-apps`, scripts, AI agents) receive no ranked salience summary under
   `report.datasets[]`.

This contract defines:

1. the strict boundary between deterministic salience scoring (JSON), passive summary rendering in
   `report.html` (`13 / Insights`), and full per-column cards on `col-NN-*.html` and
   `tabalyst insights`;
2. the deterministic mathematical salience formulas per family and exact JSON schema of
   `report.datasets[].insights_summary` at `format_revision: 9` (lot 1);
3. the lightweight passive HTML presentation of `13 / Insights` in `report.html`, including
   standalone `auto` mode without `--details` (lot 2);
4. strict enforcement of column exposure (`mask` / `hide`).

## 2. Lot 0 baseline audit measurements (2026-11-27)

Measured on reports generated into `D:\GIT.test\tabalyst\artifacts\insights-lot0\` and existing
showcases prior to any code change:

| Corpus & mode | Total HTML | `#insights` bytes (% total) | `<tr>` | `<article class="ins">` | `.ins-bar` | Families (`scope`) |
| --- | --- | --- | --- | --- | --- | --- |
| `insurance-customers` (`--deep --details`) | `1,541,585` | `293,933` (`19.1%`) | `546` | `69` | `322` | `7` (`68` `both`, `1` `dataset`) |
| `insurance-customers` showcase (`auto`) | `1,219,355` | `32,814` (`2.7%`) | `117` | `11` | `0` | `3` (`11` `both`) |
| `crm` 100k (`--deep --details`) | `1,106,362` | `152,083` (`13.7%`) | `241` | `37` | `154` | `7` (`36` `both`, `1` `dataset`) |
| `crm` 100k (`auto`, isolated home) | `862,001` | `3,833` (`0.4%`) | `16` | `1` | `0` | `1` (`1` `both`) |
| `computers-3k-extended-units` (`--deep --details`) | `2,398,430` | `431,584` (`18.0%`) | `948` | `90` (of `175`) | `381` | `7` (`174` `both`, `1` `dataset`) |
| `orders.json` (`--deep --details`) | `667,738` | `42,366` (`6.3%`) | `27` | `11` | `132` | `5` (`9` `both`, `2` `dataset`) |
| `web-events.jsonl` (`--deep --details`) | `634,780` | `45,461` (`7.2%`) | `57` | `10` | `104` | `5` (`8` `both`, `2` `dataset`) |

All 12 `InsightCard` families in `report_insights.py` (`FAMILY_ORDER`) were audited:

- Report + column (`scope in ("dataset", "both")`): `measures`, `shape`, `parts`, `residuals`,
  `duplicates`, `categories`, `drift`, `missing` (`_dataset_missing_card` is `dataset`),
  `structure` (root `$` is `dataset`, nested objects/arrays are `both`), `texts`, `forms`.
- Column-only (`scope == "column"` or `_column_insights`): `missing` (`_matrix_card`), `scan`
  (`scan_insight`).

## 3. Boundary: Main Report vs Column Pages vs Insights vs JSON

| Surface | Owns | Unchanged / Forbidden |
| --- | --- | --- |
| **Engine & JSON** (`tabalyst.report`, `report.datasets[].insights_summary`) | Deterministic salience scoring (`[0.0, 1.0]`), global ranking, `featured` selection (top 5, max 2 per family), dataset-level counters, closed metric codes, exposure enforcement (`mask`/`hide`). | Natural-language prose, causal claims, cleaning recommendations, raw values of `mask`/`hide` columns. |
| **Main report HTML** (`report.html` `#insights`, `reporting.py`, `report_labels.py`) | Reading `dataset.insights_summary` passively: metrics strip, full `dataset`-scoped cards, top featured `both`-scoped cards, compact summary table (with `col-NN-*.html` links when `--details` is active), and collapsed `<details>` fallback (capped at 25) when `--details` is absent. | Re-scoring, re-ranking, or inventing truncation rules at render time. Never recomputes `insights_summary` when `dataset.insights_summary is None`. |
| **Column pages** (`--details`: `column.html`, `_column_insights`) | **All** cards for each column (`scope in ("both", "column")`, plus `scan_insight` family `scan`), rendered in full via `insight_card(...)`. | Never truncated or filtered by `insights_summary.featured`. |
| **Tabalyst Insights** (`insights_index.html`, `insights_column.html`) | Dedicated multi-chart column dashboards (`docs/dev/insights/design.md`). | Unaffected by `13 / Insights` summary limits. |
| **Chart pages** (`charts-missing.html`) | Full missing-values blocks and UpSet/pair tables (`docs/dev/report/chart-pages.md`). | Dataset `missing` card in `13 / Insights` keeps its link to `charts-missing.html` under `--details`. |

## 4. Exposure enforcement (`mask` and `hide`)

Let `exposure_of[col_id]` be `column.exposure` (`"mask"`, `"hide"`, `"show"`, or `None`). A column
is **withheld** when `exposure_of.get(col_id) in ("mask", "hide")`.

1. **No raw value leakage**: no raw cell value, category label, residual value, duplicate value, or
   long-text digest of a withheld column may ever appear in `insights_summary` or rendered cards.
2. **`missing_patterns` / `missing_matrix`**: if any member column of `MissingPatternsResult` is
   withheld, no `missing` dataset card or summary item is emitted; if a `MissingMatrixResult`
   field or partner is withheld, that partner/field is excluded (matching `dataset_insights`).
3. **`forms` (`sensitive_forms`)**:
   - When `exposure == "hide"`, **no** `forms` card or `insights_summary` item is emitted (decision
     `O61`).
   - When `exposure == "mask"`, a `forms` item is emitted only when every listed mask passes
     `_is_form` (`mask(form) == form`) and every listed class belongs to `_CLASSES[detector]`.
4. **`texts` (`fingerprint_distinct`)**: digests are withheld (`hidden`); only aggregate counts and
   salience scores are kept.
5. **`withheld_exposure` flag & counter**: any summary item touching at least one withheld column
   (`mask` or `hide`) sets `withheld_exposure = True`; `summary.withheld_count` counts the
   column items with `withheld_exposure == True` (plus any `forms` analysis omitted due to `hide`).

## 5. Deterministic salience scoring & selection (lot 1)

All deductions are pure, deterministic functions of `(analyses.deep, datasets, columns[].exposure)`
with zero file I/O and zero natural-language strings.

Let `clamp01(x) = round(max(0.0, min(1.0, float(x))), 6)`.

Only `AnalysisResult` entries with `status in ("complete", "limited")` and `result is not None`
(excluding `character_profile`, `missing_matrix` which is `scope="column"`, `exact_frequencies`,
`numeric_histogram`, `pattern_validation`, `temporal_distribution`, `pearson_correlation`,
`category_crosstab`, `date_stats`, `date_order`, `duplicate_rows`, `analytical_distinct`,
`missing_id_copies`) produce report-eligible insight items, matching the exact set of cards built
by `dataset_insights(..., exposure)` with `card.scope != "column"`.

### 5.1 Salience formulas by family

1. **`missing`** (`scope="dataset"`, synthesized from `MissingPatternsResult` and/or
   `MissingMatrixResult`):
   - `metric_code = "missing_record_share"`.
   - When `patterns` is present and `patterns.records > 0`:
     `lacking = patterns.records - patterns.complete_records`,
     `metric_value = clamp01(lacking / patterns.records)`,
     `salience = 1.0` if `missing_blocks(patterns)` is non-empty else `metric_value`.
   - Else (only `matrices`): `first = matrices[0]`,
     `metric_value = clamp01(first.missing / first.records)` if `first.records > 0` else `0.0`,
     `salience = metric_value`.
   - `count = records`, `secondary_count = lacking` (or `first.missing`).
2. **`structure` (root `$`, `scope="dataset"`)**:
   - `metric_code = "variant_share"`.
   - `top = result.listed[0].count` if `result.listed` else `0`.
   - `salience = clamp01(1.0 - top / result.objects)` if `result.objects > 0 and result.listed` else `0.0`.
   - `metric_value = salience`, `count = result.objects`, `secondary_count = result.distinct`.
3. **`categories`** (`StatsResult`, `scope="both"`):
   - `metric_code = "epsilon_squared"` if `result.association.epsilon_squared is not None` else
     (`"eta_squared"` if `result.association.eta_squared is not None` else `"undefined"`).
   - `raw = result.association.epsilon_squared` if available else `result.association.eta_squared`.
   - `salience = clamp01(raw)` if `raw is not None` else `0.0`.
   - `metric_value = salience`, `count = result.counted`, `secondary_count = result.association.groups`.
4. **`drift`** (`PositionDriftResult`, `scope="both"`):
   - `metric_code = "cramers_v"`.
   - `miss_v = result.missing_association.corrected` if (`result.missing > 0` and
     `result.missing_association.corrected is not None` and
     `result.missing_association.stable is not False`) else `0.0`.
   - `val_v = result.followed.association.corrected` if (`result.followed is not None` and
     `result.followed.association.corrected is not None` and
     `result.followed.association.stable is not False`) else `0.0`.
   - `salience = clamp01(max(miss_v, val_v))`.
   - `metric_value = salience`, `count = result.records`, `secondary_count = result.missing`.
5. **`shape`** (`ShapeResult`, `scope="both"`):
   - `metric_code = "outlier_share"`.
   - Let `f15 = result.tukey.fences[0]` (if `len >= 1`), `f30 = result.tukey.fences[1]` (if `len >= 2`).
   - `mild_share = (f15.below.certain + f15.above.certain) / result.count` if (`result.count > 0` and `f15`) else `0.0`.
   - `far_share = (f30.below.certain + f30.above.certain) / result.count` if (`result.count > 0` and `f30`) else `0.0`.
   - `skew_term = min(abs(result.moments.skewness) / 5.0, 1.0)` if `result.moments.skewness is not None` else `0.0`.
   - `mixed_bonus = 0.05` if `result.scale.mixed` else `0.0`.
   - `salience = clamp01(0.50 * min(1.0, far_share * 10.0) + 0.30 * min(1.0, mild_share * 4.0) + 0.15 * skew_term + mixed_bonus)`.
   - `metric_value = clamp01(mild_share)`, `count = result.count`,
     `secondary_count = (f15.below.certain + f15.above.certain)` if `f15` else `0`.
6. **`residuals`** (`ResidualResult`, `scope="both"`):
   - `metric_code = "residual_share"`.
   - `left_out = max((t.occurrences for t in result.tables), default=0)`.
   - `salience = clamp01(left_out / result.values)` if `result.values > 0` else `0.0`.
   - `metric_value = salience`, `count = result.values`, `secondary_count = left_out`.
7. **`duplicates`** (`DuplicateResult | DuplicatesLimited`, `scope="both"`):
   - `metric_code = "redundant_share"`.
   - For `DuplicateResult`: `salience = clamp01(result.redundant / result.values)` if
     (`not result.unique` and `result.values > 0`) else `0.0`; `count = result.values`,
     `secondary_count = result.redundant`.
   - For `DuplicatesLimited`: `salience = clamp01(result.repeated / result.values_read)` if
     `result.values_read > 0` else `0.0`; `count = result.values_read`,
     `secondary_count = result.repeated`.
8. **`measures`** (`MeasureResult`, `scope="both"`):
   - `metric_code = "unparsed_or_mixed_share"`.
   - `problem_share = (result.ambiguous + result.invalid + result.unparsed) / result.values` if
     `result.values > 0` else `0.0`.
   - `unit_div = (1.0 - result.markers.dominant_share)` if `result.detector != "percentage"` else `0.0`.
   - `mixed_bonus = 0.35` if `not result.homogeneous` else `0.0`.
   - `salience = clamp01(mixed_bonus + 0.45 * problem_share + 0.20 * unit_div)`.
   - `metric_value = clamp01(problem_share)`, `count = result.values`,
     `secondary_count = result.ambiguous + result.invalid + result.unparsed`.
9. **`parts`** (`PartsResult`, `scope="both"`):
   - `metric_code = "invalid_or_ambiguous_share"`.
   - `issue_share = (result.invalid + result.ambiguous) / result.values` if `result.values > 0` else `0.0`.
   - `after_share = (result.after_as_of / result.values)` if (`result.after_as_of is not None` and `result.values > 0`) else `0.0`.
   - `salience = clamp01(max(issue_share, 0.5 * after_share))`.
   - `metric_value = clamp01(issue_share)`, `count = result.values`,
     `secondary_count = result.invalid + result.ambiguous`.
10. **`texts`** (`TextProfileResult | FingerprintResult`, `scope="both"`):
    - For `FingerprintResult`: `metric_code = "redundant_share"`,
      `salience = clamp01(result.redundant / result.values)` if `result.values > 0` else `0.0`,
      `metric_value = salience`, `count = result.values`, `secondary_count = result.redundant`.
    - For `TextProfileResult`: `metric_code = "multiline_or_digit_share"`,
      `multi_share = result.multi_line / result.texts` if `result.texts > 0` else `0.0`,
      `salience = clamp01(max(multi_share, float(result.digit_share)))`,
      `metric_value = salience`, `count = result.texts`, `secondary_count = result.multi_line`.
11. **`forms`** (`FormsResult`, `scope="both"`, only when `exposure == "mask"` and mask/class checks pass):
    - `metric_code = "mask_diversity"`.
    - `top = max((item.count for item in result.listed), default=0)`.
    - `salience = clamp01(1.0 - top / result.values)` if (`result.values > 0` and `result.listed`) else `0.0`.
    - `metric_value = salience`, `count = result.values`, `secondary_count = result.forms`.
12. **`structure`** (non-root `StructureResult` or `ArrayProfileResult`, `scope="both"`):
    - Non-root `StructureResult`: `metric_code = "variant_share"`,
      `top = result.listed[0].count` if `result.listed` else `0`,
      `salience = clamp01(1.0 - top / result.objects)` if (`result.objects > 0` and `result.listed`) else `0.0`,
      `metric_value = salience`, `count = result.objects`, `secondary_count = result.distinct`.
    - `ArrayProfileResult`: `metric_code = "array_variation"`,
      `empty_share = result.empty / result.arrays` if `result.arrays > 0` else `0.0`,
      `spread = min(1.0, (result.max_length - result.min_length) / max(float(result.mean_length), 1.0) / 4.0)` if `result.arrays > 0` else `0.0`,
      `salience = clamp01(max(empty_share, spread))`,
      `metric_value = salience`, `count = result.arrays`, `secondary_count = result.empty`.

### 5.2 Deterministic ranking and `featured` cap

Constants:

```python
MAX_FEATURED_CARDS = 5
MAX_FEATURED_PER_FAMILY = 2
```

- **`dataset_items`**: ordered by `(FAMILY_ORDER.index(family), card_id)`. All dataset items have
  `rank = 0` and `featured = True` (dataset-level cards are always displayed in full in `13 / Insights`).
- **`column_items`** (`scope == "both"`): sorted deterministically by:
  `(-salience, FAMILY_ORDER.index(family), min_column_position, card_id)`
  where `min_column_position` is `min(position_of[cid] for cid in column_ids)` (or `0` if empty).
  `rank` is assigned `1, 2, ..., len(column_items)`.
- **`featured` selection**: scan `column_items` in rank order; mark `featured = True` while
  `featured_total < MAX_FEATURED_CARDS` and `per_family[item.family] < MAX_FEATURED_PER_FAMILY`.

## 6. Target JSON schema (`report.datasets[].insights_summary`, `format_revision: 9`)

Attached to `DatasetProfile.insights_summary` (`DatasetInsightsSummary`, non-null in every revision
9 document written by `build_profile` / `attach_summaries`, optional `None` only when loading older
revisions `<= 8`):

```text
DatasetInsightsSummary
├── status: Literal["complete", "empty", "unavailable"]
├── available: bool
├── max_featured: int                                 # 5
├── max_featured_per_family: int                      # 2
├── summary: InsightsSummaryMetrics
│   ├── total_cards: int                              # dataset_cards + column_cards
│   ├── dataset_cards: int
│   ├── column_cards: int
│   ├── featured_cards: int
│   ├── families_count: int
│   ├── columns_covered: int
│   ├── withheld_count: int
│   └── by_family: list[InsightFamilyCount]
│       ├── family: InsightFamily
│       ├── count: int
│       ├── featured_count: int
│       └── max_salience: float
├── dataset_items: list[InsightSummaryItem]
└── column_items: list[InsightSummaryItem]
    ├── card_id: str                                  # matches InsightCard.id from dataset_insights
    ├── analysis_id: str                              # AnalysisResult.id or "dataset:missing"
    ├── family: InsightFamily
    ├── scope: Literal["dataset", "both"]
    ├── column_ids: list[str]
    ├── analyzer: str
    ├── salience: float                               # [0.0, 1.0], rounded to 6 decimals
    ├── featured: bool
    ├── rank: int                                     # 0 for dataset_items, 1..N for column_items
    ├── metric_code: InsightSummaryMetricCode
    ├── metric_value: float
    ├── accuracy: Literal["exact", "estimated", "sample", "at_least", "fingerprint"]
    ├── count: int
    ├── secondary_count: int | None
    └── withheld_exposure: bool
```

Strict invariants:

- Every string in `status`, `family`, `scope`, `analyzer`, `metric_code`, and `accuracy` is a closed
  machine-readable code or identifier; **no prose sentence** is stored anywhere in
  `DatasetInsightsSummary`.
- `summary.dataset_cards == len(dataset_items)` and `summary.column_cards == len(column_items)`.
- `summary.total_cards == summary.dataset_cards + summary.column_cards`.
- `summary.featured_cards == sum(1 for item in column_items if item.featured) <= min(max_featured, len(column_items))`.
- `available` is `True` iff `summary.total_cards > 0`.
- `column_items` is strictly sorted by `rank == 1..len(column_items)` matching `(-salience, FAMILY_ORDER.index(family), min_column_position, card_id)`.

## 7. Passive HTML presentation (`13 / Insights` in `report.html`, lot 2)

1. **Direct consumption**: `reporting.py` reads `dataset.insights_summary` directly and indexes the
   display `InsightCard` objects built by `dataset_insights` by `card.id` without recomputing
   salience, sorting, or truncation rules.
2. **When `insights_summary` is absent or unavailable**:
   - If `dataset.insights_summary is None` (e.g., an older `format_revision <= 8` document passed to
     `render_report`) or `not dataset.insights_summary.available`, neither the navigation tab nor the
     `#insights` section is rendered. The renderer never recomputes salience from `analyses` on the
     fly.
3. **Layout of `#insights`**:
   - **Summary strip** (`<dl class="metrics">`): `Insights` (`total_cards`), `Families covered`
     (`families_count`), `Columns covered` (`columns_covered`), `Featured` (`featured_cards`), plus
     `Withheld` when `withheld_count > 0`, and a concise lead noting `--details` column pages and
     `tabalyst insights`.
   - **Dataset-level cards** (`dataset_items`): rendered in full via `insight_card(...)` (keeping
     `chart=card_charts.get(card.family)` for `missing` -> `charts-missing.html` under `--details`).
   - **Featured column cards** (`column_items` where `featured == True`, at most `5` total / `2` per
     family): rendered via `insight_card(...)`, adding a link to `col-NN-*.html#c-{{ card.id }}` when
     `column_links` is present (`--details`).
   - **Compact summary table** (`.ins-summary-table`): 1 row per `column_items` entry in `rank`
     order, displaying `#` (`rank`), `Family` (via `report_labels.py`), `Column(s)` (linking to
     `col-NN-*.html#c-{{ card.id }}` under `--details`), `Key metric` (code translated via
     `report_labels.py`, value, counts), `Salience`, `Accuracy` badge, and `Featured` badge.
   - **Standalone fallback without `--details` (`not column_links`)**: when `not column_links` and
     non-featured `column_items` exist, render a single collapsed `<details class="ins-more-cards">`
     (closed by default, capped at `DISPLAY_LIMITS["insights"] = 25` remaining cards, with a note
     pointing to `--details`, `tabalyst insights`, and the JSON profile if more exist). When
     `column_links` is non-empty (`--details`), this `<details>` block is omitted so `report.html`
     never duplicates full column cards that already live on `col-NN-*.html`.
4. **Column pages & `tabalyst insights` unchanged**:
   - `column.html` (`_column_insights`) and `insights_column.html` remain completely unaffected and
     continue to render every card of their column (`scope in ("both", "column")` plus `scan_insight`).

## 8. Final verification and measured impact (lots 2–3)

Measured on `D:\GIT.test\tabalyst\artifacts\insights-lot2\` against the lot 0 baseline:

- **`insurance-customers-100k.csv` (`--deep --details`, 166 second-pass analyses, 65 insights)**:
  - Before (lot 0 baseline): `#insights` = `293,933` bytes (`19.1%` of `1,541,585`), `546` `<tr>`,
    `69` `<article class="ins">`, `322` `.ins-bar`.
  - After (lots 2–3, revision 9): `#insights` = `91,164` bytes (`6.4%` of `1,419,444`, **`-69.0%`**
    on `#insights`), `144` `<tr>` (**`-73.6%`**), `6` `<article class="ins">` (`1` dataset + `5`
    featured, **`-91.3%`**), `15` `.ins-bar` (**`-95.3%`**), `ins-more-cards` absent.
- **`insurance-customers-100k.csv` (`auto` with `examples/config.json`, 48 analyses, 11 insights)**:
  - `#insights` = `45,424` bytes (`3.7%` of `1,232,501`), `129` `<tr>`, `11` `<article class="ins">`
    (`5` visible + `6` in collapsed `<details class="ins-more-cards">`), `0` `.ins-bar`.
- **`examples/datasets/insurance-customers.csv` (3k rows, `--deep --details`)**:
  - `#insights` = `88,869` bytes (`6.7%` of `1,333,362`), `121` `<tr>`, `6` `<article class="ins">`,
    `15` `.ins-bar`, `ins-more-cards` absent.
- **Contract, regression, and browser suites**:
  - `tests/report/test_insights_section_contract.py` (`ENABLED_LOTS = {"0", "1", "2"}`, `13 passed`),
    `tests/scan/test_report_insights_html.py` (`11 passed`), and `tests/browser/report.cjs`
    (desktop `1440×1050` and mobile `390×844` in dark and light themes, zero horizontal overflow).
