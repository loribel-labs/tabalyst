# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Insight cards of the report: what the later analyses of the second pass
found (values with a unit, shape of the numbers, parts of the dates, values
left out, repeated values, numbers by category, drift along the file, columns
missing together and the blocks they form, lengths of arrays and sets of keys, long texts, masks and
classes of sensitive columns) and the measures the report derives from the Scan,
laid out with the accuracy of each figure.

Computed when a page is rendered, from the document alone (HTML-01): no
source, no recomputation. An analysis that did not end ``complete`` or
``limited`` has no card; the second-pass table says why. The values of a
column whose exposure is ``mask`` or ``hide`` are never listed: the masks and
classes of a masked column are printed only when they are masks and classes.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from tabalyst.i18n import N_, gettext, ngettext, num, num_text, pgettext, word
from tabalyst.models import AnalysesBlock
from tabalyst.report_deep import pair_display, shown
from tabalyst.report_labels import SHAPE_REASONS, STATS_REASONS, TABLE_REASONS, WEEKDAYS
from tabalyst.report_measures import (
    decades,
    dominant_share,
    empty_periods,
    frequency_tail,
    length_spread,
)
from tabalyst.report_views import (
    InsightBar,
    InsightBars,
    InsightCard,
    InsightFact,
    InsightKind,
    InsightLine,
    InsightPart,
    InsightTable,
)
from tabalyst.scanner.detectors.ip import IP_CLASSES
from tabalyst.scanner.detectors.phone import PHONE_CLASSES
from tabalyst.scanner.exposure import mask
from tabalyst.scanner.models import FieldResult
from tabalyst.scanner.planner.facts import ROOT_FIELD
from tabalyst.scanner.secondpass.models import (
    AnalysisOutput,
    ArrayProfileResult,
    BinnedHistogram,
    CharacterProfileResult,
    DenseHistogram,
    DuplicateResult,
    DuplicatesLimited,
    FingerprintResult,
    FormsResult,
    MeasureLevel,
    MeasureResult,
    MissingMatrixResult,
    MissingPatternsResult,
    PartCount,
    PartsResult,
    PeriodCounts,
    PositionDriftResult,
    Quantile,
    ResidualResult,
    ShapeResult,
    StatsResult,
    StatsSummary,
    StructureResult,
    TableAssociation,
    TextProfileResult,
)

# Rows a table lists and bars a distribution draws; the document holds the rest.
MAX_ROWS = 15
MAX_BARS = 16
MAX_GROUPS = 25
# Units whose own distribution is drawn.
MAX_UNIT_BARS = 4

_HIDDEN = {"mask", "hide"}
_FAMILIES = {
    "measures": N_("Values with a unit"),
    "shape": N_("Shape of the numbers"),
    "parts": N_("Parts of the dates"),
    "residuals": N_("Values left out"),
    "duplicates": N_("Repeated values"),
    "categories": N_("Numbers by category"),
    "drift": N_("Drift along the file"),
    "missing": N_("Missing together"),
    "structure": N_("Structure of the JSON"),
    "texts": N_("Long texts"),
    "forms": N_("Sensitive columns without a value"),
    "scan": N_("Read from the Scan"),
}
FAMILY_ORDER = tuple(_FAMILIES)
# The classes a value of each detector takes, which a card checks before it prints
# one: anything else is not a class.
_CLASSES = {"ip_address": IP_CLASSES, "phone": PHONE_CLASSES}
CLASS_WORDS = {"ip_address": N_("IP addresses"), "phone": N_("phone numbers")}

# What a card of the values with a unit calls their markers, each a whole message because
# the words do not agree the same way in every language.
_MEASURE_TITLES = {
    "currency": N_("Amounts"),
    "percentage": N_("Percentages"),
    "quantity": N_("Quantities with a unit"),
}
_DISTINCT_MARKERS = {
    "currency": N_("Distinct currencies"),
    "percentage": N_("Distinct signs"),
    "quantity": N_("Distinct units"),
}
_DOMINANT_MARKER = {
    "currency": N_("Dominant currency"),
    "percentage": N_("Dominant sign"),
    "quantity": N_("Dominant unit"),
}
_WRITTEN_MARKER = {
    "currency": N_(
        "currency after the number {after}, before it {before}; "
        "with a space {spaced}, without {unspaced}"
    ),
    "percentage": N_(
        "sign after the number {after}, before it {before}; "
        "with a space {spaced}, without {unspaced}"
    ),
    "quantity": N_(
        "unit after the number {after}, before it {before}; "
        "with a space {spaced}, without {unspaced}"
    ),
}
_MIXED_MARKERS = {
    "currency": N_(
        "The numbers mix several currencies: no conversion is made, "
        "so the overall figures are not shown. Read each one alone."
    ),
    "percentage": N_(
        "The numbers mix several signs: no conversion is made, "
        "so the overall figures are not shown. Read each one alone."
    ),
    "quantity": N_(
        "The numbers mix several units: no conversion is made, "
        "so the overall figures are not shown. Read each one alone."
    ),
}
# "currencys" is the English wording the Report has always printed; it is kept so that the
# English pages do not change while the texts move to the catalogue.
_OTHER_MARKERS = {
    "currency": N_("{count} other currencys"),
    "percentage": N_("{count} other signs"),
    "quantity": N_("{count} other units"),
}
_BY_MARKER = {
    "currency": N_("By currency"),
    "percentage": N_("By sign"),
    "quantity": N_("By unit"),
}
def _marker_header(detector: str) -> str:
    """The header of the column of markers. "Currency" is also the name of a type, which
    another language may call otherwise, hence the context."""
    if detector == "currency":
        return pgettext("marker", "Currency")
    return gettext("Sign") if detector == "percentage" else gettext("Unit")
_CONVENTION_VALUES = {
    "dot": N_("{count} with the decimal point convention"),
    "comma": N_("{count} with the decimal comma convention"),
}


def family_title(family: str) -> str:
    """The heading of a family of cards."""
    return gettext(_FAMILIES[family])


def _count(value: int) -> str:
    return num(value)


def _quantile(quantile: Quantile) -> tuple[str, InsightKind]:
    if quantile.accuracy == "exact":
        return shown(quantile.value), "exact"
    text = shown(quantile.value)
    if quantile.lower is not None and quantile.upper is not None:
        text = gettext("{text} (between {lower} and {upper})").format(
            text=text, lower=shown(quantile.lower), upper=shown(quantile.upper)
        )
    return text, "estimated"


def _bars(items: Iterable[tuple[str, int]], caption: str, *, note: str | None = None) -> InsightBars:
    pairs = list(items)
    total = sum(count for _, count in pairs)
    return InsightBars(
        caption=caption,
        items=[
            InsightBar(label=label, count=count, share=count / total if total else 0.0)
            for label, count in pairs
        ],
        note=note,
    )


def _grouped(labels: list[tuple[str, str]], counts: list[int]) -> list[tuple[str, int]]:
    """Consecutive ranges merged into at most ``MAX_BARS`` bars: the counts are
    sums, so they stay exact. ``labels`` are the first and last label of each."""
    step = -(-len(counts) // MAX_BARS) or 1
    merged: list[tuple[str, int]] = []
    for start in range(0, len(counts), step):
        end = min(start + step, len(counts)) - 1
        first, last = labels[start][0], labels[end][1]
        label = first if first == last else gettext("{first} to {last}").format(first=first, last=last)
        merged.append((label, sum(counts[start : end + 1])))
    return merged


def _histogram_bars(
    histogram: DenseHistogram | BinnedHistogram, caption: str
) -> InsightBars | None:
    if isinstance(histogram, DenseHistogram):
        values = histogram.values
        if not values:
            return None
        labels = [(_count(item.value),) * 2 for item in values]
        return _bars(_grouped(labels, [item.count for item in values]), caption)
    counts = histogram.counts
    if not counts:
        return None
    edges = histogram.edges
    labels = [(shown(edges[i]), shown(edges[i + 1])) for i in range(len(counts))]
    return _bars(
        _grouped(labels, counts),
        caption,
        note=gettext("Bins are [low, high); the last one includes its upper edge."),
    )


def _share(part: int, whole: int) -> str:
    return num(part / whole, ".1%") if whole else num_text("0%")


def _facts_of_level(level: MeasureLevel, *, with_sum: bool = True) -> list[InsightFact]:
    stats = level.numeric
    median_text, median_kind = _quantile(level.histogram.median)
    facts = [
        InsightFact(label=gettext("Minimum"), value=shown(stats.min)),
        InsightFact(label=gettext("Median"), value=median_text, kind=median_kind),
        InsightFact(label=gettext("Mean"), value=shown(stats.mean)),
        InsightFact(label=gettext("Maximum"), value=shown(stats.max)),
    ]
    if with_sum:
        facts.append(InsightFact(label=gettext("Sum"), value=shown(stats.sum)))
    return facts


def _measures_card(
    base: str, display: str, fields: list[str], result: MeasureResult, hidden: bool
) -> InsightCard:
    detector = result.detector
    estimated = result.storage == "grid"
    facts = [
        InsightFact(label=gettext("Values"), value=_count(result.values)),
        InsightFact(label=gettext("Numbers read"), value=_count(result.parsed)),
    ]
    for label, count in (
        (gettext("Ambiguous, not placed"), result.ambiguous),
        (gettext("Invalid shape"), result.invalid),
        (gettext("Not read"), result.unparsed),
    ):
        if count:
            facts.append(InsightFact(label=label, value=_count(count)))
    notes: list[str] = []
    if result.resolution is not None:
        proof = result.resolution.evidence.get(result.resolution.convention, 0)
        facts.append(
            InsightFact(
                label=gettext("Ambiguous numbers read"),
                value=word(_CONVENTION_VALUES, result.resolution.convention).format(
                    count=_count(result.resolved)
                ),
                note=gettext("proved by {count} unambiguous values of the column").format(
                    count=_count(proof)
                ),
            )
        )
    if detector != "percentage":
        markers = result.markers
        facts.append(
            InsightFact(
                label=gettext(_DISTINCT_MARKERS[detector]),
                value=_count(markers.distinct),
            )
        )
        if markers.modes and not hidden:
            facts.append(
                InsightFact(
                    label=gettext(_DOMINANT_MARKER[detector]),
                    value=gettext("{marker} ({share})").format(
                        marker=markers.modes[0], share=num(markers.dominant_share, ".0%")
                    ),
                )
            )
        layout = markers.layout
        facts.append(
            InsightFact(
                label=gettext("Written"),
                value=gettext(_WRITTEN_MARKER[detector]).format(
                    after=_count(layout.after),
                    before=_count(layout.before),
                    spaced=_count(layout.spaced),
                    unspaced=_count(layout.unspaced),
                ),
            )
        )
    if result.percent_range is not None:
        span = result.percent_range
        facts.append(
            InsightFact(
                label=gettext("Percentages"),
                value=gettext("{below} below 0, {within} from 0 to 100, {above} above 100").format(
                    below=_count(span.below),
                    within=_count(span.within),
                    above=_count(span.above),
                ),
                note=gettext("a share above 100 is a fact of the data, not an error"),
            )
        )
    bars: list[InsightBars] = []
    tables: list[InsightTable] = []
    if result.homogeneous:
        facts.extend(_facts_of_level(result.overall))
        drawn = _histogram_bars(result.overall.histogram, gettext("Distribution of the numbers"))
        if drawn is not None:
            bars.append(drawn)
    else:
        notes.append(gettext(_MIXED_MARKERS[detector]))
    if result.groups and not hidden:
        rows = []
        for group in result.groups[:MAX_GROUPS]:
            median, _ = _quantile(group.histogram.median)
            rows.append(
                [
                    group.marker,
                    _count(group.count),
                    shown(group.numeric.min),
                    median,
                    shown(group.numeric.mean),
                    shown(group.numeric.max),
                ]
            )
        if result.other is not None:
            median, _ = _quantile(result.other.histogram.median)
            rows.append(
                [
                    word(_OTHER_MARKERS, detector).format(count=_count(result.other.markers)),
                    _count(result.other.count),
                    shown(result.other.numeric.min),
                    median,
                    shown(result.other.numeric.mean),
                    shown(result.other.numeric.max),
                ]
            )
        tables.append(
            InsightTable(
                caption=gettext(_BY_MARKER[detector]),
                kind="estimated" if estimated else "exact",
                headers=[
                    _marker_header(detector),
                    gettext("Numbers"),
                    gettext("Minimum"),
                    gettext("Median"),
                    gettext("Mean"),
                    gettext("Maximum"),
                ],
                rows=rows,
                code=[0],
                note=(
                    gettext(
                        "Counts, minimum, mean and maximum are exact; medians are estimates "
                        "between certain bounds."
                    )
                    if estimated
                    else None
                ),
            )
        )
        if len(result.groups) > 1 or not result.homogeneous:
            for group in result.groups[:MAX_UNIT_BARS]:
                drawn = _histogram_bars(
                    group.histogram,
                    gettext("Distribution in {marker}").format(marker=group.marker),
                )
                if drawn is not None:
                    bars.append(drawn)
    if result.computed_from == "samples":
        notes.append(gettext("Computed from the values the Scan kept: the source was not read."))
    return InsightCard(
        id=f"{base}-measures",
        family="measures",
        title=gettext(_MEASURE_TITLES[detector]),
        column=display,
        fields=fields,
        summary=gettext("{parsed} numbers read from {values} values.").format(
            parsed=_count(result.parsed), values=_count(result.values)
        ),
        facts=facts,
        bars=bars,
        tables=tables,
        notes=notes,
    )


def _shape_card(base: str, display: str, fields: list[str], result: ShapeResult) -> InsightCard:
    moments = result.moments
    tukey = result.tukey
    exact_quartiles = tukey.accuracy == "exact"
    facts: list[InsightFact] = []
    if moments.skewness is not None and moments.excess_kurtosis is not None:
        facts.append(
            InsightFact(
                label=gettext("Skewness"),
                value=num(moments.skewness, "+.3f"),
                note=gettext("float64, relative error of a few units in 1e-12"),
            )
        )
        facts.append(
            InsightFact(
                label=gettext("Excess kurtosis"), value=num(moments.excess_kurtosis, "+.3f")
            )
        )
    else:
        facts.append(
            InsightFact(
                label=gettext("Skewness"),
                value=gettext("undefined: {reason}").format(
                    reason=word(SHAPE_REASONS, moments.reason or "undefined")
                ),
            )
        )
    quartiles: InsightKind = "exact" if exact_quartiles else "estimated"
    q1, _ = _quantile(tukey.q1)
    q3, _ = _quantile(tukey.q3)
    facts.append(InsightFact(label=gettext("First quartile"), value=q1, kind=quartiles))
    facts.append(InsightFact(label=gettext("Third quartile"), value=q3, kind=quartiles))
    facts.append(
        InsightFact(label=gettext("Interquartile range"), value=shown(tukey.iqr), kind=quartiles)
    )
    for fence, name in zip(
        tukey.fences, (gettext("Mild outliers"), gettext("Far outliers")), strict=False
    ):
        below, above = fence.below, fence.above
        if exact_quartiles:
            value = gettext("{below} below {low}, {above} above {high}").format(
                below=_count(below.certain),
                low=shown(fence.low),
                above=_count(above.certain),
                high=shown(fence.high),
            )
        else:
            value = gettext(
                "{below_low} to {below_high} below {low}, "
                "{above_low} to {above_high} above {high}"
            ).format(
                below_low=_count(below.certain),
                below_high=_count(below.possible),
                low=shown(fence.low),
                above_low=_count(above.certain),
                above_high=_count(above.possible),
                high=shown(fence.high),
            )
        facts.append(
            InsightFact(
                label=gettext("{name} (beyond {factor} interquartile ranges)").format(
                    name=name, factor=num(fence.factor, "g")
                ),
                value=value,
                kind="exact" if exact_quartiles else "estimated",
            )
        )
    scale = result.scale
    decimals = ", ".join(
        gettext("{count} with {places}").format(count=_count(item.count), places=item.places)
        for item in scale.places[:6]
    )
    facts.append(
        InsightFact(
            label=gettext("Decimals written"),
            value=decimals + (", ..." if len(scale.places) > 6 else ""),
            note=(
                gettext("the precision varies up to {places} decimals").format(
                    places=scale.max_places
                )
                if scale.mixed
                else None
            ),
        )
    )
    if scale.trailing_zero:
        facts.append(
            InsightFact(label=gettext("Ending in a 0"), value=_count(scale.trailing_zero))
        )
    bars: list[InsightBars] = []
    if result.log is not None:
        drawn = _histogram_bars(result.log, gettext("Bins of equal ratio (positive numbers)"))
        if drawn is not None:
            bars.append(drawn)
    drawn = _histogram_bars(result.equal_count, gettext("Bins of about equal counts"))
    if drawn is not None:
        bars.append(drawn)
    notes = []
    if result.log is None and result.log_reason:
        notes.append(
            gettext("No bins of equal ratio: {reason}.").format(
                reason=result.log_reason.replace("_", " ")
            )
        )
    if result.storage == "grid":
        notes.append(
            gettext(
                "The distinct numbers passed the limit of the exact table: counts per bin are "
                "exact, the quartiles and the outliers are bracketed."
            )
        )
    return InsightCard(
        id=f"{base}-shape",
        family="shape",
        title=gettext("Shape of the numbers"),
        column=display,
        fields=fields,
        summary=gettext("{count} numbers.").format(count=_count(result.count)),
        facts=facts,
        bars=bars,
        notes=notes,
    )


def _part_bars(parts: list[PartCount], names: Iterable[str] | None, caption: str) -> InsightBars:
    labels = [gettext(name) for name in names] if names is not None else None
    return _bars(
        (
            (
                labels[item.value]
                if labels
                else gettext("{hour}h").format(hour=f"{item.value:02d}"),
                item.count,
            )
            for item in parts
        ),
        caption,
    )


def _parts_card(base: str, display: str, fields: list[str], result: PartsResult) -> InsightCard:
    times = result.temporal_kind == "time"
    facts = [
        InsightFact(label=gettext("Values"), value=_count(result.values)),
        InsightFact(
            label=gettext("Valid times") if times else gettext("Valid dates"),
            value=_count(result.count),
        ),
    ]
    if result.invalid:
        reasons = ", ".join(
            gettext("{reason} {count}").format(
                reason=item.reason.replace("_", " "), count=_count(item.count)
            )
            for item in result.invalid_reasons[:4]
        )
        facts.append(
            InsightFact(
                label=gettext("Invalid"), value=_count(result.invalid), note=reasons or None
            )
        )
    if result.ambiguous:
        facts.append(
            InsightFact(label=gettext("Ambiguous, not placed"), value=_count(result.ambiguous))
        )
    if result.resolution is not None:
        proof = result.resolution.evidence.get(result.resolution.order, 0)
        facts.append(
            InsightFact(
                label=gettext("Ambiguous dates read"),
                value=gettext("{count} read as {order}").format(
                    count=_count(result.resolved), order=result.resolution.order
                ),
                note=gettext("proved by {count} unambiguous dates of the column").format(
                    count=_count(proof)
                ),
            )
        )
    if result.after_as_of is not None:
        facts.append(
            InsightFact(
                label=gettext("After {date}").format(date=result.as_of),
                value=_count(result.after_as_of),
            )
        )
    bars: list[InsightBars] = []
    if result.weekdays is not None:
        bars.append(_part_bars(result.weekdays, WEEKDAYS, gettext("Day of the week")))
    if result.hours:
        bars.append(_part_bars(result.hours, None, gettext("Hour")))
    if result.year_months:
        months = result.year_months
        if len(months) > 36:
            years: dict[str, int] = defaultdict(int)
            for item in months:
                years[item.period[:4]] += item.count
            labels = [(year, year) for year in years]
            bars.append(_bars(_grouped(labels, list(years.values())), gettext("Year")))
        else:
            bars.append(_bars(((item.period, item.count) for item in months), gettext("Month")))
    tables: list[InsightTable] = []
    simulation = result.simulation
    if simulation is not None:
        rows = []
        for reading in simulation.readings:
            busiest = (
                max(reading.weekdays, key=lambda part: (part.count, -part.value))
                if reading.weekdays
                else None
            )
            rows.append(
                [
                    reading.order,
                    _count(reading.placed),
                    gettext(WEEKDAYS[busiest.value]) if busiest else "-",
                    _count(reading.after_as_of) if reading.after_as_of is not None else "-",
                ]
            )
        headers = [
            gettext("Order"),
            gettext("Dates placed"),
            gettext("Busiest weekday"),
            gettext("After the cut-off"),
        ]
        if result.after_as_of is None:
            headers.pop()
            rows = [row[:-1] for row in rows]
        tables.append(
            InsightTable(
                caption=gettext("If the {count} ambiguous dates were read as").format(
                    count=_count(simulation.ambiguous)
                ),
                headers=headers,
                rows=rows,
                note=gettext(
                    "Nothing is applied: this measures what the choice of an order would change."
                ),
            )
        )
    notes = [gettext("Dates and hours are counted as written; an offset is never converted.")]
    return InsightCard(
        id=f"{base}-parts",
        family="parts",
        title=gettext("Parts of the times") if times else gettext("Parts of the dates"),
        column=display,
        fields=fields,
        summary=(
            gettext("{count} times.") if times else gettext("{count} dates.")
        ).format(count=_count(result.count)),
        facts=facts,
        bars=bars,
        tables=tables,
        notes=notes,
    )


# One whole sentence by state of a detector, so that the state is never a word added
# to a sentence; the English keeps the words the page always printed.
_LEFT_OUT = {
    "invalid": N_("Left out: {detector} found them invalid"),
    "not_matched": N_("Left out: {detector} found them not matched"),
    "other": N_("Left out: {detector} found them other"),
}


def _residuals_card(
    base: str, display: str, fields: list[str], result: ResidualResult, hidden: bool
) -> InsightCard:
    exact = result.accuracy == "exact"
    facts = [InsightFact(label=gettext("Values read"), value=_count(result.values))]
    tables: list[InsightTable] = []
    notes: list[str] = []
    for index, table in enumerate(result.tables):
        if table.source == "pattern":
            left_out = gettext("Left out: no pattern reads them")
        else:
            left_out = gettext(_LEFT_OUT[table.state]).format(detector=table.detector)
        kind: InsightKind = "exact" if table.complete else "at_least"
        facts.append(
            InsightFact(
                label=left_out,
                value=gettext("{count} occurrences").format(count=_count(table.occurrences)),
                note=(
                    gettext("{count} distinct values").format(count=_count(table.distinct))
                    if table.complete
                    else gettext("at least {count} distinct values tracked").format(
                        count=_count(table.distinct)
                    )
                ),
                kind="exact",
            )
        )
        if table.reasons:
            tables.append(
                InsightTable(
                    caption=gettext("Why {detector} found them invalid").format(
                        detector=table.detector
                    ),
                    headers=[gettext("Reason"), gettext("Occurrences")],
                    rows=[
                        [item.reason.replace("_", " "), _count(item.count)]
                        for item in table.reasons
                    ],
                )
            )
        if hidden:
            continue
        rows = [
            [
                item.value,
                _count(item.count),
                _count(item.first_record) if item.first_record else "-",
            ]
            for item in table.listed[:MAX_ROWS]
        ]
        if rows:
            tables.append(
                InsightTable(
                    caption=gettext("Most frequent values left out ({number})").format(
                        number=index + 1
                    ),
                    kind=kind,
                    headers=[gettext("Value"), gettext("Occurrences"), gettext("First record")],
                    rows=rows,
                    code=[0],
                    note=(
                        None
                        if table.complete and len(table.listed) <= MAX_ROWS
                        else gettext(
                            "The list is bounded; the occurrences of the values it holds are exact."
                        )
                    ),
                )
            )
    if result.patterns:
        tables.append(
            InsightTable(
                caption=gettext("Each pattern over every occurrence"),
                headers=[
                    gettext("Pattern"),
                    gettext("Occurrences"),
                    gettext("Distinct values"),
                    gettext("Example"),
                    gettext("First record"),
                ],
                rows=[
                    [
                        item.render,
                        _count(item.occurrences),
                        _count(item.distinct)
                        if item.distinct_accuracy == "exact"
                        else gettext("at least {phrase}").format(phrase=_count(item.distinct)),
                        "-" if hidden or item.example is None else item.example,
                        _count(item.first_record) if item.first_record else "-",
                    ]
                    for item in result.patterns[:MAX_ROWS]
                ],
                code=[0, 3],
            )
        )
    if result.detectors:
        tables.append(
            InsightTable(
                caption=gettext("Detectors replayed on every value"),
                headers=[
                    gettext("Detector"),
                    gettext("Eligible"),
                    gettext("Matched"),
                    gettext("Ambiguous"),
                    gettext("Invalid"),
                    gettext("Not matched"),
                ],
                rows=[
                    [
                        item.detector,
                        _count(item.eligible),
                        _count(item.matched),
                        _count(item.ambiguous),
                        _count(item.invalid),
                        _count(item.not_matched),
                    ]
                    for item in result.detectors
                ],
                code=[0],
            )
        )
    if hidden:
        notes.append(gettext("The values are withheld by the exposure setting of the column."))
    if result.computed_from == "samples":
        notes.append(
            gettext(
                "Computed from the values the Scan kept: no first record, the source was not read."
            )
        )
    if not exact:
        notes.append(gettext("Occurrences are exact; some lists or distinct counts are bounded."))
    return InsightCard(
        id=f"{base}-residuals",
        family="residuals",
        title=gettext("Values left out by patterns and detectors"),
        column=display,
        fields=fields,
        summary=gettext("{count} values read.").format(count=_count(result.values)),
        facts=facts,
        tables=tables,
        notes=notes,
    )


def _duplicates_card(
    base: str,
    display: str,
    fields: list[str],
    result: DuplicateResult | DuplicatesLimited,
    hidden: bool,
) -> InsightCard:
    if isinstance(result, DuplicatesLimited):
        return InsightCard(
            id=f"{base}-duplicates",
            family="duplicates",
            title=gettext("Repeated values"),
            column=display,
            fields=fields,
            summary=gettext("At least {count} repeated values.").format(
                count=_count(result.repeated)
            ),
            facts=[
                InsightFact(
                    label=gettext("Values read before the stop"), value=_count(result.values_read)
                ),
                InsightFact(
                    label=gettext("Distinct values"),
                    value=gettext("at least {phrase}").format(phrase=_count(result.distinct)),
                    kind="at_least",
                ),
                InsightFact(
                    label=gettext("Repeated values"),
                    value=gettext("at least {phrase}").format(phrase=_count(result.repeated)),
                    kind="at_least",
                ),
            ],
            notes=[
                gettext("The search stopped when its memory budget was spent: these are lower bounds.")
            ],
        )
    facts = [
        InsightFact(label=gettext("Values read"), value=_count(result.values)),
        InsightFact(label=gettext("Distinct values"), value=_count(result.distinct)),
    ]
    if result.incomplete:
        facts.append(
            InsightFact(label=gettext("Rows with a column missing"), value=_count(result.incomplete))
        )
    notes: list[str] = []
    tables: list[InsightTable] = []
    if result.unique:
        facts.append(
            InsightFact(
                label=gettext("Repeated values"), value=gettext("none, every value is different")
            )
        )
    else:
        repeated = result.repeated
        facts.append(
            InsightFact(label=gettext("Values found more than once"), value=_count(repeated.distinct))
        )
        facts.append(InsightFact(label=gettext("Extra occurrences"), value=_count(result.redundant)))
        if hidden:
            notes.append(gettext("The values are withheld by the exposure setting of the column."))
        else:
            first_header = gettext("Value")
            if result.columns:
                first_header = result.columns[0]
                for name in result.columns[1:]:
                    first_header = gettext("{head} and {last}").format(head=first_header, last=name)
            headers = [first_header, gettext("Occurrences"), gettext("First record")]
            tables.append(
                InsightTable(
                    caption=gettext("Most repeated values"),
                    kind="exact",
                    headers=headers,
                    rows=[
                        [
                            " | ".join(item.value) if isinstance(item.value, list) else item.value,
                            _count(item.count),
                            _count(item.first_record) if item.first_record else "-",
                        ]
                        for item in repeated.listed[:MAX_ROWS]
                    ],
                    code=[0],
                    note=(
                        None
                        if repeated.complete and len(repeated.listed) <= MAX_ROWS
                        else gettext(
                            "The list is bounded; the counts of the values it holds are exact."
                        )
                    ),
                )
            )
    if result.computed_from == "samples":
        notes.append(
            gettext(
                "Computed from the values the Scan kept: no first record, the source was not read."
            )
        )
    return InsightCard(
        id=f"{base}-duplicates",
        family="duplicates",
        title=gettext("Repeated combinations") if result.columns else gettext("Repeated values"),
        column=display,
        fields=fields,
        summary=(
            gettext("No repeated value.")
            if result.unique
            else gettext("{count} values found more than once.").format(
                count=_count(result.repeated.distinct)
            )
        ),
        facts=facts,
        tables=tables,
        notes=notes,
    )


def _stats_row(label: str, rows: int, summary: StatsSummary) -> list[str]:
    median = summary.median
    return [
        label,
        _count(rows),
        _count(summary.count),
        "-" if summary.min is None else shown(summary.min),
        "-" if median is None else _quantile(median)[0].split(" (")[0],
        "-" if summary.mean is None else shown(summary.mean),
        "-" if summary.max is None else shown(summary.max),
    ]


def _stats_card(
    base: str, display: str, fields: list[str], result: StatsResult, hidden: bool
) -> InsightCard:
    excluded = result.excluded
    facts = [
        InsightFact(label=gettext("Rows"), value=_count(result.rows)),
        InsightFact(
            label=gettext("Rows with a category and a number"), value=_count(result.counted)
        ),
    ]
    for label, count in (
        (gettext("Rows without a category"), excluded.category_missing),
        (gettext("Rows without a number"), excluded.value_missing),
        (gettext("Rows with neither"), excluded.both_missing),
    ):
        if count:
            facts.append(InsightFact(label=label, value=_count(count)))
    found = result.association
    explained = gettext("Share of the variance the categories explain")
    if found.epsilon_squared is not None and found.eta_squared is not None:
        facts.append(
            InsightFact(
                label=explained,
                value=num(found.eta_squared, ".1%"),
                note=gettext("{share} once corrected for the number of categories").format(
                    share=num(found.epsilon_squared, ".1%")
                ),
            )
        )
    else:
        facts.append(
            InsightFact(
                label=explained,
                value=gettext("no score: {reason}").format(
                    reason=word(STATS_REASONS, found.reason or "undefined")
                ),
            )
        )
    tables: list[InsightTable] = []
    notes = [
        gettext(
            "An association between two columns, not a cause. Counts are exact; the "
            "minimum, maximum, mean and spread are computed in float64; medians are "
            "estimates between certain bounds."
        )
    ]
    if hidden:
        notes.append(gettext("The categories are withheld by the exposure setting of the column."))
    else:
        classes = result.categories.classes
        ranked = sorted(
            (
                (item.label, group)
                for item, group in zip(classes, result.groups, strict=False)
                if group.rows
            ),
            key=lambda pair: -pair[1].rows,
        )
        rows = [_stats_row(label, group.rows, group) for label, group in ranked]
        tables.append(
            InsightTable(
                caption=gettext("{column} by category").format(column=display),
                kind="estimated",
                headers=[
                    gettext("Category"),
                    gettext("Rows"),
                    gettext("Numbers"),
                    gettext("Minimum"),
                    gettext("Median"),
                    gettext("Mean"),
                    gettext("Maximum"),
                ],
                rows=rows[:MAX_GROUPS],
                code=[0],
                note=(
                    gettext(
                        "The {count} categories with the fewest rows are in the report JSON."
                    ).format(count=len(rows) - MAX_GROUPS)
                    if len(rows) > MAX_GROUPS
                    else None
                ),
            )
        )
    return InsightCard(
        id=f"{base}-categories",
        family="categories",
        title=gettext("Numbers by category"),
        column=display,
        fields=fields,
        summary=gettext("{counted} of {rows} rows.").format(
            counted=_count(result.counted), rows=_count(result.rows)
        ),
        facts=facts,
        tables=tables,
        notes=notes,
    )


def _slice_label(first_record: int, records: int) -> str:
    return gettext("{first} to {last}").format(
        first=_count(first_record), last=_count(first_record + records - 1)
    )


def _association_fact(label: str, found: TableAssociation) -> InsightFact:
    if found.corrected is None:
        why = word(TABLE_REASONS, found.reason or "undefined")
        return InsightFact(label=label, value=gettext("no score: {reason}").format(reason=why))
    return InsightFact(
        label=label,
        value=num(found.corrected, ".2f"),
        note=None if found.stable else gettext("low counts: read it with care"),
    )


def _drift_card(
    base: str, display: str, fields: list[str], result: PositionDriftResult, hidden: bool
) -> InsightCard:
    facts = [
        InsightFact(label=gettext("Records"), value=_count(result.records)),
        InsightFact(label=gettext("Values"), value=_count(result.values)),
        InsightFact(
            label=gettext("Missing"),
            value=f"{_count(result.missing)} ({_share(result.missing, result.records)})",
        ),
    ]
    bars: list[InsightBars] = []
    tables: list[InsightTable] = []
    notes = [
        gettext(
            "The records are cut in ten slices of the same size, in file order. A change "
            "along the file shows that the column was filled or exported differently, "
            "not why."
        )
    ]
    if result.missing:
        facts.append(
            _association_fact(
                gettext("Position and presence of a value (Cramér's V, corrected)"),
                result.missing_association,
            )
        )
        bars.append(
            _bars(
                (
                    (_slice_label(item.first_record, item.records), item.missing)
                    for item in result.slices
                ),
                gettext("Records without a value, by slice of the file (records)"),
                note=gettext(
                    "The slices hold the same number of records, so a bar longer than the "
                    "others is a part of the file that misses more."
                ),
            )
        )
    followed = result.followed
    if followed is not None:
        facts.append(
            InsightFact(label=gettext("Distinct values followed"), value=_count(followed.distinct))
        )
        facts.append(
            _association_fact(
                gettext("Position and value (Cramér's V, corrected)"), followed.association
            )
        )
        if hidden:
            notes.append(gettext("The values are withheld by the exposure setting of the column."))
        else:
            totals = [item.values for item in result.slices]
            headers = [
                gettext("Value"),
                gettext("Count"),
                *(str(number) for number in range(1, len(totals) + 1)),
            ]
            rows = [
                [
                    item.value,
                    _count(item.count),
                    *(
                        num(part / whole, ".1%") if whole else "-"
                        for part, whole in zip(item.counts, totals, strict=True)
                    ),
                ]
                for item in followed.listed
            ]
            if any(followed.other):
                rows.append(
                    [
                        gettext("(others)"),
                        _count(sum(followed.other)),
                        *(
                            num(part / whole, ".1%") if whole else "-"
                            for part, whole in zip(followed.other, totals, strict=True)
                        ),
                    ]
                )
            rows.append(
                [
                    gettext("(first seen here)"),
                    _count(sum(item.new_values or 0 for item in result.slices)),
                    *(_count(item.new_values or 0) for item in result.slices),
                ]
            )
            tables.append(
                InsightTable(
                    caption=gettext(
                        "Share of the values of each slice, from the first to the tenth"
                    ),
                    headers=headers,
                    rows=rows,
                    code=[0],
                    note=(
                        gettext(
                            "The {count} values with the fewest occurrences are summed up "
                            "in (others); the report JSON holds the rest."
                        ).format(count=_count(followed.distinct - len(followed.listed)))
                        if followed.distinct > len(followed.listed)
                        else None
                    ),
                )
            )
    return InsightCard(
        id=f"{base}-drift",
        family="drift",
        title=gettext("Drift along the file"),
        column=display,
        fields=fields,
        summary=gettext("{count} records in ten slices.").format(count=_count(result.records)),
        facts=facts,
        bars=bars,
        tables=tables,
        notes=notes,
    )


def _together(both: int, first: int, second: int) -> float:
    """Of the records that lack a value in either column, the share that lack one in both."""
    union = first + second - both
    return both / union if union else 0.0


def _matrix_card(
    base: str, display: str, fields: list[str], result: MissingMatrixResult
) -> InsightCard:
    facts = [
        InsightFact(
            label=gettext("Records without a value"),
            value=f"{_count(result.missing)} ({_share(result.missing, result.records)})",
        ),
        InsightFact(
            label=gettext("Other columns that miss a value"), value=_count(result.columns - 1)
        ),
        InsightFact(
            label=gettext("Lack one in the same records"),
            value=_count(result.partners),
        ),
    ]
    rows = [
        [
            item.display,
            _count(item.missing),
            _count(item.both),
            _share(item.both, result.missing),
            num(_together(item.both, result.missing, item.missing), ".1%"),
        ]
        for item in result.listed
    ]
    tables = []
    if rows:
        tables.append(
            InsightTable(
                caption=gettext("Also without a value where {column} has none").format(
                    column=display
                ),
                headers=[
                    gettext("Column"),
                    gettext("Missing there"),
                    gettext("Both"),
                    gettext("Of this column's"),
                    gettext("Together"),
                ],
                rows=rows,
                code=[0],
                note=(
                    gettext("{count} more columns are in the report JSON.").format(
                        count=_count(result.partners - len(result.listed))
                    )
                    if result.truncated
                    else None
                ),
            )
        )
    return InsightCard(
        id=f"{base}-missing",
        family="missing",
        title=gettext("Missing together"),
        column=display,
        fields=fields,
        scope="column",
        summary=gettext("{partners} of {others} other columns.").format(
            partners=_count(result.partners), others=_count(result.columns - 1)
        ),
        facts=facts,
        tables=tables,
        notes=[
            gettext(
                "Together is the share of the records that lack a value in either column "
                "where both do. Counts are exact, and show that values go missing together, "
                "not why."
            )
        ],
    )


def _pairs_table(items: list[tuple[str, str, MissingMatrixResult]]) -> InsightTable:
    """The pairs of columns that lack a value together most, each pair once, from
    the partners every column listed."""
    pairs: dict[tuple[str, str], tuple[float, int, str, str, int, int]] = {}
    for field_id, display, result in items:
        for item in result.listed:
            key = tuple(sorted((field_id, item.field)))
            share = _together(item.both, result.missing, item.missing)
            pairs.setdefault(
                (key[0], key[1]),
                (share, item.both, display, item.display, result.missing, item.missing),
            )
    ranked = sorted(pairs.values(), key=lambda pair: (-pair[0], -pair[1], pair[2], pair[3]))
    rows = [
        [name, other, _count(a), _count(b), _count(both), num(share, ".1%")]
        for share, both, name, other, a, b in ranked[:MAX_ROWS]
    ]
    return InsightTable(
        caption=gettext("Pairs of columns that lack a value in the same records"),
        headers=[
            gettext("Column"),
            gettext("With"),
            gettext("Missing"),
            gettext("Missing there"),
            gettext("Both"),
            gettext("Together"),
        ],
        rows=rows,
        code=[0, 1],
        note=(
            gettext("The {count} pairs with the lowest share are in the report JSON.").format(
                count=_count(len(ranked) - len(rows))
            )
            if len(ranked) > len(rows)
            else None
        ),
    )


# The blocks of columns missing together (docs/dev/report/chart-pages.md 6.1). The
# thresholds are to be checked on the CRM case before a release; they are not settings.
BLOCK_SHARE = 0.8
BLOCK_RECORDS = 0.01
MAX_BLOCKS = 5
# The intersections of combinations a search goes through. Every combination of the
# listing holds many columns only in a pathological file; past this bound the blocks
# are those of the intersections found so far, which can miss a block, never invent one.
MAX_INTERSECTIONS = 20_000


@dataclass(frozen=True, slots=True)
class MissingBlock:
    """Columns that go missing together: ``records`` lack all of them, at least
    ``share`` of the records that lack any one of them. ``exact`` is false when the
    listing does not hold every combination, and ``records`` is then a lower bound."""

    fields: tuple[str, ...]
    displays: tuple[str, ...]
    records: int
    share: float
    exact: bool


def missing_blocks(result: MissingPatternsResult) -> list[MissingBlock]:
    """The largest groups of two columns or more that go missing together, by
    decreasing number of records, then document order, ``MAX_BLOCKS`` at most.

    A group is a block when the records that lack every column of it are at least
    ``BLOCK_SHARE`` of the records that lack each one, and at least
    ``BLOCK_RECORDS`` of the records. Every subset of a block is a block, so only
    the maximal ones are named. Read from the listed combinations alone: when the
    result does not list every combination, the counts are lower bounds, which can
    miss a block, never invent one.
    """
    index = {column.field: position for position, column in enumerate(result.columns)}
    missing = [column.missing for column in result.columns]
    floor = BLOCK_RECORDS * result.records
    patterns = [
        (sum(1 << index[field] for field in pattern.columns), pattern.count)
        for pattern in result.listed
        if len(pattern.columns) >= 2
    ]

    def lacking(group: int) -> int:
        return sum(count for combo, count in patterns if combo & group == group)

    def members(group: int) -> list[int]:
        return [position for position in range(len(missing)) if group >> position & 1]

    def is_block(group: int, records: int) -> bool:
        return (
            records > 0
            and records >= floor
            and all(records >= BLOCK_SHARE * missing[position] for position in members(group))
        )

    # A column is in a block only if it is in a block of two: the others are taken
    # out of every combination before the search.
    kept = 0
    tried: set[int] = set()
    for combo, _ in patterns:
        inside = members(combo)
        for place, first in enumerate(inside):
            for second in inside[place + 1 :]:
                pair = 1 << first | 1 << second
                if pair not in tried:
                    tried.add(pair)
                    if is_block(pair, lacking(pair)):
                        kept |= pair
    # A maximal block G is the set of the columns of the intersection C of the
    # combinations that hold G that pass the share at the count of C: so the
    # intersections of the combinations are enough, where growing the groups level by
    # level would go through every subset of a wide block.
    closed: set[int] = set()
    for combo in {combo & kept for combo, _ in patterns}:
        if combo.bit_count() < 2:
            continue
        found = {combo} | {combo & other for other in closed if (combo & other).bit_count() >= 2}
        closed |= found
        if len(closed) > MAX_INTERSECTIONS:
            break
    blocks: dict[int, int] = {}
    for group in closed:
        records = lacking(group)
        chosen = sum(
            1 << position
            for position in members(group)
            if records >= BLOCK_SHARE * missing[position]
        )
        if chosen.bit_count() >= 2 and chosen not in blocks:
            count = lacking(chosen)
            if is_block(chosen, count):
                blocks[chosen] = count
    maximal = [
        group
        for group in blocks
        if not any(other != group and other & group == group for other in blocks)
    ]
    exact = result.complete and result.other_patterns == 0
    ranked = sorted(maximal, key=lambda group: (-blocks[group], members(group)))
    return [
        MissingBlock(
            fields=tuple(result.columns[position].field for position in members(group)),
            displays=tuple(result.columns[position].display for position in members(group)),
            records=blocks[group],
            share=min(blocks[group] / missing[position] for position in members(group)),
            exact=exact,
        )
        for group in ranked[:MAX_BLOCKS]
    ]


# The size of a block said in words, as a whole phrase for each size: how a language
# agrees "all" with a number is not for the code to decide.
_EVERY = {
    2: N_("both"),
    3: N_("all three"),
    4: N_("all four"),
    5: N_("all five"),
    6: N_("all six"),
    7: N_("all seven"),
    8: N_("all eight"),
    9: N_("all nine"),
    10: N_("all ten"),
}
# The marks that stand for the column names while the sentence of a block is written, so
# that the sentence is one message and its names are cut out of it afterwards.
_NAME_MARK = re.compile("\x01(\\d+)\x01")


def block_line(block: MissingBlock) -> InsightLine:
    """The sentence of a block. The share is rounded down: it is a floor."""
    names = block.displays
    size = len(names)
    marks = [f"\x01{position}\x01" for position in range(size)]
    listed = gettext("{head} and {last}").format(head=", ".join(marks[:-1]), last=marks[-1])
    every = gettext(_EVERY[size]) if size in _EVERY else gettext("all {count}").format(count=_count(size))
    share = math.floor(block.share * 1000) / 10
    either = gettext("either of them") if size == 2 else gettext("any one of them")
    sentence = (
        gettext(
            "{names} go missing together: {records} records lack {every}, at least {share} "
            "of the records that lack {either}."
        )
        if block.exact
        else gettext(
            "{names} go missing together: at least {records} records lack {every}, "
            "at least {share} of the records that lack {either}."
        )
    ).format(
        names=listed,
        records=_count(block.records),
        every=every,
        share=num_text(f"{share:.1f}%"),
        either=either,
    )
    parts: list[InsightPart] = []
    cursor = 0
    for found in _NAME_MARK.finditer(sentence):
        if found.start() > cursor:
            parts.append(InsightPart(text=sentence[cursor : found.start()]))
        parts.append(InsightPart(text=names[int(found.group(1))], code=True))
        cursor = found.end()
    if cursor < len(sentence):
        parts.append(InsightPart(text=sentence[cursor:]))
    return InsightLine(parts=parts, kind="exact" if block.exact else "at_least")


def _patterns_table(result: MissingPatternsResult) -> InsightTable:
    """The first combinations of the listing, with their exact counts."""
    names = {column.field: column.display for column in result.columns}
    rows = [
        [
            ", ".join(names[field] for field in pattern.columns),
            _count(len(pattern.columns)),
            _count(pattern.count),
            _share(pattern.count, result.records),
        ]
        for pattern in result.listed[:MAX_ROWS]
    ]
    notes = []
    if len(result.listed) > len(rows):
        notes.append(
            gettext("{count} more combinations are in the report JSON.").format(
                count=_count(len(result.listed) - len(rows))
            )
        )
    if result.other_patterns:
        notes.append(
            gettext(
                "{count} rarer combinations ({records} records) are counted but not listed."
            ).format(count=_count(result.other_patterns), records=_count(result.other_records))
        )
    if not result.complete:
        notes.append(
            gettext(
                "{count} records lack values in combinations found after the tracked ones "
                "(deep.missing.max_patterns), which are not told apart."
            ).format(count=_count(result.untracked))
        )
    return InsightTable(
        caption=gettext("Combinations of columns without a value"),
        headers=[
            gettext("Without a value in"),
            gettext("Columns"),
            gettext("Records"),
            gettext("Share"),
        ],
        rows=rows,
        code=[0],
        note=" ".join(notes) or None,
    )


def _dataset_missing_card(
    base: str,
    items: list[tuple[str, str, MissingMatrixResult]],
    patterns: MissingPatternsResult | None,
) -> InsightCard:
    """One card for the dataset: the blocks of columns that go missing together and
    the combinations when the second pass counted them, then the pairs."""
    tables = []
    notes = []
    lines: list[InsightLine] = []
    facts: list[InsightFact] = []
    if patterns is not None:
        records = patterns.records
        columns = len(patterns.columns)
        lacking = records - patterns.complete_records
        summary = gettext(
            "{lacking} of the {records} records lack a value in at least one of "
            "{columns} columns."
        ).format(lacking=_count(lacking), records=_count(records), columns=_count(columns))
        lines = [block_line(block) for block in missing_blocks(patterns)]
        facts = [
            InsightFact(
                label=gettext("Records with every value"),
                value=f"{_count(patterns.complete_records)} ({_share(patterns.complete_records, records)})",
            ),
            InsightFact(
                label=gettext("Lack at least one"),
                value=f"{_count(lacking)} ({_share(lacking, records)})",
            ),
            InsightFact(
                label=gettext("Combinations"),
                value=_count(patterns.distinct),
                kind="exact" if patterns.complete else "at_least",
            ),
        ]
        tables.append(_patterns_table(patterns))
        notes.append(
            gettext(
                "A record counts in one combination only, the exact set of the columns it "
                "lacks a value in. Counts show that values go missing together, not why."
            )
        )
    else:
        first = items[0][2]
        columns = first.columns
        summary = gettext("{columns} columns lack a value in some of the {records} records.").format(
            columns=_count(columns), records=_count(first.records)
        )
    if items:
        tables.append(_pairs_table(items))
        notes.append(
            gettext(
                "Together is the share of the records that lack a value in either column "
                "where both do. Pairs come from the partners listed for each column, the "
                "ones that lack a value most with it."
            )
        )
    return InsightCard(
        id=f"{base}-missing-pairs" if patterns is None else f"{base}-missing-patterns",
        family="missing",
        title=gettext("Columns missing together"),
        column=gettext("{count} columns").format(count=_count(columns)),
        fields=[],
        scope="dataset",
        summary=summary,
        lines=lines,
        facts=facts,
        tables=tables,
        notes=notes,
    )


def _length_text(low: int, high: int) -> str:
    if low == high:
        return _count(low)
    return gettext("{first} to {last}").format(first=_count(low), last=_count(high))


def _arrays_card(
    base: str, display: str, fields: list[str], result: ArrayProfileResult
) -> InsightCard:
    quantile = {round(item.level * 100): item for item in result.quantiles}
    facts = [
        InsightFact(label=gettext("Arrays"), value=_count(result.arrays)),
        InsightFact(
            label=gettext("Empty arrays"),
            value=f"{_count(result.empty)} ({_share(result.empty, result.arrays)})",
        ),
        InsightFact(label=gettext("Items"), value=_count(result.items)),
        InsightFact(
            label=gettext("Length, shortest to longest"),
            value=_length_text(result.min_length, result.max_length),
        ),
        InsightFact(label=gettext("Length, mean"), value=shown(round(result.mean_length, 2))),
        InsightFact(label=gettext("Length, median"), value=_quantile(quantile[50])[0]),
        InsightFact(
            label=gettext("Length, 5% to 95% of the arrays"),
            value=gettext("{first} to {last}").format(
                first=_quantile(quantile[5])[0], last=_quantile(quantile[95])[0]
            ),
        ),
    ]
    labels = [(_count(item.length),) * 2 for item in result.length_histogram]
    bars = _bars(
        _grouped(labels, [item.count for item in result.length_histogram]),
        gettext("Arrays by length (items)"),
    )
    return InsightCard(
        id=f"{base}-arrays",
        family="structure",
        title=gettext("Lengths of the arrays"),
        column=display,
        fields=fields,
        summary=gettext("{count} arrays, every length counted.").format(count=_count(result.arrays)),
        facts=facts,
        bars=[bars],
        notes=[
            gettext("The lengths are exact; the quantiles follow from the counts of every length.")
        ],
    )


def _keys_text(names: list[str], total: int) -> str:
    """The keys a set lacks, as a line: ``none`` when it lacks no key, and a
    mention of those the list left out."""
    if not total:
        return gettext("none")
    text = ", ".join(names)
    if total > len(names):
        text = gettext("{names} and {count} more").format(
            names=text, count=_count(total - len(names))
        )
    return text


def _structure_card(
    base: str, display: str, fields: list[str], result: StructureResult, root: bool
) -> InsightCard:
    # The words of a card about the records of the file and of a card about the objects of
    # a column are whole messages of their own: a language agrees them with the noun.
    facts = [
        InsightFact(
            label=gettext("Records") if root else gettext("Objects"),
            value=_count(result.objects),
        ),
        InsightFact(label=gettext("Keys"), value=_count(result.keys)),
        InsightFact(label=gettext("Keys in every one"), value=_count(result.always)),
        InsightFact(
            label=gettext("Distinct sets of keys"),
            value=_count(result.distinct),
            kind="exact" if result.complete else "at_least",
            note=(
                None
                if result.complete
                else (
                    gettext("{count} more records have a set that was not tracked")
                    if root
                    else gettext("{count} more objects have a set that was not tracked")
                ).format(count=_count(result.untracked))
            ),
        ),
    ]
    rows = [
        [
            str(number),
            _count(item.count),
            _share(item.count, result.objects),
            _count(item.keys),
            _keys_text(item.absent, item.absent_total),
        ]
        for number, item in enumerate(result.listed, start=1)
    ]
    rest = result.distinct - len(result.listed)
    note = None
    if rest > 0:
        note = (
            gettext("The {rest} other sets, with {count} records, are in the report JSON.")
            if root
            else gettext("The {rest} other sets, with {count} objects, are in the report JSON.")
        ).format(rest=_count(rest), count=_count(result.other_objects))
    if root:
        summary = ngettext(
            "{objects} records in {distinct} set of keys.",
            "{objects} records in {distinct} sets of keys.",
            result.distinct,
        )
        caption = gettext("The most frequent sets of keys (records)")
        unit = gettext("Records")
        explanation = gettext(
            "Each set is counted exactly from its first object. It shows that the "
            "records differ in the keys they have, not why."
        )
    else:
        summary = ngettext(
            "{objects} objects in {distinct} set of keys.",
            "{objects} objects in {distinct} sets of keys.",
            result.distinct,
        )
        caption = gettext("The most frequent sets of keys (objects)")
        unit = gettext("Objects")
        explanation = gettext(
            "Each set is counted exactly from its first object. It shows that the "
            "objects differ in the keys they have, not why."
        )
    return InsightCard(
        id=f"{base}-keys",
        family="structure",
        title=gettext("Sets of keys of the records") if root else gettext("Sets of keys"),
        column=display,
        fields=[] if root else fields,
        scope="dataset" if root else "both",
        summary=summary.format(objects=_count(result.objects), distinct=_count(result.distinct)),
        facts=facts,
        tables=[
            InsightTable(
                caption=caption,
                headers=[
                    gettext("Set"),
                    unit,
                    gettext("Share"),
                    gettext("Keys present"),
                    gettext("Keys missing"),
                ],
                rows=rows,
                code=[4],
                note=note,
            )
        ],
        notes=[explanation],
    )


def _bucket_label(low: int, high: int) -> str:
    if low == high:
        return _count(low)
    return gettext("{first} to {last}").format(first=_count(low), last=_count(high))


def _digit_label(index: int) -> str:
    if index == 0:
        return gettext("none")
    if index == 1:
        return gettext("up to 10%")
    return gettext("over {low}% to {high}%").format(low=(index - 1) * 10, high=index * 10)


def _texts_card(
    base: str, display: str, fields: list[str], result: TextProfileResult
) -> InsightCard:
    facts = [
        InsightFact(label=gettext("Texts"), value=_count(result.texts)),
        InsightFact(label=gettext("Characters"), value=_count(result.characters)),
        InsightFact(
            label=gettext("Words"),
            value=_count(result.words),
            note=gettext("{first} to {last} a text, {mean} on average").format(
                first=_count(result.min_words),
                last=_count(result.max_words),
                mean=shown(round(result.mean_words, 1)),
            ),
        ),
        InsightFact(
            label=gettext("Lines"),
            value=_count(result.lines),
            note=gettext("up to {count} a text").format(count=_count(result.max_lines)),
        ),
        InsightFact(
            label=gettext("Texts on several lines"),
            value=f"{_count(result.multi_line)} ({_share(result.multi_line, result.texts)})",
        ),
        InsightFact(
            label=gettext("Digits"),
            value=gettext("{count} ({share} of the characters)").format(
                count=_count(result.digits), share=num(result.digit_share, ".1%")
            ),
        ),
    ]
    bars = [
        _bars(
            ((_bucket_label(item.low, item.high), item.count) for item in result.word_buckets),
            gettext("Texts by number of words (texts)"),
        ),
        _bars(
            ((_bucket_label(item.low, item.high), item.count) for item in result.line_buckets),
            gettext("Texts by number of lines (texts)"),
        ),
        _bars(
            (
                (_digit_label(index), count)
                for index, count in enumerate(result.digit_buckets)
                if count
            ),
            gettext("Texts by share of digits (texts)"),
        ),
    ]
    return InsightCard(
        id=f"{base}-texts",
        family="texts",
        title=gettext("Words, lines and digits"),
        column=display,
        fields=fields,
        summary=gettext("{count} texts, each read once and forgotten.").format(
            count=_count(result.texts)
        ),
        facts=facts,
        bars=bars,
        notes=[
            gettext(
                "A word is a run of characters that are not white space, a line is one that "
                "splitting at line breaks gives, and a digit is a decimal digit of Unicode. "
                "The counts are exact, on the original texts."
            )
        ],
    )


def _fingerprint_card(
    base: str,
    display: str,
    fields: list[str],
    result: FingerprintResult,
    hidden: bool,
) -> InsightCard:
    facts = [
        InsightFact(label=gettext("Values"), value=_count(result.values)),
        InsightFact(
            label=gettext("Distinct values"),
            value=_count(result.distinct),
            kind="fingerprint",
            note=gettext("told apart by a 128-bit fingerprint, not by comparing the texts"),
        ),
        InsightFact(
            label=gettext("Found more than once"),
            value=gettext("{distinct} distinct, {occurrences} occurrences ({share})").format(
                distinct=_count(result.repeated),
                occurrences=_count(result.repeated_occurrences),
                share=_share(result.repeated_occurrences, result.values),
            ),
        ),
    ]
    tables = []
    notes = [
        gettext(
            "Two different texts are taken for one only if their {bits}-bit digests "
            "({algorithm}) collide. A digest is the one the Scan gives its long texts, "
            "so a listed digest can be found among the entries of its sample."
        ).format(bits=result.bits, algorithm=result.algorithm)
    ]
    if hidden:
        notes.append(gettext("The digests are withheld by the exposure setting of the column."))
    elif result.listed:
        tables.append(
            InsightTable(
                caption=gettext("The texts found most often, by digest"),
                kind="fingerprint",
                headers=[
                    gettext("Digest"),
                    gettext("Occurrences"),
                    gettext("Share of the values"),
                ],
                rows=[
                    [
                        f"{item.digest[:16]}...",
                        _count(item.count),
                        _share(item.count, result.values),
                    ]
                    for item in result.listed
                ],
                code=[0],
                note=(
                    gettext("{count} more are in the report JSON.").format(
                        count=_count(result.repeated - len(result.listed))
                    )
                    if result.truncated
                    else None
                ),
            )
        )
    return InsightCard(
        id=f"{base}-fingerprints",
        family="texts",
        title=gettext("Distinct long texts"),
        column=display,
        fields=fields,
        summary=(
            gettext("Every text is different.")
            if result.unique
            else gettext("{count} occurrences repeat an earlier text.").format(
                count=_count(result.redundant)
            )
        ),
        facts=facts,
        tables=tables,
        notes=notes,
    )


def _is_form(text: str) -> bool:
    """Whether a text is a mask: masking it changes nothing. A text of the data
    is not, so a document edited to carry values is not printed."""
    return mask(text) == text


def is_valid_forms_result(result: FormsResult) -> bool:
    """Whether ``result`` lists only valid masks and allowed detector classes."""
    classes = result.classes
    if not all(_is_form(item.form) for item in result.listed):
        return False
    allowed = _CLASSES.get(classes.detector, ()) if classes is not None else ()
    return classes is None or all(item.form in allowed for item in classes.listed)


def _forms_card(
    base: str, display: str, fields: list[str], result: FormsResult
) -> InsightCard | None:
    if not is_valid_forms_result(result):
        return None
    classes = result.classes
    facts = [
        InsightFact(label=gettext("Values"), value=_count(result.values)),
        InsightFact(
            label=gettext("Distinct masks"),
            value=_count(result.forms),
            kind="exact" if result.complete else "at_least",
        ),
        InsightFact(
            label=gettext("Masks of fewer than {count} values").format(count=result.min_count),
            value=gettext("{count} ({values} values)").format(
                count=_count(result.other_forms), values=_count(result.other_values)
            ),
        ),
    ]
    tables = [
        InsightTable(
            caption=gettext("Masks of the values (values)"),
            headers=[gettext("Mask"), gettext("Values"), gettext("Share")],
            rows=[
                [item.form, _count(item.count), _share(item.count, result.values)]
                for item in result.listed
            ],
            code=[0],
            note=gettext(
                "A letter is shown as a or A and a digit as 9: the values themselves are "
                "never listed."
            ),
        )
    ]
    if classes is not None:
        rows = [
            [item.form, _count(item.count), _share(item.count, result.values)]
            for item in classes.listed
        ]
        if classes.other:
            rows.append(
                [gettext("(others)"), _count(classes.other), _share(classes.other, result.values)]
            )
        if classes.unclassified:
            rows.append(
                [
                    gettext("(not read)"),
                    _count(classes.unclassified),
                    _share(classes.unclassified, result.values),
                ]
            )
        tables.append(
            InsightTable(
                caption=gettext("Values by class ({what})").format(
                    what=word(CLASS_WORDS, classes.detector)
                ),
                headers=[gettext("Class"), gettext("Values"), gettext("Share")],
                rows=rows,
                code=[0],
                note=gettext(
                    "A class that fewer than {count} values take is summed up in (others)."
                ).format(count=_count(result.min_count)),
            )
        )
    return InsightCard(
        id=f"{base}-forms",
        family="forms",
        title=gettext("Masks and classes"),
        column=display,
        fields=fields,
        summary=gettext("{count} masks, no value listed.").format(count=_count(result.forms)),
        facts=facts,
        tables=tables,
        notes=[
            gettext(
                "Counts are exact. No figure is given about fewer than {count} values: a mask "
                "or a class below that is summed up with the others."
            ).format(count=_count(result.min_count))
        ],
    )


def _card_of(
    item_id: str,
    display: str,
    fields: list[str],
    result: AnalysisOutput,
    hidden: bool,
    *,
    root: bool = False,
    mode: str | None = None,
) -> InsightCard | None:
    if isinstance(result, MeasureResult):
        return _measures_card(item_id, display, fields, result, hidden)
    if isinstance(result, ShapeResult):
        return _shape_card(item_id, display, fields, result)
    if isinstance(result, PartsResult):
        return _parts_card(item_id, display, fields, result)
    if isinstance(result, ResidualResult):
        return _residuals_card(item_id, display, fields, result, hidden)
    if isinstance(result, DuplicateResult | DuplicatesLimited):
        return _duplicates_card(item_id, display, fields, result, hidden)
    if isinstance(result, StatsResult):
        return _stats_card(item_id, display, fields, result, hidden)
    if isinstance(result, PositionDriftResult):
        return _drift_card(item_id, display, fields, result, hidden)
    if isinstance(result, MissingMatrixResult):
        return _matrix_card(item_id, display, fields, result)
    if isinstance(result, ArrayProfileResult):
        return _arrays_card(item_id, display, fields, result)
    if isinstance(result, StructureResult):
        return _structure_card(item_id, display, fields, result, root)
    if isinstance(result, TextProfileResult):
        return _texts_card(item_id, display, fields, result)
    if isinstance(result, CharacterProfileResult):
        # The character map of the column page shows it.
        return None
    if isinstance(result, FingerprintResult):
        return _fingerprint_card(item_id, display, fields, result, hidden)
    if isinstance(result, FormsResult):
        # A field that hides its values has no mask either (decision O61).
        return None if mode == "hide" else _forms_card(item_id, display, fields, result)
    return None


def dataset_insights(
    analyses: AnalysesBlock | None,
    dataset: str,
    exposure: Mapping[str, str | None],
    displays: Mapping[str, str] | None = None,
) -> list[InsightCard]:
    """The cards of the second pass for one dataset, grouped by family in the
    order of ``FAMILY_ORDER``, then in the order of the columns. ``exposure``
    maps a field id to its exposure setting."""
    if analyses is None or analyses.deep is None:
        return []
    cards: list[InsightCard] = []
    matrices: list[tuple[str, str, MissingMatrixResult]] = []
    patterns: MissingPatternsResult | None = None
    for item in analyses.deep.analyses:
        if item.dataset != dataset or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        fields = [item.field] + ([item.partner] if item.partner else [])
        hidden = any(exposure.get(field) in _HIDDEN for field in fields)
        result = item.result
        if isinstance(result, MissingPatternsResult):
            # Its members are never withheld (matrix_members); a report whose exposure
            # withholds one since names no combination.
            if not any(exposure.get(column.field) in _HIDDEN for column in result.columns):
                patterns = result
            continue
        if isinstance(result, MissingMatrixResult):
            # A withheld column is named by no pair, whichever side it is on.
            if hidden:
                continue
            result = result.model_copy(
                update={
                    "listed": [
                        partner
                        for partner in result.listed
                        if exposure.get(partner.field) not in _HIDDEN
                    ]
                }
            )
            matrices.append((item.field, item.display, result))
        card = _card_of(
            f"i-{len(cards) + 1}-{item.analyzer.replace('_', '-')}",
            pair_display(item, displays),
            fields,
            result,
            hidden,
            root=item.field == ROOT_FIELD,
            mode=exposure.get(item.field),
        )
        if card is not None:
            cards.append(card)
    if matrices or patterns is not None:
        cards.append(_dataset_missing_card(f"i-{len(cards) + 1}", matrices, patterns))
    order = {family: index for index, family in enumerate(FAMILY_ORDER)}
    return sorted(cards, key=lambda card: order[card.family])


def shown_cards(cards: list[InsightCard], per_family: int) -> list[InsightCard]:
    """The cards the dataset panel prints: ``per_family`` at most of each family,
    so that a family with many columns does not push the others out."""
    taken: dict[str, int] = defaultdict(int)
    kept = []
    for card in cards:
        taken[card.family] += 1
        if taken[card.family] <= per_family:
            kept.append(card)
    return kept


_EMPTY_PERIODS = {
    "day": N_("Empty days between the first and the last date"),
    "month": N_("Empty months between the first and the last date"),
    "year": N_("Empty years between the first and the last date"),
}


def scan_insight(
    field: FieldResult,
    display: str,
    field_id: str,
    periods: PeriodCounts | None,
    hidden: bool,
) -> InsightCard | None:
    """The measures the report derives from the Scan for one column (lengths,
    tail of the frequencies, dominant unit, decades, empty periods); ``None``
    when the Scan holds none of them. They are exact, or said to be bounded."""
    facts: list[InsightFact] = []
    spread = length_spread(field)
    if spread is not None and spread.q25 != spread.q75:
        facts.append(
            InsightFact(
                label=gettext("Lengths, quartiles"),
                value=gettext("{first}, {second}, {third} characters").format(
                    first=spread.q25, second=spread.median, third=spread.q75
                ),
                note=gettext("interquartile range {range}").format(range=spread.iqr),
            )
        )
    tail = frequency_tail(field)
    if tail is not None:
        facts.append(
            InsightFact(
                label=gettext("Values outside the listed frequencies"),
                value=gettext("{count} of {total} ({share})").format(
                    count=_count(tail.values), total=_count(tail.of), share=_share(tail.values, tail.of)
                ),
            )
        )
    dominant = None if hidden else dominant_share(field)
    if dominant is not None:
        kind: InsightKind = "exact" if dominant.exact else "at_least"
        facts.append(
            InsightFact(
                label=gettext(
                    _DOMINANT_MARKER["quantity" if dominant.detector == "quantity" else "currency"]
                ),
                value=gettext("{value}: {count} of {total}").format(
                    value=dominant.value, count=_count(dominant.count), total=_count(dominant.total)
                ),
                kind=kind,
                note=None if dominant.exact else gettext("the listing of the detector was cut"),
            )
        )
    tens = decades(field)
    if tens:
        facts.append(
            InsightFact(
                label=gettext("Dates by decade"),
                value=", ".join(
                    gettext("{decade}s {count}").format(decade=item.decade, count=_count(item.count))
                    for item in tens[:8]
                )
                + (", ..." if len(tens) > 8 else ""),
            )
        )
    if periods is not None:
        gaps = empty_periods(periods.granularity, [item.period for item in periods.periods])
        if gaps is not None:
            facts.append(
                InsightFact(
                    label=word(_EMPTY_PERIODS, periods.granularity),
                    value=gettext("{empty} of {periods}").format(
                        empty=_count(gaps.empty), periods=_count(gaps.periods)
                    ),
                    note=(
                        gettext("longest run {count}, {first} to {last}").format(
                            count=_count(gaps.longest), first=gaps.longest_from, last=gaps.longest_to
                        )
                        if gaps.longest
                        else None
                    ),
                )
            )
    if not facts:
        return None
    return InsightCard(
        id=f"s-{field_id}",
        family="scan",
        title=gettext("Read from the Scan"),
        column=display,
        fields=[field_id],
        source="scan",
        summary=gettext("Derived from the Scan, without reading the source again."),
        facts=facts,
    )
