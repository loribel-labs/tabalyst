# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Serializable models of ``DatasetProfile.guide`` (Report revisions 12 and 13): the
plain reading of a dataset for someone who is not a data specialist.

Codes, numbers and column ids only, never a sentence: ``report_guide_labels`` words them
when a page is rendered (contract ``docs/dev/report/guide.md``).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from tabalyst.result_model import ResultModel

# A count, a share in ``[0, 1]``, a value already through the exposure, or a list of
# such values or of column ids.
GuideParam = int | float | str | list[str]

BriefCode = Literal[
    "contents",
    "record_key",
    "families",
    "time_span",
    "complete",
    "completeness_concentrated",
    "completeness_spread",
    "duplicates",
    "repeated_information",
    "quality",
    "start_with",
]

# What a column is for, by its type: one per column.
ColumnRole = Literal[
    "key",
    "reference",
    "category",
    "yes_no",
    "constant",
    "measure",
    "whole_number",
    "date",
    "time",
    "contact",
    "place",
    "web",
    "text",
    "repeated_text",
    "mixed",
    "empty",
    "unknown",
]
# What a column is used for, the roles in five groups.
ColumnUse = Literal["identify", "group", "measure", "time", "describe"]
NoteCode = Literal[
    "mostly_empty",
    "partly_empty",
    "dominant_value",
    "even_values",
    "average_above",
    "average_below",
    "average_close",
    "placeholder_date",
    "withheld",
]

ClueCode = Literal[
    "placeholder_date",
    "rare_negative",
    "extreme_high",
    "near_miss_values",
    "empty_together",
    "mostly_empty",
]

# What a finding asks of the reader: correct a value proven wrong, decide with someone
# who knows the source, clean with a safe rule, or look at a few unusual values.
PriorityLevel = Literal["fix", "decide", "clean", "check"]

ThemeCode = Literal["completeness", "uniqueness", "validity", "consistency", "rare_values"]
# ``partial``: nothing found, by checks that did not cover every value they apply to.
ThemeState = Literal["detected", "none_detected", "partial", "not_assessed", "not_applicable"]

SectionCode = Literal[
    "summary_roles",
    "column_quality_clear",
    "observations_mix",
    "structure_optional",
    "transformations_effect",
    "numeric_average",
    "dates_clear",
    "strings_fixed",
    "detectors_kinds",
    "patterns_single",
    "relationships_found",
    "insights_notable",
    "second_pass_medians",
    "limits_effect",
]


class BriefItem(ResultModel):
    """One sentence of the summary at the top of the report."""

    code: BriefCode
    column_ids: list[str] = Field(default_factory=list)
    params: dict[str, GuideParam] = Field(default_factory=dict)


class ColumnNote(ResultModel):
    """One interpretation of the values of a column."""

    code: NoteCode
    params: dict[str, GuideParam] = Field(default_factory=dict)


class ColumnReading(ResultModel):
    """What a column is for and how to read its values, in the order printed."""

    column_id: str
    role: ColumnRole
    # ``None`` for a column without a use of its own (constant, mixed, empty, unknown).
    use: ColumnUse | None = None
    params: dict[str, GuideParam] = Field(default_factory=dict)
    notes: list[ColumnNote] = Field(default_factory=list)


class Priority(ResultModel):
    """One kind of finding in the order to look at them. ``share`` is the part of the
    values the check looked at, ``None`` when it has no denominator."""

    code: str
    cls: str
    level: PriorityLevel
    total: int
    unit: str
    lower_bound: bool
    share: float | None = None
    column_ids: list[str] = Field(default_factory=list)
    params: dict[str, GuideParam] = Field(default_factory=dict)


class Clue(ResultModel):
    """Something unusual that no check calls an Error or an Issue: a question to ask,
    never counted among the findings."""

    code: ClueCode
    column_ids: list[str] = Field(default_factory=list)
    params: dict[str, GuideParam] = Field(default_factory=dict)


class UseGroup(ResultModel):
    """The columns of one use, in the order of the file."""

    use: ColumnUse
    column_ids: list[str]


class ThemeFinding(ResultModel):
    """One kind of finding of a theme, summed over its columns in one unit."""

    code: str
    # ``information`` for the missing values, which are no Error nor Issue.
    cls: str
    total: int
    unit: str
    lower_bound: bool = False
    # 0 for the duplicate records, which belong to no column.
    columns: int


class QualityTheme(ResultModel):
    """What the checks found on one theme. The figures of two kinds are never added."""

    theme: ThemeCode
    state: ThemeState
    findings: list[ThemeFinding] = Field(default_factory=list)
    # The missing values: the most empty column first; the others by position.
    column_ids: list[str] = Field(default_factory=list)
    # Columns a check of the theme did not completely look at.
    incomplete_columns: int = 0


class SectionReading(ResultModel):
    """What one section of the report shows for this dataset, in one sentence."""

    section: str
    code: SectionCode
    column_ids: list[str] = Field(default_factory=list)
    params: dict[str, GuideParam] = Field(default_factory=dict)


class DatasetGuide(ResultModel):
    """The plain reading of a dataset."""

    rule_version: int
    brief: list[BriefItem] = Field(default_factory=list)
    columns: list[ColumnReading] = Field(default_factory=list)
    uses: list[UseGroup] = Field(default_factory=list)
    themes: list[QualityTheme] = Field(default_factory=list)
    priorities: list[Priority] = Field(default_factory=list)
    # The priorities shown before "Show more"; the others follow, folded.
    shown_priorities: int
    clues: list[Clue] = Field(default_factory=list)
    # Same rule for the clues; the ones past the cap of the document are counted.
    shown_clues: int
    more_clues: int = 0
    sections: list[SectionReading] = Field(default_factory=list)
