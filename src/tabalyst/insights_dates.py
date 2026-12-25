# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The time section of an Insights date column page: records per period, the other date
columns of the dataset to compare with, and the records shared with numeric columns.

Pure: read from the second pass of the profile alone (``docs/dev/insights/design.md`` 4.5).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tabalyst.i18n import gettext, num
from tabalyst.insights_deltas import DeltaView, delta_views
from tabalyst.insights_grouped_time import (
    MAX_PERIODS,
    GroupedTimeView,
    grouped_time_views,
)
from tabalyst.insights_timeline import Timeline, timeline_views
from tabalyst.models import ReportProfile
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.secondpass.models import (
    DateDeltaResult,
    DateStatsResult,
    GroupedPeriodCounts,
    MissingMatrixResult,
    PeriodCounts,
)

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
    grouped_times: list[GroupedTimeView] = field(default_factory=list)
    deltas: list[DeltaView] = field(default_factory=list)
    has_periods: bool = True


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
    its dates in periods and found no temporal pair, or the column hides its values. The
    other date columns of the dataset come as unselected series; numeric columns it shares
    records with are listed with the exact counts of the missing matrix."""
    own = column.deep.periods
    deep = profile.analyses.deep if profile.analyses is not None else None
    if deep is None or column.exposure in _HIDDEN:
        return None
    by_id = {other.id: other for other in dataset.columns}
    others: list[tuple[str, PeriodCounts]] = []
    matrix: MissingMatrixResult | None = None
    dated: list[tuple[DateStatsResult, str, str]] = []
    grouped: list[tuple[GroupedPeriodCounts, str, str]] = []
    delta_entries: list[tuple[DateDeltaResult, str, str, bool]] = []
    for item in deep.analyses:
        if item.dataset != dataset.id or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        result = item.result
        if isinstance(result, PeriodCounts) and item.field != column.id:
            if item.field in by_id and by_id[item.field].exposure not in _HIDDEN:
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
        elif (
            isinstance(result, GroupedPeriodCounts)
            and item.field == column.id
            and item.partner is not None
            and item.partner in by_id
            and by_id[item.partner].exposure not in _HIDDEN
        ):
            grouped.append((result, item.partner, by_id[item.partner].name))
        elif (
            isinstance(result, DateDeltaResult)
            and (item.field == column.id or item.partner == column.id)
            and item.partner is not None
            and item.field in by_id
            and item.partner in by_id
            and by_id[item.field].exposure not in _HIDDEN
            and by_id[item.partner].exposure not in _HIDDEN
        ):
            delta_entries.append(
                (
                    result,
                    by_id[item.field].name,
                    by_id[item.partner].name,
                    item.field == column.id,
                )
            )
    if own is None and not dated and not grouped and not delta_entries:
        return None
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
                        (gettext("Date and number present"), num(both)),
                        (gettext("Date without number"), num(present - both)),
                        (gettext("Number without date"), num(matrix.records - partner.missing - both)),
                        (gettext("Neither"), num(partner.both)),
                    ],
                )
            )
    facts: list[tuple[str, str]] = []
    series_payload: list[dict[str, object]] = []
    if own is not None:
        facts = [
            (gettext("Dates placed"), num(own.count)),
            (gettext("First"), own.first),
            (gettext("Last"), own.last),
            (gettext("Periods"), num(len(own.periods))),
        ]
        if own.ambiguous:
            facts.append((gettext("Ambiguous, not placed"), num(own.ambiguous)))
        if own.unplaced:
            facts.append((gettext("Not a date, not placed"), num(own.unplaced)))
        series_payload = [
            _series(column.name, own),
            *(_series(display, result) for display, result in others),
        ]
    timelines, timeline_data = timeline_views(dated)
    grouped_views, grouped_data = grouped_time_views(grouped)
    deltas, delta_data = delta_views(delta_entries)
    return DateDashboard(
        granularity=own.granularity if own is not None else "",
        first=own.first if own is not None else "",
        last=own.last if own is not None else "",
        facts=facts,
        periods=[(p.period, num(p.count)) for p in own.periods[:MAX_PERIODS]]
        if own is not None
        else [],
        more=max(0, len(own.periods) - MAX_PERIODS) if own is not None else 0,
        together=together,
        others=[display for display, _ in others] if own is not None else [],
        data={
            "name": column.name,
            "series": series_payload,
            "timelines": timeline_data,
            "grouped_times": grouped_data,
            "deltas": delta_data,
        },
        timelines=timelines,
        grouped_times=grouped_views,
        deltas=deltas,
        has_periods=own is not None,
    )
