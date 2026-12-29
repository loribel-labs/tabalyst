# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What a comparison finds, whatever its method: the result, its examples and the
tally both methods feed as they pair, delete and add rows."""

from __future__ import annotations

import heapq
from collections import Counter, deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Final, Literal, NamedTuple

from tabalyst.compare.dateorders import DateOrderSearch
from tabalyst.compare.gaps import GapKind, Gaps, GapTally
from tabalyst.compare.keychanges import KeyChanges
from tabalyst.compare.natures import (
    NATURES,
    DateOrder,
    DateReading,
    Nature,
    date_reading,
    nature_of,
)
from tabalyst.compare.rules import DateOrderBy, Row, Rules, Tolerances
from tabalyst.compare.transformations import ChangeCounter, Transformations
from tabalyst.errors import InputError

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
"""Rows kept as examples for each kind of difference (deleted, modified, added, and
the exact copies and the conflicts of a repeated key)."""

MAX_COLUMN_EXAMPLES = 3
"""Distinct changes kept as examples for each nature of each column."""


RepairStatus = Literal[
    "repaired",
    "repaired_within_tolerance",
    "untouched",
    "still_different",
    "new",
    "reformatted",
]
START_STATUSES: tuple[RepairStatus, ...] = (
    "repaired",
    "repaired_within_tolerance",
    "untouched",
    "still_different",
)
"""What became of a value that differs from the reference in the starting file."""
SINCE_STATUSES: tuple[RepairStatus, ...] = ("new", "reformatted")
"""What a value that was right at the start is when it now differs; ``reformatted`` is a
date now written in another format."""
REPAIR_STATUSES: tuple[RepairStatus, ...] = START_STATUSES + SINCE_STATUSES


def start_statuses(tolerances: bool) -> tuple[RepairStatus, ...]:
    """The ones of ``START_STATUSES`` to show: one of them needs a tolerance."""
    return tuple(
        status
        for status in START_STATUSES
        if tolerances or status != "repaired_within_tolerance"
    )


def status_of(
    reference: str,
    start: str,
    compared: str,
    nature: Nature | None,
    *,
    tolerated_at_start: bool = False,
    tolerated_now: bool = False,
) -> RepairStatus | None:
    """What became of a value, ``None`` when it was right at the start and still is.
    ``nature`` is the one of the change from ``reference`` to ``compared``, ``None`` when
    they agree. A value within the tolerance of its column is right, but only the text of
    the reference is ``repaired``."""
    if start == reference or tolerated_at_start:
        if compared == reference or tolerated_now:
            return None
        return "reformatted" if nature == "same_date" else "new"
    if compared == reference:
        return "repaired"
    if tolerated_now:
        return "repaired_within_tolerance"
    return "untouched" if compared == start else "still_different"


MAX_SLICES = 200
"""Most slices a file is cut into to say where its changes are."""


class StructureMismatchError(InputError):
    """The two files do not have the same columns in the same order."""


@dataclass(frozen=True)
class SourceFile:
    """The reference or a compared file, as it was read."""

    path: Path
    rows: int
    size_bytes: int
    sha256: str
    encoding: str

    @property
    def name(self) -> str:
        """The file name, without its folder."""
        return self.path.name


class StartRow(NamedTuple):
    """The row the starting file has for a key, and its record number from 0."""

    record: int
    row: Row


@dataclass(frozen=True)
class RowExample:
    """A deleted or added row: its data record number (1 for the first row after
    the header) in the file that holds it, its values, and whether the starting file
    has its key, ``None`` without a starting file."""

    record: int
    values: Row
    in_start: bool | None = None


@dataclass(frozen=True)
class ValueChange:
    """One value that differs between a reference row and its compared row. ``start`` is
    the value of the starting file and ``status`` what became of it, both ``None`` when no
    starting file has the row."""

    column: str
    before: str
    after: str
    nature: Nature
    start: str | None = None
    status: RepairStatus | None = None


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
class ChangeExample:
    """A change of a column, where its first occurrence in the reference is."""

    reference_record: int
    compared_record: int
    key: str | None
    before: str
    after: str


@dataclass(frozen=True)
class NatureCount:
    """The differences of one nature in a column, with a few distinct changes."""

    nature: Nature
    count: int
    examples: tuple[ChangeExample, ...]


@dataclass(frozen=True)
class DateReadings:
    """The dates of a column that read only with the day first (``25/12/2026``), and only
    with the month first (``12/25/2026``). The ``contradicting`` ones among them do not fit
    the order that the dates of their row are read with."""

    day_first: int = 0
    month_first: int = 0
    contradicting: int = 0


@dataclass(frozen=True)
class GroupDates:
    """The dates of the rows of a group in one file, all columns together: those that read
    in one order only, and in ``two_ways``."""

    day_first: int = 0
    month_first: int = 0
    two_ways: int = 0


@dataclass(frozen=True)
class DateOrderGroup:
    """The reference rows that have ``value`` in the column of ``Rules.date_order_by``, the
    order their dates are read with and, among the differences between two dates, those of
    each file. ``value`` is ``None`` for the rows whose value has no order of its own."""

    value: str | None
    date_order: DateOrder | None
    rows: int
    reference: GroupDates
    compared: GroupDates


_DATE_NATURES: Final = frozenset({"same_date", "ambiguous_date", "other_date"})


@dataclass(frozen=True)
class ColumnDifferences:
    """The differences of a column: by nature, most frequent first, and the changes
    repeated in it. ``reference_dates`` and ``compared_dates`` count, among the differences
    between two dates, those of each file that read in one order only. The ``tolerated``
    values are not differences: ``largest_tolerated_gap`` is the widest of their gaps.
    ``gaps`` measures the differences between two numbers or two dates."""

    column: str
    different: int
    natures: tuple[NatureCount, ...]
    transformations: Transformations
    reference_dates: DateReadings = DateReadings()
    compared_dates: DateReadings = DateReadings()
    tolerance: Decimal | None = None
    tolerated: int = 0
    largest_tolerated_gap: Decimal | None = None
    gaps: Mapping[GapKind, Gaps] = field(default_factory=dict)


@dataclass(frozen=True)
class RepeatedDifference:
    """A value of a row that repeats a key, where it differs from the first row."""

    column: str
    first: str
    repeated: str


@dataclass(frozen=True)
class RepeatedRow:
    """A row whose key an earlier row of the same file has. Without ``differences``
    it is an exact copy of that first row, otherwise a conflict."""

    record: int
    first_record: int
    key: str
    differences: tuple[RepeatedDifference, ...]


@dataclass(frozen=True)
class KeyFacts:
    """The keys of one file. Only the first row of each key is compared: the
    ``repeated_rows`` are ``exact_copies`` of it or ``conflicts``. ``extra_rows`` are the
    repeated rows beyond those the reference has for the same key."""

    distinct: int
    repeated_keys: int
    exact_copies: int
    conflicts: int
    empty_rows: int
    copy_examples: tuple[RepeatedRow, ...] = ()
    conflict_examples: tuple[RepeatedRow, ...] = ()
    extra_rows: int = 0

    @property
    def repeated_rows(self) -> int:
        """Rows left out of the comparison because their key came earlier."""
        return self.exact_copies + self.conflicts


@dataclass(frozen=True)
class Examples:
    """Rows of each kind of difference, at most ``max_examples`` of each: the first
    deleted and added rows, and modified rows of every nature. The counts of the
    result say how many there are."""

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
class SliceCounts:
    """How many rows of a kind each slice of a file holds, in file order. A slice has
    ``rows_per_slice`` rows, a power of 2, but the last one, which may be shorter."""

    rows_per_slice: int = 1
    counts: tuple[int, ...] = ()


@dataclass(frozen=True)
class Positions:
    """Where the changes are: the deleted and the modified rows by slice of the
    reference, the added rows by slice of the compared file."""

    deleted: SliceCounts = field(default_factory=SliceCounts)
    modified: SliceCounts = field(default_factory=SliceCounts)
    added: SliceCounts = field(default_factory=SliceCounts)


@dataclass(frozen=True)
class CompareResult:
    """The counts of a comparison between a reference file and a compared file.

    The compared file is expected to be the reference with rows deleted and values
    modified. ``added_rows`` counts the compared rows that match no reference row:
    it should be 0 under that expectation. The unchanged rows include the
    ``tolerated_rows``, whose values differ only within a tolerance. ``columns`` holds every
    column of the files, ``column_differences`` those that are not ignored. ``alignment`` is ``approximate`` when a
    count may be off: a gap too large to be aligned exactly by ``memory``, or rows
    added under ``stream``, which may be a block of deletions longer than its window.
    ``rows_by_changes`` gives, for each number of different values that a modified row
    has, the modified rows that have as many. ``date_order_groups`` follows the values of
    ``date_order_by``, then the other rows, if any. ``repair`` is there with a starting file, and
    ``key_changes`` when rows are matched by key: it never changes the other counts.
    ``date_order_search`` is there when the orders were searched for: ``date_order`` and
    ``date_order_by`` then hold what it found.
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
    column_differences: tuple[ColumnDifferences, ...]
    reference_keys: KeyFacts | None = None
    compared_keys: KeyFacts | None = None
    max_examples: int = DEFAULT_MAX_EXAMPLES
    examples: Examples = field(default_factory=Examples)
    positions: Positions = field(default_factory=Positions)
    rows_by_changes: tuple[tuple[int, int], ...] = ()
    repair: RepairResult | None = None
    date_order: DateOrder | None = None
    tolerated_rows: int = 0
    ignored_columns: tuple[str, ...] = ()
    tolerances: Tolerances = field(default_factory=Tolerances)
    key_changes: KeyChanges | None = None
    date_order_by: DateOrderBy | None = None
    date_order_groups: tuple[DateOrderGroup, ...] = ()
    date_order_search: DateOrderSearch | None = None

    @property
    def tolerated_values(self) -> int:
        """Values of the matched rows that differ within the tolerance of their column."""
        return sum(entry.tolerated for entry in self.column_differences)

    @property
    def changes_by_column(self) -> dict[str, int]:
        """The values that differ in each compared column, ``0`` included."""
        return {entry.column: entry.different for entry in self.column_differences}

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
        """Values checked one by one: every column of every matched row, the ignored
        columns apart."""
        return self.matched_rows * len(self.column_differences)

    @property
    def reference_values(self) -> int:
        """Every value of the reference file, those of the ignored columns included."""
        return self.reference_rows * len(self.columns)


@dataclass(frozen=True)
class RepairExample:
    """A value of a row that the three files have, with its record in each.

    ``start_nature`` is the nature of its difference in the starting file, ``None`` for a
    new one; ``compared_nature`` in the compared file, ``None`` for a repaired one."""

    reference_record: int
    start_record: int
    compared_record: int
    key: str
    reference: str
    start: str
    compared: str
    start_nature: Nature | None
    compared_nature: Nature | None


@dataclass(frozen=True)
class RepairCount:
    """The values of a column with one status and one nature: the nature at the start,
    or for a new difference the one in the compared file."""

    status: RepairStatus
    nature: Nature
    count: int
    examples: tuple[RepairExample, ...]


@dataclass(frozen=True)
class ColumnRepairs:
    """What became of the values of a column."""

    column: str
    counts: tuple[RepairCount, ...]
    still_different_emptied: int
    """The values still different that held a text at the start and no longer do."""


@dataclass(frozen=True)
class RepairResult:
    """What a compared file made of the differences of the starting file.

    Values have a status only in the ``rows_in_all`` rows that the three files have: a
    row missing from a file is counted as a row, never as altered values.
    ``restored_rows`` are the matched rows the starting file lacks, with
    ``restored_differences`` different values, and ``added_kept`` the added rows it also
    has. ``duplicates_kept`` are the rows repeated beyond the reference that the starting
    file already repeats as many times. ``start`` is the comparison of the starting file with the reference.
    """

    start: CompareResult
    rows_in_all: int
    restored_rows: int
    restored_differences: int
    added_kept: int
    duplicates_kept: int
    columns: tuple[ColumnRepairs, ...]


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


class KeyTally:
    """The keys of one file, fed one row at a time in the order of the file. Two rows are
    exact copies when their values are the same texts, ignored columns apart: a tolerance
    does not apply to them."""

    def __init__(self, rules: Rules, max_examples: int) -> None:
        self._rules = rules
        self._max_examples = max_examples
        self._rows = self._empty = self._repeated_keys = 0
        self._copies = self._conflicts = self._extra = 0
        self._copy_examples: list[RepeatedRow] = []
        self._conflict_examples: list[RepeatedRow] = []

    def row(self, key: str) -> None:
        """Any row of the file, whether its key is repeated or not."""
        self._rows += 1
        if not key.strip():
            self._empty += 1

    def repeat(
        self,
        at: int,
        key: str,
        row: Row,
        first_at: int,
        first: Row,
        *,
        nth: int,
        expected: int,
    ) -> None:
        """A row whose key the row ``first`` already has, the ``nth`` one to repeat it,
        from 1; the reference repeats this key ``expected`` times. Record numbers are
        given from 0."""
        if nth == 1:
            self._repeated_keys += 1
        if nth > expected:
            self._extra += 1
        rules = self._rules
        if rules.content(row) == rules.content(first):
            self._copies += 1
            kept = self._copy_examples
        else:
            self._conflicts += 1
            kept = self._conflict_examples
        if len(kept) < self._max_examples:
            kept.append(
                RepeatedRow(
                    record=at + 1,
                    first_record=first_at + 1,
                    key=key,
                    differences=tuple(
                        RepeatedDifference(rules.columns[at], first[at], row[at])
                        for at in rules.compared
                        if first[at] != row[at]
                    ),
                )
            )

    def facts(self) -> KeyFacts:
        """The counts once every row was fed."""
        return KeyFacts(
            distinct=self._rows - self._copies - self._conflicts,
            repeated_keys=self._repeated_keys,
            exact_copies=self._copies,
            conflicts=self._conflicts,
            empty_rows=self._empty,
            copy_examples=tuple(self._copy_examples),
            conflict_examples=tuple(self._conflict_examples),
            extra_rows=self._extra,
        )


class SliceCounter:
    """Counts rows by slice of a file whose length is not known yet, in at most
    ``MAX_SLICES`` counts: the slices double each time the file passes them, so the
    result does not depend on the order of the calls."""

    __slots__ = ("_counts", "_width")

    def __init__(self) -> None:
        self._width = 1
        self._counts: list[int] = [0] * MAX_SLICES

    def add(self, at: int) -> None:
        """Count the row at ``at``, from 0."""
        while at >= self._width * MAX_SLICES:
            self._double()
        self._counts[at // self._width] += 1

    def _double(self) -> None:
        old = self._counts
        merged = [old[n] + old[n + 1] for n in range(0, MAX_SLICES, 2)]
        self._counts = merged + [0] * (MAX_SLICES - len(merged))
        self._width *= 2

    def slices(self, rows: int) -> SliceCounts:
        """The counts once every row was fed, for a file of ``rows`` rows."""
        while rows > self._width * MAX_SLICES:
            self._double()
        used = -(-rows // self._width)
        return SliceCounts(self._width, tuple(self._counts[:used]))


class _FirstChanges:
    """The distinct changes of a nature in a column that come first in the reference.

    What is kept does not depend on the order of the calls: a change dropped for
    earlier ones can only come back with a record earlier than theirs.
    """

    __slots__ = ("count", "kept")

    def __init__(self) -> None:
        self.count = 0
        self.kept: dict[tuple[str, str], ChangeExample] = {}

    def add(
        self,
        reference_at: int,
        compared_at: int,
        key: str | None,
        pair: tuple[str, str],
    ) -> None:
        self.count += 1
        kept = self.kept
        record = reference_at + 1
        known = kept.get(pair)
        if known is not None:
            if known.reference_record <= record:
                return
        elif len(kept) == MAX_COLUMN_EXAMPLES:
            last = max(kept, key=lambda other: kept[other].reference_record)
            if kept[last].reference_record <= record:
                return
            del kept[last]
        kept[pair] = ChangeExample(record, compared_at + 1, key, *pair)

    def examples(self) -> tuple[ChangeExample, ...]:
        return tuple(
            sorted(self.kept.values(), key=lambda example: example.reference_record)
        )


_Kind = tuple[Nature, RepairStatus | None]


class Tally:
    """The counts and the examples of a comparison, fed one row at a time.

    Record numbers are given from 0 (the first data row) and kept from 1. The pairs may
    be fed in any order: the examples and the counts are the same. The deleted and the
    added rows are fed in the order of their file. ``changes`` counts the repeated
    changes; its owner closes it.
    """

    def __init__(
        self,
        rules: Rules,
        key_index: int | None,
        max_examples: int,
        changes: ChangeCounter,
    ) -> None:
        columns = rules.columns
        self.rules = rules
        self.key_index = key_index
        self.max_examples = max_examples
        self.unchanged = self.modified = self.changed_values = 0
        self.deleted = self.added = self.tolerated_rows = 0
        self._tolerated = [0] * len(columns)
        self._gaps: list[Decimal | None] = [None] * len(columns)
        self.deleted_examples: list[RowExample] = []
        self.added_examples: list[RowExample] = []
        self._deleted_at = SliceCounter()
        self._modified_at = SliceCounter()
        self._added_at = SliceCounter()
        # One count for each number of different values: at most one per column.
        self._rows_by_changes = [0] * (len(columns) + 1)
        self._changes = changes
        self._gap_tally = GapTally(len(columns), changes)
        self._natures: list[dict[Nature, _FirstChanges]] = [{} for _ in columns]
        # The dates of each column with one reading, by file (0 is the reference).
        self._dates: list[Counter[tuple[int, DateOrder]]] = [Counter() for _ in columns]
        self._contradicting: list[Counter[int]] = [Counter() for _ in columns]
        self._group_rows: Counter[str | None] = Counter()
        self._group_dates: Counter[tuple[str | None, int, DateReading]] = Counter()
        # For each nature, and with a starting file each status of it, the modified rows
        # of the lowest reference records, as a heap whose top is the highest of them: a
        # lower one replaces it in logarithmic time.
        self._lowest: dict[_Kind, list[tuple[int, ModifiedExample]]] = {}

    def pair(
        self,
        reference_at: int,
        compared_at: int,
        old: Row,
        new: Row,
        start: Row | None = None,
    ) -> None:
        """A reference row and the compared row matched with it; ``start`` is the row of
        the starting file, for the examples only."""
        if self.rules.date_order_by is not None:
            self._group_rows[self.rules.order_value(old)] += 1
        if old == new:
            self.unchanged += 1
            return
        rules = self.rules
        key = None if self.key_index is None else old[self.key_index]
        date_order = rules.order_of(old)
        found: list[tuple[int, Nature]] = []
        tolerated = False
        for index, (before, after) in enumerate(zip(old, new, strict=True)):
            if before == after or index in rules.ignored:
                continue
            gap = rules.gap(index, before, after)
            if gap is not None:
                tolerated = True
                self._tolerated[index] += 1
                largest = self._gaps[index]
                if largest is None or gap > largest:
                    self._gaps[index] = gap
                continue
            nature = nature_of(before, after, date_order)
            found.append((index, nature))
            self._changes.add(index, before, after, nature)
            self._gap_tally.add(index, nature, before, after, date_order)
            if nature in _DATE_NATURES:
                for side, text in enumerate((before, after)):
                    reading = date_reading(text)
                    if reading is None:
                        continue
                    if rules.date_order_by is not None:
                        self._group_dates[rules.order_value(old), side, reading] += 1
                    if reading != "both":
                        self._dates[index][side, reading] += 1
                        if date_order is not None and reading != date_order:
                            self._contradicting[index][side] += 1
            natures = self._natures[index]
            changes = natures.get(nature)
            if changes is None:
                changes = natures[nature] = _FirstChanges()
            changes.add(reference_at, compared_at, key, (before, after))
        if not found:
            self.unchanged += 1
            self.tolerated_rows += tolerated
            return
        self.modified += 1
        self._modified_at.add(reference_at)
        self.changed_values += len(found)
        self._rows_by_changes[len(found)] += 1

        example: ModifiedExample | None = None
        statuses: list[RepairStatus | None] = [
            None
            if start is None
            else status_of(
                old[index],
                start[index],
                new[index],
                nature,
                tolerated_at_start=not rules.differs(index, old[index], start[index]),
            )
            for index, nature in found
        ]
        kinds: set[_Kind] = {
            (nature, status)
            for (_, nature), status in zip(found, statuses, strict=True)
        }
        for of in kinds:
            lowest = self._lowest.setdefault(of, [])
            full = len(lowest) >= self.max_examples
            if full and (not lowest or -lowest[0][0] <= reference_at):
                continue
            if example is None:
                example = ModifiedExample(
                    reference_record=reference_at + 1,
                    compared_record=compared_at + 1,
                    key=key,
                    changes=tuple(
                        ValueChange(
                            rules.columns[index],
                            old[index],
                            new[index],
                            kind,
                            None if start is None else start[index],
                            status,
                        )
                        for (index, kind), status in zip(found, statuses, strict=True)
                    ),
                )
            if full:
                heapq.heapreplace(lowest, (-reference_at, example))
            else:
                heapq.heappush(lowest, (-reference_at, example))

    def delete(self, reference_at: int, row: Row, in_start: bool | None = None) -> None:
        """A reference row with no match in the compared file."""
        if self.rules.date_order_by is not None:
            self._group_rows[self.rules.order_value(row)] += 1
        self.deleted += 1
        self._deleted_at.add(reference_at)
        if len(self.deleted_examples) < self.max_examples:
            self.deleted_examples.append(RowExample(reference_at + 1, row, in_start))

    def add(self, compared_at: int, row: Row, in_start: bool | None = None) -> None:
        """A compared row that matches no reference row."""
        self.added += 1
        self._added_at.add(compared_at)
        if len(self.added_examples) < self.max_examples:
            self.added_examples.append(RowExample(compared_at + 1, row, in_start))

    def _modified_examples(self) -> tuple[ModifiedExample, ...]:
        """At most ``max_examples`` modified rows in the order of the reference: each
        nature, and with a starting file each status of it, gives its first row, then its
        second, until the rows are enough."""
        statuses: tuple[RepairStatus | None, ...] = (None, *REPAIR_STATUSES)
        queues = [
            deque(sorted(self._lowest[nature, status], key=lambda kept: -kept[0]))
            for status in statuses
            for nature in NATURES
            if (nature, status) in self._lowest
        ]
        taken: dict[int, ModifiedExample] = {}
        while queues and len(taken) < self.max_examples:
            for queue in queues:
                while queue and -queue[0][0] in taken:
                    queue.popleft()
                if queue and len(taken) < self.max_examples:
                    at, example = queue.popleft()
                    taken[-at] = example
            queues = [queue for queue in queues if queue]
        return tuple(taken[at] for at in sorted(taken))

    def _column_differences(self) -> tuple[ColumnDifferences, ...]:
        repeated = self._changes.results()
        gaps = self._gap_tally.results()
        columns = []
        for index in self.rules.compared:
            natures = [
                NatureCount(nature, changes.count, changes.examples())
                for nature in NATURES
                if (changes := self._natures[index].get(nature)) is not None
            ]
            natures.sort(key=lambda entry: -entry.count)
            dates, against = self._dates[index], self._contradicting[index]
            columns.append(
                ColumnDifferences(
                    column=self.rules.columns[index],
                    different=sum(entry.count for entry in natures),
                    natures=tuple(natures),
                    transformations=repeated.get(index, Transformations()),
                    reference_dates=DateReadings(
                        dates[0, "dmy"], dates[0, "mdy"], against[0]
                    ),
                    compared_dates=DateReadings(
                        dates[1, "dmy"], dates[1, "mdy"], against[1]
                    ),
                    tolerance=self.rules.by_position[index],
                    tolerated=self._tolerated[index],
                    largest_tolerated_gap=self._gaps[index],
                    gaps=gaps[index],
                )
            )
        return tuple(columns)

    def _date_order_groups(self) -> tuple[DateOrderGroup, ...]:
        by = self.rules.date_order_by
        if by is None:
            return ()
        groups: list[tuple[str | None, DateOrder | None]] = list(by.orders.items())
        if self._group_rows[None]:
            groups.append((None, self.rules.date_order))
        dates = self._group_dates
        return tuple(
            DateOrderGroup(
                value,
                order,
                self._group_rows[value],
                *(
                    GroupDates(
                        dates[value, side, "dmy"],
                        dates[value, side, "mdy"],
                        dates[value, side, "both"],
                    )
                    for side in (0, 1)
                ),
            )
            for value, order in groups
        )

    def result(
        self,
        *,
        reference: SourceFile,
        compared: SourceFile,
        delimiter: str,
        key: str | None,
        alignment: Alignment,
        reading: Reading,
        reference_keys: KeyFacts | None = None,
        compared_keys: KeyFacts | None = None,
        repair: RepairResult | None = None,
        key_changes: KeyChanges | None = None,
    ) -> CompareResult:
        """The result once every row was fed."""
        return CompareResult(
            reference=reference,
            compared=compared,
            columns=self.rules.columns,
            delimiter=delimiter,
            matching="order" if key is None else "key",
            key=key,
            alignment=alignment,
            unchanged_rows=self.unchanged,
            modified_rows=self.modified,
            deleted_rows=self.deleted,
            added_rows=self.added,
            changed_values=self.changed_values,
            column_differences=self._column_differences(),
            reference_keys=reference_keys,
            compared_keys=compared_keys,
            max_examples=self.max_examples,
            examples=Examples(
                deleted=tuple(self.deleted_examples),
                modified=self._modified_examples(),
                added=tuple(self.added_examples),
            ),
            positions=Positions(
                deleted=self._deleted_at.slices(reference.rows),
                modified=self._modified_at.slices(reference.rows),
                added=self._added_at.slices(compared.rows),
            ),
            rows_by_changes=tuple(
                (changes, rows)
                for changes, rows in enumerate(self._rows_by_changes)
                if rows
            ),
            reading=reading,
            repair=repair,
            date_order=self.rules.date_order,
            tolerated_rows=self.tolerated_rows,
            ignored_columns=self.rules.ignored_columns,
            tolerances=self.rules.tolerances,
            key_changes=key_changes,
            date_order_by=self.rules.date_order_by,
            date_order_groups=self._date_order_groups(),
        )
