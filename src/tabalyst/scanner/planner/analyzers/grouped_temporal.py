# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Distribution of a date column by period and category over every row (design 20.47)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from tabalyst.config import GroupedTemporalSettings
from tabalyst.scanner.crosstab import Association, association, purity_forward
from tabalyst.scanner.features import Coder, category_coder
from tabalyst.scanner.models import DatasetResult, FieldResult, ScanResult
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
from tabalyst.scanner.planner.analyzers.temporal import (
    DATED_SHARE,
    date_order,
    granularity,
)
from tabalyst.scanner.planner.costmodel import (
    CODE_FEED_ENTRY_BYTES,
    CODER_BYTES,
    COUNTER_BYTES,
    NS_PER_CELL,
    PAIR_FEED_ROWS,
    PERIOD_ENTRY_BYTES,
    PERIOD_MEMO_ENTRIES,
    RESULT_BYTES,
)
from tabalyst.scanner.planner.crosstabs import (
    COLUMN_BUDGET,
    IDENTIFIER,
    NEAR_UNIQUE,
    NOT_IN_SAMPLE,
    SAME_COLUMN,
    category_state,
    code_rows,
)
from tabalyst.scanner.planner.facts import FieldFacts
from tabalyst.scanner.planner.models import (
    Budgets,
    Costs,
    ExploredGroupedTemporal,
    State,
    TableExploration,
    Utility,
)
from tabalyst.scanner.planner.samplerows import cell_text, usable_rows

if TYPE_CHECKING:
    from tabalyst.scanner.secondpass.replay import CellReader

PAIR_SEPARATOR = ">"
NOT_A_DATE = "not_a_date"
DECIMALS = 6


def _rounded(value: float | None) -> float | None:
    return None if value is None else round(value, DECIMALS)


def grouped_categories(facts: FieldFacts, settings: GroupedTemporalSettings) -> int:
    """How many values of a category get a series of their own: every distinct
    value up to ``max_distinct`` when the Scan lists them in full, otherwise
    the ``max_categories`` most frequent values (design 20.23, 20.47)."""
    distinct = facts.frequencies_distinct or 0
    if not facts.frequencies_truncated and distinct <= settings.max_distinct:
        return max(settings.max_categories, distinct)
    return settings.max_categories


def _is_date_relevant(facts: FieldFacts) -> bool:
    if facts.technical_type == "date":
        return True
    if facts.technical_type == "mixed":
        return facts.temporal_status == "complete"
    temporal = facts.temporal
    return (
        facts.technical_type == "text"
        and temporal is not None
        and len(temporal.kinds) == 1
        and temporal.kinds[0] in ("datetime_naive", "datetime_aware", "time")
        and temporal.count >= DATED_SHARE * facts.values
    )


@dataclass(slots=True)
class _DateAxis:
    facts: FieldFacts
    result: FieldResult
    kind: str
    granularity: str
    order: str
    codes: list[int] = field(default_factory=list)
    usable: int = 0


@dataclass(slots=True)
class _CategoryAxis:
    facts: FieldFacts
    coder: Coder
    codes: list[int] = field(default_factory=list)
    usable: int = 0


def _sample_table(
    date_codes: Sequence[int],
    cat_codes: Sequence[int],
    unit: str,
    named_categories: int,
) -> list[list[int]]:
    """Contingency table ``named_categories x non_empty_periods`` on the sample."""
    from tabalyst.scanner.secondpass.datestats import decode_day

    slot_index = 0 if unit == "day" else 1 if unit == "month" else 2
    cells: Counter[tuple[int, int]] = Counter()
    periods_seen: dict[int, int] = {}
    for d_code, c_code in zip(date_codes, cat_codes, strict=True):
        if d_code < 0 or c_code < 0 or c_code >= named_categories:
            continue
        p_key = decode_day(d_code)[slot_index]
        p_idx = periods_seen.get(p_key)
        if p_idx is None:
            p_idx = periods_seen[p_key] = len(periods_seen)
        cells[(c_code, p_idx)] += 1
    width = len(periods_seen)
    if width == 0 or named_categories == 0:
        return []
    table = [[0] * width for _ in range(named_categories)]
    for (c_idx, p_idx), count in cells.items():
        table[c_idx][p_idx] = count
    return table


def _explore_pair(
    date_codes: Sequence[int],
    cat_codes: Sequence[int],
    unit: str,
    named_categories: int,
    settings: GroupedTemporalSettings,
    scope: str,
) -> TableExploration:
    table = _sample_table(date_codes, cat_codes, unit, named_categories)
    found: Association = association(table, settings.explore_min_rows)
    purity = purity_forward(table).value
    if found.corrected is None:
        return TableExploration(
            scope=scope,  # type: ignore[arg-type]
            rows=found.n,
            categories=found.effective_rows,
            classes=found.effective_columns,
            purity=_rounded(purity),
            reason=found.reason,
        )
    return TableExploration(
        scope=scope,  # type: ignore[arg-type]
        rows=found.n,
        categories=found.effective_rows,
        classes=found.effective_columns,
        purity=_rounded(purity),
        cramers_v=_rounded(found.cramers_v),
        score=_rounded(found.corrected),
        stable=found.stable,
    )


class GroupedTemporalDistribution(PairAnalyzer):
    """Exact counts of a date column by period (day, month, or year) and by
    category over every row, with Cramér's V association (design 20.47).

    The date is the first field of the candidate, the category its ``partner``.
    Pairs are scored on the row sample by Cramér's V over periods by named
    categories; ``automatic_pairs`` is 0 by default (runs under ``--deep``,
    ``insights``, or explicit requests).
    """

    id: ClassVar[str] = "grouped_temporal_distribution"
    outputs: ClassVar[tuple[str, ...]] = (
        "grouped_period_counts",
        "temporal_category_association",
    )
    available: ClassVar[bool] = True
    relations: ClassVar[str] = "grouped_temporal"
    directed: ClassVar[bool] = True
    budget_reason: ClassVar[str] = "grouped_temporal_budget"

    def automatic_limit(self, budgets: Budgets) -> int:
        return self.settings.grouped_temporal.automatic_pairs

    def date_state(self, facts: FieldFacts) -> tuple[str | None, str | None, str | None]:
        """Why a field cannot be the date of a pair, or ``(None, granularity, order)``."""
        if not _is_date_relevant(facts):
            return NOT_A_DATE, None, None
        if facts.values == 0:
            return "no_values", None, None
        if facts.withheld:
            return "sensitive_exposure", None, None
        if facts.repeated:
            return "repeated_path", None, None
        if facts.records_excluded:
            return "records_excluded", None, None
        temporal = facts.temporal
        if temporal is None or temporal.count == 0:
            return "measure_unavailable", None, None
        if facts.technical_type == "mixed":
            return "unreliable_type", None, None
        if len(temporal.kinds) != 1:
            return "mixed_temporal_kinds", None, None
        if temporal.kinds[0] == "time":
            return "time_only", None, None
        if temporal.span_days is None:
            return "measure_unavailable", None, None
        unit, _ = granularity(temporal.span_days)
        order = date_order(temporal, self.settings.datetime)
        return None, unit, order

    def _category_axis(
        self,
        item: FieldFacts,
        field_result: FieldResult,
        reader: CellReader,
        settings: GroupedTemporalSettings,
        *,
        allow_identifier: bool = False,
    ) -> tuple[_CategoryAxis | None, str | None]:
        reason = category_state(item)
        if reason is not None and not (allow_identifier and reason in (IDENTIFIER, NEAR_UNIQUE)):
            return None, reason
        if item.records_excluded:
            return None, "records_excluded"
        coder, why = category_coder(
            reader,
            field_result,
            grouped_categories(item, settings),
            settings.max_distinct,
        )
        if coder is None:
            return None, why or "not_a_category"
        return _CategoryAxis(item, coder), None

    def _explore_dataset(
        self,
        dataset: DatasetResult,
        members: Sequence[FieldFacts],
        reader: CellReader,
        settings: GroupedTemporalSettings,
    ) -> tuple[list[PairProposal], ExploredGroupedTemporal | None]:
        from tabalyst.scanner.secondpass.datestats import DateCoder

        results = {item.id: item for item in dataset.fields}
        dates: list[_DateAxis] = []
        categories: list[_CategoryAxis] = []
        excluded_dates: dict[str, int] = {}
        excluded_categories: dict[str, int] = {}

        def leave_out(reason: str, store: dict[str, int]) -> None:
            store[reason] = store.get(reason, 0) + 1

        for item in members:
            d_reason, unit, order = self.date_state(item)
            if d_reason is None:
                assert unit is not None and item.temporal is not None
                dates.append(
                    _DateAxis(
                        item,
                        results[item.field],
                        item.temporal.kinds[0],
                        unit,
                        order or "",
                    )
                )
            elif d_reason != NOT_A_DATE:
                leave_out(d_reason, excluded_dates)

            c_axis, c_reason = self._category_axis(item, results[item.field], reader, settings)
            if c_axis is not None:
                categories.append(c_axis)
            elif c_reason is not None:
                leave_out(c_reason, excluded_categories)

        if not dates or not categories:
            return [], None

        usable, unavailable = usable_rows(dataset, settings.explore_min_rows)
        if usable is None:
            return [], ExploredGroupedTemporal(
                dataset=dataset.id,
                dates=len(dates),
                categories=len(categories),
                excluded_dates=dict(sorted(excluded_dates.items())),
                excluded_categories=dict(sorted(excluded_categories.items())),
                unavailable=unavailable,
            )

        in_sample = set(usable.sample.fields)

        def present(item: FieldFacts) -> bool:
            return item.field in in_sample and usable.sample.covers([item.field])

        kept_dates: list[_DateAxis] = []
        for d_axis in dates:
            if not present(d_axis.facts):
                leave_out(NOT_IN_SAMPLE, excluded_dates)
                continue
            d_axis.usable = sum(
                cell_text(row, d_axis.facts.field) is not None for row in usable.rows
            )
            kept_dates.append(d_axis)
        dates = kept_dates

        kept_categories: list[_CategoryAxis] = []
        for c_axis in categories:
            if not present(c_axis.facts):
                leave_out(NOT_IN_SAMPLE, excluded_categories)
                continue
            c_axis.usable = sum(
                cell_text(row, c_axis.facts.field) is not None for row in usable.rows
            )
            kept_categories.append(c_axis)
        categories = kept_categories

        rows = len(usable.rows)

        def pairs_count() -> int:
            return sum(
                1
                for d_axis in dates
                for c_axis in categories
                if d_axis.facts.field != c_axis.facts.field
            )

        def fits() -> bool:
            return (
                len(dates) + len(categories) <= settings.max_columns
                and pairs_count() * rows <= settings.max_work
            )

        while dates and categories and not fits():
            if len(categories) >= len(dates):
                ranked = sorted(range(len(categories)), key=lambda i: (-categories[i].usable, i))
                categories.pop(ranked[-1])
                leave_out(COLUMN_BUDGET, excluded_categories)
            else:
                ranked = sorted(range(len(dates)), key=lambda i: (-dates[i].usable, i))
                dates.pop(ranked[-1])
                leave_out(COLUMN_BUDGET, excluded_dates)

        for d_axis in dates:
            d_coder = DateCoder(
                reader.for_field(d_axis.result),
                d_axis.kind,
                d_axis.order or None,
            )
            d_axis.codes = code_rows(d_coder, usable.rows, d_axis.facts.field)
        for c_axis in categories:
            c_axis.codes = code_rows(c_axis.coder, usable.rows, c_axis.facts.field)

        scored: list[tuple[float, int, int, PairProposal]] = []
        undefined: dict[str, int] = {}
        possible = evaluated = order_idx = 0
        for d_axis in dates:
            for c_axis in categories:
                if d_axis.facts.field == c_axis.facts.field:
                    continue
                possible += 1
                evaluated += 1
                order_idx += 1
                exploration = _explore_pair(
                    d_axis.codes,
                    c_axis.codes,
                    d_axis.granularity,
                    len(c_axis.coder.classes) - 1,
                    settings,
                    usable.scope,
                )
                if exploration.score is None:
                    reason = exploration.reason or "too_few_rows"
                    undefined[reason] = undefined.get(reason, 0) + 1
                    continue
                if exploration.score <= 0.0 and not settings.list_unassociated:
                    continue
                proposal = PairProposal(
                    d_axis.facts,
                    c_axis.facts,
                    exploration,
                    from_samples=usable.complete,
                )
                scored.append((-exploration.score, -exploration.rows, order_idx, proposal))

        scored.sort(key=lambda item: item[:3])
        listed = [item[3] for item in scored[: settings.max_candidates]]
        block = ExploredGroupedTemporal(
            dataset=dataset.id,
            scope=usable.scope,  # type: ignore[arg-type]
            rows=rows,
            dates=len(dates),
            categories=len(categories),
            excluded_dates=dict(sorted(excluded_dates.items())),
            excluded_categories=dict(sorted(excluded_categories.items())),
            possible=possible,
            evaluated=evaluated,
            undefined=sum(undefined.values()),
            undefined_reasons=dict(sorted(undefined.items())),
            listed=len(listed),
            work=evaluated * rows,
        )
        return listed, block

    def explore(
        self,
        scan: ScanResult,
        facts: Sequence[FieldFacts],
        requests: Sequence[AnalysisRequest],
        reader: CellReader,
        lenient: bool,
    ) -> tuple[list[PairProposal], list[ExploredGroupedTemporal]]:
        settings = self.settings.grouped_temporal
        by_dataset: dict[str, list[FieldFacts]] = {}
        for item in facts:
            by_dataset.setdefault(item.dataset, []).append(item)
        datasets: dict[str, DatasetResult] = {dataset.id: dataset for dataset in scan.datasets}
        proposals: list[PairProposal] = []
        blocks: list[ExploredGroupedTemporal] = []

        for dataset in scan.datasets:
            listed, block = self._explore_dataset(
                dataset, by_dataset.get(dataset.id, []), reader, settings
            )
            if block is not None:
                blocks.append(block)
            proposals.extend(listed)

        known = {(p.first.dataset, p.first.field, p.second.field) for p in proposals}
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
                proposals.append(
                    self.explicit_proposal(datasets[dataset_id], first, second, reader, settings)
                )
        return proposals, blocks

    def explicit_proposal(
        self,
        dataset: DatasetResult,
        first: FieldFacts,
        second: FieldFacts,
        reader: CellReader,
        settings: GroupedTemporalSettings,
    ) -> PairProposal:
        """A pair that was asked for: scored when the sample allows it, not
        applicable when a column cannot play its part."""
        from tabalyst.scanner.secondpass.datestats import DateCoder

        if first.field == second.field:
            return PairProposal(first, second, None, (SAME_COLUMN,))
        d_reason, unit, order = self.date_state(first)
        if d_reason is not None:
            return PairProposal(first, second, None, (d_reason,))
        results = {item.id: item for item in dataset.fields}
        c_axis, c_reason = self._category_axis(
            second, results[second.field], reader, settings, allow_identifier=True
        )
        if c_axis is None:
            return PairProposal(first, second, None, (c_reason or "not_a_category",))
        assert unit is not None and first.temporal is not None
        usable, _ = usable_rows(dataset, settings.explore_min_rows)
        if usable is None or not usable.sample.covers([first.field, second.field]):
            return PairProposal(
                first,
                second,
                None,
                from_samples=complete_sample(dataset, first, second),
            )
        d_coder = DateCoder(
            reader.for_field(results[first.field]),
            first.temporal.kinds[0],
            order or None,
        )
        exploration = _explore_pair(
            code_rows(d_coder, usable.rows, first.field),
            code_rows(c_axis.coder, usable.rows, second.field),
            unit,
            len(c_axis.coder.classes) - 1,
            settings,
            usable.scope,
        )
        return PairProposal(first, second, exploration, from_samples=usable.complete)

    def matches(self, request: AnalysisRequest, proposal: PairProposal) -> bool:
        """Whether a request concerns the pair: the date then the category, in
        that order."""
        first, second = proposal.first, proposal.second
        if request.dataset not in (None, first.dataset):
            return False
        if request.field is None:
            return True
        if request.field not in (first.field, first.display):
            return False
        return request.partner is None or request.partner in (second.field, second.display)

    def assess_pair(self, proposal: PairProposal, lenient: bool) -> Assessment:
        """A pair applies once its date and its category do. Only a CSV file
        writes the cells of its sample as the reading does."""
        if proposal.reasons:
            return Assessment("not_applicable", proposal.reasons)
        d_reason, unit, order = self.date_state(proposal.first)
        if d_reason is not None or unit is None:
            return Assessment("not_applicable", (d_reason or NOT_A_DATE,))
        if proposal.second.records_excluded:
            return Assessment("not_applicable", ("records_excluded",))
        settings = self.settings.grouped_temporal
        return Assessment(
            "applicable",
            method="grouped_periods",
            parameters={
                "granularity": unit,
                "date_order": order or "",
                "max_categories": grouped_categories(proposal.second, settings),
            },
            requires_source=not (proposal.from_samples and not lenient),
        )

    def estimate_pair(self, proposal: PairProposal, assessment: Assessment) -> Costs:
        """The codes of the date and the category are shared with every analysis
        that reads them; the pair keeps sparse period buckets of integer counts."""
        date_field, category = proposal.first, proposal.second
        span = None if date_field.temporal is None else date_field.temporal.span_days
        _, period_count = granularity(0 if span is None else span)
        classes = min(
            int(assessment.parameters["max_categories"]),
            category.frequencies_distinct or 0,
        ) + 1
        size = period_count * classes * COUNTER_BYTES
        key = f"{date_field.where}{PAIR_SEPARATOR}{category.field}"
        states = [
            State(key=f"grouped_temporal:{key}", memory=memory(size // 8, size // 2, size)),
            State(key=f"result:{self.id}:{key}", memory=memory(RESULT_BYTES)),
        ]
        if assessment.requires_source:
            entries = PERIOD_MEMO_ENTRIES
            if date_field.distinct is not None:
                entries = min(entries, date_field.distinct)
            states.extend(
                (
                    State(
                        key=f"code_feed:{date_field.where}:date",
                        memory=memory(PAIR_FEED_ROWS * CODE_FEED_ENTRY_BYTES),
                    ),
                    State(key=f"coder:{date_field.where}:date", memory=memory(CODER_BYTES)),
                    replay_state(date_field, entries, PERIOD_ENTRY_BYTES),
                    State(
                        key=f"code_feed:{category.where}:category",
                        memory=memory(PAIR_FEED_ROWS * CODE_FEED_ENTRY_BYTES),
                    ),
                    State(key=f"coder:{category.where}:category", memory=memory(CODER_BYTES)),
                    replay_state(category),
                )
            )
        return costs(NS_PER_CELL["grouped_temporal"], states)

    def utility_pair(self, proposal: PairProposal) -> Utility:
        """Below the automatic threshold: asked for, or run by a forced pass."""
        return Utility(score=40, reasons=["grouped_temporal_distribution"])
