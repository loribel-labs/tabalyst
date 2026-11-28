# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Grouped temporal distribution by period and category in the second pass (design 20.47, lot 2)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

import jsonschema
import pytest
from planner_helpers import scan_csv, with_field
from scan_helpers import write_json
from second_pass_helpers import forced_plan

from tabalyst.config import (
    DeepSection,
    DeepSettings,
    GroupedTemporalSettings,
    InsightsDeep,
)
from tabalyst.report_deep import result_summary
from tabalyst.report_labels import ANALYSIS_LABELS
from tabalyst.scanner import ScanConfig, scan
from tabalyst.scanner.crosstab import association
from tabalyst.scanner.features import MISSING
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.secondpass import deep_document, run_second_pass
from tabalyst.scanner.secondpass.accumulators import ScanMismatch
from tabalyst.scanner.secondpass.crosstab import CodeFeed
from tabalyst.scanner.secondpass.datestats import DateCoder
from tabalyst.scanner.secondpass.grouped_temporal import GroupedTemporalAccumulator
from tabalyst.scanner.secondpass.models import GroupedPeriodCounts
from tabalyst.scanner.secondpass.replay import CellReader
from tabalyst.scanner.secondpass.schema import deep_schema

START = date(2022, 1, 1)
# Cap the row sample so `sample.complete` is False on datasets with > 50 rows,
# forcing the second pass to read from the source file.
READ = {"records": {"sample": {"rows": 50, "edge": 10}}}


def _candidates(plan):
    return [c for c in plan.candidates if c.analyzer == "grouped_temporal_distribution"]


def _results(outcome):
    return [a for a in outcome.document.analyses if a.analyzer == "grouped_temporal_distribution"]


def _grouped_result(outcome, date_display: str, category_display: str) -> GroupedPeriodCounts:
    matches = [
        item
        for item in _results(outcome)
        if item.display == f"{date_display} and {category_display}"
    ]
    assert len(matches) == 1
    entry = matches[0]
    assert entry.status == "complete", (entry.reason, entry.detail)
    assert isinstance(entry.result, GroupedPeriodCounts)
    return entry.result


def test_day_month_year_granularities_produce_exact_series_and_association(tmp_path):
    # day: span <= 732 days; month: 733..21960 days; year: > 21960 days.
    rows: list[str] = []
    cats = ("alpha", "beta", "gamma")
    expected_day: dict[str, Counter[str]] = defaultdict(Counter)
    expected_month: dict[str, Counter[str]] = defaultdict(Counter)
    expected_year: dict[str, Counter[str]] = defaultdict(Counter)
    for i in range(240):
        cat = cats[i % 3]
        d_day = START + timedelta(days=(i % 10) + (i % 3) * 15)
        # Strong temporal shift across categories over months and years.
        d_month = date(2020 + (i % 3), 1 + (i % 12), 1 + (i % 20))
        year_base = 1950 if cat == "alpha" else 1990 if cat == "beta" else 2020
        d_year = date(year_base + (i % 5), 1 + (i % 12), 1 + (i % 20))
        rows.append(f"{d_day.isoformat()},{d_month.isoformat()},{d_year.isoformat()},{cat}")
        expected_day[d_day.isoformat()][cat] += 1
        expected_month[f"{d_month.year:04d}-{d_month.month:02d}"][cat] += 1
        expected_year[f"{d_year.year:04d}"][cat] += 1

    result = scan_csv(tmp_path, "d_day,d_month,d_year,cat", rows, **READ)
    plan = forced_plan(result)
    outcome = run_second_pass(result, tmp_path / "data.csv", plan)

    for col, expected, expected_gran in (
        ("d_day", expected_day, "day"),
        ("d_month", expected_month, "month"),
        ("d_year", expected_year, "year"),
    ):
        found = _grouped_result(outcome, col, "cat")
        assert found.source == "source"
        assert found.granularity == expected_gran
        assert found.temporal_kind == "date"
        assert found.zone == "as_written"
        assert found.rows == 240 and found.counted == 240
        periods = sorted(expected)
        assert found.periods == periods
        assert found.first == periods[0] and found.last == periods[-1]

        by_label = {
            cls.label: series
            for cls, series in zip(found.categories.classes, found.series, strict=True)
        }
        for cat in cats:
            assert by_label[cat].counts == [expected[p][cat] for p in periods]
            assert by_label[cat].total == sum(expected[p][cat] for p in periods)
        assert by_label["other"].total == 0
        assert sum(s.total for s in found.series) == found.counted

        oracle_table = [[expected[p][cat] for p in periods] for cat in cats]
        oracle_assoc = association(oracle_table)
        assert found.association.cramers_v == pytest.approx(oracle_assoc.cramers_v, rel=1e-12)
        assert found.association.corrected == pytest.approx(oracle_assoc.corrected, rel=1e-12)


def test_complete_category_up_to_max_distinct_keeps_every_value_and_truncated_uses_other(tmp_path):
    # 40 distinct categories (<= max_distinct=100, > max_categories=30):
    # when frequencies are complete, all 40 keep their own series; when truncated, top 30 + other.
    top_cats = [f"c{i % 30:02d}" for i in range(480)]  # 16 each
    tail_cats = [f"c{30 + (i % 10):02d}" for i in range(120)]  # 12 each
    cats_600: list[str] = []
    for block in range(120):
        cats_600.extend(top_cats[block * 4 : (block + 1) * 4])
        cats_600.append(tail_cats[block])
    rows = [
        f"{(START + timedelta(days=30 * (i % 6))).isoformat()},{cat}"
        for i, cat in enumerate(cats_600)
    ]

    sample_100 = {"records": {"sample": {"rows": 100, "edge": 10}}}
    (tmp_path / "full").mkdir()
    full_scan = scan_csv(tmp_path / "full", "when,cat", rows, **sample_100)
    full_plan = forced_plan(full_scan)
    full_cand = next(c for c in _candidates(full_plan))
    assert full_cand.parameters["max_categories"] == 40
    full_outcome = run_second_pass(full_scan, tmp_path / "full" / "data.csv", full_plan)
    full_res = _grouped_result(full_outcome, "when", "cat")
    named_full = [c for c in full_res.categories.classes if c.kind == "value"]
    assert len(named_full) == 40
    assert full_res.series[-1].total == 0

    (tmp_path / "trunc").mkdir()
    trunc_scan = scan_csv(
        tmp_path / "trunc",
        "when,cat",
        rows,
        limits={"max_listed_frequencies": 35},
        **sample_100,
    )
    trunc_plan = forced_plan(trunc_scan)
    trunc_cand = next(c for c in _candidates(trunc_plan))
    assert trunc_cand.parameters["max_categories"] == 30
    trunc_outcome = run_second_pass(trunc_scan, tmp_path / "trunc" / "data.csv", trunc_plan)
    trunc_res = _grouped_result(trunc_outcome, "when", "cat")
    named_trunc = [c for c in trunc_res.categories.classes if c.kind == "value"]
    assert len(named_trunc) == 30
    assert trunc_res.series[-1].total == 120
    assert trunc_res.counted == 600


def test_exclusions_and_ambiguous_date_resolution(tmp_path):
    rows: list[str] = []
    for i in range(250):
        day = 1 + (i % 12)
        cat = "east" if i % 2 == 0 else "west"
        # 25/03/2020 proves DMY
        d = f"{(i % 28) + 1:02d}/{day:02d}/{2020 + (i % 2)}"
        rows.append(f"{d},{cat}")
    rows[2] = ",east"  # date_missing
    rows[3] = "03/04/2020,"  # category_missing
    rows[4] = ","  # both_missing
    rows[5] = "not_a_date,west"  # unplaced
    rows[6] = "03/04/2020,east"  # ambiguous resolved by DMY evidence -> 2020-04-03

    (tmp_path / "dmy").mkdir()
    result = scan_csv(tmp_path / "dmy", "when,region", rows, **READ)
    plan = forced_plan(result)
    outcome = run_second_pass(result, tmp_path / "dmy" / "data.csv", plan)
    found = _grouped_result(outcome, "when", "region")

    assert found.rows == 250
    assert found.excluded.date_missing == 1
    assert found.excluded.category_missing == 1
    assert found.excluded.both_missing == 1
    assert found.excluded.unplaced == 1
    assert found.excluded.ambiguous == 0
    assert found.counted == 246
    assert found.counted + sum(found.excluded.model_dump().values()) == found.rows
    assert found.resolution is not None and found.resolution.order == "DMY"

    # Mixed DMY + MDY evidence leaves ambiguous dates unresolved and excluded.
    mixed_rows = [
        "25/03/2020,east",
        "03/25/2021,west",
        *(f"{1 + (i % 8):02d}/{2 + (i % 8):02d}/2020,{'east' if i % 2 == 0 else 'west'}" for i in range(60)),
    ]
    (tmp_path / "mixed").mkdir()
    mixed_scan = scan_csv(tmp_path / "mixed", "when,region", mixed_rows, **READ)
    mixed_plan = plan_analyses(
        mixed_scan,
        requests=[AnalysisRequest("grouped_temporal_distribution", field="when", partner="region")],
        registry=default_registry().runnable(),
    )
    mixed_outcome = run_second_pass(mixed_scan, tmp_path / "mixed" / "data.csv", mixed_plan)
    mixed_res = _grouped_result(mixed_outcome, "when", "region")
    assert mixed_res.excluded.ambiguous == 60
    assert mixed_res.counted == 2
    assert mixed_res.resolution is None


def test_datetimes_naive_and_aware_and_time_only_excluded(tmp_path):
    paris = timezone(timedelta(hours=2))
    rows: list[str] = []
    for i in range(120):
        cat = "day" if i % 2 == 0 else "night"
        dt_n = datetime(2024, 1 + (i % 4), 1 + (i % 15), 10, 0)  # noqa: DTZ001
        dt_a = datetime(2024, 1 + (i % 4), 1 + (i % 15), 22, 0, tzinfo=paris)
        t_only = f"{i % 24:02d}:15:00"
        rows.append(f"{dt_n.isoformat()},{dt_a.isoformat()},{t_only},{cat}")

    result = scan_csv(tmp_path, "naive,aware,clock,shift", rows, **READ)
    clock_id = next(f.id for f in result.datasets[0].fields if f.display == "clock")
    plan = forced_plan(result)
    assert all(c.field != clock_id for c in _candidates(plan))
    assert plan.relations is not None and plan.relations.grouped_temporal
    assert plan.relations.grouped_temporal[0].excluded_dates.get("time_only") == 1

    # Explicit request on a time-only column is not_applicable(time_only).
    req_plan = plan_analyses(
        result,
        requests=[AnalysisRequest("grouped_temporal_distribution", field="clock", partner="shift")],
        registry=default_registry().runnable(),
    )
    req_cand = next(c for c in _candidates(req_plan) if c.field == clock_id)
    assert req_cand.applicability.state == "not_applicable"
    assert req_cand.applicability.reasons == ["time_only"]

    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    naive_res = _grouped_result(outcome, "naive", "shift")
    aware_res = _grouped_result(outcome, "aware", "shift")
    assert naive_res.temporal_kind == "datetime_naive"
    assert aware_res.temporal_kind == "datetime_aware"
    assert aware_res.counted == 120


def test_shares_date_coder_feed_with_date_stats(tmp_path):
    rows = [
        f"{(START + timedelta(days=i % 90)).isoformat()},{'a' if i % 2 == 0 else 'b'},{i * 1.5:.2f}"
        for i in range(120)
    ]
    result = scan_csv(tmp_path, "when,cat,amount", rows, **READ)
    plan = forced_plan(result)
    outcome = run_second_pass(result, tmp_path / "data.csv", plan)

    ds = next(a for a in outcome.document.analyses if a.analyzer == "date_stats")
    gt = next(a for a in outcome.document.analyses if a.analyzer == "grouped_temporal_distribution")
    assert ds.status == "complete" and gt.status == "complete"
    assert ds.result.counted == gt.result.counted == 120


def test_scan_mismatch_raises_when_counts_disagree(tmp_path):
    rows = [
        f"{(START + timedelta(days=i)).isoformat()},{'a' if i % 2 == 0 else 'b'}"
        for i in range(80)
    ]
    result = scan_csv(tmp_path, "when,cat", rows, **READ)
    dataset = result.datasets[0]
    date_field, cat_field = dataset.fields[0], dataset.fields[1]
    reader = CellReader(result.config)
    from tabalyst.scanner.features import CategoryCoder

    d_coder = DateCoder(reader, "date", None)
    c_coder = CategoryCoder(reader, cat_field.values.frequencies.value, 30)
    d_feed = CodeFeed(d_coder)
    c_feed = CodeFeed(c_coder)
    acc = GroupedTemporalAccumulator(d_feed, c_feed, temporal_kind="date", granularity="day")
    d_codes = d_feed.convert([r.split(",")[0] for r in rows[:-1]])
    c_codes = c_feed.convert([r.split(",")[1] for r in rows[:-1]])
    acc.add(d_codes, c_codes)
    with pytest.raises(ScanMismatch, match="date column"):
        acc.check(date_field, cat_field)

    # Full rows, corrupted category value count.
    full = GroupedTemporalAccumulator(CodeFeed(d_coder), CodeFeed(c_coder), temporal_kind="date", granularity="day")
    full.add(
        d_coder.code_strings([r.split(",")[0] for r in rows]),
        c_coder.code_strings([r.split(",")[1] for r in rows]),
    )
    bad_cat = cat_field.model_copy(
        update={"values": cat_field.values.model_copy(update={"count": 10})}
    )
    with pytest.raises(ScanMismatch, match="category column"):
        full.check(date_field, bad_cat)
    assert MISSING < 0


@pytest.mark.parametrize("exposure", ["mask", "hide"])
def test_masked_and_hidden_columns_are_excluded_and_requests_rejected(tmp_path, exposure):
    rows = [
        f"{(START + timedelta(days=i)).isoformat()},{'a' if i % 2 == 0 else 'b'}"
        for i in range(80)
    ]
    result = scan_csv(tmp_path, "when,cat", rows, **READ)
    masked_cat = with_field(result, "cat", exposure=exposure)
    plan = plan_analyses(
        masked_cat,
        requests=[AnalysisRequest("grouped_temporal_distribution", field="when", partner="cat")],
        registry=default_registry().runnable(),
    )
    assert plan.relations is None
    [candidate] = _candidates(plan)
    assert candidate.applicability.state == "not_applicable"
    assert candidate.applicability.reasons == ["sensitive_exposure"]
    assert candidate.selection.state == "rejected"

    masked_date = with_field(result, "when", exposure=exposure)
    plan2 = plan_analyses(
        masked_date,
        requests=[AnalysisRequest("grouped_temporal_distribution", field="when", partner="cat")],
        registry=default_registry().runnable(),
    )
    [cand2] = _candidates(plan2)
    assert cand2.applicability.reasons == ["sensitive_exposure"]


def test_list_unassociated_and_insights_budgets_reuse_deep_json(tmp_path):
    # Independent date and category so sample Cramér's V can be 0.0 (unassociated).
    rows: list[str] = []
    for i in range(160):
        d = START + timedelta(days=30 * (i % 4))
        cat = "x" if (i // 4) % 2 == 0 else "y"
        rows.append(f"{d.isoformat()},{cat}")

    result = scan_csv(tmp_path, "when,cat", rows, **READ)
    report_plan = plan_analyses(result, forced=True, deep=DeepSettings())
    assert _candidates(report_plan) == []

    insights_deep = InsightsDeep().apply(DeepSection()).settings()
    insights_plan = plan_analyses(result, forced=True, deep=insights_deep)
    [cand] = _candidates(insights_plan)
    assert cand.exploration is not None and cand.exploration.score == 0.0

    # Budgets do not change result keys: changing max_candidates keeps the same analysis key.
    narrower = DeepSettings(grouped_temporal=GroupedTemporalSettings(list_unassociated=True, max_candidates=1))
    wider = DeepSettings(grouped_temporal=GroupedTemporalSettings(list_unassociated=True, max_candidates=50))
    p1 = plan_analyses(result, forced=True, deep=narrower)
    p2 = plan_analyses(result, forced=True, deep=wider)
    out1 = run_second_pass(result, tmp_path / "data.csv", p1, settings=narrower)
    out2 = run_second_pass(
        result, tmp_path / "data.csv", p2, settings=wider, previous=out1.document
    )
    assert out2.read_source is False
    assert _candidates(p2)[0].id in out2.reused


def test_complete_csv_sample_json_excel_and_schema_validation(tmp_path):
    rows = [
        f"{(START + timedelta(days=(i % 5) * 20)).isoformat()},{'a' if (i % 5) < 2 else 'b'}"
        for i in range(120)
    ]
    (tmp_path / "csv").mkdir()
    csv_scan = scan_csv(tmp_path / "csv", "when,cat", rows)
    csv_plan = forced_plan(csv_scan)
    [csv_cand] = _candidates(csv_plan)
    assert csv_cand.execution.requires_source is False
    csv_out = run_second_pass(csv_scan, tmp_path / "csv" / "data.csv", csv_plan)
    csv_res = _grouped_result(csv_out, "when", "cat")
    assert csv_res.source == "samples" and csv_res.counted == 120
    jsonschema.validate(json.loads(deep_document(csv_out.document)), deep_schema())

    summary, accuracy = result_summary(csv_res)
    assert "day" in summary and "categories" in summary and accuracy == "exact"
    assert ANALYSIS_LABELS["grouped_temporal_distribution"] == "Dates over time by category"

    # JSON source (including native non-string values in date column) reads source.
    records = [
        {
            "when": (START + timedelta(days=(i % 4) * 35)).isoformat(),
            "cat": "a" if i % 2 == 0 else "b",
        }
        for i in range(80)
    ]
    records[5]["when"] = 20220101
    records[6]["when"] = None
    json_path = write_json(tmp_path, "data.json", records)
    json_scan = scan(json_path, config=ScanConfig.model_validate({}))
    json_plan = forced_plan(json_scan)
    [json_cand] = _candidates(json_plan)
    assert json_cand.execution.requires_source is True
    json_out = run_second_pass(json_scan, json_path, json_plan)
    json_res = _grouped_result(json_out, "when", "cat")
    assert json_res.source == "source"
    assert json_res.counted == 78
    assert json_res.excluded.unplaced == 1
    assert json_res.excluded.date_missing == 1

    # Planner never selects automatically.
    auto_plan = plan_analyses(csv_scan)
    [auto_cand] = _candidates(auto_plan)
    assert auto_cand.selection.state == "rejected"
    assert auto_cand.selection.reason == "low_utility"
