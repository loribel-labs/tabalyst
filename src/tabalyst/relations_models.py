# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Serializable models for ``DatasetProfile.relations`` (Report revision 7).

Codes, identifiers, counts, ratios and pre-structured contingency tables only;
never natural-language sentences (contract ``docs/dev/report/relationships.md``).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from tabalyst.result_model import ResultModel
from tabalyst.scanner.secondpass.models import (
    PearsonExclusions,
    RankEstimate,
    TableExclusions,
)

RelationsStatus = Literal["complete", "empty", "unavailable"]
RelationKind = Literal[
    "equivalence", "functional_dependency", "near_functional", "association"
]
RelationTier = Literal["primary", "secondary"]
TierReason = Literal[
    "redundant_feature",
    "redundant_mirror",
    "equivalent_member",
    "transitive_relation",
    "low_lift",
    "unstable_no_rule",
    "undefined_score",
]
CategoricalStrengthCode = Literal[
    "negligible", "weak", "moderate", "strong", "unstable"
]
CorrelationStrengthCode = Literal["negligible", "weak", "moderate", "strong"]
RelationFeature = Literal["value", "pattern", "prefix", "length"]
RelationSource = Literal["source", "samples"]


class RelationsSummary(ResultModel):
    """Aggregate counters of the relationships deduced for one dataset."""

    equivalence_class_count: int
    categorical_count: int
    primary_count: int
    secondary_count: int
    correlation_count: int
    primary_correlation_count: int
    withheld_count: int


class EquivalenceClass(ResultModel):
    """Connected component of exact 1-1 value bijections between columns."""

    id: str
    canonical_column_id: str
    member_column_ids: list[str]
    cardinality: int
    relation_ids: list[str]


class RelationAxisClass(ResultModel):
    """One column class in a pre-structured contingency table."""

    id: str
    label: str
    kind: Literal["value", "other"]
    type: str | None = None


class RelationMatrixCell(ResultModel):
    """One cell of a pre-structured contingency matrix."""

    count: int
    share: float | None
    dominant: bool
    exception: bool


class RelationMatrixRow(ResultModel):
    """One category row of a pre-structured contingency matrix."""

    id: str
    label: str
    kind: Literal["value", "other"]
    type: str | None = None
    classified: int
    rows: int
    coverage: float | None
    dominant_class_id: str | None
    dominant_label: str | None
    purity: float | None
    exceptions: int
    cells: list[RelationMatrixCell]


class RelationExceptionExample(ResultModel):
    """Record index and feature value illustrating an exception cell."""

    record: int
    value: str


class RelationExceptionItem(ResultModel):
    """One non-dominant contingency cell with its exact count and examples."""

    category_label: str
    class_label: str
    count: int
    examples: list[RelationExceptionExample]


class RelationExceptionsSummary(ResultModel):
    """Aggregate and listed exceptions of a categorical relation."""

    count: int
    cells: int
    complete: bool
    listed: list[RelationExceptionItem]


class RelationRuleSummary(ResultModel):
    """Candidate rule learned from the contingency table, without prose."""

    category_label: str
    class_label: str
    support: int
    confidence: float
    exceptions: int


class RelationProvidedRuleSummary(ResultModel):
    """User-provided rule evaluated against the contingency table."""

    status: Literal[
        "holds", "violated", "no_rows", "unknown_category", "unknown_class"
    ]
    category_label: str
    class_label: str
    support: int
    confidence: float | None = None
    exceptions: int
    counter_examples: list[RelationExceptionItem] = Field(default_factory=list)


class CategoricalRelation(ResultModel):
    """One completed category-against-feature analysis with graph deductions."""

    id: str
    category_id: str
    column_id: str
    feature: RelationFeature
    prefix_length: int | None = None
    source: RelationSource
    relation_kind: RelationKind
    tier: RelationTier
    tier_reasons: list[TierReason]
    strength_code: CategoricalStrengthCode | None = None
    low_signal: bool
    mirror_of: str | None = None
    equivalent_via: str | None = None
    transitive_via: list[str] = Field(default_factory=list)
    redundant_feature_of: str | None = None
    rows_examined: int
    counted: int
    excluded: TableExclusions
    baseline: float | None = None
    purity_forward: float | None = None
    purity_reverse: float | None = None
    lift: float | None = None
    cramers_v: float | None = None
    corrected_cramers_v: float | None = None
    stable: bool | None = None
    low_share: float | None = None
    association_reason: str | None = None
    classes: list[RelationAxisClass]
    other_class: bool
    column_totals: list[int]
    rows: list[RelationMatrixRow]
    exceptions: RelationExceptionsSummary
    rules: list[RelationRuleSummary]
    provided_rules: list[RelationProvidedRuleSummary]


class NumericCorrelation(ResultModel):
    """One completed numeric correlation pair with signal classification."""

    id: str
    field_id: str
    partner_id: str
    source: RelationSource
    defined: bool
    coefficient: float | None = None
    r_squared: float | None = None
    slope: float | None = None
    intercept: float | None = None
    rank: RankEstimate | None = None
    pairs: int
    rows: int
    excluded: PearsonExclusions
    reason: str | None = None
    strength_code: CorrelationStrengthCode | None = None
    low_signal: bool
    tier: RelationTier


class ExploredTableSummary(ResultModel):
    """Structured planner summary for categorical crosstab exploration."""

    scope: Literal["interior_rows", "all_rows"] | None = None
    rows: int
    possible: int
    evaluated: int
    listed: int
    undefined: int
    undefined_reasons: dict[str, int]


class ExploredPairSummary(ResultModel):
    """Structured planner summary for numeric pair exploration."""

    scope: Literal["interior_rows", "all_rows"] | None = None
    rows: int
    possible: int
    evaluated: int
    listed: int
    undefined: int
    undefined_reasons: dict[str, int]


class ExplorationSummary(ResultModel):
    """Planner exploration counts for one dataset, without sentences."""

    tables: list[ExploredTableSummary] = Field(default_factory=list)
    pairs: list[ExploredPairSummary] = Field(default_factory=list)


class DatasetRelations(ResultModel):
    """Deterministic mathematical deductions and tables for one dataset."""

    status: RelationsStatus
    available: bool
    summary: RelationsSummary
    equivalence_classes: list[EquivalenceClass] = Field(default_factory=list)
    categorical: list[CategoricalRelation] = Field(default_factory=list)
    correlations: list[NumericCorrelation] = Field(default_factory=list)
    exploration: ExplorationSummary | None = None
