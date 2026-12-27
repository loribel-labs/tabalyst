# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ``stream`` method: both files read at once, row by row, in bounded memory.

Only a window of reference rows is held ahead of the compared row. The method
expects the compared file to be the reference with rows deleted and values modified,
in the same order; a block of deletions longer than the window is not recognized.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Iterator
from contextlib import closing
from itertools import chain, islice
from pathlib import Path

from tabalyst.compare.budget import (
    WINDOW_SAMPLE_ROWS,
    MethodPlan,
    changes_budget,
    row_cost,
    window_for,
)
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
from tabalyst.compare.rules import Rules
from tabalyst.compare.transformations import ChangeCounter
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records

NEIGHBOURHOOD = 20
"""Reference rows searched first for the original of a modified row.

A modified row nearly always follows its original closely; searching the whole
window for every modified row would cost a window of comparisons. A wider span is
searched only when this neighbourhood finds nothing.
"""

SEARCH_SPAN = 10_000
"""Most reference rows compared one by one with a row that has no anchor.

The window sized from the budget can hold millions of rows. Finding an identical
row costs a lookup whatever the window, but scoring the similarity of every row of
it for each row that matches nothing would make a file of rewritten rows quadratic.
"""

PROGRESS_ROWS = 100_000
"""Compared rows between two calls of the progress callback."""


class _Window:
    """The reference rows read ahead, with the position of each distinct content: the
    values of a row that count, which are what a compared row is matched on."""

    def __init__(self, source: Iterator[Row], size: int, rules: Rules) -> None:
        self._content = rules.content
        self._source = source
        self.size = size
        self.rows: deque[Row] = deque()
        self._contents: deque[Row] = deque()
        # The absolute position of the first copy of each content held: finding a row
        # further on costs a dictionary lookup, not a scan of the window. The later
        # copies of a repeated row wait in ``_repeats``; a queue for every row would
        # cost several hundred bytes each.
        self._first: dict[Row, int] = {}
        self._repeats: dict[Row, deque[int]] = {}
        self.start = 0
        self.end = 0
        self._exhausted = False

    def fill(self) -> None:
        while not self._exhausted and len(self.rows) < self.size:
            row = next(self._source, None)
            if row is None:
                self._exhausted = True
                return
            content = self._content(row)
            self.rows.append(row)
            self._contents.append(content)
            if content in self._first:
                self._repeats.setdefault(content, deque()).append(self.end)
            else:
                self._first[content] = self.end
            self.end += 1

    def pop(self) -> tuple[int, Row]:
        """The first row held and its position in the reference file, from 0."""
        row, content = self.rows.popleft(), self._contents.popleft()
        repeats = self._repeats.get(content)
        if repeats is None:
            del self._first[content]
        else:
            self._first[content] = repeats.popleft()
            if not repeats:
                del self._repeats[content]
        at = self.start
        self.start += 1
        return at, row

    def offset(self, content: Row) -> int | None:
        """Where the first row of this content is in the window, or ``None``."""
        first = self._first.get(content)
        return None if first is None else first - self.start

    def _most_similar(self, candidates: Iterable[Row], content: Row) -> int:
        found, best = -1, MIN_SIMILARITY
        for at, candidate in enumerate(candidates):
            share = similarity(candidate, content)
            # On a tie, the nearest row in the order wins.
            if share > best or (found < 0 and share == best):
                found, best = at, share
        return found

    def original(self, content: Row, following: Row | None) -> int:
        """The offset in the window of the original of a modified row, or -1, from its
        content and the one of the next compared row."""
        anchor = None if following is None else self.offset(following)
        if anchor is not None:
            # The next row is intact further on: the original can only be before
            # it. Without this bound, a deleted row that happens to look like the
            # modified one could be chosen.
            return self._most_similar(islice(self._contents, anchor), content)
        found = self._most_similar(islice(self._contents, NEIGHBOURHOOD), content)
        if found < 0 and len(self.rows) > NEIGHBOURHOOD:
            found = self._most_similar(islice(self._contents, SEARCH_SPAN), content)
        return found


def compare_as_stream(
    reference: Path,
    compared: Path,
    *,
    config: CsvConfig,
    max_examples: int,
    plan: MethodPlan,
    rules: Rules,
    window: int | None = None,
    temp_dir: Path | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> CompareResult:
    """Compare two files of the same order, reading them at once row by row.

    ``window`` is the number of reference rows held ahead; by default it is sized
    from the budget of ``plan`` and the memory the first reference rows take. The count
    of the repeated changes may move to a temporary database under ``temp_dir``. Raises
    ``StructureMismatchError`` when the headers differ, ``TemporaryStorageError`` when
    the temporary storage fails; the reading errors are ``CsvRecordError``. ``rules`` are
    made for the header of the reference.
    """
    with (
        closing(
            ChangeCounter(
                changes_budget(plan.memory_budget_bytes), temp_dir, rules.date_order
            )
        ) as changes,
        open_records(reference, config, hash_content=True) as old_records,
        open_records(compared, config, hash_content=True) as new_records,
    ):
        check_structure(old_records.header, new_records.header)
        old_rows = (tuple(row) for row in old_records)
        sample = list(islice(old_rows, WINDOW_SAMPLE_ROWS))
        size = window or window_for(plan.memory_budget_bytes, row_cost(sample, rules))
        ahead = _Window(chain(sample, old_rows), size, rules)
        tally = Tally(rules, None, max_examples, changes)

        new_rows = (tuple(row) for row in new_records)
        b = 0
        row = next(new_rows, None)
        content = None if row is None else rules.content(row)
        while row is not None and content is not None:
            following = next(new_rows, None)
            next_content = None if following is None else rules.content(following)
            ahead.fill()
            at = ahead.offset(content)
            if at is None:
                at = ahead.original(content, next_content)
            if at < 0:
                tally.add(b, row)
            else:
                for _ in range(at):
                    tally.delete(*ahead.pop())
                a, old = ahead.pop()
                tally.pair(a, b, old, row)
            b += 1
            if on_progress is not None and b % PROGRESS_ROWS == 0:
                on_progress(b)
            row, content = following, next_content
        while True:
            ahead.fill()
            if not ahead.rows:
                break
            while ahead.rows:
                tally.delete(*ahead.pop())

        # The digest reads what remains of each file, so the bytes read are then the
        # whole file.
        old_digest, new_digest = (
            old_records.content_digest(),
            new_records.content_digest(),
        )
        reference_file = SourceFile(
            path=reference,
            rows=ahead.end,
            size_bytes=old_records.bytes_read,
            sha256=old_digest,
            encoding=old_records.encoding,
        )
        compared_file = SourceFile(
            path=compared,
            rows=b,
            size_bytes=new_records.bytes_read,
            sha256=new_digest,
            encoding=new_records.encoding,
        )

        return tally.result(
            reference=reference_file,
            compared=compared_file,
            delimiter=config.delimiter,
            key=None,
            # Under stream, a row added may be a block of deletions longer than the
            # window, which also turns the rows after it into deletions and additions.
            alignment="approximate" if tally.added else "exact",
            reading=Reading(
                method="stream",
                memory_budget_bytes=plan.memory_budget_bytes,
                memory_estimate_bytes=plan.memory_estimate_bytes,
                window=size,
            ),
        )
