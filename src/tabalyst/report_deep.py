# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Views of the second pass that the report pages read (design 20, 18.14).

Everything here is computed when a page is rendered, from the ``analyses`` member
of the document: no source, no recomputation (HTML-01). A document without that
member is shown as having none, never rebuilt.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Final

from tabalyst.i18n import N_, NP_, gettext, ngettext, num, num_text, word
from tabalyst.models import AnalysesBlock
from tabalyst.report_labels import (
    ANALYSIS_LABELS,
    DEEP_REASONS,
    EXACT,
    FEATURE_WORDS,
    FINGERPRINT,
    PEARSON_REASONS,
    SHAPE_REASONS,
    STATS_REASONS,
    TABLE_REASONS,
    WEEKDAYS,
    plural,
)
from tabalyst.report_views import (
    ColumnAnalyses,
    SecondPassMetrics,
    SecondPassRow,
    SecondPassView,
)
from tabalyst.scanner.planner.reasons import reason_text
from tabalyst.scanner.secondpass.models import (
    AnalysisOutput,
    AnalysisResult,
    AnalyticalDistinctCount,
    ArrayProfileResult,
    BinnedHistogram,
    CharacterProfileResult,
    CrosstabResult,
    DateDeltaResult,
    DateOrderResult,
    DateResolution,
    DateStatsResult,
    DenseHistogram,
    DistinctCount,
    DistinctLimited,
    DuplicateResult,
    DuplicateRowsResult,
    DuplicatesLimited,
    FingerprintResult,
    FormsResult,
    FrequencyTable,
    GroupedPeriodCounts,
    LengthDistribution,
    MeasureResult,
    MissingIdCopiesResult,
    MissingMatrixResult,
    MissingPatternsResult,
    NumberResolution,
    PartsResult,
    PatternCounts,
    PearsonResult,
    PeriodCounts,
    PositionDriftResult,
    ResidualResult,
    ShapeResult,
    StatsResult,
    StructureResult,
    TextProfileResult,
)

_NOT_COMPUTED: Final = "not_computed"
_AT_LEAST = "at_least"


# Words of the lines of the second pass: clauses joined by "; ", each a whole message.
# A line states its figures the way the Report always did; the English wording of a figure
# that it never made agree with a count (``1 years``) is kept as it is.


def _plural(count: int, one: str, many: str) -> str:
    """``count`` with the noun that agrees with it, as a phrase inside a clause."""
    return plural(count, one, many)


def _clauses(*clauses: str | None) -> str:
    """The clauses of a line, in order, those that apply joined by ``; ``."""
    return "; ".join(clause for clause in clauses if clause)


_PERIOD_LINES = {
    "day": N_("{count} dates by day, {first} to {last}"),
    "month": N_("{count} dates by month, {first} to {last}"),
    "year": N_("{count} dates by year, {first} to {last}"),
}
_PERIOD_NOUNS = {
    "day": NP_("day", "days"),
    "month": NP_("month", "months"),
    "year": NP_("year", "years"),
}
_MEASURE_NOUNS = {
    "currency": NP_("amount", "amounts"),
    "percentage": NP_("percentage", "percentages"),
    "quantity": NP_("quantity", "quantities"),
}
# What the markers of each detector are called: a currency, a percent sign, a unit.
_MEASURE_MARKERS = {
    "currency": NP_("currency", "currencies"),
    "percentage": NP_("sign", "signs"),
    "quantity": NP_("unit", "units"),
}


def _seen(text: str) -> str:
    return gettext("at least {phrase}").format(phrase=text)


def column_analyses(
    analyses: AnalysesBlock | None,
) -> dict[tuple[str, str], ColumnAnalyses]:
    """The results of each column, by dataset and field id."""
    if analyses is None or analyses.deep is None:
        return {}
    found: dict[tuple[str, str], dict[str, AnalysisOutput]] = {}
    for item in analyses.deep.analyses:
        if item.result is None or item.status not in ("complete", "limited"):
            continue
        found.setdefault((item.dataset, item.field), {})[item.analyzer] = item.result
    views: dict[tuple[str, str], ColumnAnalyses] = {}
    for key, results in found.items():
        views[key] = ColumnAnalyses(
            distinct=results.get("exact_distinct"),  # type: ignore[arg-type]
            patterns=results.get("pattern_validation"),  # type: ignore[arg-type]
            periods=results.get("temporal_distribution"),  # type: ignore[arg-type]
            histogram=results.get("numeric_histogram"),  # type: ignore[arg-type]
            lengths=results.get("length_distribution"),  # type: ignore[arg-type]
            frequencies=results.get("exact_frequencies"),  # type: ignore[arg-type]
            characters=results.get("character_profile"),  # type: ignore[arg-type]
        )
    return views


def shown(value: float) -> str:
    """A number as the report prints it: an integer with all its digits."""
    if isinstance(value, int):
        return num(value)
    return num_text(f"{value:,.4f}".rstrip("0").rstrip("."))


def result_summary(result: AnalysisOutput) -> tuple[str, str]:
    """What a result says, in a sentence, and the accuracy of its figures."""
    if isinstance(result, DenseHistogram):
        median = result.median
        return (
            ngettext(
                "{count} distinct integer counted one by one; median {median}",
                "{count} distinct integers counted one by one; median {median}",
                result.distinct,
            ).format(count=num(result.distinct), median=shown(median.value)),
            EXACT,
        )
    if isinstance(result, BinnedHistogram):
        median = result.median
        text = ngettext(
            "{count} bin, counts exact; median estimated at {median}",
            "{count} bins, counts exact; median estimated at {median}",
            len(result.counts),
        ).format(count=num(len(result.counts)), median=shown(median.value))
        if median.lower is not None and median.upper is not None:
            text = gettext("{text} (between {lower} and {upper})").format(
                text=text, lower=shown(median.lower), upper=shown(median.upper)
            )
        return text, EXACT
    if isinstance(result, LengthDistribution):
        return (
            gettext("lengths {minimum} to {maximum} characters, mean {mean}").format(
                minimum=result.min_length,
                maximum=result.max_length,
                mean=shown(round(result.mean_length, 2)),
            ),
            EXACT,
        )
    if isinstance(result, DistinctCount):
        text = gettext("{distinct} distinct values among {values}").format(
            distinct=num(result.distinct), values=num(result.values)
        )
        if result.unique:
            text = gettext("{text}, all different").format(text=text)
        return text, EXACT
    if isinstance(result, AnalyticalDistinctCount):
        text = gettext(
            "{distinct} distinct values among {values} after normalization"
        ).format(distinct=num(result.distinct), values=num(result.values))
        if result.unique:
            text = gettext("{text}, all different").format(text=text)
        return text, EXACT
    if isinstance(result, DistinctLimited):
        return (
            gettext(
                "at least {distinct} distinct values; stopped after {read} values"
            ).format(distinct=num(result.lower_bound), read=num(result.values_read)),
            _AT_LEAST,
        )
    if isinstance(result, FrequencyTable):
        if not result.values:
            return gettext("no value"), EXACT
        return (
            ngettext(
                "{count} value counted, the most frequent {top} times",
                "{count} values counted, the most frequent {top} times",
                result.distinct,
            ).format(count=num(result.distinct), top=num(result.values[0].count)),
            EXACT,
        )
    if isinstance(result, PatternCounts):
        excluded = sum(result.excluded.model_dump().values())
        text = gettext(
            "{matched} of {values} values read by {patterns}, {none} by none"
        ).format(
            matched=num(result.matched),
            values=num(result.values),
            patterns=_plural(len(result.all_patterns()), "pattern", "patterns"),
            none=num(result.outside_patterns()),
        )
        if excluded:
            text = gettext("{text}, {count} not tested").format(
                text=text, count=num(excluded)
            )
        return text, EXACT
    if isinstance(result, PearsonResult):
        left_out = sum(result.excluded.model_dump().values())
        tail = (
            gettext("{left_out} of {rows} rows lack a number in one column").format(
                left_out=num(left_out), rows=num(result.rows)
            )
            if left_out
            else None
        )
        pairs = _plural(result.pairs, "common row", "common rows")
        if result.coefficient is None:
            why = word(PEARSON_REASONS, result.reason or "undefined")
            head = gettext("no coefficient: {reason} ({pairs})").format(
                reason=why, pairs=pairs
            )
            return _clauses(head, tail), EXACT
        slope = (
            gettext("slope {slope}").format(slope=num(result.slope, "+.4g"))
            if result.slope is not None
            else None
        )
        rank = result.rank
        ranked = (
            gettext("rank {rank} (between {lower} and {upper})").format(
                rank=num(rank.coefficient, "+.3f"),
                lower=num(rank.lower, "+.3f"),
                upper=num(rank.upper, "+.3f"),
            )
            if rank is not None
            and rank.coefficient is not None
            and rank.lower is not None
            and rank.upper is not None
            else None
        )
        head = gettext("r = {r} over {pairs}").format(
            r=num(result.coefficient, "+.3f"), pairs=pairs
        )
        return _clauses(head, slope, ranked, tail), EXACT
    if isinstance(result, CrosstabResult):
        head = gettext("{counted} of {rows} rows by {feature}").format(
            counted=num(result.counted),
            rows=num(result.rows),
            feature=word(FEATURE_WORDS, result.feature.kind),
        )
        found = result.association
        if found.corrected is None or found.cramers_v is None:
            why = word(TABLE_REASONS, found.reason or "undefined")
            return _clauses(head, gettext("no score: {reason}").format(reason=why)), EXACT
        forward = result.purity.forward.value
        score = (
            gettext("Cramér's V {score}").format(score=num(found.cramers_v, ".2f"))
            if found.stable
            else gettext("Cramér's V {score} (low counts)").format(
                score=num(found.cramers_v, ".2f")
            )
        )
        return (
            _clauses(
                head,
                score,
                None
                if forward is None
                else gettext("purity {share}").format(share=num(forward, ".1%")),
                gettext("{count} candidate rules").format(count=num(len(result.rules)))
                if result.rules
                else None,
            ),
            EXACT,
        )
    if isinstance(result, StatsResult):
        return _stats_summary(result), EXACT
    if isinstance(result, DateStatsResult):
        return _date_stats_summary(result), EXACT
    if isinstance(result, GroupedPeriodCounts):
        return _grouped_temporal_summary(result), EXACT
    if isinstance(result, MeasureResult):
        return _measures_summary(result), EXACT
    if isinstance(result, ShapeResult):
        return _shape_summary(result), EXACT
    if isinstance(result, PartsResult):
        return _parts_summary(result), EXACT
    if isinstance(result, PositionDriftResult):
        return _drift_summary(result), EXACT
    if isinstance(result, MissingMatrixResult):
        return _matrix_summary(result), EXACT
    if isinstance(result, MissingPatternsResult):
        return _patterns_summary(result), _exact_unless_partial(result.complete)
    if isinstance(result, DateOrderResult):
        return _order_summary(result), EXACT
    if isinstance(result, DateDeltaResult):
        return _delta_summary(result), EXACT
    if isinstance(result, ArrayProfileResult):
        return _arrays_summary(result), EXACT
    if isinstance(result, StructureResult):
        return _structure_summary(result), _exact_unless_partial(result.complete)
    if isinstance(result, TextProfileResult):
        return _texts_summary(result), EXACT
    if isinstance(result, CharacterProfileResult):
        return _characters_summary(result), EXACT
    if isinstance(result, FingerprintResult):
        return _fingerprint_summary(result), FINGERPRINT
    if isinstance(result, FormsResult):
        return _forms_summary(result), _exact_unless_partial(result.complete)
    if isinstance(result, ResidualResult):
        return _residuals_summary(result), EXACT
    if isinstance(result, DuplicateResult):
        return _duplicates_summary(result), EXACT
    if isinstance(result, DuplicateRowsResult):
        text = gettext(
            "{extra} extra copies of whole rows in {records}, {distinct} distinct"
        ).format(
            extra=num(result.extra_copies),
            records=_plural(result.records, "record", "records"),
            distinct=num(result.distinct_rows),
        )
        if result.accuracy != "exact":
            text = _clauses(text, gettext("stopped before the end of the file"))
        return text, EXACT if result.accuracy == "exact" else _AT_LEAST
    if isinstance(result, MissingIdCopiesResult):
        return (
            _missing_copies_summary(result),
            EXACT if result.accuracy == "exact" else _AT_LEAST,
        )
    if isinstance(result, DuplicatesLimited):
        return (
            gettext(
                "at least {repeated} repeated values among {distinct} distinct; "
                "stopped after {read} values"
            ).format(
                repeated=num(result.repeated),
                distinct=num(result.distinct),
                read=num(result.values_read),
            ),
            _AT_LEAST,
        )
    assert isinstance(result, PeriodCounts)
    line = word(_PERIOD_LINES, result.granularity)
    return (
        _clauses(
            line.format(count=num(result.count), first=result.first, last=result.last),
            gettext("{count} ambiguous not placed").format(count=num(result.ambiguous))
            if result.ambiguous
            else None,
            _resolution_text(result.resolution, result.resolved),
        ),
        EXACT,
    )


def _missing_copies_summary(result: MissingIdCopiesResult) -> str:
    """One line for the copies of the rows without an ID, one clause per column."""
    clauses = [
        gettext("{column}: {copies} extra copies among {rows} without a value").format(
            column=column.field,
            copies=num(column.extra_copies_without_id),
            rows=_plural(column.rows_without_id, "row", "rows"),
        )
        for column in result.columns
    ]
    if result.accuracy != "exact":
        clauses.append(gettext("stopped before the end of the file"))
    return "; ".join(clauses)


def _stats_summary(result: StatsResult) -> str:
    described = sum(1 for group in result.groups if group.count)
    head = ngettext(
        "{counted} of {rows} rows described by {described} category",
        "{counted} of {rows} rows described by {described} categories",
        described,
    ).format(
        counted=num(result.counted), rows=num(result.rows), described=num(described)
    )
    found = result.association
    if found.epsilon_squared is None or found.eta_squared is None:
        why = word(STATS_REASONS, found.reason or "undefined")
        return _clauses(head, gettext("no score: {reason}").format(reason=why))
    return _clauses(
        head,
        gettext(
            "the categories explain {share} of the variance ({corrected} once corrected)"
        ).format(
            share=num(found.eta_squared, ".1%"),
            corrected=num(found.epsilon_squared, ".1%"),
        ),
    )


def _date_stats_summary(result: DateStatsResult) -> str:
    periods = sum(1 for period in result.periods if period.count)
    figures = {"counted": num(result.counted), "rows": num(result.rows)}
    if result.temporal_kind == "time":
        hours = sum(1 for hour in result.hours if hour.count)
        return gettext("{counted} of {rows} rows described by {hours} hours").format(
            hours=num(hours), **figures
        )
    year = result.granularity == "year"
    text = (
        gettext(
            "{counted} of {rows} rows described by {periods} years and 7 days of the week"
        )
        if year
        else gettext(
            "{counted} of {rows} rows described by {periods} months and 7 days of the week"
        )
    ).format(periods=num(periods), **figures)
    found = result.by_period
    if found.eta_squared is not None:
        share = num(found.eta_squared, ".1%")
        text = _clauses(
            text,
            gettext("the years explain {share} of the variance").format(share=share)
            if year
            else gettext("the months explain {share} of the variance").format(
                share=share
            ),
        )
    return text


def _grouped_temporal_summary(result: GroupedPeriodCounts) -> str:
    named = sum(
        1
        for item, cls in zip(result.series, result.categories.classes, strict=True)
        if cls.kind != "other" and item.total > 0
    )
    text = ngettext(
        "{counted} of {rows} rows across {periods} and {named} category",
        "{counted} of {rows} rows across {periods} and {named} categories",
        named,
    ).format(
        counted=num(result.counted),
        rows=num(result.rows),
        periods=plural(len(result.periods), *_PERIOD_NOUNS[result.granularity]),
        named=num(named),
    )
    found = result.association
    if found.cramers_v is not None:
        score = num(found.cramers_v, ".2f")
        clause = (
            gettext("Cramér's V {score}").format(score=score)
            if found.stable
            else gettext("Cramér's V {score} (low counts)").format(score=score)
        )
    else:
        why = word(TABLE_REASONS, found.reason or "undefined")
        clause = gettext("no score: {reason}").format(reason=why)
    return _clauses(text, clause)


def _measures_summary(result: MeasureResult) -> str:
    markers = result.markers
    nouns = plural(result.parsed, *_MEASURE_NOUNS[result.detector])
    if result.detector != "percentage":
        first = gettext("{nouns} in {markers}").format(
            nouns=nouns,
            markers=plural(markers.distinct, *_MEASURE_MARKERS[result.detector]),
        )
        mode: str | None = f"{markers.modes[0]} {num(markers.dominant_share, '.0%')}"
    else:
        first, mode = nouns, None
    median = result.overall.numeric.median
    return _clauses(
        first,
        mode,
        gettext("median {median}").format(median=shown(median.value))
        if result.homogeneous and median.status == "complete"
        else None,
        gettext("{count} above 100").format(count=num(result.percent_range.above))
        if result.percent_range is not None and result.percent_range.above
        else None,
        gettext("{count} ambiguous not placed").format(count=num(result.ambiguous))
        if result.ambiguous
        else None,
        _number_resolution_text(result.resolution, result.resolved),
        gettext("quantiles estimated") if result.storage == "grid" else None,
    )


CONVENTION_WORDS = {"dot": N_("decimal point"), "comma": N_("decimal comma")}
_CONVENTION_LINES = {
    "dot": N_(
        "{count} read with the decimal point convention "
        "(proved by {proof} unambiguous values)"
    ),
    "comma": N_(
        "{count} read with the decimal comma convention "
        "(proved by {proof} unambiguous values)"
    ),
}


def _number_resolution_text(
    resolution: NumberResolution | None, resolved: int
) -> str | None:
    """The clause that says the numbers written ambiguously were read by the evidence of
    the column."""
    if resolution is None:
        return None
    proof = resolution.evidence.get(resolution.convention, 0)
    return gettext(_CONVENTION_LINES[resolution.convention]).format(
        count=num(resolved), proof=num(proof)
    )


def _shape_summary(result: ShapeResult) -> str:
    moments = result.moments
    if moments.skewness is not None and moments.excess_kurtosis is not None:
        first = gettext("skewness {skewness}, kurtosis {kurtosis}").format(
            skewness=num(moments.skewness, "+.2f"),
            kurtosis=num(moments.excess_kurtosis, "+.2f"),
        )
    else:
        first = gettext("no skewness: {reason}").format(
            reason=word(SHAPE_REASONS, moments.reason or "undefined")
        )
    mild = result.tukey.fences[0]
    if result.tukey.accuracy == "exact":
        outliers = gettext("{count} outliers beyond 1.5 interquartile ranges").format(
            count=num(mild.below.certain + mild.above.certain)
        )
    else:
        low = mild.below.certain + mild.above.certain
        high = mild.below.possible + mild.above.possible
        outliers = gettext(
            "{low} to {high} outliers beyond 1.5 interquartile ranges"
        ).format(low=num(low), high=num(high))
    return _clauses(
        first,
        outliers,
        gettext("decimals vary up to {places}").format(places=result.scale.max_places)
        if result.scale.mixed
        else None,
        gettext("quartiles estimated") if result.storage == "grid" else None,
    )


def _parts_summary(result: PartsResult) -> str:
    text = (
        gettext("{count} times")
        if result.temporal_kind == "time"
        else gettext("{count} dates")
    ).format(count=num(result.count))
    if result.year_months:
        text = gettext("{text}, {first} to {last}").format(
            text=text,
            first=result.year_months[0].period,
            last=result.year_months[-1].period,
        )
    weekday = hour = None
    if result.weekdays is not None:
        day = max(result.weekdays, key=lambda part: (part.count, -part.value))
        weekday = gettext("busiest weekday {day}").format(
            day=gettext(WEEKDAYS[day.value])
        )
    if result.hours:
        busiest = max(result.hours, key=lambda part: (part.count, -part.value))
        hour = gettext("busiest hour {hour}h").format(hour=f"{busiest.value:02d}")
    return _clauses(
        text,
        weekday,
        hour,
        gettext("{count} after {date}").format(
            count=num(result.after_as_of), date=result.as_of
        )
        if result.after_as_of is not None
        else None,
        gettext("{count} invalid").format(count=num(result.invalid))
        if result.invalid
        else None,
        gettext("{count} ambiguous read under {orders} orders").format(
            count=num(result.ambiguous), orders=len(result.simulation.readings)
        )
        if result.simulation is not None
        else None,
        _resolution_text(result.resolution, result.resolved),
    )


def _drift_summary(result: PositionDriftResult) -> str:
    shares = [s.missing / s.records for s in result.slices if s.records]
    clauses = [
        gettext("{values} values in {records} records").format(
            values=num(result.values), records=num(result.records)
        )
    ]
    if result.missing:
        text = gettext("missing {low} to {high} by tenth of the file").format(
            low=num(min(shares), ".1%"), high=num(max(shares), ".1%")
        )
        found = result.missing_association
        if found.corrected is not None:
            text = gettext("{text} (V {score})").format(
                text=text, score=num(found.corrected, ".2f")
            )
        clauses.append(text)
    if result.followed is not None:
        late = sum(s.new_values or 0 for s in result.slices[1:])
        text = gettext("{values} followed").format(
            values=_plural(result.followed.distinct, "value", "values")
        )
        if late:
            text = gettext("{text}, {count} first seen after the first tenth").format(
                text=text, count=num(late)
            )
        found = result.followed.association
        if found.corrected is not None:
            text = gettext("{text} (V {score})").format(
                text=text, score=num(found.corrected, ".2f")
            )
        clauses.append(text)
    return _clauses(*clauses)


def _matrix_summary(result: MissingMatrixResult) -> str:
    others = result.columns - 1
    text = gettext(
        "{missing} records without a value; {partners} of {others} other columns lack one "
        "in the same records"
    ).format(
        missing=num(result.missing), partners=num(result.partners), others=num(others)
    )
    if result.listed:
        top = result.listed[0]
        text = gettext("{text}, most with {column} ({count})").format(
            text=text, column=top.display, count=num(top.both)
        )
    return text


def _patterns_summary(result: MissingPatternsResult) -> str:
    lacking = result.records - result.complete_records
    seen = num(result.distinct) if result.complete else _seen(num(result.distinct))
    text = gettext(
        "{lacking} records lack a value in at least one of {columns} columns, "
        "in {seen} combinations"
    ).format(lacking=num(lacking), columns=num(len(result.columns)), seen=seen)
    if result.listed:
        top = result.listed[0]
        names = {column.field: column.display for column in result.columns}
        text = _clauses(
            text,
            gettext("the most frequent, {columns} ({count})").format(
                columns=", ".join(names[field] for field in top.columns),
                count=num(top.count),
            ),
        )
    return text


def _order_summary(result: DateOrderResult) -> str:
    text = gettext(
        "{compared} records compared, {broken} with the first date after the second"
    ).format(compared=num(result.compared), broken=num(result.broken))
    skipped = sum(result.excluded.model_dump().values())
    if skipped:
        text = _clauses(text, gettext("{count} not compared").format(count=num(skipped)))
    return text


def _delta_summary(result: DateDeltaResult) -> str:
    figures = {"compared": num(result.compared), "records": num(result.records)}
    head = gettext("{compared} of {records} records compared").format(**figures)
    if result.numeric is None or not result.quantiles:
        return head
    median = result.quantiles[2]
    return _clauses(
        head,
        gettext("median {median} {unit} ({minimum} to {maximum})").format(
            median=shown(median.value),
            unit=result.unit,
            minimum=shown(result.numeric.min),
            maximum=shown(result.numeric.max),
        ),
        gettext("{count} negative").format(count=num(result.negative))
        if result.negative
        else None,
        gettext("quantiles estimated") if result.accuracy == "exact_counts" else None,
    )


def _exact_unless_partial(complete: bool) -> str:
    """The accuracy of a result whose lists stopped growing when ``complete`` is false."""
    return EXACT if complete else _AT_LEAST


def _arrays_summary(result: ArrayProfileResult) -> str:
    text = gettext(
        "{arrays} arrays of {minimum} to {maximum} items, median {median}, mean {mean}"
    ).format(
        arrays=num(result.arrays),
        minimum=num(result.min_length),
        maximum=num(result.max_length),
        median=shown(result.quantiles[2].value),
        mean=shown(round(result.mean_length, 2)),
    )
    if result.empty:
        text = _clauses(text, gettext("{count} empty").format(count=num(result.empty)))
    return text


def _structure_summary(result: StructureResult) -> str:
    figures = {
        "objects": num(result.objects),
        "count": num(result.distinct),
        "always": num(result.always),
        "keys": num(result.keys),
    }
    if result.complete:
        sentence = ngettext(
            "{objects} objects with {count} set of keys; "
            "{always} of {keys} keys are in every one",
            "{objects} objects with {count} sets of keys; "
            "{always} of {keys} keys are in every one",
            result.distinct,
        )
    else:
        sentence = ngettext(
            "{objects} objects with at least {count} set of keys; "
            "{always} of {keys} keys are in every one",
            "{objects} objects with at least {count} sets of keys; "
            "{always} of {keys} keys are in every one",
            result.distinct,
        )
    return sentence.format(**figures)


def _texts_summary(result: TextProfileResult) -> str:
    text = gettext(
        "{texts} texts of {words} words on average (up to {maximum}); "
        "{digits} of the characters are digits"
    ).format(
        texts=num(result.texts),
        words=shown(round(result.mean_words, 1)),
        maximum=num(result.max_words),
        digits=num(result.digit_share, ".1%"),
    )
    if result.multi_line:
        text = _clauses(
            text,
            gettext("{count} on several lines").format(count=num(result.multi_line)),
        )
    return text


def _characters_summary(result: CharacterProfileResult) -> str:
    return _clauses(
        gettext("{count} characters, {distinct} of them different").format(
            count=num(result.characters), distinct=num(result.distinct)
        ),
        gettext("the most frequent is U+{codepoint}").format(
            codepoint=f"{result.top[0].codepoint:04X}"
        )
        if result.top
        else None,
        gettext("{count} values with an emoji").format(count=num(result.with_emoji))
        if result.with_emoji
        else None,
    )


def _fingerprint_summary(result: FingerprintResult) -> str:
    text = gettext("{distinct} distinct values among {values}").format(
        distinct=num(result.distinct), values=num(result.values)
    )
    if result.unique:
        return gettext("{text}, all different").format(text=text)
    return _clauses(
        text,
        ngettext(
            "{count} text found more than once",
            "{count} texts found more than once",
            result.repeated,
        ).format(count=num(result.repeated)),
    )


def _forms_summary(result: FormsResult) -> str:
    text = gettext("{forms} masks over {values} values").format(
        forms=num(result.forms), values=num(result.values)
    )
    if not result.complete:
        text = _seen(text)
    if result.classes is not None:
        listed = len(result.classes.listed)
        text = _clauses(
            text,
            ngettext(
                "{count} class of {detector}",
                "{count} classes of {detector}",
                listed,
            ).format(count=num(listed), detector=result.classes.detector),
        )
    return text


def _resolution_text(resolution: DateResolution | None, resolved: int) -> str | None:
    """The clause that says the ambiguous dates were read by the evidence."""
    if resolution is None:
        return None
    proof = resolution.evidence.get(resolution.order, 0)
    return gettext(
        "{count} ambiguous now valid, read as {order} (proved by {proof} unambiguous dates)"
    ).format(count=num(resolved), order=resolution.order, proof=num(proof))


def _residuals_summary(result: ResidualResult) -> str:
    # A value can be left out by the pattern and by a detector: the sources are
    # not added, and the states of one detector are disjoint.
    sources: dict[str | None, int] = {}
    for table in result.tables:
        sources[table.detector] = sources.get(table.detector, 0) + table.occurrences
    left = max(sources.values(), default=0)
    text = gettext("at least {count} values left out").format(count=num(left))
    if result.tables:
        text = gettext("{text} ({tables})").format(
            text=text, tables=_plural(len(result.tables), "table", "tables")
        )
    return _clauses(
        text,
        gettext("{patterns} profiled").format(
            patterns=_plural(len(result.patterns), "pattern", "patterns")
        )
        if result.patterns is not None
        else None,
        gettext("lists bounded")
        if any(not table.complete for table in result.tables)
        else None,
    )


def _duplicates_summary(result: DuplicateResult) -> str:
    if result.unique:
        return gettext("{count} values, all different").format(count=num(result.values))
    repeated = result.repeated
    return _clauses(
        gettext("{values} found more than once, {extra} extra occurrences").format(
            values=_plural(repeated.distinct, "value", "values"),
            extra=num(result.redundant),
        ),
        None if repeated.complete else gettext("list bounded"),
    )


def pair_display(item: AnalysisResult, displays: Mapping[str, str] | None) -> str:
    """The name of what an analysis reads, written again in the language of the page.

    The document stores the English name of a pair of columns (``a and b (prefix)``); the
    page writes it from the two columns and the feature compared, so that its words follow
    the language. Without the names of the columns it prints the stored one.
    """
    if item.partner is None or displays is None:
        return item.display
    first, second = displays.get(item.field), displays.get(item.partner)
    if first is None or second is None:
        return item.display
    names = gettext("{first} and {second}").format(first=first, second=second)
    feature = item.parameters.get("feature")
    if feature is None:
        return names
    return gettext("{names} ({feature})").format(
        names=names, feature=word(FEATURE_WORDS, str(feature))
    )


def _row(item: AnalysisResult, displays: Mapping[str, str] | None = None) -> SecondPassRow:
    column = pair_display(item, displays)
    label = word(ANALYSIS_LABELS, item.analyzer)
    if item.result is not None and item.status in ("complete", "limited"):
        summary, kind = result_summary(item.result)
        if item.status == "limited" and item.reason:
            summary = gettext("{summary} ({reason})").format(
                summary=summary, reason=word(DEEP_REASONS, item.reason)
            )
        return SecondPassRow(
            column=column,
            dataset_id=item.dataset,
            field_id=item.field,
            analysis=label,
            status=item.status,
            kind=kind,  # type: ignore[arg-type]
            summary=summary,
        )
    why = word(DEEP_REASONS, item.reason) if item.reason else gettext("not computed")
    return SecondPassRow(
        column=column,
        dataset_id=item.dataset,
        field_id=item.field,
        analysis=label,
        status=item.status,
        kind=_NOT_COMPUTED,
        summary=gettext("Not computed: {reason}").format(reason=why),
    )


def second_pass_view(
    analyses: AnalysesBlock | None,
    dataset: str,
    displays: Mapping[str, str] | None = None,
) -> SecondPassView:
    """What the second pass did for one dataset."""
    if analyses is None:
        return SecondPassView()
    document = analyses.deep
    if document is None:
        return SecondPassView(
            available=True, mode=analyses.mode, outcome=analyses.outcome, reason=analyses.reason
        )
    rows = [_row(item, displays) for item in document.analyses if item.dataset == dataset]
    plan = [c for c in document.plan.candidates if c.dataset == dataset]
    states = Counter(c.selection.state for c in plan)
    left_out: Counter[str] = Counter()
    for candidate in plan:
        if candidate.selection.state != "rejected":
            continue
        code = candidate.selection.reason or ""
        if code == "not_applicable" and candidate.applicability.reasons:
            code = candidate.applicability.reasons[0]
        left_out[reason_text(code)] += 1
    statuses = Counter(row.status for row in rows)
    run = document.run
    return SecondPassView(
        available=True,
        mode=analyses.mode,
        outcome=analyses.outcome,
        reason=analyses.reason,
        metrics=SecondPassMetrics(
            computed=statuses["complete"] + statuses["limited"],
            skipped=statuses["skipped"],
            failed=statuses["failed"],
            already_answered=states["already_satisfied"],
            not_selected=states["rejected"],
        ),
        rows=rows,
        left_out=left_out.most_common(),
        source_read=run.source_read,
        source_verified=run.source_verified,
        seconds=run.duration_seconds,
        executed=run.executed,
        reused=run.reused,
    )
