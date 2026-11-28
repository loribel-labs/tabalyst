# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Accumulator of the numbers of a column described by part of a date (design 20.45).

The date is coded once per batch by a ``DateCoder`` in the ``CodeFeed`` of the
tables (one code holds the year-month, the day of the week and the hour), and the
number converted once by the ``ColumnFeed`` of the pairs, whatever the number of
analyses that read them. Each pair keeps, for every period, day of the week and
hour, the moments and the partial sums of its numbers, as ``category_stats`` does
for a category, without bins.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections.abc import Sequence

from tabalyst.scanner.correlation_ratio import (
    EMPTY,
    GroupMoments,
    merge,
    moments_of,
    ratio,
)
from tabalyst.scanner.detectors.temporal import kind_of
from tabalyst.scanner.features import MISSING, Coder
from tabalyst.scanner.models import FieldResult, NumericStats
from tabalyst.scanner.planner.facts import date_evidence
from tabalyst.scanner.secondpass.accumulators import ScanMismatch
from tabalyst.scanner.secondpass.crosstab import CodeFeed
from tabalyst.scanner.secondpass.models import (
    DateResolution,
    DateStatsExclusions,
    DateStatsResult,
    MomentSummary,
    PartMoments,
    PeriodMoments,
    StatsAssociation,
)
from tabalyst.scanner.secondpass.parts import month_label
from tabalyst.scanner.secondpass.pearson import ColumnFeed
from tabalyst.scanner.secondpass.replay import Cell, CellReader

# The codes of the rows that take part in no group. ``MISSING`` (-1) is a row
# without a value and ``UNCLASSIFIED`` (-2), which a native JSON value would get
# from the base coder, is read as unplaced.
AMBIGUOUS = -3
UNPLACED = -4
# A code is ``((month * 31 + (day - 1)) * 7 + weekday) * HOUR_SLOTS + slot``:
# slot 0 is a date without an hour, slot ``h + 1`` the hour ``h``.
HOUR_SLOTS = 25
DAYS_PER_MONTH_SLOT = 31
# Partial sums a group keeps before folding them into one, as ``category_stats``.
MAX_PARTS = 64


class DateCoder(Coder):
    """The part of the calendar a value falls in, read as the first pass read it:
    the date detector of the Scan's configuration on the analytical text, in the
    order ``order`` when the evidence of the column chose one (design 20.26). A
    date is placed by the calendar date as written."""

    kind = "date"
    domain = "analytical"

    def __init__(self, reader: CellReader, temporal_kind: str, order: str | None) -> None:
        super().__init__(reader, [])
        self.temporal_kind = temporal_kind
        self.order = order

    def code_strings(self, raws: Sequence[str]) -> list[int]:
        cells = self.reader.cells(raws, numbers=False, dates=self.order or True)
        return [self._code(cell) for cell in cells]

    def code_native(self, native_type: str, value: object) -> int:
        # A JSON number or boolean is never a date for the date detector.
        return UNPLACED

    def _code(self, cell: Cell) -> int:
        if cell.length < 0:
            return MISSING
        moment = cell.moment
        if moment is None:
            return UNPLACED
        if moment.state == "ambiguous":
            return AMBIGUOUS
        value = moment.value
        if moment.state != "matched" or kind_of(value) != self.temporal_kind:
            return UNPLACED
        if self.temporal_kind == "time":
            return value.hour + 1  # type: ignore[attr-defined]
        month = value.year * 12 + value.month - 1  # type: ignore[attr-defined]
        day_key = month * DAYS_PER_MONTH_SLOT + (value.day - 1)  # type: ignore[attr-defined]
        slot = 0 if self.temporal_kind == "date" else value.hour + 1  # type: ignore[attr-defined]
        return (day_key * 7 + value.weekday()) * HOUR_SLOTS + slot  # type: ignore[attr-defined]


def decode(code: int) -> tuple[int, int, int]:
    """The month key (``year * 12 + month - 1``), the day of the week and the
    hour (``-1`` for a date) of a placed code."""
    rest, slot = divmod(code, HOUR_SLOTS)
    day_key, weekday = divmod(rest, 7)
    return day_key // DAYS_PER_MONTH_SLOT, weekday, slot - 1


def decode_day(code: int) -> tuple[int, int, int]:
    """The day key, month key and year of a placed date or datetime code."""
    rest, _ = divmod(code, HOUR_SLOTS)
    day_key, _ = divmod(rest, 7)
    month = day_key // DAYS_PER_MONTH_SLOT
    return day_key, month, month // 12


def day_label(key: int) -> str:
    """``YYYY-MM-DD`` of a day key counted as ``month * 31 + (day - 1)``."""
    month, day_zero = divmod(key, DAYS_PER_MONTH_SLOT)
    return f"{month // 12:04d}-{month % 12 + 1:02d}-{day_zero + 1:02d}"


class _Group:
    """What a period, a day of the week or an hour keeps: the moments and partial
    sums of its numbers, the signs and the rows without a number."""

    __slots__ = ("moments", "negative", "parts", "positive", "value_missing", "zero")

    def __init__(self) -> None:
        self.moments: GroupMoments = EMPTY
        self.parts: list[float] = []
        self.positive = self.negative = self.zero = 0
        self.value_missing = 0

    def add(self, values: list[float]) -> None:
        values.sort()
        self.moments = merge(self.moments, moments_of(values))
        self.parts.append(math.fsum(values))
        if len(self.parts) > MAX_PARTS:
            self.parts[:] = [math.fsum(self.parts)]
        below_zero = bisect_left(values, 0.0)
        not_above = bisect_right(values, 0.0)
        self.negative += below_zero
        self.zero += not_above - below_zero
        self.positive += len(values) - not_above

    def absorb(self, other: _Group) -> None:
        self.moments = merge(self.moments, other.moments)
        self.parts.extend(other.parts)
        self.positive += other.positive
        self.negative += other.negative
        self.zero += other.zero
        self.value_missing += other.value_missing

    def summary(self) -> MomentSummary:
        moments = self.moments
        rows = moments.n + self.value_missing
        if moments.n == 0:
            return MomentSummary(count=0, rows=rows, value_missing=self.value_missing)
        total = math.fsum(self.parts)
        return MomentSummary(
            count=moments.n,
            rows=rows,
            value_missing=self.value_missing,
            min=moments.minimum,
            max=moments.maximum,
            sum=total,
            mean=total / moments.n,
            std=math.sqrt(moments.m2 / moments.n),
            positive=self.positive,
            negative=self.negative,
            zero=self.zero,
        )


class DateStatsAccumulator:
    """The numbers of one column for each period, day of the week and hour of a
    date column, over the rows where both are present, and the rows left out."""

    def __init__(
        self, first: CodeFeed, second: ColumnFeed, *, temporal_kind: str, by_year: bool
    ) -> None:
        self.first = first
        self.second = second
        self.temporal_kind = temporal_kind
        self.by_year = by_year
        self.failure: str | None = None
        self.periods: dict[int, _Group] = {}
        self.weekdays = [_Group() for _ in range(7)]
        self.hours = [_Group() for _ in range(24)]
        self.rows = 0
        self.date_present = 0
        self.placed = 0
        self.date_missing = 0
        self.both_missing = 0
        self.ambiguous = 0
        self.unplaced = 0
        # The numbers of the rows in no group: the extremes of the Scan are
        # checked against them too.
        self.outside = 0
        self.outside_min = math.inf
        self.outside_max = -math.inf

    def _groups(self, code: int) -> tuple[_Group | None, _Group | None, _Group | None]:
        month, weekday, hour = decode(code)
        if self.temporal_kind == "time":
            return None, None, self.hours[hour]
        key = month // 12 if self.by_year else month
        period = self.periods.get(key)
        if period is None:
            period = self.periods[key] = _Group()
        return period, self.weekdays[weekday], (self.hours[hour] if hour >= 0 else None)

    def add(self, codes: list[int], values: list[float | None]) -> None:
        """Account for aligned rows of the date and the number."""
        self.rows += len(codes)
        grouped: dict[int, list[float]] = {}
        without: dict[int, int] = {}
        for code, number in zip(codes, values, strict=True):
            if code >= 0:
                if number is None:
                    without[code] = without.get(code, 0) + 1
                else:
                    bucket = grouped.get(code)
                    if bucket is None:
                        grouped[code] = [number]
                    else:
                        bucket.append(number)
                continue
            if code == MISSING:
                if number is None:
                    self.both_missing += 1
                else:
                    self.date_missing += 1
            elif code == AMBIGUOUS:
                self.ambiguous += 1
            else:
                self.unplaced += 1
            if number is not None:
                self.outside += 1
                self.outside_min = min(self.outside_min, number)
                self.outside_max = max(self.outside_max, number)
        self.date_present += len(codes) - codes.count(MISSING)
        # The numbers of a batch go to each of their groups at once.
        batches: dict[int, list[float]] = {}
        targets: dict[int, _Group] = {}
        for code, numbers in grouped.items():
            self.placed += len(numbers)
            for group in self._groups(code):
                if group is not None:
                    targets[id(group)] = group
                    batches.setdefault(id(group), []).extend(numbers)
        for code, count in without.items():
            self.placed += count
            for group in self._groups(code):
                if group is not None:
                    group.value_missing += count
        for key, numbers in batches.items():
            targets[key].add(numbers)

    def check(self, field: FieldResult, number: NumericStats) -> int:
        """The values the reading found are the Scan's; a difference means the
        analysis was not read as the Scan read the columns. Returns the number of
        ambiguous dates the order of the column resolved."""
        if self.date_present != field.values.count:
            raise ScanMismatch(
                f"the date column holds {self.date_present} values, "
                f"the scan counted {field.values.count}"
            )
        if self.second.numbers != number.count:
            raise ScanMismatch(
                f"the number column holds {self.second.numbers} values, "
                f"the scan counted {number.count}"
            )
        stats = field.temporal.value if field.temporal.status == "complete" else None
        if stats is None or len(stats.kinds) != 1:
            raise ScanMismatch("the scan has no single temporal kind for the field")
        resolved = stats.ambiguous if self.first.coder.order else 0  # type: ignore[attr-defined]
        if self.placed != stats.kinds[0].count + resolved:
            raise ScanMismatch(
                f"dates: the second pass found {self.placed}, "
                f"the scan {stats.kinds[0].count + resolved}"
            )
        if self.ambiguous != stats.ambiguous - resolved:
            raise ScanMismatch(
                f"ambiguous dates: the second pass found {self.ambiguous}, "
                f"the scan {stats.ambiguous - resolved}"
            )
        groups = [*self.periods.values(), *self.weekdays, *self.hours]
        counted = (
            sum(group.moments.n for group in self.hours)
            if self.temporal_kind == "time"
            else sum(group.moments.n for group in self.weekdays)
        )
        if counted + self.outside > number.count:
            raise ScanMismatch("the groups hold more numbers than the scan counted")
        # Only when no number was lost to float64 do the extremes compare.
        if counted + self.outside == number.count and counted:
            lows = [group.moments.minimum for group in groups if group.moments.n]
            highs = [group.moments.maximum for group in groups if group.moments.n]
            low, high = min([*lows, self.outside_min]), max([*highs, self.outside_max])
            if (
                number.min is not None
                and number.max is not None
                and (low != float(number.min) or high != float(number.max))
            ):
                raise ScanMismatch("the extremes of the groups are not the scan's")
        return resolved

    def result(self, source: str, field: FieldResult, number: NumericStats) -> DateStatsResult:
        """The description of the numbers by part of the date, checked against the
        Scan: the rows add up and the values of each column are the ones it counted."""
        self.check(field, number)
        time_only = self.temporal_kind == "time"
        overall = _Group()
        for group in self.hours if time_only else self.weekdays:
            overall.absorb(group)
        counted = overall.moments.n
        # Each list that a kind of date fills holds every number counted.
        lists: list[list[_Group]] = []
        if not time_only:
            lists.extend((list(self.periods.values()), self.weekdays))
        if self.temporal_kind != "date":
            lists.append(self.hours)
        for groups in lists:
            if sum(group.moments.n for group in groups) != counted:
                raise ScanMismatch("the counts of the groups do not add up to the rows counted")
        excluded = DateStatsExclusions(
            date_missing=self.date_missing,
            value_missing=overall.value_missing,
            both_missing=self.both_missing,
            ambiguous=self.ambiguous,
            unplaced=self.unplaced,
        )
        if counted + sum(excluded.model_dump().values()) != self.rows:
            raise ScanMismatch("the counts of the groups do not add up to the rows read")
        order = self.first.coder.order  # type: ignore[attr-defined]
        return DateStatsResult(
            source=source,  # type: ignore[arg-type]
            temporal_kind=self.temporal_kind,  # type: ignore[arg-type]
            granularity="year" if self.by_year else "month",
            date=field.id,
            date_display=field.display,
            rows=self.rows,
            counted=counted,
            excluded=excluded,
            overall=overall.summary(),
            periods=[
                PeriodMoments(
                    period=f"{key:04d}" if self.by_year else month_label(key),
                    **self.periods[key].summary().model_dump(),
                )
                for key in sorted(self.periods)
            ],
            weekdays=(
                []
                if time_only
                else [
                    PartMoments(value=day, **group.summary().model_dump())
                    for day, group in enumerate(self.weekdays)
                ]
            ),
            hours=[
                PartMoments(value=hour, **group.summary().model_dump())
                for hour, group in enumerate(self.hours)
                if group.moments.n or group.value_missing
            ]
            if self.temporal_kind != "date"
            else [],
            by_period=_association([group.moments for group in self.periods.values()]),
            by_weekday=(
                None if time_only else _association([group.moments for group in self.weekdays])
            ),
            resolution=(
                DateResolution(order=order, evidence=date_evidence(field))  # type: ignore[arg-type]
                if order
                else None
            ),
        )


def _association(groups: list[GroupMoments]) -> StatsAssociation:
    found = ratio(groups, 0)
    return StatsAssociation(
        defined=found.score is not None,
        n=found.n,
        groups=found.groups,
        eta_squared=found.eta_squared,
        epsilon_squared=found.epsilon_squared,
        score=found.score,
        reason=found.reason,
    )
