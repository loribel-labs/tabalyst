# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The rows whose key was probably changed, searched among the deleted and the added rows
of a comparison by key. It only points at them: every count of the comparison stays."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter, deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from hashlib import blake2b
from pathlib import Path
from typing import Final, Literal

from tabalyst.compare.natures import (
    NATURES,
    DateOrder,
    Nature,
    is_date,
    nature_of,
    one_number,
)
from tabalyst.compare.rules import Row, Rules
from tabalyst.compare.tempdb import MIB, TemporaryDatabase, storage_failure

MIN_FILLED_VALUES: Final = 2
"""Fewest values, besides the key, that a row must hold for its content to tell it from
another: with fewer, two rows are often alike by chance."""

MAX_NEAR_ROWS: Final = 50
"""Rows alike held to be compared with the next ones. Beyond it none of them can be told
from the others at a bounded cost: they are undecided."""

ROW_BYTES: Final = 200
"""Memory a row takes in the database besides its texts, sorted once."""

ORDER_BYTES: Final = 40
"""Memory the order of the dates of a row takes, for the keys that are dates."""

MARK_BYTES: Final = 75
"""Memory an entry of the set of the marks takes."""

CACHE_BYTES: Final = 16 * MIB

PROGRESS_STEPS: Final = 100_000
"""Readings of a row between two calls of the progress callback: a short search says
nothing."""

_BATCH: Final = 5_000
_FLOAT_ERROR: Final = 1e-12
"""Relative error, generous, of a sum of binary numbers: it widens a first sorting, whose
matches are then checked in decimal."""

_DELETED: Final = 0
_ADDED: Final = 1

_Clue = Literal["content", "name"]
_Number = tuple[int, str, float]


@dataclass(frozen=True)
class KeyChange:
    """A deleted row and the added row that is probably the same one, with their records
    from 1, their keys, and which of the two clues says so."""

    reference_record: int
    compared_record: int
    before: str
    after: str
    nature: Nature
    same_content: bool
    rewritten_key: bool


@dataclass(frozen=True)
class KeyChanges:
    """The probable changes of keys: ``pairs = same_content + rewritten_key - both``.

    The undecided rows have a clue too, but more than one row could fit them.
    ``natures`` is the one of each change of key, most frequent first.
    """

    pairs: int = 0
    same_content: int = 0
    rewritten_key: int = 0
    both: int = 0
    undecided_deleted: int = 0
    undecided_added: int = 0
    natures: tuple[tuple[Nature, int], ...] = ()
    examples: tuple[KeyChange, ...] = ()


def rewritten(key: str) -> str | None:
    """``key`` without what a rewriting often changes: its spaces, its letter case and the
    zeros at its start. ``None`` for an empty key, which says nothing."""
    text = "".join(key.split()).casefold()
    return (text.lstrip("0") or "0") if text else None


def _digest(text: str) -> bytes:
    # A lone surrogate, which a CSV file read with a lenient encoding may hold, has no
    # UTF-8 form of its own.
    return blake2b(text.encode("utf-8", "surrogatepass"), digest_size=16).digest()


@dataclass(eq=False, slots=True)
class _Seen:
    """A row while the rows that may be the same one go by."""

    side: int
    at: int
    total: float
    slack: float
    key: str
    numbers: list[_Number]
    partners: list[_Seen] = field(default_factory=list)
    done: bool = False


class _Progress:
    """The share of the search done, in percent. Each of the ``rows`` to feed is read once
    to be stored, then once for each clue; one that is not stored skips these."""

    def __init__(self, rows: int, report: Callable[[int], None] | None) -> None:
        self._rows = rows
        self._total = rows * (1 + len(_CLUES))
        self._report = report
        self._done = 0
        self._next = PROGRESS_STEPS

    def advance(self, steps: int = 1) -> None:
        self._done += steps
        if self._done >= self._next and self._report is not None:
            self._next = self._done + PROGRESS_STEPS
            # 100 is for the end: the pairs are still to be settled after the last row.
            self._report(min(99, 100 * self._done // max(1, self._total)))

    def read_clue(self, number: int) -> None:
        """Every row was read for the clue ``number``, those that lack it included."""
        self.advance(max(0, self._rows * (2 + number) - self._done))

    def finish(self) -> None:
        if self._total >= PROGRESS_STEPS and self._report is not None:
            self._report(100)


class KeyChangeFinder:
    """Pairs the deleted and the added rows of one compared file on two clues: every other
    compared value is the same, or the key is the same but for its spaces, its case and
    the zeros at its start.

    A value within the tolerance of its column is the same, an ignored column plays no
    part. A pair is kept only when each of its rows has no other candidate for that clue,
    and when the other clue does not contradict it.

    The added rows are fed first, in any order, then the deleted ones. They are held by
    128-bit digests in a database, in memory until its accounted bytes pass
    ``budget_bytes``, then in a temporary file under ``temp_dir``. The result does not
    depend on either. ``close()`` releases both; the errors of the storage are
    ``TemporaryStorageError``.

    ``on_progress`` receives the share of the search done, in percent, from the number of
    ``rows`` that will be fed; it is not called for a short search.
    """

    def __init__(
        self,
        rules: Rules,
        key_index: int,
        max_examples: int,
        budget_bytes: int,
        temp_dir: Path | None = None,
        *,
        rows: int = 0,
        on_progress: Callable[[int], None] | None = None,
    ) -> None:
        self._rules = rules
        self._progress = _Progress(rows, on_progress)
        self._key_index = key_index
        self._max_examples = max_examples
        self._budget = budget_bytes
        self._directory = temp_dir
        self._others = [at for at in rules.compared if at != key_index]
        self._tolerances = {
            at: float(tolerance)
            for at in self._others
            if (tolerance := rules.by_position[at]) is not None
        }
        self._accounted = 0
        self._batch: list[tuple[object, ...]] = []
        self._orders: list[tuple[int, DateOrder | None]] = []
        self._batch_bytes = 0
        # The first bytes of every digest of the added rows: a deleted row with none of
        # them has no clue and is not stored. Given up when they take too much.
        self._marks: set[bytes] | None = set()
        self._database: TemporaryDatabase | None = None
        try:
            self._conn = sqlite3.connect(":memory:", isolation_level=None)
            self._conn.execute("PRAGMA temp_store = MEMORY")
            self._conn.execute(
                "CREATE TABLE rows (side INTEGER, at INTEGER, content BLOB, name BLOB, "
                "total REAL, slack REAL, key TEXT, numbers TEXT)"
            )
            # The order of the dates of a deleted row, only when it may change the nature
            # of its key: the key is a date and the order is not the default one.
            self._conn.execute(
                "CREATE TABLE orders (at INTEGER PRIMARY KEY, date_order TEXT)"
            )
        except sqlite3.Error as exc:
            raise storage_failure(exc) from exc

    @property
    def on_disk(self) -> bool:
        """Whether the rows passed the budget."""
        return self._database is not None

    def add(self, compared_at: int, row: Row) -> None:
        """An added row and its record, from 0."""
        self._store(_ADDED, compared_at, row)

    def delete(self, reference_at: int, row: Row) -> None:
        """A deleted row and its record, from 0, once every added one was fed."""
        self._store(_DELETED, reference_at, row)

    def _store(self, side: int, at: int, row: Row) -> None:
        key = row[self._key_index]
        plain = rewritten(key)
        name = None if plain is None else _digest(plain)
        content, numbers = self._content(row)
        marks = [digest[:8] for digest in (name, content) if digest is not None]
        if self._marks is not None:
            if side == _ADDED:
                self._marks.update(marks)
            elif not any(mark in self._marks for mark in marks):
                marks = []
        if not marks:
            self._progress.advance(1 + len(_CLUES))
            return
        self._progress.advance()
        total = sum(number for _, _, number in numbers)
        slack = sum(self._tolerances[at] for at, _, _ in numbers)
        slack += _FLOAT_ERROR * sum(abs(number) for _, _, number in numbers)
        text = json.dumps(numbers) if numbers else None
        self._batch.append((side, at, content, name, total, slack, key, text))
        self._batch_bytes += ROW_BYTES + sys.getsizeof(key) + len(text or "")
        if side == _DELETED:
            order = self._rules.order_of(row)
            if order != self._rules.date_order and is_date(key):
                self._orders.append((at, order))
                self._batch_bytes += ORDER_BYTES
        if len(self._batch) >= _BATCH:
            self._flush()

    def _content(self, row: Row) -> tuple[bytes | None, list[_Number]]:
        """The digest of the other values, and apart from it the numbers of the columns
        with a tolerance, which the digest only says to be numbers."""
        values = [row[at] for at in self._others]
        if sum(1 for value in values if value.strip()) < MIN_FILLED_VALUES:
            return None, []
        numbers: list[_Number] = []
        if self._tolerances:
            held: list[str | None] = []
            for at, value in zip(self._others, values, strict=True):
                number = one_number(value) if at in self._tolerances else None
                held.append(value if number is None else None)
                if number is not None:
                    numbers.append((at, value, float(number)))
            return _digest(json.dumps(held)), numbers
        return _digest(json.dumps(values)), numbers

    def _flush(self) -> None:
        if not self._batch:
            return
        self._accounted += self._batch_bytes
        try:
            if self._database is not None:
                self._database.ensure_space(self._batch_bytes)
            self._conn.execute("BEGIN")
            self._conn.executemany(
                "INSERT INTO rows VALUES (?, ?, ?, ?, ?, ?, ?, ?)", self._batch
            )
            self._conn.executemany("INSERT INTO orders VALUES (?, ?)", self._orders)
            self._conn.execute("COMMIT")
            self._batch.clear()
            self._orders.clear()
            self._batch_bytes = 0
            if self._database is None and self._accounted > self._budget:
                self._spill()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc
        if self._marks is not None and len(self._marks) * MARK_BYTES > self._budget:
            self._marks = None

    def _spill(self) -> None:
        self._database = TemporaryDatabase(
            self._directory, reserve_bytes=self._accounted, cache_bytes=CACHE_BYTES
        )
        self._conn.backup(self._database.connection)
        self._conn.close()
        self._conn = self._database.connection

    def result(self) -> KeyChanges:
        """What was found, once every row was fed."""
        self._flush()
        try:
            self._conn.execute(
                "CREATE TABLE pairs (clue INTEGER, old_at INTEGER, new_at INTEGER, "
                "before TEXT, after TEXT)"
            )
            self._conn.execute("CREATE TABLE tied (side INTEGER, at INTEGER)")
            self._conn.execute(
                "CREATE TABLE crowd (run INTEGER, side INTEGER, at INTEGER)"
            )
            self._conn.execute("BEGIN")
            for at, clue in enumerate(_CLUES):
                _ClueSearch(
                    self._conn, at, clue, self._rules, self._tolerances, self._progress
                ).run()
                self._progress.read_clue(at)
            self._conn.execute("COMMIT")
            found = self._settle()
            self._progress.finish()
            return found
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def _settle(self) -> KeyChanges:
        """The pairs that the two clues do not contradict, counted."""
        execute = self._conn.execute
        for name, own, other in (
            ("crossed_old", "old_at", "new_at"),
            ("crossed_new", "new_at", "old_at"),
        ):
            execute(f"CREATE TABLE {name} (at INTEGER PRIMARY KEY)")
            execute(
                f"INSERT INTO {name} SELECT {own} FROM pairs "
                f"GROUP BY {own} HAVING MIN({other}) <> MAX({other})"
            )
        same = rewritten_keys = both = 0
        natures: Counter[Nature] = Counter()
        kept: dict[Nature, list[KeyChange]] = {}
        for old_at, new_at, before, after, content, name, order in execute(
            "SELECT old_at, new_at, before, after, MAX(clue = 0), MAX(clue = 1), "
            "(SELECT date_order FROM orders WHERE orders.at = old_at) "
            f"FROM pairs WHERE {_SETTLED} GROUP BY old_at ORDER BY old_at"
        ):
            nature = nature_of(before, after, order or self._rules.date_order)
            natures[nature] += 1
            same += content
            rewritten_keys += name
            both += content and name
            examples = kept.setdefault(nature, [])
            if len(examples) < self._max_examples:
                examples.append(
                    KeyChange(
                        old_at + 1,
                        new_at + 1,
                        before,
                        after,
                        nature,
                        bool(content),
                        bool(name),
                    )
                )
        return KeyChanges(
            pairs=sum(natures.values()),
            same_content=same,
            rewritten_key=rewritten_keys,
            both=both,
            undecided_deleted=self._undecided(_DELETED, "old_at"),
            undecided_added=self._undecided(_ADDED, "new_at"),
            natures=tuple(
                sorted(
                    natures.items(), key=lambda item: (-item[1], NATURES.index(item[0]))
                )
            ),
            examples=self._examples(kept),
        )

    def _undecided(self, side: int, own: str) -> int:
        # A row that one clue cannot settle and the other one does is not undecided.
        found = self._conn.execute(
            "SELECT COUNT(*) FROM (SELECT at FROM tied WHERE side = :side "
            "UNION SELECT at FROM crowd WHERE side = :side AND run IN "
            "(SELECT run FROM crowd GROUP BY run HAVING MIN(side) <> MAX(side)) "
            f"UNION SELECT {own} FROM pairs WHERE NOT ({_SETTLED}) "
            f"EXCEPT SELECT {own} FROM pairs WHERE {_SETTLED})",
            {"side": side},
        ).fetchone()
        return int(found[0])

    def _examples(self, kept: dict[Nature, list[KeyChange]]) -> tuple[KeyChange, ...]:
        """The first pair of each nature in turn, then its second, in file order."""
        taken: list[KeyChange] = []
        for turn in range(max(map(len, kept.values()), default=0)):
            for nature in NATURES:
                examples = kept.get(nature, [])
                if turn < len(examples) and len(taken) < self._max_examples:
                    taken.append(examples[turn])
        return tuple(sorted(taken, key=lambda change: change.reference_record))

    def close(self) -> None:
        """Release the memory and delete the temporary database."""
        self._batch.clear()
        self._marks = None
        if self._database is None:
            self._conn.close()
        else:
            self._database.close()


_CLUES: Final[tuple[_Clue, ...]] = ("content", "name")

_SETTLED: Final = (
    "old_at NOT IN (SELECT at FROM crossed_old) "
    "AND new_at NOT IN (SELECT at FROM crossed_new)"
)


class _ClueSearch:
    """One reading of the stored rows in the order of a clue: the rows with the same digest
    follow each other, those with near numbers too, since the sums of two rows within
    their tolerances are within the sum of these. A few rows are enough to hold."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        number: int,
        clue: _Clue,
        rules: Rules,
        tolerances: dict[int, float],
        progress: _Progress,
    ) -> None:
        self._conn = connection
        self._progress = progress
        self._number = number
        self._clue = clue
        self._rules = rules
        self._tolerances = tolerances
        self._pairs: list[tuple[int, int, int, str, str]] = []
        self._tied: list[tuple[int, int]] = []
        self._crowd: list[tuple[int, int, int]] = []

    def _rows(self) -> Iterator[tuple[bytes, _Seen]]:
        numbers = "total, slack, key, numbers"
        if self._clue == "name":
            numbers = "0.0, 0.0, key, NULL"
        for digest, side, at, total, slack, key, texts in self._conn.execute(
            f"SELECT {self._clue}, side, at, {numbers} FROM rows "
            f"WHERE {self._clue} IS NOT NULL ORDER BY 1, 4, 2, 3"
        ):
            # An infinite sum is stored as such, but a sum that has none is NULL.
            held = [] if texts is None else json.loads(texts)
            yield digest, _Seen(side, at, total or 0.0, slack or 0.0, key, held)

    def run(self) -> None:
        window: deque[_Seen] = deque()
        current: bytes | None = None
        crowded: _Seen | None = None
        # Told apart from the runs of the other clue by its parity.
        run = self._number
        for digest, row in self._rows():
            self._progress.advance()
            if digest != current:
                self._finish(window)
                current, crowded = digest, None
            while window and not _near(window[0], row):
                self._leave(window.popleft())
            if crowded is None and len(window) >= MAX_NEAR_ROWS:
                run += len(_CLUES)
                for seen in window:
                    self._crowded(run, seen)
                window.clear()
                crowded = row
            if crowded is not None:
                # A row near a crowded one may be the same as it: it cannot be told either.
                if _near(crowded, row):
                    self._crowded(run, row)
                    crowded = row
                    continue
                crowded = None
            for seen in window:
                if seen.side != row.side and self._fits(seen, row):
                    seen.partners.append(row)
                    row.partners.append(seen)
            window.append(row)
            if len(self._pairs) + len(self._tied) + len(self._crowd) >= _BATCH:
                self._write()
        self._finish(window)
        self._write()

    def _fits(self, one: _Seen, other: _Seen) -> bool:
        for (at, before, first), (_, after, second) in zip(
            one.numbers, other.numbers, strict=True
        ):
            if before == after:
                continue
            most = self._tolerances[at] + _FLOAT_ERROR * (abs(first) + abs(second))
            if abs(first - second) > most or self._rules.differs(at, before, after):
                return False
        return True

    def _finish(self, window: deque[_Seen]) -> None:
        while window:
            self._leave(window.popleft())

    def _leave(self, row: _Seen) -> None:
        """No other row can be the same as ``row``: its candidates are all known. Those of
        a candidate still in the window are not: the last one to leave tells the pair."""
        row.done = True
        if len(row.partners) == 1:
            partner = row.partners[0]
            if not partner.done:
                return
            if len(partner.partners) == 1:
                old, new = (row, partner) if row.side == _DELETED else (partner, row)
                self._pairs.append((self._number, old.at, new.at, old.key, new.key))
            else:
                self._tied.append((row.side, row.at))
        elif row.partners:
            self._tied.append((row.side, row.at))
            self._release(row)

    def _release(self, row: _Seen) -> None:
        """Settle the rows that left before ``row``, their only candidate, which is not
        theirs alone."""
        for partner in row.partners:
            if partner.done and len(partner.partners) == 1:
                self._tied.append((partner.side, partner.at))

    def _crowded(self, run: int, row: _Seen) -> None:
        self._crowd.append((run, row.side, row.at))
        if row.partners:
            self._tied.append((row.side, row.at))
        self._release(row)

    def _write(self) -> None:
        for table, marks, found in (
            ("pairs", "?, ?, ?, ?, ?", self._pairs),
            ("tied", "?, ?", self._tied),
            ("crowd", "?, ?, ?", self._crowd),
        ):
            self._conn.executemany(f"INSERT INTO {table} VALUES ({marks})", found)
            found.clear()


def _near(earlier: _Seen, later: _Seen) -> bool:
    """Whether two rows of one digest may be the same, from the sums of their numbers."""
    return not later.total - earlier.total > earlier.slack + later.slack
