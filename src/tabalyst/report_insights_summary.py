# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Pure deterministic salience scoring and summary for ``DatasetProfile.insights_summary``.

Computes normalized salience scores in ``[0.0, 1.0]``, global ranking,
``featured`` selection caps, and strict ``mask``/``hide`` exposure enforcement
with zero file I/O and zero natural-language prose (Report revision 9, contract
``docs/dev/report/insights-section.md``).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from tabalyst.insights_models import (
    DatasetInsightsSummary,
    InsightFamily,
    InsightFamilyCount,
    InsightsSummaryMetrics,
    InsightSummaryAccuracy,
    InsightSummaryItem,
    InsightSummaryMetricCode,
    InsightSummaryScope,
    InsightSummaryStatus,
)
from tabalyst.models import AnalysesBlock, DatasetProfile
from tabalyst.report_insights import (
    FAMILY_ORDER,
    is_valid_forms_result,
    missing_blocks,
)
from tabalyst.scanner.planner.facts import ROOT_FIELD
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    ArrayProfileResult,
    DuplicateResult,
    DuplicatesLimited,
    FingerprintResult,
    FormsResult,
    MeasureResult,
    MissingMatrixResult,
    MissingPatternsResult,
    PartsResult,
    PositionDriftResult,
    ResidualResult,
    ShapeResult,
    StatsResult,
    StructureResult,
    TextProfileResult,
)

MAX_FEATURED_CARDS = 5
MAX_FEATURED_PER_FAMILY = 2

_WITHHELD = frozenset({"mask", "hide"})
_FAMILY_INDEX: dict[str, int] = {
    family: index for index, family in enumerate(FAMILY_ORDER)
}


def clamp01(value: float) -> float:
    """Clamp ``value`` into ``[0.0, 1.0]`` and round to 6 decimal places."""
    return round(max(0.0, min(1.0, float(value))), 6)


@dataclass(frozen=True, slots=True)
class _ScoredInsight:
    """Intermediate scored record before final rank/featured assignment."""

    card_id: str
    analysis_id: str
    family: InsightFamily
    scope: InsightSummaryScope
    column_ids: list[str]
    analyzer: str
    salience: float
    metric_code: InsightSummaryMetricCode
    metric_value: float
    accuracy: InsightSummaryAccuracy
    count: int
    secondary_count: int | None
    withheld_exposure: bool
    min_column_position: int


def _score_missing(
    card_id: str,
    patterns_item: AnalysisResult | None,
    patterns: MissingPatternsResult | None,
    matrices: list[MissingMatrixResult],
) -> _ScoredInsight:
    if patterns is not None:
        records = patterns.records
        lacking = records - patterns.complete_records
        metric_value = clamp01(lacking / records) if records > 0 else 0.0
        salience = 1.0 if missing_blocks(patterns) else metric_value
        accuracy: InsightSummaryAccuracy = (
            "exact" if patterns.complete else "at_least"
        )
        analysis_id = (
            patterns_item.id if patterns_item is not None else "dataset:missing"
        )
        return _ScoredInsight(
            card_id=card_id,
            analysis_id=analysis_id,
            family="missing",
            scope="dataset",
            column_ids=[],
            analyzer="missing_patterns",
            salience=salience,
            metric_code="missing_record_share",
            metric_value=metric_value,
            accuracy=accuracy,
            count=records,
            secondary_count=lacking,
            withheld_exposure=False,
            min_column_position=0,
        )
    first = matrices[0]
    metric_value = clamp01(first.missing / first.records) if first.records > 0 else 0.0
    return _ScoredInsight(
        card_id=card_id,
        analysis_id="dataset:missing",
        family="missing",
        scope="dataset",
        column_ids=[],
        analyzer="missing_matrix",
        salience=metric_value,
        metric_code="missing_record_share",
        metric_value=metric_value,
        accuracy="exact",
        count=first.records,
        secondary_count=first.missing,
        withheld_exposure=False,
        min_column_position=0,
    )


def _score_analysis(
    base: str,
    item: AnalysisResult,
    fields: list[str],
    withheld_exposure: bool,
    min_position: int,
    exposure_of: dict[str, str | None],
) -> _ScoredInsight | None:
    result = item.result
    if isinstance(result, MeasureResult):
        problem_count = result.ambiguous + result.invalid + result.unparsed
        problem_share = problem_count / result.values if result.values > 0 else 0.0
        unit_div = (
            1.0 - result.markers.dominant_share
            if result.detector != "percentage"
            else 0.0
        )
        mixed_bonus = 0.35 if not result.homogeneous else 0.0
        salience = clamp01(mixed_bonus + 0.45 * problem_share + 0.20 * unit_div)
        return _ScoredInsight(
            card_id=f"{base}-measures",
            analysis_id=item.id,
            family="measures",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="unparsed_or_mixed_share",
            metric_value=clamp01(problem_share),
            accuracy="estimated" if result.storage == "grid" else "exact",
            count=result.values,
            secondary_count=problem_count,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, ShapeResult):
        f15 = result.tukey.fences[0] if len(result.tukey.fences) >= 1 else None
        f30 = result.tukey.fences[1] if len(result.tukey.fences) >= 2 else None
        mild_count = (f15.below.certain + f15.above.certain) if f15 is not None else 0
        mild_share = (
            mild_count / result.count if (result.count > 0 and f15 is not None) else 0.0
        )
        far_share = (
            (f30.below.certain + f30.above.certain) / result.count
            if (result.count > 0 and f30 is not None)
            else 0.0
        )
        skew_term = (
            min(abs(result.moments.skewness) / 5.0, 1.0)
            if result.moments.skewness is not None
            else 0.0
        )
        mixed_bonus = 0.05 if result.scale.mixed else 0.0
        salience = clamp01(
            0.50 * min(1.0, far_share * 10.0)
            + 0.30 * min(1.0, mild_share * 4.0)
            + 0.15 * skew_term
            + mixed_bonus
        )
        return _ScoredInsight(
            card_id=f"{base}-shape",
            analysis_id=item.id,
            family="shape",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="outlier_share",
            metric_value=clamp01(mild_share),
            accuracy="estimated" if result.storage == "grid" else "exact",
            count=result.count,
            secondary_count=mild_count,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, PartsResult):
        issue_count = result.invalid + result.ambiguous
        issue_share = issue_count / result.values if result.values > 0 else 0.0
        after_share = (
            result.after_as_of / result.values
            if (result.after_as_of is not None and result.values > 0)
            else 0.0
        )
        salience = clamp01(max(issue_share, 0.5 * after_share))
        return _ScoredInsight(
            card_id=f"{base}-parts",
            analysis_id=item.id,
            family="parts",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="invalid_or_ambiguous_share",
            metric_value=clamp01(issue_share),
            accuracy="exact",
            count=result.values,
            secondary_count=issue_count,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, ResidualResult):
        left_out = max((table.occurrences for table in result.tables), default=0)
        salience = clamp01(left_out / result.values) if result.values > 0 else 0.0
        return _ScoredInsight(
            card_id=f"{base}-residuals",
            analysis_id=item.id,
            family="residuals",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="residual_share",
            metric_value=salience,
            accuracy="exact" if result.accuracy == "exact" else "at_least",
            count=result.values,
            secondary_count=left_out,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, DuplicateResult):
        salience = (
            clamp01(result.redundant / result.values)
            if (not result.unique and result.values > 0)
            else 0.0
        )
        return _ScoredInsight(
            card_id=f"{base}-duplicates",
            analysis_id=item.id,
            family="duplicates",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="redundant_share",
            metric_value=salience,
            accuracy="exact",
            count=result.values,
            secondary_count=result.redundant,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, DuplicatesLimited):
        salience = (
            clamp01(result.repeated / result.values_read)
            if result.values_read > 0
            else 0.0
        )
        return _ScoredInsight(
            card_id=f"{base}-duplicates",
            analysis_id=item.id,
            family="duplicates",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="redundant_share",
            metric_value=salience,
            accuracy="at_least",
            count=result.values_read,
            secondary_count=result.repeated,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, StatsResult):
        assoc = result.association
        if assoc.epsilon_squared is not None:
            metric_code: InsightSummaryMetricCode = "epsilon_squared"
            raw: float | None = assoc.epsilon_squared
        elif assoc.eta_squared is not None:
            metric_code = "eta_squared"
            raw = assoc.eta_squared
        else:
            metric_code = "undefined"
            raw = None
        salience = clamp01(raw) if raw is not None else 0.0
        has_estimated_median = any(
            group.median is not None and group.median.accuracy != "exact"
            for group in result.groups
        )
        return _ScoredInsight(
            card_id=f"{base}-categories",
            analysis_id=item.id,
            family="categories",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code=metric_code,
            metric_value=salience,
            accuracy="estimated" if has_estimated_median else "exact",
            count=result.counted,
            secondary_count=assoc.groups,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, PositionDriftResult):
        miss_assoc = result.missing_association
        miss_v = (
            miss_assoc.corrected
            if (
                result.missing > 0
                and miss_assoc.corrected is not None
                and miss_assoc.stable is not False
            )
            else 0.0
        )
        val_v = 0.0
        if result.followed is not None:
            val_assoc = result.followed.association
            if val_assoc.corrected is not None and val_assoc.stable is not False:
                val_v = val_assoc.corrected
        salience = clamp01(max(miss_v, val_v))
        return _ScoredInsight(
            card_id=f"{base}-drift",
            analysis_id=item.id,
            family="drift",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="cramers_v",
            metric_value=salience,
            accuracy="exact",
            count=result.records,
            secondary_count=result.missing,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, ArrayProfileResult):
        if result.arrays > 0:
            empty_share = result.empty / result.arrays
            spread = min(
                1.0,
                (result.max_length - result.min_length)
                / max(float(result.mean_length), 1.0)
                / 4.0,
            )
            salience = clamp01(max(empty_share, spread))
        else:
            salience = 0.0
        return _ScoredInsight(
            card_id=f"{base}-arrays",
            analysis_id=item.id,
            family="structure",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="array_variation",
            metric_value=salience,
            accuracy="exact",
            count=result.arrays,
            secondary_count=result.empty,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, StructureResult):
        is_root = item.field == ROOT_FIELD
        top = result.listed[0].count if result.listed else 0
        salience = (
            clamp01(1.0 - top / result.objects)
            if (result.objects > 0 and result.listed)
            else 0.0
        )
        return _ScoredInsight(
            card_id=f"{base}-keys",
            analysis_id=item.id,
            family="structure",
            scope="dataset" if is_root else "both",
            column_ids=[] if is_root else fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="variant_share",
            metric_value=salience,
            accuracy="exact" if result.complete else "at_least",
            count=result.objects,
            secondary_count=result.distinct,
            withheld_exposure=False if is_root else withheld_exposure,
            min_column_position=0 if is_root else min_position,
        )
    if isinstance(result, TextProfileResult):
        multi_share = result.multi_line / result.texts if result.texts > 0 else 0.0
        salience = clamp01(max(multi_share, float(result.digit_share)))
        return _ScoredInsight(
            card_id=f"{base}-texts",
            analysis_id=item.id,
            family="texts",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="multiline_or_digit_share",
            metric_value=salience,
            accuracy="exact",
            count=result.texts,
            secondary_count=result.multi_line,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, FingerprintResult):
        salience = clamp01(result.redundant / result.values) if result.values > 0 else 0.0
        return _ScoredInsight(
            card_id=f"{base}-fingerprints",
            analysis_id=item.id,
            family="texts",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="redundant_share",
            metric_value=salience,
            accuracy="fingerprint",
            count=result.values,
            secondary_count=result.redundant,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    if isinstance(result, FormsResult):
        if exposure_of.get(item.field) == "hide":
            return None
        if not is_valid_forms_result(result):
            return None
        top = max((form.count for form in result.listed), default=0)
        salience = (
            clamp01(1.0 - top / result.values)
            if (result.values > 0 and result.listed)
            else 0.0
        )
        return _ScoredInsight(
            card_id=f"{base}-forms",
            analysis_id=item.id,
            family="forms",
            scope="both",
            column_ids=fields,
            analyzer=item.analyzer,
            salience=salience,
            metric_code="mask_diversity",
            metric_value=salience,
            accuracy="exact" if result.complete else "at_least",
            count=result.values,
            secondary_count=result.forms,
            withheld_exposure=withheld_exposure,
            min_column_position=min_position,
        )
    return None


def _empty_summary(status: InsightSummaryStatus) -> DatasetInsightsSummary:
    return DatasetInsightsSummary(
        status=status,
        available=False,
        max_featured=MAX_FEATURED_CARDS,
        max_featured_per_family=MAX_FEATURED_PER_FAMILY,
        summary=InsightsSummaryMetrics(
            total_cards=0,
            dataset_cards=0,
            column_cards=0,
            featured_cards=0,
            families_count=0,
            columns_covered=0,
            withheld_count=0,
            by_family=[],
        ),
        dataset_items=[],
        column_items=[],
    )


def dataset_insights_summary(
    dataset: DatasetProfile,
    analyses: AnalysesBlock | None,
) -> DatasetInsightsSummary:
    """Compute deterministic ``DatasetInsightsSummary`` for ``dataset`` from ``analyses``.

    Never performs file I/O, never emits natural-language sentences, and enforces
    strict ``mask``/``hide`` exposure rules matching ``dataset_insights``.
    """
    if analyses is None or analyses.deep is None:
        return _empty_summary("unavailable")

    exposure_of: dict[str, str | None] = {
        column.id: column.exposure for column in dataset.columns
    }
    position_of: dict[str, int] = {
        column.id: column.position for column in dataset.columns
    }

    # Mirrors ``dataset_insights`` traversal exactly so ``card_id`` matches ``InsightCard.id``
    # (non-hidden ``MissingMatrixResult`` advances the sequential card counter even though its
    # card is ``scope="column"`` and excluded from ``insights_summary``).
    card_count = 0
    matrices: list[MissingMatrixResult] = []
    patterns: MissingPatternsResult | None = None
    patterns_item: AnalysisResult | None = None
    raw_items: list[_ScoredInsight] = []
    hidden_forms_omitted = 0

    for item in analyses.deep.analyses:
        if item.dataset != dataset.id or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        fields = [item.field] + ([item.partner] if item.partner else [])
        withheld_exposure = any(
            exposure_of.get(field) in _WITHHELD for field in fields
        )
        result = item.result
        if isinstance(result, MissingPatternsResult):
            if not any(
                exposure_of.get(column.field) in _WITHHELD for column in result.columns
            ):
                patterns = result
                patterns_item = item
            continue
        if isinstance(result, MissingMatrixResult):
            if withheld_exposure:
                continue
            filtered = result.model_copy(
                update={
                    "listed": [
                        partner
                        for partner in result.listed
                        if exposure_of.get(partner.field) not in _WITHHELD
                    ]
                }
            )
            matrices.append(filtered)
            card_count += 1
            continue
        if isinstance(result, FormsResult) and exposure_of.get(item.field) == "hide":
            hidden_forms_omitted += 1
            continue

        base = f"i-{card_count + 1}-{item.analyzer.replace('_', '-')}"
        min_pos = min((position_of.get(cid, 0) for cid in fields), default=0)
        scored = _score_analysis(
            base=base,
            item=item,
            fields=fields,
            withheld_exposure=withheld_exposure,
            min_position=min_pos,
            exposure_of=exposure_of,
        )
        if scored is not None:
            card_count += 1
            raw_items.append(scored)

    if matrices or patterns is not None:
        missing_card_id = (
            f"i-{card_count + 1}-missing-pairs"
            if patterns is None
            else f"i-{card_count + 1}-missing-patterns"
        )
        raw_items.append(_score_missing(missing_card_id, patterns_item, patterns, matrices))

    raw_dataset = [entry for entry in raw_items if entry.scope == "dataset"]
    raw_column = [entry for entry in raw_items if entry.scope == "both"]

    raw_dataset.sort(key=lambda entry: (_FAMILY_INDEX[entry.family], entry.card_id))
    dataset_items = [
        InsightSummaryItem(
            card_id=entry.card_id,
            analysis_id=entry.analysis_id,
            family=entry.family,
            scope=entry.scope,
            column_ids=entry.column_ids,
            analyzer=entry.analyzer,
            salience=entry.salience,
            featured=True,
            rank=0,
            metric_code=entry.metric_code,
            metric_value=entry.metric_value,
            accuracy=entry.accuracy,
            count=entry.count,
            secondary_count=entry.secondary_count,
            withheld_exposure=entry.withheld_exposure,
        )
        for entry in raw_dataset
    ]

    raw_column.sort(
        key=lambda entry: (
            -entry.salience,
            _FAMILY_INDEX[entry.family],
            entry.min_column_position,
            entry.card_id,
        )
    )
    featured_total = 0
    featured_per_family: dict[InsightFamily, int] = defaultdict(int)
    column_items: list[InsightSummaryItem] = []
    for rank, entry in enumerate(raw_column, start=1):
        is_featured = (
            featured_total < MAX_FEATURED_CARDS
            and featured_per_family[entry.family] < MAX_FEATURED_PER_FAMILY
        )
        if is_featured:
            featured_total += 1
            featured_per_family[entry.family] += 1
        column_items.append(
            InsightSummaryItem(
                card_id=entry.card_id,
                analysis_id=entry.analysis_id,
                family=entry.family,
                scope=entry.scope,
                column_ids=entry.column_ids,
                analyzer=entry.analyzer,
                salience=entry.salience,
                featured=is_featured,
                rank=rank,
                metric_code=entry.metric_code,
                metric_value=entry.metric_value,
                accuracy=entry.accuracy,
                count=entry.count,
                secondary_count=entry.secondary_count,
                withheld_exposure=entry.withheld_exposure,
            )
        )

    all_items = dataset_items + column_items
    total_cards = len(all_items)
    available = total_cards > 0
    if available:
        status: InsightSummaryStatus = "complete"
    elif analyses.outcome in ("disabled", "unavailable", "failed"):
        status = "unavailable"
    else:
        status = "empty"

    by_family_items: dict[InsightFamily, list[InsightSummaryItem]] = defaultdict(list)
    for summary_item in all_items:
        by_family_items[summary_item.family].append(summary_item)

    by_family: list[InsightFamilyCount] = []
    for fam_key in sorted(by_family_items, key=lambda fam: _FAMILY_INDEX[fam]):
        fam_items = by_family_items[fam_key]
        by_family.append(
            InsightFamilyCount(
                family=fam_key,
                count=len(fam_items),
                featured_count=sum(
                    1 for entry in column_items if entry.family == fam_key and entry.featured
                ),
                max_salience=max(entry.salience for entry in fam_items),
            )
        )

    columns_covered = len(
        {col_id for entry in column_items for col_id in entry.column_ids}
    )
    withheld_count = (
        sum(1 for entry in column_items if entry.withheld_exposure)
        + hidden_forms_omitted
    )

    return DatasetInsightsSummary(
        status=status,
        available=available,
        max_featured=MAX_FEATURED_CARDS,
        max_featured_per_family=MAX_FEATURED_PER_FAMILY,
        summary=InsightsSummaryMetrics(
            total_cards=total_cards,
            dataset_cards=len(dataset_items),
            column_cards=len(column_items),
            featured_cards=featured_total,
            families_count=len(by_family),
            columns_covered=columns_covered,
            withheld_count=withheld_count,
            by_family=by_family,
        ),
        dataset_items=dataset_items,
        column_items=column_items,
    )
