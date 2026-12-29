# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What counts as a difference in one comparison: the ignored columns, the tolerance of
each column on its numbers and the order of the ambiguous dates of each row."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final, Literal

from tabalyst.compare.natures import DATE_ORDERS, DateOrder, tolerated_gap
from tabalyst.errors import ConfigurationError, InputError

Row = tuple[str, ...]

AutoDateOrder = Literal["auto"]
"""What asks to search for the order of the dates, in place of an order."""

AUTO: Final[AutoDateOrder] = "auto"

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


@dataclass(frozen=True)
class DateOrderBy:
    """The column whose value gives the order of the dates of a row, and the order of each
    of its values, compared as exact texts. ``orders`` is empty only to search for the
    orders of this column."""

    column: str
    orders: Mapping[str, DateOrder] = field(default_factory=dict)


def parse_date_orders(
    texts: Sequence[str], column: str | None = None
) -> tuple[DateOrder | AutoDateOrder | None, DateOrderBy | None]:
    """Read ``ORDER``, the default one, and ``VALUE=ORDER`` for the rows that have this
    value in ``column``. The last ``=`` is the separator, since a value may hold one; an
    empty value stands for the empty cells. ``auto`` alone asks to search for the orders,
    those of ``column`` when it is given.

    Raises ``ConfigurationError`` for an unknown order, for an order given twice or beside
    ``auto``, and for values without a column or a column without values.
    """
    if any(text.strip().casefold() == AUTO for text in texts):
        if len(texts) > 1:
            raise ConfigurationError(
                "--date-order auto searches for every order: remove the other --date-order."
            )
        return AUTO, None if column is None else DateOrderBy(column)
    default: DateOrder | None = None
    orders: dict[str, DateOrder] = {}
    for text in texts:
        value, separator, name = text.rpartition("=")
        order = next((o for o in DATE_ORDERS if o == name.strip().casefold()), None)
        if order is None:
            raise ConfigurationError(
                f"--date-order {text!r} is not a date order: give dmy, day first, mdy, "
                "month first, or auto to search for it, or VALUE=dmy with "
                "--date-order-by COLUMN."
            )
        if value in orders if separator else default is not None:
            of = f"value {value!r}" if separator else "every row"
            raise ConfigurationError(f"--date-order is given twice for {of}.")
        if not separator:
            default = order
        elif column is None:
            raise ConfigurationError(
                f"--date-order {text!r} gives the order of a value: name its column "
                "with --date-order-by COLUMN."
            )
        else:
            orders[value] = order
    if column is None:
        return default, None
    if not orders:
        raise ConfigurationError(
            f"--date-order-by {column!r} needs the order of at least one value: add "
            "--date-order VALUE=dmy or --date-order VALUE=mdy, or --date-order auto to "
            "search for them."
        )
    return default, DateOrderBy(column, orders)


def decimal_text(value: Decimal) -> str:
    """The digits of ``value`` without useless zeros: ``0.5`` for ``0.50``."""
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > _PLAIN_EXPONENT:
        return str(value)
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def order_column(columns: tuple[str, ...], name: str) -> int:
    """The position of the column of ``--date-order-by``; raises ``InputError`` when it is
    not in the header once."""
    count = columns.count(name)
    if count != 1:
        where = "not in the header" if not count else "in the header several times"
        raise InputError(f"--date-order-by: column {name!r} is {where}.")
    return columns.index(name)


def _order_column(columns: tuple[str, ...], by: DateOrderBy | None) -> int | None:
    if by is None:
        return None
    at = order_column(columns, by.column)
    if not by.orders:
        raise InputError("--date-order-by needs the order of at least one value.")
    for order in by.orders.values():
        if order not in DATE_ORDERS:
            raise InputError(f"Unknown date order {order!r}: use dmy or mdy.")
    return at


class Rules:
    """The rules of one comparison, the same for every file, applied to its ``columns``.

    A name of ``ignored`` stands for every column that has it. ``compared`` holds the
    positions of the other columns, from 0. Raises ``InputError`` when a named column is
    not in the header, for the ``key`` ignored or given a tolerance, for a tolerance on
    an ignored column, when no column is left to compare, and for a ``date_order_by``
    without a value or whose column is in the header several times.

    ``date_order`` is the order of the rows that ``date_order_by`` does not settle.
    """

    def __init__(
        self,
        columns: tuple[str, ...],
        *,
        key: str | None = None,
        ignored: Collection[str] = (),
        tolerances: Tolerances | None = None,
        date_order: DateOrder | None = None,
        date_order_by: DateOrderBy | None = None,
    ) -> None:
        self.columns = columns
        self.date_order = date_order
        self.date_order_by = date_order_by
        self._order_at = _order_column(columns, date_order_by)
        self._orders: Mapping[str, DateOrder] = (
            {} if date_order_by is None else date_order_by.orders
        )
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

    def order_of(self, row: Row) -> DateOrder | None:
        """How to read the dates of a pair, in every file, from its reference row."""
        if self._order_at is None:
            return self.date_order
        return self._orders.get(row[self._order_at], self.date_order)

    def order_value(self, row: Row) -> str | None:
        """The value of a reference row that settles its order, ``None`` when it is not
        one of ``date_order_by``."""
        value = None if self._order_at is None else row[self._order_at]
        return value if value in self._orders else None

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
