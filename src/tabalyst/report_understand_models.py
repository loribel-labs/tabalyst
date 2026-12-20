# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Serializable models of ``DatasetProfile.understand`` (Report revision 11).

Codes, numbers and column ids only, never a sentence (contract
``docs/dev/report/understand.md`` 4).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from tabalyst.result_model import ResultModel


class DuplicateRecords(ResultModel):
    """The exact duplicate records beyond the first occurrence.

    ``count`` is a lower bound when ``status`` is ``limited`` and null when the
    check was ``disabled``.
    """

    status: Literal["complete", "limited", "disabled"]
    count: int | None


class UnderstandOverview(ResultModel):
    """The neutral figures of the Dataset overview (contract 4.1)."""

    records: int
    columns: int
    cells: int
    present_cells: int
    missing_cells: int
    # Share of present cells in ``[0, 1]``, four decimals; null without any cell.
    completeness: float | None
    # Null when the dataset is not the whole source (a JSON collection, an Excel sheet).
    size_bytes: int | None
    duplicate_records: DuplicateRecords
    empty_records: int


class CompositionType(ResultModel):
    """One classification type of a family, with its columns in position order."""

    type: str
    count: int
    column_ids: list[str]


class CompositionFamily(ResultModel):
    """One family of the classification with its share of the columns."""

    family: str
    count: int
    share: float
    types: list[CompositionType]
    column_ids: list[str]


class TechnicalType(ResultModel):
    """One classification type among the columns of a technical type."""

    family: str
    type: str
    count: int
    column_ids: list[str]


class TechnicalCount(ResultModel):
    """One technical type (``inferred_type``) with its share of the columns and the
    classification types of its columns, the largest first.

    ``declined`` is false when the types only repeat the technical type (one type
    with the same code, such as Integer of type ``integer``): the report then shows
    no line of types under it.
    """

    type: str
    count: int
    share: float
    types: list[TechnicalType] = Field(default_factory=list)
    declined: bool = False


class UnderstandComposition(ResultModel):
    """The columns by family and type, the largest first (contract 4.2)."""

    families: list[CompositionFamily] = Field(default_factory=list)
    technical: list[TechnicalCount] = Field(default_factory=list)


class UnderstandPreview(ResultModel):
    """The rows the Data preview shows first (contract 4.3)."""

    row_count: int
    records: list[int] = Field(default_factory=list)


HighlightCode = Literal[
    "record_identifier",
    "temporal_coverage",
    "category_concentration",
    "equivalent_columns",
    "determined_by",
    "main_measure",
    "measure",
    "complete_columns",
    "constant_columns",
    "empty_columns",
]
# ``approximate``: a figure is estimated (a median read from classes), neither exact
# nor a lower bound, so the card never says "at least" for it (review U7b).
HighlightAccuracy = Literal["exact", "lower_bound", "approximate"]
# A parameter of a highlight: a count, a share, a value already through the exposure,
# or a list of such values.
HighlightParam = int | float | str | list[str]


class HighlightTarget(ResultModel):
    """Where a highlight proves itself: a section of the report or a column."""

    section: str | None = None
    column_id: str | None = None


class Highlight(ResultModel):
    """One fact of the Data highlights, worded at render time from its code."""

    code: HighlightCode
    column_ids: list[str] = Field(default_factory=list)
    params: dict[str, HighlightParam] = Field(default_factory=dict)
    accuracy: HighlightAccuracy = "exact"
    target: HighlightTarget


class WithheldHighlight(ResultModel):
    """A candidate left out, so that the choice can be audited."""

    code: HighlightCode
    reason: Literal["exposure", "cap"]
    column_ids: list[str] = Field(default_factory=list)


class UnderstandHighlights(ResultModel):
    """The Data highlights of a dataset: one of each code first, in the order of the
    codes, then the further candidates of each code in turn (contract 5)."""

    max_items: int
    # The cards shown before "Show more"; the others follow, folded.
    shown_items: int
    # The first items the Dataset overview shows at a glance.
    glance_items: int
    items: list[Highlight] = Field(default_factory=list)
    withheld: list[WithheldHighlight] = Field(default_factory=list)


DistributionKind = Literal["categories", "histogram", "periods"]


class DistributionBar(ResultModel):
    """One bar: a value (``label``), a numeric bin (``start`` and ``end``) or a
    period of years (``label``, ``start`` and ``end`` the first and last year).
    ``relative`` is ``count`` over the largest count of the item, for the height."""

    label: str | None = None
    start: int | float | None = None
    end: int | float | None = None
    count: int
    share: float
    relative: float


class DistributionOther(ResultModel):
    """The values beyond the bars of a distribution of categories."""

    count: int
    share: float
    values: int


class Distribution(ResultModel):
    """One key distribution, its bars grouped in the document (contract 6)."""

    column_id: str
    # The family of the column, for its colour (the brand keeps one colour per family).
    family: str
    kind: DistributionKind
    total: int
    accuracy: Literal["exact"] = "exact"
    source: Literal["scan", "second_pass"]
    # The width of a bar of ``periods``: one year, or five beyond ``MAX_YEARS``.
    period: Literal["1y", "5y"] | None = None
    # For a histogram, whether every bar spans the same width; the last bar of a
    # grouping without an exact divisor is narrower, and the page then never says
    # "equal ranges". ``None`` for the other kinds.
    equal_ranges: bool | None = None
    bars: list[DistributionBar] = Field(default_factory=list)
    other: DistributionOther | None = None


class SkippedDistribution(ResultModel):
    """A candidate not drawn, with the reason, so that the choice can be audited."""

    kind: DistributionKind
    column_id: str
    reason: Literal["no_histogram", "unequal_bins", "no_years", "single_year"]


class UnderstandDistributions(ResultModel):
    """The Key distributions of a dataset, in the order printed (contract 6)."""

    max_items: int
    # The charts shown before "Show more"; the others follow, folded.
    shown_items: int
    items: list[Distribution] = Field(default_factory=list)
    skipped: list[SkippedDistribution] = Field(default_factory=list)


class DatasetUnderstand(ResultModel):
    """What the Understand group of the report prints about one dataset."""

    rule_version: int
    overview: UnderstandOverview
    composition: UnderstandComposition
    highlights: UnderstandHighlights
    distributions: UnderstandDistributions
    preview: UnderstandPreview
