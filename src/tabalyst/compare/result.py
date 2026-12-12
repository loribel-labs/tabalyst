# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What a comparison finds, whatever its method: the result, its examples and the
tally both methods feed as they pair, delete and add rows."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from tabalyst.errors import InputError

Row = tuple[str, ...]
Matching = Literal["order", "key"]
Alignment = Literal["exact", "approximate"]
Method = Literal["memory", "stream"]
IndexStorage = Literal["memory", "disk"]

MIN_SIMILARITY = 0.5
"""Share of equal values from which two rows are taken as one row modified.

Below it, a row of the compared file is more likely new than edited, so it is
counted as added rather than forced onto a reference row.
"""

DEFAULT_MAX_EXAMPLES = 100
"""Rows kept as examples for each kind of difference (deleted, modified, added)."""


class StructureMismatchError(InputError):
    """The two files do not have the same columns in the same order."""


@dataclass(frozen=True)
class SourceFile:
    """One of the two compared files, as it was read."""

    path: Path
    rows: int
    size_bytes: int
    sha256: str
    encoding: str

    @property
    def name(self) -> str:
        """The file name, without its folder."""
        return self.path.name


@dataclass(frozen=True)
class RowExample:
    """A deleted or added row: its data record number (1 for the first row after
    the header) in the file that holds it, and its values."""

    record: int
    values: Row


@dataclass(frozen=True)
class ValueChange:
    """One value that differs between a reference row and its compared row."""

    column: str
    before: str
    after: str


@dataclass(frozen=True)
class ModifiedExample:
    """A modified row: where it is in each file and the values that differ.

    ``key`` is the value of the key column when rows are matched by key.
    """

    reference_record: int
    compared_record: int
    key: str | None
    changes: tuple[ValueChange, ...]


@dataclass(frozen=True)
class Examples:
    """The first rows of each kind of difference, at most ``max_examples`` of each;
    the counts of the result say how many there are."""

    deleted: tuple[RowExample, ...] = ()
    modified: tuple[ModifiedExample, ...] = ()
    added: tuple[RowExample, ...] = ()


@dataclass(frozen=True)
class Reading:
    """How the files were read: the method, the memory budget that chose it, the
    memory the method was estimated to need, the window of ``stream`` by order, and
    where ``stream`` by key held its index of the reference rows."""

    method: Method
    memory_budget_bytes: int
    memory_estimate_bytes: int
    window: int | None = None
    key_index: IndexStorage | None = None


@dataclass(frozen=True)
class CompareResult:
    """The counts of a comparison between a reference file and a compared file.

    The compared file is expected to be the reference with rows deleted and values
    modified. ``added_rows`` counts the compared rows that match no reference row:
    it should be 0 under that expectation. ``alignment`` is ``approximate`` when a
    count may be off: a gap too large to be aligned exactly by ``memory``, or rows
    added under ``stream``, which may be a block of deletions longer than its window.
    """

    reference: SourceFile
    compared: SourceFile
    columns: tuple[str, ...]
    delimiter: str
    matching: Matching
    key: str | None
    alignment: Alignment
    unchanged_rows: int
    modified_rows: int
    deleted_rows: int
    added_rows: int
    changed_values: int
    reading: Reading
    changes_by_column: dict[str, int] = field(default_factory=dict)
    max_examples: int = DEFAULT_MAX_EXAMPLES
    examples: Examples = field(default_factory=Examples)

    @property
    def reference_rows(self) -> int:
        """Data rows of the reference file."""
        return self.reference.rows

    @property
    def compared_rows(self) -> int:
        """Data rows of the compared file."""
        return self.compared.rows

    @property
    def matched_rows(self) -> int:
        """Rows present in both files, modified or not."""
        return self.unchanged_rows + self.modified_rows

    @property
    def compared_values(self) -> int:
        """Values checked one by one: every column of every matched row."""
        return self.matched_rows * len(self.columns)

    @property
    def reference_values(self) -> int:
        """Every value of the reference file."""
        return self.reference_rows * len(self.columns)


def check_structure(reference: list[str], compared: list[str]) -> None:
    """Raise ``StructureMismatchError`` unless both headers are the same, in order."""
    if reference == compared:
        return
    missing = [name for name in reference if name not in compared]
    extra = [name for name in compared if name not in reference]
    details: list[str] = []
    if missing:
        details.append(f"missing from the compared file: {', '.join(missing)}")
    if extra:
        details.append(f"not in the reference file: {', '.join(extra)}")
    if not details:
        details.append("the same columns appear in another order")
    raise StructureMismatchError(
        "The two files do not have the same structure (" + "; ".join(details) + ")."
    )


def similarity(left: Row, right: Row) -> float:
    """The share of the columns where both rows hold the same value."""
    if not left:
        return 1.0
    equal = sum(1 for a, b in zip(left, right, strict=True) if a == b)
    return equal / len(left)


class Tally:
    """The counts and the examples of a comparison, fed one row at a time.

    Record numbers are given from 0 (the first data row) and kept from 1. The modified
    examples are the first pairs fed, or with ``modified_by_reference`` the pairs of
    the first reference rows, whatever the order they are fed in: a method that pairs
    in the order of the compared file then keeps the examples of one that pairs in the
    order of the reference.
    """

    def __init__(
        self,
        columns: tuple[str, ...],
        key_index: int | None,
        max_examples: int,
        *,
        modified_by_reference: bool = False,
    ) -> None:
        self.columns = columns
        self.key_index = key_index
        self.max_examples = max_examples
        self.unchanged = self.modified = self.changed_values = 0
        self.deleted = self.added = 0
        self.by_column = [0] * len(columns)
        self.deleted_examples: list[RowExample] = []
        self.added_examples: list[RowExample] = []
        self.modified_examples: list[ModifiedExample] = []
        self.modified_by_reference = modified_by_reference
        # The examples of the lowest reference records, kept as a heap whose top is
        # the highest of them, so that a lower one replaces it in logarithmic time.
        self._lowest: list[tuple[int, ModifiedExample]] = []

    def pair(self, reference_at: int, compared_at: int, old: Row, new: Row) -> None:
        """A reference row and the compared row matched with it."""
        if old == new:
            self.unchanged += 1
            return
        self.modified += 1
        changes: list[ValueChange] = []
        for index, (before, after) in enumerate(zip(old, new, strict=True)):
            if before != after:
                self.by_column[index] += 1
                self.changed_values += 1
                changes.append(ValueChange(self.columns[index], before, after))
        if self.modified_by_reference:
            self._keep_lowest(reference_at, compared_at, old, changes)
        elif len(self.modified_examples) < self.max_examples:
            self.modified_examples.append(
                self._example(reference_at, compared_at, old, changes)
            )

    def _example(
        self, reference_at: int, compared_at: int, old: Row, changes: list[ValueChange]
    ) -> ModifiedExample:
        return ModifiedExample(
            reference_record=reference_at + 1,
            compared_record=compared_at + 1,
            key=None if self.key_index is None else old[self.key_index],
            changes=tuple(changes),
        )

    def _keep_lowest(
        self, reference_at: int, compared_at: int, old: Row, changes: list[ValueChange]
    ) -> None:
        if self.max_examples == 0:
            return
        lowest = self._lowest
        if len(lowest) < self.max_examples:
            example = self._example(reference_at, compared_at, old, changes)
            heapq.heappush(lowest, (-reference_at, example))
        elif -lowest[0][0] > reference_at:
            example = self._example(reference_at, compared_at, old, changes)
            heapq.heapreplace(lowest, (-reference_at, example))

    def delete(self, reference_at: int, row: Row) -> None:
        """A reference row with no match in the compared file."""
        self.deleted += 1
        if len(self.deleted_examples) < self.max_examples:
            self.deleted_examples.append(RowExample(reference_at + 1, row))

    def add(self, compared_at: int, row: Row) -> None:
        """A compared row that matches no reference row."""
        self.added += 1
        if len(self.added_examples) < self.max_examples:
            self.added_examples.append(RowExample(compared_at + 1, row))

    def result(
        self,
        *,
        reference: SourceFile,
        compared: SourceFile,
        delimiter: str,
        key: str | None,
        alignment: Alignment,
        reading: Reading,
    ) -> CompareResult:
        """The result once every row was fed. The examples are the first rows fed of
        each kind: a method feeds deleted and added rows in file order."""
        if self.modified_by_reference:
            self.modified_examples = [
                example
                for _, example in sorted(self._lowest, key=lambda kept: -kept[0])
            ]
        return CompareResult(
            reference=reference,
            compared=compared,
            columns=self.columns,
            delimiter=delimiter,
            matching="order" if key is None else "key",
            key=key,
            alignment=alignment,
            unchanged_rows=self.unchanged,
            modified_rows=self.modified,
            deleted_rows=self.deleted,
            added_rows=self.added,
            changed_values=self.changed_values,
            changes_by_column=dict(zip(self.columns, self.by_column, strict=True)),
            max_examples=self.max_examples,
            examples=Examples(
                deleted=tuple(self.deleted_examples),
                modified=tuple(self.modified_examples),
                added=tuple(self.added_examples),
            ),
            reading=reading,
        )
