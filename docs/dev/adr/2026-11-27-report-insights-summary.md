# Insights section JSON-first summary and lightweight HTML presentation

Date: 2026-11-27 (lot 0 of the Insights section lightweighting plan)

## Context

In Report profile `0.2.0` revision 8 (`tabalyst`), `13 / Insights` in `report.html` is rendered by
looping over `shown_cards(dataset.insights, DISPLAY_LIMITS["insights"])` (`25` cards **per family**)
and expanding every `<article class="ins">` card in full (facts, horizontal bar charts, and nested
tables). On real and generated datasets with `--deep`:

- `insurance-customers` (100,000 rows, 34 columns): `#insights` weighs `293,933` bytes (`19.1%` of
  the report), `546` `<tr>`, `69` full `<article class="ins">` cards across `7` families (`68` of
  which have `scope == "both"` and are already rendered on `col-NN-*.html` under `--details` and in
  `tabalyst insights`, while only `1` card `missing` has `scope == "dataset"`).
- `computers-3k-extended-units` (90+ columns): `#insights` weighs `431,584` bytes (`18.0%`), `948`
  `<tr>`, and `DISPLAY_LIMITS["insights"] = 25` silently truncates `shape` (`41 -> 25`) and `drift`
  (`94 -> 25`) in Scan column order rather than by signal strength.
- `crm` 100k: `#insights` weighs `152,083` bytes (`13.7%`), `241` `<tr>`, `37` cards.

Meanwhile, JSON consumers receive `analyses.deep.analyses` (often 100+ raw items) with no
pre-computed salience ranking or dataset summary, unlike `12 / Relationships` which introduced
`report.datasets[].relations` at revision 8.

## Decision

1. **JSON-first salience model (`lot 1`, `format_revision: 9`)**:
   - Add a pure, deterministic `DatasetInsightsSummary` block attached to
     `DatasetProfile.insights_summary` (`report.datasets[].insights_summary`) during
     `build_profile` / `attach_summaries`.
   - Compute a normalized salience score in `[0.0, 1.0]` per family using closed, objective
     mathematical formulas (`epsilon_squared`, corrected Cramér's V, Tukey outlier shares + skewness,
     residual share, redundant duplicate share, mixed/unparsed measure share, invalid/ambiguous date
     share, long-text/multiline/digit shares, validated mask diversity, JSON structural/array
     variation), with deterministic tie-breaking by `FAMILY_ORDER`, column position, and card ID.
   - Select at most `MAX_FEATURED_CARDS = 5` featured `both`-scoped cards globally, with at most
     `MAX_FEATURED_PER_FAMILY = 2` per family.
   - Store **zero** natural-language sentences in `report.datasets[].insights_summary`.
   - Enforce `mask`/`hide` exposure rules identically to `dataset_insights` and `relations`.
   - Bump `FORMAT_REVISION` from `8` to `9` (`format_version: "0.2.0"` unchanged), regenerate
     `src/tabalyst/schemas/tabalyst.report.schema.json`, and update
     `docs/en/report/profile-changelog.md`.

2. **Lightweight passive HTML in `report.html` (`lot 2`)**:
   - Render `13 / Insights` passively from `dataset.insights_summary` (omitting `#insights` when
     `insights_summary is None` on revision `<= 8` profiles rather than recomputing salience at
     render time):
     1. top metrics strip (`total_cards`, `families_count`, `columns_covered`, `featured_cards`,
        optional `withheld_count`);
     2. full `dataset`-scoped cards (`missing` with `charts-missing.html` link, JSON root
        `structure`);
     3. featured `both`-scoped cards (at most `5`, max `2` per family, linking to
        `col-NN-*.html#c-...` under `--details`);
     4. compact summary table (`.ins-summary-table`) listing all `column_items` in salience rank
        order with direct column-page links under `--details`;
     5. when `--details` is absent (`not column_links`, e.g. `auto` mode), a single collapsed
        `<details class="ins-more-cards">` holding up to `25` remaining cards so standalone reports
        remain self-contained without bloating initial page height.
   - Keep `column.html` (`_column_insights`), `insights_column.html`, `insights_index.html`, and
     `charts-missing.html` completely unchanged.

## Consequences

- JSON consumers (scripts, AI agents, `tabalyst-apps`) get ranked, exposure-safe salience metrics
  directly in `report.datasets[].insights_summary`.
- `report.html` `#insights` drops substantially in byte size and DOM table/card weight on `--deep`
  reports while preserving dataset-wide findings (`missing`, root `structure`), top salient column
  cards, and full per-column navigation under `--details`.
- Standalone `auto` reports without `--details` retain full readability via the summary table, top
  5 featured cards, and the collapsed `<details>` block.
- Report format revision rises to `9`; older revision `<= 8` profiles rendered directly omit
  `#insights` rather than running render-time salience scoring.

## Rejected

- **HTML-only truncation (`format_revision: 8` unchanged)**: would withhold ranked salience and
  summary metrics from JSON consumers and diverge from the JSON-first architecture established by
  `12 / Relationships`.
- **Zero column cards in `report.html`**: would hurt readability in `auto` mode and on small
  datasets where `--details` is not used.
- **Unbounded `<details>` without `--details`**: could re-introduce hundreds of KB in `report.html`
  when `--deep` is run without `--details`; capping the collapsed fallback at `25` cards bounds
  HTML size cleanly while directing users to `--details` or `tabalyst insights`.
