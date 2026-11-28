# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Distribution of the elapsed duration between two date columns of the same record (design 20.46)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, ClassVar

from tabalyst.scanner.models import DatasetResult, ScanResult
from tabalyst.scanner.planner.analyzer import (
    AnalysisRequest,
    Assessment,
    PairAnalyzer,
    PairProposal,
    costs,
    memory,
)
from tabalyst.scanner.planner.analyzers.common import replay_state
from tabalyst.scanner.planner.analyzers.datestats import complete_sample
from tabalyst.scanner.planner.analyzers.temporal import DATED_SHARE
from tabalyst.scanner.planner.costmodel import (
    GRID_BIN_BYTES,
    MEASURE_ENTRY_BYTES,
    MEASURE_MERGE_BYTES,
    NS_PER_CELL,
    RESULT_BYTES,
)
from tabalyst.scanner.planner.facts import FieldFacts
from tabalyst.scanner.planner.models import (
    Budgets,
    Costs,
    ExploredDeltas,
    State,
    Utility,
)
from tabalyst.scanner.planner.orders import (
    MIXED_KINDS,
    NOT_A_DATE,
    ORDERED_KINDS,
    REPEATED,
    SENSITIVE,
    explicit_proposal,
    explore_dataset,
)

if TYPE_CHECKING:
    from tabalyst.scanner.secondpass.replay import CellReader

PAIR_SEPARATOR = ">"
SAME_COLUMN = "same_column"


def is_dated_field(facts: FieldFacts) -> bool:
    """Whether a field carries calendar dates or datetimes eligible for delta
    profiling: calendar ``date`` columns, or ``text``/``mixed`` columns whose
    ``temporal`` block reports a single datetime kind."""
    if facts.technical_type == "date":
        return True
    if facts.temporal is None:
        return False
    if facts.technical_type == "mixed":
        return facts.temporal_status == "complete"
    kinds = facts.temporal.kinds
    return (
        facts.technical_type == "text"
        and len(kinds) == 1
        and kinds[0] in ("datetime_naive", "datetime_aware")
        and facts.temporal.count >= DATED_SHARE * facts.values
    )


def delta_column_state(facts: FieldFacts) -> str | None:
    """Why a field cannot take part in ``date_delta``, from the Scan alone."""
    if not is_dated_field(facts) or facts.temporal is None:
        return NOT_A_DATE
    if facts.withheld:
        return SENSITIVE
    if facts.repeated:
        return REPEATED
    kinds = facts.temporal.kinds
    if len(kinds) != 1 or kinds[0] not in ORDERED_KINDS:
        return MIXED_KINDS
    return None


class DateDelta(PairAnalyzer):
    """Profiles the distribution of elapsed durations ``second - first`` between
    two date columns over every comparable record (design 20.46).

    Reuses the row-sample exploration of ``planner/orders.py`` for pairs of the
    same ``temporal_kind`` (``date``, ``datetime_naive``, ``datetime_aware``),
    directed with the earlier column first, plus explicit ``AnalysisRequest``
    queries. Not selected automatically unless ``deep.date_delta.automatic_pairs``
    or utility changes; runs under ``--deep`` or explicit requests.
    """

    id: ClassVar[str] = "date_delta"
    outputs: ClassVar[tuple[str, ...]] = (
        "date_delta_stats",
        "date_delta_histogram",
        "date_delta_signs",
    )
    available: ClassVar[bool] = True
    relations: ClassVar[str] = "deltas"
    directed: ClassVar[bool] = True
    budget_reason: ClassVar[str] = "date_delta_budget"

    def automatic_limit(self, budgets: Budgets) -> int:
        return self.settings.date_delta.automatic_pairs

    def explore(
        self,
        scan: ScanResult,
        facts: Sequence[FieldFacts],
        requests: Sequence[AnalysisRequest],
        reader: CellReader,
        lenient: bool,
    ) -> tuple[list[PairProposal], list[ExploredDeltas]]:
        settings = self.settings.date_delta
        by_dataset: dict[str, list[FieldFacts]] = {}
        for item in facts:
            by_dataset.setdefault(item.dataset, []).append(item)
        proposals: list[PairProposal] = []
        blocks: list[ExploredDeltas] = []
        for dataset in scan.datasets:
            block, listed = explore_dataset(
                dataset,
                by_dataset.get(dataset.id, []),
                reader,
                settings,
                block_type=ExploredDeltas,
                is_dated=is_dated_field,
                state_of=delta_column_state,
            )
            if block is not None:
                blocks.append(block)
            proposals.extend(listed)
        known = {(p.first.dataset, p.first.field, p.second.field) for p in proposals}
        datasets: dict[str, DatasetResult] = {dataset.id: dataset for dataset in scan.datasets}
        for request in requests:
            if request.analyzer != self.id or request.field is None or request.partner is None:
                continue
            for dataset_id, members in by_dataset.items():
                if request.dataset not in (None, dataset_id):
                    continue
                first = next((f for f in members if request.field in (f.field, f.display)), None)
                second = next(
                    (f for f in members if request.partner in (f.field, f.display)), None
                )
                if first is None or second is None:
                    continue
                if (dataset_id, first.field, second.field) in known:
                    continue
                known.add((dataset_id, first.field, second.field))
                if first.field == second.field:
                    proposals.append(PairProposal(first, second, None, (SAME_COLUMN,)))
                    continue
                dataset = datasets[dataset_id]
                proposal = explicit_proposal(
                    dataset,
                    first,
                    second,
                    reader,
                    settings,
                    state_of=delta_column_state,
                )
                if (
                    not proposal.reasons
                    and not proposal.from_samples
                    and complete_sample(dataset, first, second)
                ):
                    proposal = PairProposal(
                        proposal.first,
                        proposal.second,
                        proposal.exploration,
                        proposal.reasons,
                        from_samples=True,
                    )
                proposals.append(proposal)
        return proposals, blocks

    def matches(self, request: AnalysisRequest, proposal: PairProposal) -> bool:
        """Whether a request concerns the pair: the first column is the earlier one
        in a request that names both."""
        first, second = proposal.first, proposal.second
        if request.dataset not in (None, first.dataset):
            return False
        if request.field is None:
            return True
        if request.partner is None:
            return request.field in (first.field, first.display, second.field, second.display)
        return request.field in (first.field, first.display) and request.partner in (
            second.field,
            second.display,
        )

    def assess_pair(self, proposal: PairProposal, lenient: bool) -> Assessment:
        """A pair of date columns is applicable unless a column cannot be aligned
        by record (excluded records, repeated path, mixed kinds or sensitive exposure)."""
        if proposal.reasons:
            return Assessment("not_applicable", proposal.reasons)
        first, second = proposal.first, proposal.second
        if first.records_excluded or second.records_excluded:
            return Assessment("not_applicable", ("records_excluded",))
        return Assessment(
            "applicable",
            method="delta_distribution",
            parameters={
                "max_values": self.settings.date_delta.max_values,
                "bins": self.settings.bins,
            },
            requires_source=not (proposal.from_samples and not lenient),
        )

    def estimate_pair(self, proposal: PairProposal, assessment: Assessment) -> Costs:
        """Reading the cells of both columns (when reading the source), the
        bounded delta table and its fallback grid."""
        first, second = proposal.first, proposal.second
        where = f"{first.where}{PAIR_SEPARATOR}{second.field}"
        parameters = assessment.parameters
        entries = min(int(parameters["max_values"]), first.records or first.values)
        bins = int(parameters["bins"])
        states = [
            State(
                key=f"date_delta:{where}",
                memory=memory(
                    entries * MEASURE_ENTRY_BYTES // 2,
                    entries * MEASURE_ENTRY_BYTES,
                    entries * (MEASURE_ENTRY_BYTES + MEASURE_MERGE_BYTES),
                ),
            ),
            State(key=f"date_delta_grid:{where}", memory=memory(bins * GRID_BIN_BYTES)),
            State(key=f"result:{self.id}:{where}", memory=memory(RESULT_BYTES)),
        ]
        if assessment.requires_source:
            states.extend((replay_state(first), replay_state(second)))
        return costs(NS_PER_CELL["date_delta"], states)

    def utility_pair(self, proposal: PairProposal) -> Utility:
        """Below the automatic threshold: asked for, or run by a forced pass."""
        return Utility(score=40, reasons=["date_delta"])
