# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Grouped temporal distributions (``grouped_periods``) for Insights Date and Category
pages, read from the second pass of the profile alone.

Pure: no file, no source (``docs/dev/insights/design.md`` 4.5 and 4.6).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from tabalyst.i18n import gettext, num, word
from tabalyst.insights_numeric import MAX_DIMENSIONS, natural_order
from tabalyst.report_labels import TABLE_REASONS
from tabalyst.scanner.secondpass.models import (
    GroupedPeriodCounts,
    GroupedPeriodSeries,
    TableClass,
)

# Period rows listed in HTML tables; the chart keeps every period.
MAX_PERIODS = 600


@dataclass(frozen=True, slots=True)
class GroupedTimeCategory:
    """One category class of a ``grouped_periods`` pair."""

    label: str
    kind: str
    total: str
    share: str


@dataclass(frozen=True, slots=True)
class GroupedTimePeriodRow:
    """One period row in the accessible HTML matrix table."""

    period: str
    total: str
    counts: list[str]


@dataclass(frozen=True, slots=True)
class GroupedTimeView:
    """A ``grouped_periods`` pair formatted for HTML tables without JavaScript."""

    field: str
    display: str
    granularity: str
    first: str | None
    last: str | None
    counted: int
    rows: int
    cramers_v: str
    corrected_v: str
    association_note: str
    left_out: list[tuple[str, str]]
    categories: list[GroupedTimeCategory]
    periods: list[GroupedTimePeriodRow]
    total_periods: int
    more: int


def _association_text(result: GroupedPeriodCounts) -> tuple[str, str, str]:
    found = result.association
    if not found.defined or found.cramers_v is None:
        why = word(TABLE_REASONS, found.reason or "undefined")
        return "-", "-", why
    cramers = num(found.cramers_v, ".3f")
    corrected = "-" if found.corrected is None else num(found.corrected, ".3f")
    note = "" if found.stable is not False else gettext("low expected counts")
    return cramers, corrected, note


def _sort_key(entry: tuple[GroupedPeriodCounts, str, str]) -> tuple[float, float, int, str]:
    result, _, other_name = entry
    found = result.association
    corrected = -1.0 if found.corrected is None else found.corrected
    cramers = -1.0 if found.cramers_v is None else found.cramers_v
    return (-corrected, -cramers, -result.counted, other_name.casefold())


def grouped_time_views(
    entries: Sequence[tuple[GroupedPeriodCounts, str, str]],
) -> tuple[list[GroupedTimeView], list[dict[str, object]]]:
    """Build table views and passive chart payloads for ``grouped_periods`` pairs.

    Each entry is ``(result, other_id, other_name)`` where ``other`` is the category
    column on a date page or the date column on a category page. Hidden columns have
    already been excluded by the caller.
    """
    ranked = sorted(entries, key=_sort_key)[:MAX_DIMENSIONS]
    views: list[GroupedTimeView] = []
    payload: list[dict[str, object]] = []
    for result, other_id, other_name in ranked:
        paired: list[tuple[TableClass, GroupedPeriodSeries]] = [
            (item, series)
            for item, series in zip(result.categories.classes, result.series, strict=False)
            if series.total > 0
        ]
        ordered = natural_order(
            paired,
            lambda pair: pair[0].label,
            lambda pair: pair[0].kind == "value",
        )
        excluded = result.excluded
        left_out = [
            (label, num(count))
            for label, count in (
                (gettext("Rows without a date"), excluded.date_missing),
                (gettext("Rows without a category"), excluded.category_missing),
                (gettext("Rows with neither"), excluded.both_missing),
                (gettext("Ambiguous dates, not placed"), excluded.ambiguous),
                (gettext("Values that are not dates"), excluded.unplaced),
            )
            if count
        ]
        cramers, corrected, assoc_note = _association_text(result)
        period_totals = [
            sum(series.counts[idx] for _, series in ordered)
            for idx in range(len(result.periods))
        ]
        shown_periods = result.periods[:MAX_PERIODS]
        period_rows = [
            GroupedTimePeriodRow(
                period=period,
                total=num(period_totals[idx]),
                counts=[num(series.counts[idx]) for _, series in ordered],
            )
            for idx, period in enumerate(shown_periods)
        ]
        views.append(
            GroupedTimeView(
                field=other_id,
                display=other_name,
                granularity=result.granularity,
                first=result.first,
                last=result.last,
                counted=result.counted,
                rows=result.rows,
                cramers_v=cramers,
                corrected_v=corrected,
                association_note=assoc_note,
                left_out=left_out,
                categories=[
                    GroupedTimeCategory(
                        label=item.label,
                        kind=item.kind,
                        total=num(series.total),
                        share=num(series.total / result.counted, ".1%")
                        if result.counted
                        else num(0, ".0%"),
                    )
                    for item, series in ordered
                ],
                periods=period_rows,
                total_periods=len(result.periods),
                more=max(0, len(result.periods) - MAX_PERIODS),
            )
        )
        payload.append(
            {
                "display": other_name,
                "date_display": result.date_display,
                "category_display": result.categories.display,
                "granularity": result.granularity,
                "counted": result.counted,
                "rows": result.rows,
                "cramers_v": result.association.cramers_v,
                "corrected_v": result.association.corrected,
                "association_defined": result.association.defined,
                "association_note": assoc_note,
                "periods": list(result.periods),
                "totals": period_totals,
                "series": [
                    {
                        "label": item.label,
                        "kind": item.kind,
                        "total": series.total,
                        "share": round(100 * series.total / result.counted, 1)
                        if result.counted
                        else 0.0,
                        "counts": list(series.counts),
                    }
                    for item, series in ordered
                ],
            }
        )
    return views, payload
