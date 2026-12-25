# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Passive presentation adapter for ``DatasetRelations`` (HTML-06, contract relationships.md).

Reads pre-computed ``DatasetRelations`` from the Report JSON and translates its
closed codes and column IDs into display labels via ``report_labels`` without
performing any scoring, graph deduction, mirror matching, or re-sorting.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from tabalyst.i18n import gettext, ngettext, num, word
from tabalyst.models import ColumnProfile
from tabalyst.relations_models import (
    CategoricalRelation,
    CategoricalStrengthCode,
    CorrelationStrengthCode,
    DatasetRelations,
    ExplorationSummary,
    NumericCorrelation,
    RelationAxisClass,
    RelationExceptionsSummary,
    RelationFeature,
    RelationKind,
    RelationMatrixRow,
    RelationProvidedRuleSummary,
    RelationRuleSummary,
    RelationsStatus,
    RelationsSummary,
    RelationTier,
    TierReason,
)
from tabalyst.report_labels import (
    EXPLORATION_SCOPE_LABELS,
    FEATURE_WORDS,
    PEARSON_REASONS,
    PROVIDED_RULE_STATUS_LABELS,
    RELATION_KIND_LABELS,
    RELATION_STRENGTH_LABELS,
    RELATION_TIER_LABELS,
    TABLE_REASONS,
    TIER_REASON_LABELS,
)
from tabalyst.result_model import ResultModel
from tabalyst.scanner.secondpass.models import TableExclusions


class EquivalenceMemberView(ResultModel):
    """Display ID and name for one column in an equivalence class."""

    column_id: str
    name: str


class EquivalenceClassView(ResultModel):
    """Passive display projection of one 1-1 equivalence class."""

    id: str
    canonical_column_id: str
    canonical_name: str
    members: list[EquivalenceMemberView]
    cardinality: int


class CategoricalRelationView(ResultModel):
    """Passive display projection of one pre-computed categorical relation."""

    id: str
    category_id: str
    category_name: str
    column_id: str
    column_name: str
    feature: RelationFeature
    prefix_length: int | None = None
    feature_label: str
    relation_kind: RelationKind
    relation_kind_label: str
    tier: RelationTier
    tier_label: str
    tier_reasons: list[TierReason]
    tier_reason_labels: list[str]
    strength_code: CategoricalStrengthCode | None = None
    strength_label: str | None = None
    low_signal: bool
    anchor: str = ""
    reference_note: str | None = None
    reference_anchor: str | None = None
    rows_examined: int
    counted: int
    left_out: str
    baseline: float | None = None
    purity_forward: float | None = None
    purity_reverse: float | None = None
    lift: float | None = None
    corrected_cramers_v: float | None = None
    stable: bool | None = None
    low_share: float | None = None
    association_note: str | None = None
    classes: list[RelationAxisClass]
    other_class: bool
    column_totals: list[int]
    rows: list[RelationMatrixRow]
    exceptions: RelationExceptionsSummary
    rules: list[RelationRuleSummary]
    provided_rules: list[tuple[RelationProvidedRuleSummary, str]]


class NumericCorrelationView(ResultModel):
    """Passive display projection of one pre-computed numeric correlation."""

    id: str
    field_id: str
    field_name: str
    partner_id: str
    partner_name: str
    defined: bool
    coefficient: float | None = None
    r_squared: float | None = None
    slope: float | None = None
    intercept: float | None = None
    rank_coefficient: float | None = None
    rank_lower: float | None = None
    rank_upper: float | None = None
    strength_code: CorrelationStrengthCode | None = None
    strength_label: str | None = None
    tier: RelationTier
    tier_label: str
    pairs: int
    rows: int
    note: str


class RelationsPresentation(ResultModel):
    """Passive HTML view built solely from ``DatasetProfile.relations``."""

    available: bool = False
    status: RelationsStatus = "unavailable"
    summary: RelationsSummary | None = None
    total_count: int = 0
    primary_total_count: int = 0
    secondary_total_count: int = 0
    equivalences: list[EquivalenceClassView] = Field(default_factory=list)
    primary_categorical: list[CategoricalRelationView] = Field(default_factory=list)
    secondary_categorical: list[CategoricalRelationView] = Field(default_factory=list)
    correlations: list[NumericCorrelationView] = Field(default_factory=list)
    exploration_notes: list[str] = Field(default_factory=list)


def feature_label(feature: RelationFeature, prefix_length: int | None) -> str:
    """Human-readable label for a crosstab feature code."""
    name = word(FEATURE_WORDS, feature)
    if feature == "prefix" and prefix_length:
        return gettext("{feature} ({length} chars)").format(
            feature=name, length=prefix_length
        )
    return name


def _left_out_text(
    excluded: TableExclusions, category_name: str, column_name: str
) -> str:
    parts: list[str] = []
    if excluded.feature_missing:
        parts.append(
            gettext("{count} missing {column}").format(
                count=num(excluded.feature_missing), column=column_name
            )
        )
    if excluded.category_missing:
        parts.append(
            gettext("{count} missing {column}").format(
                count=num(excluded.category_missing), column=category_name
            )
        )
    if excluded.both_missing:
        parts.append(gettext("{count} missing both").format(count=num(excluded.both_missing)))
    if excluded.unclassified:
        parts.append(gettext("{count} unclassified").format(count=num(excluded.unclassified)))
    return "; ".join(parts)


def _association_note(item: CategoricalRelation) -> str | None:
    if item.corrected_cramers_v is None:
        reason = item.association_reason or "undefined"
        return gettext("No score: {reason}.").format(reason=word(TABLE_REASONS, reason))
    if item.stable is False:
        return gettext(
            "Expected counts are below 5 in {share} of cells: the score is unstable."
        ).format(share=num(item.low_share or 0, ".0%"))
    return None


def _pair_label(rel: CategoricalRelation, names: dict[str, str]) -> str:
    cat = names.get(rel.category_id, rel.category_id)
    col = names.get(rel.column_id, rel.column_id)
    return f"{cat} → {col}"


def _reference_note(
    item: CategoricalRelation,
    by_id: dict[str, CategoricalRelation],
    names: dict[str, str],
) -> str | None:
    if item.mirror_of and item.mirror_of in by_id:
        return gettext("Mirror of {pair}").format(
            pair=_pair_label(by_id[item.mirror_of], names)
        )
    if item.equivalent_via and item.equivalent_via in by_id:
        return gettext("Equivalent via {pair}").format(
            pair=_pair_label(by_id[item.equivalent_via], names)
        )
    if item.transitive_via:
        hops = [names.get(by_id[hid].category_id, hid) for hid in item.transitive_via if hid in by_id]
        last_id = item.transitive_via[-1]
        if last_id in by_id:
            last = by_id[last_id]
            chain = " → ".join([*hops, names.get(last.column_id, last.column_id)])
            return gettext("Transitive: {chain}").format(chain=chain)
    if item.redundant_feature_of and item.redundant_feature_of in by_id:
        leader = by_id[item.redundant_feature_of]
        return gettext("Shadowed by {feature}").format(
            feature=feature_label(leader.feature, leader.prefix_length)
        )
    return None


def _reference_anchor(
    item: CategoricalRelation,
    anchors_by_id: dict[str, str],
) -> str | None:
    if item.mirror_of and item.mirror_of in anchors_by_id:
        return anchors_by_id[item.mirror_of]
    if item.equivalent_via and item.equivalent_via in anchors_by_id:
        return anchors_by_id[item.equivalent_via]
    for hid in item.transitive_via:
        if hid in anchors_by_id:
            return anchors_by_id[hid]
    if item.redundant_feature_of and item.redundant_feature_of in anchors_by_id:
        return anchors_by_id[item.redundant_feature_of]
    return None


def _categorical_view(
    item: CategoricalRelation,
    names: dict[str, str],
    by_id: dict[str, CategoricalRelation],
    anchors_by_id: dict[str, str],
) -> CategoricalRelationView:
    cat_name = names.get(item.category_id, item.category_id)
    col_name = names.get(item.column_id, item.column_id)
    return CategoricalRelationView(
        id=item.id,
        category_id=item.category_id,
        category_name=cat_name,
        column_id=item.column_id,
        column_name=col_name,
        feature=item.feature,
        prefix_length=item.prefix_length,
        feature_label=feature_label(item.feature, item.prefix_length),
        relation_kind=item.relation_kind,
        relation_kind_label=gettext(RELATION_KIND_LABELS[item.relation_kind]),
        tier=item.tier,
        tier_label=gettext(RELATION_TIER_LABELS[item.tier]),
        tier_reasons=list(item.tier_reasons),
        tier_reason_labels=[gettext(TIER_REASON_LABELS[r]) for r in item.tier_reasons],
        strength_code=item.strength_code,
        strength_label=(
            gettext(RELATION_STRENGTH_LABELS[item.strength_code])
            if item.strength_code is not None
            else None
        ),
        low_signal=item.low_signal,
        anchor=anchors_by_id.get(item.id, ""),
        reference_note=_reference_note(item, by_id, names),
        reference_anchor=_reference_anchor(item, anchors_by_id),
        rows_examined=item.rows_examined,
        counted=item.counted,
        left_out=_left_out_text(item.excluded, cat_name, col_name),
        baseline=item.baseline,
        purity_forward=item.purity_forward,
        purity_reverse=item.purity_reverse,
        lift=item.lift,
        corrected_cramers_v=item.corrected_cramers_v,
        stable=item.stable,
        low_share=item.low_share,
        association_note=_association_note(item),
        classes=item.classes,
        other_class=item.other_class,
        column_totals=item.column_totals,
        rows=item.rows,
        exceptions=item.exceptions,
        rules=item.rules,
        provided_rules=[
            (rule, gettext(PROVIDED_RULE_STATUS_LABELS[rule.status]))
            for rule in item.provided_rules
        ],
    )


def _correlation_view(
    item: NumericCorrelation, names: dict[str, str]
) -> NumericCorrelationView:
    left_out = (
        item.excluded.first_missing
        + item.excluded.second_missing
        + item.excluded.both_missing
    )
    if not item.defined or item.coefficient is None:
        reason = item.reason or "undefined"
        note = gettext("No coefficient: {reason}.").format(
            reason=word(PEARSON_REASONS, reason)
        )
    elif left_out:
        note = gettext("{left_out} of {rows} rows lack a number in one column.").format(
            left_out=num(left_out), rows=num(item.rows)
        )
    else:
        note = gettext("All rows paired.")
    return NumericCorrelationView(
        id=item.id,
        field_id=item.field_id,
        field_name=names.get(item.field_id, item.field_id),
        partner_id=item.partner_id,
        partner_name=names.get(item.partner_id, item.partner_id),
        defined=item.defined,
        coefficient=item.coefficient,
        r_squared=item.r_squared,
        slope=item.slope,
        intercept=item.intercept,
        rank_coefficient=(
            item.rank.coefficient if item.rank is not None and item.rank.defined else None
        ),
        rank_lower=item.rank.lower if item.rank is not None and item.rank.defined else None,
        rank_upper=item.rank.upper if item.rank is not None and item.rank.defined else None,
        strength_code=item.strength_code,
        strength_label=(
            gettext(RELATION_STRENGTH_LABELS[item.strength_code])
            if item.strength_code is not None
            else None
        ),
        tier=item.tier,
        tier_label=gettext(RELATION_TIER_LABELS[item.tier]),
        pairs=item.pairs,
        rows=item.rows,
        note=note,
    )


def _exploration_notes(exploration: ExplorationSummary | None) -> list[str]:
    if exploration is None:
        return []
    notes: list[str] = []
    for block in exploration.tables:
        where = word(EXPLORATION_SCOPE_LABELS, block.scope or "", gettext("the explored rows"))
        note = ngettext(
            "{count} table of a category against a feature was explored on {where} "
            "({rows} rows): {listed} listed",
            "{count} tables of a category against a feature were explored on {where} "
            "({rows} rows): {listed} listed",
            block.possible,
        ).format(
            count=num(block.possible),
            where=where,
            rows=num(block.rows),
            listed=num(block.listed),
        )
        if block.undefined:
            reasons = ", ".join(
                f"{num(count)} {word(TABLE_REASONS, reason)}"
                for reason, count in block.undefined_reasons.items()
            )
            if reasons:
                note = gettext("{note}, {reasons}").format(note=note, reasons=reasons)
        notes.append(
            gettext("{note}. A relation not found in a sample may still exist in the file.").format(
                note=note
            )
        )
    for pair in exploration.pairs:
        if not pair.possible:
            continue
        where = word(EXPLORATION_SCOPE_LABELS, pair.scope or "", gettext("the explored rows"))
        notes.append(
            ngettext(
                "{count} pair of numeric columns was explored on {where} "
                "({rows} rows): {listed} listed.",
                "{count} pairs of numeric columns were explored on {where} "
                "({rows} rows): {listed} listed.",
                pair.possible,
            ).format(
                count=num(pair.possible),
                where=where,
                rows=num(pair.rows),
                listed=num(pair.listed),
            )
        )
    return notes


def relations_presentation(
    relations: DatasetRelations | None,
    columns: Sequence[ColumnProfile],
    *,
    anchor_prefix: str = "",
) -> RelationsPresentation:
    """Build passive HTML presentation objects directly from ``relations``.

    If ``relations`` is ``None`` or unavailable, returns an empty unavailable
    presentation without reading ``analyses`` or recomputing anything.
    """
    if relations is None or not relations.available:
        return RelationsPresentation(
            available=False,
            status=relations.status if relations is not None else "unavailable",
        )

    names = {
        column.id: (column.name or column.path or column.id)
        for column in columns
    }
    by_id = {item.id: item for item in relations.categorical}
    anchors_by_id = {
        item.id: f"{anchor_prefix}rel-{idx}"
        for idx, item in enumerate(relations.categorical, start=1)
    }

    equivalences = [
        EquivalenceClassView(
            id=eq.id,
            canonical_column_id=eq.canonical_column_id,
            canonical_name=names.get(eq.canonical_column_id, eq.canonical_column_id),
            members=[
                EquivalenceMemberView(
                    column_id=col_id,
                    name=names.get(col_id, col_id),
                )
                for col_id in eq.member_column_ids
            ],
            cardinality=eq.cardinality,
        )
        for eq in relations.equivalence_classes
    ]

    primary_categorical: list[CategoricalRelationView] = []
    secondary_categorical: list[CategoricalRelationView] = []
    for item in relations.categorical:
        view = _categorical_view(item, names, by_id, anchors_by_id)
        if item.tier == "primary":
            primary_categorical.append(view)
        else:
            secondary_categorical.append(view)

    correlations = [_correlation_view(item, names) for item in relations.correlations]
    summary = relations.summary
    primary_total = summary.primary_count + summary.primary_correlation_count
    total = summary.categorical_count + summary.correlation_count

    return RelationsPresentation(
        available=True,
        status=relations.status,
        summary=summary,
        total_count=total,
        primary_total_count=primary_total,
        secondary_total_count=total - primary_total,
        equivalences=equivalences,
        primary_categorical=primary_categorical,
        secondary_categorical=secondary_categorical,
        correlations=correlations,
        exploration_notes=_exploration_notes(relations.exploration),
    )
