# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numbers of a column described by part of a date over every row (design 20.45)."""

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
from tabalyst.scanner.planner.analyzers.parts import DatetimeParts
from tabalyst.scanner.planner.costmodel import (
    CODE_FEED_ENTRY_BYTES,
    CODER_BYTES,
    DATE_STATS_GROUP_BYTES,
    NS_PER_CELL,
    PAIR_FEED_ENTRY_BYTES,
    PAIR_FEED_ROWS,
    PERIOD_ENTRY_BYTES,
    PERIOD_MEMO_ENTRIES,
    RESULT_BYTES,
)
from tabalyst.scanner.planner.facts import FieldFacts
from tabalyst.scanner.planner.models import (
    Budgets,
    Costs,
    ExploredDateStats,
    State,
    Utility,
)
from tabalyst.scanner.planner.relations import column_state

if TYPE_CHECKING:
    from tabalyst.scanner.secondpass.replay import CellReader

DATE_STATS_SEPARATOR = ">"
# The days of the week and the hours of the day: groups every pair may have.
CYCLE_GROUPS = 7 + 24
NOT_A_DATE = "not_a_date"
SAME_COLUMN = "same_column"
CANDIDATES_BUDGET = "candidates_budget"


def months_of(facts: FieldFacts) -> int:
    """The months a date column can fall in, from the span of the Scan (a datetime
    with an offset can fall a day beyond it), as ``datetime_parts`` sizes them."""
    span = None if facts.temporal is None else facts.temporal.span_days
    return 2 if span is None else span // 28 + 3


def complete_sample(dataset: DatasetResult, first: FieldFacts, second: FieldFacts) -> bool:
    """Whether the row sample of the Scan holds every row of both columns: the
    Scan alone then answers."""
    sample = dataset.records.sample
    return (
        sample is not None
        and sample.complete
        and sample.kept == sample.of
        and sample.covers([first.field, second.field])
    )


class DateStats(PairAnalyzer):
    """Count, sum, mean, spread and extremes of a numeric column for each
    year-month (or year), day of the week and hour of a date column, over every
    row (design 20.45).

    The date is the first field of the candidate, the numeric column its
    ``partner``. There is no exploration of the row sample: every eligible pair is
    listed in document order, up to ``max_candidates``, and none is chosen by
    itself unless ``automatic_pairs`` says so.
    """

    id: ClassVar[str] = "date_stats"
    outputs: ClassVar[tuple[str, ...]] = (
        "period_counts",
        "period_sums",
        "period_moments",
        "weekday_moments",
        "hour_moments",
        "correlation_ratio",
    )
    available: ClassVar[bool] = True
    relations: ClassVar[str] = "date_stats"
    directed: ClassVar[bool] = True
    budget_reason: ClassVar[str] = "date_stats_budget"

    def automatic_limit(self, budgets: Budgets) -> int:
        return self.settings.date_stats.automatic_pairs

    def date_state(self, facts: FieldFacts) -> tuple[str | None, Assessment | None]:
        """Why a field cannot be the date of a pair, or the assessment of its
        parts, which says how its dates are read."""
        parts = DatetimeParts(self.settings)
        if not parts.relevant(facts):
            return NOT_A_DATE, None
        assessment = parts.assess(facts)
        if assessment.kind != "applicable":
            return (assessment.reasons[0] if assessment.reasons else NOT_A_DATE), None
        if facts.repeated:
            return "repeated_path", None
        return None, assessment

    def explore(
        self,
        scan: ScanResult,
        facts: Sequence[FieldFacts],
        requests: Sequence[AnalysisRequest],
        reader: CellReader,
        lenient: bool,
    ) -> tuple[list[PairProposal], list[ExploredDateStats]]:
        settings = self.settings.date_stats
        by_dataset: dict[str, list[FieldFacts]] = {}
        for item in facts:
            by_dataset.setdefault(item.dataset, []).append(item)
        proposals: list[PairProposal] = []
        blocks: list[ExploredDateStats] = []
        for dataset in scan.datasets:
            members = by_dataset.get(dataset.id, [])
            dates: list[FieldFacts] = []
            numbers: list[FieldFacts] = []
            excluded_dates: dict[str, int] = {}
            excluded_numeric: dict[str, int] = {}
            for item in members:
                why = column_state(item)
                if why is None:
                    numbers.append(item)
                elif item.technical_type in ("integer", "number"):
                    excluded_numeric[why] = excluded_numeric.get(why, 0) + 1
                reason, _ = self.date_state(item)
                if reason is None:
                    dates.append(item)
                elif reason != NOT_A_DATE:
                    excluded_dates[reason] = excluded_dates.get(reason, 0) + 1
            if not dates or not numbers:
                continue
            pairs = [
                (date_field, number)
                for date_field in dates
                for number in numbers
                if date_field.field != number.field
            ]
            listed = pairs[: settings.max_candidates]
            proposals.extend(
                PairProposal(
                    first,
                    second,
                    None,
                    from_samples=complete_sample(dataset, first, second),
                )
                for first, second in listed
            )
            blocks.append(
                ExploredDateStats(
                    dataset=dataset.id,
                    dates=len(dates),
                    numeric=len(numbers),
                    excluded_dates=dict(sorted(excluded_dates.items())),
                    excluded_numeric=dict(sorted(excluded_numeric.items())),
                    possible=len(pairs),
                    listed=len(listed),
                )
            )
        known = {(p.first.dataset, p.first.field, p.second.field) for p in proposals}
        datasets = {dataset.id: dataset for dataset in scan.datasets}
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
                key = (dataset_id, first.field, second.field)
                if key in known:
                    continue
                known.add(key)
                proposals.append(self.explicit_proposal(datasets[dataset_id], first, second))
        return proposals, blocks

    def explicit_proposal(
        self, dataset: DatasetResult, first: FieldFacts, second: FieldFacts
    ) -> PairProposal:
        """A pair that was asked for, beyond the listed ones (REL-06): not
        applicable when a column cannot play its part."""
        if first.field == second.field:
            return PairProposal(first, second, None, (SAME_COLUMN,))
        reason, _ = self.date_state(first)
        if reason is None:
            reason = column_state(second)
        if reason is not None:
            return PairProposal(first, second, None, (reason,))
        return PairProposal(
            first, second, None, from_samples=complete_sample(dataset, first, second)
        )

    def matches(self, request: AnalysisRequest, proposal: PairProposal) -> bool:
        """Whether a request concerns the pair: the date then the number, in that
        order."""
        first, second = proposal.first, proposal.second
        if request.dataset not in (None, first.dataset):
            return False
        if request.field is None:
            return True
        if request.field not in (first.field, first.display):
            return False
        return request.partner is None or request.partner in (second.field, second.display)

    def assess_pair(self, proposal: PairProposal, lenient: bool) -> Assessment:
        """A pair applies once its date and its number do. Only a CSV file writes
        the cells of its sample as the reading does."""
        if proposal.reasons:
            return Assessment("not_applicable", proposal.reasons)
        _, parts = self.date_state(proposal.first)
        assert parts is not None
        max_months = self.settings.date_stats.max_months
        return Assessment(
            "applicable",
            method="period_moments",
            parameters={
                "max_months": max_months,
                # Decided from the span of the Scan, so the same file groups the same way.
                "granularity": "year" if months_of(proposal.first) > max_months else "month",
                "date_order": parts.parameters.get("date_order") or "",
            },
            requires_source=not (proposal.from_samples and not lenient),
        )

    def estimate_pair(self, proposal: PairProposal, assessment: Assessment) -> Costs:
        """The batch of floats of the number and the codes of the date are shared
        with every pair that reads them; the pair holds the moments of each group."""
        date_field, number = proposal.first, proposal.second
        months = months_of(date_field)
        if assessment.parameters.get("granularity") == "year":
            months = months // 12 + 2
        size = (months + CYCLE_GROUPS) * DATE_STATS_GROUP_BYTES
        key = f"{date_field.where}{DATE_STATS_SEPARATOR}{number.field}"
        states = [
            State(key=f"date_stats:{key}", memory=memory(size // 8, size // 2, size)),
            State(key=f"result:{self.id}:{key}", memory=memory(RESULT_BYTES)),
        ]
        if assessment.requires_source:
            entries = PERIOD_MEMO_ENTRIES
            if date_field.distinct is not None:
                entries = min(entries, date_field.distinct)
            states.extend(
                (
                    State(
                        key=f"pearson_feed:{number.where}",
                        memory=memory(PAIR_FEED_ROWS * PAIR_FEED_ENTRY_BYTES),
                    ),
                    replay_state(number),
                    State(
                        key=f"code_feed:{date_field.where}:date",
                        memory=memory(PAIR_FEED_ROWS * CODE_FEED_ENTRY_BYTES),
                    ),
                    State(key=f"coder:{date_field.where}:date", memory=memory(CODER_BYTES)),
                    replay_state(date_field, entries, PERIOD_ENTRY_BYTES),
                )
            )
        return costs(NS_PER_CELL["date_stats"], states)

    def utility_pair(self, proposal: PairProposal) -> Utility:
        """Below the automatic threshold: asked for, or run by a forced pass."""
        return Utility(score=40, reasons=["numbers_by_date_part"])
