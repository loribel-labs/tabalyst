# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``memory`` method: both files read whole, then the most faithful pairing.

By order, identical blocks are found first and the gaps between them are aligned
by highest total similarity; by key, rows are paired by the value of a column.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path

from tabalyst.compare.budget import MethodPlan
from tabalyst.compare.keystream import key_repeated
from tabalyst.compare.result import (
    MIN_SIMILARITY,
    CompareResult,
    Reading,
    Row,
    SourceFile,
    Tally,
    check_structure,
    similarity,
)
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError

ALIGNMENT_BUDGET = 250_000
"""Largest number of row pairs scored exactly in one gap between identical blocks.

A larger gap falls back to a greedy alignment, linear in the gap, so a file where
every row changed stays tractable.
"""

GREEDY_WINDOW = 50
"""Reference rows looked ahead by the greedy alignment for each compared row."""


def compare_in_memory(
    reference: Path,
    compared: Path,
    *,
    config: CsvConfig,
    key: str | None,
    max_examples: int,
    plan: MethodPlan,
) -> CompareResult:
    """Compare two files read whole into memory.

    Raises ``StructureMismatchError`` when the headers differ, ``InputError`` when the
    key column is missing or repeats a value; the reading errors are ``CsvRecordError``.
    """
    reference_header, reference_rows, reference_file = _read(reference, config)
    compared_header, compared_rows, compared_file = _read(compared, config)
    check_structure(reference_header, compared_header)
    columns = tuple(reference_header)

    if key is None:
        matched = _match_by_order(reference_rows, compared_rows)
        key_index = None
    else:
        if key not in columns:
            raise InputError(f"Key column {key!r} is not in the header.")
        key_index = columns.index(key)
        matched = _match_by_key(
            reference_rows, compared_rows, key_index, reference, compared, key
        )

    tally = Tally(columns, key_index, max_examples)
    for a, b in matched.pairs:
        tally.pair(a, b, reference_rows[a], compared_rows[b])
    for a in matched.deleted:
        tally.delete(a, reference_rows[a])
    for b in matched.added:
        tally.add(b, compared_rows[b])
    return tally.result(
        reference=reference_file,
        compared=compared_file,
        delimiter=config.delimiter,
        key=key,
        alignment="approximate" if matched.approximate else "exact",
        reading=Reading(
            method="memory",
            memory_budget_bytes=plan.memory_budget_bytes,
            memory_estimate_bytes=plan.memory_estimate_bytes,
        ),
    )


def _read(path: Path, config: CsvConfig) -> tuple[list[str], list[Row], SourceFile]:
    with open_records(path, config, hash_content=True) as records:
        rows = [tuple(row) for row in records]
        digest = records.content_digest()
        source = SourceFile(
            path=path,
            rows=len(rows),
            size_bytes=records.bytes_read,
            sha256=digest,
            encoding=records.encoding,
        )
        return records.header, rows, source


Pairs = list[tuple[int, int]]


@dataclass
class _Matched:
    """Row indices: the pairs (reference, compared), the reference rows left
    unpaired (deleted) and the compared rows left unpaired (added), each sorted."""

    pairs: Pairs = field(default_factory=list)
    deleted: list[int] = field(default_factory=list)
    added: list[int] = field(default_factory=list)
    approximate: bool = False


def _match_by_order(reference: list[Row], compared: list[Row]) -> _Matched:
    """Pair the rows that keep their order: identical blocks first, then the gaps."""
    # autojunk would drop the rows repeated in more than 1 % of a long file, such as
    # a common default row, and break the identical blocks around them.
    matcher = difflib.SequenceMatcher(None, reference, compared, autojunk=False)
    matched = _Matched()
    i = j = 0
    for block in matcher.get_matching_blocks():
        _align_gap(reference, compared, range(i, block.a), range(j, block.b), matched)
        matched.pairs.extend((block.a + n, block.b + n) for n in range(block.size))
        i, j = block.a + block.size, block.b + block.size
    return matched


def _align_gap(
    reference: list[Row],
    compared: list[Row],
    old: range,
    new: range,
    matched: _Matched,
) -> None:
    """Pair the rows of a gap between identical blocks, keeping their order."""
    if not old or not new:
        matched.deleted.extend(old)
        matched.added.extend(new)
        return
    if len(old) * len(new) <= ALIGNMENT_BUDGET:
        pairs = _align_exact(reference, compared, old, new)
    else:
        pairs = _align_greedy(reference, compared, old, new)
        matched.approximate = True
    paired_old = {a for a, _ in pairs}
    paired_new = {b for _, b in pairs}
    matched.pairs.extend(pairs)
    matched.deleted.extend(a for a in old if a not in paired_old)
    matched.added.extend(b for b in new if b not in paired_new)


def _align_exact(
    reference: list[Row], compared: list[Row], old: range, new: range
) -> Pairs:
    """The order-keeping pairing of highest total similarity (weighted LCS)."""
    rows, cols = len(old), len(new)
    score = [[0.0] * (cols + 1) for _ in range(rows + 1)]
    for a in range(rows - 1, -1, -1):
        for b in range(cols - 1, -1, -1):
            best = max(score[a + 1][b], score[a][b + 1])
            share = similarity(reference[old[a]], compared[new[b]])
            if share >= MIN_SIMILARITY:
                best = max(best, share + score[a + 1][b + 1])
            score[a][b] = best
    pairs: Pairs = []
    a = b = 0
    while a < rows and b < cols:
        share = similarity(reference[old[a]], compared[new[b]])
        if share >= MIN_SIMILARITY and score[a][b] == share + score[a + 1][b + 1]:
            pairs.append((old[a], new[b]))
            a += 1
            b += 1
        elif score[a][b] == score[a + 1][b]:
            a += 1
        else:
            b += 1
    return pairs


def _align_greedy(
    reference: list[Row], compared: list[Row], old: range, new: range
) -> Pairs:
    """Pair each compared row with its most similar reference row a little ahead."""
    pairs: Pairs = []
    a = 0
    for b in new:
        row = compared[b]
        best, best_at = 0.0, -1
        for at in range(a, min(a + GREEDY_WINDOW, len(old))):
            share = similarity(reference[old[at]], row)
            if share > best:
                best, best_at = share, at
        if best_at >= 0 and best >= MIN_SIMILARITY:
            pairs.append((old[best_at], b))
            a = best_at + 1
    return pairs


def _match_by_key(
    reference: list[Row],
    compared: list[Row],
    index: int,
    reference_path: Path,
    compared_path: Path,
    key: str,
) -> _Matched:
    old = _by_key(reference, index, reference_path, key)
    new = _by_key(compared, index, compared_path, key)
    matched = _Matched()
    for value, a in old.items():
        b = new.get(value)
        if b is None:
            matched.deleted.append(a)
        else:
            matched.pairs.append((a, b))
    matched.added = [b for value, b in new.items() if value not in old]
    return matched


def _by_key(rows: list[Row], index: int, path: Path, key: str) -> dict[str, int]:
    keyed: dict[str, int] = {}
    for at, row in enumerate(rows):
        value = row[index]
        if value in keyed:
            raise InputError(key_repeated(key, path, at + 1))
        keyed[value] = at
    return keyed
