# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Accumulator of a date column counted by period and category (design 20.47).

The date is coded once per batch by ``DateCoder`` in a shared ``CodeFeed`` and
the category once by ``CategoryCoder`` in its own ``CodeFeed``, whatever the
number of analyses that read them. Each pair keeps a sparse dictionary of
non-empty period buckets, each holding one integer counter per category class.
"""

from __future__ import annotations

from tabalyst.scanner.crosstab import association
from tabalyst.scanner.features import MISSING, Coder
from tabalyst.scanner.models import FieldResult
from tabalyst.scanner.secondpass.accumulators import ScanMismatch
from tabalyst.scanner.secondpass.crosstab import CodeFeed, axis
from tabalyst.scanner.secondpass.datestats import (
    AMBIGUOUS,
    day_label,
    decode_day,
)
from tabalyst.scanner.secondpass.models import (
    DateResolution,
    GroupedPeriodCounts,
    GroupedPeriodSeries,
    GroupedTemporalExclusions,
    TableAssociation,
)
from tabalyst.scanner.secondpass.parts import month_label


class GroupedTemporalAccumulator:
    """Exact counts of one date column by period and category, over the rows
    where both have a valid value, and the rows left out (design 20.47)."""

    def __init__(
        self,
        first: CodeFeed,
        second: CodeFeed,
        *,
        temporal_kind: str,
        granularity: str,
    ) -> None:
        self.first = first
        self.second = second
        self.temporal_kind = temporal_kind
        self.granularity = granularity
        self.num_classes = len(second.coder.classes)
        self.periods: dict[int, list[int]] = {}
        self.failure: str | None = None
        self.rows = 0
        self.date_present = 0
        self.category_present = 0
        self.placed = 0
        self.counted = 0
        self.date_missing = 0
        self.category_missing = 0
        self.both_missing = 0
        self.ambiguous = 0
        self.unplaced = 0

    def _label(self, key: int) -> str:
        if self.granularity == "day":
            return day_label(key)
        if self.granularity == "month":
            return month_label(key)
        return f"{key:04d}"

    def add(self, date_codes: list[int], category_codes: list[int]) -> None:
        """Account for aligned rows of the date and the category."""
        total = len(date_codes)
        self.rows += total
        self.date_present += total - date_codes.count(MISSING)
        self.category_present += total - category_codes.count(MISSING)
        periods = self.periods
        width = self.num_classes
        slot_index = 0 if self.granularity == "day" else 1 if self.granularity == "month" else 2
        for d_code, c_code in zip(date_codes, category_codes, strict=True):
            if d_code >= 0:
                self.placed += 1
                if c_code < 0:
                    self.category_missing += 1
                    continue
                key = decode_day(d_code)[slot_index]
                bucket = periods.get(key)
                if bucket is None:
                    bucket = periods[key] = [0] * width
                bucket[c_code] += 1
                self.counted += 1
            elif d_code == MISSING:
                if c_code < 0:
                    self.both_missing += 1
                else:
                    self.date_missing += 1
            elif d_code == AMBIGUOUS:
                self.ambiguous += 1
            else:
                self.unplaced += 1

    def check(self, date_field: FieldResult, category_field: FieldResult) -> int:
        """Verify read counts against the Scan and return resolved ambiguous dates."""
        if self.date_present != date_field.values.count:
            raise ScanMismatch(
                f"the date column holds {self.date_present} values, "
                f"the scan counted {date_field.values.count}"
            )
        if self.category_present != category_field.values.count:
            raise ScanMismatch(
                f"the category column holds {self.category_present} values, "
                f"the scan counted {category_field.values.count}"
            )
        stats = date_field.temporal.value if date_field.temporal.status == "complete" else None
        if stats is None or len(stats.kinds) != 1:
            raise ScanMismatch("the scan has no single temporal kind for the field")
        order = self.first.coder.order  # type: ignore[attr-defined]
        resolved = stats.ambiguous if order else 0
        if self.placed != stats.kinds[0].count + resolved:
            raise ScanMismatch(
                f"dates: the second pass found {self.placed}, "
                f"the scan {stats.kinds[0].count + resolved}"
            )
        if self.ambiguous != stats.ambiguous - resolved:
            raise ScanMismatch(
                f"ambiguous dates: the second pass found {self.ambiguous}, "
                f"the scan {stats.ambiguous - resolved}"
            )
        excluded_total = (
            self.date_missing
            + self.category_missing
            + self.both_missing
            + self.ambiguous
            + self.unplaced
        )
        if self.counted + excluded_total != self.rows:
            raise ScanMismatch("the counts of the groups do not add up to the rows read")
        return resolved

    def result(
        self, source: str, date_field: FieldResult, category_field: FieldResult
    ) -> GroupedPeriodCounts:
        """Return the period-by-category distribution, checked against the Scan."""
        from tabalyst.scanner.planner.facts import date_evidence

        self.check(date_field, category_field)
        keys = sorted(self.periods)
        period_labels = [self._label(key) for key in keys]
        series: list[GroupedPeriodSeries] = []
        for index in range(self.num_classes):
            counts = [self.periods[key][index] for key in keys]
            series.append(GroupedPeriodSeries(total=sum(counts), counts=counts))
        if sum(item.total for item in series) != self.counted:
            raise ScanMismatch("the series totals do not add up to the counted rows")
        # Named categories only (exclude the trailing ``other`` class) for Cramér's V.
        named_table = [item.counts for item in series[:-1]]
        found = association(named_table)
        coder: Coder = self.second.coder
        order = self.first.coder.order  # type: ignore[attr-defined]
        return GroupedPeriodCounts(
            source=source,  # type: ignore[arg-type]
            temporal_kind=self.temporal_kind,  # type: ignore[arg-type]
            granularity=self.granularity,  # type: ignore[arg-type]
            date=date_field.id,
            date_display=date_field.display,
            categories=axis(category_field, coder),
            rows=self.rows,
            counted=self.counted,
            excluded=GroupedTemporalExclusions(
                date_missing=self.date_missing,
                category_missing=self.category_missing,
                both_missing=self.both_missing,
                ambiguous=self.ambiguous,
                unplaced=self.unplaced,
            ),
            first=period_labels[0] if period_labels else None,
            last=period_labels[-1] if period_labels else None,
            periods=period_labels,
            series=series,
            association=TableAssociation(
                defined=found.corrected is not None,
                n=found.n,
                effective_categories=found.effective_rows,
                effective_classes=found.effective_columns,
                chi_square=found.chi_square,
                degrees=found.degrees,
                cramers_v=found.cramers_v,
                corrected=found.corrected,
                low_share=found.low_share,
                stable=found.stable,
                sparse=found.sparse,
                reason=found.reason,
            ),
            resolution=(
                DateResolution(order=order, evidence=date_evidence(date_field))  # type: ignore[arg-type]
                if order
                else None
            ),
        )
