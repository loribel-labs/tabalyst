# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Pure mathematical deductions for ``DatasetProfile.relations`` (Report revision 7).

Computes exact baseline, purity, lift, low-signal classification, 1-1 equivalence
classes, functional dependencies, mirror pairing, equivalent-member redundancy,
direct transitivity reduction, pre-structured matrices, and Pearson correlation
classification with strict ``mask``/``hide`` exposure filtering and zero prose.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from tabalyst.models import AnalysesBlock, ColumnProfile, DatasetProfile
from tabalyst.relations_models import (
    CategoricalRelation,
    CategoricalStrengthCode,
    CorrelationStrengthCode,
    DatasetRelations,
    EquivalenceClass,
    ExplorationSummary,
    ExploredPairSummary,
    ExploredTableSummary,
    NumericCorrelation,
    RelationAxisClass,
    RelationExceptionExample,
    RelationExceptionItem,
    RelationExceptionsSummary,
    RelationKind,
    RelationMatrixCell,
    RelationMatrixRow,
    RelationProvidedRuleSummary,
    RelationRuleSummary,
    RelationsStatus,
    RelationsSummary,
    RelationTier,
    TierReason,
)
from tabalyst.scanner.features import FEATURES
from tabalyst.scanner.planner.models import AnalysisPlan
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    CrosstabResult,
    ExceptionCell,
    PearsonResult,
    TableClass,
)

LOW_LIFT_THRESHOLD = 0.02
NEAR_FUNCTIONAL_MIN_PURITY = 0.90
TRANSITIVITY_LIFT_EPSILON = 0.01
EQUIVALENCE_LIFT_EPSILON = 0.01

_STRENGTH_LIMITS: tuple[tuple[float, CorrelationStrengthCode], ...] = (
    (0.10, "negligible"),
    (0.30, "weak"),
    (0.50, "moderate"),
)


def _correlation_strength(score: float) -> CorrelationStrengthCode:
    magnitude = abs(score)
    for limit, code in _STRENGTH_LIMITS:
        if magnitude < limit:
            return code
    return "strong"


def _categorical_strength(
    corrected: float | None, stable: bool | None
) -> CategoricalStrengthCode | None:
    if corrected is None:
        return None
    if stable is False:
        return "unstable"
    return _correlation_strength(corrected)


def _is_equivalence(result: CrosstabResult) -> bool:
    """True iff ``result`` proves an exact 1-1 value bijection with >= 2 classes."""
    if result.feature.kind != "value" or result.counted <= 0:
        return False
    if result.exceptions.count != 0:
        return False
    if result.purity.forward.value != 1.0 or result.purity.reverse.value != 1.0:
        return False
    assoc = result.association
    if assoc.effective_categories != assoc.effective_classes or assoc.effective_categories < 2:
        return False
    row_other_empty = all(
        result.row_totals[i] == 0
        for i, cls in enumerate(result.categories.classes)
        if cls.kind == "other"
    )
    col_other_empty = all(
        result.column_totals[j] == 0
        for j, cls in enumerate(result.classes.classes)
        if cls.kind == "other"
    )
    return row_other_empty and col_other_empty


def _classify_relation(
    result: CrosstabResult,
    purity_forward: float | None,
    low_signal: bool,
) -> RelationKind:
    if _is_equivalence(result):
        return "equivalence"
    assoc = result.association
    if (
        result.counted > 0
        and result.exceptions.count == 0
        and purity_forward == 1.0
        and assoc.effective_categories >= 2
        and assoc.effective_classes >= 2
    ):
        return "functional_dependency"
    if (
        purity_forward is not None
        and purity_forward >= NEAR_FUNCTIONAL_MIN_PURITY
        and not low_signal
    ):
        return "near_functional"
    return "association"


def _exception_item(
    cell: ExceptionCell,
    categories: list[TableClass],
    classes: list[TableClass],
) -> RelationExceptionItem:
    return RelationExceptionItem(
        category_label=categories[cell.category].label,
        class_label=classes[cell.column].label,
        count=cell.count,
        examples=[
            RelationExceptionExample(record=ex.record, value=ex.value)
            for ex in cell.examples
        ],
    )


def _build_matrix(
    result: CrosstabResult,
) -> tuple[
    list[RelationAxisClass],
    bool,
    list[int],
    list[RelationMatrixRow],
    RelationExceptionsSummary,
    list[RelationRuleSummary],
    list[RelationProvidedRuleSummary],
]:
    categories = result.categories.classes
    classes = result.classes.classes
    keep_rows = [
        i
        for i, item in enumerate(categories)
        if item.kind != "other" or result.row_totals[i] > 0
    ]
    keep_cols = [
        j
        for j, item in enumerate(classes)
        if item.kind != "other" or result.column_totals[j] > 0
    ]
    axis_classes = [
        RelationAxisClass(
            id=classes[j].id,
            label=classes[j].label,
            kind=classes[j].kind,
            type=classes[j].type,
        )
        for j in keep_cols
    ]
    other_class = any(classes[j].kind == "other" for j in keep_cols)
    column_totals = [result.column_totals[j] for j in keep_cols]

    rows: list[RelationMatrixRow] = []
    for i in keep_rows:
        summary = result.by_category[i]
        cells = []
        for j in keep_cols:
            count = result.counts[i][j]
            cells.append(
                RelationMatrixCell(
                    count=count,
                    share=None if summary.classified == 0 else count / summary.classified,
                    dominant=count > 0 and j == summary.dominant,
                    exception=count > 0 and j != summary.dominant,
                )
            )
        dom = summary.dominant
        rows.append(
            RelationMatrixRow(
                id=categories[i].id,
                label=categories[i].label,
                kind=categories[i].kind,
                type=categories[i].type,
                classified=summary.classified,
                rows=summary.rows,
                coverage=summary.coverage,
                dominant_class_id=None if dom is None else classes[dom].id,
                dominant_label=None if dom is None else classes[dom].label,
                purity=summary.purity,
                exceptions=summary.exceptions,
                cells=cells,
            )
        )

    exceptions = RelationExceptionsSummary(
        count=result.exceptions.count,
        cells=result.exceptions.cells,
        complete=result.exceptions.complete,
        listed=[
            _exception_item(cell, categories, classes)
            for cell in result.exceptions.listed
        ],
    )
    rules = [
        RelationRuleSummary(
            category_label=categories[rule.category].label,
            class_label=classes[rule.column].label,
            support=rule.support,
            confidence=rule.confidence,
            exceptions=rule.exceptions,
        )
        for rule in result.rules
    ]
    provided_rules = [
        RelationProvidedRuleSummary(
            status=rule.status,
            category_label=rule.category_label,
            class_label=rule.class_label,
            support=rule.support,
            confidence=rule.confidence,
            exceptions=rule.exceptions,
            counter_examples=[
                _exception_item(cell, categories, classes)
                for cell in rule.counter_examples
            ],
        )
        for rule in (result.provided_rules or [])
    ]
    return (
        axis_classes,
        other_class,
        column_totals,
        rows,
        exceptions,
        rules,
        provided_rules,
    )


@dataclass
class _DraftTable:
    """Mutable working record for graph deductions before frozen serialization."""

    id: str
    category_id: str
    column_id: str
    result: CrosstabResult
    relation_kind: RelationKind
    strength_code: CategoricalStrengthCode | None
    low_signal: bool
    baseline: float | None
    purity_forward: float | None
    purity_reverse: float | None
    lift: float | None
    low_lift: bool
    unstable_no_rule: bool
    undefined_score: bool
    redundant_feature_of: str | None = None
    mirror_of: str | None = None
    equivalent_via: str | None = None
    transitive_via: list[str] | None = None


def _draft_table(item: AnalysisResult, result: CrosstabResult) -> _DraftTable:
    counted = result.counted
    baseline = result.purity.baseline if counted > 0 else None
    purity_forward = result.purity.forward.value if counted > 0 else None
    purity_reverse = result.purity.reverse.value if counted > 0 else None
    if purity_forward is not None and baseline is not None:
        raw_lift = purity_forward - baseline
        # Guard only against IEEE-754 negative rounding noise when forward == baseline.
        lift: float | None = 0.0 if -1e-12 < raw_lift < 0.0 else raw_lift
    else:
        lift = None
    corrected = result.association.corrected
    low_lift = lift is not None and lift < LOW_LIFT_THRESHOLD
    unstable_no_rule = result.association.stable is False and len(result.rules) == 0
    undefined_score = corrected is None
    low_signal = low_lift or unstable_no_rule or undefined_score
    kind = _classify_relation(result, purity_forward, low_signal)
    return _DraftTable(
        id=item.id,
        category_id=item.field,
        column_id=item.partner or "",
        result=result,
        relation_kind=kind,
        strength_code=_categorical_strength(corrected, result.association.stable),
        low_signal=low_signal,
        baseline=baseline,
        purity_forward=purity_forward,
        purity_reverse=purity_reverse,
        lift=lift,
        low_lift=low_lift,
        unstable_no_rule=unstable_no_rule,
        undefined_score=undefined_score,
    )


def _column_position(columns_by_id: dict[str, ColumnProfile], col_id: str) -> int:
    col = columns_by_id.get(col_id)
    return col.position if col is not None else 0


def _build_equivalence_classes(
    leading: list[_DraftTable],
    dataset: DatasetProfile,
    columns_by_id: dict[str, ColumnProfile],
) -> tuple[list[EquivalenceClass], dict[str, EquivalenceClass], dict[str, str]]:
    """Build connected components of 1-1 bijections and pick canonical columns."""
    equiv_edges = [d for d in leading if d.relation_kind == "equivalence"]
    if not equiv_edges:
        return [], {}, {}

    adj: dict[str, set[str]] = defaultdict(set)
    for edge in equiv_edges:
        adj[edge.category_id].add(edge.column_id)
        adj[edge.column_id].add(edge.category_id)

    visited: set[str] = set()
    components: list[list[str]] = []
    for start in sorted(adj):
        if start in visited:
            continue
        stack = [start]
        comp: list[str] = []
        visited.add(start)
        while stack:
            node = stack.pop()
            comp.append(node)
            for neighbor in sorted(adj[node]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        if len(comp) >= 2:
            components.append(comp)

    def _member_sort_key(col_id: str) -> tuple[int, int, str]:
        col = columns_by_id.get(col_id)
        missing = col.missing_count if col is not None else dataset.summary.row_count
        present = dataset.summary.row_count - missing
        pos = col.position if col is not None else 0
        return (-present, pos, col_id)

    raw_classes: list[tuple[tuple[int, str], EquivalenceClass]] = []
    for comp in components:
        members = sorted(comp, key=_member_sort_key)
        canonical = members[0]
        member_set = set(members)
        rel_edges = sorted(
            (
                edge
                for edge in equiv_edges
                if edge.category_id in member_set and edge.column_id in member_set
            ),
            key=lambda e: (
                e.category_id != canonical and e.column_id != canonical,
                _column_position(columns_by_id, e.category_id),
                _column_position(columns_by_id, e.column_id),
                e.id,
            ),
        )
        cardinality = max(
            edge.result.association.effective_categories for edge in rel_edges
        )
        eq = EquivalenceClass(
            id="",
            canonical_column_id=canonical,
            member_column_ids=members,
            cardinality=cardinality,
            relation_ids=[edge.id for edge in rel_edges],
        )
        raw_classes.append(((_column_position(columns_by_id, canonical), canonical), eq))

    raw_classes.sort(key=lambda entry: entry[0])
    classes: list[EquivalenceClass] = []
    class_by_col: dict[str, EquivalenceClass] = {}
    first_canonical_edge: dict[str, str] = {}
    for index, (_, eq) in enumerate(raw_classes, start=1):
        numbered = eq.model_copy(update={"id": f"eq:{index:02d}"})
        classes.append(numbered)
        for member in numbered.member_column_ids:
            class_by_col[member] = numbered
        if numbered.relation_ids:
            first_canonical_edge[numbered.id] = numbered.relation_ids[0]
    return classes, class_by_col, first_canonical_edge


def _deduce_graph(
    drafts: list[_DraftTable],
    dataset: DatasetProfile,
    columns_by_id: dict[str, ColumnProfile],
) -> list[EquivalenceClass]:
    """Apply leading-feature, mirror, equivalence-member, and transitivity rules."""
    # 1. Leading feature per ordered pair (category_id, column_id).
    by_pair: dict[tuple[str, str], list[_DraftTable]] = defaultdict(list)
    for draft in drafts:
        by_pair[(draft.category_id, draft.column_id)].append(draft)

    leading_by_pair: dict[tuple[str, str], _DraftTable] = {}
    for pair, items in by_pair.items():
        items.sort(
            key=lambda d: (
                d.result.association.corrected is None,
                -(
                    d.result.association.corrected
                    if d.result.association.corrected is not None
                    else -1.0
                ),
                FEATURES.index(d.result.feature.kind),
                d.id,
            )
        )
        leader = items[0]
        leading_by_pair[pair] = leader
        for extra in items[1:]:
            extra.redundant_feature_of = leader.id

    leading = list(leading_by_pair.values())

    # 2. Equivalence classes on 1-1 bijections.
    eq_classes, class_by_col, first_canonical_edge = _build_equivalence_classes(
        leading, dataset, columns_by_id
    )

    # 3. Mirror pairing among leading relations.
    def _mirror_score(d: _DraftTable) -> tuple[object, ...]:
        eq_cls = class_by_col.get(d.category_id)
        is_canon_eq = (
            d.relation_kind == "equivalence"
            and eq_cls is not None
            and d.category_id == eq_cls.canonical_column_id
        )
        corrected = d.result.association.corrected
        return (
            not d.low_signal,
            is_canon_eq,
            corrected if corrected is not None else -1.0,
            d.lift if d.lift is not None else -1.0,
            d.purity_forward if d.purity_forward is not None else -1.0,
            d.result.counted,
            -_column_position(columns_by_id, d.category_id),
            -_column_position(columns_by_id, d.column_id),
        )

    for (cat_id, col_id), forward in leading_by_pair.items():
        if cat_id >= col_id:
            continue
        reverse = leading_by_pair.get((col_id, cat_id))
        if reverse is None:
            continue
        if _mirror_score(forward) >= _mirror_score(reverse):
            reverse.mirror_of = forward.id
        else:
            forward.mirror_of = reverse.id

    # 4. Equivalent-member redundancy for non-mirror leading relations.
    for d in leading:
        if d.mirror_of is not None:
            continue
        cat_cls = class_by_col.get(d.category_id)
        col_cls = class_by_col.get(d.column_id)
        if cat_cls is not None and col_cls is not None and cat_cls.id == col_cls.id:
            canonical = cat_cls.canonical_column_id
            if d.category_id != canonical and d.column_id != canonical:
                # Internal chord between two non-canonical members.
                candidate = None
                for a, b in (
                    (canonical, d.category_id),
                    (d.category_id, canonical),
                    (canonical, d.column_id),
                    (d.column_id, canonical),
                ):
                    edge = leading_by_pair.get((a, b))
                    if edge is not None and edge.mirror_of is None:
                        candidate = edge.id
                        break
                d.equivalent_via = candidate or first_canonical_edge.get(cat_cls.id)
        else:
            if cat_cls is not None and d.category_id != cat_cls.canonical_column_id:
                canonical = cat_cls.canonical_column_id
                canon_rel = leading_by_pair.get((canonical, d.column_id))
                if (
                    canon_rel is not None
                    and canon_rel.mirror_of is None
                    and canon_rel.result.feature.kind in (d.result.feature.kind, "value")
                    and (canon_rel.lift or 0.0)
                    >= (d.lift or 0.0) - EQUIVALENCE_LIFT_EPSILON
                ):
                    d.equivalent_via = canon_rel.id
            if (
                d.equivalent_via is None
                and col_cls is not None
                and d.column_id != col_cls.canonical_column_id
                and d.result.feature.kind == "value"
            ):
                canonical = col_cls.canonical_column_id
                canon_rel = leading_by_pair.get((d.category_id, canonical))
                if (
                    canon_rel is not None
                    and canon_rel.mirror_of is None
                    and canon_rel.result.feature.kind == "value"
                    and (canon_rel.lift or 0.0)
                    >= (d.lift or 0.0) - EQUIVALENCE_LIFT_EPSILON
                ):
                    d.equivalent_via = canon_rel.id

    # 5. Direct transitivity reduction (A -> B -> C).
    all_columns = {d.category_id for d in leading} | {d.column_id for d in leading}
    for d in leading:
        if d.mirror_of is not None:
            continue
        a_col = d.category_id
        c_col = d.column_id
        best_key: tuple[float, float, int] | None = None
        best_path: list[str] | None = None
        for b_col in all_columns:
            if b_col in (a_col, c_col):
                continue
            ab = leading_by_pair.get((a_col, b_col))
            ba = leading_by_pair.get((b_col, a_col))
            if ab is not None and (
                ab.relation_kind == "equivalence"
                or (
                    ab.relation_kind == "functional_dependency"
                    and ab.mirror_of is None
                )
            ):
                ab_id = ab.id
            elif ba is not None and ba.relation_kind == "equivalence":
                ab_id = ba.id
            else:
                continue

            bc = leading_by_pair.get((b_col, c_col))
            if (
                bc is None
                or bc.low_signal
                or bc.mirror_of is not None
                or bc.equivalent_via is not None
            ):
                continue
            if bc.result.feature.kind != d.result.feature.kind:
                continue
            if (d.lift or 0.0) > (bc.lift or 0.0) + TRANSITIVITY_LIFT_EPSILON:
                continue
            if (d.purity_forward or 0.0) > (
                bc.purity_forward or 0.0
            ) + TRANSITIVITY_LIFT_EPSILON:
                continue

            bc_corr = bc.result.association.corrected
            score_key = (
                bc.lift if bc.lift is not None else -1.0,
                bc_corr if bc_corr is not None else -1.0,
                -_column_position(columns_by_id, b_col),
            )
            if best_key is None or score_key > best_key:
                best_key = score_key
                best_path = [ab_id, bc.id]
        if best_path is not None:
            d.transitive_via = best_path

    return eq_classes


def _tier_reasons(d: _DraftTable) -> list[TierReason]:
    reasons: list[TierReason] = []
    if d.redundant_feature_of is not None:
        reasons.append("redundant_feature")
    if d.mirror_of is not None:
        reasons.append("redundant_mirror")
    if d.equivalent_via is not None:
        reasons.append("equivalent_member")
    if d.transitive_via:
        reasons.append("transitive_relation")
    if d.low_lift:
        reasons.append("low_lift")
    if d.unstable_no_rule:
        reasons.append("unstable_no_rule")
    if d.undefined_score:
        reasons.append("undefined_score")
    return reasons


def _finalize_categorical(
    drafts: list[_DraftTable],
    columns_by_id: dict[str, ColumnProfile],
) -> list[CategoricalRelation]:
    relations: list[CategoricalRelation] = []
    for d in drafts:
        reasons = _tier_reasons(d)
        tier: RelationTier = "secondary" if reasons else "primary"
        res = d.result
        (
            classes,
            other_class,
            column_totals,
            rows,
            exceptions,
            rules,
            provided_rules,
        ) = _build_matrix(res)
        relations.append(
            CategoricalRelation(
                id=d.id,
                category_id=d.category_id,
                column_id=d.column_id,
                feature=res.feature.kind,
                prefix_length=res.feature.prefix_length,
                source=res.source,
                relation_kind=d.relation_kind,
                tier=tier,
                tier_reasons=reasons,
                strength_code=d.strength_code,
                low_signal=d.low_signal,
                mirror_of=d.mirror_of,
                equivalent_via=d.equivalent_via,
                transitive_via=list(d.transitive_via or []),
                redundant_feature_of=d.redundant_feature_of,
                rows_examined=res.rows,
                counted=res.counted,
                excluded=res.excluded,
                baseline=d.baseline,
                purity_forward=d.purity_forward,
                purity_reverse=d.purity_reverse,
                lift=d.lift,
                cramers_v=res.association.cramers_v,
                corrected_cramers_v=res.association.corrected,
                stable=res.association.stable,
                low_share=res.association.low_share,
                association_reason=res.association.reason,
                classes=classes,
                other_class=other_class,
                column_totals=column_totals,
                rows=rows,
                exceptions=exceptions,
                rules=rules,
                provided_rules=provided_rules,
            )
        )

    def _sort_key(rel: CategoricalRelation) -> tuple[object, ...]:
        is_secondary = rel.tier != "primary"
        if not is_secondary:
            kind_rank = (
                0
                if rel.relation_kind in ("equivalence", "functional_dependency")
                else 1
            )
        else:
            kind_rank = 1 if rel.low_signal else 0
        return (
            is_secondary,
            kind_rank,
            -(
                rel.corrected_cramers_v
                if rel.corrected_cramers_v is not None
                else -1.0
            ),
            -(rel.lift if rel.lift is not None else -1.0),
            -rel.counted,
            _column_position(columns_by_id, rel.category_id),
            _column_position(columns_by_id, rel.column_id),
            FEATURES.index(rel.feature),
            rel.id,
        )

    relations.sort(key=_sort_key)
    return relations


def _build_correlations(
    items: list[AnalysisResult],
    withheld_ids: set[str],
) -> tuple[list[NumericCorrelation], int]:
    correlations: list[NumericCorrelation] = []
    withheld_count = 0
    for item in items:
        if (
            item.analyzer != "pearson_correlation"
            or item.partner is None
            or item.status != "complete"
            or not isinstance(item.result, PearsonResult)
        ):
            continue
        if item.field in withheld_ids or item.partner in withheld_ids:
            withheld_count += 1
            continue
        res = item.result
        coeff = res.coefficient
        rank_coeff = res.rank.coefficient if res.rank is not None else None
        low_signal = (not res.defined) or (
            abs(coeff if coeff is not None else 0.0) < 0.10
            and abs(rank_coeff if rank_coeff is not None else 0.0) < 0.10
        )
        tier: RelationTier = "primary" if (res.defined and not low_signal) else "secondary"
        correlations.append(
            NumericCorrelation(
                id=item.id,
                field_id=item.field,
                partner_id=item.partner,
                source=res.source,
                defined=res.defined,
                coefficient=coeff,
                r_squared=res.r_squared,
                slope=res.slope,
                intercept=res.intercept,
                rank=res.rank,
                pairs=res.pairs,
                rows=res.rows,
                excluded=res.excluded,
                reason=res.reason,
                strength_code=None if coeff is None else _correlation_strength(coeff),
                low_signal=low_signal,
                tier=tier,
            )
        )

    def _corr_sort_key(corr: NumericCorrelation) -> tuple[object, ...]:
        rank_coeff = corr.rank.coefficient if corr.rank is not None else None
        mag = max(
            abs(corr.coefficient if corr.coefficient is not None else 0.0),
            abs(rank_coeff if rank_coeff is not None else 0.0),
        )
        return (
            corr.tier != "primary",
            -mag,
            corr.field_id,
            corr.partner_id,
            corr.id,
        )

    correlations.sort(key=_corr_sort_key)
    return correlations, withheld_count


def _build_exploration(plan: AnalysisPlan, dataset_id: str) -> ExplorationSummary | None:
    if plan.relations is None:
        return None
    tables = [
        ExploredTableSummary(
            scope=block.scope,
            rows=block.rows,
            possible=block.possible,
            evaluated=block.evaluated,
            listed=block.listed,
            undefined=block.undefined,
            undefined_reasons=dict(block.undefined_reasons),
        )
        for block in plan.relations.tables
        if block.dataset == dataset_id and not block.unavailable
    ]
    pairs = [
        ExploredPairSummary(
            scope=block.scope,
            rows=block.rows,
            possible=block.possible,
            evaluated=block.evaluated,
            listed=block.listed,
            undefined=block.undefined,
            undefined_reasons=dict(block.undefined_reasons),
        )
        for block in plan.relations.datasets
        if block.dataset == dataset_id and not block.unavailable
    ]
    if not tables and not pairs:
        return None
    return ExplorationSummary(tables=tables, pairs=pairs)


def dataset_relations(
    dataset: DatasetProfile,
    analyses: AnalysesBlock | None,
) -> DatasetRelations:
    """Compute deterministic ``DatasetRelations`` for ``dataset`` from ``analyses``.

    Never reads files, emits natural-language sentences, or exposes columns whose
    ``exposure`` is ``mask`` or ``hide``.
    """
    columns_by_id = {column.id: column for column in dataset.columns}
    withheld_ids = {
        column.id
        for column in dataset.columns
        if column.exposure in ("mask", "hide")
    }
    if analyses is None or analyses.deep is None:
        return DatasetRelations(
            status="unavailable",
            available=False,
            summary=RelationsSummary(
                equivalence_class_count=0,
                categorical_count=0,
                primary_count=0,
                secondary_count=0,
                correlation_count=0,
                primary_correlation_count=0,
                withheld_count=0,
            ),
        )

    items = [item for item in analyses.deep.analyses if item.dataset == dataset.id]
    drafts: list[_DraftTable] = []
    withheld_count = 0
    for item in items:
        if (
            item.analyzer != "category_crosstab"
            or item.partner is None
            or item.status != "complete"
            or not isinstance(item.result, CrosstabResult)
        ):
            continue
        if item.field in withheld_ids or item.partner in withheld_ids:
            withheld_count += 1
            continue
        drafts.append(_draft_table(item, item.result))

    eq_classes = _deduce_graph(drafts, dataset, columns_by_id)
    categorical = _finalize_categorical(drafts, columns_by_id)
    correlations, corr_withheld = _build_correlations(items, withheld_ids)
    withheld_count += corr_withheld
    exploration = _build_exploration(analyses.deep.plan, dataset.id)

    primary_count = sum(1 for item in categorical if item.tier == "primary")
    secondary_count = len(categorical) - primary_count
    primary_corr_count = sum(1 for item in correlations if item.tier == "primary")
    available = bool(categorical or correlations)
    if available:
        status: RelationsStatus = "complete"
    elif analyses.outcome in ("disabled", "unavailable", "failed"):
        status = "unavailable"
    else:
        status = "empty"

    return DatasetRelations(
        status=status,
        available=available,
        summary=RelationsSummary(
            equivalence_class_count=len(eq_classes),
            categorical_count=len(categorical),
            primary_count=primary_count,
            secondary_count=secondary_count,
            correlation_count=len(correlations),
            primary_correlation_count=primary_corr_count,
            withheld_count=withheld_count,
        ),
        equivalence_classes=eq_classes,
        categorical=categorical,
        correlations=correlations,
        exploration=exploration,
    )
