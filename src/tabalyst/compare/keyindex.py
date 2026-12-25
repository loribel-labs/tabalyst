# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The index of the reference rows by key: in memory, then a temporary SQLite table
once its accounted bytes pass the budget, on the model of the Dedup row store."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Final, NamedTuple

from tabalyst.compare.result import IndexStorage, Row
from tabalyst.compare.tempdb import MIB, TemporaryDatabase, storage_failure

ENTRY_BYTES: Final = 200
"""Memory an entry takes besides its key and its row: its slot in the dictionary, its
tuple and its numbers."""

DISK_ENTRY_BYTES: Final = 56
"""Bytes of the database per entry beyond its text: the numbers, the cell headers of
the table and of the unique index on the key, the JSON brackets."""

COMMIT_INTERVAL: Final = 100_000
"""Operations between two commits. The database is disposable (no journal, no sync),
so a commit only bounds the pending pages, never the durability."""

MIGRATION_CACHE_BYTES: Final = 16 * MIB
"""Page cache of SQLite while the dictionary is still alive, during the migration."""

_LOAD_BATCH: Final = 50_000

_UNTAKEN: Final = -1
_REFERENCE_REPEATS: Final = 1
_COMPARED_REPEATS: Final = 2


class Paired(NamedTuple):
    """The reference row a compared row is matched with, by its key."""

    record: int
    row: Row


class Repeated(NamedTuple):
    """The first row of the same file that has the key of a later one.

    ``again`` tells whether an earlier row already repeated the key in this file.
    """

    record: int
    row: Row
    again: bool


class _Entry(NamedTuple):
    """What the index holds for a key.

    ``record`` is the reference record, or ``-compared - 1`` for a key only the
    compared file has. ``taken`` is the compared record that took the key, or
    ``_UNTAKEN``; ``row`` is then the first compared row, which a later row with the
    key is compared with, whole and never by a digest.
    """

    record: int
    taken: int
    repeats: int
    row: Row


def row_bytes(row: Row) -> int:
    """The memory a row takes, as this interpreter counts its tuple and strings.

    Deterministic for a version of Python, so the same file and budget move the index
    to disk at the same row everywhere.
    """
    return sys.getsizeof(row) + sum(map(sys.getsizeof, row))


class KeyIndex:
    """Each reference row by the value of its key column, with its record number.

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
        self._accounted += ENTRY_BYTES + sys.getsizeof(key) + row_bytes(entry.row)
        if self._accounted > self._budget:
            self._spill()

    def _replace(self, key: str, old: _Entry, new: _Entry) -> None:
        if self._memory is None:
            assert self._disk is not None
            self._disk.replace(old, new)
            return
        self._memory[key] = new
        if new.row is not old.row:
            self._accounted += row_bytes(new.row) - row_bytes(old.row)
            if self._accounted > self._budget:
                self._spill()

    def _repeat(self, key: str, found: _Entry, record: int, side: int) -> Repeated:
        again = bool(found.repeats & side)
        if not again:
            self._replace(key, found, found._replace(repeats=found.repeats | side))
        return Repeated(record, found.row, again)

    def add(self, key: str, record: int, row: Row) -> Repeated | None:
        """Index a reference row, or return the first row that has its key."""
        found = self._find(key)
        if found is not None:
            return self._repeat(key, found, found.record, _REFERENCE_REPEATS)
        self._insert(key, _Entry(record, _UNTAKEN, 0, row))
        return None

    def claim(self, key: str, compared_at: int, row: Row) -> Paired | Repeated | None:
        """The reference row of ``key`` for a compared row, ``None`` when no reference
        row has the key, or the first compared row that already took it.

        To be called once every reference row is indexed.
        """
        found = self._find(key)
        if found is None:
            self._insert(key, _Entry(-compared_at - 1, compared_at, 0, row))
            return None
        if found.taken != _UNTAKEN:
            return self._repeat(key, found, found.taken, _COMPARED_REPEATS)
        # The row of an unchanged pair is kept as it is: one text for both files.
        kept = found.row if found.row == row else row
        self._replace(key, found, found._replace(taken=compared_at, row=kept))
        return Paired(found.record, found.row)

    def unclaimed(self) -> Iterator[tuple[int, Row]]:
        """The reference rows no compared row took, in the order of the file."""
        if self._memory is not None:
            # A dictionary keeps the order of insertion, that of the file.
            for entry in self._memory.values():
                if entry.taken == _UNTAKEN:
                    yield entry.record, entry.row
            return
        assert self._disk is not None
        yield from self._disk.unclaimed()

    def _spill(self) -> None:
        memory = self._memory
        assert memory is not None
        text = sum(
            len(key) + sum(map(len, entry.row)) + len(entry.row) * 3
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
                "key TEXT NOT NULL UNIQUE, taken INTEGER NOT NULL, "
                "repeats INTEGER NOT NULL, row TEXT NOT NULL)"
            )
        except sqlite3.Error as exc:
            self.close()
            raise storage_failure(exc) from exc

    def set_cache_bytes(self, cache_bytes: int) -> None:
        self._database.set_cache_bytes(cache_bytes)

    def load(self, entries: Iterable[tuple[str, _Entry]]) -> None:
        batch: list[tuple[int, str, int, int, str]] = []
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

    def _load(self, batch: list[tuple[int, str, int, int, str]]) -> None:
        if not batch:
            return
        self._begin()
        self._conn.executemany(_INSERT, batch)
        self._pending += len(batch)

    def find(self, key: str) -> _Entry | None:
        try:
            found = self._conn.execute(
                "SELECT record, taken, repeats, row FROM entries WHERE key = ?", (key,)
            ).fetchone()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc
        if found is None:
            return None
        record, taken, repeats, packed = found
        return _Entry(record, taken, repeats, _unpack(packed))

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
            if new.row is old.row:
                self._conn.execute(
                    "UPDATE entries SET taken = ?, repeats = ? WHERE record = ?",
                    (new.taken, new.repeats, old.record),
                )
            else:
                self._conn.execute(
                    "UPDATE entries SET taken = ?, repeats = ?, row = ? "
                    "WHERE record = ?",
                    (new.taken, new.repeats, _pack(new.row), old.record),
                )
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise storage_failure(exc) from exc

    def unclaimed(self) -> Iterator[tuple[int, Row]]:
        try:
            if self._pending:
                self._commit()
            cursor = self._conn.execute(
                "SELECT record, row FROM entries "
                f"WHERE record >= 0 AND taken = {_UNTAKEN} ORDER BY record"
            )
            for record, packed in cursor:
                yield record, _unpack(packed)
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


_INSERT: Final = (
    "INSERT INTO entries (record, key, taken, repeats, row) VALUES (?, ?, ?, ?, ?)"
)


def _columns(key: str, entry: _Entry) -> tuple[int, str, int, int, str]:
    return entry.record, key, entry.taken, entry.repeats, _pack(entry.row)


def _pack(row: Row) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def _unpack(text: str) -> Row:
    return tuple(json.loads(text))
