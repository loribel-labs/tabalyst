# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Elapsed duration distributions (``date_delta``) for Insights Date pages, read from
the second pass of the profile alone.

Pure: no file, no source (``docs/dev/insights/design.md`` 4.5).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from tabalyst.insights_numeric import MAX_DIMENSIONS, number
from tabalyst.scanner.secondpass.models import (
    BinnedHistogram,
    DateDeltaResult,
    DenseHistogram,
)


@dataclass(frozen=True, slots=True)
class DeltaBinRow:
    """One value or class of a ``date_delta`` histogram table."""

    index: int
    low: str
    high: str
    width: str
    count: str
    share: str
    cumulative: str


@dataclass(frozen=True, slots=True)
class DeltaView:
    """One ``date_delta`` pair formatted for HTML tables without JavaScript."""

    title: str
    first: str
    second: str
    unit: str
    accuracy: str
    estimated: bool
    compared: int
    records: int
    dense: bool
    facts: list[tuple[str, str, str]]
    quantiles: list[tuple[str, str]]
    left_out: list[tuple[str, str]]
    rows: list[DeltaBinRow]
    notes: list[str]


def _share(part: int, whole: int, places: int = 1) -> str:
    return f"{100 * part / whole:.{places}f}%" if whole else "0%"


def _delta_num(value: float | None, unit: str) -> str:
    if value is not None and float(value).is_integer():
        return f"{round(value):,}"
    if unit == "days" and value is not None and abs(value) >= 1000:
        return f"{round(value):,}"
    return number(value)


def _resolution_note(column_name: str, resolution: object | None) -> str | None:
    if resolution is None:
        return None
    order = getattr(resolution, "order", None)
    resolved = getattr(resolution, "resolved", None)
    if not order:
        return None
    if resolved:
        return f"Ambiguous dates in {column_name} read as {order} ({resolved:,} resolved)."
    return f"Ambiguous dates in {column_name} read as {order}."


def _delta_bins(
    result: DateDeltaResult,
) -> tuple[bool, list[tuple[float, float, int]]]:
    histogram = result.histogram
    if histogram is None:
        return False, []
    if isinstance(histogram, DenseHistogram):
        return True, [(float(item.value), float(item.value + 1), item.count) for item in histogram.values]
    assert isinstance(histogram, BinnedHistogram)
    return False, [
        (float(histogram.edges[i]), float(histogram.edges[i + 1]), int(histogram.counts[i]))
        for i in range(min(len(histogram.counts), len(histogram.edges) - 1))
    ]


def delta_views(
    entries: Sequence[tuple[DateDeltaResult, str, str, bool]],
) -> tuple[list[DeltaView], list[dict[str, object]]]:
    """Build table views and passive chart payloads for ``date_delta`` pairs.

    Each entry is ``(result, first_name, second_name, is_first)`` where ``is_first`` is
    ``True`` when the current date column is ``first`` (``second - first``). Hidden
    columns have already been excluded by the caller.
    """
    ranked = sorted(
        entries,
        key=lambda entry: (not entry[3], -entry[0].compared, entry[1].casefold(), entry[2].casefold()),
    )[:MAX_DIMENSIONS]
    views: list[DeltaView] = []
    payload: list[dict[str, object]] = []
    for result, first_name, second_name, _ in ranked:
        title = f"{first_name} -> {second_name}"
        unit = result.unit
        estimated = result.accuracy == "exact_counts"
        dense, bins = _delta_bins(result)
        total = sum(count for _, _, count in bins)
        cumulative = 0
        rows: list[DeltaBinRow] = []
        json_bins: list[list[float | int]] = []
        for index, (low, high, count) in enumerate(bins, start=1):
            cumulative += count
            share_pct = round(100 * count / total, 2) if total else 0.0
            cum_pct = round(100 * cumulative / total, 2) if total else 0.0
            rows.append(
                DeltaBinRow(
                    index=index,
                    low=_delta_num(low, unit),
                    high=_delta_num(high, unit),
                    width=_delta_num(high - low, unit),
                    count=f"{count:,}",
                    share=_share(count, total, 2),
                    cumulative=_share(cumulative, total, 2),
                )
            )
            json_bins.append([low, high, count, share_pct, cum_pct])

        quantiles = [
            (
                f"P{round(item.level * 100):02d}",
                f"{_delta_num(float(item.value), unit)} {unit}"
                if item.lower is None or item.upper is None
                else f"{_delta_num(float(item.value), unit)} {unit} [{_delta_num(float(item.lower), unit)}, {_delta_num(float(item.upper), unit)}]",
            )
            for item in result.quantiles
        ]
        p50 = next((item for item in result.quantiles if abs(item.level - 0.5) < 1e-6), None)
        p25 = next((item for item in result.quantiles if abs(item.level - 0.25) < 1e-6), None)
        p75 = next((item for item in result.quantiles if abs(item.level - 0.75) < 1e-6), None)

        facts: list[tuple[str, str, str]] = [
            (
                "Compared",
                f"{result.compared:,}",
                f"of {result.records:,} ({_share(result.compared, result.records)})",
            ),
            ("Negative (< 0)", f"{result.negative:,}", _share(result.negative, result.compared)),
            ("Zero (= 0)", f"{result.zero:,}", _share(result.zero, result.compared)),
            ("Positive (> 0)", f"{result.positive:,}", _share(result.positive, result.compared)),
        ]
        marks: dict[str, object] = {}
        if result.numeric is not None:
            num = result.numeric
            facts.append(
                (
                    "Mean",
                    f"{_delta_num(float(num.mean), unit)} {unit}",
                    f"std {_delta_num(float(num.population_std), unit)}",
                )
            )
            if p50 is not None:
                facts.append(
                    (
                        "Median (est.)" if p50.accuracy == "estimated" else "Median",
                        f"{_delta_num(float(p50.value), unit)} {unit}",
                        "estimated" if p50.accuracy == "estimated" else "exact",
                    )
                )
            facts.append(
                (
                    "Range",
                    f"{_delta_num(float(num.min), unit)} to {_delta_num(float(num.max), unit)}",
                    unit,
                )
            )
            marks = {
                "min": float(num.min),
                "max": float(num.max),
                "mean": float(num.mean),
                "median": None if p50 is None else float(p50.value),
                "q1": None if p25 is None else float(p25.value),
                "q3": None if p75 is None else float(p75.value),
            }

        excluded = result.excluded
        left_out = [
            (label, f"{count:,}")
            for label, count in (
                ("Rows missing a date", excluded.missing),
                ("Values that are not dates", excluded.not_a_date),
                ("Ambiguous dates, not placed", excluded.ambiguous),
                ("Different date kinds", excluded.other_kind),
            )
            if count
        ]
        notes: list[str] = []
        if estimated:
            notes.append("Distinct deltas exceeded max_values; counts are exact and quantiles are estimated from the grid.")
        for note in (
            _resolution_note(first_name, result.resolution_first),
            _resolution_note(second_name, result.resolution_second),
        ):
            if note:
                notes.append(note)

        views.append(
            DeltaView(
                title=title,
                first=first_name,
                second=second_name,
                unit=unit,
                accuracy=result.accuracy,
                estimated=estimated,
                compared=result.compared,
                records=result.records,
                dense=dense,
                facts=facts,
                quantiles=quantiles,
                left_out=left_out,
                rows=rows,
                notes=notes,
            )
        )
        payload.append(
            {
                "title": title,
                "first": first_name,
                "second": second_name,
                "unit": unit,
                "accuracy": result.accuracy,
                "estimated": estimated,
                "compared": result.compared,
                "records": result.records,
                "negative": result.negative,
                "zero": result.zero,
                "positive": result.positive,
                "facts": [list(item) for item in facts],
                "dense": dense,
                "bins": json_bins,
                "marks": marks,
            }
        )
    return views, payload
