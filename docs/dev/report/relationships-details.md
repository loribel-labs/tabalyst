# Dedicated Relationships detail page (`charts-relationships.html`)

Status: implemented across lots 0–3 of the Relationships `--details` plan (`tabalyst-gb`,
`KANBAN/05-PROGRESS/2026-11-27-tabalyst-relationships-details-page-plan.md`).
Decision record: ADR `2026-11-27-relationships-details-chart-page`.
Related contracts: `docs/dev/report/relationships.md` (`DatasetRelations`, report revision 8+),
`docs/dev/report/chart-pages.md` (`--details` trigger, `CHART_FILES`, ECharts CDN policy,
`_retire_column_pages`).
Contract tests: `tests/report/test_relationships_details_contract.py` (`ENABLED_LOTS = {"0", "1", "2"}`,
15 tests passing).
Maintainer documentation, never published.

## 1. Purpose and scope

Section `12 / Relationships` in `report.html` is intentionally compact: it caps `.rel-card` blocks
at `DISPLAY_LIMITS["relations"] = 5`, caps inline exception cells at `5` and candidate rules at `3`,
and collapses all `secondary` relations into a summary table without matrices
(`docs/dev/report/relationships.md` section 6).

This contract defines the complete dedicated detail page written under `tabalyst report --details`:

1. **File identity and lifecycle**: `charts-relationships.html` registered in `CHART_FILES`,
   written beside `col-NN-*.html` and `charts-missing.html`, retired cleanly by
   `_retire_column_pages`.
2. **Strict JSON-first passivity**: built exclusively from `report.datasets[].relations`
   (`DatasetRelations`, format revision 8+), `dataset.columns`, and `column_links` — zero reading
   of `analyses.deep`, zero mathematical recomputation, zero modifications to `scanner/` or
   `DatasetRelations`.
3. **Complete presentation with scalable `secondary` layout**: all `1-1` equivalence classes, all
   `primary` categorical cards (untruncated matrices, exceptions, candidate rules, and provided
   rules), all `secondary` categorical cards in a dedicated section (matrices collapsed by default
   per card), all numeric correlations, ECharts relationship visualisations from pre-serialized
   JSON, and passive client-side filtering/sorting over pre-rendered `data-*` attributes.
4. **Scope boundary**: strictly limited to `tabalyst report --details`; `tabalyst insights`
   (`layout="insights"`) is out of scope and unchanged.

## 2. Boundary: JSON vs Renderer vs Client-Side Controls

| Layer | Owns | Forbidden |
| --- | --- | --- |
| **Report JSON** (`report.datasets[].relations`, revision 8+) | All `equivalence_classes`, `categorical` (`primary` and `secondary`, matrices, `exceptions`, `rules`, `provided_rules`), `correlations`, `exploration`, `summary.withheld_count`, `mask`/`hide` omission. | Any new JSON fields or schema changes for this page (format revision stays unchanged). |
| **Presentation & Template** (`report_relations.py`, `report_charts.py`, `reporting.py`, `templates/charts_relationships.html`) | Building passive card/link/anchor/data-* projections and ECharts payload from `DatasetRelations` + `column_links`, translating closed codes via `report_labels.py`, rendering HTML tables first and ECharts JSON payload. | Reading `profile.analyses`, computing `lift` / `purity` / Cramér's V / mirrors / transitivity / equivalence / correlations, truncating `primary`/`secondary` lists with `DISPLAY_LIMITS`. |
| **Client-side JS** (`static/report.js` / `static/charts_relationships.js`) | Filtering and sorting pre-rendered cards via `data-*` attributes (`tier`, `relation_kind`, `feature`, column search, sort key), toggling secondary `<details>`, drawing ECharts figures from inlined `<script type="application/json">` with theme/resize observers and offline fallback. | Recomputing statistical metrics, making network calls other than loading pinned `ECHARTS` from CDN, or mutating underlying figures. |

## 3. File Naming, Generator, and Trigger

### 3.1 Registry and output path

- Topic key in `report_charts.py`: `"relationships"`.
- `CHART_FILES["relationships"] = "charts-relationships.html"`.
- `TOPIC_TITLES["relationships"] = "Relationships"`.
- Output path: `page_dir / "charts-relationships.html"`, where `page_dir = report.with_suffix("")`.
- Generator meta tag: `<meta name="generator" content="Tabalyst chart page">` (identical to
  `charts-missing.html`, matching `_GENERATORS["chart"]` in `service.py`).

### 3.2 Trigger and lifecycle (`service.py`)

- **Trigger**: `tabalyst report --details` (`details=True` in the Python API), governed by the
  existing `check_details(details, deep_section)` guard (`deep.mode == "off"` raises
  `ConfigurationError`), confirmation rules (exit code `3` outside a terminal without `--yes`),
  and `--scan --details` source availability check (exit code `4`).
- **Empty / unavailable rule**: a dataset gets a section on `charts-relationships.html` iff
  `dataset.relations is not None and dataset.relations.available` (i.e., `len(categorical) > 0` or
  `len(correlations) > 0`).
  - If **no** dataset in the report has `relations.available`, `charts-relationships.html` is
    **not** written, no links to it are emitted in `report.html` or `col-NN-*.html`, and a warning
    note is recorded for each omitted dataset (mirroring `missing_sections` `LeftOut` reasons:
    `withheld_columns` when `summary.withheld_count > 0` and nothing remains, `unavailable` when
    `relations is None` or `status == "unavailable"`, else `no_relationships`).
  - In multi-dataset reports where at least one dataset has `relations.available`,
    `charts-relationships.html` is written containing one `<section class="panel" id="<dataset.id>">`
    per available dataset in report order; datasets without available relationships are omitted from
    the page and receive no link to it.
- **Overwrite protection and retirement (`--force`)**:
  - `charts-relationships.html` is included in `protected` / existing-file checks in
    `_write_report` (`ReportError` when existing without `--force` or on symlink/input collision).
  - `_retire_column_pages(page_dir, keep=...)` already matches `charts-[a-z0-9-]+\.html` carrying
    `_GENERATORS["chart"]`. Adding `charts-relationships.html` to `keep` when written ensures:
    - forced runs without `--details` remove `charts-relationships.html`;
    - forced runs with `--details` where no dataset has available relationships anymore remove the
      stale `charts-relationships.html`;
    - user-authored files without `<meta name="generator" content="Tabalyst chart page">` are never
      removed.

## 4. Network Policy and Apache ECharts Integration

- Follows `docs/dev/report/chart-pages.md` section 5 and ADR
  `2026-11-11-report-chart-pages-echarts-cdn`:
  - `report.html` and `col-NN-*.html` (when without ECharts) **never** load external scripts or
    stylesheets.
  - `charts-relationships.html` loads the pinned `report_charts.ECHARTS` CDN script (`Apache ECharts`
    `6.1.0`) with `integrity` (SRI `sha384`), `crossorigin="anonymous"`,
    `referrerpolicy="no-referrer"`, and `<meta name="referrer" content="no-referrer">`.
  - No report data is ever sent to any external server; all chart payloads are inlined via
    `<script type="application/json">` using `tojson`.
- **Tables first & offline fallback**:
  - Every figure, contingency matrix, exception cell, rule, and correlation stays rendered in static
    HTML tables/cards, readable with JavaScript disabled or when the CDN is blocked/offline.
  - Each ECharts frame provides a visible fallback message (`class="chart-msg"`, `data-msg`) when
    `window.echarts` is unavailable.
  - Charts read colors and fonts from CSS custom properties (`theme.css`), redraw via
    `MutationObserver` when `data-theme` changes on `<html>`, and adapt via `ResizeObserver` on
    viewport changes (including narrow mobile `< 600px`).

## 5. Page Content and Structure

### 5.1 Navigation and cross-links

- **Sidebar & Header on `charts-relationships.html`**:
  - Brand header, page title (`Relationships | <source.name> | Tabalyst`), dataset index links
    (`#<dataset.id | urlencode>` with badge count), link back to `Full report` (`../<report.name>`),
    theme toggle (`tabalyst-theme`), and Print / PDF button.
- **Links from `report.html`** (when `charts-relationships.html` is written for a dataset):
  - Sidebar `Charts` group (`chart_links[dataset.id]`) includes
    `("relationships", "Relationships", "<stem>/charts-relationships.html#<dataset.id>")`.
  - Section `12 / Relationships` header or summary displays a clear action link (e.g.,
    `Open full relationships page ->`) pointing to `<stem>/charts-relationships.html#<dataset.id>`.
  - When `--details` is omitted, `report.html` `12 / Relationships` remains unchanged.
- **Links from `col-NN-*.html`** (`column_charts`):
  - A column page's `charts` navigation group includes
    `("Relationships", "charts-relationships.html#<dataset.id>")` iff the column ID appears in at
    least one non-withheld `equivalence_classes`, `categorical`, or `correlations` entry of that
    dataset (and never if the column's exposure is `"mask"` or `"hide"`).
- **Links to `col-NN-*.html` inside `charts-relationships.html`**:
  - Column names in equivalence lists, card headers, overview tables, and correlation tables link to
    their sibling `col-NN-*.html` page (relative path inside `page_dir`) when present in
    `column_links`.

### 5.2 Per-dataset sections (untruncated)

Each dataset section (`<section class="panel" id="{{ s.dataset }}">`) renders strictly from
`DatasetRelations`:

1. **Metrics strip**:
   - `1-1 equivalences` (`summary.equivalence_class_count`),
   - `Primary relationships` (`summary.primary_count`),
   - `Secondary relationships` (`summary.secondary_count`),
   - `Numeric correlations` (`summary.correlation_count`, noting `summary.primary_correlation_count`),
   - `Withheld` (`summary.withheld_count`, shown when `> 0`).
2. **Interactive ECharts visualization(s)**:
   - Driven purely by pre-serialized `DatasetRelations` JSON (e.g., column relationship graph with
     deterministic layout showing `1-1` equivalences, `primary` and `secondary` categorical edges,
     and numeric correlations, plus narrow-screen `< 600px` bar summary fallback).
3. **`1-1` value equivalences**:
   - Full list of `equivalence_classes` with member column links, `canonical_name`, and `cardinality`.
4. **Client-side filter & sort toolbar** (passive DOM filtering via `data-*` attributes):
   - **Tier**: `All` / `Primary` / `Secondary` (with pre-rendered counts).
   - **Kind**: `All` / `equivalence` / `functional_dependency` / `near_functional` / `association`.
   - **Feature**: `All` / `value` / `pattern` / `prefix` / `length`.
   - **Column search**: case-insensitive substring match against `category_name` and `column_name`.
   - **Sort**: `JSON order` (default, using pre-rendered `data-order`), `Cramér's V (high to low)`,
     `Lift (high to low)`, `Purity (high to low)`, `Exceptions (low to high)` / `(high to low)`.
   - **Live status** (`aria-live="polite"`) and `Reset` control.
5. **Primary categorical relationships** (`tier == "primary"`):
   - All `primary` relations rendered as full `.rel-card` blocks with stable card anchors (for
     cross-referencing from `secondary` `mirror_of` / `equivalent_via` / `transitive_via` /
     `redundant_feature_of` notes) — **no** `DISPLAY_LIMITS["relations"]` cap.
   - Each card includes full header badges, statistics (`rows_examined`, `counted`, `left_out`,
     `purity_forward`, `baseline`, `lift`, `purity_reverse`, `corrected_cramers_v`, `strength_label`,
     `exceptions.count`), `association_note`, full contingency matrix `.rel-grid`, **all**
     `exceptions.listed` rows (no `relation_exceptions = 5` cap), **all** `rules` (no
     `relation_rules = 3` cap), and **all** `provided_rules` (with `counter_examples` when listed).
6. **Secondary categorical relationships** (`tier == "secondary"`):
   - Placed in a dedicated `#<px>secondary` subsection with **all** `secondary` relations rendered
     as cards bearing `data-*` filter/sort attributes, `tier_reasons` pills, and `reference_note`
     linking to the referenced primary/canonical card anchor when present.
   - To keep initial DOM rendering and scrolling fast on wide datasets (50+ columns), each secondary
     card shows its header, metrics, `tier_reasons`, and `reference_note` visibly, while its full
     contingency matrix, exceptions table, and rules sit inside a `<details>` element **collapsed
     by default** (plus an optional section-level toggle to expand/collapse visible secondary cards).
7. **Numeric correlations** (`correlations`):
   - Full table of all `correlations` (`primary` first in JSON order, then `secondary`), displaying
     pair links, `tier_label`, `coefficient`, `r_squared`, `slope`, `intercept`, Spearman `rank`
     estimate (when present), `strength_label`, `pairs`, `rows`, and `note`.
8. **Exploration notes & methodological notice**:
   - `_exploration_notes(relations.exploration)` and the non-causality notice from
     `docs/dev/report/relationships.md` section 6.

## 6. Exposure Enforcement (`mask` and `hide`)

- `DatasetRelations` omits any `category_crosstab` or `pearson_correlation` where either column has
  `exposure in ("mask", "hide")` (`docs/dev/report/relationships.md` section 4.1).
- `charts-relationships.html` and `column_charts` inherit this guarantee strictly:
  - No withheld column name, value, category label, class label, or `ExceptionExample` ever appears
    in HTML tables, card attributes, ECharts JSON payloads, or `column.html` chart links.
  - Only the aggregate integer `summary.withheld_count` is displayed when non-zero.

## 7. Scope Boundary (`tabalyst insights`)

- `tabalyst insights` (`insights_service.py`, `layout="insights"`) continues to run with
  `details=False` and writes only `<stem>.insights.html`, `<stem>.insights.json`, and
  `<stem>.insights/col-NN-*.html`.
- `charts-relationships.html` is never written or linked by `tabalyst insights` in this scope.

## 8. Implementation Lots and Gates

- **Lot 0**: Technical contract (`this document`), ADR `2026-11-27-relationships-details-chart-page`,
  and contract test skeleton `tests/report/test_relationships_details_contract.py` (`ENABLED_LOTS = {"0"}`).
- **Lot 1**: Passive full presentation adapter (`report_relations.py` / `report_charts.py`),
  `render_relationships_page` (`reporting.py`), `templates/charts_relationships.html`, client-side
  JS & CSS; enable lot `"1"` contract tests.
- **Lot 2**: Integration into `service.py` (`write_scanned_report`, `_write_report`, `protected`,
  `_retire_column_pages`), cross-links in `report.html` and `column.html`, Playwright browser check
  (`tests/browser/report.cjs` + desktop/mobile, dark/light, CDN blocked fallback); enable lot `"2"`
  contract tests.
- **Lot 3**: Public & maintainer documentation (`docs/en/report/charts.md`,
  `docs/en/report/read-report.md`, `docs/en/reference/cli/report.md`, `docs/en/report/csv.md`,
  `docs/en/report/index.md`, `README.md`, `docs/dev/architecture.md`,
  `docs/dev/report/conformance.md`, `docs/dev/report/relationships-details.md`), demo regeneration
  checks (`examples/tools/regenerate.py --fresh`), full repository checks.

## 9. Final verification and measured output (lots 2–3)

Verified on `examples/datasets/insurance-customers.csv` (3,000 rows, 34 columns) with
`tabalyst report --deep --details --yes` (`D:\GIT.test\tabalyst\artifacts\insurance-details\`):

- **`report.html`**: `1,329,571` bytes (keeps `#relationships` compact with 5 primary `.rel-card`
  blocks and links to `report/charts-relationships.html#rows` from `#relationships` and the
  **Charts** sidebar, with zero external CDN `<script>`/`<link>` tags).
- **`report/charts-relationships.html`**: `576,453` bytes, rendering all `1` equivalence class,
  `7` primary `.rel-card` blocks, `13` secondary `.rel-card.rel-card-sec` blocks (matrices/rules
  inside collapsed `<details class="rel-sec-details">`), `1` numeric correlation, and `366`
  `<tr>` table rows.
- **Browser regression (`tests/browser/report.cjs`)**: passed across desktop (`1440×1050`) and
  mobile (`390×844`) viewports in dark and light themes, including offline/CDN-blocked fallback,
  client-side filters/sorting, and cross-links between `report.html`, `col-NN-*.html`, and
  `charts-relationships.html`.
- **Showcase demos**: `examples/tools/regenerate.py --fresh` runs without `--details`; none of the
  standalone showcase report folders emit `charts-relationships.html` or `charts-missing.html`.
