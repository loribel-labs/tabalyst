# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The index of the reference rows by key, kept from one compared file to the next: in
memory, then a temporary SQLite table once its accounted bytes pass the budget, on the
model of the Dedup row store."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Final, NamedTuple

from tabalyst.compare.result import IndexStorage, Row, StartRow
from tabalyst.compare.tempdb import MIB, TemporaryDatabase, storage_failure

ENTRY_BYTES: Final = 224
"""Memory an entry takes besides its key and its row: its slot in the dictionary, its
tuple and its numbers."""

START_BYTES: Final = 96
"""Memory the row of the starting file takes besides its values: its tuple and number."""

DISK_ENTRY_BYTES: Final = 58
"""Bytes of the database per entry beyond its text: the numbers, the cell headers of
the table and of the unique index on the key, the JSON brackets."""

COMMIT_INTERVAL: Final = 100_000
"""Operations between two commits. The database is disposable (no journal, no sync),
so a commit only bounds the pending pages, never the durability."""

MIGRATION_CACHE_BYTES: Final = 16 * MIB
"""Page cache of SQLite while the dictionary is still alive, during the migration."""

_LOAD_BATCH: Final = 50_000

_NO_FILE: Final = 0
"""The file of a key that no compared file took yet; the first compared file is 1."""


class Paired(NamedTuple):
    """The reference row a compared row is matched with, by its key, and the row the
    starting file has for it."""

    record: int
    row: Row
    start: StartRow | None = None


class AddedAtStart(NamedTuple):
    """A compared row whose key the starting file has and the reference does not."""

    record: int


class Repeated(NamedTuple):
    """The first row of the same file that has the key of a later one.

    ``nth`` counts the rows that repeat the key in this file so far, this one included.
    ``in_reference`` and ``in_start`` are how many rows repeat it in the reference and in
    the starting file, both read whole before a compared file.
    """

    record: int
    row: Row
    nth: int
    in_reference: int
    in_start: int


class _Start(NamedTuple):
    """The record of a key in the starting file, and its row when it differs from the one
    of the entry."""

    record: int
    row: Row | None


class _Entry(NamedTuple):
    """What the index holds for a key.

    ``record`` is the reference record, or a negative number for a key it lacks: even
    from the starting file, odd from a compared one, so that they never meet. ``file``
    is the last compared file that took the key and ``taken`` its record there: a key
    taken by an earlier file is free for the next one, without rewriting the index
    between two files. ``row`` is the reference row, and
    ``other`` the first row of ``file`` when it differs, which a later row with the key
    is compared with, whole and never by a digest. ``start`` stays from one compared file
    to the next. ``reference_repeats``, ``start_repeats`` and ``repeats`` count the later
    rows with the key in the reference, the starting file and ``file``.
    """

    record: int
    file: int
    taken: int
    reference_repeats: int
    start_repeats: int
    repeats: int
    row: Row
    other: Row | None = None
    start: _Start | None = None


def row_bytes(row: Row) -> int:
    """The memory a row takes, as this interpreter counts its tuple and strings.

    Deterministic for a version of Python, so the same file and budget move the index
    to disk at the same row everywhere.
    """
    return sys.getsizeof(row) + sum(map(sys.getsizeof, row))


class KeyIndex:
    """Each reference row by the value of its key column, with its record number.

    Every reference row is added, then the rows of each compared file are claimed, with
    ``next_file()`` before each file. A starting file is claimed first, with
    ``next_file(starting=True)``: its rows are kept for the compared files.

    A dictionary until its accounted bytes pass ``budget_bytes``, then a SQLite table
    in a private folder created under ``temp_dir`` (the system temporary folder by
    default). The switch depends on the rows only, never on the machine. ``close()``
    deletes the folder; so do garbage collection and the exit of the interpreter.

    Raises ``TemporaryStorageError`` when the temporary storage is unusable or its
    volume lacks the room the database needs.
    """

    def __init__(self, budget_bytes: int, temp_dir: Path | None = None) -> None:
        self._budget = budget_bytes
        self._directory = temp_dir
        self._memory: dict[str, _Entry] | None = {}
        self._accounted = 0
        self._file = _NO_FILE
        self._starting = False
        self._disk: _SqliteIndex | None = None

    @property
    def storage(self) -> IndexStorage:
        """``memory`` until the switch, ``disk`` after it."""
        return "memory" if self._disk is None else "disk"

    def _find(self, key: str) -> _Entry | None:
        if self._memory is not None:
            return self._memory.get(key)
        assert self._disk is not None
        return self._disk.find(key)

    def _insert(self, key: str, entry: _Entry) -> None:
        if self._memory is None:
            assert self._disk is not None
            self._disk.insert(key, entry)
            return
        self._memory[key] = entry
        self._accounted += _entry_bytes(key, entry)
        if self._accounted > self._budget:
            self._spill()

    def _replace(self, key: str, old: _Entry, new: _Entry) -> None:
        if self._memory is None:
            assert self._disk is not None
            self._disk.replace(old, new)
            return
        self._memory[key] = new
        if new.other is not old.other or new.start is not old.start:
            self._accounted += _held_bytes(new) - _held_bytes(old)
            if self._accounted > self._budget:
                self._spill()

    def _repeated(
        self, key: str, found: _Entry, counted: _Entry, first: tuple[int, Row], nth: int
    ) -> Repeated:
        self._replace(key, found, counted)
        return Repeated(*first, nth, counted.reference_repeats, counted.start_repeats)

    def add(self, key: str, record: int, row: Row) -> Repeated | None:
        """Index a reference row, or return the first row that has its key."""
        found = self._find(key)
        if found is not None:
            nth = found.reference_repeats + 1
            counted = found._replace(reference_repeats=nth)
            return self._repeated(key, found, counted, (found.record, found.row), nth)
        self._insert(key, _Entry(record, _NO_FILE, 0, 0, 0, 0, row))
        return None

    def next_file(self, *, starting: bool = False) -> None:
        """Free every key for another compared file, once the reference is indexed.
        ``starting`` keeps the rows of this file, which must be the first one."""
        self._file += 1
        self._starting = starting
        if self._memory is None:
            assert self._disk is not None
            self._disk.forget_added()
            return
        # The keys only the previous file has were inserted after all the kept ones.
        while self._memory:
            key, entry = self._memory.popitem()
            if entry.record >= 0 or entry.start is not None:
                self._memory[key] = entry
                break
            self._accounted -= _entry_bytes(key, entry)

    def claim(
        self, key: str, compared_at: int, row: Row
    ) -> Paired | Repeated | AddedAtStart | None:
        """The reference row of ``key`` for a row of the current file, ``AddedAtStart``
        when only the starting file has the key and ``None`` when neither has it, or the
        first row of the file that already took it.

        To be called after ``next_file()``.
        """
        found = self._find(key)
        if found is None:
            start = _Start(compared_at, None) if self._starting else None
            record = -2 * compared_at - (2 if self._starting else 1)
            self._insert(
                key,
                _Entry(record, self._file, compared_at, 0, 0, 0, row, None, start),
            )
            return None
        if found.file == self._file:
            kept = found.other
            if self._starting and found.start is not None:
                kept = found.start.row
            first = (found.taken, found.row if kept is None else kept)
            if self._starting:
                nth = found.start_repeats + 1
                counted = found._replace(start_repeats=nth)
            else:
                nth = found.repeats + 1
                counted = found._replace(repeats=nth)
            return self._repeated(key, found, counted, first, nth)
        differing = None if found.row == row else row
        self._replace(
            key,
            found,
            found._replace(
                file=self._file,
                taken=compared_at,
                repeats=0,
                other=None if self._starting else differing,
                start=_Start(compared_at, differing) if self._starting else found.start,
            ),
        )
        if found.record < 0:
            return AddedAtStart(found.record)
        start_row = None
        if found.start is not None:
            held = found.start.row
            start_row = StartRow(
                found.start.record, found.row if held is None else held
            )
        return Paired(found.record, found.row, start_row)

    def unclaimed(self) -> Iterator[tuple[int, Row, bool]]:
        """The reference rows the current file did not take, in the order of the
        reference, and whether the starting file has their key."""
        if self._memory is not None:
            # A dictionary keeps the order of insertion, that of the file.
            for entry in self._memory.values():
                if entry.record >= 0 and entry.file != self._file:
                    yield entry.record, entry.row, entry.start is not None
            return
        assert self._disk is not None
        yield from self._disk.unclaimed(self._file)

    def added(self) -> Iterator[tuple[int, Row]]:
        """The first row of each key of the current file that the reference lacks, with its
        record, in no given order."""
        if self._memory is not None:
            for entry in self._memory.values():
                if entry.record < 0 and entry.file == self._file:
                    yield entry.taken, entry.row if entry.other is None else entry.other
            return
        assert self._disk is not None
        yield from self._disk.added(self._file)

    def _spill(self) -> None:
        memory = self._memory
        assert memory is not None
        text = sum(
            len(key) + sum(len(row) * 3 + sum(map(len, row)) for row in _rows(entry))
            for key, entry in memory.items()
        )
        disk = _SqliteIndex(
            self._directory, reserve_bytes=text + len(memory) * DISK_ENTRY_BYTES
        )
        try:
            disk.load(memory.items())
        except BaseException:
            disk.close()
            raise
        self._memory = None
        memory.clear()
        # The dictionary is gone: the page cache may take half of the budget, the
        # other half covering what the interpreter keeps of the freed memory.
        disk.set_cache_bytes(self._budget // 2)
        self._disk = disk

    def close(self) -> None:
        """Release the memory and delete the temporary database, whatever the state."""
        if self._memory is not None:
            self._memory.clear()
        if self._disk is not None:
            self._disk.close()


class _SqliteIndex:
    """The index as a table of a temporary database.

    The record number is the rowid, so the rows left unclaimed come back in the order
    of the file without a sort; added keys get negative numbers. The key is unique and
    compared whole, never by a digest.
    """

    def __init__(self, directory: Path | None, *, reserve_bytes: int) -> None:
        self._pending = 0
        self._database = TemporaryDatabase(
            directory, reserve_bytes=reserve_bytes, cache_bytes=MIGRATION_CACHE_BYTES
        )
        self._conn = self._database.connection
        try:
            self._conn.execute(
                "CREATE TABLE entries (record INTEGER PRIMARY KEY, "
                "key TEXT NOT NULL UNIQUE, file INTEGER NOT NULL, "
                "taken INTEGER NOT NULL, reference_repeats INTEGER NOT NULL, "
                "start_repeats INTEGER NOT NULL, repeats INTEGER NOT NULL, "
                "row TEXT NOT NULL, other TEXT, start_at INTEGER, start TEXT)"
            )
        except sqlite3.Error as exc:
            self.close()
            raise storage_failure(exc) from exc

    def set_cache_bytes(self, cache_bytes: int) -> None:
        self._database.set_cache_bytes(cache_bytes)

    def load(self, entries: Iterable[tuple[str, _Entry]]) -> None:
        batch: list[_Columns] = []
        try:
            for key, entry in entries:
                batch.append(_columns(key, entry))
                if len(batch) >= _LOAD_BATCH:
                    self._load(batch)
                    batch.clear()
            self._load(batch)
            self._commit()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def _load(self, batch: list[_Columns]) -> None:
        if not batch:
            return
        self._begin()
        self._conn.executemany(_INSERT, batch)
        self._pending += len(batch)

    def find(self, key: str) -> _Entry | None:
        try:
            found = self._conn.execute(
                "SELECT record, file, taken, reference_repeats, start_repeats, repeats, "
                "row, other, start_at, start "
                "FROM entries WHERE key = ?",
                (key,),
            ).fetchone()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc
        if found is None:
            return None
        record, file, taken, in_reference, in_start, repeats = found[:6]
        row, other, start_at, start = found[6:]
        return _Entry(
            record,
            file,
            taken,
            in_reference,
            in_start,
            repeats,
            _unpack(row),
            None if other is None else _unpack(other),
            None
            if start_at is None
            else _Start(start_at, None if start is None else _unpack(start)),
        )

    def insert(self, key: str, entry: _Entry) -> None:
        try:
            self._begin()
            self._conn.execute(_INSERT, _columns(key, entry))
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def replace(self, old: _Entry, new: _Entry) -> None:
        try:
            self._begin()
            if new.start is not old.start:
                self._conn.execute(
                    "UPDATE entries SET file = ?, taken = ?, repeats = ?, other = ?, "
                    "start_at = ?, start = ? WHERE record = ?",
                    (
                        new.file,
                        new.taken,
                        new.repeats,
                        None if new.other is None else _pack(new.other),
                        *_start_columns(new),
                        old.record,
                    ),
                )
            elif new.other is old.other:
                self._conn.execute(
                    "UPDATE entries SET file = ?, taken = ?, reference_repeats = ?, "
                    "start_repeats = ?, repeats = ? WHERE record = ?",
                    (
                        new.file,
                        new.taken,
                        new.reference_repeats,
                        new.start_repeats,
                        new.repeats,
                        old.record,
                    ),
                )
            else:
                other = None if new.other is None else _pack(new.other)
                self._conn.execute(
                    "UPDATE entries SET file = ?, taken = ?, repeats = ?, other = ? "
                    "WHERE record = ?",
                    (new.file, new.taken, new.repeats, other, old.record),
                )
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def forget_added(self) -> None:
        try:
            self._begin()
            self._conn.execute(
                "DELETE FROM entries WHERE record < 0 AND start_at IS NULL"
            )
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def unclaimed(self, file: int) -> Iterator[tuple[int, Row, bool]]:
        try:
            if self._pending:
                self._commit()
            cursor = self._conn.execute(
                "SELECT record, row, start_at IS NOT NULL FROM entries "
                "WHERE record >= 0 AND file != ? ORDER BY record",
                (file,),
            )
            for record, packed, in_start in cursor:
                yield record, _unpack(packed), bool(in_start)
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def added(self, file: int) -> Iterator[tuple[int, Row]]:
        try:
            if self._pending:
                self._commit()
            cursor = self._conn.execute(
                "SELECT taken, IFNULL(other, row) FROM entries "
                "WHERE record < 0 AND file = ?",
                (file,),
            )
            for taken, packed in cursor:
                yield taken, _unpack(packed)
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def _begin(self) -> None:
        if not self._pending:
            self._conn.execute("BEGIN")
            self._pending = 1

    def _step(self) -> None:
        self._pending += 1
        if self._pending > COMMIT_INTERVAL:
            self._commit()

    def _commit(self) -> None:
        if self._pending:
            self._conn.execute("COMMIT")
            self._pending = 0

    def close(self) -> None:
        self._database.close()


_Columns = tuple[
    int, str, int, int, int, int, int, str, str | None, int | None, str | None
]

_INSERT: Final = (
    "INSERT INTO entries "
    "(record, key, file, taken, reference_repeats, start_repeats, repeats, row, "
    "other, start_at, start) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)


def _columns(key: str, entry: _Entry) -> _Columns:
    return (
        entry.record,
        key,
        entry.file,
        entry.taken,
        entry.reference_repeats,
        entry.start_repeats,
        entry.repeats,
        _pack(entry.row),
        None if entry.other is None else _pack(entry.other),
        *_start_columns(entry),
    )


def _start_columns(entry: _Entry) -> tuple[int | None, str | None]:
    if entry.start is None:
        return None, None
    record, row = entry.start
    return record, None if row is None else _pack(row)


def _rows(entry: _Entry) -> list[Row]:
    start = None if entry.start is None else entry.start.row
    return [row for row in (entry.row, entry.other, start) if row is not None]


def _held_bytes(entry: _Entry) -> int:
    """The memory of the rows an entry holds beyond its own."""
    held = 0 if entry.other is None else row_bytes(entry.other)
    if entry.start is not None:
        held += START_BYTES
        if entry.start.row is not None:
            held += row_bytes(entry.start.row)
    return held


def _entry_bytes(key: str, entry: _Entry) -> int:
    return ENTRY_BYTES + sys.getsizeof(key) + row_bytes(entry.row) + _held_bytes(entry)


def _pack(row: Row) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def _unpack(text: str) -> Row:
    return tuple(json.loads(text))
