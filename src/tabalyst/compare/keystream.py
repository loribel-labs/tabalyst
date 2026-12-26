# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``stream`` method by key: the reference indexed by key once, then each compared
file read row by row against the index. Exact whatever the order of the rows."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path

from tabalyst.compare.budget import MethodPlan, changes_budget, rows_budget
from tabalyst.compare.keyindex import AddedAtStart, KeyIndex, Repeated
from tabalyst.compare.natures import DateOrder
from tabalyst.compare.repair import RepairTally
from tabalyst.compare.result import (
    CompareResult,
    KeyFacts,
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

Progress = Callable[[int, int], None]
"""Receives the position of the compared file, from 0, or ``START_POSITION``, and its
rows read so far."""

START_POSITION = -1
"""The position of the starting file, read before the compared ones."""


def compare_by_key_as_stream(
    reference: Path,
    compared: Sequence[Path],
    *,
    config: CsvConfig,
    key: str,
    max_examples: int,
    plan: MethodPlan,
    start: Path | None = None,
    date_order: DateOrder | None = None,
    temp_dir: Path | None = None,
    on_progress: Progress | None = None,
) -> list[CompareResult]:
    """Compare each file with the reference, matching the rows by the value of ``key``.

    The reference is read once into an index, kept in memory within the budget of
    ``plan`` and moved to a temporary SQLite database under ``temp_dir`` beyond it;
    the database is deleted on return, whether the comparison succeeded or not. Of the
    rows of a file that share a key, only the first is compared; the others are counted
    apart. ``start`` is compared first, and its rows stay in the index.

    Raises ``StructureMismatchError`` when the headers differ, ``InputError`` when the
    key column is missing, ``TemporaryStorageError`` when the temporary storage fails;
    the reading errors are ``CsvRecordError``.
    """
    index = KeyIndex(rows_budget(plan.memory_budget_bytes), temp_dir)
    try:
        with open_records(reference, config, hash_content=True) as records:
            columns = tuple(records.header)
            if key not in columns:
                raise InputError(f"Key column {key!r} is not in the header.")
            at = columns.index(key)
            a = 0
            keys = KeyTally(columns, max_examples)
            for values in records:
                row = tuple(values)
                value = row[at]
                keys.row(value)
                first = index.add(value, a, row)
                if first is not None:
                    # The reference sets how often a key is expected.
                    keys.repeat(
                        a,
                        value,
                        row,
                        first.record,
                        first.row,
                        nth=first.nth,
                        expected=first.nth,
                    )
                a += 1
            digest = records.content_digest()
            source = SourceFile(
                path=reference,
                rows=a,
                size_bytes=records.bytes_read,
                sha256=digest,
                encoding=records.encoding,
            )
        facts = keys.facts()

        def compare(
            path: Path, position: int, started: CompareResult | None
        ) -> CompareResult:
            return _compare_with_index(
                index,
                source,
                facts,
                path,
                columns=columns,
                config=config,
                key=key,
                max_examples=max_examples,
                plan=plan,
                starting=position == START_POSITION,
                started=started,
                date_order=date_order,
                temp_dir=temp_dir,
                on_rows=None if on_progress is None else partial(on_progress, position),
            )

        started = None if start is None else compare(start, START_POSITION, None)
        return [
            compare(path, position, started) for position, path in enumerate(compared)
        ]
    finally:
        index.close()


def _compare_with_index(
    index: KeyIndex,
    reference: SourceFile,
    reference_keys: KeyFacts,
    compared: Path,
    *,
    columns: tuple[str, ...],
    config: CsvConfig,
    key: str,
    max_examples: int,
    plan: MethodPlan,
    starting: bool,
    started: CompareResult | None,
    date_order: DateOrder | None,
    temp_dir: Path | None,
    on_rows: Callable[[int], None] | None,
) -> CompareResult:
    at = columns.index(key)
    index.next_file(starting=starting)
    repairs = None if started is None else RepairTally(columns, at, date_order)
    changes = ChangeCounter(
        changes_budget(plan.memory_budget_bytes), temp_dir, date_order
    )
    try:
        tally = Tally(columns, at, max_examples, changes, date_order)
        keys = KeyTally(columns, max_examples)
        with open_records(compared, config, hash_content=True) as records:
            check_structure(list(columns), records.header)
            b = 0
            for values in records:
                row = tuple(values)
                value = row[at]
                keys.row(value)
                found = index.claim(value, b, row)
                if found is None:
                    tally.add(b, row, None if repairs is None else False)
                elif isinstance(found, AddedAtStart):
                    tally.add(b, row, True)
                    if repairs is not None:
                        repairs.keep_added()
                elif isinstance(found, Repeated):
                    keys.repeat(
                        b,
                        value,
                        row,
                        found.record,
                        found.row,
                        nth=found.nth,
                        expected=found.in_reference,
                    )
                    if repairs is not None:
                        repairs.repeat(found.nth, found.in_reference, found.in_start)
                else:
                    begun = found.start
                    tally.pair(
                        found.record,
                        b,
                        found.row,
                        row,
                        None if begun is None else begun.row,
                    )
                    if repairs is not None:
                        repairs.pair(found.record, b, found.row, row, begun)
                b += 1
                if on_rows is not None and b % PROGRESS_ROWS == 0:
                    on_rows(b)
            digest = records.content_digest()
            source = SourceFile(
                path=compared,
                rows=b,
                size_bytes=records.bytes_read,
                sha256=digest,
                encoding=records.encoding,
            )
        for record, old, in_start in index.unclaimed():
            tally.delete(record, old, None if repairs is None else in_start)
        return tally.result(
            reference=reference,
            compared=source,
            delimiter=config.delimiter,
            key=key,
            alignment="exact",
            reading=Reading(
                method="stream",
                memory_budget_bytes=plan.memory_budget_bytes,
                memory_estimate_bytes=plan.memory_estimate_bytes,
                key_index=index.storage,
            ),
            reference_keys=reference_keys,
            compared_keys=keys.facts(),
            repair=None
            if repairs is None or started is None
            else repairs.result(started),
        )
    finally:
        changes.close()
