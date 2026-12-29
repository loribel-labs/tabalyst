# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The search for the order of the dates (``--date-order auto``): what the dates with one
reading prove for the whole files, or for each value of a column."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from typing import Final, Literal, get_args

from tabalyst.compare.natures import DateOrder, date_reading
from tabalyst.compare.rules import DateOrderBy
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records

MIN_PROOF_ROWS: Final = 10
"""Fewest rows of one file that prove an order. Rows and not dates: the dates of a row come
from one source, so nine of them prove hardly more than one."""

MAX_ORDER_VALUES: Final = 1000
"""Most values of a column that can give the order: beyond it, the column identifies rows
more than it names a source, and fits any mix of orders by chance."""

BATCH_ROWS: Final = 10_000

DateOrderOutcome = Literal["by_column", "one_order", "not_found"]

DateOrderProblem = Literal[
    "no_proof", "few_proofs", "no_column", "no_value", "too_many_values"
]
"""Why no order was found: no date reads in one order only, too few rows have one, both
orders are there and no column explains them, no value of the column asked for proves one,
or this column has too many values."""

DATE_ORDER_PROBLEMS: Final[tuple[DateOrderProblem, ...]] = get_args(DateOrderProblem)

# The only dates that depend on the order: ``date_reading`` costs far more than this.
_YEAR_LAST = re.compile(r"\s*[0-9]{1,2}([-/.])[0-9]{1,2}\1[0-9]{4}\s*")

# What the dates of a row prove, as one integer: the two lowest bits, then its dates that
# read in two ways.
_DAY, _MONTH, _TWO_WAYS = 1, 2, 4


@dataclass(frozen=True)
class Proofs:
    """The ``rows`` of a file, or those with one value, and what their dates prove.

    ``day_first`` and ``month_first`` count the rows with a date that reads in this order
    only: a row with both kinds is in the two of them. ``two_ways`` counts the dates, not
    the rows, that the order would settle.
    """

    rows: int = 0
    day_first: int = 0
    month_first: int = 0
    two_ways: int = 0


@dataclass(frozen=True)
class ValueProofs:
    """A value of the column that gives the order, with the order found, ``None`` when it
    proves none, and its proofs in each file read."""

    value: str
    date_order: DateOrder | None
    files: tuple[Proofs, ...]


@dataclass(frozen=True)
class DateOrderSearch:
    """What the search found.

    ``files`` holds the proofs of the reference, then of the starting file when there is
    one. ``column`` gives the order for the outcome ``by_column``, and ``values`` its values
    in the reference; they are also there when the column ``asked`` for proves nothing.
    ``others`` names the other columns that explain the orders without a contrary date.
    ``date_order`` is the order of every row for ``one_order``, and ``problem`` is only
    there for ``not_found``.
    """

    outcome: DateOrderOutcome
    files: tuple[Proofs, ...]
    asked: str | None = None
    column: str | None = None
    values: tuple[ValueProofs, ...] = ()
    others: tuple[str, ...] = ()
    date_order: DateOrder | None = None
    problem: DateOrderProblem | None = None

    @property
    def by(self) -> DateOrderBy | None:
        """The rule that ``--date-order-by`` would give, ``None`` without a column."""
        if self.outcome != "by_column" or self.column is None:
            return None
        return DateOrderBy(
            self.column,
            {
                entry.value: entry.date_order
                for entry in self.values
                if entry.date_order is not None
            },
        )

    @property
    def options(self) -> tuple[str, ...]:
        """The options that give the same orders without a search, empty when none was
        found."""
        by = self.by
        if by is not None:
            options = ["--date-order-by", by.column]
            for value, order in by.orders.items():
                options += ["--date-order", f"{value}={order}"]
            return tuple(options)
        return () if self.date_order is None else ("--date-order", self.date_order)


def search_date_order(
    reference: Path,
    start: Path | None,
    *,
    columns: Sequence[str],
    config: CsvConfig,
    asked: str | None = None,
    key: str | None = None,
    ignored: Collection[str] = (),
    on_rows: Callable[[int], None] | None = None,
) -> DateOrderSearch:
    """Read the reference, then the starting file, to find the order of their dates.

    The compared files are not read: a cleaning may have swapped the day and the month, and
    its mistake would then become the rule. A date of an ``ignored`` column proves nothing,
    but such a column can give the order. ``asked`` is the column to use, in the header
    once; without it, the column is searched for among those that have no such date and are
    not the ``key``. ``on_rows`` receives the rows read so far, both files together.
    """
    files: list[_FileProofs] = []
    read = 0
    for path in (reference,) if start is None else (reference, start):
        found = _FileProofs(columns, asked=asked, key=key, ignored=ignored)
        with open_records(path, config) as records:
            rows = iter(records)
            while batch := list(islice(rows, BATCH_ROWS)):
                found.add(batch)
                read += len(batch)
                if on_rows is not None:
                    on_rows(read)
        files.append(found)
    totals = tuple(_proofs(found.flags) for found in files)
    if asked is not None:
        return _asked_column(files, totals, asked, columns.index(asked))
    day = max(entry.day_first for entry in totals)
    month = max(entry.month_first for entry in totals)
    if not day and not month:
        return DateOrderSearch("not_found", totals, problem="no_proof")
    if day and month:
        return _best_column(files, totals, columns)
    order = proven_order(totals)
    if order is None:
        return DateOrderSearch("not_found", totals, problem="few_proofs")
    return DateOrderSearch("one_order", totals, date_order=order)


def proven_order(files: Sequence[Proofs]) -> DateOrder | None:
    """The only order that the rows of ``files`` prove, with enough of them in one file,
    ``None`` when a single date is contrary."""
    day = max(entry.day_first for entry in files)
    month = max(entry.month_first for entry in files)
    if day and month:
        return None
    if day >= MIN_PROOF_ROWS:
        return "dmy"
    return "mdy" if month >= MIN_PROOF_ROWS else None


class _FileProofs:
    """The proofs of one file, by value of each column that may give the order."""

    def __init__(
        self,
        columns: Sequence[str],
        *,
        asked: str | None,
        key: str | None,
        ignored: Collection[str],
    ) -> None:
        self.flags: Counter[int] = Counter()
        self.dated: set[int] = set()
        """The columns with a date that depends on the order."""
        self._proving = [name not in ignored for name in columns]
        self.values: dict[int, Counter[tuple[str, int]]] = {
            at: Counter()
            for at, name in enumerate(columns)
            if (name == asked if asked is not None else name and name != key)
            # --date-order-by could not name a column that the header repeats.
            and columns.count(name) == 1
        }

    def add(self, rows: Sequence[Sequence[str]]) -> None:
        flags = [0] * len(rows)
        cells = list(zip(*rows, strict=True))
        for at, column in enumerate(cells):
            marks = _marks(set(column))
            if not marks:
                continue
            self.dated.add(at)
            if self._proving[at]:
                for row, text in enumerate(column):
                    mark = marks.get(text)
                    if mark is None:
                        continue
                    if mark == _TWO_WAYS:
                        flags[row] += _TWO_WAYS
                    else:
                        flags[row] |= mark
        self.flags.update(flags)
        for at in list(self.values):
            counts = self.values[at]
            counts.update(zip(cells[at], flags, strict=True))
            # Many flags for a value make many entries: only then are the values counted.
            if len(counts) > MAX_ORDER_VALUES and self._distinct(at) > MAX_ORDER_VALUES:
                del self.values[at]

    def _distinct(self, at: int) -> int:
        return len({value for value, _ in self.values[at]})

    def by_value(self, at: int) -> dict[str, Proofs]:
        """The proofs of each value, in the order of the file."""
        flags: dict[str, Counter[int]] = {}
        for (value, flag), count in self.values[at].items():
            flags.setdefault(value, Counter())[flag] += count
        return {value: _proofs(counts) for value, counts in flags.items()}


def _marks(texts: Collection[str]) -> dict[str, int]:
    """What each date that depends on the order adds to the flags of its row."""
    marks = {}
    for text in texts:
        if _YEAR_LAST.fullmatch(text) is None:
            continue
        reading = date_reading(text)
        if reading is not None:
            marks[text] = {"dmy": _DAY, "mdy": _MONTH, "both": _TWO_WAYS}[reading]
    return marks


def _proofs(flags: Counter[int]) -> Proofs:
    return Proofs(
        rows=flags.total(),
        day_first=sum(count for flag, count in flags.items() if flag & _DAY),
        month_first=sum(count for flag, count in flags.items() if flag & _MONTH),
        two_ways=sum(flag // _TWO_WAYS * count for flag, count in flags.items()),
    )


def _values(files: Sequence[_FileProofs], at: int) -> tuple[ValueProofs, ...] | None:
    """The values that the reference has in a column, the only ones that ``Rules`` looks
    up; ``None`` when the column has too many of them in a file."""
    if any(at not in found.values for found in files):
        return None
    reference, *others = [found.by_value(at) for found in files]
    values = []
    for value, first in reference.items():
        proofs = (first, *(other.get(value, Proofs()) for other in others))
        values.append(ValueProofs(value, proven_order(proofs), proofs))
    return tuple(values)


def _asked_column(
    files: Sequence[_FileProofs], totals: tuple[Proofs, ...], asked: str, at: int
) -> DateOrderSearch:
    """The order of each value on its own: the column is known to be the right one, so a
    contrary date leaves out its value and not the others."""
    values = _values(files, at)
    problem: DateOrderProblem | None = None
    if values is None:
        problem = "too_many_values"
    elif not any(entry.day_first or entry.month_first for entry in totals):
        problem = "no_proof"
    elif all(entry.date_order is None for entry in values):
        problem = "no_value"
    return DateOrderSearch(
        "by_column" if problem is None else "not_found",
        totals,
        asked=asked,
        column=asked,
        values=values or (),
        problem=problem,
    )


def _best_column(
    files: Sequence[_FileProofs], totals: tuple[Proofs, ...], columns: Sequence[str]
) -> DateOrderSearch:
    """The column that explains both orders without a contrary date: the one that settles
    the most dates, then that reads the most proofs, then with the fewest values, then the
    first one."""
    found: list[tuple[tuple[int, int, int, int], tuple[ValueProofs, ...]]] = []
    for at in range(len(columns)):
        # A date column explains itself: each of its values reads in one way. The values
        # are those of the reference, so a stray date in the starting file does not count.
        if at in files[0].dated:
            continue
        values = _values(files, at)
        if values is None or _is_contradicted(values):
            continue
        read = [entry for entry in values if entry.date_order is not None]
        if len({entry.date_order for entry in read}) < 2:
            continue
        proofs = [proof for entry in read for proof in entry.files]
        rank = (
            -sum(proof.two_ways for proof in proofs),
            -sum(proof.day_first + proof.month_first for proof in proofs),
            len(values),
            at,
        )
        found.append((rank, values))
    if not found:
        return DateOrderSearch("not_found", totals, problem="no_column")
    found.sort(key=lambda entry: entry[0])
    [(best, values), *others] = found
    return DateOrderSearch(
        "by_column",
        totals,
        column=columns[best[-1]],
        values=values,
        others=tuple(columns[rank[-1]] for rank, _ in others),
    )


def _is_contradicted(values: Sequence[ValueProofs]) -> bool:
    return any(
        any(proof.day_first for proof in entry.files)
        and any(proof.month_first for proof in entry.files)
        for entry in values
    )
