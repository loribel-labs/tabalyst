# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numeric dashboard of a Tabalyst Insights column page: key figures, histograms,
numbers by category and detailed tables, read from the second pass of the profile.

Pure: no file, no source (``docs/dev/insights/design.md`` 4.4). The tables hold every
figure; ``data`` is what ``static/insights.js`` draws, nothing more.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeVar

from tabalyst.i18n import N_, NC_, gettext, num, pgettext
from tabalyst.models import ReportProfile
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.secondpass.models import (
    BinnedHistogram,
    DateStatsResult,
    DenseHistogram,
    ShapeResult,
    StatsResult,
)

if TYPE_CHECKING:
    from tabalyst.insights_timeline import Timeline
    from tabalyst.scanner.models import FieldResult

# Categories a page offers, ranked by the share of the variance they explain.
MAX_DIMENSIONS = 6

_HIDDEN = {"mask", "hide"}
HISTOGRAM_TITLES = {
    "linear": N_("Equal widths"),
    "log": N_("Logarithmic"),
    "equal_count": N_("Equal counts (quantiles)"),
}
HISTOGRAM_NOTES = {
    "linear": N_("Every class has the same width: the bulk and the long tail of the values."),
    "log": N_("Every class spans the same ratio: the shape of values that grow by factors."),
    "equal_count": N_(
        "The bounds are quantiles of the Scan's samples: classes narrow where the values crowd."
    ),
}


T = TypeVar("T")

# Ladders whose order is not alphabetical: a category column made of their words is
# listed in that order. Lower case; the first ladder that holds every label wins.
_LADDERS: tuple[tuple[str, ...], ...] = (
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"),
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
    ("janvier", "fevrier", "février", "mars", "avril", "mai", "juin", "juillet", "aout", "août", "septembre", "octobre", "novembre", "decembre", "décembre"),
    ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"),
    ("mon", "tue", "wed", "thu", "fri", "sat", "sun"),
    ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"),
    ("xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl"),
    ("very low", "low", "medium", "high", "very high"),
    ("none", "low", "medium", "high", "critical"),
    ("small", "medium", "large"),
    ("bronze", "silver", "gold", "platinum"),
)
_LEADING_NUMBER = re.compile(r"^\s*[<>≤≥~+-]*\s*(-?\d[\d\s,]*(?:\.\d+)?)")


def _rank(label: str) -> float | None:
    """The number a label starts with (``1-10``, ``1001+``, ``< 5``, ``12 months``)."""
    found = _LEADING_NUMBER.match(label)
    if found is None:
        return None
    try:
        return float(re.sub(r"[\s,]", "", found.group(1)))
    except ValueError:
        return None


def _alphabetical(text: str) -> list[tuple[int, float, str]]:
    """A key that sorts without case and reads the digits as numbers (``GPU 2`` before
    ``GPU 10``)."""
    return [
        (0, float(part), "") if part.isdigit() else (1, 0.0, part.casefold())
        for part in re.split(r"(\d+)", text)
        if part
    ]


def natural_order(items: list[T], label: Callable[[T], str], named: Callable[[T], bool]) -> list[T]:
    """``items`` in the order their labels imply when they have one: by the number each
    starts with (``1-10`` before ``11-50`` before ``1001+``), or along a known ladder
    (months, weekdays, sizes, levels). Without one, alphabetically, digits read as numbers.
    The class of everything else (``named`` false) always goes last."""
    named_items = [item for item in items if named(item)]
    rest = [item for item in items if not named(item)]
    if len(named_items) < 2:
        return items
    alphabetical = sorted(named_items, key=lambda item: _alphabetical(label(item))) + rest
    ranks = [_rank(label(item)) for item in named_items]
    if all(rank is not None for rank in ranks):
        order = sorted(range(len(named_items)), key=lambda i: (ranks[i], i))  # type: ignore[type-var]
        return [named_items[i] for i in order] + rest
    lowered = [label(item).strip().lower() for item in named_items]
    for ladder in _LADDERS:
        if all(text in ladder for text in lowered):
            order = sorted(range(len(named_items)), key=lambda i: ladder.index(lowered[i]))
            return [named_items[i] for i in order] + rest
    return alphabetical


def number(value: float | None, places: int = 2) -> str:
    """A figure as the pages print it: integers with thousands separators, other
    numbers with ``places`` decimals; ``-`` when absent."""
    if value is None:
        return "-"
    if isinstance(value, int) or float(value).is_integer() and abs(value) >= 1000:
        return num(round(value))
    return num(value, f",.{places}f")


def compact(value: float | None) -> str:
    """A figure shortened for a key figure (``12.3 M``)."""
    if value is None:
        return "-"
    size = abs(value)
    for step, suffix in (
        (1e12, NC_("compact", " T")),
        (1e9, NC_("compact", " B")),
        (1e6, NC_("compact", " M")),
        (1e3, NC_("compact", " k")),
    ):
        if size >= step:
            return num(value / step, ",.2f") + pgettext("compact", suffix)
    return number(value)


def _share(part: float, whole: float, places: int = 1) -> str:
    return num(part / whole, f".{places}%") if whole else num(0, ".0%")


@dataclass(frozen=True, slots=True)
class Kpi:
    """A key figure: its label, its value and the line that qualifies it."""

    label: str
    value: str
    sub: str
    attn: bool = False


@dataclass(frozen=True, slots=True)
class BinRow:
    """A class of a histogram, as its table prints it."""

    index: int
    low: str
    high: str
    width: str
    count: str
    share: str
    cumulative: str


@dataclass(frozen=True, slots=True)
class HistogramView:
    """One histogram of the column: the key of its strategy, its table and the
    bounds of its estimated quantiles."""

    key: str
    title: str
    note: str
    count: int
    rows: list[BinRow]
    quantiles: list[tuple[str, str]]


@dataclass(frozen=True, slots=True)
class GroupRow:
    """The numbers of one category."""

    label: str
    rows: str
    count: str
    missing: str
    total: str
    mean: str
    median: str
    low: str
    high: str
    share: str


@dataclass(frozen=True, slots=True)
class Dimension:
    """A category column against the numbers of the column, with what the categories
    explain and the rows left out."""

    field: str
    display: str
    counted: int
    rows: int
    eta: str
    epsilon: str
    left_out: list[tuple[str, str]]
    groups: list[GroupRow]


@dataclass(frozen=True, slots=True)
class NumericDashboard:
    """What the numeric sections of a column page print and draw."""

    kpis: list[Kpi]
    histograms: list[HistogramView]
    dimensions: list[Dimension]
    facts: list[tuple[str, str]]
    data: dict[str, object] = field(default_factory=dict)
    timelines: list[Timeline] = field(default_factory=list)


def _bins(result: BinnedHistogram | DenseHistogram) -> list[tuple[float, float, int]]:
    if isinstance(result, DenseHistogram):
        return [(item.value, item.value + 1, item.count) for item in result.values]
    return [
        (float(result.edges[i]), float(result.edges[i + 1]), int(result.counts[i]))
        for i in range(min(len(result.counts), len(result.edges) - 1))
    ]


def _histogram_view(
    key: str, result: BinnedHistogram | DenseHistogram
) -> tuple[HistogramView, dict[str, object]]:
    bins = _bins(result)
    total = sum(count for _, _, count in bins)
    cumulative = 0
    rows = []
    for index, (low, high, count) in enumerate(bins, start=1):
        cumulative += count
        rows.append(
            BinRow(
                index=index,
                low=number(low),
                high=number(high),
                width=number(high - low),
                count=num(count),
                share=_share(count, total, 2),
                cumulative=_share(cumulative, total, 2),
            )
        )
    quantiles = [
        (f"P{round(item.level * 100):02d}", number(item.value))
        for item in result.quantiles
    ]
    view = HistogramView(
        key=key,
        title=gettext(HISTOGRAM_TITLES[key]),
        note=gettext(HISTOGRAM_NOTES[key]),
        count=total,
        rows=rows,
        quantiles=quantiles,
    )
    payload: dict[str, object] = {"bins": [[low, high, count] for low, high, count in bins]}
    return view, payload


def _kpis(column: ColumnView, shape: ShapeResult | None) -> tuple[list[Kpi], list[tuple[str, str]]]:
    field_result = column.field
    present = field_result.values.count
    rows = field_result.occurrences
    missing = field_result.missing.count
    stats = field_result.numeric.value if field_result.numeric.status == "complete" else None
    kpis: list[Kpi] = []
    facts: list[tuple[str, str]] = []
    if stats is not None:
        median = stats.median
        median_value = median.value if getattr(median, "status", "") == "complete" else None
        kpis.append(
            Kpi(
                gettext("Total"),
                compact(stats.sum),
                gettext("{total} over {count} values").format(total=number(stats.sum), count=num(present)),
            )
        )
        deviation = number(stats.population_std)
        if median_value and median_value > 0:
            sub = gettext("Standard deviation {deviation} · mean / median {ratio}×").format(
                deviation=deviation, ratio=num(stats.mean / median_value, ".2f")
            )
        else:
            sub = gettext("Standard deviation {deviation}").format(deviation=deviation)
        kpis.append(
            Kpi(
                gettext("Mean and median"),
                f"{number(stats.mean)} / {number(median_value)}",
                sub,
            )
        )
        facts += [
            (gettext("Minimum"), number(stats.min)),
            (gettext("Maximum"), number(stats.max)),
            (gettext("Positive"), num(stats.positive)),
            (gettext("Negative"), num(stats.negative)),
            (gettext("Zero"), num(stats.zero)),
        ]
    if shape is not None:
        tukey = shape.tukey
        kpis.append(
            Kpi(
                gettext("Quartiles"),
                gettext("{low} to {high}").format(low=number(tukey.q1.value), high=number(tukey.q3.value)),
                gettext("Interquartile range {value}").format(value=number(tukey.iqr)),
            )
        )
        mild = next((fence for fence in tukey.fences if fence.factor == 1.5), None)
        far = next((fence for fence in tukey.fences if fence.factor == 3.0), None)
        skew = shape.moments.skewness
        if mild is not None:
            beyond = mild.above.certain
            far_text = (
                gettext(" · {count} beyond 3×").format(count=num(far.above.certain))
                if far is not None
                else ""
            )
            skew_text = gettext(" · skewness {value}").format(value=num(skew, ".2f")) if skew is not None else ""
            kpis.append(
                Kpi(
                    gettext("High outliers"),
                    num(beyond),
                    gettext("{share} above {limit} (1.5× IQR)").format(
                        share=_share(beyond, present, 2), limit=number(mild.high)
                    )
                    + far_text
                    + skew_text,
                    attn=beyond > 0,
                )
            )
        if shape.moments.excess_kurtosis is not None:
            facts.append((gettext("Excess kurtosis"), num(shape.moments.excess_kurtosis, ".3f")))
        if skew is not None:
            facts.append((gettext("Skewness"), num(skew, ".3f")))
        if shape.scale.places:
            facts.append((gettext("Decimals, at most"), num(shape.scale.max_places, "")))
    kpis.append(
        Kpi(
            gettext("Completeness"),
            _share(present, rows, 2),
            gettext("{filled} filled · {missing} missing").format(filled=num(present), missing=num(missing)),
            attn=bool(missing),
        )
    )
    distinct = column.distinct
    if distinct.kind == "exact" and distinct.value is not None:
        kpis.append(
            Kpi(
                gettext("Distinct values"),
                num(distinct.value),
                gettext("{share} of the values").format(share=_share(distinct.value, present)),
            )
        )
    return kpis, facts


def value_classes(field: FieldResult | None, edges: Sequence[float]) -> list[str | None] | None:
    """The label of each bin by the values of the number it holds (``None`` for an
    empty bin), when the Scan lists every value and there are fewer values than bins:
    a rating from 3.0 to 5.0 by tenths then reads value by value, not as 50 classes of
    which most are empty. ``None`` when the values are not all listed, are too many, or
    one of them does not read as a plain number (a decimal comma, a thousands
    separator: the page has no reader of the conventions of the source), and the bins
    stay as they are."""
    if field is None or field.values.frequencies.status != "complete" or len(edges) < 2:
        return None
    frequencies = field.values.frequencies.value
    bins = len(edges) - 1
    if frequencies.truncated or not frequencies.listed or len(frequencies.listed) > bins:
        return None
    found: list[tuple[float, str]] = []
    for entry in frequencies.listed:
        try:
            found.append((float(entry.value), entry.value))
        except ValueError:
            return None
    held: list[list[str]] = [[] for _ in range(bins)]
    for value, text in sorted(found):
        if not edges[0] <= value <= edges[-1]:
            return None
        # The last bin is closed on the right: the maximum belongs to it.
        held[min(bisect_right(edges, value) - 1, bins - 1)].append(text)
    return [
        None if not texts else texts[0] if len(texts) == 1 else gettext("{low} to {high}").format(low=texts[0], high=texts[-1])
        for texts in held
    ]


def dimension_views(
    entries: Sequence[tuple[StatsResult, str, str]],
    number_of: Callable[[str], FieldResult | None] = lambda _id: None,
) -> tuple[list[Dimension], list[dict[str, object]]]:
    """The ``category_stats`` results as dimensions of the page, the ones that explain
    most of the variance first. Each entry is a result with the id and the name of the
    column the page crosses with its own: the category column on a numeric page, the
    numeric column on a category page. The caller has dropped the hidden ones.
    ``number_of`` gives the Scan of the numeric column of an entry from that id, for
    the labels of ``value_classes``."""
    ranked = sorted(
        entries, key=lambda entry: -(entry[0].association.eta_squared or 0.0)
    )[:MAX_DIMENSIONS]
    views: list[Dimension] = []
    payload: list[dict[str, object]] = []
    for result, other_id, other_name in ranked:
        groups = [
            (item, group)
            for item, group in zip(result.categories.classes, result.groups, strict=False)
            if group.count
        ]
        # Every group of the result: the chart can be zoomed on a range of them.
        groups.sort(key=lambda pair: -pair[1].count)
        shown = natural_order(groups, lambda pair: pair[0].label, lambda pair: pair[0].kind == "value")
        found = result.association
        excluded = result.excluded
        left_out = [
            (label, num(count))
            for label, count in (
                (gettext("Rows without a category"), excluded.category_missing),
                (gettext("Rows without a number"), excluded.value_missing),
                (gettext("Rows with neither"), excluded.both_missing),
            )
            if count
        ]
        views.append(
            Dimension(
                field=other_id,
                display=other_name,
                counted=result.counted,
                rows=result.rows,
                eta="-" if found.eta_squared is None else num(found.eta_squared, ".1%"),
                epsilon="-" if found.epsilon_squared is None else num(found.epsilon_squared, ".1%"),
                left_out=left_out,
                groups=[
                    GroupRow(
                        label=item.label,
                        rows=num(group.rows),
                        count=num(group.count),
                        missing=num(group.value_missing),
                        total=number(group.sum),
                        mean=number(group.mean),
                        median="-" if group.median is None else number(group.median.value),
                        low=number(group.min),
                        high=number(group.max),
                        share=_share(group.count, result.counted),
                    )
                    for item, group in shown
                ],
            )
        )
        payload.append(
            {
                "display": other_name,
                "eta": found.eta_squared,
                "epsilon": found.epsilon_squared,
                "counted": result.counted,
                "edges": [float(edge) for edge in result.bins.edges],
                "values": value_classes(
                    number_of(other_id), [float(edge) for edge in result.bins.edges]
                ),
                "groups": [
                    {
                        "label": item.label,
                        "kind": item.kind,
                        "count": group.count,
                        "sum": group.sum,
                        "mean": group.mean,
                        "median": None if group.median is None else group.median.value,
                        "min": group.min,
                        "max": group.max,
                        "counts": list(group.counts),
                    }
                    for item, group in shown
                ],
            }
        )
    return views, payload


def numeric_dashboard(
    profile: ReportProfile, dataset: DatasetView, column: ColumnView
) -> NumericDashboard | None:
    """The numeric sections of ``column``, or ``None`` when the column is not
    numeric, hides its values or has no histogram: the second pass counted none.

    The dates and the categories come from the same dataset; a column that
    masks or hides its values is never drawn, whichever side of a pair it is on.
    """
    histogram = column.deep.histogram
    deep = profile.analyses.deep if profile.analyses is not None else None
    if histogram is None or deep is None or column.exposure in _HIDDEN:
        return None
    exposure = {other.id: other.exposure for other in dataset.columns}
    shape: ShapeResult | None = None
    stats: list[tuple[StatsResult, str, str]] = []
    dated: list[tuple[DateStatsResult, str, str]] = []
    for item in deep.analyses:
        if item.dataset != dataset.id or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        result = item.result
        if isinstance(result, ShapeResult) and item.field == column.id:
            shape = result
        elif (
            isinstance(result, StatsResult)
            and item.partner == column.id
            and exposure.get(result.categories.field) not in _HIDDEN
        ):
            stats.append((result, result.categories.field, result.categories.display))
        elif (
            isinstance(result, DateStatsResult)
            and item.partner == column.id
            and exposure.get(result.date) not in _HIDDEN
        ):
            dated.append((result, result.date, result.date_display))
    kpis, facts = _kpis(column, shape)
    views: list[HistogramView] = []
    drawn: dict[str, object] = {}
    marks: dict[str, object] = {}
    candidates: list[tuple[str, BinnedHistogram | DenseHistogram | None]] = [
        ("linear", histogram),
        ("log", shape.log if shape is not None else None),
        ("equal_count", shape.equal_count if shape is not None else None),
    ]
    for key, counted in candidates:
        if counted is None:
            continue
        view, payload = _histogram_view(key, counted)
        views.append(view)
        drawn[key] = payload
    stats_summary = column.field.numeric.value if column.field.numeric.status == "complete" else None
    if stats_summary is not None:
        marks["mean"] = stats_summary.mean
        median = stats_summary.median
        marks["median"] = median.value if getattr(median, "status", "") == "complete" else None
    if shape is not None:
        marks["q1"] = shape.tukey.q1.value
        marks["q3"] = shape.tukey.q3.value
        marks["fences"] = [
            {"factor": fence.factor, "high": fence.high, "above": fence.above.certain}
            for fence in shape.tukey.fences
        ]
    marks["min"] = None if stats_summary is None else stats_summary.min
    marks["max"] = None if stats_summary is None else stats_summary.max
    dimensions, dimension_data = dimension_views(stats, lambda _id: column.field)
    # The timelines reuse the formatting of this module, which imports them late.
    from tabalyst.insights_timeline import timeline_views

    timelines, timeline_data = timeline_views(dated)
    data: dict[str, object] = {
        "name": column.name,
        "present": column.field.values.count,
        "histograms": drawn,
        "marks": marks,
        "dimensions": dimension_data,
        "timelines": timeline_data,
    }
    return NumericDashboard(
        kpis=kpis,
        histograms=views,
        dimensions=dimensions,
        facts=facts,
        data=data,
        timelines=timelines,
    )
