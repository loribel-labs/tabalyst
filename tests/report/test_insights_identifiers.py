# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Identifier column pages for Tabalyst Insights (docs/dev/insights/design.md 4.8)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.identifier_uniqueness.models import (
    IdentifierUniqueness,
    NearUnique,
    UniquenessBlock,
    UniquenessEvidence,
    UniquenessExplanation,
    UniquenessScope,
)
from tabalyst.insights_identifiers import identifier_dashboard
from tabalyst.models import ReportProfile
from tabalyst.reporting import dataset_views, load_profile, render_insights_column
from tabalyst.scanner.models import LengthCount
from tabalyst.scanner.planner.facts import ROOT_FIELD
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    CrosstabResult,
    DuplicateResult,
    DuplicateRowsResult,
    DuplicatesLimited,
    DuplicateValue,
    FormClasses,
    FormCount,
    FormsResult,
    LengthDistribution,
    PurityFigure,
    RepeatedValues,
    ResidualResult,
    ResidualTable,
    ResidualValue,
    TableAssociation,
    TableAxis,
    TableClass,
    TableExceptions,
    TableExclusions,
    TableFeature,
    TablePurity,
)

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _extract_payloads(html: str) -> list[dict[str, object]]:
    raw = re.findall(r'<script type="application/json" data-ins-data>(.*?)</script>', html)
    return [json.loads(item) for item in raw]


def _dummy_analysis(
    analysis_id: str,
    analyzer: str,
    field: str,
    result: object,
    *,
    dataset: str = "rows",
    partner: str | None = None,
    status: str = "complete",
) -> AnalysisResult:
    return AnalysisResult(
        id=analysis_id,
        analyzer=analyzer,
        analyzer_version=1,
        dataset=dataset,
        field=field,
        partner=partner,
        display=field,
        method="exact",
        parameters={},
        key=f"k-{analysis_id}",
        status=status,  # type: ignore[arg-type]
        result=result,  # type: ignore[arg-type]
    )


def _with_analyses(profile: ReportProfile, items: list[AnalysisResult]) -> ReportProfile:
    assert profile.analyses is not None and profile.analyses.deep is not None
    return profile.model_copy(
        update={
            "analyses": profile.analyses.model_copy(
                update={"deep": profile.analyses.deep.model_copy(update={"analyses": items})}
            )
        }
    )


def _make_identifier_csv(path: Path, n: int = 120) -> Path:
    lines = ["raw_id,dedup_id,near_id,miss_id,segment"]
    for i in range(n):
        raw_id = f"RID-{i:04d}"
        dedup_id = f"DID-{i:04d}"
        near_id = "NID-0001" if i in (5, 25) else ("NID-0002" if i == 50 else f"NID-{i:04d}")
        miss_id = "" if i in (0, 10) else f"MID-{i:04d}"
        seg = "alpha" if i % 2 == 0 else "beta"
        lines.append(f"{raw_id},{dedup_id},{near_id},{miss_id},{seg}")
    lines.append(lines[1])
    lines.append(lines[2])
    lines.append(lines[4])
    csv_path = path / "identifiers.csv"
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return csv_path


def test_insights_identifiers_cli_and_uniqueness_cases(tmp_path: Path) -> None:
    """Identifier columns render #id-uniqueness, #id-duplicates and #id-structure end to end."""
    csv_path = _make_identifier_csv(tmp_path)
    res = runner.invoke(
        app,
        ["insights", str(csv_path), "--yes"],
        env={"COLUMNS": "120"},
    )
    assert res.exit_code == 0, res.output

    folder = tmp_path / "identifiers.insights"
    near_page = (folder / "col-03-near-id.html").read_text(encoding="utf-8")
    miss_page = (folder / "col-04-miss-id.html").read_text(encoding="utf-8")
    raw_page = (folder / "col-01-raw-id.html").read_text(encoding="utf-8")

    assert 'id="id-uniqueness"' in near_page
    assert 'id="id-duplicates"' in near_page
    assert 'id="id-structure"' in near_page
    assert 'data-chart="id-uniqueness"' in near_page
    assert 'data-chart="id-near"' in near_page
    assert 'data-chart="id-duplicates"' in near_page
    assert "echarts.min.js" in near_page

    assert 'id="id-uniqueness"' in miss_page
    assert "Missing IDs" in miss_page
    assert "uq-E" in miss_page

    assert "uq-B" in raw_page or "uq-A" in raw_page
    assert 'id="text-overview"' not in raw_page

    ids = re.findall(r'\sid="([^"]+)"', near_page)
    assert len(ids) == len(set(ids)), f"duplicate id attributes found: {ids}"


def test_insights_identifiers_null_failed_and_population_too_small(tmp_path: Path) -> None:
    """Case D (not established), failed status, and population_too_small are handled safely."""
    csv_path = _make_identifier_csv(tmp_path, n=60)
    res = runner.invoke(app, ["insights", str(csv_path), "--yes"])
    assert res.exit_code == 0, res.output

    profile = load_profile(tmp_path / "identifiers.insights.json")
    ds_view = dataset_views(profile)[0]
    col = next(c for c in ds_view.columns if c.name == "near_id")
    assert col.summary is not None

    case_d = IdentifierUniqueness(
        status="not_assessed",
        interpretation="not_assessed",
        reason="duplicates_disabled",
        scope=UniquenessScope(
            dataset=ds_view.id,
            source_records=63,
            distinct_records=None,
            eligible_id_values=63,
            missing_id_positions=0,
            id_value_domain="analytical",
            row_identity="full_decoded_csv_row_v1",
            complete=True,
        ),
        raw=UniquenessBlock(unique=False, id_distinct=60, id_redundant=3),
        after_row_deduplication=UniquenessBlock(unique=None, id_distinct=None, id_redundant=None),
        explanation=UniquenessExplanation(
            duplicate_row_extra_copies=None,
            id_repetitions_explained=None,
            id_repetitions_residual=None,
        ),
        evidence=UniquenessEvidence(id_cardinality=None, duplicate_rows=None, source_sha256="abc"),
        near_unique=None,
    )
    col_d = col.model_copy(
        update={"summary": col.summary.model_copy(update={"identifier_uniqueness": case_d})}
    )
    html_d = render_insights_column(profile, ds_view, col_d, "../insights.html")
    assert "not established" in html_d
    assert 'data-chart="id-uniqueness"' in html_d
    payload_d = _extract_payloads(html_d)[-1]
    uq_obj = payload_d["id_uniqueness"]
    assert isinstance(uq_obj, dict)
    seg_labels = [s["label"] for s in uq_obj["segments"]]
    assert "Redundant ID occurrences" in seg_labels

    failed_uq = case_d.model_copy(
        update={
            "status": "failed",
            "reason": "computation_error",
            "raw": UniquenessBlock(unique=None, id_distinct=None, id_redundant=None),
        }
    )
    col_failed = col.model_copy(
        update={"summary": col.summary.model_copy(update={"identifier_uniqueness": failed_uq})}
    )
    idd_failed = identifier_dashboard(profile, ds_view, col_failed)
    assert idd_failed is not None and idd_failed.uniqueness is not None
    assert not idd_failed.uniqueness.has_chart
    html_failed = render_insights_column(
        profile, ds_view, col_failed, "../insights.html"
    )
    assert '<div class="chart" data-chart="id-uniqueness"' not in html_failed
    assert "not established" in html_failed

    small_uq = case_d.model_copy(
        update={
            "status": "complete",
            "interpretation": "repeated_between_distinct_records",
            "reason": None,
            "scope": case_d.scope.model_copy(update={"distinct_records": 40}),
            "after_row_deduplication": UniquenessBlock(unique=False, id_distinct=38, id_redundant=2),
            "explanation": UniquenessExplanation(
                duplicate_row_extra_copies=23,
                id_repetitions_explained=1,
                id_repetitions_residual=2,
            ),
            "near_unique": NearUnique(
                signal="population_too_small",
                residual_repetitions=2,
                distinct_records=40,
                tolerance=0,
                limiting_bound=None,
            ),
        }
    )
    col_small = col.model_copy(
        update={"summary": col.summary.model_copy(update={"identifier_uniqueness": small_uq})}
    )
    idd_small = identifier_dashboard(profile, ds_view, col_small)
    assert idd_small is not None and idd_small.uniqueness is not None
    assert idd_small.uniqueness.has_chart
    assert not idd_small.uniqueness.has_near_chart


def test_insights_identifiers_exposure_mask_and_hide(tmp_path: Path) -> None:
    """mask/hide omit all raw values; validated sensitive_forms only appear under mask."""
    csv_path = tmp_path / "secret_ids.csv"
    lines = ["secret_id,flag"]
    for i in range(60):
        val = "10.0.0.1" if i < 20 else ("10.0.1.2" if i < 40 else f"10.0.2.{i}")
        lines.append(f"{val},a")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    res = runner.invoke(
        app,
        ["insights", str(csv_path), "--yes"],
        env={"COLUMNS": "120"},
    )
    assert res.exit_code == 0, res.output

    profile = load_profile(tmp_path / "secret_ids.insights.json")
    ds_view = dataset_views(profile)[0]
    col = next(c for c in ds_view.columns if c.name == "secret_id")
    assert col.summary is not None
    uq_stub = IdentifierUniqueness(
        status="complete",
        interpretation="repeated_between_distinct_records",
        reason=None,
        scope=UniquenessScope(
            dataset=ds_view.id,
            source_records=60,
            distinct_records=60,
            eligible_id_values=60,
            missing_id_positions=0,
            id_value_domain="analytical",
            row_identity="full_decoded_csv_row_v1",
            complete=True,
        ),
        raw=UniquenessBlock(unique=False, id_distinct=22, id_redundant=38),
        after_row_deduplication=UniquenessBlock(unique=False, id_distinct=22, id_redundant=38),
        explanation=UniquenessExplanation(
            duplicate_row_extra_copies=0,
            id_repetitions_explained=0,
            id_repetitions_residual=38,
        ),
        evidence=UniquenessEvidence(id_cardinality=None, duplicate_rows=None, source_sha256="abc"),
        near_unique=None,
    )
    col = col.model_copy(
        update={
            "classification": col.classification.model_copy(
                update={"family": "identifier", "type": "id"}
            ),
            "summary": col.summary.model_copy(update={"identifier_uniqueness": uq_stub}),
        }
    )
    deep = profile.analyses.deep if profile.analyses is not None else None
    assert deep is not None

    secret_val = "SECRET-RAW-999"
    valid_forms = FormsResult(
        accuracy="exact",
        exposure="mask",
        values=60,
        forms=2,
        complete=True,
        untracked=0,
        min_count=5,
        listed=[FormCount(form="99.9.9.9", count=40), FormCount(form="99.9.9.99", count=20)],
        other_forms=0,
        other_values=0,
        classes=FormClasses(
            detector="ip_address",
            listed=[FormCount(form="ipv4_private", count=60)],
            other=0,
            unclassified=0,
        ),
    )
    dup_res = DuplicateResult(
        accuracy="exact",
        computed_from="source",
        records=True,
        values=60,
        distinct=22,
        redundant=38,
        unique=False,
        repeated=RepeatedValues(
            distinct=2,
            occurrences=40,
            tracked=1,
            untracked=0,
            complete=True,
            truncated=False,
            listed=[DuplicateValue(value=secret_val, count=20, first_record=1)],
        ),
    )
    items = [
        it
        for it in deep.analyses
        if it.analyzer not in ("duplicates_report", "sensitive_forms")
    ]
    items.extend(
        [
            _dummy_analysis(
                "dr1",
                "duplicate_rows_count",
                ROOT_FIELD,
                DuplicateRowsResult(
                    accuracy="exact",
                    identity="full_decoded_csv_row_v1",
                    calculation_version=1,
                    records=60,
                    distinct_rows=57,
                    extra_copies=3,
                    duplicate_groups=2,
                    storage="memory",
                ),
                dataset=ds_view.id,
            ),
            _dummy_analysis("d1", "duplicates_report", col.id, dup_res, dataset=ds_view.id),
            _dummy_analysis("f1", "sensitive_forms", col.id, valid_forms, dataset=ds_view.id),
        ]
    )
    prof_with_forms = _with_analyses(profile, items)

    col_hide = col.model_copy(update={"exposure": "hide"})
    html_hide = render_insights_column(
        prof_with_forms, ds_view, col_hide, "../insights.html"
    )
    assert 'id="id-uniqueness"' in html_hide
    assert 'id="id-duplicates"' in html_hide
    assert "Whole-row copies" in html_hide
    assert 'id="id-structure"' not in html_hide
    assert secret_val not in html_hide
    assert "99.9.9.9" not in html_hide
    assert "ipv4_private" not in html_hide
    assert '<h3 class="subh">Repeated values</h3>' not in html_hide
    assert '<div class="chart" data-chart="id-duplicates"' not in html_hide

    col_mask = col.model_copy(update={"exposure": "mask"})
    html_mask = render_insights_column(
        prof_with_forms, ds_view, col_mask, "../insights.html"
    )
    assert 'id="id-uniqueness"' in html_mask
    assert 'id="id-structure"' in html_mask
    assert "99.9.9.9" in html_mask
    assert "ipv4_private" in html_mask
    assert secret_val not in html_mask
    assert "withheld by the mask exposure policy" in html_mask
    assert '<div class="chart" data-chart="id-lengths"' not in html_mask
    assert '<div class="chart" data-chart="id-patterns"' not in html_mask

    bad_forms = valid_forms.model_copy(
        update={"listed": [FormCount(form="10.0.0.1", count=60)]}
    )
    prof_bad = _with_analyses(
        prof_with_forms,
        [_dummy_analysis("fbad", "sensitive_forms", col.id, bad_forms, dataset=ds_view.id)],
    )
    html_bad = render_insights_column(prof_bad, ds_view, col_mask, "../insights.html")
    assert "10.0.0.1" not in html_bad


def test_insights_identifiers_mixed_numeric_xss_and_degenerate(tmp_path: Path) -> None:
    """Numeric identifier keeps unique IDs across blocks; XSS strings are escaped cleanly."""
    csv_path = tmp_path / "num_id.csv"
    rows = ["num_value,segment"] + [
        f"{100.5 + (i % 15) * 3.25},{'segA' if i % 2 == 0 else 'segB'}" for i in range(80)
    ]
    csv_path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    res = runner.invoke(
        app,
        ["insights", str(csv_path), "--yes"],
        env={"COLUMNS": "120"},
    )
    assert res.exit_code == 0, res.output

    profile = load_profile(tmp_path / "num_id.insights.json")
    ds_view = dataset_views(profile)[0]
    col = next(c for c in ds_view.columns if c.name == "num_value")
    cat_id = next(c for c in ds_view.columns if c.name == "segment").id
    assert col.summary is not None
    assert col.deep.histogram is not None

    xss = "<script>alert('id-xss')</script>"
    deep_items = [
        _dummy_analysis(
            "len0",
            "length_distribution",
            col.id,
            LengthDistribution(
                count=60,
                min_length=5,
                max_length=5,
                mean_length=5.0,
                median_length=5.0,
                length_histogram=[LengthCount(length=5, count=60)],
            ),
            dataset=ds_view.id,
        ),
        _dummy_analysis(
            "dup0",
            "duplicates_report",
            col.id,
            DuplicatesLimited(values_read=50, distinct=48, repeated=2),
            dataset=ds_view.id,
            status="limited",
        ),
        _dummy_analysis(
            "res0",
            "residual_values",
            col.id,
            ResidualResult(
                accuracy="exact",
                computed_from="source",
                records=False,
                values=60,
                tables=[
                    ResidualTable(
                        source="pattern",
                        detector=None,
                        state="other",
                        occurrences=2,
                        distinct=1,
                        complete=True,
                        untracked=0,
                        too_long=0,
                        truncated=False,
                        listed=[ResidualValue(value=xss, count=2)],
                    )
                ],
                detectors=[],
            ),
            dataset=ds_view.id,
        ),
        _dummy_analysis(
            "xt0",
            "category_crosstab",
            cat_id,
            CrosstabResult(
                source="source",
                feature=TableFeature(kind="length", version=1),
                categories=TableAxis(
                    field=cat_id,
                    display="segment",
                    domain="analytical",
                    classes=[TableClass(id="c0", label=xss)],
                ),
                classes=TableAxis(
                    field=col.id,
                    display="num_code",
                    domain="original",
                    classes=[TableClass(id="f0", label="5")],
                ),
                rows=60,
                counted=0,
                excluded=TableExclusions(
                    category_missing=60,
                    feature_missing=0,
                    both_missing=0,
                    unclassified=0,
                ),
                counts=[[0]],
                row_totals=[0],
                column_totals=[0],
                by_category=[],
                purity=TablePurity(
                    forward=PurityFigure(dominant=0, total=0, value=None),
                    reverse=PurityFigure(dominant=0, total=0, value=None),
                    baseline=None,
                ),
                association=TableAssociation(
                    defined=False,
                    n=0,
                    effective_categories=0,
                    effective_classes=0,
                    reason="too_few_rows",
                ),
                exceptions=TableExceptions(count=0, cells=0, complete=True, listed=[]),
                rules=[],
            ),
            dataset=ds_view.id,
            partner=col.id,
        ),
    ]
    prof_custom = _with_analyses(profile, deep_items)
    uq_num = IdentifierUniqueness(
        status="complete",
        interpretation="raw_unique",
        reason=None,
        scope=UniquenessScope(
            dataset=ds_view.id,
            source_records=60,
            distinct_records=60,
            eligible_id_values=60,
            missing_id_positions=0,
            id_value_domain="analytical",
            row_identity="full_decoded_csv_row_v1",
            complete=True,
        ),
        raw=UniquenessBlock(unique=True, id_distinct=60, id_redundant=0),
        after_row_deduplication=UniquenessBlock(unique=True, id_distinct=60, id_redundant=0),
        explanation=UniquenessExplanation(
            duplicate_row_extra_copies=0,
            id_repetitions_explained=0,
            id_repetitions_residual=0,
        ),
        evidence=UniquenessEvidence(id_cardinality=None, duplicate_rows=None, source_sha256="abc"),
        near_unique=None,
    )
    col_xss = col.model_copy(
        update={
            "name": xss,
            "summary": col.summary.model_copy(update={"identifier_uniqueness": uq_num}),
        }
    )
    html = render_insights_column(prof_custom, ds_view, col_xss, "../insights.html")

    html_head = html.split('<script type="application/json"')[0]
    assert xss not in html_head
    assert "&lt;script&gt;alert(&#39;id-xss&#39;)&lt;/script&gt;" in html_head

    assert 'id="key-figures"' in html
    assert 'id="id-uniqueness"' in html
    assert 'id="id-duplicates"' in html
    assert 'id="id-structure"' in html
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert len(ids) == len(set(ids)), f"duplicate id attributes found: {ids}"
    assert "fixed length" in html
    assert "No comparable rows for this cross-tabulation." in html
