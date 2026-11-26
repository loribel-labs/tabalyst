# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The time section of an Insights date column page: records per period, the other date
columns of the dataset to compare with, and the records shared with numeric columns.

Pure: read from the second pass of the profile alone (``docs/dev/insights/design.md`` 4.5).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tabalyst.insights_timeline import Timeline, timeline_views
from tabalyst.models import ReportProfile
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.secondpass.models import (
    DateStatsResult,
    MissingMatrixResult,
    PeriodCounts,
)

# Periods the table lists; the chart draws every one of them.
MAX_PERIODS = 600
_HIDDEN = {"mask", "hide"}


@dataclass(frozen=True, slots=True)
class DateDashboard:
    """What the time section of a date column prints and draws."""

    granularity: str
    first: str
    last: str
    facts: list[tuple[str, str]]
    periods: list[tuple[str, str]]
    more: int
    together: list[tuple[str, list[tuple[str, str]]]]
    others: list[str]
    data: dict[str, object] = field(default_factory=dict)
    timelines: list[Timeline] = field(default_factory=list)


def _series(display: str, result: PeriodCounts) -> dict[str, object]:
    return {
        "display": display,
        "granularity": result.granularity,
        "periods": [[p.period, p.count] for p in result.periods],
    }


def date_dashboard(
    profile: ReportProfile, dataset: DatasetView, column: ColumnView
) -> DateDashboard | None:
    """The time section of ``column``, or ``None`` when the second pass placed none of
    its dates in periods or the column hides its values. The other date columns of the
    dataset come as unselected series; numeric columns it shares records with are listed
    with the exact counts of the missing matrix."""
    own = column.deep.periods
    deep = profile.analyses.deep if profile.analyses is not None else None
    if own is None or deep is None or column.exposure in _HIDDEN:
        return None
    by_id = {other.id: other for other in dataset.columns}
    others: list[tuple[str, PeriodCounts]] = []
    matrix: MissingMatrixResult | None = None
    dated: list[tuple[DateStatsResult, str, str]] = []
    for item in deep.analyses:
        if item.dataset != dataset.id or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        result = item.result
        if isinstance(result, PeriodCounts) and item.field != column.id:
            if by_id[item.field].exposure not in _HIDDEN:
                others.append((item.display, result))
        elif isinstance(result, MissingMatrixResult) and item.field == column.id:
            matrix = result
        elif (
            isinstance(result, DateStatsResult)
            and item.field == column.id
            and item.partner is not None
            and item.partner in by_id
            and by_id[item.partner].exposure not in _HIDDEN
        ):
            dated.append((result, item.partner, by_id[item.partner].name))
    together: list[tuple[str, list[tuple[str, str]]]] = []
    if matrix is not None:
        for partner in matrix.listed:
            other = by_id.get(partner.field)
            if other is None or other.deep.histogram is None or other.exposure in _HIDDEN:
                continue
            present = matrix.records - matrix.missing
            both = present - partner.missing + partner.both
            together.append(
                (
                    partner.display,
                    [
                        ("Date and number present", f"{both:,}"),
                        ("Date without number", f"{present - both:,}"),
                        ("Number without date", f"{matrix.records - partner.missing - both:,}"),
                        ("Neither", f"{partner.both:,}"),
                    ],
                )
            )
    facts = [
        ("Dates placed", f"{own.count:,}"),
        ("First", own.first),
        ("Last", own.last),
        ("Periods", f"{len(own.periods):,}"),
    ]
    if own.ambiguous:
        facts.append(("Ambiguous, not placed", f"{own.ambiguous:,}"))
    if own.unplaced:
        facts.append(("Not a date, not placed", f"{own.unplaced:,}"))
    timelines, timeline_data = timeline_views(dated)
    return DateDashboard(
        granularity=own.granularity,
        first=own.first,
        last=own.last,
        facts=facts,
        periods=[(p.period, f"{p.count:,}") for p in own.periods[:MAX_PERIODS]],
        more=max(0, len(own.periods) - MAX_PERIODS),
        together=together,
        others=[display for display, _ in others],
        data={
            "name": column.name,
            "series": [
                _series(column.name, own),
                *(_series(display, result) for display, result in others),
            ],
            "timelines": timeline_data,
        },
        timelines=timelines,
    )
