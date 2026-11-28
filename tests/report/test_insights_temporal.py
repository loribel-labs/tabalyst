# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Grouped temporal series (``grouped_periods``) and elapsed duration distributions
(``date_delta``) on Tabalyst Insights Date and Category pages
(``docs/dev/insights/design.md`` 4.5 and 4.6).
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.insights_categories import category_dashboard
from tabalyst.insights_dates import date_dashboard
from tabalyst.models import AnalysesBlock, ReportProfile
from tabalyst.report_plan import ReportDeep
from tabalyst.reporting import dataset_views, load_profile, render_insights_column
from tabalyst.scanner.models import Complete, NumericCoverage, NumericStats
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    BinnedHistogram,
    DateDeltaResult,
    DateOrderExclusions,
    DenseHistogram,
    GroupedPeriodCounts,
    GroupedPeriodSeries,
    GroupedTemporalExclusions,
    OutsideBins,
    Quantile,
    TableAssociation,
    TableAxis,
    TableClass,
    ValueCountNumber,
)

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _data(page: str) -> dict:
    found = re.search(
        r'<script type="application/json" data-ins-data>(.*?)</script>', page, re.DOTALL
    )
    assert found is not None
    return json.loads(found.group(1).replace("\\u0026", "&"))


def _all_data(page: str) -> list[dict]:
    return [
        json.loads(match.replace("\\u0026", "&"))
        for match in re.findall(
            r'<script type="application/json" data-ins-data>(.*?)</script>', page, re.DOTALL
        )
    ]


def _write_temporal_csv(path: Path) -> None:
    from datetime import date, timedelta

    start = date(2025, 1, 1)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "region", "amount", "ordered_on", "shipped_on"])
        regions = ["north", "south", "east"]
        for n in range(180):
            ordered_date = start + timedelta(days=n)
            # Keep ordered_on <= shipped_on everywhere so date_delta pairs order cleanly.
            lag = 0 if n % 15 == 0 else (n % 5) + 1
            shipped_date = ordered_date + timedelta(days=lag)
            region = regions[0] if ordered_date.month <= 2 and n % 2 == 0 else regions[n % 3]
            writer.writerow(
                [
                    n + 1,
                    region,
                    round(50 + n * 1.37, 2),
                    ordered_date.isoformat(),
                    shipped_date.isoformat(),
                ]
            )


def test_date_and_category_pages_render_grouped_periods_and_date_deltas(tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    _write_temporal_csv(source)
    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    folder = tmp_path / "orders.insights"
    ordered_page = (folder / "col-04-ordered-on.html").read_text(encoding="utf-8")
    shipped_page = (folder / "col-05-shipped-on.html").read_text(encoding="utf-8")
    region_page = (folder / "col-02-region.html").read_text(encoding="utf-8")

    # Date page has Over time, Numbers over time, Over time by category, and Elapsed durations.
    ordered_ids = re.findall(r'<section class="panel" id="([a-z-]+)"', ordered_page)
    assert ordered_ids == ["summary", "over-time", "by-date", "grouped-time", "date-deltas"]
    assert '<p class="eyebrow">04 / Over time by category</p>' in ordered_page
    assert '<p class="eyebrow">05 / Elapsed durations</p>' in ordered_page
    assert "<code>ordered_on</code> → <code>shipped_on</code>" in ordered_page

    # Partner date page also shows the delta pair with clear first -> second orientation.
    assert 'id="date-deltas"' in shipped_page
    assert "<code>ordered_on</code> → <code>shipped_on</code>" in shipped_page

    ordered_data = _data(ordered_page)
    assert ordered_data["grouped_times"]
    gt = ordered_data["grouped_times"][0]
    assert gt["display"] == "region"
    assert sum(gt["totals"]) == gt["counted"] == 180
    assert sum(s["total"] for s in gt["series"]) == gt["counted"]
    assert ordered_data["deltas"]
    delta = ordered_data["deltas"][0]
    assert delta["first"] == "ordered_on"
    assert delta["second"] == "shipped_on"
    assert delta["unit"] == "days"
    assert delta["compared"] == 180
    assert delta["dense"] is True

    # Category page has By category and Over time (grouped_periods).
    region_ids = re.findall(r'<section class="panel" id="([a-z-]+)"', region_page)
    assert region_ids == ["summary", "by-category", "category-over-time"]
    assert '<p class="eyebrow">03 / Over time</p>' in region_page
    region_data = _data(region_page)
    assert len(region_data["grouped_times"]) == 2
    assert {item["display"] for item in region_data["grouped_times"]} == {
        "ordered_on",
        "shipped_on",
    }
    # Tables hold all figures without JS.
    assert '<th scope="row">2025-01-01</th>' in region_page
    assert "Cramér's V" in region_page


def test_category_page_with_only_dates_shows_over_time_without_by_category(tmp_path: Path) -> None:
    source = tmp_path / "events.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["kind", "occurred_on"])
        for n in range(120):
            kind = "alpha" if n % 3 == 0 else "beta"
            month = (n % 4) + 1
            writer.writerow([kind, f"2025-{month:02d}-{(n % 20) + 1:02d}"])

    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    kind_page = (tmp_path / "events.insights" / "col-01-kind.html").read_text(encoding="utf-8")
    ids = re.findall(r'<section class="panel" id="([a-z-]+)"', kind_page)
    assert ids == ["summary", "category-over-time"]
    assert '<p class="eyebrow">02 / Over time</p>' in kind_page
    assert 'href="#category-over-time"><small>02</small>Over time</a>' in kind_page


def test_mask_or_hide_excludes_grouped_temporal_and_date_delta_pairs(tmp_path: Path) -> None:
    source = tmp_path / "sensitive.csv"
    _write_temporal_csv(source)
    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    profile = load_profile(tmp_path / "sensitive.insights.json")
    dataset_profile = profile.report.datasets[0]
    by_name = {col.name: col for col in dataset_profile.columns}
    # Mask the category column and the second date column in the profile copy.
    masked_cols = [
        col.model_copy(update={"exposure": "mask"})
        if col.id in (by_name["region"].id, by_name["shipped_on"].id)
        else col
        for col in dataset_profile.columns
    ]
    masked_profile = profile.model_copy(
        update={
            "report": profile.report.model_copy(
                update={"datasets": [dataset_profile.model_copy(update={"columns": masked_cols})]}
            )
        }
    )
    ds_view = dataset_views(masked_profile)[0]
    col_by_name = {col.name: col for col in ds_view.columns}

    # ordered_on is visible, but region and shipped_on are masked: neither grouped nor delta appears.
    ordered_dash = date_dashboard(masked_profile, ds_view, col_by_name["ordered_on"])
    assert ordered_dash is not None
    assert ordered_dash.grouped_times == []
    assert ordered_dash.deltas == []

    # Masked category and masked date produce no dashboard at all.
    assert category_dashboard(masked_profile, ds_view, col_by_name["region"]) is None
    assert date_dashboard(masked_profile, ds_view, col_by_name["shipped_on"]) is None


def _synthetic_base(tmp_path: Path) -> tuple[ReportProfile, str]:
    source = tmp_path / "base.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cat", "d1", "d2"])
        for n in range(60):
            writer.writerow(
                [
                    "a<script>" if n % 2 == 0 else "b",
                    f"2025-01-{(n % 20) + 1:02d}",
                    f"2025-02-{(n % 20) + 1:02d}",
                ]
            )
    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output
    return load_profile(tmp_path / "base.insights.json"), str(source)


def test_degenerate_date_delta_and_grouped_periods_render_cleanly(tmp_path: Path) -> None:
    profile, _ = _synthetic_base(tmp_path)
    ds_view = dataset_views(profile)[0]
    cols = {c.name: c for c in ds_view.columns}
    cat_col = cols["cat"]
    d1_col = cols["d1"]
    d2_col = cols["d2"]

    # 1. compared == 0 delta, 2. constant min == max BinnedHistogram delta, 3. counted == 0 grouped
    empty_delta = DateDeltaResult(
        accuracy="exact",
        precision="exact",
        source="source",
        temporal_kind="date",
        unit="days",
        records=60,
        compared=0,
        excluded=DateOrderExclusions(missing=60),
        negative=0,
        zero=0,
        positive=0,
        numeric=None,
        quantiles=[],
        histogram=None,
    )
    constant_binned_delta = DateDeltaResult(
        accuracy="exact_counts",
        precision="float64",
        source="source",
        temporal_kind="datetime_naive",
        unit="seconds",
        records=60,
        compared=60,
        excluded=DateOrderExclusions(),
        negative=0,
        zero=0,
        positive=60,
        numeric=NumericStats(
            count=60,
            native_count=0,
            text_count=60,
            min=3600.0,
            max=3600.0,
            sum=216000.0,
            mean=3600.0,
            population_variance=0.0,
            population_std=0.0,
            positive=60,
            negative=0,
            zero=0,
            integral_decimals=0,
            median=Complete(value=3600.0),
            coverage=NumericCoverage(of=60, share=1.0),
        ),
        quantiles=[
            Quantile(level=0.5, value=3600.0, accuracy="estimated", lower=3600.0, upper=3600.0)
        ],
        histogram=BinnedHistogram(
            strategy="linear",
            requested_strategy="linear",
            bounds_source="grid",
            count=60,
            min=3600.0,
            max=3600.0,
            edges=[3600.0, 3600.0],
            counts=[60],
            outside=OutsideBins(below=0, above=0),
            median=Quantile(level=0.5, value=3600.0, accuracy="estimated"),
            quantiles=[Quantile(level=0.5, value=3600.0, accuracy="estimated")],
        ),
    )
    empty_grouped = GroupedPeriodCounts(
        source="source",
        temporal_kind="date",
        granularity="month",
        date=d1_col.id,
        date_display=d1_col.name,
        categories=TableAxis(
            field=cat_col.id,
            display=cat_col.name,
            domain="analytical",
            classes=[TableClass(id="c0", kind="value", label="a<script>")],
        ),
        rows=60,
        counted=0,
        excluded=GroupedTemporalExclusions(
            date_missing=60, category_missing=0, both_missing=0, ambiguous=0, unplaced=0
        ),
        periods=[],
        series=[GroupedPeriodSeries(total=0, counts=[])],
        association=TableAssociation(
            defined=False, n=0, effective_categories=0, effective_classes=0, reason="too_few_rows"
        ),
    )

    # Preserve temporal_distribution results so date_dashboard has periods too.
    assert profile.analyses is not None and profile.analyses.deep is not None
    kept = [
        item
        for item in profile.analyses.deep.analyses
        if item.analyzer not in ("date_delta", "grouped_temporal_distribution")
    ]
    kept.extend(
        [
            AnalysisResult(
                id=f"date_delta:rows:{d1_col.id}>{d2_col.id}",
                analyzer="date_delta",
                analyzer_version=1,
                dataset=ds_view.id,
                field=d1_col.id,
                partner=d2_col.id,
                display=f"{d1_col.name} > {d2_col.name}",
                method="delta_distribution",
                parameters={},
                key="k1",
                status="complete",
                result=empty_delta,
            ),
            AnalysisResult(
                id=f"date_delta:rows:{d2_col.id}>{d1_col.id}",
                analyzer="date_delta",
                analyzer_version=1,
                dataset=ds_view.id,
                field=d2_col.id,
                partner=d1_col.id,
                display=f"{d2_col.name} > {d1_col.name}",
                method="delta_distribution",
                parameters={},
                key="k2",
                status="complete",
                result=constant_binned_delta,
            ),
            AnalysisResult(
                id=f"grouped_temporal_distribution:rows:{d1_col.id}>{cat_col.id}",
                analyzer="grouped_temporal_distribution",
                analyzer_version=1,
                dataset=ds_view.id,
                field=d1_col.id,
                partner=cat_col.id,
                display=f"{d1_col.name} > {cat_col.name}",
                method="grouped_periods",
                parameters={},
                key="k3",
                status="complete",
                result=empty_grouped,
            ),
        ]
    )
    synth = profile.model_copy(
        update={
            "analyses": AnalysesBlock.model_construct(
                mode="forced",
                outcome="ran",
                deep=ReportDeep.model_construct(analyses=kept),
            )
        }
    )

    html = render_insights_column(synth, ds_view, d1_col, "../base.insights.html")
    assert 'id="grouped-time"' in html
    assert 'id="date-deltas"' in html
    assert "No comparable records were found for this pair." in html
    assert "Exact counts · quantiles estimated" in html or "quantiles estimated" in html
    assert "<script>alert" not in html
    # Escaped in HTML and JSON.
    cat_html = render_insights_column(synth, ds_view, cat_col, "../base.insights.html")
    assert "a<script>" not in cat_html.split("<script type=\"application/json\"")[0]
    assert all(isinstance(block, dict) for block in _all_data(html))


def test_dense_histogram_and_mixed_numeric_category_ids_stay_unique(tmp_path: Path) -> None:
    source = tmp_path / "mixed.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["tier", "amount", "d1", "d2"])
        for n in range(150):
            tier = (n % 4) + 1
            writer.writerow(
                [
                    tier,
                    round(tier * 100 + (n % 5), 2),
                    f"2025-{(n % 3) + 1:02d}-01",
                    f"2025-{(n % 3) + 1:02d}-{(n % 4) + 5:02d}",
                ]
            )

    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    tier_page = (tmp_path / "mixed.insights" / "col-01-tier.html").read_text(encoding="utf-8")
    ids = re.findall(r'<section class="panel" id="([a-z-]+)"', tier_page)
    assert len(ids) == len(set(ids))
    assert "as-category" in ids
    assert "category-over-time" in ids
    # Every section number in sidebar matches sequential order.
    assert '<a class="rep-tab" href="#as-category"><small>07</small>As a category</a>' in tier_page
    assert '<a class="rep-tab" href="#category-over-time"><small>08</small>Over time</a>' in tier_page

    # DenseHistogram renders exact integer values in the table.
    d1_page = (tmp_path / "mixed.insights" / "col-03-d1.html").read_text(encoding="utf-8")
    assert "Value (days)" in d1_page
    assert "DenseHistogram" not in d1_page
    delta_payload = _data(d1_page)["deltas"][0]
    assert delta_payload["dense"] is True
    assert [b[0] for b in delta_payload["bins"]] == [4.0, 5.0, 6.0, 7.0]
    assert DenseHistogram.model_fields["kind"].default == "dense_counts"
    assert ValueCountNumber(value=4, count=1).count == 1
