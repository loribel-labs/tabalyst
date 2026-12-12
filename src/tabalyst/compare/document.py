# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The JSON document ``tabalyst.compare`` of a comparison, its schema and its text.

The document names the files without their folder and keeps at most
``settings.max_examples`` rows of each kind of difference.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from tabalyst import __version__
from tabalyst.compare.budget import MIB
from tabalyst.compare.result import MIN_SIMILARITY, CompareResult, SourceFile
from tabalyst.models import ReportGenerator

FORMAT: Final = "tabalyst.compare"
FORMAT_VERSION: Final = "0.2.0"
FORMAT_REVISION: Final = 1
SCHEMA_FILE: Final = "tabalyst.compare.schema.json"

Count = Annotated[int, Field(ge=0)]
Record = Annotated[int, Field(ge=1)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FileFacts(_Model):
    """One of the two files: its name, size, digest, the encoding it was read
    with and its data rows (the header excluded)."""

    name: str
    size_bytes: Count
    sha256: Sha256
    encoding: str
    rows: Count


class Settings(_Model):
    """What decided the result.

    ``method`` is ``memory`` when both files were read whole, ``stream`` when they
    were read row by row. By order, ``stream`` holds ``window`` reference rows ahead;
    by key, it indexes the reference rows by key, and ``key_index`` says where the
    index was held: ``memory``, or ``disk`` when it passed the memory budget and moved
    to a temporary database. ``window`` is ``null`` except under ``stream`` by order,
    ``key_index`` except under ``stream`` by key. ``memory_estimate_bytes`` is what ``memory`` was estimated to need,
    against ``memory_budget_mb``. ``alignment`` is ``approximate`` when a count may
    be off: under ``memory`` a large gap aligned greedily, under ``stream`` rows
    added, which may be a block of deletions longer than the window. ``key`` is
    ``null`` when rows are matched by order.
    """

    method: Literal["memory", "stream"]
    memory_budget_mb: Annotated[int, Field(ge=1)]
    memory_estimate_bytes: Count
    window: Annotated[int, Field(ge=1)] | None
    key_index: Literal["memory", "disk"] | None
    matching: Literal["order", "key"]
    key: str | None
    alignment: Literal["exact", "approximate"]
    min_similarity: Annotated[float, Field(gt=0, le=1)]
    delimiter: str
    max_examples: Count


class Rows(_Model):
    """The rows of each file and what became of them.

    ``reference = deleted + matched``, ``compared = added + matched`` and
    ``matched = unchanged + modified``.
    """

    reference: Count
    compared: Count
    deleted: Count
    matched: Count
    unchanged: Count
    modified: Count
    added: Count


class Values(_Model):
    """The values of the reference file, those checked one by one (every column of
    the matched rows) and those that differ."""

    reference: Count
    compared: Count
    different: Count


class ColumnChanges(_Model):
    """The values of one column that differ between matched rows."""

    column: str
    different: Count


class RowEntry(_Model):
    """A deleted or added row: its data record number in its file and its values."""

    record: Record
    values: list[str]


class ChangeEntry(_Model):
    """A value that differs, before (reference) and after (compared)."""

    column: str
    before: str
    after: str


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
    """The first modified rows, in the order of the matching; ``total`` counts them all."""

    total: Count
    rows: list[ModifiedEntry]


class Examples(_Model):
    """Examples of each kind of difference."""

    deleted: RowExamples
    modified: ModifiedExamples
    added: RowExamples


class CompareDocument(_Model):
    """The report of a comparison between a reference CSV file and a compared one."""

    format: Literal["tabalyst.compare"] = FORMAT
    format_version: Literal["0.2.0"] = FORMAT_VERSION
    format_revision: Literal[1] = FORMAT_REVISION
    generator: ReportGenerator
    reference: FileFacts
    compared: FileFacts
    settings: Settings
    columns: list[str]
    rows: Rows
    values: Values
    by_column: list[ColumnChanges]
    examples: Examples


def _file(source: SourceFile) -> FileFacts:
    return FileFacts(
        name=source.name,
        size_bytes=source.size_bytes,
        sha256=source.sha256,
        encoding=source.encoding,
        rows=source.rows,
    )


def build_document(result: CompareResult) -> CompareDocument:
    """The document of ``result``, as it is written beside the compared file."""
    examples, reading = result.examples, result.reading
    return CompareDocument(
        generator=ReportGenerator(version=__version__),
        reference=_file(result.reference),
        compared=_file(result.compared),
        settings=Settings(
            method=reading.method,
            memory_budget_mb=reading.memory_budget_bytes // MIB,
            memory_estimate_bytes=reading.memory_estimate_bytes,
            window=reading.window,
            key_index=reading.key_index,
            matching=result.matching,
            key=result.key,
            alignment=result.alignment,
            min_similarity=MIN_SIMILARITY,
            delimiter=result.delimiter,
            max_examples=result.max_examples,
        ),
        columns=list(result.columns),
        rows=Rows(
            reference=result.reference_rows,
            compared=result.compared_rows,
            deleted=result.deleted_rows,
            matched=result.matched_rows,
            unchanged=result.unchanged_rows,
            modified=result.modified_rows,
            added=result.added_rows,
        ),
        values=Values(
            reference=result.reference_values,
            compared=result.compared_values,
            different=result.changed_values,
        ),
        by_column=[
            ColumnChanges(column=name, different=count)
            for name, count in result.changes_by_column.items()
        ],
        examples=Examples(
            deleted=RowExamples(
                total=result.deleted_rows,
                rows=[
                    RowEntry(record=row.record, values=list(row.values))
                    for row in examples.deleted
                ],
            ),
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
                            )
                            for change in row.changes
                        ],
                    )
                    for row in examples.modified
                ],
            ),
            added=RowExamples(
                total=result.added_rows,
                rows=[
                    RowEntry(record=row.record, values=list(row.values))
                    for row in examples.added
                ],
            ),
        ),
    )


def document_text(document: CompareDocument) -> str:
    """The JSON text of the document, indented, ending with a newline."""
    return (
        json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False)
        + "\n"
    )


def load_document(text: str) -> CompareDocument:
    """Read a document from its JSON text; raises ``pydantic.ValidationError``."""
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
        "the rows deleted, modified and added between two CSV files of the same "
        "structure, with examples."
    )
    finalize_schema(schema, {"format_revision": FORMAT_REVISION})
    return schema


def compare_schema_text() -> str:
    """The schema as the committed file writes it."""
    return json.dumps(compare_schema(), indent=2, ensure_ascii=False) + "\n"
