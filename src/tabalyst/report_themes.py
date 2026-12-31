# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Group what the report already holds for ``DatasetProfile.guide``: the findings by theme
and the columns by use (contract ``docs/dev/report/guide.md`` 7 and 8). No new check.
"""

from collections import defaultdict
from collections.abc import Sequence

from tabalyst.models import ColumnProfile, DatasetProfile
from tabalyst.report_guide_models import (
    ColumnReading,
    ColumnRole,
    ColumnUse,
    QualityTheme,
    ThemeCode,
    ThemeFinding,
    ThemeState,
    UseGroup,
)
from tabalyst.report_signals import INCOMPLETE

DUPLICATES_CODE = "records.duplicates"
MISSING_CODE = "missing.values"
EMPTY_COLUMN_CODE = "presence.empty_column"

# The theme of each finding code; ``completeness`` comes from the missing values, which are
# no Error nor Issue, and the duplicate records join ``uniqueness``.
THEME_OF: dict[str, ThemeCode] = {
    "identifier.repetition": "uniqueness",
    "temporal.invalid_calendar": "validity",
    "semantic.invalid": "validity",
    "type.outside_family": "validity",
    "type.mixed": "validity",
    "temporal.ambiguous_date": "consistency",
    "number.ambiguous": "consistency",
    "categorical.case_variants": "consistency",
    "text.surrounding_whitespace": "consistency",
    "text.repeated_whitespace": "consistency",
    "pattern.minority": "rare_values",
    "length.minority": "rare_values",
}
_CHECKED_THEMES: tuple[ThemeCode, ...] = ("uniqueness", "validity", "consistency", "rare_values")

USES: tuple[ColumnUse, ...] = ("identify", "group", "measure", "time", "describe")
# ``None``: a role that gives the column no use of its own.
USE_OF: dict[ColumnRole, ColumnUse | None] = {
    "key": "identify",
    "reference": "identify",
    "category": "group",
    "yes_no": "group",
    "repeated_text": "group",
    "place": "group",
    "measure": "measure",
    "whole_number": "measure",
    "date": "time",
    "time": "time",
    "contact": "describe",
    "web": "describe",
    "text": "describe",
    "constant": None,
    "mixed": None,
    "empty": None,
    "unknown": None,
}


def _completeness(dataset: DatasetProfile, columns: Sequence[ColumnProfile]) -> QualityTheme:
    if not dataset.summary.cell_count:
        return QualityTheme(theme="completeness", state="not_applicable")
    lacking = sorted(
        (column for column in columns if column.missing_count),
        key=lambda column: (-column.missing_count, column.position),
    )
    if not lacking:
        return QualityTheme(theme="completeness", state="none_detected")
    empty = dataset.summary.empty_column_count
    findings = [
        ThemeFinding(
            code=MISSING_CODE,
            cls="information",
            total=dataset.summary.missing_count,
            unit="positions",
            columns=len(lacking),
        )
    ]
    if empty:
        findings.append(
            ThemeFinding(
                code=EMPTY_COLUMN_CODE,
                cls="information",
                total=empty,
                unit="columns",
                columns=empty,
            )
        )
    return QualityTheme(
        theme="completeness",
        state="detected",
        findings=findings,
        column_ids=[column.id for column in lacking],
    )


def _state(found: bool, states: set[str]) -> ThemeState:
    """The state of a theme from those of its checks: ``none_detected`` only when every
    check that applies ran to its end."""
    if found:
        return "detected"
    applicable = states - {"not_applicable"}
    if not applicable:
        return "not_applicable"
    if applicable <= {"not_assessed", "failed"}:
        return "not_assessed"
    return "none_detected" if applicable == {"none_detected"} else "partial"


def _checked(
    theme: ThemeCode, dataset: DatasetProfile, columns: Sequence[ColumnProfile]
) -> QualityTheme:
    counts: defaultdict[tuple[str, str, str], list[tuple[int, bool]]] = defaultdict(list)
    states: set[str] = set()
    touched: list[str] = []
    incomplete = 0
    for column in columns:
        if column.summary is None:
            continue
        lists = (column.summary.findings.errors, column.summary.findings.issues)
        seen = {
            item.state
            for listing in lists
            for item in listing.assessments
            if THEME_OF.get(item.code) == theme
        }
        states |= seen
        incomplete += any(state in INCOMPLETE for state in seen)
        items = [
            item
            for listing in lists
            for item in listing.items
            if THEME_OF.get(item.code) == theme and item.count is not None
        ]
        for item in items:
            counts[(item.cls, item.code, item.unit)].append(
                (item.count or 0, item.accuracy == "lower_bound")
            )
        if items:
            touched.append(column.id)
    findings = [
        ThemeFinding(
            code=code,
            cls=cls,
            total=sum(count for count, _ in terms),
            unit=unit,
            lower_bound=any(bound for _, bound in terms),
            columns=len(terms),
        )
        for (cls, code, unit), terms in counts.items()
    ]
    if theme == "uniqueness":
        status, copies = dataset.summary.duplicate_row_status, dataset.summary.duplicate_row_count
        states.add(
            {"complete": "none_detected", "limited": "partial"}.get(status, "not_assessed")
        )
        if copies:
            findings.append(
                ThemeFinding(
                    code=DUPLICATES_CODE,
                    cls="issue",
                    total=copies,
                    unit="records",
                    lower_bound=status == "limited",
                    columns=0,
                )
            )
    findings.sort(
        key=lambda item: (item.cls != "error", -item.columns, -item.total, item.code, item.unit)
    )
    return QualityTheme(
        theme=theme,
        state=_state(bool(findings), states),
        findings=findings,
        column_ids=touched,
        incomplete_columns=incomplete,
    )


def build_themes(dataset: DatasetProfile) -> list[QualityTheme]:
    """The five themes, always in the same order, whatever was found. The figures come from
    the findings of every column, not from the capped list of signals."""
    columns = sorted(dataset.columns, key=lambda column: column.position)
    return [
        _completeness(dataset, columns),
        *(_checked(theme, dataset, columns) for theme in _CHECKED_THEMES),
    ]


def build_uses(readings: Sequence[ColumnReading]) -> list[UseGroup]:
    """The uses that have a column, in a fixed order, with their columns."""
    groups = [
        UseGroup(use=use, column_ids=[item.column_id for item in readings if item.use == use])
        for use in USES
    ]
    return [group for group in groups if group.column_ids]
