# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A disposable SQLite database in a private temporary folder, for what a comparison
cannot keep within its memory budget."""

from __future__ import annotations

import contextlib
import shutil
import sqlite3
import tempfile
import weakref
from pathlib import Path
from typing import Final

from tabalyst.errors import TabalystError

MIB: Final = 1 << 20

MIN_FREE_BYTES: Final = 64 * MIB
"""Free space that must stay on the temporary volume, over the estimated database."""

DISK_FILL_FACTOR: Final = 1.25
"""Margin of the database over the text it holds, since SQLite never fills its pages."""


class TemporaryStorageError(TabalystError):
    """The temporary storage of a comparison is unusable or its volume is full."""


class TemporaryDatabase:
    """A database under ``directory`` (the system temporary folder by default).

    ``close()`` deletes the folder; so do garbage collection and the exit of the
    interpreter. Raises ``TemporaryStorageError`` when the folder is unusable or lacks
    the room for ``reserve_bytes`` of text. The caller turns the later errors of
    ``connection`` into the same error with ``storage_failure``.
    """

    def __init__(
        self, directory: Path | None, *, reserve_bytes: int, cache_bytes: int
    ) -> None:
        try:
            self._folder = Path(
                tempfile.mkdtemp(prefix="tabalyst-compare-", dir=directory)
            )
        except OSError as exc:
            raise storage_failure(exc) from exc
        try:
            self.connection = sqlite3.connect(
                self._folder / "compare.sqlite", isolation_level=None
            )
        except sqlite3.Error as exc:
            _discard(None, self._folder)
            raise storage_failure(exc) from exc
        self._finalizer = weakref.finalize(
            self, _discard, self.connection, self._folder
        )
        try:
            self.ensure_space(reserve_bytes)
            execute = self.connection.execute
            execute("PRAGMA page_size = 16384")
            execute("PRAGMA journal_mode = OFF")
            execute("PRAGMA synchronous = OFF")
            execute("PRAGMA locking_mode = EXCLUSIVE")
            execute("PRAGMA temp_store = FILE")
            self.set_cache_bytes(cache_bytes)
        except sqlite3.Error as exc:
            self.close()
            raise storage_failure(exc) from exc
        except BaseException:
            self.close()
            raise

    def set_cache_bytes(self, cache_bytes: int) -> None:
        """Bound the page cache of SQLite."""
        try:
            self.connection.execute(
                f"PRAGMA cache_size = {-max(cache_bytes // 1024, 1)}"
            )
        except sqlite3.Error as exc:
            raise storage_failure(exc) from exc

    def ensure_space(self, text_bytes: int) -> None:
        """Raise unless the volume has room for ``text_bytes`` more of text."""
        try:
            free = shutil.disk_usage(self._folder).free
        except OSError as exc:
            raise storage_failure(exc) from exc
        needed = MIN_FREE_BYTES + int(text_bytes * DISK_FILL_FACTOR)
        if free < needed:
            raise TemporaryStorageError(
                "The temporary folder does not have enough free space for the "
                f"comparison ({free // MIB:,} MiB free, {needed // MIB:,} MiB needed). "
                "Free some space or raise --memory-budget-mb."
            )

    def close(self) -> None:
        """Close the connection and delete the folder; more than once is harmless."""
        self._finalizer()


def storage_failure(exc: BaseException) -> TemporaryStorageError:
    """The failure for an error of the temporary storage, named without a path."""
    if isinstance(exc, sqlite3.OperationalError) and "full" in str(exc).lower():
        return TemporaryStorageError(
            "The temporary disk is full. Free some space or raise --memory-budget-mb."
        )
    detail = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
    return TemporaryStorageError(
        "The temporary storage of the comparison is unusable "
        f"({type(exc).__name__}: {detail})."
    )


def _discard(connection: sqlite3.Connection | None, folder: Path) -> None:
    if connection is not None:
        with contextlib.suppress(sqlite3.Error):
            connection.close()
    shutil.rmtree(folder, ignore_errors=True)
