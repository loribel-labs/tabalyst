# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The distributions of a column in several files (``--columns --details``), counted in
intervals common to the files, and how much each one shifts from the previous file.

The counts are those of Scan. A file is read again only for its columns of numbers with
more distinct values than Scan counts one by one.
"""

from __future__ import annotations

from array import array
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import islice
from pathlib import Path
from typing import Final

from tabalyst.compare.columns_document import (
    Binning,
    Distribution,
    DistributionInFile,
    DistributionKind,
    DistributionSource,
    Interval,
    Number,
    ValueRow,
)
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError
from tabalyst.progress import ProgressCallback, ProgressPhase, emit_progress
from tabalyst.scanner.measures import UNCONVERTIBLE
from tabalyst.scanner.models import Complete, DatasetResult, FieldResult, SourceInfo
from tabalyst.scanner.secondpass.bins import linear_edges
from tabalyst.scanner.secondpass.boundaries import distinct_numbers, row_numbers
from tabalyst.scanner.secondpass.replay import CellReader

MAX_INTERVALS: Final = 30
CROWDED_SHARE: Final = 0.75
"""The share of the values in one interval of equal width from which the intervals follow
the quantiles, when that at least halves the fullest one. It only chooses the scale of a
chart: it says nothing of the data."""
MAX_FILLED_YEARS: Final = 100
"""Years from the first to the last one up to which those without a date are listed too:
one wrong date in year 9999 must not add thousands of empty lines."""

SECOND_READING: Final = "Second reading"
"""The stage that the progress names while a file is read again."""

_MIN_SAMPLE: Final = 2 * MAX_INTERVALS
_BATCH_ROWS: Final = 20_000
# Beyond it a float64 no longer holds every integer.
_EXACT_INTEGERS: Final = 1 << 53


@dataclass(frozen=True)
class Numbers:
    """The numbers of a column in one file, each distinct one with its count, as float64
    in arrays: twenty files of a hundred thousand numbers stay in memory at once.

    When not ``complete``, they are only a sample that helps to choose the intervals, and
    ``reader`` reads the cells of the column as Scan did. ``whole`` says that every
    number kept is an integer.
    """

    values: array[float]
    counts: array[int]
    whole: bool
    complete: bool
    reader: CellReader | None


@dataclass(frozen=True)
class Measured:
    """What the distributions of a column need from the Scan of one file. A column that
    is masked or hidden is ``withheld`` and has nothing else."""

    withheld: bool
    numbers: Numbers | None = None
    years: Mapping[int, int] | None = None
    lengths: Mapping[int, int] | None = None


@dataclass(frozen=True)
class ColumnView:
    """A column in one file: its place in the file from 0, its values present, the
    numbers among them, their limits, and what Scan measured."""

    index: int
    present: int
    numbers: int
    limits: tuple[Number, Number] | None
    listed: bool
    measured: Measured


@dataclass(frozen=True)
class FileView:
    """A file that may be read again, with the source Scan read and its real encoding."""

    path: Path
    source: SourceInfo
    csv: CsvConfig


@dataclass(frozen=True)
class _Scale:
    """The edges of the intervals: ``edges[i] <= x < edges[i + 1]``, the last interval
    holding its upper edge too."""

    edges: list[Number]
    binning: Binning

    def place(self, number: float) -> int:
        """The interval of a number; one on the edge of the range never falls outside."""
        at = bisect_right(self.edges, number) - 1
        return max(0, min(at, len(self.edges) - 2))

    def intervals(self, whole: bool) -> list[Interval]:
        last = len(self.edges) - 2
        # Between integers, "0 to 9" then "10 to 19" says what "0 to 10 excluded" means.
        # The upper edge of the last interval belongs to it when it is the maximum.
        return [
            Interval(lower=low, upper=high - 1, upper_included=True)
            if whole and (at < last or self.binning != "quantiles")
            else Interval(lower=low, upper=high, upper_included=at == last)
            for at, (low, high) in enumerate(
                zip(self.edges, self.edges[1:], strict=False)
            )
        ]


# What is kept of a Scan ----------------------------------------------------------


def measured(
    dataset: DatasetResult, field: FieldResult, reader: CellReader
) -> Measured:
    """Keep what the distributions need of a field: its whole result is much larger."""
    if field.exposure in ("mask", "hide"):
        return Measured(withheld=True)
    years: Counter[int] | None = None
    if isinstance(field.temporal, Complete):
        years = Counter()
        for kind in field.temporal.value.kinds:
            for entry in kind.years or ():
                years[entry.year] += entry.count
    lengths = None
    if isinstance(field.string_lengths, Complete):
        lengths = {
            entry.length: entry.count
            for entry in field.string_lengths.value.length_histogram
        }
    return Measured(
        withheld=False,
        numbers=_numbers(dataset, field, reader),
        years=years,
        lengths=lengths,
    )


def _pack(
    found: Mapping[float, int], whole: bool, reader: CellReader | None
) -> Numbers:
    ordered = sorted(found)
    return Numbers(
        values=array("d", ordered),
        counts=array("q", [found[value] for value in ordered]),
        whole=whole,
        complete=reader is None,
        reader=reader,
    )


def _numbers(
    dataset: DatasetResult, field: FieldResult, reader: CellReader
) -> Numbers | None:
    if not isinstance(field.numeric, Complete):
        return None
    own = reader.for_field(field)
    frequencies = field.values.frequencies
    if isinstance(frequencies, Complete) and not frequencies.value.truncated:
        listed = frequencies.value.listed
        counts = _count_numbers(
            own, [entry.value for entry in listed], [entry.count for entry in listed]
        )
        if sum(counts.found.values()) == field.numeric.value.count:
            return _pack(counts.found, counts.whole, None)
    sample = row_numbers(dataset, field, reader)
    if len(sample) < _MIN_SAMPLE:
        sample = distinct_numbers(field, reader)
    return _pack(
        Counter(float(number) for number in sample),
        all(number.denominator == 1 for number in sample),
        own,
    )


@dataclass
class _Counted:
    found: Counter[float]
    whole: bool


def _count_numbers(
    reader: CellReader, texts: Sequence[str], counts: Iterable[int]
) -> _Counted:
    found: Counter[float] = Counter()
    whole = True
    for cell, count in zip(reader.cells(texts), counts, strict=True):
        number = cell.number
        if number is None or number is UNCONVERTIBLE:
            continue
        found[float(number)] += count
        whole = whole and number == int(number)
    return _Counted(found, whole)


# The intervals -------------------------------------------------------------------


_Points = list[tuple[float, float]]
"""Numbers in ascending order, each with its weight; the weights add up to 1."""


def _points(files: Iterable[tuple[Sequence[float], Sequence[int]]]) -> _Points:
    """The numbers of every file together. Each file weighs the same, whatever its rows:
    the curves are shares of each file."""
    weights: dict[float, float] = {}
    used = 0
    for values, counts in files:
        total = sum(counts)
        if not total:
            continue
        used += 1
        for value, count in zip(values, counts, strict=True):
            weights[value] = weights.get(value, 0.0) + count / total
    return [(value, weights[value] / used) for value in sorted(weights)]


def _equal_scale(low: Number, high: Number, whole: bool) -> _Scale:
    if whole:
        first, last = int(low), int(high)
        span = last - first + 1
        # Intervals that hold as many integers each: else some would hold one more and
        # draw peaks that the data does not have.
        width = -(-span // MAX_INTERVALS)
        edges: list[Number] = [
            first + width * at for at in range(-(-span // width) + 1)
        ]
        return _Scale(edges, "each" if width == 1 else "equal")
    exact = linear_edges(Fraction(low), Fraction(high), MAX_INTERVALS)
    if low == high:
        return _Scale([low, high], "each")
    # Between two neighbouring floats, some edges are the same float.
    return _Scale(sorted({float(edge) for edge in exact}), "equal")


def _quantile_scale(
    low: Number, high: Number, whole: bool, points: _Points
) -> _Scale | None:
    inner: list[Number] = []
    reached = 0.0
    step = 1
    for value, weight in points:
        reached += weight
        if step < MAX_INTERVALS and reached > step / MAX_INTERVALS:
            if low < value < high:
                inner.append(int(value) if whole else value)
            while step < MAX_INTERVALS and reached > step / MAX_INTERVALS:
                step += 1
    return _Scale([low, *inner, high], "quantiles") if inner else None


def _fullest(scale: _Scale, points: _Points) -> float:
    shares = [0.0] * (len(scale.edges) - 1)
    for value, weight in points:
        shares[scale.place(value)] += weight
    return max(shares)


def _scale(low: Number, high: Number, whole: bool, points: _Points) -> _Scale:
    """At most ``MAX_INTERVALS`` intervals from ``low`` to ``high``: of equal width, or at
    the quantiles when an extreme value leaves nearly all the others in one of them."""
    whole = whole and max(abs(low), abs(high)) < _EXACT_INTEGERS
    if not whole:
        low, high = float(low), float(high)
    equal = _equal_scale(low, high, whole)
    if equal.binning == "each" or not points:
        return equal
    fullest = _fullest(equal, points)
    if fullest < CROWDED_SHARE:
        return equal
    quantiles = _quantile_scale(low, high, whole, points)
    # A value repeated in most of the rows fills an interval whatever the edges.
    if quantiles is None or 2 * _fullest(quantiles, points) > fullest:
        return equal
    return quantiles


# The distributions ---------------------------------------------------------------


def _shift(
    before: DistributionInFile | None, after: DistributionInFile
) -> float | None:
    """Half the sum of the differences of shares: the share of the values to move from an
    interval to another to get one distribution from the other."""
    if before is None or before.counts is None or after.counts is None:
        return None
    assert before.others is not None and after.others is not None
    old = [*before.counts, before.others]
    new = [*after.counts, after.others]
    of_old, of_new = sum(old), sum(new)
    if not of_old or not of_new:
        return None
    # On integers: equal shares of files of different sizes give exactly 0.
    moved = sum(abs(a * of_new - b * of_old) for a, b in zip(old, new, strict=True))
    return moved / (2 * of_old * of_new)


def _in_file(
    counts: Sequence[int] | None,
    present: int,
    source: DistributionSource,
    withheld: bool,
) -> DistributionInFile:
    if counts is None:
        return DistributionInFile(
            status="withheld" if withheld else "not_counted",
            source=None,
            counts=None,
            shares=None,
            others=None,
            others_share=None,
            shift=None,
        )
    others = present - sum(counts)
    return DistributionInFile(
        status="counted",
        source=source,
        counts=list(counts),
        shares=[count / present for count in counts] if present else None,
        others=others,
        others_share=others / present if present else None,
        shift=None,
    )


def _distribution(
    kind: DistributionKind,
    binning: Binning,
    intervals: list[Interval] | None,
    by_file: Sequence[DistributionInFile | None],
) -> Distribution:
    shifted: list[DistributionInFile | None] = []
    before: DistributionInFile | None = None
    for entry in by_file:
        shifted.append(
            entry and entry.model_copy(update={"shift": _shift(before, entry)})
        )
        before = entry
    shifts = [e.shift for e in shifted if e is not None and e.shift is not None]
    return Distribution(
        kind=kind,
        binning=binning,
        intervals=intervals,
        by_file=shifted,
        largest_shift=max(shifts, default=None),
    )


def _exact(
    kind: DistributionKind,
    columns: Sequence[ColumnView | None],
    counts: Sequence[Mapping[int, int] | None],
) -> Distribution | None:
    """The distribution of integers that Scan counts one by one: years or lengths."""
    found = sorted({number for one in counts if one for number in one})
    if not found:
        return None
    if kind == "years":
        first, last = found[0], found[-1]
        if last - first < MAX_FILLED_YEARS:
            found = list(range(first, last + 1))
        intervals = [Interval(lower=y, upper=y, upper_included=True) for y in found]
        binning: Binning = "each"
        places = {year: at for at, year in enumerate(found)}
    else:
        points = _points(
            (sorted(one), [one[number] for number in sorted(one)])
            for one in counts
            if one
        )
        scale = _scale(found[0], found[-1], True, points)
        intervals, binning = scale.intervals(True), scale.binning
        places = {number: scale.place(number) for number in found}
    by_file: list[DistributionInFile | None] = []
    for column, one in zip(columns, counts, strict=True):
        if column is None:
            by_file.append(None)
            continue
        placed = [0] * len(intervals)
        for number, count in (one or {}).items():
            placed[places[number]] += count
        withheld = column.measured.withheld
        by_file.append(
            _in_file(None if withheld else placed, column.present, "scan", withheld)
        )
    return _distribution(kind, binning, intervals, by_file)


def _of_values(
    columns: Sequence[ColumnView | None], values: Sequence[ValueRow]
) -> Distribution | None:
    """The distribution over the list of values, in the files whose list is complete."""
    by_file: list[DistributionInFile | None] = []
    for at, column in enumerate(columns):
        if column is None:
            by_file.append(None)
            continue
        counts = None
        if column.listed:
            cells = [row.by_file[at] for row in values]
            counts = [(cell.count or 0) if cell else 0 for cell in cells]
        by_file.append(
            _in_file(counts, column.present, "scan", column.measured.withheld)
        )
    if not values or all(entry is None or entry.counts is None for entry in by_file):
        return None
    return _distribution("values", "each", None, by_file)


class NumberCounts:
    """The numbers of one column over all the files, counted in common intervals. Those
    that Scan does not hold are counted by ``read_again``, before ``result``."""

    def __init__(self, columns: Sequence[ColumnView | None], scale: _Scale) -> None:
        self._columns = columns
        self._scale = scale
        self._whole = True
        self._counts: list[list[int] | None] = [None] * len(columns)
        self.waiting: set[int] = set()
        """The files, by position, whose numbers are still to be counted."""
        for at, column in enumerate(columns):
            if column is None or column.measured.withheld:
                continue
            numbers = column.measured.numbers
            if numbers is None:
                # No number among the values: every interval has 0.
                if not column.numbers:
                    self._counts[at] = [0] * (len(scale.edges) - 1)
            elif numbers.complete:
                counts = self._counts[at] = [0] * (len(scale.edges) - 1)
                for value, count in zip(numbers.values, numbers.counts, strict=True):
                    counts[scale.place(value)] += count
                self._whole = self._whole and numbers.whole
            else:
                self.waiting.add(at)

    def column_of(self, at: int) -> tuple[int, CellReader]:
        """The place of a column still to be counted in a file, and its reader."""
        column = self._columns[at]
        assert column is not None and column.measured.numbers is not None
        assert column.measured.numbers.reader is not None
        return column.index, column.measured.numbers.reader

    def add(self, at: int, counted: _Counted) -> None:
        """Count numbers read again in the file ``at``."""
        counts = self._counts[at]
        if counts is None:
            counts = self._counts[at] = [0] * (len(self._scale.edges) - 1)
        for value, count in counted.found.items():
            counts[self._scale.place(value)] += count
        self._whole = self._whole and counted.whole

    def result(self) -> Distribution:
        """The distribution. A file read again with another number of numbers than Scan
        found has no counts rather than wrong ones."""
        by_file: list[DistributionInFile | None] = []
        for at, (column, counts) in enumerate(
            zip(self._columns, self._counts, strict=True)
        ):
            if column is None:
                by_file.append(None)
                continue
            again = at in self.waiting
            if again and sum(counts or ()) != column.numbers:
                counts = None
            by_file.append(
                _in_file(
                    counts,
                    column.present,
                    "second_reading" if again else "scan",
                    column.measured.withheld,
                )
            )
        return _distribution(
            "numbers",
            self._scale.binning,
            self._scale.intervals(self._whole and _is_whole(self._scale)),
            by_file,
        )


def _is_whole(scale: _Scale) -> bool:
    return all(isinstance(edge, int) for edge in scale.edges)


def _number_counts(columns: Sequence[ColumnView | None]) -> NumberCounts | None:
    found = [
        (column.measured.numbers, column.limits)
        for column in columns
        if column is not None
        and column.measured.numbers is not None
        and column.limits is not None
    ]
    if not found:
        return None
    scale = _scale(
        min(limits[0] for _, limits in found),
        max(limits[1] for _, limits in found),
        all(
            numbers.whole and all(isinstance(limit, int) for limit in limits)
            for numbers, limits in found
        ),
        _points((numbers.values, numbers.counts) for numbers, _ in found),
    )
    return NumberCounts(columns, scale)


@dataclass(frozen=True)
class ColumnDistributions:
    """The distributions of one column, the one of its numbers waiting for the files to
    read again."""

    numbers: NumberCounts | None
    others: list[Distribution]

    def result(self) -> list[Distribution]:
        """All of them, the numbers first."""
        return ([self.numbers.result()] if self.numbers else []) + self.others


def column_distributions(
    columns: Sequence[ColumnView | None],
    aspects: Sequence[str],
    values: Sequence[ValueRow],
) -> ColumnDistributions:
    """The distributions of a column over the files: one for each of the ``aspects`` it is
    compared on, or the lengths of its texts when it has none."""
    numbers = _number_counts(columns) if "numeric" in aspects else None
    others = []
    if "temporal" in aspects:
        years = [column.measured.years if column else None for column in columns]
        others.append(_exact("years", columns, years))
    if "values" in aspects:
        others.append(_of_values(columns, values))
    found = [entry for entry in others if entry is not None]
    if numbers is None and not found:
        lengths = [column.measured.lengths if column else None for column in columns]
        if (texts := _exact("lengths", columns, lengths)) is not None:
            found.append(texts)
    return ColumnDistributions(numbers, found)


# The second reading --------------------------------------------------------------


def read_again(
    files: Sequence[FileView],
    columns: Sequence[ColumnDistributions],
    on_progress: ProgressCallback | None = None,
) -> None:
    """Read once more each file that has numbers still to be counted, for these columns
    alone. Raises ``InputError`` when a file is no longer the one Scan read."""
    waiting = [
        (
            at,
            [
                one.numbers
                for one in columns
                if one.numbers and at in one.numbers.waiting
            ],
        )
        for at in range(len(files))
    ]
    waiting = [(at, found) for at, found in waiting if found]
    for index, (at, found) in enumerate(waiting, start=1):
        _read_file(files[at], at, found, on_progress, (index, len(waiting)))


def _read_file(
    file: FileView,
    at: int,
    found: Sequence[NumberCounts],
    on_progress: ProgressCallback | None,
    numbered: tuple[int, int],
) -> None:
    detail = f"numbers of {len(found)} column{'' if len(found) == 1 else 's'}"
    total = file.source.size_bytes

    def report(phase: ProgressPhase, bytes_read: int | None) -> None:
        emit_progress(
            on_progress,
            file.path,
            phase,
            index=numbered[0],
            total=numbered[1],
            detail=detail,
            bytes_read=bytes_read,
            bytes_total=None if bytes_read is None else total,
            stage=SECOND_READING,
        )

    report(ProgressPhase.READING, 0)
    places = [one.column_of(at) for one in found]
    with open_records(file.path, file.csv, hash_content=True) as records:
        rows = iter(records)
        while batch := list(islice(rows, _BATCH_ROWS)):
            for one, (index, reader) in zip(found, places, strict=True):
                texts = Counter([row[index] for row in batch])
                one.add(at, _count_numbers(reader, list(texts), texts.values()))
            report(ProgressPhase.READING, min(records.bytes_read, total))
        same = records.content_digest() == file.source.sha256
    if not same:
        report(ProgressPhase.FAILED, None)
        raise InputError(
            f"{file.path} changed while its columns were compared. Run the command again."
        )
    report(ProgressPhase.COMPLETE, None)
