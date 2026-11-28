# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What the second pass adds to the pages of the report (design 20, 18.14): the
panel that says what was added or left out, and the figures the analyses
complete. The renderer reads the document alone (HTML-01)."""

import json

import pytest
from scan_helpers import write_json, write_text
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.report_deep import column_analyses, result_summary, second_pass_view
from tabalyst.reporting import dataset_views, load_profile, render_report

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _source(tmp_path, rows=900):
    lines = ["customer_id,code,price,signed"]
    for n in range(rows):
        lines.append(
            f"C{n:06d},AB{n % 700 + 100},{100 + (n * 37) % 900}.{n % 100:02d},"
            f"2024-{n % 12 + 1:02d}-{n % 28 + 1:02d}"
        )
    return write_text(tmp_path, "customers.csv", "\n".join(lines) + "\n")


def _report(tmp_path, *options):
    source = _source(tmp_path)
    result = runner.invoke(app, ["report", str(source), *options])
    assert result.exit_code == 0, result.output
    path = tmp_path / "customers.json"
    return path, load_profile(path)


def test_the_second_pass_panel_lists_what_was_computed_and_what_was_left_out(tmp_path):
    _, profile = _report(tmp_path)

    view = second_pass_view(profile.analyses, profile.datasets[0].id)
    html = render_report(profile)

    assert view.available and view.mode == "auto" and view.outcome == "ran"
    assert view.metrics is not None and view.metrics.computed == len(view.rows) > 0
    assert view.source_read and view.source_verified
    assert 'id="second-pass"' in html and "Second pass" in html
    assert "Pattern validation" in html and "Distribution over time" in html
    # What the planner left out is named with its reason, in words.
    assert view.left_out or view.metrics.already_answered
    assert "Not selected" in html


def test_a_report_of_an_earlier_build_without_analyses_has_no_panel(tmp_path):
    path, _ = _report(tmp_path)
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["analyses"]
    older = write_json(tmp_path, "older.json", document)

    html = render_report(load_profile(older))

    assert 'id="second-pass"' not in html
    assert "Second pass" not in html.split("Analysis settings")[0].split("Explore the report")[-1]


def test_a_disabled_second_pass_says_so_in_the_panel(tmp_path):
    off = write_json(tmp_path, "off.json", {"deep": {"mode": "off"}})
    _, profile = _report(tmp_path, "-c", str(off))

    html = render_report(profile)
    view = second_pass_view(profile.analyses, profile.datasets[0].id)

    assert view.available and view.rows == [] and view.outcome == "disabled"
    assert "turned off" in html


def test_an_exact_distinct_count_replaces_the_one_a_scan_limit_stopped(tmp_path):
    config = write_json(tmp_path, "limit.json", {"scan": {"limits": {"max_distinct_per_field": 50}}})
    _, profile = _report(tmp_path, "-c", str(config))

    views = dataset_views(profile)
    identifiers = next(c for c in views[0].columns if c.name == "customer_id")

    assert identifiers.distinct.kind == "exact" and identifiers.distinct.source == "second_pass"
    assert identifiers.distinct.value == 900
    assert "2nd pass" in render_report(profile)


def test_a_median_the_scan_could_not_give_comes_from_the_histogram(tmp_path):
    config = write_json(tmp_path, "limit.json", {"scan": {"limits": {"max_distinct_per_field": 50}}})
    _, profile = _report(tmp_path, "-c", str(config))

    views = dataset_views(profile)
    price = next(c for c in views[0].columns if c.name == "price")

    assert price.numeric.median is None
    assert price.deep.histogram is not None and price.deep.histogram.median.accuracy == "estimated"
    html = render_report(profile)
    assert "est.</small>" in html


def test_the_validated_pattern_counts_and_the_periods_reach_their_sections(tmp_path):
    _, profile = _report(tmp_path)

    views = dataset_views(profile)
    code = next(c for c in views[0].columns if c.name == "code")
    signed = next(c for c in views[0].columns if c.name == "signed")
    html = render_report(profile)

    assert code.deep.patterns is not None and code.deep.patterns.values == 900
    assert signed.deep.periods is not None and signed.deep.periods.count == 900
    assert "Validated on every value" in html
    assert 'class="periods"' in html and "dates by day" in html


def test_every_result_has_a_sentence_and_an_accuracy(tmp_path):
    _, profile = _report(tmp_path)

    results = column_analyses(profile.analyses)
    sentences = [
        result_summary(result)
        for column in results.values()
        for result in (
            column.distinct,
            column.patterns,
            column.periods,
            column.histogram,
            column.lengths,
            column.frequencies,
        )
        if result is not None
    ]

    assert sentences and all(text and kind in ("exact", "at_least") for text, kind in sentences)


def test_a_report_of_a_scan_document_says_the_source_was_not_read(tmp_path):
    source = _source(tmp_path)
    target = tmp_path / "customers.scan.json"
    assert runner.invoke(app, ["scan", str(source), "-o", str(target)]).exit_code == 0
    assert runner.invoke(app, ["report", "--scan", str(target)]).exit_code == 0

    profile = load_profile(tmp_path / "customers.json")
    html = render_report(profile)

    assert "was not read for this report" in html
    assert "built from a scan document" in html


def test_the_validated_counts_join_the_nodes_by_id(tmp_path):
    _, profile = _report(tmp_path)

    view = next(
        c for c in dataset_views(profile)[0].columns if c.name == "code"
    ).patterns

    assert view.has_validation
    assert all(
        pattern.validated is not None for family in view.families for pattern in family.patterns
    )


def test_date_delta_and_grouped_temporal_stay_opt_in_and_summarize_under_deep(tmp_path):
    lines = ["start,end,tier"]
    for i in range(120):
        day = i % 20 + 2
        end_day = day + (-1 if i == 0 else (i % 5 + 1))
        tier = "gold" if i % 2 == 0 else "silver"
        lines.append(f"2024-03-{day:02d},2024-03-{end_day:02d},{tier}")
    source = write_text(tmp_path, "contracts.csv", "\n".join(lines) + "\n")

    plain = runner.invoke(app, ["report", str(source), "-o", str(tmp_path / "plain.html")])
    assert plain.exit_code == 0, plain.output
    plain_profile = load_profile(tmp_path / "plain.json")
    assert {
        a.analyzer for a in plain_profile.analyses.deep.analyses
    }.isdisjoint({"date_delta", "grouped_temporal_distribution"})

    deep = runner.invoke(
        app, ["report", str(source), "-o", str(tmp_path / "deep.html"), "--deep", "--yes"]
    )
    assert deep.exit_code == 0, deep.output
    deep_profile = load_profile(tmp_path / "deep.json")
    analyzers = {a.analyzer for a in deep_profile.analyses.deep.analyses}
    assert {"date_delta", "grouped_temporal_distribution"} <= analyzers
    html = render_report(deep_profile)
    assert "Elapsed duration between two dates" in html
    assert "Dates over time by category" in html
    assert "negative" in html
    assert "Cramér" in html


def test_result_summary_covers_delta_edge_cases_and_undefined_grouped_temporal(tmp_path):
    from datetime import date, timedelta

    from tabalyst.config import DateDeltaSettings, DeepSettings
    from tabalyst.scanner import ScanConfig, scan
    from tabalyst.scanner.planner import default_registry, plan_analyses
    from tabalyst.scanner.secondpass import run_second_pass
    from tabalyst.scanner.secondpass.models import (
        DateDeltaResult,
        DateOrderExclusions,
        GroupedPeriodCounts,
        GroupedPeriodSeries,
        GroupedTemporalExclusions,
        TableAssociation,
        TableAxis,
        TableClass,
    )

    empty_delta = DateDeltaResult(
        accuracy="exact",
        precision="exact",
        source="source",
        temporal_kind="date",
        unit="days",
        records=10,
        compared=0,
        excluded=DateOrderExclusions(missing=10),
        negative=0,
        zero=0,
        positive=0,
    )
    assert result_summary(empty_delta) == ("0 of 10 records compared", "exact")

    start = date(2024, 1, 1)
    rows = ["start,end"] + [
        f"{(start + timedelta(days=i)).isoformat()},"
        f"{(start + timedelta(days=i + (-2 if i == 0 else i))).isoformat()}"
        for i in range(40)
    ]
    csv_path = write_text(tmp_path, "grid.csv", "\n".join(rows) + "\n")
    scanned = scan(csv_path, config=ScanConfig())
    deep = DeepSettings(bins=10, date_delta=DateDeltaSettings(max_values=5, min_share=0.5))
    plan = plan_analyses(
        scanned, forced=True, deep=deep, registry=default_registry().runnable()
    )
    outcome = run_second_pass(scanned, csv_path, plan, settings=deep)
    grid_delta = next(a.result for a in outcome.document.analyses if a.analyzer == "date_delta")
    assert grid_delta is not None and grid_delta.accuracy == "exact_counts"
    summary_text, accuracy = result_summary(grid_delta)
    assert "quantiles estimated" in summary_text and "1 negative" in summary_text
    assert accuracy == "exact"

    undefined_grouped = GroupedPeriodCounts(
        source="samples",
        temporal_kind="date",
        granularity="month",
        date="column_1",
        date_display="when",
        categories=TableAxis(
            field="column_2",
            display="cat",
            domain="analytical",
            classes=[
                TableClass(id="c1", label="A"),
                TableClass(id="other", label="other", kind="other"),
            ],
        ),
        rows=10,
        counted=10,
        excluded=GroupedTemporalExclusions(
            date_missing=0, category_missing=0, both_missing=0, ambiguous=0, unplaced=0
        ),
        first="2024-03",
        last="2024-03",
        periods=["2024-03"],
        series=[
            GroupedPeriodSeries(total=10, counts=[10]),
            GroupedPeriodSeries(total=0, counts=[0]),
        ],
        association=TableAssociation(
            defined=False,
            n=10,
            effective_categories=1,
            effective_classes=1,
            reason="single_category",
        ),
    )
    grouped_text, grouped_acc = result_summary(undefined_grouped)
    assert "no score: only one category has rows" in grouped_text
    assert grouped_acc == "exact"
