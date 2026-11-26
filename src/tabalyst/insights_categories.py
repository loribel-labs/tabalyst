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

from tabalyst.insights_numeric import Dimension, dimension_views
from tabalyst.models import ReportProfile
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.secondpass.models import StatsResult

_HIDDEN = {"mask", "hide"}


@dataclass(frozen=True, slots=True)
class CategoryDashboard:
    """What the By category section of a category column prints and draws."""

    dimensions: list[Dimension]
    data: dict[str, object] = field(default_factory=dict)


def category_dashboard(
    profile: ReportProfile, dataset: DatasetView, column: ColumnView
) -> CategoryDashboard | None:
    """The numeric columns of the dataset by the values of ``column``, or ``None`` when
    the second pass crossed none or the column hides its values. A numeric column that
    hides its values is left out."""
    deep = profile.analyses.deep if profile.analyses is not None else None
    if deep is None or column.exposure in _HIDDEN:
        return None
    by_id = {other.id: other for other in dataset.columns}
    entries: list[tuple[StatsResult, str, str]] = []
    for item in deep.analyses:
        if item.dataset != dataset.id or item.field != column.id or item.partner is None:
            continue
        if item.status not in ("complete", "limited") or not isinstance(item.result, StatsResult):
            continue
        partner = by_id.get(item.partner)
        if partner is None or partner.exposure in _HIDDEN:
            continue
        entries.append((item.result, partner.id, partner.name))
    if not entries:
        return None
    dimensions, payload = dimension_views(
        entries, lambda other: by_id[other].field if other in by_id else None
    )
    return CategoryDashboard(
        dimensions=dimensions, data={"name": column.name, "dimensions": payload}
    )
