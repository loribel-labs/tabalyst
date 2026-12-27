# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What became of the differences of a starting file: each value of a row that the
reference, the starting file and a compared file all hold is read on its three values."""

from __future__ import annotations

from tabalyst.compare.natures import NATURES, DateOrder, Nature, nature_of
from tabalyst.compare.result import (
    MAX_COLUMN_EXAMPLES,
    REPAIR_STATUSES,
    ColumnRepairs,
    CompareResult,
    RepairCount,
    RepairExample,
    RepairResult,
    RepairStatus,
    Row,
    StartRow,
    status_of,
)
from tabalyst.compare.rules import Rules

_Values = tuple[str, str, str]
_Records = tuple[int, int, int]


class _FirstValues:
    """The count of a status and nature in a column, with the distinct values that come
    first in the reference, whatever the order of the calls. Each keeps the order of the
    dates of its row."""

    __slots__ = ("count", "kept")

    def __init__(self) -> None:
        self.count = 0
        self.kept: dict[_Values, tuple[_Records, str, DateOrder | None]] = {}

    def add(
        self,
        records: _Records,
        key: str,
        values: _Values,
        date_order: DateOrder | None,
    ) -> None:
        self.count += 1
        kept = self.kept
        known = kept.get(values)
        if known is not None:
            if known[0] <= records:
                return
        elif len(kept) == MAX_COLUMN_EXAMPLES:
            last = max(kept, key=lambda other: kept[other][:2])
            if kept[last][0] <= records:
                return
            del kept[last]
        kept[values] = (records, key, date_order)


class RepairTally:
    """The counts and the examples of the repairs of one compared file, fed one row at a
    time in any order. Record numbers are given from 0 and kept from 1."""

    def __init__(self, rules: Rules, key_index: int) -> None:
        columns = rules.columns
        self._rules = rules
        self._duplicates_kept = 0
        self._still_emptied = [0] * len(columns)
        self._key_index = key_index
        self._in_all = self._restored = self._added_kept = 0
        self._restored_differences = 0
        # A repair is counted under the nature of the difference at the start, a new
        # difference under its own.
        self._found: list[dict[tuple[RepairStatus, Nature], _FirstValues]] = [
            {} for _ in columns
        ]

    def pair(
        self,
        reference_at: int,
        compared_at: int,
        old: Row,
        new: Row,
        start: StartRow | None,
    ) -> None:
        """A compared row matched with a reference row, and the row the starting file
        has for the key, ``None`` when it lacks it: its values then have no status."""
        if start is None:
            self._restored += 1
            self._restored_differences += sum(
                self._rules.differs(at, old[at], new[at]) for at in self._rules.compared
            )
            return
        self._in_all += 1
        if old == new and start.row == old:
            return
        records = (reference_at, start.record, compared_at)
        rules = self._rules
        order = rules.order_of(old)
        for index, values in enumerate(zip(old, start.row, new, strict=True)):
            reference, begun, compared = values
            if begun == reference == compared or index in rules.ignored:
                continue
            differs = rules.differs(index, reference, compared)
            if not rules.differs(index, reference, begun):
                if not differs:
                    continue
                nature = nature_of(reference, compared, order)
                status = status_of(*values, nature, tolerated_at_start=True)
            else:
                # The nature now does not change the status of a value already different.
                nature = nature_of(reference, begun, order)
                status = status_of(*values, None, tolerated_now=not differs)
                if (
                    status == "still_different"
                    and not compared.strip()
                    and begun.strip()
                    and reference.strip()
                ):
                    self._still_emptied[index] += 1
            if status is None:
                continue
            found = self._found[index]
            entry = found.get((status, nature))
            if entry is None:
                entry = found[status, nature] = _FirstValues()
            entry.add(records, old[self._key_index], values, order)

    def keep_added(self) -> None:
        """A row without a match in the reference that the starting file also has."""
        self._added_kept += 1

    def repeat(self, nth: int, in_reference: int, in_start: int) -> None:
        """The ``nth`` row, from 1, that repeats a key in the compared file; the reference
        and the starting file repeat the key as many times as given."""
        if in_reference < nth <= in_start:
            self._duplicates_kept += 1

    def _example(
        self,
        status: RepairStatus,
        nature: Nature,
        key: str,
        values: _Values,
        records: _Records,
        date_order: DateOrder | None,
    ) -> RepairExample:
        reference, start, compared = values
        compared_nature: Nature | None = nature
        if status in ("repaired", "repaired_within_tolerance"):
            compared_nature = None
        elif status == "still_different":
            compared_nature = nature_of(reference, compared, date_order)
        return RepairExample(
            reference_record=records[0] + 1,
            start_record=records[1] + 1,
            compared_record=records[2] + 1,
            key=key,
            reference=reference,
            start=start,
            compared=compared,
            start_nature=None if status in ("new", "reformatted") else nature,
            compared_nature=compared_nature,
        )

    def result(self, start: CompareResult) -> RepairResult:
        """The result once every row was fed; ``start`` is the comparison of the starting
        file with the reference."""
        return RepairResult(
            start=start,
            rows_in_all=self._in_all,
            restored_rows=self._restored,
            restored_differences=self._restored_differences,
            added_kept=self._added_kept,
            duplicates_kept=self._duplicates_kept,
            columns=tuple(
                ColumnRepairs(
                    column=self._rules.columns[at],
                    counts=tuple(
                        RepairCount(
                            status=status,
                            nature=nature,
                            count=entry.count,
                            examples=tuple(
                                self._example(
                                    status, nature, key, values, records, order
                                )
                                for values, (records, key, order) in sorted(
                                    entry.kept.items(), key=lambda item: item[1][:2]
                                )
                            ),
                        )
                        for status in REPAIR_STATUSES
                        for nature in NATURES
                        if (entry := self._found[at].get((status, nature))) is not None
                    ),
                    still_different_emptied=self._still_emptied[at],
                )
                for at in self._rules.compared
            ),
        )
