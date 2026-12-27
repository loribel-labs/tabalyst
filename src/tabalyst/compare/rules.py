# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What counts as a difference in one comparison: the ignored columns, the tolerance of
each column on its numbers and the order of its ambiguous dates."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final

from tabalyst.compare.natures import DateOrder, tolerated_gap
from tabalyst.errors import ConfigurationError, InputError

Row = tuple[str, ...]

_TOLERANCE: Final = re.compile(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+")

_PLAIN_EXPONENT: Final = 60
"""Largest exponent, either way, that ``decimal_text`` spells out in digits."""


@dataclass(frozen=True)
class Tolerances:
    """The largest gap accepted between two numbers: ``every`` for the columns that
    ``columns`` does not name, ``None`` to accept none there."""

    every: Decimal | None = None
    columns: Mapping[str, Decimal] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return self.every is not None or bool(self.columns)

    def of(self, column: str) -> Decimal | None:
        """The tolerance of a column, its own one first."""
        return self.columns.get(column, self.every)


def parse_tolerances(texts: Sequence[str]) -> Tolerances:
    """Read ``NUMBER`` and ``COLUMN=NUMBER``, the last ``=`` being the separator since the
    name of a column may hold one. Raises ``ConfigurationError`` for a text that is not a
    positive decimal number or 0, and for a tolerance given twice."""
    every: Decimal | None = None
    columns: dict[str, Decimal] = {}
    for text in texts:
        column, separator, number = text.rpartition("=")
        number = number.strip()
        if _TOLERANCE.fullmatch(number) is None:
            raise ConfigurationError(
                f"--tolerance {text!r} is not a tolerance: give a number from 0 with a "
                "decimal point, such as 0.01, or COLUMN=NUMBER, such as weight=0.5."
            )
        if column in columns if separator else every is not None:
            of = f"column {column!r}" if separator else "every column"
            raise ConfigurationError(f"--tolerance is given twice for {of}.")
        if separator:
            columns[column] = Decimal(number)
        else:
            every = Decimal(number)
    return Tolerances(every, columns)


def decimal_text(value: Decimal) -> str:
    """The digits of ``value`` without useless zeros: ``0.5`` for ``0.50``."""
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > _PLAIN_EXPONENT:
        return str(value)
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


class Rules:
    """The rules of one comparison, the same for every file, applied to its ``columns``.

    A name of ``ignored`` stands for every column that has it. ``compared`` holds the
    positions of the other columns, from 0. Raises ``InputError`` when a named column is
    not in the header, for the ``key`` ignored or given a tolerance, for a tolerance on
    an ignored column, and when no column is left to compare.
    """

    def __init__(
        self,
        columns: tuple[str, ...],
        *,
        key: str | None = None,
        ignored: Collection[str] = (),
        tolerances: Tolerances | None = None,
        date_order: DateOrder | None = None,
    ) -> None:
        self.columns = columns
        self.date_order = date_order
        self.tolerances = tolerances or Tolerances()
        for option, names in (
            ("--ignore", ignored),
            ("--tolerance", self.tolerances.columns),
        ):
            for name in names:
                if name not in columns:
                    raise InputError(f"{option}: column {name!r} is not in the header.")
                if name == key:
                    raise InputError(
                        f"{option}: {name!r} is the key column, whose values match the "
                        "rows as text."
                    )
        both = [name for name in self.tolerances.columns if name in ignored]
        if both:
            raise InputError(
                f"Column {both[0]!r} has a tolerance and is ignored: choose one."
            )
        self.ignored_columns = tuple(
            dict.fromkeys(name for name in columns if name in ignored)
        )
        self.compared = tuple(
            at for at, name in enumerate(columns) if name not in ignored
        )
        if not self.compared:
            raise InputError("Every column is ignored: nothing is left to compare.")
        self.ignored = frozenset(range(len(columns))) - frozenset(self.compared)
        # The key matches the rows as text: its values are the same in the two of them.
        self.by_position = tuple(
            None if name == key or name in ignored else self.tolerances.of(name)
            for name in columns
        )

    @property
    def compared_columns(self) -> tuple[str, ...]:
        """The names of the columns that are not ignored, in the order of the files."""
        return tuple(self.columns[at] for at in self.compared)

    def content(self, row: Row) -> Row:
        """The values of ``row`` that count, ``row`` itself when no column is ignored."""
        return tuple([row[at] for at in self.compared]) if self.ignored else row

    def gap(self, at: int, before: str, after: str) -> Decimal | None:
        """The gap between two different values when the tolerance of the column at ``at``
        accepts it, else ``None``."""
        tolerance = self.by_position[at]
        return None if tolerance is None else tolerated_gap(before, after, tolerance)

    def differs(self, at: int, before: str, after: str) -> bool:
        """Whether two values of a compared column count as a difference."""
        return before != after and self.gap(at, before, after) is None
