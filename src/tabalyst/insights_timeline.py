# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numbers of a column by part of a date on an Insights page: by month (or year),
year, day of the week and hour, read from the ``date_stats`` results of the profile.

Pure: no file, no source (``docs/dev/insights/design.md`` 4.4 and 4.5). The years of a
month result are merged here, at render time, as the design of the analysis says.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from tabalyst.i18n import N_, gettext, num
from tabalyst.insights_numeric import MAX_DIMENSIONS, number
from tabalyst.report_labels import WEEKDAYS
from tabalyst.scanner.secondpass.models import DateStatsResult, MomentSummary

VIEW_TITLES = {
    "period": N_("By month"),
    "year": N_("By year"),
    "weekday": N_("By day of the week"),
    "hour": N_("By hour"),
}


@dataclass(frozen=True, slots=True)
class TimeRow:
    """The numbers of one period, day or hour, as a table prints them."""

    label: str
    rows: str
    count: str
    share: str
    total: str
    mean: str
    low: str
    high: str


@dataclass(frozen=True, slots=True)
class TimeTable:
    """One grouping of a pair: its key, its title and its rows."""

    key: str
    title: str
    rows: list[TimeRow]


@dataclass(frozen=True, slots=True)
class Timeline:
    """A pair of a date column and a numeric column: the column the page crosses with
    its own, what the periods and the days explain, the rows left out and the tables."""

    field: str
    display: str
    counted: int
    rows: int
    eta_period: str
    eta_weekday: str
    left_out: list[tuple[str, str]]
    tables: list[TimeTable]


@dataclass(frozen=True, slots=True)
class _Group:
    label: str
    rows: int
    count: int
    sum: float | None
    mean: float | None
    min: float | None
    max: float | None


def _group(label: str, item: MomentSummary) -> _Group:
    return _Group(
        label=label,
        rows=item.rows,
        count=item.count,
        sum=item.sum,
        mean=item.mean,
        min=None if item.min is None else float(item.min),
        max=None if item.max is None else float(item.max),
    )


def years_of(result: DateStatsResult) -> list[_Group]:
    """The years of a month result: counts and extremes exact, the sum by ``fsum`` of
    the sums of the months, so within float64 rounding of a single pass."""
    by_year: dict[str, list[MomentSummary]] = {}
    for item in result.periods:
        by_year.setdefault(item.period[:4], []).append(item)
    years: list[_Group] = []
    for year, months in sorted(by_year.items()):
        filled = [month for month in months if month.count]
        count = sum(month.count for month in filled)
        total = math.fsum(month.sum or 0.0 for month in filled) if filled else None
        years.append(
            _Group(
                label=year,
                rows=sum(month.rows for month in months),
                count=count,
                sum=total,
                mean=None if total is None or not count else total / count,
                min=min(float(m.min) for m in filled if m.min is not None) if filled else None,
                max=max(float(m.max) for m in filled if m.max is not None) if filled else None,
            )
        )
    return years


def _views(result: DateStatsResult) -> list[tuple[str, str, list[_Group]]]:
    """The groupings a result offers, each with its key and title."""
    views: list[tuple[str, list[_Group]]] = []
    if result.periods:
        views.append(("period", [_group(item.period, item) for item in result.periods]))
        if result.granularity == "month":
            views.append(("year", years_of(result)))
    if result.weekdays:
        views.append(
            ("weekday", [_group(gettext(WEEKDAYS[item.value]), item) for item in result.weekdays])
        )
    if result.hours:
        views.append(("hour", [_group(f"{item.value:02d}h", item) for item in result.hours]))
    by_year = result.granularity == "year"
    return [
        (key, gettext("By year") if key == "period" and by_year else gettext(VIEW_TITLES[key]), groups)
        for key, groups in views
    ]


def _ratio(value: float | None) -> str:
    return "-" if value is None else num(value, ".1%")


def timeline_views(
    entries: Sequence[tuple[DateStatsResult, str, str]],
) -> tuple[list[Timeline], list[dict[str, object]]]:
    """The ``date_stats`` results as timelines of the page, the ones whose periods
    explain most of the variance first. Each entry is a result with the id and the name
    of the column the page crosses with its own: the date column on a numeric page, the
    numeric column on a date page. The caller has dropped the hidden ones."""
    ranked = sorted(entries, key=lambda entry: -(entry[0].by_period.eta_squared or 0.0))[
        :MAX_DIMENSIONS
    ]
    timelines: list[Timeline] = []
    payload: list[dict[str, object]] = []
    for result, other_id, other_name in ranked:
        views = _views(result)
        excluded = result.excluded
        left_out = [
            (label, num(count))
            for label, count in (
                (gettext("Rows without a date"), excluded.date_missing),
                (gettext("Rows without a number"), excluded.value_missing),
                (gettext("Rows with neither"), excluded.both_missing),
                (gettext("Ambiguous dates, not placed"), excluded.ambiguous),
                (gettext("Values that are not dates"), excluded.unplaced),
            )
            if count
        ]
        weekday = result.by_weekday
        timelines.append(
            Timeline(
                field=other_id,
                display=other_name,
                counted=result.counted,
                rows=result.rows,
                eta_period=_ratio(result.by_period.eta_squared),
                eta_weekday="-" if weekday is None else _ratio(weekday.eta_squared),
                left_out=left_out,
                tables=[
                    TimeTable(
                        key=key,
                        title=title,
                        rows=[
                            TimeRow(
                                label=group.label,
                                rows=num(group.rows),
                                count=num(group.count),
                                share=(
                                    num(group.count / result.counted, ".1%")
                                    if result.counted
                                    else num(0, ".0%")
                                ),
                                total=number(group.sum),
                                mean=number(group.mean),
                                low=number(group.min),
                                high=number(group.max),
                            )
                            for group in groups
                        ],
                    )
                    for key, title, groups in views
                ],
            )
        )
        payload.append(
            {
                "display": other_name,
                "granularity": result.granularity,
                "counted": result.counted,
                "views": [
                    {
                        "key": key,
                        "title": title,
                        "rows": [
                            [g.label, g.count, g.sum, g.mean, g.min, g.max] for g in groups
                        ],
                    }
                    for key, title, groups in views
                ],
            }
        )
    return timelines, payload
