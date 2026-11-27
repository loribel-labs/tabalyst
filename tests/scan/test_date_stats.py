# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numbers of a column by part of a date (design 20.45).

The oracles are built from the rows the generator wrote, never from the
accumulator: a row counts in a period when its date cell is a valid date and its
amount cell a number.
"""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import date, datetime, timedelta

import jsonschema
import pytest
from planner_helpers import scan_csv
from second_pass_helpers import forced_plan

from tabalyst.config import DateStatsSettings, DeepSettings
from tabalyst.report_deep import result_summary
from tabalyst.report_labels import ANALYSIS_LABELS
from tabalyst.scanner.planner import AnalysisRequest, plan_analyses
from tabalyst.scanner.secondpass import deep_document, run_second_pass
from tabalyst.scanner.secondpass.models import DateStatsResult
from tabalyst.scanner.secondpass.schema import deep_schema

RECORDS = 1_003
# Few samples: the Scan does not hold every row, so the source is read.
READ = {"limits": {"max_samples": 50}}
START = date(2022, 1, 1)


def _table(records: int = RECORDS, seed: int = 45) -> dict[str, list[str]]:
    """``signed`` is a date over three years, empty now and then and invalid once;
    ``seen`` a datetime; ``amount`` a number with two decimals, empty now and
    then; ``label`` a text."""
    rng = random.Random(seed)
    columns: dict[str, list[str]] = {"signed": [], "seen": [], "amount": [], "label": []}
    for position in range(records):
        day = START + timedelta(days=rng.randrange(3 * 365))
        if position == 7:
            columns["signed"].append("2023-02-30")
        elif rng.random() < 0.03:
            columns["signed"].append("")
        else:
            columns["signed"].append(day.isoformat())
        # A naive datetime, as the file writes it.
        start = datetime(2024, 5, 1)  # noqa: DTZ001
        moment = start + timedelta(minutes=rng.randrange(60 * 24 * 30))
        columns["seen"].append(moment.isoformat(timespec="seconds"))
        columns["amount"].append(
            "" if rng.random() < 0.05 else f"{rng.uniform(-50, 900):.2f}"
        )
        columns["label"].append(rng.choice(("a", "b", "c")))
    return columns


def _rows(columns: dict[str, list[str]]) -> list[str]:
    return [",".join(values) for values in zip(*columns.values(), strict=True)]


def _oracle(dates: list[object | None], amounts: list[str], part) -> dict[object, list[float]]:
    groups: dict[object, list[float]] = defaultdict(list)
    for moment, amount in zip(dates, amounts, strict=True):
        if moment is not None and amount:
            groups[part(moment)].append(float(amount))
    return groups


def _parse_dates(cells: list[str]) -> list[date | None]:
    found: list[date | None] = []
    for cell in cells:
        try:
            found.append(date.fromisoformat(cell) if cell else None)
        except ValueError:
            found.append(None)
    return found


def _deep(tmp_path, columns, deep: DeepSettings | None = None, **settings):
    tmp_path.mkdir(parents=True, exist_ok=True)
    result = scan_csv(tmp_path, ",".join(columns), _rows(columns), **settings)
    plan = forced_plan(result, deep)
    outcome = run_second_pass(result, tmp_path / "data.csv", plan, settings=deep)
    return result, plan, outcome


def _stats(result, outcome, date_name: str, number_name: str) -> DateStatsResult:
    ids = {field.display: field.id for field in result.datasets[0].fields}
    found = [
        item
        for item in outcome.document.analyses
        if item.analyzer == "date_stats"
        and item.field == ids[date_name]
        and item.partner == ids[number_name]
    ]
    assert len(found) == 1
    assert found[0].status == "complete", (found[0].reason, found[0].detail)
    assert isinstance(found[0].result, DateStatsResult)
    return found[0].result


def _assert_groups(listed, oracle: dict[object, list[float]], key) -> None:
    assert {key(item): item.count for item in listed if item.count} == {
        part: len(values) for part, values in oracle.items()
    }
    for item in listed:
        values = oracle.get(key(item))
        if not values:
            continue
        assert item.sum == pytest.approx(math.fsum(values), rel=1e-12, abs=1e-9)
        assert item.min == min(values) and item.max == max(values)
        assert item.mean == pytest.approx(math.fsum(values) / len(values), rel=1e-12)
        assert item.positive + item.negative + item.zero == item.count


def test_counts_and_sums_the_numbers_by_year_month_and_weekday_over_every_row(tmp_path):
    columns = _table()
    result, _, outcome = _deep(tmp_path, columns, **READ)
    found = _stats(result, outcome, "signed", "amount")
    dates = _parse_dates(columns["signed"])

    assert found.source == "source" and found.granularity == "month"
    assert found.temporal_kind == "date" and found.hours == []
    _assert_groups(
        found.periods,
        _oracle(dates, columns["amount"], lambda d: f"{d.year:04d}-{d.month:02d}"),
        lambda item: item.period,
    )
    _assert_groups(
        found.weekdays, _oracle(dates, columns["amount"], lambda d: d.weekday()), lambda i: i.value
    )
    assert [item.value for item in found.weekdays] == list(range(7))
    assert [item.period for item in found.periods] == sorted(item.period for item in found.periods)


def test_the_rows_left_out_are_counted_by_reason_and_add_up(tmp_path):
    columns = _table()
    result, _, outcome = _deep(tmp_path, columns, **READ)
    found = _stats(result, outcome, "signed", "amount")
    dates = _parse_dates(columns["signed"])
    pairs = list(zip(columns["signed"], columns["amount"], strict=True))

    excluded = found.excluded
    assert excluded.date_missing == sum(1 for d, a in pairs if not d and a)
    assert excluded.both_missing == sum(1 for d, a in pairs if not d and not a)
    assert excluded.unplaced == 1
    assert excluded.ambiguous == 0
    assert excluded.value_missing == sum(
        1 for moment, (_, a) in zip(dates, pairs, strict=True) if moment and not a
    )
    assert found.rows == RECORDS
    assert found.counted + sum(excluded.model_dump().values()) == found.rows
    assert found.overall.count == found.counted
    assert sum(item.rows for item in found.periods) == found.counted + excluded.value_missing


def test_a_datetime_column_also_has_its_hours(tmp_path):
    columns = _table()
    result, _, outcome = _deep(tmp_path, columns, **READ)
    found = _stats(result, outcome, "seen", "amount")
    moments = [datetime.fromisoformat(cell) for cell in columns["seen"]]

    assert found.temporal_kind == "datetime_naive"
    _assert_groups(
        found.hours, _oracle(moments, columns["amount"], lambda m: m.hour), lambda i: i.value
    )
    assert sum(item.count for item in found.hours) == found.counted


def test_groups_by_year_when_the_span_holds_more_months_than_allowed(tmp_path):
    columns = _table()
    deep = DeepSettings(date_stats=DateStatsSettings(max_months=12))
    result, plan, outcome = _deep(tmp_path, columns, deep, **READ)
    found = _stats(result, outcome, "signed", "amount")

    assert found.granularity == "year"
    _assert_groups(
        found.periods,
        _oracle(_parse_dates(columns["signed"]), columns["amount"], lambda d: f"{d.year:04d}"),
        lambda item: item.period,
    )
    candidate = next(c for c in plan.candidates if c.analyzer == "date_stats")
    assert candidate.parameters["granularity"] == "year"


def test_a_complete_sample_answers_without_reading_the_source(tmp_path):
    columns = _table(records=200)
    result, plan, outcome = _deep(tmp_path, columns)
    found = _stats(result, outcome, "signed", "amount")
    candidates = [c for c in plan.candidates if c.analyzer == "date_stats"]

    assert candidates and all(not c.execution.requires_source for c in candidates)
    assert found.source == "samples"
    _assert_groups(
        found.periods,
        _oracle(
            _parse_dates(columns["signed"]),
            columns["amount"],
            lambda d: f"{d.year:04d}-{d.month:02d}",
        ),
        lambda item: item.period,
    )


def test_the_planner_never_picks_a_pair_by_itself(tmp_path):
    columns = _table()
    result = scan_csv(tmp_path, ",".join(columns), _rows(columns), **READ)
    plan = plan_analyses(result)
    candidates = [c for c in plan.candidates if c.analyzer == "date_stats"]

    assert candidates and all(c.selection.state == "rejected" for c in candidates)
    assert {c.selection.reason for c in candidates} == {"low_utility"}
    assert plan.relations is not None
    block = plan.relations.date_stats[0]
    assert (block.dates, block.numeric, block.possible, block.listed) == (2, 1, 2, 2)


def test_the_candidates_beyond_the_budget_are_counted_not_listed(tmp_path):
    columns = _table()
    result = scan_csv(tmp_path, ",".join(columns), _rows(columns), **READ)
    deep = DeepSettings(date_stats=DateStatsSettings(max_candidates=1))
    plan = plan_analyses(result, forced=True, deep=deep)

    assert sum(c.analyzer == "date_stats" for c in plan.candidates) == 1
    assert plan.relations is not None
    block = plan.relations.date_stats[0]
    assert (block.possible, block.listed) == (2, 1)


def test_a_requested_pair_without_a_date_does_not_apply(tmp_path):
    columns = _table()
    result = scan_csv(tmp_path, ",".join(columns), _rows(columns), **READ)
    plan = plan_analyses(
        result,
        requests=[AnalysisRequest(analyzer="date_stats", field="label", partner="amount")],
    )
    ids = {field.display: field.id for field in result.datasets[0].fields}
    candidate = next(
        c for c in plan.candidates if c.analyzer == "date_stats" and c.field == ids["label"]
    )
    assert candidate.selection.state == "rejected"
    assert candidate.applicability.state == "not_applicable"
    assert candidate.applicability.reasons == ["not_a_date"]


def test_the_document_validates_and_the_report_names_the_analysis(tmp_path):
    columns = _table()
    result, _, outcome = _deep(tmp_path, columns, **READ)
    document = json.loads(deep_document(outcome.document))
    jsonschema.validate(document, deep_schema())
    found = _stats(result, outcome, "signed", "amount")

    summary, _ = result_summary(found)
    assert "months and 7 days of the week" in summary
    assert ANALYSIS_LABELS["date_stats"] == "Numbers of a column by part of a date"
