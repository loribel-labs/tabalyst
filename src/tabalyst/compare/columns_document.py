# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The JSON document ``tabalyst.compare.columns`` of a comparison of columns, its schema
and its text.

Every figure, difference and code of change is here: the page and the summary compute
nothing. The files are named without their folder.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from tabalyst.models import ReportGenerator

FORMAT: Final = "tabalyst.compare.columns"
FORMAT_VERSION: Final = "0.2.0"
FORMAT_REVISION: Final = 2
SCHEMA_FILE: Final = "tabalyst.compare.columns.schema.json"

Count = Annotated[int, Field(ge=0)]
Position = Annotated[int, Field(ge=1)]
Share = Annotated[float, Field(ge=0, le=1)] | None
"""A part of a whole, from 0 to 1; ``null`` when the whole is 0."""
Number = int | float
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]

ChangeCode = Literal[
    "type", "missing", "numeric_range", "date_range", "values_new", "values_gone"
]
"""What marks a column as changed: its type, its share of missing values, its lowest or
highest number or date, a value of its list that is new or gone. The other figures are
given with their difference and mark nothing."""
CHANGE_CODES: Final[tuple[ChangeCode, ...]] = (
    "type",
    "missing",
    "numeric_range",
    "date_range",
    "values_new",
    "values_gone",
)

Aspect = Literal["numeric", "temporal", "values"]
"""What is compared besides the type and the counts: the numbers, the dates, the list
of values."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ColumnsSettings(_Model):
    """How every file was read and scanned. ``max_listed_values`` is the number of
    distinct values listed for a column: beyond it a list is not complete.
    ``distributions`` says whether they were asked for."""

    delimiter: str
    sensitive_values: Literal["mask", "hide", "show"]
    max_listed_values: Count
    distributions: bool


class ChangeCount(_Model):
    """The columns that have a change of one code since the previous file."""

    code: ChangeCode
    columns: Position


class FileChange(_Model):
    """A file against the previous one.

    ``rows_change`` is a share of the rows of the previous file, ``null`` when it has
    none. The columns of both files are ``changed + unchanged``, where unchanged means
    that no change was found; ``not_verifiable`` of them have new or gone values that
    cannot be told, as a list of values is not complete.
    """

    rows_difference: int
    rows_change: float | None
    added: list[str]
    removed: list[str]
    changed: Count
    unchanged: Count
    not_verifiable: Count
    changes: list[ChangeCount]


class ColumnsFile(_Model):
    """A compared file. ``since_previous`` is ``null`` for the first one."""

    name: str
    label: str
    size_bytes: Count
    sha256: Sha256
    encoding: str
    rows: Count
    columns: Count
    since_previous: FileChange | None


class TypeFacts(_Model):
    """The family and type that Scan reads in the values, and how firmly."""

    family: str
    type: str
    state: Literal["established", "candidate", "undetermined"]


class MissingFacts(_Model):
    """The rows without a value, with their share of the rows of the file."""

    count: Count
    share: Share


class DistinctFacts(_Model):
    """The distinct original values. ``count`` is ``null`` when Scan has no figure;
    ``at_least`` is a certain minimum, for a column it stopped counting."""

    count: Count | None
    accuracy: Literal["exact", "estimated", "at_least", "unknown"]


class NumericFacts(_Model):
    """The numbers of a column: ``count`` of its ``of`` present values. ``median`` is
    ``null`` when Scan stopped keeping the distinct values."""

    count: Count
    of: Count
    min: Number
    max: Number
    mean: Number
    median: Number | None


class DateFacts(_Model):
    """The dates or times of one kind, with their limits in ISO format. Kinds are never
    compared with each other."""

    kind: Literal["date", "datetime_naive", "datetime_aware", "time"]
    count: Count
    min: str
    max: str


class TemporalFacts(_Model):
    """The dates of a column; ``ambiguous`` ones read in two ways and are left out."""

    count: Count
    ambiguous: Count
    kinds: list[DateFacts]


ListStatus = Literal["complete", "truncated", "unavailable", "masked", "hidden"]


class ColumnFacts(_Model):
    """A column in one file, as Scan measures it.

    ``position`` is its place in the file, from 1, and ``values`` the values present.
    ``list_status`` says whether the values listed are all the values of the column:
    ``truncated`` when only the most frequent are, ``unavailable`` when Scan stopped
    counting them, ``masked`` or ``hidden`` by the exposure setting. ``numeric`` and
    ``temporal`` are ``null`` without a number or a date, and when the column is not
    compared on them.
    """

    position: Position
    values: Count
    type: TypeFacts
    missing: MissingFacts
    distinct: DistinctFacts
    list_status: ListStatus
    numeric: NumericFacts | None
    temporal: TemporalFacts | None


class NumericChange(_Model):
    """The figures of a file minus those of the previous one."""

    min: Number
    max: Number
    mean: Number
    median: Number | None


Moved = Literal["earlier", "same", "later"]


class DateChange(_Model):
    """Where the limits of a kind of dates went, for a kind that both files have."""

    kind: Literal["date", "datetime_naive", "datetime_aware", "time"]
    min: Moved
    max: Moved


class ListedValue(_Model):
    """A value with its count and its share of the values present in the column."""

    value: str
    count: Position
    share: Share


class ValuesFound(_Model):
    """The values of one file that the other one does not have.

    They are told only when the list of the file that lacks them is complete;
    otherwise ``status`` is ``not_verifiable`` and ``count`` is ``null``. ``partial``
    means that the list of the file that has them is not complete: there may be more.
    """

    status: Literal["complete", "partial", "not_verifiable"]
    count: Count | None
    listed: list[ListedValue]


class ValuesChange(_Model):
    """The values that appear in a file (``new``, with their counts in it) and those
    of the previous file it no longer has (``gone``, with their counts in that one)."""

    new: ValuesFound
    gone: ValuesFound


class ColumnChange(_Model):
    """A column against the previous file.

    ``absent`` is a column of neither file; ``unchanged`` means that no change was
    found. The differences are only for a column of both files. ``missing_share`` is a
    difference of shares; ``distinct`` is ``null`` unless both counts are exact.
    ``not_verifiable`` says that its new or its gone values cannot be told.
    """

    status: Literal["added", "removed", "changed", "unchanged", "absent"]
    changes: list[ChangeCode]
    missing_share: float | None
    distinct: int | None
    numeric: NumericChange | None
    dates: list[DateChange]
    values: ValuesChange | None
    not_verifiable: bool


class ColumnInFile(_Model):
    """``facts`` is ``null`` when the file has no such column, ``since_previous`` for
    the first file."""

    facts: ColumnFacts | None
    since_previous: ColumnChange | None


class ValueInFile(_Model):
    """A value in a file: ``count`` is 0 when the complete list does not have it, and
    ``null`` when it is not listed and the list is not complete."""

    count: Count | None
    share: Share


class ValueRow(_Model):
    """A value listed in at least one file, with an entry for each file, ``null`` when
    the file has no such column."""

    value: str
    by_file: list[ValueInFile | None]


DistributionKind = Literal["numbers", "years", "lengths", "values"]
Binning = Literal["each", "equal", "quantiles"]
DistributionSource = Literal["scan", "second_reading"]


class Interval(_Model):
    """From ``lower``, included, to ``upper``, included or not. Between integers, years
    and lengths both are included: ``lower`` equals ``upper`` for a single one."""

    lower: Number
    upper: Number
    upper_included: bool


class DistributionInFile(_Model):
    """The values of a file in each interval, in the same order.

    ``counts`` is ``null`` when the values are ``withheld`` by the exposure setting or
    ``not_counted``, as for a list of values that is not complete. ``others`` are the
    values present that are in no interval: a text among numbers, a date that reads in
    two ways. The shares are of the values present in the column, ``null`` without any.
    ``source`` is ``second_reading`` when the file was read again to count them.

    ``shift`` is the share of the values, from 0 to 1, that would have to change interval
    to get this distribution from the one of the previous file, ``others`` being one more
    interval; ``null`` for the first file or when either has no counts.
    """

    status: Literal["counted", "withheld", "not_counted"]
    source: DistributionSource | None
    counts: list[Count] | None
    shares: list[Annotated[float, Field(ge=0, le=1)]] | None
    others: Count | None
    others_share: Share
    shift: Share


class Distribution(_Model):
    """How the values of a column spread, over intervals common to all the files.

    ``numbers`` are the numbers, ``years`` the dates by year, ``lengths`` the texts by
    number of characters and ``values`` the list of values, whose ``intervals`` are
    ``null``: its counts follow the order of ``values`` of the column. ``binning`` is
    ``each`` for one interval for each integer or value, ``equal`` for intervals of the
    same width and ``quantiles`` when an extreme value would leave nearly all the others
    in one of them. ``by_file`` has ``null`` for a file without the column.
    """

    kind: DistributionKind
    binning: Binning
    intervals: list[Interval] | None
    by_file: list[DistributionInFile | None]
    largest_shift: Share


class ComparedColumn(_Model):
    """A column of at least one file, found again in the others by its exact name.

    ``occurrence`` tells apart, from 1, the columns of a file that share a name.
    ``changes`` are the codes found between any two consecutive files, ``steps`` the
    number of files where the column is added, removed or changed. ``values`` is the
    union of the lists, the most frequent first, empty when the column is not compared
    on them.

    ``distributions`` is ``null`` unless they were asked for, and empty when the column
    has none that can be counted. ``largest_shift`` is the largest one of all of them: it
    sorts the columns and never marks one as changed.
    """

    column: str
    occurrence: Position
    files: Position
    compared_on: list[Aspect]
    changes: list[ChangeCode]
    steps: Count
    by_file: list[ColumnInFile]
    values: list[ValueRow]
    distributions: list[Distribution] | None
    largest_shift: Share


class ColumnsSummary(_Model):
    """The columns over all the files. A column in every file is ``changed`` when a
    change was found between two consecutive files, else ``unchanged``; the others are
    ``in_some_files``."""

    columns: Count
    changed: Count
    unchanged: Count
    in_some_files: Count


class ColumnsDocument(_Model):
    """The columns of files of a similar structure, each file against the previous one,
    in the order given."""

    format: Literal["tabalyst.compare.columns"] = FORMAT
    format_version: Literal["0.2.0"] = FORMAT_VERSION
    format_revision: Literal[2] = FORMAT_REVISION
    generator: ReportGenerator
    settings: ColumnsSettings
    summary: ColumnsSummary
    files: Annotated[list[ColumnsFile], Field(min_length=2)]
    columns: list[ComparedColumn]


def columns_document_text(document: ColumnsDocument) -> str:
    """The JSON text of the document, indented, ending with a newline."""
    return (
        json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False)
        + "\n"
    )


def load_columns_document(text: str) -> ColumnsDocument:
    """Read a document from its JSON text; raises ``pydantic.ValidationError``, also
    for a document of another revision."""
    return ColumnsDocument.model_validate_json(text)


# A JSON Schema is free-form JSON: its values are of any JSON type.
def columns_schema() -> dict[str, Any]:
    """The JSON Schema of the document, in validation mode."""
    from tabalyst.scanner.schema import finalize_schema

    schema = ColumnsDocument.model_json_schema(mode="validation")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "Tabalyst Compare, columns"
    schema["description"] = (
        f"Document {FORMAT}, format {FORMAT_VERSION} revision {FORMAT_REVISION}: "
        "the columns of several CSV files measured by Scan, each file against the "
        "previous one."
    )
    finalize_schema(schema, {"format_revision": FORMAT_REVISION})
    return schema


def columns_schema_text() -> str:
    """The schema as the committed file writes it."""
    return json.dumps(columns_schema(), indent=2, ensure_ascii=False) + "\n"
