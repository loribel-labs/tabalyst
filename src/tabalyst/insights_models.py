# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Serializable models for ``DatasetProfile.insights_summary`` (Report revision 9).

Codes, identifiers, counts and normalized salience scores only; never
natural-language sentences (contract ``docs/dev/report/insights-section.md``).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from tabalyst.result_model import ResultModel

InsightSummaryStatus = Literal["complete", "empty", "unavailable"]
InsightSummaryScope = Literal["dataset", "both"]
InsightSummaryAccuracy = Literal[
    "exact", "estimated", "sample", "at_least", "fingerprint"
]
InsightFamily = Literal[
    "measures",
    "shape",
    "parts",
    "residuals",
    "duplicates",
    "categories",
    "drift",
    "missing",
    "structure",
    "texts",
    "forms",
]
InsightSummaryMetricCode = Literal[
    "missing_record_share",
    "variant_share",
    "epsilon_squared",
    "eta_squared",
    "undefined",
    "cramers_v",
    "outlier_share",
    "residual_share",
    "redundant_share",
    "unparsed_or_mixed_share",
    "invalid_or_ambiguous_share",
    "multiline_or_digit_share",
    "mask_diversity",
    "array_variation",
]


class InsightFamilyCount(ResultModel):
    """Per-family counts and peak salience across report-eligible insights."""

    family: InsightFamily
    count: int
    featured_count: int
    max_salience: float


class InsightsSummaryMetrics(ResultModel):
    """Aggregate counters of ``DatasetInsightsSummary``."""

    total_cards: int
    dataset_cards: int
    column_cards: int
    featured_cards: int
    families_count: int
    columns_covered: int
    withheld_count: int
    by_family: list[InsightFamilyCount] = Field(default_factory=list)


class InsightSummaryItem(ResultModel):
    """Deterministic salience summary of one report-eligible insight card."""

    card_id: str
    analysis_id: str
    family: InsightFamily
    scope: InsightSummaryScope
    column_ids: list[str]
    analyzer: str
    salience: float
    featured: bool
    rank: int
    metric_code: InsightSummaryMetricCode
    metric_value: float
    accuracy: InsightSummaryAccuracy
    count: int
    secondary_count: int | None
    withheld_exposure: bool


class DatasetInsightsSummary(ResultModel):
    """Deterministic salience ranking and summary for ``13 / Insights``."""

    status: InsightSummaryStatus
    available: bool
    max_featured: int
    max_featured_per_family: int
    summary: InsightsSummaryMetrics
    dataset_items: list[InsightSummaryItem] = Field(default_factory=list)
    column_items: list[InsightSummaryItem] = Field(default_factory=list)
