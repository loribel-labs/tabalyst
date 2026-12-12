# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The index of the reference rows by key: in memory, then a temporary SQLite table
once its accounted bytes pass the budget, on the model of the Dedup row store."""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
import sys
import tempfile
import weakref
from collections.abc import Iterable, Iterator
from enum import Enum
from pathlib import Path
from typing import Final

from tabalyst.compare.result import IndexStorage, Row
from tabalyst.errors import TabalystError

MIB: Final = 1 << 20

ENTRY_BYTES: Final = 120
"""Memory an entry takes besides its key and its row: its slot in the dictionary, the
pair of the record number and the row, and the record number."""

MIN_FREE_BYTES: Final = 64 * MIB
"""Free space that must stay on the temporary volume, over the estimated database."""

DISK_FILL_FACTOR: Final = 1.25
"""Margin of the database over the text it holds, since SQLite never fills its pages."""

DISK_ENTRY_BYTES: Final = 48
"""Bytes of the database per entry beyond its text: the record number, the cell
headers of the table and of the unique index on the key, the JSON brackets."""

COMMIT_INTERVAL: Final = 100_000
"""Operations between two commits. The database is disposable (no journal, no sync),
so a commit only bounds the pending pages, never the durability."""

MIGRATION_CACHE_BYTES: Final = 16 * MIB
"""Page cache of SQLite while the dictionary is still alive, during the migration."""

_LOAD_BATCH: Final = 50_000


class KeyIndexError(TabalystError):
    """The temporary storage of the key index is unusable or its volume is full."""


class Claim(Enum):
    """What a compared row finds in the index besides a reference row to pair."""

    ADDED = "added"
    """No reference row has the key: the compared row is added."""

    REPEATED = "repeated"
    """A compared row already took the key: the compared file repeats it."""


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

    Raises ``KeyIndexError`` when the temporary storage is unusable or its volume
    lacks the room the database needs.
    """

    def __init__(self, budget_bytes: int, temp_dir: Path | None = None) -> None:
        self._budget = budget_bytes
        self._directory = Path(tempfile.gettempdir()) if temp_dir is None else temp_dir
        # A row of ``None`` marks a key that a compared row already took: the row is
        # dropped, the key stays so that a repetition in the compared file is seen.
        self._memory: dict[str, tuple[int, Row | None]] | None = {}
        self._accounted = 0
        self._disk: _SqliteIndex | None = None

    @property
    def storage(self) -> IndexStorage:
        """``memory`` until the switch, ``disk`` after it."""
        return "memory" if self._disk is None else "disk"

    def add(self, key: str, record: int, row: Row) -> bool:
        """Index a reference row; ``False`` when its key is already indexed."""
        memory = self._memory
        if memory is None:
            assert self._disk is not None
            return self._disk.add(key, record, row)
        if key in memory:
            return False
        memory[key] = (record, row)
        self._accounted += ENTRY_BYTES + sys.getsizeof(key) + row_bytes(row)
        if self._accounted > self._budget:
            self._spill()
        return True

    def claim(self, key: str, compared_at: int) -> tuple[int, Row] | Claim:
        """The reference row of ``key`` for the compared row at ``compared_at``.

        The key is taken: a later compared row with it gets ``Claim.REPEATED``. A key
        no reference row has is kept as added, so that its repetition is seen too.
        """
        memory = self._memory
        if memory is None:
            assert self._disk is not None
            return self._disk.claim(key, compared_at)
        found = memory.get(key)
        if found is None:
            memory[key] = (-compared_at - 1, None)
            self._accounted += ENTRY_BYTES + sys.getsizeof(key)
            if self._accounted > self._budget:
                self._spill()
            return Claim.ADDED
        record, row = found
        if row is None:
            return Claim.REPEATED
        memory[key] = (record, None)
        self._accounted -= row_bytes(row)
        return record, row

    def unclaimed(self) -> Iterator[tuple[int, Row]]:
        """The reference rows no compared row took, in the order of the file."""
        if self._memory is not None:
            # A dictionary keeps the order of insertion: the reference rows came in
            # the order of the file, the added keys after them.
            for record, row in self._memory.values():
                if row is not None:
                    yield record, row
            return
        assert self._disk is not None
        yield from self._disk.unclaimed()

    def _spill(self) -> None:
        memory = self._memory
        assert memory is not None
        text = sum(
            len(key) + (0 if row is None else sum(map(len, row)) + len(row) * 3)
            for key, (_, row) in memory.items()
        )
        reserve = int((text + len(memory) * DISK_ENTRY_BYTES) * DISK_FILL_FACTOR)
        disk = _SqliteIndex(self._directory, reserve_bytes=reserve)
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

    def __init__(self, directory: Path, *, reserve_bytes: int) -> None:
        self._pending = 0
        try:
            self._folder = Path(
                tempfile.mkdtemp(prefix="tabalyst-compare-", dir=directory)
            )
        except OSError as exc:
            raise _failure(exc) from exc
        try:
            self._conn = sqlite3.connect(
                self._folder / "keys.sqlite", isolation_level=None
            )
        except sqlite3.Error as exc:
            _discard(None, self._folder)
            raise _failure(exc) from exc
        self._finalizer = weakref.finalize(self, _discard, self._conn, self._folder)
        try:
            self._ensure_space(reserve_bytes)
            execute = self._conn.execute
            execute("PRAGMA page_size = 16384")
            execute("PRAGMA journal_mode = OFF")
            execute("PRAGMA synchronous = OFF")
            execute("PRAGMA locking_mode = EXCLUSIVE")
            execute("PRAGMA temp_store = FILE")
            self.set_cache_bytes(MIGRATION_CACHE_BYTES)
            execute(
                "CREATE TABLE entries (record INTEGER PRIMARY KEY, "
                "key TEXT NOT NULL UNIQUE, row TEXT)"
            )
        except sqlite3.Error as exc:
            self._finalizer()
            raise _failure(exc) from exc
        except BaseException:
            self._finalizer()
            raise

    def set_cache_bytes(self, cache_bytes: int) -> None:
        try:
            self._conn.execute(f"PRAGMA cache_size = {-max(cache_bytes // 1024, 1)}")
        except sqlite3.Error as exc:
            raise _failure(exc) from exc

    def load(self, entries: Iterable[tuple[str, tuple[int, Row | None]]]) -> None:
        batch: list[tuple[int, str, str | None]] = []
        try:
            for key, (record, row) in entries:
                batch.append((record, key, None if row is None else _pack(row)))
                if len(batch) >= _LOAD_BATCH:
                    self._load(batch)
                    batch.clear()
            self._load(batch)
            self._commit()
        except (sqlite3.Error, OSError) as exc:
            raise _failure(exc) from exc

    def _load(self, batch: list[tuple[int, str, str | None]]) -> None:
        if not batch:
            return
        self._begin()
        self._conn.executemany(
            "INSERT INTO entries (record, key, row) VALUES (?, ?, ?)", batch
        )
        self._pending += len(batch)

    def add(self, key: str, record: int, row: Row) -> bool:
        try:
            self._begin()
            try:
                self._conn.execute(
                    "INSERT INTO entries (record, key, row) VALUES (?, ?, ?)",
                    (record, key, _pack(row)),
                )
            except sqlite3.IntegrityError:
                return False
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise _failure(exc) from exc
        return True

    def claim(self, key: str, compared_at: int) -> tuple[int, Row] | Claim:
        try:
            self._begin()
            execute = self._conn.execute
            found = execute(
                "SELECT record, row FROM entries WHERE key = ?", (key,)
            ).fetchone()
            if found is None:
                execute(
                    "INSERT INTO entries (record, key, row) VALUES (?, ?, NULL)",
                    (-compared_at - 1, key),
                )
                self._step()
                return Claim.ADDED
            record, packed = found
            if packed is None:
                return Claim.REPEATED
            execute("UPDATE entries SET row = NULL WHERE record = ?", (record,))
            self._step()
        except (sqlite3.Error, OSError) as exc:
            raise _failure(exc) from exc
        return record, _unpack(packed)

    def unclaimed(self) -> Iterator[tuple[int, Row]]:
        try:
            if self._pending:
                self._commit()
            cursor = self._conn.execute(
                "SELECT record, row FROM entries "
                "WHERE record >= 0 AND row IS NOT NULL ORDER BY record"
            )
            for record, packed in cursor:
                yield record, _unpack(packed)
        except (sqlite3.Error, OSError) as exc:
            raise _failure(exc) from exc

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

    def _ensure_space(self, reserve_bytes: int) -> None:
        try:
            free = shutil.disk_usage(self._folder).free
        except OSError as exc:
            raise _failure(exc) from exc
        needed = MIN_FREE_BYTES + reserve_bytes
        if free < needed:
            raise KeyIndexError(
                "The temporary folder does not have enough free space for the key "
                f"index ({free // MIB:,} MiB free, {needed // MIB:,} MiB needed). "
                "Free some space or raise --memory-budget-mb."
            )

    def close(self) -> None:
        self._finalizer()


def _pack(row: Row) -> str:
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def _unpack(text: str) -> Row:
    return tuple(json.loads(text))


def _failure(exc: BaseException) -> KeyIndexError:
    """The failure for an error of the temporary storage, named without a path."""
    if isinstance(exc, sqlite3.OperationalError) and "full" in str(exc).lower():
        return KeyIndexError(
            "The temporary disk is full. Free some space or raise --memory-budget-mb."
        )
    detail = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
    return KeyIndexError(
        f"The temporary storage of the key index is unusable "
        f"({type(exc).__name__}: {detail})."
    )


def _discard(conn: sqlite3.Connection | None, folder: Path) -> None:
    if conn is not None:
        with contextlib.suppress(sqlite3.Error):
            conn.close()
    shutil.rmtree(folder, ignore_errors=True)
