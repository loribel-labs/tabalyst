# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``stream`` method by key: the reference indexed by key, then the compared file
read row by row against the index. Exact whatever the order of the rows."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tabalyst.compare.budget import MethodPlan, changes_budget, rows_budget
from tabalyst.compare.keyindex import KeyIndex, Repeated
from tabalyst.compare.result import (
    CompareResult,
    KeyTally,
    Reading,
    SourceFile,
    Tally,
    check_structure,
)
from tabalyst.compare.transformations import ChangeCounter
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError

PROGRESS_ROWS = 100_000
"""Compared rows between two calls of the progress callback."""


def compare_by_key_as_stream(
    reference: Path,
    compared: Path,
    *,
    config: CsvConfig,
    key: str,
    max_examples: int,
    plan: MethodPlan,
    temp_dir: Path | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> CompareResult:
    """Compare two files row by row, matching the rows by the value of ``key``.

    The reference is read whole into an index, kept in memory within the budget of
    ``plan`` and moved to a temporary SQLite database under ``temp_dir`` beyond it;
    the database is deleted on return, whether the comparison succeeded or not.
    ``on_progress`` receives the compared rows read so far. Of the rows of a file that
    share a key, only the first is compared; the others are counted apart.

    Raises ``StructureMismatchError`` when the headers differ, ``InputError`` when the
    key column is missing, ``TemporaryStorageError`` when the temporary storage fails;
    the reading errors are ``CsvRecordError``.
    """
    index = KeyIndex(rows_budget(plan.memory_budget_bytes), temp_dir)
    changes = ChangeCounter(changes_budget(plan.memory_budget_bytes), temp_dir)
    try:
        with (
            open_records(reference, config, hash_content=True) as old_records,
            open_records(compared, config, hash_content=True) as new_records,
        ):
            check_structure(old_records.header, new_records.header)
            columns = tuple(old_records.header)
            if key not in columns:
                raise InputError(f"Key column {key!r} is not in the header.")
            at = columns.index(key)

            a = 0
            old_keys = KeyTally(columns, max_examples)
            for values in old_records:
                row = tuple(values)
                value = row[at]
                old_keys.row(value)
                first = index.add(value, a, row)
                if first is not None:
                    old_keys.repeat(
                        a, value, row, first.record, first.row, again=first.again
                    )
                a += 1
            old_digest = old_records.content_digest()
            reference_file = SourceFile(
                path=reference,
                rows=a,
                size_bytes=old_records.bytes_read,
                sha256=old_digest,
                encoding=old_records.encoding,
            )

            tally = Tally(columns, at, max_examples, changes)
            new_keys = KeyTally(columns, max_examples)
            b = 0
            for values in new_records:
                row = tuple(values)
                value = row[at]
                new_keys.row(value)
                found = index.claim(value, b, row)
                if found is None:
                    tally.add(b, row)
                elif isinstance(found, Repeated):
                    new_keys.repeat(
                        b, value, row, found.record, found.row, again=found.again
                    )
                else:
                    tally.pair(found.record, b, found.row, row)
                b += 1
                if on_progress is not None and b % PROGRESS_ROWS == 0:
                    on_progress(b)
            new_digest = new_records.content_digest()
            compared_file = SourceFile(
                path=compared,
                rows=b,
                size_bytes=new_records.bytes_read,
                sha256=new_digest,
                encoding=new_records.encoding,
            )

        for record, old in index.unclaimed():
            tally.delete(record, old)
        return tally.result(
            reference=reference_file,
            compared=compared_file,
            delimiter=config.delimiter,
            key=key,
            alignment="exact",
            reading=Reading(
                method="stream",
                memory_budget_bytes=plan.memory_budget_bytes,
                memory_estimate_bytes=plan.memory_estimate_bytes,
                key_index=index.storage,
            ),
            reference_keys=old_keys.facts(),
            compared_keys=new_keys.facts(),
        )
    finally:
        index.close()
        changes.close()
