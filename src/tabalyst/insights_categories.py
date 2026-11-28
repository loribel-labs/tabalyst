# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The By category section of an Insights category column page: the numeric columns of
the dataset described for each value of this column.

Pure: read from the ``category_stats`` results of the second pass alone
(``docs/dev/insights/design.md`` 4.6). The page crosses its own column, the category,
with every numeric column; ``insights_numeric`` does the reverse.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tabalyst.insights_grouped_time import GroupedTimeView, grouped_time_views
from tabalyst.insights_numeric import Dimension, dimension_views
from tabalyst.models import ReportProfile
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.secondpass.models import GroupedPeriodCounts, StatsResult

_HIDDEN = {"mask", "hide"}


@dataclass(frozen=True, slots=True)
class CategoryDashboard:
    """What the By category section of a category column prints and draws."""

    dimensions: list[Dimension]
    grouped_times: list[GroupedTimeView] = field(default_factory=list)
    data: dict[str, object] = field(default_factory=dict)


def category_dashboard(
    profile: ReportProfile, dataset: DatasetView, column: ColumnView
) -> CategoryDashboard | None:
    """The numeric columns and temporal series of the dataset by the values of ``column``,
    or ``None`` when the second pass crossed none or the column hides its values. A
    partner column that hides its values is left out."""
    deep = profile.analyses.deep if profile.analyses is not None else None
    if deep is None or column.exposure in _HIDDEN:
        return None
    by_id = {other.id: other for other in dataset.columns}
    entries: list[tuple[StatsResult, str, str]] = []
    grouped_entries: list[tuple[GroupedPeriodCounts, str, str]] = []
    for item in deep.analyses:
        if item.dataset != dataset.id or item.status not in ("complete", "limited"):
            continue
        if isinstance(item.result, StatsResult) and item.field == column.id and item.partner is not None:
            partner = by_id.get(item.partner)
            if partner is not None and partner.exposure not in _HIDDEN:
                entries.append((item.result, partner.id, partner.name))
        elif (
            isinstance(item.result, GroupedPeriodCounts)
            and item.partner == column.id
        ):
            date_col = by_id.get(item.field)
            if date_col is not None and date_col.exposure not in _HIDDEN:
                grouped_entries.append((item.result, date_col.id, date_col.name))
    if not entries and not grouped_entries:
        return None
    dimensions, payload = (
        dimension_views(entries, lambda other: by_id[other].field if other in by_id else None)
        if entries
        else ([], [])
    )
    grouped_times, grouped_payload = (
        grouped_time_views(grouped_entries) if grouped_entries else ([], [])
    )
    return CategoryDashboard(
        dimensions=dimensions,
        grouped_times=grouped_times,
        data={
            "name": column.name,
            "dimensions": payload,
            "grouped_times": grouped_payload,
        },
    )
