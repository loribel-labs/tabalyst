# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``stream`` method by key: the reference indexed by key, then the compared file
read row by row against the index. Exact whatever the order of the rows."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tabalyst.compare.budget import BASE_BYTES, MethodPlan
from tabalyst.compare.keyindex import Claim, KeyIndex
from tabalyst.compare.result import (
    CompareResult,
    Reading,
    SourceFile,
    Tally,
    check_structure,
)
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError

PROGRESS_ROWS = 100_000
"""Compared rows between two calls of the progress callback."""

INDEX_SHARE = 0.85
"""Share of the budget, past what is set aside, that the index may account in memory.

The accounted bytes leave out what the dictionary costs as it grows (the old and new
tables of a resize live together for a moment) and the batches copied to the database
when it moves to disk. Measured on 2 million rows of 30 short values: with the whole
share the process peaked 4 MiB over a budget of 1 GiB, at the switch to disk.
"""


def index_budget(memory_budget_bytes: int) -> int:
    """The accounted bytes the index may hold in memory before it moves to disk: a
    share of the budget less what is set aside for the interpreter, the reading and
    the examples."""
    return int(max(memory_budget_bytes - BASE_BYTES, 0) * INDEX_SHARE)


def key_repeated(key: str, path: Path, record: int) -> str:
    """The message of a key column that repeats a value, the same for every method."""
    return (
        f"Key column {key!r} repeats a value in {path.name} "
        f"(data record {record}): rows cannot be matched by key."
    )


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
    ``on_progress`` receives the compared rows read so far.

    Raises ``StructureMismatchError`` when the headers differ, ``InputError`` when the
    key column is missing or repeats a value, ``KeyIndexError`` when the temporary
    storage fails; the reading errors are ``CsvRecordError``.
    """
    index = KeyIndex(index_budget(plan.memory_budget_bytes), temp_dir)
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
            for values in old_records:
                row = tuple(values)
                if not index.add(row[at], a, row):
                    raise InputError(key_repeated(key, reference, a + 1))
                a += 1
            old_digest = old_records.content_digest()
            reference_file = SourceFile(
                path=reference,
                rows=a,
                size_bytes=old_records.bytes_read,
                sha256=old_digest,
                encoding=old_records.encoding,
            )

            # The pairs arrive in the order of the compared file; the examples are
            # still those of the first reference rows, as under ``memory``.
            tally = Tally(columns, at, max_examples, modified_by_reference=True)
            b = 0
            for values in new_records:
                row = tuple(values)
                claim = index.claim(row[at], b)
                if claim is Claim.REPEATED:
                    raise InputError(key_repeated(key, compared, b + 1))
                if claim is Claim.ADDED:
                    tally.add(b, row)
                else:
                    record, old = claim
                    tally.pair(record, b, old, row)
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
        storage = index.storage
    finally:
        index.close()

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
            key_index=storage,
        ),
    )
