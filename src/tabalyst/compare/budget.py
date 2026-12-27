# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The choice between reading the files in memory and reading them as a stream.

The choice depends on the size of the files and a memory budget only, never on the
machine or a measured time: the same files give the same method everywhere.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from tabalyst.compare.result import Method, Row
from tabalyst.compare.rules import Rules
from tabalyst.errors import InputError

MethodChoice = Literal["auto", "memory", "stream"]

DEFAULT_MEMORY_BUDGET_MB = 1024
MIB = 1024 * 1024

MEMORY_FACTOR = 10
"""Bytes of memory ``memory`` takes per byte of CSV text of the two files.

A row of short values costs a tuple and one string object per value, several times
its text; the alignment adds its index of the compared rows. Measured at 9.8 on two
files of 200,000 rows of 30 short values (78 MiB of CSV, 767 MiB at peak); other
shapes of rows remain to be measured.
"""

MIN_WINDOW = 10_000
"""Fewest reference rows ``stream`` keeps ahead, whatever the budget."""

WINDOW_SAMPLE_ROWS = 1_000
"""Reference rows read before sizing the window of ``stream`` from their memory."""

ROW_INDEX_BYTES = 120
"""Memory a row of the window takes besides its own objects: its slot in the window
and its entry in the index of positions."""

BASE_BYTES = 128 * 1024 * 1024
"""Memory set aside from the budget for the interpreter, the reading and the examples."""

ROWS_SHARE = 0.85
"""Share of the budget, past what is set aside, for the reference rows held: the window
of ``stream`` by order, or its index by key. The index accounts for less than it takes:
the old and new tables of a dictionary live together while it grows."""

CHANGES_SHARE = 0.05
"""Share of the budget, past what is set aside, for the count of the repeated changes."""

MIN_CHANGES_BYTES = 4 * 1024 * 1024
"""Least memory the count of the repeated changes may take, whatever the budget."""

KEY_CHANGES_SHARE = 0.05
"""Share of the budget, past what is set aside, for the rows looked at to find the
changed keys, at least ``MIN_CHANGES_BYTES``."""


@dataclass(frozen=True)
class MethodPlan:
    """The method a comparison will use and why.

    ``requires_confirmation`` is true when ``memory`` was asked for although its
    estimate exceeds the budget: the comparison runs only once confirmed.
    """

    asked: MethodChoice
    method: Method
    memory_budget_bytes: int
    memory_estimate_bytes: int

    @property
    def over_budget(self) -> bool:
        """Whether reading the files in memory would exceed the budget."""
        return self.memory_estimate_bytes > self.memory_budget_bytes

    @property
    def requires_confirmation(self) -> bool:
        """Whether ``memory`` is forced beyond the budget."""
        return self.method == "memory" and self.over_budget


def memory_estimate(
    reference: Path, compared: Sequence[Path], start: Path | None = None
) -> int:
    """The memory ``memory`` needs for the reference, the starting file and the largest
    compared file, from their size on disk: the compared files are held one at a time.

    Raises ``InputError`` when a file cannot be found.
    """
    try:
        largest = max(path.stat().st_size for path in compared)
        size = reference.stat().st_size + largest
        if start is not None:
            size += start.stat().st_size
    except OSError as exc:
        raise InputError(f"Cannot read {exc.filename}: {exc.strerror}.") from exc
    return size * MEMORY_FACTOR


def plan_method(
    reference: Path,
    compared: Sequence[Path],
    *,
    start: Path | None = None,
    method: MethodChoice = "auto",
    memory_budget_mb: int = DEFAULT_MEMORY_BUDGET_MB,
) -> MethodPlan:
    """Choose the method, one for all the compared files: ``memory`` within the budget,
    ``stream`` beyond it, unless one is asked for. Raises ``InputError`` for a budget below 1 MiB."""
    if memory_budget_mb < 1:
        raise InputError("The memory budget must be at least 1 MiB.")
    budget = memory_budget_mb * MIB
    estimate = memory_estimate(reference, compared, start)
    if method == "auto":
        chosen: Method = "memory" if estimate <= budget else "stream"
    else:
        chosen = method
    return MethodPlan(
        asked=method,
        method=chosen,
        memory_budget_bytes=budget,
        memory_estimate_bytes=estimate,
    )


def row_cost(rows: list[Row], rules: Rules | None = None) -> float:
    """The mean memory a reference row takes in the window of ``stream``.

    The size of the tuple and of its strings, as this interpreter counts them, plus
    the entries that index it. Shared objects such as the empty string are counted
    for each use, which errs on the safe side. With ignored columns, the window also
    holds the tuple of the other values, whose strings are those of the row.
    """
    if not rows:
        return float(ROW_INDEX_BYTES)
    total = sum(
        sys.getsizeof(row) + sum(sys.getsizeof(value) for value in row) for row in rows
    )
    if rules is not None and rules.ignored:
        total += len(rows) * sys.getsizeof(rules.content(rows[0]))
    return total / len(rows) + ROW_INDEX_BYTES


def window_for(memory_budget_bytes: int, row_bytes: float) -> int:
    """The reference rows ``stream`` can keep ahead within the budget, at least
    ``MIN_WINDOW``. ``row_bytes`` is the memory one row takes (``row_cost``)."""
    return max(MIN_WINDOW, int(rows_budget(memory_budget_bytes) // max(row_bytes, 1.0)))


def rows_budget(memory_budget_bytes: int) -> int:
    """The accounted bytes the reference rows held by ``stream`` may take."""
    return int(max(memory_budget_bytes - BASE_BYTES, 0) * ROWS_SHARE)


def changes_budget(memory_budget_bytes: int) -> int:
    """The accounted bytes the count of the repeated changes may take before it moves
    to a temporary database."""
    usable = max(memory_budget_bytes - BASE_BYTES, 0)
    return max(MIN_CHANGES_BYTES, int(usable * CHANGES_SHARE))


def key_changes_budget(memory_budget_bytes: int) -> int:
    """The accounted bytes the search of the changed keys may take before it moves to a
    temporary database."""
    usable = max(memory_budget_bytes - BASE_BYTES, 0)
    return max(MIN_CHANGES_BYTES, int(usable * KEY_CHANGES_SHARE))
