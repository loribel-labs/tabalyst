# Dedicated `charts-relationships.html` detail page under `--details`

Date: 2026-11-27 (lot 0 of the Relationships `--details` page plan)

## Context

`docs/dev/report/relationships.md` (Report format revision 8) introduced deterministic
relationship deductions in `report.datasets[].relations` (`DatasetRelations`) and compacted
section `12 / Relationships` in `report.html` by capping `.rel-card` blocks at
`DISPLAY_LIMITS["relations"] = 5`, capping inline exception cells at `5` and candidate rules at `3`,
and collapsing all `secondary` relations into a summary table without contingency matrices.

While `report.html` must stay compact and self-contained offline, analysts running
`tabalyst report --details` need a dedicated page showing **every** `primary` and `secondary`
relationship with full matrices, listed exceptions, rules, `1-1` equivalences, and numeric
correlations — strictly rendered from `DatasetRelations` without recomputing statistics or
modifying `scanner/`.

## Decision

1. **Chart page registry (`charts-relationships.html` with ECharts CDN)**:
   - Register topic `"relationships"` in `report_charts.CHART_FILES` as
     `charts-relationships.html` (with `<meta name="generator" content="Tabalyst chart page">`),
     beside `charts-missing.html` and `col-NN-*.html` inside `<report_stem>/`.
   - Load `report_charts.ECHARTS` (`6.1.0` pinned jsDelivr URL with SRI `sha384`,
     `crossorigin="anonymous"`, and `referrerpolicy="no-referrer"`) following
     `docs/dev/report/chart-pages.md` and ADR `2026-11-11-report-chart-pages-echarts-cdn` so the
     page can render interactive relationship visualizations from pre-serialized `DatasetRelations`
     JSON while keeping all HTML tables and cards 100% readable offline or when the CDN is blocked.
   - `report.html` remains strictly self-contained with zero external network requests.

2. **Full `primary` and `secondary` presentation with passive client-side controls**:
   - Render every `equivalence_classes`, `primary`, `secondary`, and `correlations` entry with no
     `DISPLAY_LIMITS` cap and no truncation of `exceptions.listed`, `rules`, or `provided_rules`.
   - Separate `primary` (expanded by default) from `secondary` (dedicated section with each card's
     detailed matrix, exceptions, and rules inside a `<details>` element collapsed by default so
     50+ column datasets stay fast and readable).
   - Provide a passive client-side toolbar (tier `All` / `Primary` / `Secondary`, `relation_kind`,
     `feature`, column search, and deterministic sorting) operating exclusively on pre-rendered
     `data-*` attributes without computing any scores or statistics in JavaScript.

3. **Empty / unavailable lifecycle matching `charts-missing.html`**:
   - If no dataset in the report has `relations is not None and relations.available`, write no
     `charts-relationships.html` file and emit no links to it in `report.html` or `col-NN-*.html`.
   - Under `--force`, `_retire_column_pages` removes a stale `charts-relationships.html` (bearing
     the Tabalyst chart page generator tag) whenever `--details` is omitted or no dataset has
     available relationships anymore.

4. **Strict scope boundary (`tabalyst report --details` only)**:
   - Keep `tabalyst insights` (`layout="insights"`) completely out of scope; it continues to write
     only `<stem>.insights.html`, `<stem>.insights.json`, and `<stem>.insights/col-NN-*.html`.

## Consequences

- `charts-relationships.html` reuses the existing `--details` trigger (`check_details`, forced
  second pass, confirmation rules, `protected` path checks, and `_retire_column_pages`) and the
  ECharts CDN/SRI infrastructure already tested for `charts-missing.html`.
- `report.html` `#relationships` stays light in both default and `--details` modes while linking
  directly to `charts-relationships.html#<dataset.id>` when `--details` generated it.
- Exposure guarantees (`mask` / `hide` omission in `DatasetRelations`) are preserved automatically
  across HTML tables, ECharts JSON payloads, and `column.html` links.
- No changes to `scanner/`, `DatasetRelations`, or Report `FORMAT_REVISION` are needed.

## Rejected

- **Offline-only `relationships.html` without ECharts**: avoids CDN dependency on the detail page
  but prevents interactive visual overview of multi-column relationship graphs/bars alongside the
  matrices, diverging from the `CHART_FILES` detail-page model in `chart-pages.md`.
- **Expanding all `secondary` matrices unconditionally**: on wide datasets with dozens of redundant
  or low-signal tables, expanding every contingency matrix by default creates excessive DOM size
  and slows navigation.
- **Writing an empty `charts-relationships.html` when no relations exist**: adds dead files and
  inconsistent UX compared with `charts-missing.html`.
- **Adding `charts-relationships.html` to `tabalyst insights`**: couples two commands with
  different page layouts (`docs/dev/insights/design.md`) before validating the Report `--details`
  experience.
