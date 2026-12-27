# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``memory`` method: the reference and a compared file read whole, then the most
faithful pairing.

By order, identical blocks are found first and the gaps between them are aligned
by highest total similarity; by key, rows are paired by the value of a column.
"""

from __future__ import annotations

import difflib
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from tabalyst.compare.budget import (
    MethodPlan,
    changes_budget,
    key_changes_budget,
)
from tabalyst.compare.keychanges import KeyChangeFinder, KeyChanges
from tabalyst.compare.keystream import START_POSITION, KeySearchProgress
from tabalyst.compare.repair import RepairTally
from tabalyst.compare.result import (
    MIN_SIMILARITY,
    CompareResult,
    KeyFacts,
    KeyTally,
    Reading,
    Row,
    SourceFile,
    StartRow,
    Tally,
    check_structure,
    similarity,
)
from tabalyst.compare.rules import Rules
from tabalyst.compare.transformations import ChangeCounter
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
    compared: Sequence[Path],
    *,
    config: CsvConfig,
    key: str | None,
    max_examples: int,
    plan: MethodPlan,
    rules: Rules,
    start: Path | None = None,
    temp_dir: Path | None = None,
    on_key_search: KeySearchProgress | None = None,
) -> list[CompareResult]:
    """Compare each file with the reference, both read whole into memory. The reference
    is read once and one compared file is held at a time. ``start``, which needs a
    ``key``, is read once too and held with the reference.

    Of the rows of a file that share a key, only the first is compared. Only the count
    of the repeated changes may move to a temporary database under ``temp_dir``.

    ``rules`` are made for the header of the reference. Raises
    ``StructureMismatchError`` when the headers differ, ``InputError`` when the key
    column is missing, ``TemporaryStorageError`` when the temporary storage fails; the
    reading errors are ``CsvRecordError``.
    """
    header, rows, source = _read(reference, config)
    columns = tuple(header)
    key_index: int | None = None
    keyed: dict[str, int] = {}
    repeats: dict[str, int] = {}
    facts: KeyFacts | None = None
    if key is not None:
        if key not in columns:
            raise InputError(f"Key column {key!r} is not in the header.")
        key_index = columns.index(key)
        keyed, repeats, facts = _by_key(rows, key_index, rules, max_examples)
    loaded = _Reference(columns, rows, source, key, key_index, keyed, repeats, facts)

    def compare(
        path: Path, position: int, begun: _Start | None
    ) -> tuple[CompareResult, _Loaded]:
        return _compare_one(
            loaded,
            path,
            begun,
            config=config,
            max_examples=max_examples,
            plan=plan,
            rules=rules,
            temp_dir=temp_dir,
            on_search=None
            if on_key_search is None
            else partial(on_key_search, position),
        )

    begun = None if start is None else _Start(*compare(start, START_POSITION, None))
    return [compare(path, position, begun)[0] for position, path in enumerate(compared)]


@dataclass(frozen=True)
class _Reference:
    """The reference in memory, with the first row of each key when there is one and how
    many rows repeat it."""

    columns: tuple[str, ...]
    rows: list[Row]
    source: SourceFile
    key: str | None
    key_index: int | None
    keyed: dict[str, int]
    repeats: dict[str, int]
    keys: KeyFacts | None


@dataclass(frozen=True)
class _Loaded:
    """The rows of a compared file, with the first row of each key when there is one and
    how many rows repeat it."""

    rows: list[Row]
    keyed: dict[str, int]
    repeats: dict[str, int]


@dataclass(frozen=True)
class _Start:
    """The starting file in memory and its comparison with the reference."""

    result: CompareResult
    loaded: _Loaded

    def row(self, key: str) -> StartRow | None:
        at = self.loaded.keyed.get(key)
        return None if at is None else StartRow(at, self.loaded.rows[at])


def _compare_one(
    reference: _Reference,
    compared: Path,
    start: _Start | None,
    *,
    config: CsvConfig,
    max_examples: int,
    plan: MethodPlan,
    rules: Rules,
    temp_dir: Path | None,
    on_search: Callable[[int], None] | None,
) -> tuple[CompareResult, _Loaded]:
    columns, reference_rows = reference.columns, reference.rows
    key_index = reference.key_index
    compared_header, compared_rows, compared_file = _read(compared, config)
    check_structure(list(columns), compared_header)
    compared_keys: KeyFacts | None = None
    new: dict[str, int] = {}
    repeats: dict[str, int] = {}
    repairs: RepairTally | None = None
    if key_index is None:
        matched = _match_by_order(
            _contents(reference_rows, rules), _contents(compared_rows, rules)
        )
    else:
        new, repeats, compared_keys = _by_key(
            compared_rows, key_index, rules, max_examples, reference.repeats
        )
        matched = _match_by_key(reference.keyed, new)
        if start is not None:
            repairs = RepairTally(rules, key_index)
            for value, times in repeats.items():
                expected = reference.repeats.get(value, 0)
                in_start = start.loaded.repeats.get(value, 0)
                for nth in range(1, times + 1):
                    repairs.repeat(nth, expected, in_start)

    def begun(row: Row) -> StartRow | None:
        if start is None or key_index is None:
            return None
        return start.row(row[key_index])

    def started(row: Row) -> bool | None:
        return None if start is None else begun(row) is not None

    changes = ChangeCounter(
        changes_budget(plan.memory_budget_bytes), temp_dir, rules.date_order
    )
    try:
        tally = Tally(rules, key_index, max_examples, changes)
        for a, b in matched.pairs:
            old, now = reference_rows[a], compared_rows[b]
            first = begun(old)
            tally.pair(a, b, old, now, None if first is None else first.row)
            if repairs is not None:
                repairs.pair(a, b, old, now, first)
        for a in matched.deleted:
            tally.delete(a, reference_rows[a], started(reference_rows[a]))
        for b in matched.added:
            kept = started(compared_rows[b])
            tally.add(b, compared_rows[b], kept)
            if kept and repairs is not None:
                repairs.keep_added()
        result = tally.result(
            reference=reference.source,
            compared=compared_file,
            delimiter=config.delimiter,
            key=reference.key,
            alignment="approximate" if matched.approximate else "exact",
            reading=Reading(
                method="memory",
                memory_budget_bytes=plan.memory_budget_bytes,
                memory_estimate_bytes=plan.memory_estimate_bytes,
            ),
            reference_keys=reference.keys,
            compared_keys=compared_keys,
            repair=None
            if repairs is None or start is None
            else repairs.result(start.result),
            key_changes=None
            if key_index is None
            else _key_changes(
                reference_rows,
                compared_rows,
                matched,
                key_index,
                rules=rules,
                max_examples=max_examples,
                plan=plan,
                temp_dir=temp_dir,
                on_search=on_search,
            ),
        )
        return result, _Loaded(compared_rows, new, repeats)
    finally:
        changes.close()


def _key_changes(
    reference: list[Row],
    compared: list[Row],
    matched: _Matched,
    key_index: int,
    *,
    rules: Rules,
    max_examples: int,
    plan: MethodPlan,
    temp_dir: Path | None,
    on_search: Callable[[int], None] | None,
) -> KeyChanges:
    if not matched.deleted or not matched.added:
        return KeyChanges()
    budget = key_changes_budget(plan.memory_budget_bytes)
    with closing(
        KeyChangeFinder(
            rules,
            key_index,
            max_examples,
            budget,
            temp_dir,
            rows=len(matched.added) + len(matched.deleted),
            on_progress=on_search,
        )
    ) as finder:
        for b in matched.added:
            finder.add(b, compared[b])
        for a in matched.deleted:
            finder.delete(a, reference[a])
        return finder.result()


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


def _contents(rows: list[Row], rules: Rules) -> list[Row]:
    """The rows as they are matched by order: without the values of the ignored columns."""
    return [rules.content(row) for row in rows] if rules.ignored else rows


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


def _match_by_key(old: dict[str, int], new: dict[str, int]) -> _Matched:
    matched = _Matched()
    for value, a in old.items():
        b = new.get(value)
        if b is None:
            matched.deleted.append(a)
        else:
            matched.pairs.append((a, b))
    matched.added = [b for value, b in new.items() if value not in old]
    return matched


def _by_key(
    rows: list[Row],
    index: int,
    rules: Rules,
    max_examples: int,
    expected: dict[str, int] | None = None,
) -> tuple[dict[str, int], dict[str, int], KeyFacts]:
    """The first row of each key, how many other rows the repeated keys have, and what
    these are. ``expected`` has the repeats of the reference, ``None`` for itself."""
    keyed: dict[str, int] = {}
    repeats: dict[str, int] = {}
    tally = KeyTally(rules, max_examples)
    for at, row in enumerate(rows):
        value = row[index]
        tally.row(value)
        first = keyed.setdefault(value, at)
        if first != at:
            nth = repeats[value] = repeats.get(value, 0) + 1
            tally.repeat(
                at,
                value,
                row,
                first,
                rows[first],
                nth=nth,
                expected=nth if expected is None else expected.get(value, 0),
            )
    return keyed, repeats, tally.facts()
