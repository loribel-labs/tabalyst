# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""How far the numbers and the dates of a column moved from the reference: the gaps of the
differences that are another number or another date, in fixed intervals."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Final, Literal

from tabalyst.compare.natures import DateOrder, Nature, date_gap, number_gap
from tabalyst.compare.rules import decimal_text
from tabalyst.compare.transformations import ChangeCounter, RepeatedGaps

GapKind = Literal["numbers", "dates"]
GAP_KINDS: Final[tuple[GapKind, ...]] = ("numbers", "dates")

NUMBER_BOUNDS: Final[tuple[Decimal, ...]] = (
    *(Decimal(digit).scaleb(power) for power in range(-2, 12) for digit in (1, 2, 5)),
    Decimal(10) ** 12,
)
"""The bounds of the intervals of the numbers: 1, 2, 5, 10, 20, 50 and so on, from 0.01 to
a million million. They are the same for every column and file, so that one reading is
enough and the files read on one scale."""

DAY_BOUNDS: Final = tuple(Decimal(days) for days in (1, 2, 8, 31, 366))
"""The same for the dates, in days: less than 1, 1, 2 to 7, 8 to 30, 31 to 365, more."""

_BOUNDS: Final = {"numbers": NUMBER_BOUNDS, "dates": DAY_BOUNDS}
_KIND_OF: Final[dict[Nature, GapKind]] = {
    "other_number": "numbers",
    "ambiguous_number": "numbers",
    "other_date": "dates",
    "ambiguous_date": "dates",
}
_MICROSECOND: Final = timedelta(microseconds=1)
_DAY_MICROSECONDS: Final = Decimal(86_400_000_000)


@dataclass(frozen=True)
class GapInterval:
    """The gaps between two bounds, both negative or 0 for the decreases. The bound the
    nearest to 0 is in the interval, the other one is not; ``None`` is no bound."""

    lower: Decimal | None
    upper: Decimal | None
    count: int


@dataclass(frozen=True)
class Gaps:
    """The gaps of one kind in a column.

    The ``increases`` and the ``decreases`` are the gaps measured; the ``ambiguous``
    differences read in two ways and the ``not_measured`` ones have no gap. ``smallest``
    and ``largest`` are the gaps the nearest to 0 and the farthest, written as ``repeated``
    writes them, with their sign. ``intervals`` go from the first that has a gap to the
    last, without a hole.
    """

    increases: int = 0
    decreases: int = 0
    ambiguous: int = 0
    not_measured: int = 0
    smallest: str | None = None
    largest: str | None = None
    repeated: RepeatedGaps = field(default_factory=RepeatedGaps)
    intervals: tuple[GapInterval, ...] = ()

    @property
    def measured(self) -> int:
        """The differences with a gap."""
        return self.increases + self.decreases


def interval_bounds(kind: GapKind) -> list[tuple[Decimal | None, Decimal | None]]:
    """The bounds of every interval of a kind, from the largest decreases to the largest
    increases."""
    bounds = _BOUNDS[kind]
    return [
        (entry.lower, entry.upper)
        for at in range(-1 - len(bounds), len(bounds) + 1)
        for entry in (_interval(at, bounds, 0),)
    ]


def duration_text(gap: timedelta) -> str:
    """An exact ISO 8601 duration in days, hours, minutes and seconds, with a sign when it
    is negative: ``P1D``, ``-PT1H``."""
    rest = abs(gap)
    seconds = rest.seconds
    parts = [
        (Decimal(seconds // 3600), "H"),
        (Decimal(seconds // 60 % 60), "M"),
        (Decimal(seconds % 60) + Decimal(rest.microseconds).scaleb(-6), "S"),
    ]
    clock = "".join(f"{decimal_text(value)}{unit}" for value, unit in parts if value)
    days = f"{rest.days}D" if rest.days or not clock else ""
    return ("-" if gap < timedelta() else "") + "P" + days + (clock and f"T{clock}")


class _KindTally:
    """The gaps of one kind in one column, fed in any order."""

    __slots__ = ("ambiguous", "counts", "farthest", "nearest", "not_measured")

    def __init__(self) -> None:
        self.ambiguous = self.not_measured = 0
        # From the interval of the largest decreases to the one of the largest increases.
        self.counts: dict[int, int] = {}
        self.nearest: tuple[Decimal, bool, str] | None = None
        self.farthest: tuple[Decimal, bool, str] | None = None

    def add(self, size: Decimal, negative: bool, text: str, at: int) -> None:
        self.counts[at] = self.counts.get(at, 0) + 1
        # At the same distance from 0, the increase is kept, whatever the order.
        found = (size, negative, text)
        if self.nearest is None or found[:2] < self.nearest[:2]:
            self.nearest = found
        if self.farthest is None or (size, not negative) > (
            self.farthest[0],
            not self.farthest[1],
        ):
            self.farthest = found


class GapTally:
    """The gaps of every column, fed one difference at a time in any order. ``changes``
    counts the repeated ones."""

    def __init__(self, columns: int, changes: ChangeCounter) -> None:
        self._changes = changes
        self._found: list[dict[GapKind, _KindTally]] = [{} for _ in range(columns)]

    def add(
        self,
        column: int,
        nature: Nature,
        before: str,
        after: str,
        date_order: DateOrder | None = None,
    ) -> None:
        """A difference of a column; those that are not between two numbers or two dates,
        or that only write the same one in another way, are left out. ``date_order`` is
        the one of the row, which ``nature`` was read with."""
        kind = _KIND_OF.get(nature)
        if kind is None:
            return
        tally = self._found[column].get(kind)
        if tally is None:
            tally = self._found[column][kind] = _KindTally()
        if nature in ("ambiguous_number", "ambiguous_date"):
            tally.ambiguous += 1
            return
        if kind == "numbers":
            number = number_gap(before, after)
            if number is None:
                # Such as 1,234 changed to 5: another number, but not by how much.
                tally.ambiguous += 1
                return
            size, negative, text = number.copy_abs(), number < 0, decimal_text(number)
        else:
            time = date_gap(before, after, date_order)
            if time == "ambiguous":
                tally.ambiguous += 1
                return
            if not isinstance(time, timedelta):
                tally.not_measured += 1
                return
            negative = time < timedelta()
            size = Decimal(abs(time) // _MICROSECOND) / _DAY_MICROSECONDS
            text = duration_text(time)
        at = bisect_right(_BOUNDS[kind], size)
        tally.add(size, negative, text, -1 - at if negative else at)
        self._changes.add_gap(2 * column + GAP_KINDS.index(kind), text)

    def results(self) -> list[dict[GapKind, Gaps]]:
        """The gaps of each column, by kind, once every difference was fed. A kind without
        any difference is left out."""
        repeated = self._changes.gaps()
        return [
            {
                kind: _gaps(
                    tally,
                    _BOUNDS[kind],
                    repeated.get(2 * column + at, RepeatedGaps()),
                )
                for at, kind in enumerate(GAP_KINDS)
                if (tally := found.get(kind)) is not None
            }
            for column, found in enumerate(self._found)
        ]


def _gaps(tally: _KindTally, bounds: Sequence[Decimal], repeated: RepeatedGaps) -> Gaps:
    counts = tally.counts
    return Gaps(
        increases=sum(count for at, count in counts.items() if at >= 0),
        decreases=sum(count for at, count in counts.items() if at < 0),
        ambiguous=tally.ambiguous,
        not_measured=tally.not_measured,
        smallest=None if tally.nearest is None else tally.nearest[2],
        largest=None if tally.farthest is None else tally.farthest[2],
        repeated=repeated,
        intervals=tuple(
            _interval(at, bounds, counts.get(at, 0))
            for at in range(min(counts), max(counts) + 1)
        )
        if counts
        else (),
    )


def _interval(at: int, bounds: Sequence[Decimal], count: int) -> GapInterval:
    place = at if at >= 0 else -1 - at
    near = bounds[place - 1] if place else Decimal(0)
    far = bounds[place] if place < len(bounds) else None
    if at >= 0:
        return GapInterval(near, far, count)
    return GapInterval(
        None if far is None else -far, -near if near else Decimal(0), count
    )
