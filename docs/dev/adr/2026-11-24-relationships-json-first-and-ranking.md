# Relationships JSON-first architecture and `value` precedence

Date: 2026-11-24 (lot 0 of the Relationships plan)

## Context

In Report profile `0.2.0` revision 6 (`tabalyst` `0.8.1`), the `12 / Relationships` section is
computed at HTML render time in `src/tabalyst/report_relations.py` directly from
`analyses.deep.analyses` and is not serialized under `report.datasets[]`. On a 100,000-row,
34-column dataset (`insurance-combined`), `#relationships` grows to 300.4 KB (20 expanded blocks,
33 tables, 441 table rows) and exhibits two structural defects:

1. **Lossy feature fallbacks**: `FEATURES = ("pattern", "length", "prefix", "value")` gives derived
   proxies priority over `value` on ties, and `value_direction` disables `value` in the reverse
   direction (`cat.distinct >= col.distinct`) while still allowing `length` and `prefix` to be
   evaluated in that reverse direction. Exact `1-1` bijections (`title <-> gender`,
   `province_code <-> province_name`, `agency_code <-> branch`) and low-cardinality associations
   (`contract_status <-> contract_type`) are reported through `prefix` or `length` instead of
   `value`.
2. **Unfiltered graph and low-lift noise in HTML**: redundant non-canonical edges from `1-1`
   equivalences, direct transitive links (`agency_code -> branch -> customer_id`), low-lift tables
   (`lift < 0.02`, e.g., `province_code -> customer_id` with `+0.003`), and unstable tables with no
   candidate rules are expanded at the same visual level as strong structural dependencies, while
   external JSON consumers receive none of these structural deductions.

This amends decisions `O41`, `O45`, and `O51` in `docs/dev/scan/design.md` (sections 18.14, 19.3,
20.13, and 20.22).

## Decision

1. **Feature precedence and `value_direction` in Scan (`lot 1`)**:
   - Change `FEATURES` in `src/tabalyst/scanner/features.py` to
     `("value", "pattern", "prefix", "length")` so `value` wins on any score tie.
   - Update `explore_dataset` in `src/tabalyst/scanner/planner/crosstabs.py`: when both columns of
     a pair are eligible for `value` and `value_direction` rejects the reverse direction, skip
     derived features (`pattern`, `prefix`, `length`) in that reverse direction during automatic
     exploration as well. High-cardinality targets (where `value` does not apply) retain
     `pattern`, `prefix`, and `length`. Explicit `AnalysisRequest` queries via `explicit_proposals`
     remain unconstrained.
2. **JSON-first deduction model (`lot 2`, `format_revision: 7`)**:
   - Move all deterministic relationship mathematics (per-table `baseline`, `purity_forward`,
     `lift = purity_forward - baseline`, `low_signal`, `1-1` equivalence classes and canonical
     representative selection, functional dependency classification, mirror pairing `mirror_of`,
     equivalent-member tagging `equivalent_via`, direct transitivity reduction `transitive_via`,
     `tier: "primary" | "secondary"` with stable reason codes, pre-computed cell shares, linked
     Pearson correlations, and strict `mask`/`hide` exposure omission) into a pure module attached
     to `DatasetProfile.relations` (`report.datasets[].relations`).
   - Store **zero** natural-language sentences in `report.datasets[].relations`.
   - Bump `FORMAT_REVISION` from `6` to `7` (`format_version: "0.2.0"` unchanged), regenerate
     `src/tabalyst/schemas/tabalyst.report.schema.json`, and update
     `docs/en/report/profile-changelog.md`.
3. **Low-signal threshold**:
   - Classify a table as `low_signal` when `lift < 0.02`, or `stable is False and not rules`, or
     `corrected_cramers_v is None`.
4. **Strictly passive HTML (`lot 3`)**:
   - `12 / Relationships` renders `dataset.relations` directly using `report_labels.py`, with a
     summary strip, concise `primary` cards, a collapsed `<details>` summary table for `secondary`
     relations, and a non-causality methodological note. If `dataset.relations` is absent (such as
     revision `<= 6`), the renderer never recomputes relationships.
5. **External boundary**:
   - Causal direction, domain semantics, and exception adjudication remain outside `tabalyst`, for
     human analysts or external AI consuming the JSON profile.

## Consequences

- JSON consumers (scripts, AI agents, downstream apps) get complete, deterministic graph and
  signal deductions directly in `report.datasets[].relations` without parsing HTML or writing prose
  heuristics.
- Scan exploration stops wasting candidate/table budget on reverse `length`/`prefix` shadows of
  mutual `value` pairs.
- HTML report size and visual clutter in `#relationships` drop substantially while keeping all
  exact counts accessible in the collapsed secondary summary and the JSON document.
- Report format revision rises to `7`; older revision `<= 6` profiles rendered directly omit
  `#relationships` rather than running render-time math.

## Rejected

- **HTML-only filtering**: leaving `report_relations.py` as the owner of equivalence, transitivity,
  and lift ranking would withhold structural deductions from JSON consumers and violate the
  JSON-first architecture of the Report (`design.md` 18.14, 19.3).
- **Keeping `FEATURES` order unchanged**: filtering out `length`/`prefix` only in Report
  post-processing would still allow low-value reverse tables to consume Scan planner candidate and
  automatic-table budgets (`max_candidates = 20`, `automatic_tables = 8`).
- **Adding narrative explanations in JSON**: would couple the schema to English prose and blur the
  boundary between deterministic mathematics and domain interpretation.

## Revision note (2026-11-27)

Before lot 2 landed, `date_stats` claimed `format_revision: 7` on `main`. Lot 2 therefore
assigns `format_revision: 8` (`format_version: "0.2.0"` unchanged) to the introduction of
`report.datasets[].relations`.
