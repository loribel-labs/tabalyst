# Relationships in Tabalyst Report (JSON-first and passive HTML)

Status: contract written at lot 0 and implemented through lots 1 to 4 of the Relationships plan
(`tabalyst-gb`, `KANBAN/05-PROGRESS/2026-11-24-tabalyst-relationships-plan.md`).
Decision record: ADR `2026-11-24-relationships-json-first-and-ranking` (amends `O41`, `O45`, `O51` in
`docs/dev/scan/design.md` 18.14, 19.3, 20.13 and 20.22).
Contract tests: `tests/report/test_relationships_contract.py` (all lots enabled).
Maintainer documentation, never published.

## 1. Purpose and scope

Tabalyst Scan's second pass computes contingency tables (`category_crosstab`) and numeric
correlations (`pearson_correlation`) over every row of a dataset. Prior to revision 8 of the Report
profile (`tabalyst.report`), all grouping, ranking, mirror pairing, strength labelling and
truncation lived in `report_relations.py` at HTML render time, while nothing was serialized under
`report.datasets[]`. At the same time, the planner's feature order (`pattern`, `length`, `prefix`,
`value`) and `value_direction` caused exact categorical bijections and low-cardinality associations
to fall back onto artificial `prefix` or `length` tables, inflating `#relationships` with redundant
and low-lift matrices.

This contract defines:

1. the strict boundary between deterministic mathematics (JSON), passive rendering (HTML), and
   domain/causal interpretation (outside the engine);
2. the planner fixes for `category_crosstab` feature precedence and `value_direction` (lot 1);
3. the deterministic mathematical deductions and exact JSON schema of `report.datasets[].relations`
   at `format_revision: 8` (lot 2; bumped from 7 after `date_stats` claimed revision 7 on `main`);
4. the passive, reduced HTML presentation of section `12 / Relationships` and behavior when
   `relations` is absent (lot 3).

`category_stats` (numbers of a column by category) stays in `report_insights.py` (Insights section)
and is not moved into `relations`.

## 2. Boundary: Mathematics (JSON) vs Passive HTML vs Human / AI

| Layer | Owns | Forbidden |
| --- | --- | --- |
| **Engine & JSON** (`tabalyst.report`, `report.datasets[].relations`) | Equivalence classes (1-1 bijections), functional dependencies, direct transitivity reduction (`transitive_via`), mirror pairing (`mirror_of`), equivalent-member redundancy (`equivalent_via`), `baseline`, `purity_forward`, `purity_reverse`, `lift`, `low_signal`, `tier` (`primary` \| `secondary`), stable `tier_reasons` codes, pre-computed cell shares/flags, linked Pearson correlations, exposure enforcement (`mask`/`hide`). | Natural-language sentences, prose explanations, causal claims, domain value judgments, cleaning recommendations. |
| **HTML renderer** (`reporting.py`, `report_labels.py`, `templates/report.html`) | Reading `dataset.relations` directly, translating stable codes to English labels via `report_labels.py`, formatting numbers/percentages, rendering a compact summary + primary cards + collapsed `<details>` for secondary items + a sober non-causality methodological note. | Computing scores, lift, mirrors, transitivity, equivalence classes, sorting/re-ranking, or inventing truncation/grouping rules at render time. |
| **Outside engine** (Human or external AI reading JSON) | Causal or business direction (`title` vs `gender`), entity merging decisions, judging whether exceptions are data errors or valid domain cases, narrative synthesis. | — |

## 3. Scan planner rules (`category_crosstab`, lot 1)

### 3.1 Feature precedence (`scanner/features.py`)

```python
FEATURES = ("value", "pattern", "prefix", "length")
```

When two features of the same ordered pair `(category, column)` produce an equal rounded score
(`DECIMALS = 6`) during exploration (or when `report_relations` orders features), `value` wins over
`pattern`, which wins over `prefix`, which wins over `length`.

Rationale: `value` compares actual analytical values without information loss; `pattern`, `prefix`
and `length` are lossy derived proxies that must never hide an exact value relationship on a tie.

### 3.2 `value_direction` and reverse-direction suppression (`scanner/planner/crosstabs.py`)

For two columns `A` and `B`:

1. `value_direction(category, column, placed)` returns `True` when `category` has strictly fewer
   distinct values (`frequencies_distinct`) than `column`, or on a tie when
   `placed[category.field] < placed[column.field]`.
2. **Mutual `value` eligibility rule**: when a pair `(cat, col)` has both columns eligible for
   `value` (`"value" in col.coders` and `cat` is an eligible category, meaning `col` has complete
   frequencies within `max_distinct`), and `value_direction(cat.facts, col.facts, placed)` is
   `False`:
   - Automatic exploration (`explore_dataset`) skips **all** features (`value`, `pattern`, `prefix`,
     `length`) for `(cat, col)`, because the canonical direction `(col, cat)` is already explored
     with `value` first.
   - This prevents a reverse pair (e.g., `gender -> title`, `province_name -> province_code`,
     `contract_status -> contract_type`) from having `value` suppressed and falling back onto
     `length` or `prefix`.
3. **High-cardinality targets preserved**: when `col` does **not** offer `"value"` (for instance
   `frequencies_distinct > max_distinct` or `NO_FREQUENCIES`, such as `postal_code`, `customer_id`,
   `email`), `pattern`, `prefix` and `length` remain evaluated normally in `explore_dataset`.
4. **Canonical direction redundancy**: in the canonical direction `(cat, col)` where `"value"` is
   evaluated, derived features (`pattern`, `prefix`, `length`) whose rounded exploration score is
   at most `value.score` rank after `value` (by `FEATURES` order) and are marked `redundant = True`
   (`redundant_feature` if `value` is selected automatically).
5. **Explicit requests unaffected**: `explicit_proposals` does not apply `value_direction` or
   reverse-direction suppression; callers asking explicitly for a direction or feature still get it.

## 4. Mathematical deductions (`report.datasets[].relations`, lot 2)

All deductions are pure, deterministic functions of the Report document (`analyses.deep`,
`datasets`, `columns[].exposure`) with zero file I/O and zero natural-language strings.

### 4.1 Exposure enforcement (`mask` and `hide`)

Let `exposure_of[col_id]` be `column.exposure` (`"mask"`, `"hide"`, `"show"`, or `None`). A column
is **withheld** when `exposure_of.get(col_id) in ("mask", "hide")`.

- Any `category_crosstab` or `pearson_correlation` entry where either `field` or `partner` is
  withheld **must be omitted** from `equivalence_classes`, `categorical`, and `correlations`.
- Each omitted analysis increments `summary.withheld_count` by 1.
- No raw value, category label, feature class label, or `ExceptionExample` from a withheld column
  may ever appear in `report.datasets[].relations`.

### 4.2 Per-table metrics (`CrosstabResult`)

For each completed `category_crosstab` analysis whose two columns are not withheld:

- $N_{\text{cls}} = \text{counted} = \sum_{i,j} c_{i,j}$
- `baseline`: `purity.baseline` $= \max_j(\text{column\_totals}[j]) / N_{\text{cls}}$, or `None`
  when $N_{\text{cls}} = 0$.
- `purity_forward`: `purity.forward.value` $= \sum_i \max_j(c_{i,j}) / N_{\text{cls}}$, or `None`
  when $N_{\text{cls}} = 0$.
- `purity_reverse`: `purity.reverse.value`, or `None` when $N_{\text{cls}} = 0$.
- `lift`: `purity_forward - baseline` when both are not `None`, else `None`.
- `cramers_v`: `association.cramers_v` (`None` if undefined).
- `corrected_cramers_v`: `association.corrected` (`None` if undefined).
- `stable`: `association.stable` (`bool | None`).

### 4.3 `low_signal` criterion

Constants:

```python
LOW_LIFT_THRESHOLD = 0.02
NEAR_FUNCTIONAL_MIN_PURITY = 0.90
TRANSITIVITY_LIFT_EPSILON = 0.01
EQUIVALENCE_LIFT_EPSILON = 0.01
```

`low_signal` is `True` iff at least one condition holds:

1. `lift is not None and lift < LOW_LIFT_THRESHOLD` (`lift < 0.02`);
2. `stable is False and len(rules) == 0`;
3. `corrected_cramers_v is None` (`association.defined is False`).

Otherwise `low_signal` is `False`.

### 4.4 Equivalence classes (`1-1` bijections)

A completed `category_crosstab` table establishes a `1-1` bijection iff all of the following hold:

1. `feature.kind == "value"`;
2. `counted > 0`;
3. `exceptions.count == 0`;
4. `purity_forward == 1.0` and `purity_reverse == 1.0`;
5. `association.effective_categories == association.effective_classes >= 2`;
6. every `other` axis is empty (`row_totals[-1] == 0` when the last row class has `kind == "other"`,
   and `column_totals[-1] == 0` when the last column class has `kind == "other"`).

Equivalence classes are the connected components (with size $\ge 2$) of the undirected graph whose
edges are these `1-1` bijections.

**Canonical representative choice** for each equivalence class $C$:
Columns $u \in C$ are sorted by:

1. descending present value count (`dataset.record_count - column.missing_count`);
2. ascending `column.position` in `dataset.columns`;
3. ascending `column.id`.

The first column in this order is `canonical_column_id`. All other columns in $C$ are
non-canonical members (`member_column_ids` lists all members in the same deterministic sort order,
starting with `canonical_column_id`).

### 4.5 Relation kind (`relation_kind`)

Each categorical relation is classified into one mutually exclusive `relation_kind`:

1. `"equivalence"`: satisfies all 6 conditions of section 4.4 (`1-1` bijection).
2. `"functional_dependency"`: not `"equivalence"`, and `counted > 0`, `exceptions.count == 0`,
   `purity_forward == 1.0`, `association.effective_categories >= 2`,
   `association.effective_classes >= 2`.
3. `"near_functional"`: not `"equivalence"` and not `"functional_dependency"`, and
   `purity_forward is not None and purity_forward >= NEAR_FUNCTIONAL_MIN_PURITY` and
   `not low_signal`.
4. `"association"`: all other completed tables.

### 4.6 Graph redundancy reduction

Deductions are applied in a fixed deterministic order over the dataset's non-withheld completed
`category_crosstab` items:

1. **Leading feature per ordered pair `(category_id, column_id)`**:
   If multiple features were computed for the exact same ordered pair `(category_id, column_id)`,
   they are ranked by:
   `(corrected_cramers_v is None, -(corrected_cramers_v or -1.0), FEATURES.index(feature), item_id)`.
   The first item is the leading relation of `(category_id, column_id)`. Any subsequent item gets
   `redundant_feature_of = leading.id` and `"redundant_feature"` in `tier_reasons`.
   Only leading relations participate in mirror, equivalence-member, and transitivity graph edges.

2. **Mirror pairing (`mirror_of`)**:
   If both `(A, B)` and `(B, A)` exist among leading relations, they are compared by:
   `(not low_signal, relation_kind == "equivalence" and A == canonical(A, B), corrected_cramers_v or -1.0, lift or -1.0, purity_forward or -1.0, counted, -pos(A), -pos(B))`
   (where `pos` is `column.position`). The stronger direction stays principal; the weaker direction
   gets `mirror_of = stronger.id` and `"redundant_mirror"` in `tier_reasons`.

3. **Equivalent-member redundancy (`equivalent_via`)**:
   - **Inside an equivalence class $C$** with canonical representative $R$:
     - Direct edges incident to $R$ that are not mirrors stay free of `equivalent_via` (`primary`
       if not `low_signal`).
     - Any chord `(M_1, M_2)` between two non-canonical members $M_1 \ne R, M_2 \ne R$ gets
       `equivalent_via = R` (or the representative edge ID if one exists, wait — `equivalent_via`
       always holds a relation ID when shadowing a third-column relation, or the canonical relation
       ID: specifically, `equivalent_via` is the `id` of the canonical relation when a corresponding
       canonical relation exists; for a chord `(M_1, M_2)` inside $C$, it points to the edge
       connecting $R$ to $M_1$ or $M_2$ if present, else `R` — to keep `equivalent_via` strictly a
       relation `id` whenever possible, let's define `equivalent_via: str | None` as the `id` of the
       dominating canonical relation, and for an internal chord without a single edge ID, store the
       first canonical equivalence relation ID of class $C$!).
   - **Between a non-canonical member $M \in C \setminus \{R\}$ and an external column $X \notin C$**:
     - Forward (`M -> X`, feature `f`): if `(R -> X)` exists with the same feature `f` (or `value`),
       is not a mirror, and `(lift(R->X) or 0.0) >= (lift(M->X) or 0.0) - EQUIVALENCE_LIFT_EPSILON`,
       then `M -> X` gets `equivalent_via = id(R -> X)` and `"equivalent_member"` in
       `tier_reasons`.
     - Reverse (`X -> M`, `feature == "value"`): if `(X -> R)` exists with `feature == "value"`,
       is not a mirror, and `(lift(X->R) or 0.0) >= (lift(X->M) or 0.0) - EQUIVALENCE_LIFT_EPSILON`,
       then `X -> M` gets `equivalent_via = id(X -> R)` and `"equivalent_member"` in
       `tier_reasons`.

4. **Direct transitivity reduction (`transitive_via`)**:
   For any leading relation `A -> C` (not already `mirror_of`), look for an intermediate column
   $B \notin \{A, C\}$ such that:
   - `A -> B` is a leading relation with `relation_kind in ("equivalence", "functional_dependency")`
     (or `B -> A` is `"equivalence"` so `A -> B` holds symmetrically);
   - `B -> C` is a leading relation with `not low_signal` and the same `feature.kind` as `A -> C`;
   - `((lift(A->C) or 0.0) <= (lift(B->C) or 0.0) + TRANSITIVITY_LIFT_EPSILON)` and
     `((purity_forward(A->C) or 0.0) <= (purity_forward(B->C) or 0.0) + TRANSITIVITY_LIFT_EPSILON)`.

   If one or more such paths `[id(A->B), id(B->C)]` exist, choose the path maximizing
   `(lift(B->C) or -1.0, corrected_cramers_v(B->C) or -1.0, -pos(B))`, set
   `transitive_via = [id_AB, id_BC]` (using the relation IDs of the two hops), and add
   `"transitive_relation"` to `tier_reasons`.

### 4.7 `tier` and `tier_reasons`

Each `CategoricalRelation` has:

- `tier_reasons: list[TierReason]`, ordered canonically from the closed set:
  1. `"redundant_feature"` (`redundant_feature_of is not None`)
  2. `"redundant_mirror"` (`mirror_of is not None`)
  3. `"equivalent_member"` (`equivalent_via is not None`)
  4. `"transitive_relation"` (`len(transitive_via) > 0`)
  5. `"low_lift"` (`lift is not None and lift < LOW_LIFT_THRESHOLD`)
  6. `"unstable_no_rule"` (`stable is False and len(rules) == 0`)
  7. `"undefined_score"` (`corrected_cramers_v is None`)
- `tier: Literal["primary", "secondary"]`: `"secondary"` if `tier_reasons` is non-empty, else
  `"primary"`.

**Ordering of `categorical` in JSON**:

1. `"primary"` before `"secondary"`;
2. within `"primary"`: equivalences and exact functional dependencies first (`relation_kind == "equivalence"`, `relation_kind == "functional_dependency"`), then descending `corrected_cramers_v` (or `-1.0`), descending `lift` (or `-1.0`), descending `counted`, ascending `(pos(category), pos(column), feature_rank, id)`;
3. within `"secondary"`: same metric/position tie-breakers, with `redundant_mirror` placed after non-mirror items or adjacent via `mirror_of`? Keeping deterministic global rank (`primary` first, then `secondary` sorted by `(not low_signal, corrected_cramers_v or -1.0, lift or -1.0, id)`) ensures stable JSON output; the HTML displays `primary` cards in list order and `secondary` in a single collapsed summary table in list order.

### 4.8 Pre-computed contingency table payload

For each `CategoricalRelation`, the contingency matrix is already normalized for passive rendering:

- Empty `other` axes (`kind == "other"` with row/column total `0`) are omitted from `classes` and
  `rows` (`other_class` indicates whether an `other` column class remains).
- Each row (`RelationMatrixRow`) holds `id`, `label`, `kind`, `type`, `classified`, `rows`,
  `coverage`, `dominant_class_id`, `dominant_label`, `purity`, `exceptions`, and `cells`.
- Each cell (`RelationMatrixCell`) holds `count`, `share` (`count / classified` if `classified > 0`
  else `None`), `dominant: bool`, and `exception: bool`.
- `exceptions`: `count`, `cells`, `complete`, `listed` (`category_label`, `class_label`, `count`,
  `examples` with `record` and `value`).
- `rules` and `provided_rules`: copied in structured form without prose.

### 4.9 Numeric correlations (`correlations`)

For each completed `pearson_correlation` analysis whose two columns are not withheld:

- `strength_code`: `"negligible"` (`|r| < 0.10`), `"weak"` (`< 0.30`), `"moderate"` (`< 0.50`),
  `"strong"` (`>= 0.50`), or `None` when `coefficient is None`.
- `low_signal`: `True` when `not defined`, or when `abs(coefficient) < 0.10` and
  `(rank is None or rank.coefficient is None or abs(rank.coefficient) < 0.10)`.
- `tier`: `"primary"` when `defined and not low_signal`, else `"secondary"`.
- Sorted by `(tier != "primary", -max(abs(coefficient or 0.0), abs(rank.coefficient or 0.0) if rank else 0.0), field_id, partner_id)`.

## 5. Target JSON schema (`report.datasets[].relations`, `format_revision: 8`)

Attached to `DatasetProfile.relations` (`DatasetRelations`, non-null in every revision 8 document
written by `build_profile` / `attach_summaries`, optional `None` only when loading older
revisions <= 7):

```text
DatasetRelations
├── status: Literal["complete", "empty", "unavailable"]
├── available: bool
├── summary: RelationsSummary
│   ├── equivalence_class_count: int
│   ├── categorical_count: int
│   ├── primary_count: int
│   ├── secondary_count: int
│   ├── correlation_count: int
│   ├── primary_correlation_count: int
│   └── withheld_count: int
├── equivalence_classes: list[EquivalenceClass]
│   ├── id: str                              # e.g. "eq:01"
│   ├── canonical_column_id: str
│   ├── member_column_ids: list[str]
│   ├── cardinality: int
│   └── relation_ids: list[str]
├── categorical: list[CategoricalRelation]
│   ├── id: str                              # analysis id, e.g. "category_crosstab:rows:title>gender:value"
│   ├── category_id: str
│   ├── column_id: str
│   ├── feature: Literal["value", "pattern", "prefix", "length"]
│   ├── prefix_length: int | None
│   ├── source: Literal["source", "samples"]
│   ├── relation_kind: Literal["equivalence", "functional_dependency", "near_functional", "association"]
│   ├── tier: Literal["primary", "secondary"]
│   ├── tier_reasons: list[TierReason]
│   ├── strength_code: Literal["negligible", "weak", "moderate", "strong", "unstable"] | None
│   ├── low_signal: bool
│   ├── mirror_of: str | None
│   ├── equivalent_via: str | None
│   ├── transitive_via: list[str]
│   ├── redundant_feature_of: str | None
│   ├── rows_examined: int
│   ├── counted: int
│   ├── excluded: TableExclusions            # category_missing, feature_missing, both_missing, unclassified
│   ├── baseline: float | None
│   ├── purity_forward: float | None
│   ├── purity_reverse: float | None
│   ├── lift: float | None
│   ├── cramers_v: float | None
│   ├── corrected_cramers_v: float | None
│   ├── stable: bool | None
│   ├── low_share: float | None
│   ├── association_reason: str | None
│   ├── classes: list[RelationAxisClass]     # id, label, kind, type
│   ├── other_class: bool
│   ├── column_totals: list[int]
│   ├── rows: list[RelationMatrixRow]
│   ├── exceptions: RelationExceptionsSummary
│   ├── rules: list[RelationRuleSummary]
│   └── provided_rules: list[RelationProvidedRuleSummary]
├── correlations: list[NumericCorrelation]
│   ├── id: str
│   ├── field_id: str
│   ├── partner_id: str
│   ├── source: Literal["source", "samples"]
│   ├── defined: bool
│   ├── coefficient: float | None
│   ├── r_squared: float | None
│   ├── slope: float | None
│   ├── intercept: float | None
│   ├── rank: RankEstimate | None
│   ├── pairs: int
│   ├── rows: int
│   ├── excluded: PearsonExclusions
│   ├── reason: str | None
│   ├── strength_code: Literal["negligible", "weak", "moderate", "strong"] | None
│   ├── low_signal: bool
│   └── tier: Literal["primary", "secondary"]
└── exploration: ExplorationSummary | None
    ├── tables: list[ExploredTableSummary]   # scope, rows, possible, evaluated, listed, undefined, undefined_reasons
    └── pairs: list[ExploredPairSummary]     # scope, rows, possible, evaluated, listed, undefined, undefined_reasons
```

Strict invariants:

- Every string in `TierReason`, `strength_code`, `relation_kind`, `tier`, `status`,
  `association_reason`, and `reason` is a closed machine-readable code; **no prose sentence** is
  stored anywhere in `DatasetRelations`.
- `summary.primary_count + summary.secondary_count == len(categorical)`.
- `summary.categorical_count == len(categorical)`.
- `summary.correlation_count == len(correlations)`.
- `available` is `True` iff `len(categorical) > 0 or len(correlations) > 0`.

## 6. Passive HTML presentation (`12 / Relationships`, lot 3)

1. **Direct consumption**: `reporting.py` passes `projection.relations` and `report_labels` to
   `templates/report.html`. `report_relations.py` retains only pure label lookup / display
   formatting (no grouping, no scoring, no mirror matching, no re-sorting).
2. **When `relations` is absent or unavailable**:
   - If `projection.relations is None` (e.g., an older `format_revision <= 7` document passed to
     `render_report`) or `not projection.relations.available`, neither the navigation tab nor the
     `#relationships` section is rendered. The renderer never recomputes relationships from
     `analyses` on the fly.
3. **Layout of `#relationships`**:
   - **Summary strip** at the top: counts of detected `1-1` equivalence classes (listing linked
     column pairs), primary structural relationships, notable numeric correlations, and
     explorations summary (from `exploration`, translated via `report_labels.py`).
   - **Primary relationships**: compact overview table (`.rel-pri-table`) of all `primary`
     categorical relations, followed by detailed `.rel-card` blocks capped at
     `DISPLAY_LIMITS["relations"] = 5` (with `relation_exceptions = 5` inline exception cells and
     `relation_rules = 3` inline candidate rules, each expandable via `<details class="rel-sub">`;
     remaining primary tables stay summarized in `.rel-pri-table` and in the JSON profile).
   - **Secondary / redundant / low-signal relationships**: grouped into a single compact
     `<details class="rel-secondary">` accordion closed by default (one summary row per relation
     showing pair, feature, `relation_kind`, `purity_forward`, `baseline`, `lift`,
     `corrected_cramers_v`, and `tier_reasons` labels + reference note — without repeating full
     contingency matrices).
   - **Numeric correlations**: compact table of `correlations` (with `primary` highlighted first and
     `secondary` marked concisely).
   - **Methodological note**: sober notice stating that observed associations and candidate rules
     are descriptive only and do not imply causality or domain validity.

## 7. Final verification and measured impact (lots 3–4)

On `examples/datasets/insurance-customers.csv` (100,000 rows, 34 columns):

- **Before (`tabalyst` `0.8.1`, revision 6 audit on `insurance-combined.html`)**: `#relationships`
  occupied `300.4 KB` (`20` blocks, `33` tables, `441` `<tr>`); at lot 2 before HTML simplification,
  `242,446` bytes (`366` `<tr>`, `20` `rel-grid`, `10` `<details>`).
- **After (lots 3–4, revision 8)**:
  - `--deep --details`: `#relationships` drops to `60,674` bytes (`-75.0%` vs lot 2), `80` `<tr>`
    (`-78.1%`), `5` `.rel-card` / `5` `rel-grid` (`-75.0%`), and `1` collapsed
    `<details class="rel-secondary">` (verified on desktop `1440×1050` and mobile `390×844` in both
    dark and light themes with zero horizontal overflow).
  - `auto` mode: `#relationships` occupies `48,966` bytes (`66` `<tr>`, `5` `.rel-card`).
- **Contract and regression suites**: `tests/report/test_relationships_contract.py`
  (`ENABLED_LOTS = {"0", "1", "2", "3"}`), `tests/scan/test_contract_relations.py`,
  `tests/scan/test_report_relationships_html.py`, and `tests/browser/report.cjs`.
