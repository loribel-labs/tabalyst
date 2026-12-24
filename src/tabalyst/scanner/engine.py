# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Scan engine: consumes reader items, keeps scope and diagnostics.

The engine never tests the source format; readers describe it through stream
items (design section 6).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from tabalyst.scanner.config import ScanConfig
from tabalyst.scanner.detectors.registry import DetectorSet
from tabalyst.scanner.diagnostic_texts import english_limit_text
from tabalyst.scanner.diagnostics import DiagnosticCollector
from tabalyst.scanner.field import StringClassifier
from tabalyst.scanner.models import DatasetResult, FieldResult
from tabalyst.scanner.observations import (
    DatasetOpened,
    Notice,
    Record,
    RecordBatch,
    RecordExcluded,
    StreamItem,
)
from tabalyst.scanner.records import RecordContext
from tabalyst.scanner.structure import DatasetState
from tabalyst.scanner.values import ValueContext


def _reduced_samples(results: list[DatasetResult]) -> int:
    """Fields whose sample, long text sample or samples by length the memory
    budget cut."""
    count = 0
    for result in results:
        for field in result.fields:
            samples = field.values.samples
            long = samples.long_texts
            strata = samples.by_length
            if (
                samples.reason is not None
                or (long is not None and long.requested_k is not None)
                or (strata is not None and strata.requested_max_lengths is not None)
            ):
                count += 1
    return count


def limited_measures(field: FieldResult) -> dict[str, str]:
    """The limited measures of a field, by location, with their reason."""
    # Variant groups are limited only with the raw table today; listed so a
    # later limit of their own cannot be missed.
    measures = {
        "values.cardinality": field.values.cardinality,
        "numeric": field.numeric,
        "normalization.variant_groups": field.normalization.variant_groups,
    }
    return {
        location: measure.reason
        for location, measure in measures.items()
        if measure.status == "limited"
    }


def has_limited_measure(field: FieldResult) -> bool:
    return bool(limited_measures(field))


class ScanEngine:
    def __init__(self, config: ScanConfig, detectors: DetectorSet) -> None:
        self.config = config
        self.strings = StringClassifier(
            config.values.null_markers, config.values.null_markers_case_sensitive
        )
        self.values = ValueContext(config, detectors)
        self.records = RecordContext(config, self.strings)
        self.diagnostics = DiagnosticCollector(config.errors.max_locations)
        self.datasets: dict[str, DatasetState] = {}
        self.records_analyzed = 0
        self.exclusions: Counter[str] = Counter()

    def consume(self, items: Iterable[StreamItem]) -> None:
        datasets = self.datasets
        strings = self.strings
        for item in items:
            if type(item) is RecordBatch:
                datasets[item.dataset].add_batch(item, strings)
                self.records_analyzed += len(item.rows)
            elif type(item) is Record:
                datasets[item.dataset].add_record(item, strings)
                self.records_analyzed += 1
            elif type(item) is DatasetOpened:
                if item.dataset in datasets:
                    raise RuntimeError(f"Dataset {item.dataset!r} opened twice")
                datasets[item.dataset] = DatasetState(
                    item.dataset,
                    item.kind,
                    item.collection_path,
                    item.fields,
                    max_fields=self.config.limits.max_fields,
                    values=self.values,
                    records=self.records,
                )
                if item.container is not None:
                    holder, path = item.container
                    datasets[holder].collections[path] = item.dataset
            elif type(item) is RecordExcluded:
                self.exclusions[item.reason] += 1
                if item.dataset in datasets:
                    datasets[item.dataset].excluded += 1
                self.diagnostics.add(
                    item.code,
                    "error",
                    item.message,
                    dataset=item.dataset,
                    location=item.location.to_dict(),
                )
            elif type(item) is Notice:
                self.diagnostics.add(
                    item.code,
                    item.level,
                    item.message,
                    dataset=item.dataset,
                    location=None if item.location is None else item.location.to_dict(),
                )
            else:
                raise TypeError(f"Unknown stream item: {item!r}")

    @property
    def records_excluded(self) -> int:
        return self.exclusions.total()

    def finalize(self) -> list[DatasetResult]:
        pool = self.values.pool
        trackers = [
            field.values
            for state in self.datasets.values()
            for field in state.fields.values()
            if field.values is not None
        ]
        # The sample budget is spent in field order, whichever process builds
        # the samples afterwards (design 18.10).
        for tracker in trackers:
            tracker.reserve()
        if pool is not None:
            # Workers finalize every field at once, the largest tables first
            # for balance; results are then taken in field order.
            trackers.sort(
                key=lambda tracker: -len(tracker.table)
                if tracker.table is not None
                else 0
            )
            for tracker in trackers:
                tracker.submit()
        results = [
            state.finalize(self.config, self.diagnostics)
            for state in self.datasets.values()
        ]
        limits = self.config.limits
        for state in self.datasets.values():
            if state.paths_limited:
                self.diagnostics.add(
                    "field_limit",
                    "warning",
                    english_limit_text("field_limit", max_fields=limits.max_fields),
                    dataset=state.id,
                    location=state.field_limit_location,
                )
            if state.depth_truncated:
                self.diagnostics.add(
                    "depth_limit",
                    "warning",
                    english_limit_text("depth_limit", max_depth=limits.max_depth),
                    dataset=state.id,
                    location=state.depth_limit_location,
                )
        budget = self.values.budget
        if budget.released:
            self.diagnostics.add(
                "global_budget",
                "warning",
                english_limit_text(
                    "global_budget", max_tracked_values=limits.max_tracked_values
                ),
                count=budget.released,
            )
        reduced = _reduced_samples(results)
        if reduced:
            self.diagnostics.add(
                "sample_budget",
                "warning",
                english_limit_text(
                    "sample_budget",
                    count=reduced,
                    max_sample_memory=limits.max_sample_memory,
                ),
                count=reduced,
            )
        records = self.records.budget
        if records.untracked:
            self.diagnostics.add(
                "record_budget",
                "warning",
                english_limit_text(
                    "record_budget", max_tracked_records=limits.max_tracked_records
                ),
                count=records.untracked,
            )
        for result in results:
            for field in result.fields:
                limited = limited_measures(field)
                if limited:
                    self.diagnostics.add(
                        "measures_limited",
                        "warning",
                        english_limit_text(
                            "measures_limited",
                            field=field.display,
                            measures=", ".join(limited),
                        ),
                        dataset=result.id,
                        field=field.id,
                        count=len(limited),
                        details={"measures": limited},
                    )
        return results
