# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What became of the differences of a starting file: each value of a row that the
reference, the starting file and a compared file all hold is read on its three values."""

from __future__ import annotations

from tabalyst.compare.natures import NATURES, Nature, nature_of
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
)

_Values = tuple[str, str, str]
_Records = tuple[int, int, int]


def status_of(reference: str, start: str, compared: str) -> RepairStatus | None:
    """What became of a value, ``None`` when the three files agree on it."""
    if start == reference:
        return None if compared == reference else "new"
    if compared == reference:
        return "repaired"
    return "untouched" if compared == start else "still_different"


class _FirstValues:
    """The count of a status and nature in a column, with the distinct values that come
    first in the reference, whatever the order of the calls."""

    __slots__ = ("count", "kept")

    def __init__(self) -> None:
        self.count = 0
        self.kept: dict[_Values, tuple[_Records, str]] = {}

    def add(self, records: _Records, key: str, values: _Values) -> None:
        self.count += 1
        kept = self.kept
        known = kept.get(values)
        if known is not None:
            if known[0] <= records:
                return
        elif len(kept) == MAX_COLUMN_EXAMPLES:
            last = max(kept, key=kept.__getitem__)
            if kept[last][0] <= records:
                return
            del kept[last]
        kept[values] = (records, key)


class RepairTally:
    """The counts and the examples of the repairs of one compared file, fed one row at a
    time in any order. Record numbers are given from 0 and kept from 1."""

    def __init__(self, columns: tuple[str, ...], key_index: int) -> None:
        self._columns = columns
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
            self._restored_differences += sum(map(str.__ne__, old, new))
            return
        self._in_all += 1
        if old == new and start.row == old:
            return
        records = (reference_at, start.record, compared_at)
        for index, values in enumerate(zip(old, start.row, new, strict=True)):
            status = status_of(*values)
            if status is None:
                continue
            nature = nature_of(values[0], values[2 if status == "new" else 1])
            found = self._found[index]
            entry = found.get((status, nature))
            if entry is None:
                entry = found[status, nature] = _FirstValues()
            entry.add(records, old[self._key_index], values)

    def keep_added(self) -> None:
        """A row without a match in the reference that the starting file also has."""
        self._added_kept += 1

    def _example(
        self,
        status: RepairStatus,
        nature: Nature,
        key: str,
        values: _Values,
        records: _Records,
    ) -> RepairExample:
        reference, start, compared = values
        compared_nature: Nature | None = nature
        if status == "repaired":
            compared_nature = None
        elif status == "still_different":
            compared_nature = nature_of(reference, compared)
        return RepairExample(
            reference_record=records[0] + 1,
            start_record=records[1] + 1,
            compared_record=records[2] + 1,
            key=key,
            reference=reference,
            start=start,
            compared=compared,
            start_nature=None if status == "new" else nature,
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
            columns=tuple(
                ColumnRepairs(
                    column=name,
                    counts=tuple(
                        RepairCount(
                            status=status,
                            nature=nature,
                            count=entry.count,
                            examples=tuple(
                                self._example(status, nature, key, values, records)
                                for values, (records, key) in sorted(
                                    entry.kept.items(), key=lambda item: item[1]
                                )
                            ),
                        )
                        for status in REPAIR_STATUSES
                        for nature in NATURES
                        if (entry := found.get((status, nature))) is not None
                    ),
                )
                for name, found in zip(self._columns, self._found, strict=True)
            ),
        )
