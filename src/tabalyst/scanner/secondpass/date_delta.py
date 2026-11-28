# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Distribution of elapsed durations between two date columns (design 20.46).

A pair of date columns is read once per batch: each distinct string of a column
is read by the date detector as the Scan reads the column (ambiguous dates in
the order its evidence gives), and the delta ``second - first`` is accumulated
into exact moments and a distinct-value table up to ``max_values``, falling back
to a power-of-two grid beyond it. Every count is checked against the Scan.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction

from tabalyst.scanner.measures import NumericAccumulator, output_number
from tabalyst.scanner.models import DatasetResult, FieldResult
from tabalyst.scanner.observations import Observation, Record
from tabalyst.scanner.paths import FieldPath
from tabalyst.scanner.planner.analyzer import DENSE_DOMAIN_MAX
from tabalyst.scanner.planner.costmodel import PAIR_FEED_ROWS
from tabalyst.scanner.planner.facts import date_evidence
from tabalyst.scanner.secondpass.accumulators import ScanMismatch
from tabalyst.scanner.secondpass.bins import (
    BinEdges,
    binned_quantiles,
    exact_quantile_fractions,
    linear_edges,
)
from tabalyst.scanner.secondpass.measures import (
    GRID_MIN_EXPONENT,
    Grid,
    _binned,
    _stats,
    smallest_exponent,
)
from tabalyst.scanner.secondpass.models import (
    MAX_MODES,
    QUANTILE_LEVELS,
    BinnedHistogram,
    DateDeltaResult,
    DateOrderExclusions,
    DateResolution,
    DenseHistogram,
    Quantile,
    ValueCountNumber,
)
from tabalyst.scanner.secondpass.orders import (
    _AMBIGUOUS,
    _MICROSECONDS_A_DAY,
    _MISSING,
    _NOT_A_DATE,
    _NOT_TEXT,
    _OTHER_KIND,
    _PRIORITY,
    DateSide,
)
from tabalyst.scanner.secondpass.replay import CellReader, Exact
from tabalyst.scanner.secondpass.routing import field_path


class DateDeltaAccumulator:
    """Counts and profiles ``second - first`` for a pair of date columns over
    every record where both have a valid date of the same ``temporal_kind``."""

    __slots__ = (
        "_buffer",
        "bins",
        "by_path",
        "compared",
        "entries",
        "excluded",
        "failure",
        "grid",
        "max_values",
        "negative",
        "numeric",
        "positive",
        "records",
        "side_ambiguous",
        "side_kinds",
        "side_placed",
        "side_present",
        "sides",
        "table",
        "temporal_kind",
        "unit",
        "values",
        "zero",
    )

    def __init__(
        self,
        first: tuple[FieldResult, CellReader, str | None, str],
        second: tuple[FieldResult, CellReader, str | None, str],
        *,
        max_values: int,
        bins: int,
    ) -> None:
        self.by_path: dict[FieldPath, int] = {
            field_path(first[0].path): 0,
            field_path(second[0].path): 1,
        }
        self.sides = (DateSide(first[1], first[2]), DateSide(second[1], second[2]))
        self.side_kinds = (first[3], second[3])
        self.temporal_kind = first[3]
        self.unit = "days" if self.temporal_kind == "date" else "seconds"
        self.max_values = max_values
        self.bins = bins
        self.records = 0
        self.compared = 0
        self.negative = 0
        self.zero = 0
        self.positive = 0
        self.excluded = {_MISSING: 0, _NOT_A_DATE: 0, _AMBIGUOUS: 0, _OTHER_KIND: 0}
        self.side_present = [0, 0]
        self.side_placed = [0, 0]
        self.side_ambiguous = [0, 0]
        self.numeric = NumericAccumulator()
        # Median comes from the exact table or the grid, never a raw list.
        self.numeric.median_values = None
        self.table: dict[Exact, int] | None = {}
        self.grid: Grid | None = None
        self.entries = 0
        self.values = 0
        self.failure: str | None = None
        self._buffer: tuple[list[str], list[str]] = ([], [])

    def add_rows(self, rows: Sequence[Sequence[str]], indexes: Sequence[int]) -> None:
        """A batch of rows of strings: ``indexes[k]`` is where the row holds the
        k-th column of the pair."""
        self.values += len(rows) * 2
        self._count(
            [row[indexes[0]] for row in rows],
            [row[indexes[1]] for row in rows],
        )

    def add_sample(self, firsts: list[str], seconds: list[str]) -> None:
        """Count the aligned strings of a complete CSV row sample."""
        self._count(firsts, seconds)

    def add_record(self, record: Record) -> None:
        """One record read on its own: a column without a value or with a null
        has none for the pair; one that holds a single string is read as it is,
        and anything else is no date."""
        found: dict[int, list[Observation]] = {0: [], 1: []}
        for observation in record.observations:
            column = self.by_path.get(observation.path)
            if column is not None:
                found[column].append(observation)
        self.values += 2
        for column in (0, 1):
            seen = [o for o in found[column] if o.type != "null"]
            if not seen:
                text = ""
            elif len(seen) == 1 and seen[0].type == "string":
                text = seen[0].value  # type: ignore[assignment]
            else:
                text = _NOT_TEXT
            self._buffer[column].append(text)
        if len(self._buffer[0]) >= PAIR_FEED_ROWS:
            self.flush()

    def flush(self) -> None:
        """Count the records buffered by ``add_record``."""
        first, second = self._buffer
        if not first:
            return
        self._buffer = ([], [])
        self._count(first, second)

    def _to_grid(self) -> None:
        table = self.table
        assert table is not None
        grid = Grid(
            self.bins,
            smallest_exponent(Fraction(min(table)), Fraction(max(table)), self.bins)
            if table
            else GRID_MIN_EXPONENT,
        )
        for number, count in table.items():
            grid.add(number, count)
        self.table, self.grid = None, grid
        self.entries = 0

    def _count(self, firsts: list[str], seconds: list[str]) -> None:
        left, right = self.sides[0].read(firsts), self.sides[1].read(seconds)
        excluded = self.excluded
        kind0, kind1 = self.side_kinds
        temporal_kind = self.temporal_kind
        is_days = self.unit == "days"
        for a, b in zip(left, right, strict=True):
            if a.reason != _MISSING:
                self.side_present[0] += 1
            if a.reason == _AMBIGUOUS:
                self.side_ambiguous[0] += 1
            elif a.reason is None and a.kind == kind0:
                self.side_placed[0] += 1
            if b.reason != _MISSING:
                self.side_present[1] += 1
            if b.reason == _AMBIGUOUS:
                self.side_ambiguous[1] += 1
            elif b.reason is None and b.kind == kind1:
                self.side_placed[1] += 1

            if a.reason is not None or b.reason is not None:
                reason = min((r for r in (a.reason, b.reason) if r), key=_PRIORITY.__getitem__)
                excluded[reason] += 1
                continue
            if a.kind != temporal_kind or b.kind != temporal_kind:
                excluded[_OTHER_KIND] += 1
                continue

            diff = b.key - a.key
            if is_days:
                delta: Exact = diff // _MICROSECONDS_A_DAY
            elif diff % 1_000_000 == 0:
                delta = diff // 1_000_000
            else:
                delta = Decimal(diff).scaleb(-6)

            self.compared += 1
            if delta < 0:
                self.negative += 1
            elif delta == 0:
                self.zero += 1
            else:
                self.positive += 1
            self.numeric.add(delta, False, False, 1)

            table = self.table
            if table is None:
                assert self.grid is not None
                self.grid.add(delta, 1)
            elif delta in table:
                table[delta] += 1
            else:
                table[delta] = 1
                self.entries += 1
                if self.entries > self.max_values:
                    self._to_grid()
        self.records += len(firsts)

    def check(self, dataset: DatasetResult, first: FieldResult, second: FieldResult) -> None:
        """Compare the records and per-column date counts against the Scan."""
        if self.records != dataset.record_count:
            raise ScanMismatch(
                f"records: the second pass read {self.records}, the scan {dataset.record_count}"
            )
        for index, field, label in ((0, first, "first"), (1, second, "second")):
            if self.side_present[index] != field.values.count:
                raise ScanMismatch(
                    f"{label} values: the second pass found {self.side_present[index]}, "
                    f"the scan {field.values.count}"
                )
            stats = field.temporal.value if field.temporal.status == "complete" else None
            if stats is None or len(stats.kinds) != 1:
                raise ScanMismatch(f"{label} has no single temporal kind in the scan")
            resolved = stats.ambiguous if self.sides[index].order else 0
            if self.side_placed[index] != stats.kinds[0].count + resolved:
                raise ScanMismatch(
                    f"{label} dates: the second pass found {self.side_placed[index]}, "
                    f"the scan {stats.kinds[0].count + resolved}"
                )
            if self.side_ambiguous[index] != stats.ambiguous - resolved:
                raise ScanMismatch(
                    f"{label} ambiguous dates: the second pass found {self.side_ambiguous[index]}, "
                    f"the scan {stats.ambiguous - resolved}"
                )
        if self.compared + sum(self.excluded.values()) != self.records:
            raise ScanMismatch("the compared and excluded counts do not add up to the records")
        if self.negative + self.zero + self.positive != self.compared:
            raise ScanMismatch("the sign counts do not add up to the compared records")

    def result(
        self,
        source: str,
        dataset: DatasetResult,
        first: FieldResult,
        second: FieldResult,
    ) -> DateDeltaResult:
        """Return the delta distribution, checked against the Scan."""
        self.check(dataset, first, second)
        excluded = DateOrderExclusions(
            missing=self.excluded[_MISSING],
            not_a_date=self.excluded[_NOT_A_DATE],
            ambiguous=self.excluded[_AMBIGUOUS],
            other_kind=self.excluded[_OTHER_KIND],
        )
        res_first = (
            DateResolution(order=self.sides[0].order, evidence=date_evidence(first))  # type: ignore[arg-type]
            if self.sides[0].order
            else None
        )
        res_second = (
            DateResolution(order=self.sides[1].order, evidence=date_evidence(second))  # type: ignore[arg-type]
            if self.sides[1].order
            else None
        )
        if self.compared == 0:
            return DateDeltaResult(
                accuracy="exact",
                precision="exact",
                source=source,  # type: ignore[arg-type]
                temporal_kind=self.temporal_kind,  # type: ignore[arg-type]
                unit=self.unit,  # type: ignore[arg-type]
                records=self.records,
                compared=0,
                excluded=excluded,
                negative=0,
                zero=0,
                positive=0,
                numeric=None,
                quantiles=[],
                histogram=None,
                resolution_first=res_first,
                resolution_second=res_second,
            )

        if self.table is not None:
            pairs = sorted(self.table.items(), key=lambda item: item[0])
            fractions = exact_quantile_fractions(pairs, self.compared)
            quantiles = [
                Quantile(
                    level=level[0] / level[1],
                    value=output_number(val),
                    accuracy="exact",
                )
                for level, val in zip(QUANTILE_LEVELS, fractions, strict=True)
            ]
            stats = _stats(self.numeric, self.records, quantiles[2].value, self.max_values)
            minimum, maximum = Fraction(pairs[0][0]), Fraction(pairs[-1][0])
            histogram: DenseHistogram | BinnedHistogram
            if self.unit == "days" and maximum - minimum < DENSE_DOMAIN_MAX:
                integers = [(int(value), count) for value, count in pairs]
                top = max(count for _, count in integers)
                modes = [value for value, count in integers if count == top]
                histogram = DenseHistogram(
                    count=self.compared,
                    min=integers[0][0],
                    max=integers[-1][0],
                    distinct=len(integers),
                    values=[ValueCountNumber(value=v, count=c) for v, c in integers],
                    modes=modes[:MAX_MODES],
                    modes_truncated=len(modes) > MAX_MODES,
                    median=quantiles[2],
                    quantiles=quantiles,
                )
            else:
                edges = BinEdges(linear_edges(minimum, maximum, self.bins))
                counts = [0] * edges.bins
                for number, occurrences in pairs:
                    counts[edges.index(number)] += occurrences
                histogram = _binned(edges.edges, counts, self.compared, stats, quantiles, "range")
            return DateDeltaResult(
                accuracy="exact",
                precision="exact",
                source=source,  # type: ignore[arg-type]
                temporal_kind=self.temporal_kind,  # type: ignore[arg-type]
                unit=self.unit,  # type: ignore[arg-type]
                records=self.records,
                compared=self.compared,
                excluded=excluded,
                negative=self.negative,
                zero=self.zero,
                positive=self.positive,
                numeric=stats,
                quantiles=quantiles,
                histogram=histogram,
                resolution_first=res_first,
                resolution_second=res_second,
            )

        grid = self.grid
        assert grid is not None
        assert self.numeric.minimum is not None and self.numeric.maximum is not None
        minimum, maximum = Fraction(self.numeric.minimum), Fraction(self.numeric.maximum)
        exponent = smallest_exponent(minimum, maximum, self.bins)
        shift = exponent - grid.exponent
        merged: dict[int, int] = {}
        for index, occurrences in grid.counts.items():
            merged[index >> shift] = merged.get(index >> shift, 0) + occurrences
        if sum(merged.values()) != self.compared:
            raise ScanMismatch("the bins of the deltas do not add up to their count")
        low, high = min(merged), max(merged)
        width = Fraction(2) ** exponent
        grid_edges = [minimum, *(index * width for index in range(low + 1, high + 1)), maximum]
        counts = [merged.get(index, 0) for index in range(low, high + 1)]
        quantiles = binned_quantiles(grid_edges, counts, self.compared, minimum, maximum)
        stats = _stats(self.numeric, self.records, None, self.max_values)
        histogram = _binned(grid_edges, counts, self.compared, stats, quantiles, "grid")
        return DateDeltaResult(
            accuracy="exact_counts",
            precision="exact",
            source=source,  # type: ignore[arg-type]
            temporal_kind=self.temporal_kind,  # type: ignore[arg-type]
            unit=self.unit,  # type: ignore[arg-type]
            records=self.records,
            compared=self.compared,
            excluded=excluded,
            negative=self.negative,
            zero=self.zero,
            positive=self.positive,
            numeric=stats,
            quantiles=quantiles,
            histogram=histogram,
            resolution_first=res_first,
            resolution_second=res_second,
        )
