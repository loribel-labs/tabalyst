# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Duration distribution between two date columns in the second pass (design 20.46, lot 1)."""

from __future__ import annotations

import json
import random
from datetime import UTC, date, datetime, timedelta, timezone
from fractions import Fraction

import jsonschema
import pytest
from planner_helpers import scan_csv, with_field
from scan_helpers import write_json
from second_pass_helpers import true_quantile

from tabalyst.config import DateDeltaSettings, DeepSettings
from tabalyst.report_deep import result_summary
from tabalyst.report_labels import ANALYSIS_LABELS
from tabalyst.scanner import ScanConfig, scan
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.secondpass import deep_document, run_second_pass
from tabalyst.scanner.secondpass.accumulators import ScanMismatch
from tabalyst.scanner.secondpass.date_delta import DateDeltaAccumulator
from tabalyst.scanner.secondpass.models import (
    BinnedHistogram,
    DateDeltaResult,
    DenseHistogram,
)
from tabalyst.scanner.secondpass.replay import CellReader
from tabalyst.scanner.secondpass.schema import deep_schema

START = date(2022, 1, 1)
# Cap the row sample so `sample.complete` is False on datasets with > 50 rows,
# forcing the second pass to read from the source file.
READ = {"records": {"sample": {"rows": 50, "edge": 10}}}


def _deltas(plan):
    return [c for c in plan.candidates if c.analyzer == "date_delta"]


def _results(outcome):
    return [a for a in outcome.document.analyses if a.analyzer == "date_delta"]


def _date_rows(count: int = 300, *, negative: set[int] = (), zero: set[int] = (), gaps: set[int] = ()):
    rng = random.Random(17)
    rows: list[str] = []
    deltas: list[int] = []
    for i in range(count):
        begin = START + timedelta(days=rng.randrange(500))
        if i in zero:
            delta = 0
        elif i in negative:
            delta = -(1 + rng.randrange(15))
        else:
            delta = 1 + rng.randrange(40)
        finish = begin + timedelta(days=delta)
        if i in gaps:
            rows.append(f"{begin.isoformat()},,{i}")
        else:
            rows.append(f"{begin.isoformat()},{finish.isoformat()},{i}")
            deltas.append(delta)
    return rows, deltas


def test_days_delta_produces_exact_dense_histogram_stats_and_signs(tmp_path):
    rows, deltas = _date_rows(count=300, negative={4, 99}, zero={10, 20, 30}, gaps={50})
    result = scan_csv(tmp_path, "start,end,n", rows, **READ)
    plan = plan_analyses(result, forced=True, registry=default_registry().runnable())

    [candidate] = _deltas(plan)
    assert candidate.id.startswith("date_delta:") and ">" in candidate.id
    assert candidate.display == "start and end"
    assert candidate.selection.state == "selected"
    assert candidate.execution.requires_source is True

    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    [entry] = _results(outcome)
    assert entry.status == "complete", (entry.reason, entry.detail)
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.accuracy == "exact" and found.precision == "exact"
    assert found.source == "source"
    assert found.temporal_kind == "date" and found.unit == "days"
    assert found.records == 300 and found.compared == len(deltas)
    assert found.excluded.missing == 1
    assert found.negative == 2 and found.zero == 3 and found.positive == len(deltas) - 5
    assert found.negative + found.zero + found.positive == found.compared

    assert found.numeric is not None
    assert found.numeric.min == min(deltas)
    assert found.numeric.max == max(deltas)
    assert found.numeric.sum == sum(deltas)
    assert found.numeric.mean == pytest.approx(sum(deltas) / len(deltas), rel=1e-12)
    assert found.numeric.median.status == "complete"
    expected_median = true_quantile([Fraction(d) for d in deltas], Fraction(1, 2))
    assert found.numeric.median.value == float(expected_median)

    assert isinstance(found.histogram, DenseHistogram)
    assert found.histogram.count == found.compared
    assert sum(item.count for item in found.histogram.values) == found.compared
    for level, q in zip(
        (Fraction(5, 100), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(95, 100)),
        found.quantiles,
        strict=True,
    ):
        assert q.accuracy == "exact"
        assert q.value == pytest.approx(
            float(true_quantile([Fraction(d) for d in deltas], level)), rel=1e-12
        )


def test_datetime_naive_and_aware_compute_exact_seconds_including_microseconds(tmp_path):
    base_naive = datetime(2024, 3, 1, 8, 0, 0)  # noqa: DTZ001
    paris = timezone(timedelta(hours=2))
    base_aware = datetime(2024, 3, 1, 10, 0, 0, tzinfo=paris)  # 08:00 UTC

    rows: list[str] = []
    expected_naive: list[Fraction] = []
    expected_aware: list[Fraction] = []
    for i in range(200):
        # Mix whole-second and sub-second deltas (0.5s, 1.25s, negative -0.5s).
        step_us = (i % 7 - 1) * 500_000 + i * 1_000_000
        a_n = base_naive + timedelta(minutes=i)
        b_n = a_n + timedelta(microseconds=step_us)
        a_a = base_aware + timedelta(minutes=i)
        # Same instant in UTC written with +00:00 vs +02:00.
        b_a = (a_a + timedelta(microseconds=step_us)).astimezone(UTC)
        rows.append(f"{a_n.isoformat()},{b_n.isoformat()},{a_a.isoformat()},{b_a.isoformat()}")
        expected_naive.append(Fraction(step_us, 1_000_000))
        expected_aware.append(Fraction(step_us, 1_000_000))

    result = scan_csv(tmp_path, "n1,n2,a1,a2", rows, **READ)
    plan = plan_analyses(
        result,
        requests=[
            AnalysisRequest("date_delta", field="n1", partner="n2"),
            AnalysisRequest("date_delta", field="a1", partner="a2"),
        ],
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    by_display = {entry.display: entry.result for entry in _results(outcome)}

    for label, expected in (("n1 and n2", expected_naive), ("a1 and a2", expected_aware)):
        found = by_display[label]
        assert isinstance(found, DateDeltaResult)
        assert found.unit == "seconds"
        assert found.accuracy == "exact"
        assert found.compared == 200
        assert found.negative == sum(1 for v in expected if v < 0)
        assert found.zero == sum(1 for v in expected if v == 0)
        assert found.positive == sum(1 for v in expected if v > 0)
        assert found.numeric is not None
        assert found.numeric.sum == pytest.approx(float(sum(expected)), rel=1e-12)
        assert isinstance(found.histogram, BinnedHistogram)
        assert found.histogram.bounds_source == "range"
        assert sum(found.histogram.counts) == 200


def test_constant_delta_has_zero_spread_and_no_division_by_zero(tmp_path):
    rows = []
    for i in range(120):
        d = START + timedelta(days=i)
        dt = datetime(2024, 1, 1, 9, 0, 0) + timedelta(hours=i)  # noqa: DTZ001
        rows.append(
            f"{d.isoformat()},{(d + timedelta(days=7)).isoformat()},"
            f"{dt.isoformat()},{(dt + timedelta(seconds=1, microseconds=500_000)).isoformat()}"
        )

    result = scan_csv(tmp_path, "d1,d2,t1,t2", rows, **READ)
    plan = plan_analyses(
        result,
        requests=[
            AnalysisRequest("date_delta", field="d1", partner="d2"),
            AnalysisRequest("date_delta", field="t1", partner="t2"),
        ],
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    by_display = {entry.display: entry.result for entry in _results(outcome)}

    days_res = by_display["d1 and d2"]
    assert days_res.numeric.min == 7 and days_res.numeric.max == 7
    assert days_res.numeric.population_std == 0
    assert isinstance(days_res.histogram, DenseHistogram)
    assert days_res.histogram.modes == [7]

    secs_res = by_display["t1 and t2"]
    assert secs_res.numeric.min == 1.5 and secs_res.numeric.max == 1.5
    assert secs_res.numeric.population_std == 0
    assert isinstance(secs_res.histogram, BinnedHistogram)
    assert secs_res.histogram.counts == [120]


def test_compared_zero_returns_none_numeric_and_empty_quantiles(tmp_path):
    rows = [
        f"{(START + timedelta(days=i)).isoformat()},{(datetime(2024, 1, 1) + timedelta(days=i)).isoformat()}"  # noqa: DTZ001
        for i in range(60)
    ]
    result = scan_csv(tmp_path, "d,dt", rows, **READ)
    plan = plan_analyses(
        result,
        requests=[AnalysisRequest("date_delta", field="d", partner="dt")],
        registry=default_registry().runnable(),
    )
    [entry] = _results(run_second_pass(result, tmp_path / "data.csv", plan))
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.compared == 0
    assert found.excluded.other_kind == 60
    assert found.negative == 0 and found.zero == 0 and found.positive == 0
    assert found.numeric is None
    assert found.quantiles == []
    assert found.histogram is None


def test_table_overflow_beyond_max_values_switches_to_grid_with_bounded_quantiles(tmp_path):
    rng = random.Random(21)
    deltas = [rng.randint(-200, 1000) for _ in range(350)]
    rows = [
        f"{(START + timedelta(days=i)).isoformat()},{(START + timedelta(days=i + delta)).isoformat()}"
        for i, delta in enumerate(deltas)
    ]
    deep = DeepSettings(bins=20, date_delta=DateDeltaSettings(max_values=40, min_share=0.5))
    result = scan_csv(tmp_path, "start,end", rows, **READ)
    plan = plan_analyses(result, forced=True, deep=deep, registry=default_registry().runnable())
    outcome = run_second_pass(result, tmp_path / "data.csv", plan, settings=deep)

    [entry] = _results(outcome)
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.accuracy == "exact_counts"
    assert isinstance(found.histogram, BinnedHistogram)
    assert found.histogram.bounds_source == "grid"
    assert sum(found.histogram.counts) == found.compared == 350
    assert found.numeric is not None and found.numeric.median.status == "limited"
    assert found.numeric.min == min(deltas) and found.numeric.max == max(deltas)

    truth_values = [Fraction(d) for d in deltas]
    levels = (Fraction(5, 100), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(95, 100))
    for level, q in zip(levels, found.quantiles, strict=True):
        truth = float(true_quantile(truth_values, level))
        assert q.accuracy == "estimated"
        assert q.lower is not None and q.upper is not None
        assert q.lower <= q.value <= q.upper
        assert q.lower <= truth <= q.upper


def test_large_integer_day_span_uses_binned_histogram_from_exact_table(tmp_path):
    rows = []
    for i in range(100):
        begin = date(1900, 1, 1) + timedelta(days=i)
        span = 10 if i % 2 == 0 else 75_000 + i
        end = begin + timedelta(days=span)
        rows.append(f"{begin.isoformat()},{end.isoformat()}")
    result = scan_csv(tmp_path, "start,end", rows, **READ)
    plan = plan_analyses(result, forced=True, registry=default_registry().runnable())
    [entry] = _results(run_second_pass(result, tmp_path / "data.csv", plan))
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.accuracy == "exact"
    assert isinstance(found.histogram, BinnedHistogram)
    assert found.histogram.bounds_source == "range"
    assert all(q.accuracy == "exact" for q in found.quantiles)


def test_exclusions_and_ambiguous_date_resolution(tmp_path):
    rows = []
    for i in range(250):
        day = 1 + (i % 12)
        first = f"{(i % 28) + 1:02d}/{day:02d}/2020"  # 25/03/2020 proves DMY
        second = f"{(i % 28) + 1:02d}/{day:02d}/2021"
        rows.append(f"{first},{second}")
    rows[5] = "03/04/2020,03/04/2020"
    rows[10] = ",03/04/2021"
    rows[11] = "03/04/2020,not_a_date"

    result = scan_csv(tmp_path, "a,b", rows, **READ)
    plan = plan_analyses(result, forced=True, registry=default_registry().runnable())
    [entry] = _results(run_second_pass(result, tmp_path / "data.csv", plan))
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.excluded.missing == 1
    assert found.excluded.not_a_date == 1
    assert found.excluded.ambiguous == 0
    assert found.compared == 248
    assert found.resolution_first is not None and found.resolution_first.order == "DMY"
    assert found.resolution_second is not None and found.resolution_second.order == "DMY"

    # Mixed DMY + MDY evidence leaves ambiguous dates unresolved and excluded.
    mixed_dir = tmp_path / "mixed"
    mixed_dir.mkdir()
    mixed_rows = [
        "25/03/2020,25/03/2021",
        "03/25/2020,26/03/2021",
        *(f"{1 + (i % 8):02d}/{2 + (i % 8):02d}/2020,{1 + (i % 8):02d}/{2 + (i % 8):02d}/2021" for i in range(60)),
    ]
    mixed_scan = scan_csv(mixed_dir, "a,b", mixed_rows, **READ)
    mixed_plan = plan_analyses(
        mixed_scan,
        requests=[AnalysisRequest("date_delta", field="a", partner="b")],
        registry=default_registry().runnable(),
    )
    [mixed_entry] = _results(run_second_pass(mixed_scan, mixed_dir / "data.csv", mixed_plan))
    mixed_res = mixed_entry.result
    assert mixed_res.excluded.ambiguous == 60
    assert mixed_res.compared == 2
    assert mixed_res.resolution_first is None


def test_scan_mismatch_raises_when_scan_counts_disagree(tmp_path):
    rows, _ = _date_rows(count=80)
    result = scan_csv(tmp_path, "start,end,n", rows, **READ)
    dataset = result.datasets[0]
    first, second = dataset.fields[0], dataset.fields[1]

    accumulator = DateDeltaAccumulator(
        (first, CellReader(result.config), None, "date"),
        (second, CellReader(result.config), None, "date"),
        max_values=100_000,
        bins=100,
    )
    accumulator.add_sample(
        [r.split(",")[0] for r in rows[:-1]],
        [r.split(",")[1] for r in rows[:-1]],
    )
    with pytest.raises(ScanMismatch, match="records"):
        accumulator.check(dataset, first, second)

    # Corrupt temporal count on second field to verify per-column ScanMismatch check.
    broken_field = second.model_copy(
        update={
            "temporal": second.temporal.model_copy(
                update={
                    "value": second.temporal.value.model_copy(
                        update={
                            "kinds": [
                                second.temporal.value.kinds[0].model_copy(update={"count": 1})
                            ]
                        }
                    )
                }
            )
        }
    )
    full = DateDeltaAccumulator(
        (first, CellReader(result.config), None, "date"),
        (second, CellReader(result.config), None, "date"),
        max_values=100_000,
        bins=100,
    )
    full.add_sample([r.split(",")[0] for r in rows], [r.split(",")[1] for r in rows])
    with pytest.raises(ScanMismatch, match="second dates"):
        full.check(dataset, first, broken_field)


@pytest.mark.parametrize("exposure", ["mask", "hide"])
def test_masked_and_hidden_columns_are_excluded_and_requests_rejected(tmp_path, exposure):
    rows, _ = _date_rows(count=80)
    result = scan_csv(tmp_path, "start,end,n", rows, **READ)
    result = with_field(result, "end", exposure=exposure)
    plan = plan_analyses(
        result,
        requests=[AnalysisRequest("date_delta", field="start", partner="end")],
        registry=default_registry().runnable(),
    )
    assert plan.relations is not None and plan.relations.deltas
    assert plan.relations.deltas[0].excluded.get("sensitive_exposure") == 1
    [candidate] = _deltas(plan)
    assert candidate.applicability.state == "not_applicable"
    assert candidate.applicability.reasons == ["sensitive_exposure"]
    assert candidate.selection.state == "rejected"


def test_complete_csv_sample_answers_without_reading_source(tmp_path):
    rows, deltas = _date_rows(count=120, zero={2}, negative={5})
    result = scan_csv(tmp_path, "start,end,n", rows)  # default row_sample.rows=1000 >= 120
    plan = plan_analyses(result, forced=True, registry=default_registry().runnable())
    [candidate] = _deltas(plan)
    assert candidate.execution.requires_source is False

    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    [entry] = _results(outcome)
    found = entry.result
    assert isinstance(found, DateDeltaResult)
    assert found.source == "samples"
    assert found.compared == len(deltas)
    assert found.numeric is not None and found.numeric.sum == sum(deltas)


def test_json_and_excel_sources_produce_exact_deltas(tmp_path):
    records = []
    for i in range(60):
        begin = START + timedelta(days=i)
        end = begin + timedelta(days=5)
        records.append({"start": begin.isoformat(), "end": end.isoformat()})
    records[3]["end"] = 20220101
    records[4]["end"] = None
    json_path = write_json(tmp_path, "data.json", records)
    json_scan = scan(json_path, config=ScanConfig.model_validate({}))
    json_plan = plan_analyses(json_scan, forced=True, registry=default_registry().runnable())
    [json_cand] = _deltas(json_plan)
    assert json_cand.execution.requires_source is True
    [json_entry] = _results(run_second_pass(json_scan, json_path, json_plan))
    assert json_entry.result.compared == 58
    assert json_entry.result.excluded.not_a_date == 1
    assert json_entry.result.excluded.missing == 1

    xlsxwriter = pytest.importorskip("xlsxwriter")
    xlsx_path = tmp_path / "data.xlsx"
    book = xlsxwriter.Workbook(str(xlsx_path))
    sheet = book.add_worksheet("Items")
    fmt = book.add_format({"num_format": "yyyy-mm-dd"})
    sheet.write_row(0, 0, ["start", "end"])
    for i in range(1, 61):
        begin = datetime(2022, 1, 1) + timedelta(days=i)  # noqa: DTZ001
        sheet.write_datetime(i, 0, begin, fmt)
        sheet.write_datetime(i, 1, begin + timedelta(days=10), fmt)
    book.close()
    xlsx_scan = scan(xlsx_path, config=ScanConfig.model_validate({"excel": {"dataset_path": "$.Items"}}))
    xlsx_plan = plan_analyses(xlsx_scan, forced=True, registry=default_registry().runnable())
    [xlsx_entry] = _results(run_second_pass(xlsx_scan, xlsx_path, xlsx_plan))
    assert xlsx_entry.result.compared == 60
    assert xlsx_entry.result.numeric.sum == 600


def test_planner_never_picks_automatically_and_document_validates_schema(tmp_path):
    rows, _ = _date_rows(count=80)
    result = scan_csv(tmp_path, "start,end,n", rows, **READ)

    automatic = plan_analyses(result)
    [auto_cand] = _deltas(automatic)
    assert auto_cand.selection.state == "rejected"
    assert auto_cand.selection.reason == "low_utility"

    # Reversed explicit request stays directed (end > start, negative deltas).
    asked = plan_analyses(
        result,
        requests=[AnalysisRequest("date_delta", field="end", partner="start")],
        registry=default_registry().runnable(),
    )
    reverse = next(c for c in _deltas(asked) if c.display == "end and start")
    assert reverse.selection.state == "selected"
    outcome = run_second_pass(result, tmp_path / "data.csv", asked)
    rev_entry = next(a for a in _results(outcome) if a.display == "end and start")
    assert rev_entry.result.negative == 80
    jsonschema.validate(json.loads(deep_document(outcome.document)), deep_schema())

    summary, accuracy = result_summary(rev_entry.result)
    assert "days" in summary and accuracy == "exact"
    assert ANALYSIS_LABELS["date_delta"] == "Elapsed duration between two dates"
