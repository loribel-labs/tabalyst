# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The changes repeated in a column, the same value before and the same after, and its
repeated gaps, counted exactly: in memory, then in a temporary SQLite table beyond a
budget."""

from __future__ import annotations

import heapq
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tabalyst.compare.natures import NATURES, Nature
from tabalyst.compare.tempdb import MIB, TemporaryDatabase, storage_failure

MAX_TRANSFORMATIONS: Final = 20
"""Repeated changes listed for each column, the most frequent first."""

PAIR_BYTES: Final = 268
"""Memory a counted pair takes besides its two texts: the slot of the dictionary, the
tuple of the pair with its nature and its count."""

DISK_PAIR_BYTES: Final = 25
"""Bytes of the database per pair beyond its two texts."""

CACHE_BYTES: Final = 16 * MIB

_Pair = tuple[int, str, str, int]
_NATURE_AT: Final = {nature: at for at, nature in enumerate(NATURES)}
_NO_NATURE: Final = -1


@dataclass(frozen=True)
class Transformation:
    """A change found ``count`` times (at least twice) in a column."""

    before: str
    after: str
    nature: Nature
    count: int


@dataclass(frozen=True)
class Transformations:
    """The changes of a column: how many are distinct, how many of these are repeated,
    the differences the repeated ones cover, and the most frequent of them."""

    distinct: int = 0
    repeated: int = 0
    covered: int = 0
    listed: tuple[Transformation, ...] = ()


@dataclass(frozen=True)
class RepeatedGaps:
    """The same counts for the gaps of a column, each written as a text."""

    distinct: int = 0
    repeated: int = 0
    covered: int = 0
    listed: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class _Counted:
    """The counts of the pairs of a column, and the most frequent of the repeated ones."""

    distinct: int
    repeated: int
    covered: int
    listed: tuple[tuple[str, str, int, int], ...]


class ChangeCounter:
    """The exact count of each (column, before, after, nature) and of each gap of a
    column, within one ``budget_bytes``. The nature counts: the same two dates may be one
    date in a row and two in another, whose day and month are in the other order.

    Beyond the budget the counts are added to a temporary database and the memory
    starts again from nothing, so the result never depends on the order of the
    changes. Raises ``TemporaryStorageError`` when that storage fails.
    """

    def __init__(self, budget_bytes: int, temp_dir: Path | None = None) -> None:
        self._budget = budget_bytes
        self._directory = temp_dir
        self._counts: dict[_Pair, int] = {}
        self._accounted = 0
        self._database: TemporaryDatabase | None = None

    @property
    def on_disk(self) -> bool:
        """Whether the counts passed the budget."""
        return self._database is not None

    def add(self, column: int, before: str, after: str, nature: Nature) -> None:
        """Count one change."""
        self._count((column, before, after, _NATURE_AT[nature]))

    def _count(self, pair: _Pair) -> None:
        count = self._counts.get(pair)
        if count is not None:
            self._counts[pair] = count + 1
            return
        self._counts[pair] = 1
        self._accounted += PAIR_BYTES + sys.getsizeof(pair[1]) + sys.getsizeof(pair[2])
        if self._accounted > self._budget:
            self._flush()

    def add_gap(self, series: int, gap: str) -> None:
        """Count one gap of a series, a number from 0 that the caller gives to the gaps of
        one kind in one column."""
        # A negative column number: the gaps share the table and the budget of the changes.
        self._count((-1 - series, gap, "", _NO_NATURE))

    def _flush(self) -> None:
        text = self._accounted + len(self._counts) * DISK_PAIR_BYTES
        try:
            if self._database is None:
                self._database = TemporaryDatabase(
                    self._directory, reserve_bytes=text, cache_bytes=CACHE_BYTES
                )
                self._database.connection.execute(
                    "CREATE TABLE changes (column INTEGER, before TEXT, after TEXT, "
                    "nature INTEGER, count INTEGER, "
                    "PRIMARY KEY (column, before, after, nature)) WITHOUT ROWID"
                )
            else:
                self._database.ensure_space(text)
            connection = self._database.connection
            connection.execute("BEGIN")
            # Sorted, the pairs reach the pages of the table in their order.
            connection.executemany(
                "INSERT INTO changes VALUES (?, ?, ?, ?, ?) ON CONFLICT "
                "DO UPDATE SET count = count + excluded.count",
                ((*pair, count) for pair, count in sorted(self._counts.items())),
            )
            connection.execute("COMMIT")
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc
        self._counts.clear()
        self._accounted = 0

    def results(self) -> dict[int, Transformations]:
        """The changes of each column that has one, by column number. At equal counts,
        the changes are listed in the order of their texts."""
        return {
            column: Transformations(
                counted.distinct,
                counted.repeated,
                counted.covered,
                tuple(
                    Transformation(before, after, NATURES[nature], count)
                    for before, after, nature, count in counted.listed
                ),
            )
            for column, counted in self._counted().items()
            if column >= 0
        }

    def gaps(self) -> dict[int, RepeatedGaps]:
        """The gaps of each series that has one, listed as the changes are."""
        return {
            -1 - column: RepeatedGaps(
                counted.distinct,
                counted.repeated,
                counted.covered,
                tuple((gap, count) for gap, _, _, count in counted.listed),
            )
            for column, counted in self._counted().items()
            if column < 0
        }

    def _counted(self) -> dict[int, _Counted]:
        if self._database is None:
            return self._from_memory()
        if self._counts:
            self._flush()
        try:
            return self._from_disk(self._database.connection)
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def _from_memory(self) -> dict[int, _Counted]:
        totals: dict[int, list[int]] = {}
        repeated: dict[int, list[tuple[int, str, str, int]]] = {}
        for (column, before, after, nature), count in self._counts.items():
            total = totals.setdefault(column, [0, 0, 0])
            total[0] += 1
            if count > 1:
                total[1] += 1
                total[2] += count
                repeated.setdefault(column, []).append((-count, before, after, nature))
        return {
            column: _Counted(
                distinct,
                several,
                covered,
                tuple(
                    (before, after, nature, -count)
                    for count, before, after, nature in heapq.nsmallest(
                        MAX_TRANSFORMATIONS, repeated.get(column, ())
                    )
                ),
            )
            for column, (distinct, several, covered) in totals.items()
        }

    def _from_disk(self, connection: sqlite3.Connection) -> dict[int, _Counted]:
        totals = connection.execute(
            "SELECT column, COUNT(*), SUM(count > 1), "
            "SUM(CASE WHEN count > 1 THEN count ELSE 0 END) "
            "FROM changes GROUP BY column"
        ).fetchall()
        # The binary order of UTF-8 is that of the characters, as in memory.
        return {
            column: _Counted(
                distinct,
                several,
                covered,
                tuple(
                    connection.execute(
                        "SELECT before, after, nature, count FROM changes "
                        "WHERE column = ? AND count > 1 "
                        "ORDER BY count DESC, before, after, nature LIMIT ?",
                        (column, MAX_TRANSFORMATIONS),
                    )
                ),
            )
            for column, distinct, several, covered in totals
        }

    def close(self) -> None:
        """Release the memory and delete the temporary database."""
        self._counts.clear()
        if self._database is not None:
            self._database.close()
