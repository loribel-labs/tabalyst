# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Build ``DatasetProfile.understand``: the neutral overview, the composition, the
highlights and the preview of a dataset, computed once with the report (contract
``docs/dev/report/understand.md`` 4 and 5).

Thresholds of the highlights: at most ``MAX_HIGHLIGHTS`` items, the first
``SHOWN_HIGHLIGHTS`` shown, ``MAX_EQUIVALENCES`` of ``equivalent_columns`` before the
further candidates; ``category_concentration`` reads an
enum with ``CONCENTRATION_DISTINCT`` distinct values and complete frequencies whose two
most frequent values cover at least ``CONCENTRATION_SHARE`` of its present values."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import get_args

from tabalyst.models import AnalysesBlock, ColumnProfile, DatasetProfile
from tabalyst.report_understand_models import (
    CompositionFamily,
    CompositionType,
    DatasetUnderstand,
    Distribution,
    DistributionBar,
    DistributionOther,
    DuplicateRecords,
    Highlight,
    HighlightAccuracy,
    HighlightCode,
    HighlightParam,
    HighlightTarget,
    SkippedDistribution,
    TechnicalCount,
    TechnicalType,
    UnderstandComposition,
    UnderstandDistributions,
    UnderstandHighlights,
    UnderstandOverview,
    UnderstandPreview,
    WithheldHighlight,
)
from tabalyst.report_views import DatasetView
from tabalyst.scanner.classify.catalog import FAMILIES
from tabalyst.scanner.models import SourceInfo
from tabalyst.scanner.secondpass.models import BinnedHistogram, DenseHistogram

# The identity of the rules of this module; a change of an order or a threshold bumps it.
RULE_VERSION = 2
# The rows the Data preview shows before "Show more".
PREVIEW_ROWS = 5
# The formats whose dataset is the whole file, so that the file size describes it.
WHOLE_FILE_FORMATS = frozenset({"csv", "jsonl"})
# The decimals of every share of the block, and the least share that is not 0.
SHARE_DECIMALS = 6
SHARE_STEP = 10**-SHARE_DECIMALS
# Data highlights (contract 5).
MAX_HIGHLIGHTS = 16
SHOWN_HIGHLIGHTS = 8
GLANCE_HIGHLIGHTS = 6
MAX_EQUIVALENCES = 2
CONCENTRATION_DISTINCT = range(3, 51)
CONCENTRATION_SHARE = 0.5
# The numeric types read as a measure before a plain integer, which is as often a
# code or a count (a street number, a status code).
MEASURE_TYPES = ("currency", "quantity", "percentage", "number")
# Key distributions (contract 6).
MAX_DISTRIBUTIONS = 12
# The charts the page shows before "Show more" (Gregory, U5).
SHOWN_DISTRIBUTIONS = 6
MAX_CATEGORY_DISTRIBUTIONS = 2
CATEGORY_BARS = 5
MAX_BINS = 12
MAX_YEARS = 30
# The codes of the highlights, in the order they are evaluated and printed.
HIGHLIGHT_CODES: tuple[str, ...] = get_args(HighlightCode)
# The readings of an identifier that make it a key of the records.
RECORD_KEYS = (
    "raw_unique",
    "unique_after_row_deduplication",
    "unique_among_present_ids",
)

_FAMILY_ORDER = {family.code: index for index, family in enumerate(FAMILIES)}
_TYPE_ORDER = {
    (family.code, code): index
    for family in FAMILIES
    for index, code in enumerate(family.types)
}


def _share(part: int, whole: int) -> float:
    """``part / whole`` with ``SHARE_DECIMALS`` decimals, never rounded to 0 or 1 when
    it is neither: 0.99996 rounded to 1.0 printed "100.00%" for a dataset with
    missing cells (review U7b, bug 1)."""
    if not whole:
        return 0.0
    share = round(part / whole, SHARE_DECIMALS)
    if part > 0 and share <= 0:
        return SHARE_STEP
    if part < whole and share >= 1:
        return round(1 - SHARE_STEP, SHARE_DECIMALS)
    return share


def build_overview(
    dataset: DatasetProfile, source: SourceInfo, datasets: int
) -> UnderstandOverview:
    """The figures of the Dataset overview. The file size is given only when this
    dataset is the whole file: one dataset of a CSV or JSON Lines source."""
    summary = dataset.summary
    cells = summary.cell_count
    whole = datasets == 1 and source.format in WHOLE_FILE_FORMATS
    return UnderstandOverview(
        records=summary.row_count,
        columns=summary.column_count,
        cells=cells,
        present_cells=cells - summary.missing_count,
        missing_cells=summary.missing_count,
        completeness=_share(cells - summary.missing_count, cells) if cells else None,
        size_bytes=source.size_bytes if whole else None,
        duplicate_records=DuplicateRecords(
            status=summary.duplicate_row_status,
            count=summary.duplicate_row_count,
        ),
        empty_records=summary.empty_row_count,
    )


def build_composition(dataset: DatasetProfile) -> UnderstandComposition:
    """The columns by family and by type, each list the largest first, ties in the
    order of the catalogue; the columns of a type in position order."""
    columns = sorted(dataset.columns, key=lambda column: column.position)
    total = len(columns)
    by_family: dict[str, dict[str, list[str]]] = {}
    for column in columns:
        family, kind = column.classification.family, column.classification.type
        by_family.setdefault(family, {}).setdefault(kind, []).append(column.id)
    families = []
    for family, types in by_family.items():
        ids = [
            column.id for column in columns if column.classification.family == family
        ]
        families.append(
            CompositionFamily(
                family=family,
                count=len(ids),
                share=_share(len(ids), total),
                types=sorted(
                    (
                        CompositionType(
                            type=kind, count=len(kind_ids), column_ids=kind_ids
                        )
                        for kind, kind_ids in types.items()
                    ),
                    key=lambda item: (
                        -item.count,
                        _TYPE_ORDER.get((family, item.type), len(_TYPE_ORDER)),
                    ),
                ),
                column_ids=ids,
            )
        )
    families.sort(key=lambda item: (-item.count, _FAMILY_ORDER.get(item.family, 99)))
    by_technical: dict[str, dict[tuple[str, str], list[str]]] = {}
    for column in columns:
        key = (column.classification.family, column.classification.type)
        by_technical.setdefault(column.inferred_type, {}).setdefault(key, []).append(
            column.id
        )
    technical = sorted(
        (
            _technical(
                kind,
                count,
                _share(count, total),
                sorted(
                    (
                        TechnicalType(
                            family=family, type=code, count=len(ids), column_ids=ids
                        )
                        for (family, code), ids in by_technical.get(kind, {}).items()
                    ),
                    key=lambda item: (
                        -item.count,
                        _FAMILY_ORDER.get(item.family, 99),
                        _TYPE_ORDER.get((item.family, item.type), len(_TYPE_ORDER)),
                    ),
                ),
            )
            for kind, count in dataset.summary.inferred_type_counts.items()
        ),
        key=lambda item: (-item.count, item.type),
    )
    return UnderstandComposition(families=families, technical=technical)


def _technical(
    kind: str, count: int, share: float, types: list[TechnicalType]
) -> TechnicalCount:
    """A technical type with its types, declined unless they only repeat it."""
    declined = len(types) > 1 or any(item.type != kind for item in types)
    return TechnicalCount(
        type=kind, count=count, share=share, types=types, declined=declined
    )


def _facts(column: ColumnProfile) -> dict[str, tuple[int | float | str, str]]:
    """The Overview facts of a column by name, with their accuracy."""
    if column.summary is None:
        return {}
    return {
        fact.name: (fact.value, fact.accuracy) for fact in column.summary.overview.facts
    }


def _withheld(column: ColumnProfile) -> bool:
    return column.exposure in ("mask", "hide")


def _by_presence(columns: list[ColumnProfile]) -> list[ColumnProfile]:
    """The columns with the most present values first, ties by position."""
    return sorted(columns, key=lambda column: (column.missing_count, column.position))


class _Candidates:
    """The candidates of the highlights in code order, with the ones left out: the
    first of each code in ``items``, the further ones of each code in ``extra``."""

    def __init__(self) -> None:
        self.items: list[Highlight] = []
        self.extra: list[list[Highlight]] = []
        self.withheld: list[WithheldHighlight] = []

    def add(
        self,
        code: HighlightCode,
        target: HighlightTarget,
        column_ids: list[str] | None = None,
        params: dict[str, HighlightParam] | None = None,
        accuracy: HighlightAccuracy = "exact",
        extra: bool = False,
    ) -> None:
        item = Highlight(
            code=code,
            column_ids=column_ids or [],
            params=params or {},
            accuracy=accuracy,
            target=target,
        )
        if not extra:
            self.items.append(item)
        elif self.extra and self.extra[-1][0].code == code:
            self.extra[-1].append(item)
        else:
            self.extra.append([item])

    def withhold(self, code: HighlightCode, column: ColumnProfile) -> None:
        self.withheld.append(
            WithheldHighlight(code=code, reason="exposure", column_ids=[column.id])
        )

    def exposed(
        self, code: HighlightCode, candidates: list[ColumnProfile]
    ) -> Iterator[tuple[bool, ColumnProfile]]:
        """The exposed candidates in order, the first marked ``False`` and the further
        ones ``True`` (``extra``); a masked or hidden one is recorded as withheld."""
        further = False
        for column in candidates:
            if _withheld(column):
                self.withhold(code, column)
                continue
            yield further, column
            further = True


def _record_identifier(dataset: DatasetProfile, out: _Candidates) -> None:
    further = False
    for column in sorted(dataset.columns, key=lambda column: column.position):
        uniqueness = column.summary.identifier_uniqueness if column.summary else None
        if (
            uniqueness is not None
            and uniqueness.status == "complete"
            and uniqueness.interpretation in RECORD_KEYS
        ):
            out.add(
                "record_identifier",
                HighlightTarget(column_id=column.id),
                [column.id],
                {"interpretation": uniqueness.interpretation},
                extra=further,
            )
            further = True


def _temporal_coverage(dataset: DatasetProfile, out: _Candidates) -> None:
    candidates = [
        column
        for column in dataset.columns
        if column.classification.family == "temporal"
        and _facts(column).get("date_minimum", (None, ""))[1] == "exact"
        and _facts(column).get("date_maximum", (None, ""))[1] == "exact"
    ]
    for further, column in out.exposed("temporal_coverage", _by_presence(candidates)):
        facts = _facts(column)
        minimum, maximum = str(facts["date_minimum"][0]), str(facts["date_maximum"][0])
        params: dict[str, HighlightParam] = {"minimum": minimum, "maximum": maximum}
        span = _span(minimum, maximum)
        if span is not None:
            params["years"], params["days"] = span
        out.add(
            "temporal_coverage",
            HighlightTarget(column_id=column.id),
            [column.id],
            params,
            extra=further,
        )


def _span(minimum: str, maximum: str) -> tuple[int, int] | None:
    """The whole years (floor) and the days between two ISO dates; ``None`` when one
    is not a date."""
    try:
        first, last = date.fromisoformat(minimum[:10]), date.fromisoformat(maximum[:10])
    except ValueError:
        return None
    years = (
        last.year
        - first.year
        - (1 if (last.month, last.day) < (first.month, first.day) else 0)
    )
    return years, (last - first).days


def _category_concentration(dataset: DatasetProfile, out: _Candidates) -> None:
    found: list[tuple[float, ColumnProfile, list[str]]] = []
    for column in sorted(dataset.columns, key=lambda column: column.position):
        values = column.summary.values if column.summary else None
        if (
            column.classification.family != "categorical"
            or column.classification.type != "enum"
            or values is None
            or values.selection != "complete"
            or len(values.values) not in CONCENTRATION_DISTINCT
        ):
            continue
        present = sum(count for _, count in values.values)
        top = sorted(values.values, key=lambda item: -item[1])[:2]
        share = _share(sum(count for _, count in top), present)
        if share >= CONCENTRATION_SHARE:
            found.append((share, column, [value for value, _ in top]))
    # The largest share first; ``sorted`` is stable, so position breaks the ties. A
    # hidden best column is withheld and gives no highlight of this code at all.
    for index, (share, column, values_) in enumerate(
        sorted(found, key=lambda item: -item[0])
    ):
        if column.exposure == "hide":
            out.withhold("category_concentration", column)
            if index == 0:
                return
            continue
        out.add(
            "category_concentration",
            HighlightTarget(column_id=column.id),
            [column.id],
            {"values": values_, "share": share},
            extra=index > 0,
        )


def _relations(dataset: DatasetProfile, out: _Candidates) -> None:
    relations = dataset.relations
    if relations is None or not relations.available:
        return
    for index, equivalence in enumerate(relations.equivalence_classes):
        out.add(
            "equivalent_columns",
            HighlightTarget(section="relationships"),
            list(equivalence.member_column_ids),
            {"cardinality": equivalence.cardinality},
            extra=index >= MAX_EQUIVALENCES,
        )
    further = False
    for table in relations.categorical:
        if (
            table.tier == "primary"
            and table.relation_kind != "equivalence"
            and table.purity_forward == 1.0
            and table.stable
            and not table.low_signal
        ):
            out.add(
                "determined_by",
                HighlightTarget(section="relationships"),
                [table.category_id, table.column_id],
                {"feature": table.feature, "rows_examined": table.rows_examined},
                extra=further,
            )
            further = True


def _main_measure(dataset: DatasetProfile, out: _Candidates) -> None:
    names = ("minimum", "median", "maximum")
    candidates = [
        column
        for column in dataset.columns
        if column.classification.family == "numeric"
        and all(name in _facts(column) for name in names)
    ]
    ranked = sorted(
        _by_presence(candidates),
        key=lambda column: (
            MEASURE_TYPES.index(column.classification.type)
            if column.classification.type in MEASURE_TYPES
            else len(MEASURE_TYPES)
        ),
    )
    for further, column in out.exposed("main_measure", ranked):
        # A further measure must be one by its type: a plain integer is as often a
        # code or a street number as a quantity.
        if further and column.classification.type not in MEASURE_TYPES:
            break
        facts = _facts(column)
        params: dict[str, HighlightParam] = {name: facts[name][0] for name in names}
        # A median estimated from classes is no lower bound: a figure that is not
        # exact makes the whole card approximate, never "at least" (review U7b).
        accuracy: HighlightAccuracy = (
            "approximate"
            if any(facts[name][1] != "exact" for name in names)
            else "exact"
        )
        # The further numeric columns are plain measures, not the main one.
        out.add(
            "measure" if further else "main_measure",
            HighlightTarget(column_id=column.id),
            [column.id],
            params,
            accuracy,
            extra=further,
        )


def _column_counts(dataset: DatasetProfile, out: _Candidates) -> None:
    columns = sorted(dataset.columns, key=lambda column: column.position)
    groups: list[tuple[HighlightCode, list[str]]] = [
        ("complete_columns", [c.id for c in columns if c.missing_count == 0]),
        (
            "constant_columns",
            [c.id for c in columns if c.classification.type == "constant"],
        ),
        (
            "empty_columns",
            [c.id for c in columns if c.summary and c.summary.overview.kind == "empty"],
        ),
    ]
    for code, ids in groups:
        if code == "empty_columns" and not dataset.summary.empty_column_count:
            continue
        if ids:
            out.add(
                code,
                HighlightTarget(section="summary"),
                ids,
                {"count": len(ids), "of": len(columns)},
            )


def build_highlights(dataset: DatasetProfile) -> UnderstandHighlights:
    """The Data highlights: the first of each rule of contract 5 in code order, then
    the further candidates of each rule in turn, at most ``MAX_HIGHLIGHTS``; the ones
    past the cap are recorded in ``withheld``. The page shows ``SHOWN_HIGHLIGHTS``."""
    out = _Candidates()
    _record_identifier(dataset, out)
    _temporal_coverage(dataset, out)
    _category_concentration(dataset, out)
    _relations(dataset, out)
    _main_measure(dataset, out)
    _column_counts(dataset, out)
    # The further candidates in turn, one of each rule, so that no rule fills the cap.
    more = [
        group[index]
        for index in range(max((len(group) for group in out.extra), default=0))
        for group in out.extra
        if index < len(group)
    ]
    items = out.items + more
    capped = [
        WithheldHighlight(code=item.code, reason="cap", column_ids=item.column_ids)
        for item in items[MAX_HIGHLIGHTS:]
    ]
    return UnderstandHighlights(
        max_items=MAX_HIGHLIGHTS,
        shown_items=SHOWN_HIGHLIGHTS,
        glance_items=GLANCE_HIGHLIGHTS,
        items=items[:MAX_HIGHLIGHTS],
        withheld=out.withheld + capped,
    )


def _bars(
    counts: list[tuple[str | None, int | float | None, int | float | None, int]],
    total: int,
) -> list[DistributionBar]:
    """Bars from ``(label, start, end, count)``, with their share of ``total`` and
    their height relative to the largest."""
    peak = max((count for *_, count in counts), default=0)
    return [
        DistributionBar(
            label=label,
            start=start,
            end=end,
            count=count,
            share=_share(count, total),
            relative=round(count / peak, 4) if peak else 0.0,
        )
        for label, start, end, count in counts
    ]


def _cover(pairs: list[tuple[str, int]]) -> float:
    """The share of the values that the bars of a category show."""
    total = sum(count for _, count in pairs)
    shown = sum(sorted((count for _, count in pairs), reverse=True)[:CATEGORY_BARS])
    return _share(shown, total)


def _categories(dataset: DatasetProfile) -> list[Distribution]:
    """Every category that can be drawn: complete frequencies of an exposed enum of 3
    to 50 values, the most present first, then the best shown by its bars, then the
    most distinct, then position."""
    candidates = []
    for column in dataset.columns:
        values = column.summary.values if column.summary else None
        if (
            column.classification.family == "categorical"
            and column.classification.type == "enum"
            and not _withheld(column)
            and values is not None
            and values.selection == "complete"
            and len(values.values) in CONCENTRATION_DISTINCT
        ):
            candidates.append((column, values.values))
    # The most present first; then the one its bars show best (the largest share in
    # the bars), then the most values, then position.
    candidates.sort(
        key=lambda item: (
            item[0].missing_count,
            -_cover(item[1]),
            -len(item[1]),
            item[0].position,
        )
    )
    items = []
    for column, pairs in candidates:
        ordered = sorted(pairs, key=lambda pair: -pair[1])
        total = sum(count for _, count in ordered)
        shown, rest = ordered[:CATEGORY_BARS], ordered[CATEGORY_BARS:]
        # A single value left is shown as itself, never as "1 other value".
        if len(rest) == 1:
            shown, rest = ordered, []
        other_count = sum(count for _, count in rest)
        items.append(
            Distribution(
                column_id=column.id,
                family=column.classification.family,
                kind="categories",
                total=total,
                source="scan",
                bars=_bars(
                    [(value, None, None, count) for value, count in shown], total
                ),
                other=DistributionOther(
                    count=other_count,
                    share=_share(other_count, total),
                    values=len(rest),
                )
                if rest
                else None,
            )
        )
    return items


def _histogram(
    dataset: DatasetProfile, column_id: str, analyses: AnalysesBlock | None
) -> Distribution | SkippedDistribution:
    """The bars of the main measure, grouped from its exact second-pass histogram."""
    result = None
    if analyses is not None and analyses.deep is not None:
        for item in analyses.deep.analyses:
            if (
                item.analyzer == "numeric_histogram"
                and item.dataset == dataset.id
                and item.field == column_id
                and item.status == "complete"
            ):
                result = item.result
    if isinstance(result, DenseHistogram):
        width = -(-(result.max - result.min + 1) // MAX_BINS)
        groups: dict[int, int] = {}
        for entry in result.values:
            groups[(entry.value - result.min) // width] = (
                groups.get((entry.value - result.min) // width, 0) + entry.count
            )
        last = (result.max - result.min) // width
        counts: list[tuple[str | None, int | float | None, int | float | None, int]] = [
            (
                None,
                result.min + index * width,
                min(result.min + (index + 1) * width - 1, result.max),
                groups.get(index, 0),
            )
            for index in range(last + 1)
        ]
        return Distribution(
            column_id=column_id,
            family="numeric",
            kind="histogram",
            total=result.count,
            source="second_pass",
            # The last range is cut at the maximum unless the width divides the span.
            equal_ranges=(result.max - result.min + 1) % width == 0,
            bars=_bars(counts, result.count),
        )
    if isinstance(result, BinnedHistogram):
        if result.strategy != "linear":
            return SkippedDistribution(
                kind="histogram",
                column_id=column_id,
                reason="unequal_bins",
            )
        bins = len(result.counts)
        # Whole groups of equal bins when a divisor is near, so that the bars keep
        # equal widths; otherwise the last bar groups fewer bins.
        least = -(-bins // MAX_BINS)
        size = next((n for n in range(least, 2 * least + 1) if bins % n == 0), least)
        counts = [
            (
                None,
                result.edges[index],
                result.edges[min(index + size, bins)],
                sum(result.counts[index : index + size]),
            )
            for index in range(0, bins, size)
        ]
        return Distribution(
            column_id=column_id,
            family="numeric",
            kind="histogram",
            total=result.count,
            source="second_pass",
            equal_ranges=bins % size == 0,
            bars=_bars(counts, result.count),
        )
    return SkippedDistribution(
        kind="histogram", column_id=column_id, reason="no_histogram"
    )


def _periods(view: DatasetView, column_id: str) -> Distribution | SkippedDistribution:
    """The values of a date column by year, from the first pass."""
    field = next(
        (column.field for column in view.columns if column.id == column_id), None
    )
    temporal = field.temporal if field is not None else None
    years: dict[int, int] = {}
    if temporal is not None and temporal.status == "complete":
        for kind in temporal.value.kinds:
            for entry in kind.years or []:
                years[entry.year] = years.get(entry.year, 0) + entry.count
    if len(years) < 2:
        return SkippedDistribution(
            kind="periods",
            column_id=column_id,
            reason="single_year" if years else "no_years",
        )
    observed, last = min(years), max(years)
    step = 1 if last - observed + 1 <= MAX_YEARS else 5
    # Groups of five years start at a multiple of 5 (contract 6), and the last one
    # stops at the last year observed, as the yearly bars do: never "2025-2029" when
    # the last year is 2027 (review U7b).
    first = observed - observed % step
    counts: list[tuple[str | None, int | float | None, int | float | None, int]] = []
    for start in range(first, last + 1, step):
        end = min(start + step - 1, last)
        count = sum(years.get(year, 0) for year in range(start, end + 1))
        counts.append((str(start) if start == end else f"{start}-{end}", start, end, count))
    total = sum(years.values())
    return Distribution(
        column_id=column_id,
        family="temporal",
        kind="periods",
        total=total,
        source="scan",
        period="1y" if step == 1 else "5y",
        bars=_bars(counts, total),
    )


def _numeric_order(dataset: DatasetProfile) -> list[ColumnProfile]:
    """The exposed numeric columns of a measure type, ranked as the main measure is
    chosen. A plain integer is left out, as the further highlights leave it out: it is
    as often a code (a street or a unit number) as a quantity (review U7b)."""
    candidates = [
        column
        for column in dataset.columns
        if column.classification.family == "numeric"
        and column.classification.type in MEASURE_TYPES
        and not _withheld(column)
    ]
    return sorted(
        _by_presence(candidates),
        key=lambda column: MEASURE_TYPES.index(column.classification.type),
    )


def build_distributions(
    dataset: DatasetProfile,
    view: DatasetView,
    analyses: AnalysesBlock | None,
    highlights: UnderstandHighlights,
) -> UnderstandDistributions:
    """The Key distributions, at most ``MAX_DISTRIBUTIONS``: first up to two
    categories, the main measure and the main date column of the highlights, then the
    other categories, numeric columns and date columns that can be drawn, in turn, each
    in its rank. The page shows the first ``SHOWN_DISTRIBUTIONS``."""
    categories = _categories(dataset)
    first: list[Distribution] = categories[:MAX_CATEGORY_DISTRIBUTIONS]
    skipped: list[SkippedDistribution] = []
    chosen: dict[str, str] = {}
    for item in highlights.items:
        if item.column_ids:
            # The first item of a code is the main one; further ones follow it.
            chosen.setdefault(item.code, item.column_ids[0])
    if "main_measure" in chosen:
        found = _histogram(dataset, chosen["main_measure"], analyses)
        (first if isinstance(found, Distribution) else skipped).append(found)  # type: ignore[arg-type]
    if "temporal_coverage" in chosen:
        found = _periods(view, chosen["temporal_coverage"])
        (first if isinstance(found, Distribution) else skipped).append(found)  # type: ignore[arg-type]
    taken = {item.column_id for item in first} | {item.column_id for item in skipped}
    numbers: list[Distribution] = []
    for column in _numeric_order(dataset):
        if column.id not in taken:
            found = _histogram(dataset, column.id, analyses)
            if isinstance(found, Distribution):
                numbers.append(found)
    dates: list[Distribution] = []
    for column in _by_presence(
        [
            column
            for column in dataset.columns
            if column.classification.family == "temporal" and not _withheld(column)
        ]
    ):
        if column.id not in taken:
            found = _periods(view, column.id)
            if isinstance(found, Distribution):
                dates.append(found)
    # The others in turn, a category, a number, a date, so that every kind shows.
    kinds = [categories[MAX_CATEGORY_DISTRIBUTIONS:], numbers, dates]
    more = [
        kind[index]
        for index in range(max(len(kind) for kind in kinds))
        for kind in kinds
        if index < len(kind)
    ]
    return UnderstandDistributions(
        max_items=MAX_DISTRIBUTIONS,
        shown_items=SHOWN_DISTRIBUTIONS,
        items=(first + more)[:MAX_DISTRIBUTIONS],
        skipped=skipped,
    )


def build_preview(view: DatasetView) -> UnderstandPreview:
    """The record numbers of the first rows of the sample, from its start."""
    starts = sorted(row.record for row in view.rows.rows if "start" in row.origins)
    return UnderstandPreview(row_count=PREVIEW_ROWS, records=starts[:PREVIEW_ROWS])


def build_understand(
    dataset: DatasetProfile,
    view: DatasetView,
    source: SourceInfo,
    datasets: int,
    analyses: AnalysesBlock | None = None,
) -> DatasetUnderstand:
    """The ``understand`` member of ``dataset``; ``datasets`` is the number of datasets
    of the report."""
    highlights = build_highlights(dataset)
    return DatasetUnderstand(
        rule_version=RULE_VERSION,
        overview=build_overview(dataset, source, datasets),
        composition=build_composition(dataset),
        highlights=highlights,
        distributions=build_distributions(dataset, view, analyses, highlights),
        preview=build_preview(view),
    )
