# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The JSON document ``tabalyst.compare`` of a comparison, its schema and its text.

The document names the files without their folder and keeps at most
``settings.max_examples`` rows of each kind of difference. It holds every figure and
reading of the comparison: its page computes nothing.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from tabalyst import __version__
from tabalyst.compare.budget import MIB
from tabalyst.compare.dateorders import (
    MAX_ORDER_VALUES,
    MIN_PROOF_ROWS,
    DateOrderOutcome,
    DateOrderProblem,
    Proofs,
)
from tabalyst.compare.gaps import GapKind, Gaps, interval_bounds
from tabalyst.compare.keychanges import KeyChanges
from tabalyst.compare.natures import NATURES, DateOrder, Nature
from tabalyst.compare.result import (
    MAX_COLUMN_EXAMPLES,
    MIN_SIMILARITY,
    ColumnDifferences,
    ColumnRepairs,
    CompareResult,
    DateReadings,
    GroupDates,
    KeyFacts,
    RepairResult,
    RepairStatus,
    RepeatedRow,
    RowExample,
    SourceFile,
)
from tabalyst.compare.rules import DateOrderBy, Tolerances, decimal_text
from tabalyst.compare.transformations import MAX_TRANSFORMATIONS
from tabalyst.models import ReportGenerator

FORMAT: Final = "tabalyst.compare"
FORMAT_VERSION: Final = "0.2.0"
FORMAT_REVISION: Final = 6
SCHEMA_FILE: Final = "tabalyst.compare.schema.json"

Count = Annotated[int, Field(ge=0)]
Record = Annotated[int, Field(ge=1)]
Share = Annotated[float, Field(ge=0, le=1)] | None
"""A part of a whole, from 0 to 1; ``null`` when the whole is 0."""
DecimalText = Annotated[str, StringConstraints(min_length=1)]
"""An exact decimal number written as text, from 0, with a decimal point: ``"0.01"``."""
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]

_PLAIN_WORD: Final = re.compile(r"[\w./:+=@%-]+")
_ACTIVE_IN_QUOTES: Final = re.compile(r'["$`!\\]')


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RepeatedValue(_Model):
    """A value of a row that repeats a key, where it differs from the first row."""

    column: str
    first: str
    repeated: str


class RepeatedEntry(_Model):
    """A row whose key the row ``first_record`` of the same file already has, and the
    values that differ between them, none for an exact copy."""

    record: Record
    first_record: Record
    key: str
    differences: list[RepeatedValue]


class RepeatedExamples(_Model):
    """The first rows of each kind, in file order, at most ``max_examples`` of each."""

    exact_copies: list[RepeatedEntry]
    conflicts: list[RepeatedEntry]


class Keys(_Model):
    """The values of the key column in one file.

    Only the first row of each key is compared. ``repeated_keys`` keys have
    ``repeated_rows`` later rows: ``exact_copies`` of the first one, or ``conflicts``.
    ``empty_rows`` counts the rows without a key, which share the empty one.
    """

    distinct: Count
    repeated_keys: Count
    repeated_rows: Count
    exact_copies: Count
    conflicts: Count
    empty_rows: Count
    examples: RepeatedExamples


class FileFacts(_Model):
    """A file: its name, size, digest, the encoding it was read with, its data rows
    (the header excluded) and its keys, ``null`` when rows are matched by order."""

    name: str
    size_bytes: Count
    sha256: Sha256
    encoding: str
    rows: Count
    keys: Keys | None


class ColumnTolerance(_Model):
    """The tolerance given for one column."""

    column: str
    tolerance: DecimalText


class ToleranceSettings(_Model):
    """The largest gap accepted between two numbers, bound included: ``every`` for all
    the columns, ``null`` without one, then ``columns`` for those with their own."""

    every: DecimalText | None
    columns: list[ColumnTolerance]


class ValueDateOrder(_Model):
    """The order of the dates of the rows that have ``value``."""

    value: str
    date_order: DateOrder


class DateOrderBySettings(_Model):
    """The ``column`` whose value in the reference row gives the order of the dates of a
    row, in every file, and the ``orders`` given for its values, as exact texts."""

    column: str
    orders: Annotated[list[ValueDateOrder], Field(min_length=1)]


class Settings(_Model):
    """What was asked for, the same for every compared file.

    ``key`` is ``null`` when rows are matched by order. ``max_examples`` bounds the
    rows of each kind of difference, ``max_column_examples`` the changes of each nature
    of a column and ``max_transformations`` the repeated changes listed for a column.
    ``min_similarity`` plays a part only when rows are matched by order.
    ``date_order`` is how the dates that read in two ways were read, ``null`` when they
    were left ambiguous. With ``date_order_by``, ``null`` when it was not asked for, the
    order depends on the row and ``date_order`` is only for the rows whose value is not
    listed. Both hold what was found when the orders were searched for: see
    ``date_order_search`` of the document. The ``ignored_columns``, in the order of the
    files, are not compared.
    """

    matching: Literal["order", "key"]
    key: str | None
    min_similarity: Annotated[float, Field(gt=0, le=1)]
    delimiter: str
    memory_budget_mb: Annotated[int, Field(ge=1)]
    max_examples: Count
    max_column_examples: Count
    max_transformations: Count
    date_order: DateOrder | None
    date_order_by: DateOrderBySettings | None
    ignored_columns: list[str]
    tolerances: ToleranceSettings


class ReadingFacts(_Model):
    """How the reference and a compared file were read.

    ``method`` is ``memory`` when both files were read whole, ``stream`` when they
    were read row by row. By order, ``stream`` holds ``window`` reference rows ahead;
    by key, it indexes the reference rows by key, and ``key_index`` says where the
    index was held: ``memory``, or ``disk`` when it passed the memory budget and moved
    to a temporary database. ``window`` is ``null`` except under ``stream`` by order,
    ``key_index`` except under ``stream`` by key. ``memory_estimate_bytes`` is what
    ``memory`` was estimated to need. ``alignment`` is ``approximate`` when a count may
    be off: under ``memory`` a large gap aligned greedily, under ``stream`` rows
    added, which may be a block of deletions longer than the window.
    """

    method: Literal["memory", "stream"]
    memory_estimate_bytes: Count
    window: Annotated[int, Field(ge=1)] | None
    key_index: Literal["memory", "disk"] | None
    alignment: Literal["exact", "approximate"]


class Rows(_Model):
    """The rows of each file and what became of them.

    ``reference = deleted + matched + reference_repeated``,
    ``compared = added + matched + compared_repeated`` and
    ``matched = unchanged + modified``. The repeated rows are those whose key came
    earlier in their file. ``unchanged_tolerated`` counts, among the unchanged rows, those
    where a value differs within its tolerance. The shares are of the reference rows for
    ``deleted``, of the compared rows for ``added``, of the matched rows for the others.
    """

    reference: Count
    compared: Count
    deleted: Count
    matched: Count
    unchanged: Count
    unchanged_tolerated: Count
    modified: Count
    added: Count
    reference_repeated: Count
    compared_repeated: Count
    deleted_share: Share
    unchanged_share: Share
    unchanged_tolerated_share: Share
    modified_share: Share
    added_share: Share


class Values(_Model):
    """The values of the reference file, ignored columns included, those checked one by
    one (every other column of the matched rows) and, among these, those that differ and
    those ``tolerated``: different texts whose gap is within the tolerance of their
    column, never counted as different. Both shares are of the checked values."""

    reference: Count
    compared: Count
    different: Count
    different_share: Share
    tolerated: Count
    tolerated_share: Share


class NatureFacts(_Model):
    """The differences of one nature, their share of all the differences and the
    number of columns that have some."""

    nature: Nature
    count: Record
    share: Share
    columns: Record


class ColumnExample(_Model):
    """A change of a column and the first reference row where it is found."""

    reference_record: Record
    compared_record: Record
    key: str | None
    before: str
    after: str


class ColumnNature(_Model):
    """The differences of one nature in a column, their share of the differences of
    the column, and the first distinct changes."""

    nature: Nature
    count: Record
    share: Share
    examples: list[ColumnExample]


class TransformationFacts(_Model):
    """A change found ``count`` times in a column: the same value before, the same
    after. ``share`` is of the differences of the column."""

    before: str
    after: str
    nature: Nature
    count: Annotated[int, Field(ge=2)]
    share: Share


class ColumnTransformations(_Model):
    """The repeated changes of a column.

    Of its ``distinct`` changes, ``repeated`` are found at least twice and cover
    ``covered`` differences; the most frequent are ``listed``.
    """

    distinct: Count
    repeated: Count
    covered: Count
    listed: list[TransformationFacts]


SignedDecimalText = Annotated[
    str, StringConstraints(pattern=r"^-?[0-9.]+(E[+-]?[0-9]+)?$")
]
"""An exact decimal number written as text, with a minus sign when it is negative."""
DurationText = Annotated[
    str,
    StringConstraints(
        pattern=r"^-?P([0-9]+D)?(T([0-9]+H)?([0-9]+M)?([0-9]+(\.[0-9]+)?S)?)?$"
    ),
]
"""An exact ISO 8601 duration whose largest unit is the day: ``"P1D"``, ``"-PT1H"``."""


class _GapFacts(_Model):
    """How far the values of a column moved from the reference, over the differences of the
    nature ``other_number`` or ``other_date``.

    A gap is the compared value less the one of the reference: ``increases`` are larger
    numbers or later dates, and ``measured = increases + decreases``. The ``ambiguous``
    differences, those of the ambiguous nature included, read in two ways: they have no gap.
    The shares are of ``measured``.

    Of the ``distinct`` gaps, ``repeated`` are found at least twice and cover ``covered``
    differences; the most frequent are ``listed``, at most ``settings.max_transformations``.
    ``intervals`` go from the first with a gap to the last, those without one in between
    included. Their bounds are the same for every column and file.
    """

    measured: Count
    increases: Count
    increases_share: Share
    decreases: Count
    decreases_share: Share
    ambiguous: Count
    distinct: Count
    repeated: Count
    covered: Count


class NumberGap(_Model):
    """An exact gap between two numbers, found ``count`` times."""

    gap: SignedDecimalText
    count: Annotated[int, Field(ge=2)]
    share: Share


class NumberInterval(_Model):
    """The gaps between two bounds. The bound the nearest to 0 is in the interval, the
    other one is not; ``null`` is no bound."""

    lower: SignedDecimalText | None
    upper: SignedDecimalText | None
    count: Count
    share: Share


class NumberGaps(_GapFacts):
    """The gaps between the numbers of a column. ``smallest`` is the one the nearest to 0
    and ``largest`` the farthest, with their sign, ``null`` when none is measured."""

    smallest: SignedDecimalText | None
    largest: SignedDecimalText | None
    listed: list[NumberGap]
    intervals: list[NumberInterval]


class DateGap(_Model):
    """An exact time between two dates, found ``count`` times."""

    gap: DurationText
    count: Annotated[int, Field(ge=2)]
    share: Share


class DateInterval(_Model):
    """The gaps between two bounds in days, as in ``NumberInterval``."""

    lower_days: int | None
    upper_days: int | None
    count: Count
    share: Share


class DateGaps(_GapFacts):
    """The gaps between the dates of a column. ``not_measured`` counts the differences
    between two times without a date, or with an offset from UTC on one side only."""

    not_measured: Count
    smallest: DurationText | None
    largest: DurationText | None
    listed: list[DateGap]
    intervals: list[DateInterval]


class ColumnGaps(_Model):
    """The gaps of a column by kind, ``null`` without a difference between two numbers, or
    between two dates."""

    numbers: NumberGaps | None
    dates: DateGaps | None


class ColumnFacts(_Model):
    """The values of a column that differ between matched rows.

    ``matched_share`` is their share of the matched rows, ``difference_share`` of the
    differences of all the columns. ``main_nature`` is the most frequent nature,
    ``null`` without a difference; ``natures`` go from the most frequent to the least.
    ``tolerance`` is the one of the column, ``null`` without one. The ``tolerated`` values
    differ within it and are not among the ``different`` ones; ``largest_tolerated_gap``
    is ``null`` when there is none.
    """

    column: str
    different: Count
    matched_share: Share
    difference_share: Share
    main_nature: Nature | None
    natures: list[ColumnNature]
    transformations: ColumnTransformations
    tolerance: DecimalText | None
    tolerated: Count
    tolerated_share: Share
    largest_tolerated_gap: DecimalText | None
    gaps: ColumnGaps


class ReferenceSlice(_Model):
    """Consecutive records of the reference with at least one deleted or modified row."""

    first_record: Record
    last_record: Record
    deleted: Count
    modified: Count


class ReferenceSlices(_Model):
    """The reference cut into ``slices`` slices of ``rows_per_slice`` rows, the last one
    possibly shorter; only the slices with a change are ``listed``, in file order."""

    rows_per_slice: Record
    slices: Count
    listed: list[ReferenceSlice]


class ComparedSlice(_Model):
    """Consecutive records of the compared file with at least one added row."""

    first_record: Record
    last_record: Record
    added: Count


class ComparedSlices(_Model):
    """The compared file cut as the reference is in ``ReferenceSlices``."""

    rows_per_slice: Record
    slices: Count
    listed: list[ComparedSlice]


class PositionFacts(_Model):
    """Where the changed rows are, in at most 200 slices of each file: the deleted and
    the modified rows in the reference, the added rows in the compared file. The rows
    left out because their key is repeated are not in it."""

    reference: ReferenceSlices
    compared: ComparedSlices


class RowsByChanges(_Model):
    """The modified rows with exactly ``different`` different values, and their share
    of the modified rows."""

    different: Record
    rows: Record
    share: Share


class RowEntry(_Model):
    """A deleted or added row: its data record number in its file, its values, and
    whether the starting file has its key, ``null`` without a starting file."""

    record: Record
    values: list[str]
    in_start: bool | None


class ChangeEntry(_Model):
    """A value that differs, before (reference) and after (compared), and the nature
    of the change. ``start`` is the value of the starting file and ``status`` what became
    of it, both ``null`` when no starting file has the row."""

    column: str
    before: str
    after: str
    nature: Nature
    start: str | None
    status: RepairStatus | None


class ModifiedEntry(_Model):
    """A modified row: its record number in each file, its key value when rows are
    matched by key, and the values that differ."""

    reference_record: Record
    compared_record: Record
    key: str | None
    changes: list[ChangeEntry]


class RowExamples(_Model):
    """The first deleted or added rows, in file order; ``total`` counts them all."""

    total: Count
    rows: list[RowEntry]


class ModifiedExamples(_Model):
    """Modified rows, in the order of the reference; ``total`` counts them all. When
    they are not all here, each nature gives its first row in turn, then its second."""

    total: Count
    rows: list[ModifiedEntry]


class Examples(_Model):
    """Examples of each kind of difference."""

    deleted: RowExamples
    modified: ModifiedExamples
    added: RowExamples


NoticeCode = Literal[
    "reference_keys_repeated",
    "compared_keys_repeated",
    "reference_keys_empty",
    "compared_keys_empty",
    "alignment_approximate",
    "rows_added",
    "dates_ambiguous",
    "keys_probably_changed",
]


class Notice(_Model):
    """Something to know before reading the counts: a stable code and the number of
    rows concerned, ``null`` when it is not known or when the notice is about ``values``.
    ``dates_ambiguous`` counts the different values of the nature ``ambiguous_date``,
    ``keys_probably_changed`` the pairs of ``probable_key_changes``."""

    code: NoticeCode
    rows: Count | None
    values: Count | None


class RepairRows(_Model):
    """The rows of the three files, by key; the later rows of a repeated key are apart.

    A row of the reference is in one of four cases: ``in_all`` three files, ``lost``
    (the starting file has it, the compared file does not), ``restored`` (the reverse) or
    ``still_missing`` from both. So ``matched_at_start = in_all + lost`` and
    ``missing_at_start = restored + still_missing``. A row the reference lacks is
    ``added_kept`` (in both files), ``added_removed`` (in the starting file only) or
    ``added_new`` (in the compared file only), and ``added_at_start = added_kept +
    added_removed``. ``lost_share`` is of the rows matched at the start, ``restored_share``
    of those missing at the start, ``added_removed_share`` of those added at the start.

    A duplicate is a row that repeats a key more often than the reference does:
    ``duplicates_at_start = duplicates_removed + duplicates_kept``, and the compared file
    has ``duplicates_kept + duplicates_new``. ``duplicates_removed_share`` is of
    ``duplicates_at_start``. They are counted by key: a duplicate is removed too when the
    compared file lost every row of its key.
    """

    in_all: Count
    matched_at_start: Count
    lost: Count
    missing_at_start: Count
    restored: Count
    still_missing: Count
    added_at_start: Count
    added_kept: Count
    added_removed: Count
    added_new: Count
    start_repeated: Count
    compared_repeated: Count
    lost_share: Share
    restored_share: Share
    added_removed_share: Share
    duplicates_at_start: Count
    duplicates_removed: Count
    duplicates_kept: Count
    duplicates_new: Count
    duplicates_removed_share: Share


class ChangesSinceStart(_Model):
    """The values that the compared file made different, or emptied, since the start.

    ``new`` values were right at the start, those of the reference or within their
    tolerance, and no longer are, dates in
    another format apart: these are ``reformatted``, the same date written in another way.
    Both shares are of the values that were right at the start.
    ``emptied`` values held a text at the start and are empty now, while the reference has
    one: ``emptied = new_emptied + still_different_emptied``, the first a part of ``new``,
    the second of ``still_different``.
    """

    new: Count
    new_share: Share
    reformatted: Count
    reformatted_share: Share
    emptied: Count
    new_emptied: Count
    still_different_emptied: Count


class RepairCounts(_Model):
    """What became of the values that differ at the start, in the rows that the three
    files have: ``different_at_start = repaired + repaired_within_tolerance + untouched +
    still_different``. The shares are of ``different_at_start``.

    A value is ``repaired`` when it is exactly the one of the reference,
    ``repaired_within_tolerance`` when it is only within the tolerance of its column,
    ``untouched`` when it is still the one of the starting file, ``still_different`` when
    it is none of these. A value within the tolerance at the start does not differ then.
    """

    different_at_start: Count
    repaired: Count
    repaired_within_tolerance: Count
    untouched: Count
    still_different: Count
    repaired_share: Share
    repaired_within_tolerance_share: Share
    untouched_share: Share
    still_different_share: Share


class RepairValues(ChangesSinceStart, RepairCounts):
    """The values of the rows that the three files have.

    ``checked = different_at_start + correct_at_start`` and ``different_now = untouched +
    still_different + new + reformatted``. The rows that one file lacks
    have no status: with ``different_in_restored_rows``, ``different_now`` gives the
    differences of the compared file, and with ``different_in_lost_rows``,
    ``different_at_start`` gives those of the starting file.
    """

    checked: Count
    correct_at_start: Count
    different_now: Count
    different_in_restored_rows: Count
    different_in_lost_rows: Count


class NatureRepairs(RepairCounts):
    """The same counts for one nature of the differences at the start."""

    nature: Nature


class NewNature(_Model):
    """The new differences of one nature and their share of all the new ones. The
    reformatted dates are not among them."""

    nature: Nature
    count: Record
    share: Share


class RepairEntry(_Model):
    """A value, its record and its text in each of the three files.

    ``start_nature`` is the nature of its difference in the starting file, ``null`` for a
    new one; ``compared_nature`` in the compared file, ``null`` for a repaired one, exactly
    or within the tolerance.
    """

    status: RepairStatus
    start_nature: Nature | None
    compared_nature: Nature | None
    reference_record: Record
    start_record: Record
    compared_record: Record
    key: str
    reference: str
    start: str
    compared: str


class ColumnRepairFacts(ChangesSinceStart, RepairCounts):
    """The same counts for one column, the natures found in it, and the first distinct
    values of each status and nature."""

    column: str
    natures: list[NatureRepairs]
    new_natures: list[NewNature]
    examples: list[RepairEntry]


class RepairFacts(_Model):
    """What the compared file made of the differences of the starting file.

    Rows and values are counted apart: a missing row is never counted as altered values.
    ``natures`` holds every nature of the starting file, the same for each compared file,
    and ``columns`` every column that is not ignored.
    """

    rows: RepairRows
    values: RepairValues
    natures: list[NatureRepairs]
    new_natures: list[NewNature]
    columns: list[ColumnRepairFacts]


class KeyChangeNature(_Model):
    """The probable changes of a key that have one nature."""

    nature: Nature
    count: Record
    share: Share


class KeyChangeEntry(_Model):
    """A deleted row and the added row that is probably the same one: their records, their
    keys, and the clues that say so."""

    reference_record: Record
    compared_record: Record
    before: str
    after: str
    nature: Nature
    same_content: bool
    rewritten_key: bool


class ProbableKeyChanges(_Model):
    """The deleted rows found again among the added rows, under another key.

    It changes no other count: these rows are still deleted and added. Two clues are
    counted apart, ``pairs = same_content + rewritten_key - both``: every other compared
    value is the same, or within the tolerance of its column, at least two of them not
    being empty (``same_content``); the key differs only by its spaces, its letter case or
    the zeros at its start (``rewritten_key``).

    A pair is given only when no other row fits either of the two and when the clues agree.
    ``undecided_deleted`` and ``undecided_added`` count the rows that have a clue and are in
    no pair. The rows left out because their key is repeated are not searched.
    ``deleted_share`` and ``added_share`` are the pairs over the deleted and the added
    rows. ``examples`` holds at most ``max_examples`` pairs in the order of the reference,
    chosen so that every nature has some.
    """

    pairs: Count
    deleted_share: Share
    added_share: Share
    same_content: Count
    rewritten_key: Count
    both: Count
    undecided_deleted: Count
    undecided_added: Count
    natures: list[KeyChangeNature]
    examples: list[KeyChangeEntry]


class ComparedFile(_Model):
    """A compared file and what differs from the reference.

    ``label`` names the file in the pages, unlike any other one: the one asked for, or
    the name of the file, followed by its position when several files have this name.
    ``natures`` go from the most frequent to the least; ``columns`` holds every column
    that is not ignored, in the order of the files. ``modified_rows_by_changes`` goes from the fewest
    different values in a row to the most. ``probable_key_changes`` is ``null`` when rows are
    matched by order. ``repair`` is ``null`` without a starting file.
    """

    label: Annotated[str, Field(min_length=1)]
    file: FileFacts
    reading: ReadingFacts
    notices: list[Notice]
    rows: Rows
    values: Values
    natures: list[NatureFacts]
    columns: list[ColumnFacts]
    positions: PositionFacts
    modified_rows_by_changes: list[RowsByChanges]
    examples: Examples
    probable_key_changes: ProbableKeyChanges | None
    repair: RepairFacts | None


class NatureAcross(_Model):
    """A nature found in ``files`` compared files, ``count`` times in all of them."""

    nature: Nature
    files: Record
    count: Record


class ColumnAcross(_Model):
    """A column with a difference in ``files`` compared files, ``different`` differences
    in all of them."""

    column: str
    files: Count
    different: Count


class AcrossFiles(_Model):
    """The compared files taken together. A difference found in two files counts twice.

    ``natures`` go from the most frequent to the least; ``columns`` holds every column
    that is not ignored, in the order of the files.
    """

    natures: list[NatureAcross]
    columns: list[ColumnAcross]


FileRole = Literal["reference", "start", "compared"]


class FileDates(_Model):
    """The dates of a column in one file that read only with the day first
    (``25/12/2026``), and only with the month first (``12/25/2026``). ``label`` names the
    file as the pages do. ``contradicting`` counts those that do not fit the order that the
    dates of their row are read with."""

    role: FileRole
    label: str
    day_first: Count
    month_first: Count
    contradicting: Count


class MixedDates(_Model):
    """A column whose dates are not all written in the same order of day and month, in one
    file or from one file to another. One ``settings.date_order`` cannot read them all
    right: a date with two readings, such as ``03/04/2026``, may be taken for another. With
    ``settings.date_order_by``, only the columns with a ``contradicting`` date are listed:
    the rule explains the others.

    Only the dates that differ from the reference, or that a file has made different, are
    counted: the others are not read. ``files`` holds those with such a date. The count of
    the reference is the one of the comparison that read the most of them.
    """

    column: str
    files: list[FileDates]


class GroupFileDates(_Model):
    """The dates of the rows of a group in one file, all columns together.

    Those that read in two ways are ``settled`` when the group has an order, ``ambiguous``
    otherwise. The others read ``day_first`` or ``month_first`` only; the ``contradicting``
    ones among them do not fit the order of the group, which is then probably wrong for
    some rows.
    """

    role: FileRole
    label: str
    settled: Count
    ambiguous: Count
    day_first: Count
    month_first: Count
    contradicting: Count


class DateOrderGroupFacts(_Model):
    """The reference rows with ``value`` in the column of ``settings.date_order_by``, and the
    order their dates are read with. ``value`` is ``null`` for the rows whose value is not
    listed: they have ``settings.date_order``.

    ``rows`` counts the reference rows, without those that repeat a key: 0 says that the
    value is not in the reference. ``files`` holds every file, and counts the same dates
    as ``mixed_dates``: those that differ between a file and the reference.
    """

    value: str | None
    date_order: DateOrder | None
    rows: Count
    files: list[GroupFileDates]


class FileProofs(_Model):
    """What the dates of one file prove, in the ``rows`` read: all of them, or those with
    one value.

    ``day_first_rows`` have a date that reads only with the day first (``25/12/2026``) and
    ``month_first_rows`` one that reads only with the month first: a row may have both.
    ``two_way_dates`` counts the dates, not the rows, that read in two ways. The dates of
    the ignored columns are left out.
    """

    role: Literal["reference", "start"]
    label: str
    rows: Count
    day_first_rows: Count
    month_first_rows: Count
    two_way_dates: Count


class ValueOrderProofs(_Model):
    """A value of the column in the reference, the order it proves, ``null`` when it proves
    none, and its proofs in each file read."""

    value: str
    date_order: DateOrder | None
    files: list[FileProofs]


class DateOrderSearchFacts(_Model):
    """What the search for the order of the dates found (``--date-order auto``), from every
    date of the reference and of the starting file: the compared files prove nothing.

    ``outcome`` is ``by_column`` when the value of ``column`` gives the order of a row,
    ``one_order`` when ``date_order`` is the one of every row, and ``not_found``, with its
    ``problem``, when the dates stay ambiguous. An order needs ``min_rows`` rows of one file
    with a date that reads in this order only, and no contrary date: none in the whole
    column, or none for the value when ``asked_column`` names the column to use.

    ``values`` holds the values of ``column``, at most ``max_values``. ``other_columns``
    explain the orders too, without a contrary date, but settle fewer dates or have more
    values. ``options`` are those that give the same orders without a search, one argument
    by entry, and ``options_text`` the same on one line, ``null`` when none was found.
    """

    outcome: DateOrderOutcome
    problem: DateOrderProblem | None
    asked_column: str | None
    column: str | None
    date_order: DateOrder | None
    min_rows: Count
    max_values: Count
    files: Annotated[list[FileProofs], Field(min_length=1, max_length=2)]
    values: list[ValueOrderProofs]
    other_columns: list[str]
    options: list[str]
    options_text: str | None


class CompareDocument(_Model):
    """The report of a comparison between a reference CSV file and compared ones.

    ``compared`` keeps the order the files were given in: it is not a ranking. Each file
    is compared with the reference alone, never with another compared file. ``start`` is
    the starting file, compared with the reference in the same way; ``null`` without one.
    ``columns`` holds every column of the files, those of
    ``settings.ignored_columns`` included: the facts about columns leave these out.
    ``mixed_dates`` holds the columns whose dates are written in both orders.
    ``date_order_groups`` follows the values of ``settings.date_order_by``, then the other
    rows when there are any; it is empty without this setting. ``date_order_search`` is
    ``null`` unless the orders were searched for.
    """

    format: Literal["tabalyst.compare"] = FORMAT
    format_version: Literal["0.2.0"] = FORMAT_VERSION
    format_revision: Literal[6] = FORMAT_REVISION
    generator: ReportGenerator
    settings: Settings
    columns: list[str]
    reference: FileFacts
    start: ComparedFile | None
    compared: Annotated[list[ComparedFile], Field(min_length=1)]
    across_files: AcrossFiles
    mixed_dates: list[MixedDates]
    date_order_groups: list[DateOrderGroupFacts]
    date_order_search: DateOrderSearchFacts | None


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _repeated(rows: tuple[RepeatedRow, ...]) -> list[RepeatedEntry]:
    return [
        RepeatedEntry(
            record=row.record,
            first_record=row.first_record,
            key=row.key,
            differences=[
                RepeatedValue(
                    column=entry.column, first=entry.first, repeated=entry.repeated
                )
                for entry in row.differences
            ],
        )
        for row in rows
    ]


def _file(source: SourceFile, keys: KeyFacts | None) -> FileFacts:
    return FileFacts(
        name=source.name,
        size_bytes=source.size_bytes,
        sha256=source.sha256,
        encoding=source.encoding,
        rows=source.rows,
        keys=None
        if keys is None
        else Keys(
            distinct=keys.distinct,
            repeated_keys=keys.repeated_keys,
            repeated_rows=keys.repeated_rows,
            exact_copies=keys.exact_copies,
            conflicts=keys.conflicts,
            empty_rows=keys.empty_rows,
            examples=RepeatedExamples(
                exact_copies=_repeated(keys.copy_examples),
                conflicts=_repeated(keys.conflict_examples),
            ),
        ),
    )


def _notices(result: CompareResult) -> list[Notice]:
    found: list[tuple[NoticeCode, int | None]] = []
    if result.reference_keys is not None and result.compared_keys is not None:
        old, new = result.reference_keys, result.compared_keys
        found += [
            ("reference_keys_repeated", old.repeated_rows),
            ("compared_keys_repeated", new.repeated_rows),
            ("reference_keys_empty", old.empty_rows),
            ("compared_keys_empty", new.empty_rows),
        ]
    if result.alignment == "approximate":
        found.append(("alignment_approximate", None))
    found.append(("rows_added", result.added_rows))
    if result.key_changes is not None:
        found.append(("keys_probably_changed", result.key_changes.pairs))
    notices = [
        Notice(code=code, rows=rows, values=None) for code, rows in found if rows != 0
    ]
    dates = sum(
        entry.count
        for column in result.column_differences
        for entry in column.natures
        if entry.nature == "ambiguous_date"
    )
    if dates:
        notices.append(Notice(code="dates_ambiguous", rows=None, values=dates))
    return notices


def _natures(columns: tuple[ColumnDifferences, ...], total: int) -> list[NatureFacts]:
    counts = dict.fromkeys(NATURES, 0)
    holders = dict.fromkeys(NATURES, 0)
    for column in columns:
        for entry in column.natures:
            counts[entry.nature] += entry.count
            holders[entry.nature] += 1
    present = [nature for nature in NATURES if counts[nature]]
    present.sort(key=lambda nature: -counts[nature])
    return [
        NatureFacts(
            nature=nature,
            count=counts[nature],
            share=_share(counts[nature], total),
            columns=holders[nature],
        )
        for nature in present
    ]


def _decimal(value: Decimal | None) -> str | None:
    return None if value is None else decimal_text(value)


def _tolerances(tolerances: Tolerances, columns: Sequence[str]) -> ToleranceSettings:
    own = tolerances.columns
    return ToleranceSettings(
        every=_decimal(tolerances.every),
        columns=[
            ColumnTolerance(column=name, tolerance=decimal_text(own[name]))
            for name in dict.fromkeys(columns)
            if name in own
        ],
    )


def _gap_facts(gaps: Gaps) -> dict[str, Any]:
    """The fields of ``_GapFacts`` and those written the same way for both kinds."""
    measured, repeated = gaps.measured, gaps.repeated
    return {
        "measured": measured,
        "increases": gaps.increases,
        "increases_share": _share(gaps.increases, measured),
        "decreases": gaps.decreases,
        "decreases_share": _share(gaps.decreases, measured),
        "ambiguous": gaps.ambiguous,
        "distinct": repeated.distinct,
        "repeated": repeated.repeated,
        "covered": repeated.covered,
        "smallest": gaps.smallest,
        "largest": gaps.largest,
        "listed": [
            {"gap": gap, "count": count, "share": _share(count, measured)}
            for gap, count in repeated.listed
        ],
    }


def _column_gaps(column: ColumnDifferences) -> ColumnGaps:
    numbers, dates = column.gaps.get("numbers"), column.gaps.get("dates")
    return ColumnGaps(
        numbers=None
        if numbers is None
        else NumberGaps(
            **_gap_facts(numbers),
            intervals=[
                NumberInterval(
                    lower=_decimal(entry.lower),
                    upper=_decimal(entry.upper),
                    count=entry.count,
                    share=_share(entry.count, numbers.measured),
                )
                for entry in numbers.intervals
            ],
        ),
        dates=None
        if dates is None
        else DateGaps(
            **_gap_facts(dates),
            not_measured=dates.not_measured,
            intervals=[
                DateInterval(
                    lower_days=None if entry.lower is None else int(entry.lower),
                    upper_days=None if entry.upper is None else int(entry.upper),
                    count=entry.count,
                    share=_share(entry.count, dates.measured),
                )
                for entry in dates.intervals
            ],
        ),
    )


def every_interval(kind: GapKind) -> list[NumberInterval | DateInterval]:
    """The intervals of the gaps of a kind, empty, from the largest decreases to the largest
    increases: the facts of a column hold those between its first and its last."""
    return [
        NumberInterval(
            lower=_decimal(lower), upper=_decimal(upper), count=0, share=None
        )
        if kind == "numbers"
        else DateInterval(
            lower_days=None if lower is None else int(lower),
            upper_days=None if upper is None else int(upper),
            count=0,
            share=None,
        )
        for lower, upper in interval_bounds(kind)
    ]


def _key_changes(changes: KeyChanges, deleted: int, added: int) -> ProbableKeyChanges:
    return ProbableKeyChanges(
        pairs=changes.pairs,
        deleted_share=_share(changes.pairs, deleted),
        added_share=_share(changes.pairs, added),
        same_content=changes.same_content,
        rewritten_key=changes.rewritten_key,
        both=changes.both,
        undecided_deleted=changes.undecided_deleted,
        undecided_added=changes.undecided_added,
        natures=[
            KeyChangeNature(
                nature=nature, count=count, share=_share(count, changes.pairs)
            )
            for nature, count in changes.natures
        ],
        examples=[
            KeyChangeEntry(
                reference_record=entry.reference_record,
                compared_record=entry.compared_record,
                before=entry.before,
                after=entry.after,
                nature=entry.nature,
                same_content=entry.same_content,
                rewritten_key=entry.rewritten_key,
            )
            for entry in changes.examples
        ],
    )


def _column(column: ColumnDifferences, matched: int, total: int) -> ColumnFacts:
    changes = column.transformations
    return ColumnFacts(
        column=column.column,
        different=column.different,
        matched_share=_share(column.different, matched),
        difference_share=_share(column.different, total),
        main_nature=column.natures[0].nature if column.natures else None,
        natures=[
            ColumnNature(
                nature=entry.nature,
                count=entry.count,
                share=_share(entry.count, column.different),
                examples=[
                    ColumnExample(
                        reference_record=example.reference_record,
                        compared_record=example.compared_record,
                        key=example.key,
                        before=example.before,
                        after=example.after,
                    )
                    for example in entry.examples
                ],
            )
            for entry in column.natures
        ],
        transformations=ColumnTransformations(
            distinct=changes.distinct,
            repeated=changes.repeated,
            covered=changes.covered,
            listed=[
                TransformationFacts(
                    before=change.before,
                    after=change.after,
                    nature=change.nature,
                    count=change.count,
                    share=_share(change.count, column.different),
                )
                for change in changes.listed
            ],
        ),
        tolerance=_decimal(column.tolerance),
        tolerated=column.tolerated,
        tolerated_share=_share(column.tolerated, matched),
        largest_tolerated_gap=_decimal(column.largest_tolerated_gap),
        gaps=_column_gaps(column),
    )


def _rows(total: int, rows: tuple[RowExample, ...]) -> RowExamples:
    return RowExamples(
        total=total,
        rows=[
            RowEntry(record=row.record, values=list(row.values), in_start=row.in_start)
            for row in rows
        ],
    )


def _positions(result: CompareResult) -> PositionFacts:
    deleted, modified = result.positions.deleted, result.positions.modified
    added = result.positions.added

    def records(at: int, width: int, rows: int) -> tuple[int, int]:
        return at * width + 1, min((at + 1) * width, rows)

    in_reference = []
    for at, (gone, changed) in enumerate(
        zip(deleted.counts, modified.counts, strict=True)
    ):
        if gone or changed:
            first, last = records(at, deleted.rows_per_slice, result.reference_rows)
            in_reference.append(
                ReferenceSlice(
                    first_record=first,
                    last_record=last,
                    deleted=gone,
                    modified=changed,
                )
            )
    in_compared = []
    for at, count in enumerate(added.counts):
        if count:
            first, last = records(at, added.rows_per_slice, result.compared_rows)
            in_compared.append(
                ComparedSlice(first_record=first, last_record=last, added=count)
            )
    return PositionFacts(
        reference=ReferenceSlices(
            rows_per_slice=deleted.rows_per_slice,
            slices=len(deleted.counts),
            listed=in_reference,
        ),
        compared=ComparedSlices(
            rows_per_slice=added.rows_per_slice,
            slices=len(added.counts),
            listed=in_compared,
        ),
    )


def _compared(result: CompareResult, label: str) -> ComparedFile:
    examples, reading = result.examples, result.reading
    matched, different = result.matched_rows, result.changed_values
    old, new = result.reference_keys, result.compared_keys
    return ComparedFile(
        label=label,
        file=_file(result.compared, new),
        reading=ReadingFacts(
            method=reading.method,
            memory_estimate_bytes=reading.memory_estimate_bytes,
            window=reading.window,
            key_index=reading.key_index,
            alignment=result.alignment,
        ),
        notices=_notices(result),
        rows=Rows(
            reference=result.reference_rows,
            compared=result.compared_rows,
            deleted=result.deleted_rows,
            matched=matched,
            unchanged=result.unchanged_rows,
            unchanged_tolerated=result.tolerated_rows,
            modified=result.modified_rows,
            added=result.added_rows,
            reference_repeated=0 if old is None else old.repeated_rows,
            compared_repeated=0 if new is None else new.repeated_rows,
            deleted_share=_share(result.deleted_rows, result.reference_rows),
            unchanged_share=_share(result.unchanged_rows, matched),
            unchanged_tolerated_share=_share(result.tolerated_rows, matched),
            modified_share=_share(result.modified_rows, matched),
            added_share=_share(result.added_rows, result.compared_rows),
        ),
        values=Values(
            reference=result.reference_values,
            compared=result.compared_values,
            different=different,
            different_share=_share(different, result.compared_values),
            tolerated=result.tolerated_values,
            tolerated_share=_share(result.tolerated_values, result.compared_values),
        ),
        natures=_natures(result.column_differences, different),
        columns=[
            _column(column, matched, different) for column in result.column_differences
        ],
        positions=_positions(result),
        modified_rows_by_changes=[
            RowsByChanges(
                different=changes, rows=rows, share=_share(rows, result.modified_rows)
            )
            for changes, rows in result.rows_by_changes
        ],
        examples=Examples(
            deleted=_rows(result.deleted_rows, examples.deleted),
            modified=ModifiedExamples(
                total=result.modified_rows,
                rows=[
                    ModifiedEntry(
                        reference_record=row.reference_record,
                        compared_record=row.compared_record,
                        key=row.key,
                        changes=[
                            ChangeEntry(
                                column=change.column,
                                before=change.before,
                                after=change.after,
                                nature=change.nature,
                                start=change.start,
                                status=change.status,
                            )
                            for change in row.changes
                        ],
                    )
                    for row in examples.modified
                ],
            ),
            added=_rows(result.added_rows, examples.added),
        ),
        probable_key_changes=None
        if result.key_changes is None
        else _key_changes(result.key_changes, result.deleted_rows, result.added_rows),
        repair=None if result.repair is None else _repair(result, result.repair),
    )


_Counts = dict[tuple[RepairStatus, Nature], int]


def _sum(counts: _Counts, status: RepairStatus, nature: Nature | None = None) -> int:
    return sum(
        count
        for (of, found), count in counts.items()
        if of == status and nature in (None, found)
    )


def _repair_counts(counts: _Counts, nature: Nature | None = None) -> dict[str, Any]:
    """The fields of ``RepairCounts``, of one nature or of all."""
    repaired = _sum(counts, "repaired", nature)
    within = _sum(counts, "repaired_within_tolerance", nature)
    untouched = _sum(counts, "untouched", nature)
    still = _sum(counts, "still_different", nature)
    whole = repaired + within + untouched + still
    return {
        "different_at_start": whole,
        "repaired": repaired,
        "repaired_within_tolerance": within,
        "untouched": untouched,
        "still_different": still,
        "repaired_share": _share(repaired, whole),
        "repaired_within_tolerance_share": _share(within, whole),
        "untouched_share": _share(untouched, whole),
        "still_different_share": _share(still, whole),
    }


def _since_start(counts: _Counts, still_emptied: int, correct: int) -> dict[str, Any]:
    """The fields of ``ChangesSinceStart``; ``correct`` values were right at the start."""
    new, reformatted = _sum(counts, "new"), _sum(counts, "reformatted")
    emptied = _sum(counts, "new", "emptied")
    return {
        "new": new,
        "new_share": _share(new, correct),
        "reformatted": reformatted,
        "reformatted_share": _share(reformatted, correct),
        "emptied": emptied + still_emptied,
        "new_emptied": emptied,
        "still_different_emptied": still_emptied,
    }


def _new_natures(counts: _Counts) -> list[NewNature]:
    total = _sum(counts, "new")
    found = [
        NewNature(nature=nature, count=count, share=_share(count, total))
        for nature in NATURES
        if (count := _sum(counts, "new", nature))
    ]
    return sorted(found, key=lambda entry: -entry.count)


def _column_repair(column: ColumnRepairs, rows: int) -> ColumnRepairFacts:
    counts: _Counts = {(c.status, c.nature): c.count for c in column.counts}
    totals = _repair_counts(counts)
    correct = rows - totals["different_at_start"]
    natures = [
        NatureRepairs(nature=nature, **found)
        for nature in NATURES
        if (found := _repair_counts(counts, nature))["different_at_start"]
    ]
    return ColumnRepairFacts(
        column=column.column,
        **totals,
        **_since_start(counts, column.still_different_emptied, correct),
        natures=sorted(natures, key=lambda entry: -entry.different_at_start),
        new_natures=_new_natures(counts),
        examples=[
            RepairEntry(
                status=entry.status,
                start_nature=example.start_nature,
                compared_nature=example.compared_nature,
                reference_record=example.reference_record,
                start_record=example.start_record,
                compared_record=example.compared_record,
                key=example.key,
                reference=example.reference,
                start=example.start,
                compared=example.compared,
            )
            for entry in column.counts
            for example in entry.examples
        ],
    )


def _repair(result: CompareResult, repair: RepairResult) -> RepairFacts:
    start, in_all = repair.start, repair.rows_in_all
    counts: _Counts = {}
    for column in repair.columns:
        for entry in column.counts:
            at = entry.status, entry.nature
            counts[at] = counts.get(at, 0) + entry.count
    totals = _repair_counts(counts)
    different = totals["different_at_start"]
    checked = in_all * len(repair.columns)
    since = _since_start(
        counts,
        sum(column.still_different_emptied for column in repair.columns),
        checked - different,
    )
    lost = start.matched_rows - in_all
    removed = start.added_rows - repair.added_kept
    old_keys, new_keys = start.compared_keys, result.compared_keys
    duplicates = 0 if old_keys is None else old_keys.extra_rows
    duplicates_now = 0 if new_keys is None else new_keys.extra_rows
    duplicates_removed = duplicates - repair.duplicates_kept
    return RepairFacts(
        rows=RepairRows(
            in_all=in_all,
            matched_at_start=start.matched_rows,
            lost=lost,
            missing_at_start=start.deleted_rows,
            restored=repair.restored_rows,
            still_missing=start.deleted_rows - repair.restored_rows,
            added_at_start=start.added_rows,
            added_kept=repair.added_kept,
            added_removed=removed,
            added_new=result.added_rows - repair.added_kept,
            start_repeated=0 if old_keys is None else old_keys.repeated_rows,
            compared_repeated=0 if new_keys is None else new_keys.repeated_rows,
            lost_share=_share(lost, start.matched_rows),
            restored_share=_share(repair.restored_rows, start.deleted_rows),
            added_removed_share=_share(removed, start.added_rows),
            duplicates_at_start=duplicates,
            duplicates_removed=duplicates_removed,
            duplicates_kept=repair.duplicates_kept,
            duplicates_new=duplicates_now - repair.duplicates_kept,
            duplicates_removed_share=_share(duplicates_removed, duplicates),
        ),
        values=RepairValues(
            **totals,
            **since,
            checked=checked,
            correct_at_start=checked - different,
            different_now=totals["untouched"]
            + totals["still_different"]
            + since["new"]
            + since["reformatted"],
            different_in_restored_rows=repair.restored_differences,
            different_in_lost_rows=start.changed_values - different,
        ),
        natures=[
            NatureRepairs(nature=entry.nature, **_repair_counts(counts, entry.nature))
            for entry in _natures(start.column_differences, start.changed_values)
        ],
        new_natures=_new_natures(counts),
        columns=[_column_repair(column, in_all) for column in repair.columns],
    )


def _across(compared: Sequence[ComparedFile]) -> AcrossFiles:
    counts = dict.fromkeys(NATURES, 0)
    files = dict.fromkeys(NATURES, 0)
    for item in compared:
        for entry in item.natures:
            counts[entry.nature] += entry.count
            files[entry.nature] += 1
    return AcrossFiles(
        natures=[
            NatureAcross(nature=nature, files=files[nature], count=counts[nature])
            for nature in sorted(NATURES, key=lambda nature: -counts[nature])
            if counts[nature]
        ],
        columns=[
            ColumnAcross(
                column=same[0].column,
                files=sum(entry.different > 0 for entry in same),
                different=sum(entry.different for entry in same),
            )
            for same in zip(*(item.columns for item in compared), strict=True)
        ],
    )


def _named(
    results: Sequence[CompareResult], labels: Sequence[str]
) -> list[tuple[CompareResult, FileRole, str]]:
    """Each comparison with the reference, the one of the starting file first."""
    start = None if results[0].repair is None else results[0].repair.start
    named: list[tuple[CompareResult, FileRole, str]] = (
        [] if start is None else [(start, "start", start.compared.name)]
    )
    named += [
        (result, "compared", label)
        for result, label in zip(results, labels, strict=True)
    ]
    return named


def date_order_groups(
    results: Sequence[CompareResult], labels: Sequence[str]
) -> list[DateOrderGroupFacts]:
    """What the order of each value read, empty without ``date_order_by``."""
    named = _named(results, labels)
    found: list[DateOrderGroupFacts] = []
    for position, group in enumerate(results[0].date_order_groups):
        read = [result.date_order_groups[position] for result, _, _ in named]
        most = max(
            (entry.reference for entry in read),
            key=lambda dates: dates.day_first + dates.month_first + dates.two_ways,
        )
        sources: list[tuple[FileRole, str, GroupDates]] = [
            ("reference", results[0].reference.name, most)
        ]
        sources += [
            (role, label, entry.compared)
            for (_, role, label), entry in zip(named, read, strict=True)
        ]
        order = group.date_order
        found.append(
            DateOrderGroupFacts(
                value=group.value,
                date_order=order,
                rows=group.rows,
                files=[
                    GroupFileDates(
                        role=role,
                        label=label,
                        settled=0 if order is None else dates.two_ways,
                        ambiguous=dates.two_ways if order is None else 0,
                        day_first=dates.day_first,
                        month_first=dates.month_first,
                        contradicting={
                            None: 0,
                            "dmy": dates.month_first,
                            "mdy": dates.day_first,
                        }[order],
                    )
                    for role, label, dates in sources
                ],
            )
        )
    return found


def mixed_dates(
    results: Sequence[CompareResult], labels: Sequence[str]
) -> list[MixedDates]:
    """The columns whose dates are written in both orders, in the order of the files; with
    ``date_order_by``, those with a date that contradicts the order of its row."""
    named = _named(results, labels)
    ruled = results[0].date_order_by is not None
    found: list[MixedDates] = []
    for position, first in enumerate(results[0].column_differences):
        read = [result.column_differences[position] for result, _, _ in named]
        most = max(
            (entry.reference_dates for entry in read),
            key=lambda dates: dates.day_first + dates.month_first,
        )
        sources: list[tuple[FileRole, str, DateReadings]] = [
            ("reference", results[0].reference.name, most)
        ]
        sources += [
            (role, label, entry.compared_dates)
            for (_, role, label), entry in zip(named, read, strict=True)
        ]
        files = [
            FileDates(
                role=role,
                label=label,
                day_first=dates.day_first,
                month_first=dates.month_first,
                contradicting=dates.contradicting,
            )
            for role, label, dates in sources
            if dates.day_first or dates.month_first
        ]
        if (
            any(f.contradicting for f in files)
            if ruled
            else any(f.day_first for f in files) and any(f.month_first for f in files)
        ):
            found.append(MixedDates(column=first.column, files=files))
    return found


def _date_order_by(by: DateOrderBy | None) -> DateOrderBySettings | None:
    if by is None:
        return None
    return DateOrderBySettings(
        column=by.column,
        orders=[
            ValueDateOrder(value=value, date_order=order)
            for value, order in by.orders.items()
        ],
    )


def options_text(options: Sequence[str]) -> str:
    """The options on one line to copy. A word that a shell could cut or change is between
    double quotes, or between single ones when it has a character that double quotes leave
    active: this is right in PowerShell and in a POSIX shell, unless it has both."""

    def word(text: str) -> str:
        if _PLAIN_WORD.fullmatch(text) is not None:
            return text
        quote = "'" if _ACTIVE_IN_QUOTES.search(text) and "'" not in text else '"'
        return f"{quote}{text}{quote}"

    return " ".join(word(text) for text in options)


def _date_order_search(result: CompareResult) -> DateOrderSearchFacts | None:
    search = result.date_order_search
    if search is None:
        return None
    names: list[tuple[Literal["reference", "start"], str]] = [
        ("reference", result.reference.name)
    ]
    if result.repair is not None:
        names.append(("start", result.repair.start.compared.name))

    def proofs(files: Sequence[Proofs]) -> list[FileProofs]:
        return [
            FileProofs(
                role=role,
                label=label,
                rows=entry.rows,
                day_first_rows=entry.day_first,
                month_first_rows=entry.month_first,
                two_way_dates=entry.two_ways,
            )
            for (role, label), entry in zip(names, files, strict=True)
        ]

    return DateOrderSearchFacts(
        outcome=search.outcome,
        problem=search.problem,
        asked_column=search.asked,
        column=search.column,
        date_order=search.date_order,
        min_rows=MIN_PROOF_ROWS,
        max_values=MAX_ORDER_VALUES,
        files=proofs(search.files),
        values=[
            ValueOrderProofs(
                value=entry.value,
                date_order=entry.date_order,
                files=proofs(entry.files),
            )
            for entry in search.values
        ],
        other_columns=list(search.others),
        options=list(search.options),
        options_text=options_text(search.options) or None,
    )


def default_labels(names: Sequence[str]) -> list[str]:
    """The name of each compared file, followed by its position when another one has the
    same name: ``orders.csv (1)`` and ``orders.csv (3)``. The folders stay unsaid."""
    return [
        f"{name} ({position})" if names.count(name) > 1 else name
        for position, name in enumerate(names, start=1)
    ]


def build_document(
    *results: CompareResult, labels: Sequence[str] | None = None
) -> CompareDocument:
    """The document of the results of one reference, as it is written on disk.

    ``labels`` names the compared files in the order of the results. Raises
    ``ValueError`` without a result or with another number of labels.
    """
    if not results:
        raise ValueError("At least one result is required.")
    result = results[0]
    start = None if result.repair is None else result.repair.start
    if labels is None:
        labels = default_labels([entry.compared.name for entry in results])
    compared = [
        _compared(entry, label) for entry, label in zip(results, labels, strict=True)
    ]
    return CompareDocument(
        generator=ReportGenerator(version=__version__),
        settings=Settings(
            matching=result.matching,
            key=result.key,
            min_similarity=MIN_SIMILARITY,
            delimiter=result.delimiter,
            memory_budget_mb=result.reading.memory_budget_bytes // MIB,
            max_examples=result.max_examples,
            max_column_examples=MAX_COLUMN_EXAMPLES,
            max_transformations=MAX_TRANSFORMATIONS,
            date_order=result.date_order,
            date_order_by=_date_order_by(result.date_order_by),
            ignored_columns=list(result.ignored_columns),
            tolerances=_tolerances(result.tolerances, result.columns),
        ),
        columns=list(result.columns),
        reference=_file(result.reference, result.reference_keys),
        start=None if start is None else _compared(start, start.compared.name),
        compared=compared,
        across_files=_across(compared),
        mixed_dates=mixed_dates(results, labels),
        date_order_groups=date_order_groups(results, labels),
        date_order_search=_date_order_search(result),
    )


def document_text(document: CompareDocument) -> str:
    """The JSON text of the document, indented, ending with a newline."""
    return (
        json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False)
        + "\n"
    )


def load_document(text: str) -> CompareDocument:
    """Read a document from its JSON text; raises ``pydantic.ValidationError``, also
    for a document of another revision."""
    return CompareDocument.model_validate_json(text)


# A JSON Schema is free-form JSON: its values are of any JSON type.
def compare_schema() -> dict[str, Any]:
    """The JSON Schema of the document, in validation mode."""
    from tabalyst.scanner.schema import finalize_schema

    schema = CompareDocument.model_json_schema(mode="validation")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "Tabalyst Compare"
    schema["description"] = (
        f"Document {FORMAT}, format {FORMAT_VERSION} revision {FORMAT_REVISION}: "
        "the rows deleted, modified and added between a reference CSV file and "
        "compared ones of the same structure, the nature of each difference and "
        "examples; with a starting file, what became of its differences."
    )
    finalize_schema(schema, {"format_revision": FORMAT_REVISION})
    return schema


def compare_schema_text() -> str:
    """The schema as the committed file writes it."""
    return json.dumps(compare_schema(), indent=2, ensure_ascii=False) + "\n"
