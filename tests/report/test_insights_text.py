# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Text column dashboards for Tabalyst Insights (docs/dev/insights/design.md 4.7)."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.insights_text import text_dashboard
from tabalyst.models import ReportProfile
from tabalyst.reporting import dataset_views, load_profile, render_insights_column
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    CrosstabResult,
    DuplicatesLimited,
    FingerprintResult,
    FormClasses,
    FormCount,
    FormsResult,
    PurityFigure,
    ReasonCount,
    RepeatedText,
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
    TextBucket,
    TextProfileResult,
)

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _all_data(page: str) -> list[dict]:
    return [
        json.loads(match.replace("\\u0026", "&"))
        for match in re.findall(
            r'<script type="application/json" data-ins-data>(.*?)</script>', page, re.DOTALL
        )
    ]


def _section_ids(page: str) -> list[str]:
    return re.findall(r'<section class="panel" id="([a-z-]+)"', page)


def _dummy_analysis(
    analysis_id: str,
    analyzer: str,
    field: str,
    result: object,
    *,
    partner: str | None = None,
    status: str = "complete",
) -> AnalysisResult:
    return AnalysisResult(
        id=analysis_id,
        analyzer=analyzer,
        analyzer_version=1,
        dataset="rows",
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


def _with_exposure(profile: ReportProfile, exposures: dict[str, str | None]) -> ReportProfile:
    ds = profile.report.datasets[0]
    cols = [
        col.model_copy(update={"exposure": exposures[col.id]})
        if col.id in exposures
        else col
        for col in ds.columns
    ]
    return profile.model_copy(
        update={
            "report": profile.report.model_copy(
                update={"datasets": [ds.model_copy(update={"columns": cols})]}
            )
        }
    )


def test_text_column_renders_lengths_patterns_composition_and_values(tmp_path: Path) -> None:
    source = tmp_path / "catalog.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["code", "notes", "segment", "amount"])
        for n in range(250):
            code = f"AB-{n % 30:03d}" if n % 17 else f"BAD_{n}"
            k = n % 120
            note = (
                f"Line one {k}\nLine two with 12345 digits and enough characters to trigger long text profiling in Tabalyst"
                if k % 2 == 0
                else f"Short note {k} with 99 items and extra padding words to exceed eighty characters cleanly here"
            )
            writer.writerow([code, note, ("retail", "pro")[n % 2], 10 + (n % 5) * 20])

    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    folder = tmp_path / "catalog.insights"
    code_page = (folder / "col-01-code.html").read_text(encoding="utf-8")
    notes_page = (folder / "col-02-notes.html").read_text(encoding="utf-8")
    segment_page = (folder / "col-03-segment.html").read_text(encoding="utf-8")

    # Text column with pattern & residuals & crosstab.
    code_ids = _section_ids(code_page)
    assert code_ids[0] == "summary"
    assert "text-overview" in code_ids
    assert "text-lengths" in code_ids
    assert "text-composition" in code_ids
    assert "text-values" in code_ids
    assert len(code_ids) == len(set(code_ids))
    assert 'data-chart="text-lengths"' in code_page
    assert 'data-chart="text-patterns"' in code_page
    assert 'data-chart="text-values"' in code_page

    # Long text column has text_profile + fingerprint_distinct.
    notes_ids = _section_ids(notes_page)
    assert "text-composition" in notes_ids
    assert "text-values" in notes_ids
    assert "Words per text" in notes_page
    assert "Long-text fingerprints" in notes_page
    assert 'data-chart="text-comp"' in notes_page
    notes_data = _all_data(notes_page)[0]
    assert notes_data["text_comp"]["views"]
    assert notes_data["text_values"]["items"]

    # Pure categorical enum keeps its original section list without text-* panels.
    assert _section_ids(segment_page) == ["summary", "by-category"]


def test_text_and_category_mixed_column_keeps_unique_sequential_ids(tmp_path: Path) -> None:
    source = tmp_path / "mixed_text_cat.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["status", "amount"])
        for n in range(240):
            # Structured codes (<100 distinct, pattern_validation + category_stats) + continuous float amount.
            val = f"ST-{n % 12:02d}" if n % 23 else f"ERR_{n % 3}"
            writer.writerow([val, round(100.0 + (n % 12) * 15.5 + (n % 17) * 0.37, 2)])

    result = runner.invoke(app, ["insights", str(source), "--yes"])
    assert result.exit_code == 0, result.output

    page = (tmp_path / "mixed_text_cat.insights" / "col-01-status.html").read_text(encoding="utf-8")
    ids = _section_ids(page)
    assert len(ids) == len(set(ids))
    assert "by-category" in ids
    assert "text-overview" in ids
    assert "text-lengths" in ids
    assert ids.index("text-overview") < ids.index("by-category")
    # Sequential numbers in sidebar match actual sections.
    nav_numbers = re.findall(r'<a class="rep-tab" href="#[a-z-]+"><small>(\d+)</small>', page)
    assert nav_numbers == [f"{i:02d}" for i in range(1, len(nav_numbers) + 1)]


def test_mask_and_hide_exposure_rules_for_text_columns(tmp_path: Path) -> None:
    source = tmp_path / "sensitive_text.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["secret_ip", "hidden_note", "cat", "amount"])
        for n in range(80):
            writer.writerow([f"192.168.1.{n % 10}", f"private text {n}", "A" if n % 2 else "B", n * 2.0])

    assert runner.invoke(app, ["insights", str(source), "--yes"]).exit_code == 0
    profile = load_profile(tmp_path / "sensitive_text.insights.json")
    ds_cols = {c.name: c for c in profile.report.datasets[0].columns}
    ip_id = ds_cols["secret_ip"].id
    note_id = ds_cols["hidden_note"].id

    valid_forms = FormsResult(
        values=80,
        forms=2,
        complete=True,
        untracked=0,
        min_count=5,
        listed=[FormCount(form="999.999.9.9", count=70)],
        other_forms=1,
        other_values=10,
        classes=FormClasses(
            detector="ip_address",
            listed=[FormCount(form="ipv4_private", count=80)],
            other=0,
            unclassified=0,
        ),
    )
    bad_forms = FormsResult(
        values=80,
        forms=1,
        complete=True,
        untracked=0,
        min_count=5,
        listed=[FormCount(form="alice@example.com", count=80)],
        other_forms=0,
        other_values=0,
    )
    residuals = ResidualResult(
        accuracy="exact",
        computed_from="source",
        records=True,
        values=80,
        tables=[
            ResidualTable(
                source="detector",
                detector="ip_address",
                state="invalid",
                occurrences=5,
                distinct=1,
                complete=True,
                untracked=0,
                too_long=0,
                truncated=False,
                listed=[ResidualValue(value="SECRET_RAW_LEAK", count=5, first_record=1)],
                reasons=[ReasonCount(reason="bad_octet", count=5)],
            )
        ],
        detectors=[],
    )

    masked_profile = _with_exposure(profile, {ip_id: "mask", note_id: "hide"})
    masked_profile = _with_analyses(
        masked_profile,
        [
            _dummy_analysis("f1", "sensitive_forms", ip_id, valid_forms),
            _dummy_analysis("r1", "residual_values", ip_id, residuals),
            _dummy_analysis("f2", "sensitive_forms", note_id, valid_forms),
        ],
    )
    ds_view = dataset_views(masked_profile)[0]
    by_name = {c.name: c for c in ds_view.columns}

    ip_html = render_insights_column(masked_profile, ds_view, by_name["secret_ip"], "../index.html")
    assert 'id="sensitive-forms"' in ip_html
    assert "999.999.9.9" in ip_html
    assert "ipv4_private" in ip_html
    assert "SECRET_RAW_LEAK" not in ip_html
    assert 'id="text-values"' not in ip_html
    assert 'id="text-lengths"' not in ip_html

    # Hide returns None completely (not even FormsResult).
    assert text_dashboard(masked_profile, ds_view, by_name["hidden_note"]) is None
    note_html = render_insights_column(masked_profile, ds_view, by_name["hidden_note"], "../index.html")
    assert 'id="sensitive-forms"' not in note_html
    assert "999.999.9.9" not in note_html

    # Invalid FormsResult containing raw values is rejected.
    bad_profile = _with_analyses(
        _with_exposure(profile, {ip_id: "mask"}),
        [_dummy_analysis("f_bad", "sensitive_forms", ip_id, bad_forms)],
    )
    bad_ds = dataset_views(bad_profile)[0]
    bad_ip = next(c for c in bad_ds.columns if c.id == ip_id)
    assert text_dashboard(bad_profile, bad_ds, bad_ip) is None


def test_text_xss_escaping_and_degenerate_cases(tmp_path: Path) -> None:
    source = tmp_path / "xss_text.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["txt<script>", "cat", "fixed"])
        for n in range(60):
            writer.writerow(
                [
                    "<img src=x onerror=alert(1)>" if n % 3 == 0 else f"ok_{n}",
                    "a<script>" if n % 2 == 0 else "b",
                    f"F{n % 25:02d}X",
                ]
            )

    assert runner.invoke(app, ["insights", str(source), "--yes"]).exit_code == 0
    profile = load_profile(tmp_path / "xss_text.insights.json")
    ds_cols = {c.name: c for c in profile.report.datasets[0].columns}
    txt_id = ds_cols["txt<script>"].id
    cat_id = ds_cols["cat"].id

    empty_tp = TextProfileResult(
        texts=0,
        characters=0,
        words=0,
        min_words=0,
        max_words=0,
        mean_words=0,
        lines=0,
        max_lines=0,
        multi_line=0,
        digits=0,
        digit_share=0,
        word_buckets=[],
        line_buckets=[],
        digit_buckets=[0] * 11,
    )
    uniq_fp = FingerprintResult(
        algorithm="blake2b",
        bits=128,
        values=60,
        distinct=60,
        redundant=0,
        unique=True,
        repeated=0,
        repeated_occurrences=0,
        listed=[],
        truncated=False,
    )
    dups_lim = DuplicatesLimited(values_read=50, distinct=40, repeated=5)
    zero_xtab = CrosstabResult(
        source="source",
        feature=TableFeature(kind="length", version=1),
        categories=TableAxis(
            field=cat_id,
            display="cat",
            domain="analytical",
            classes=[TableClass(id="c0", label="a<script>")],
        ),
        classes=TableAxis(
            field=txt_id,
            display="txt<script>",
            domain="original",
            classes=[TableClass(id="f0", label="5")],
        ),
        rows=60,
        counted=0,
        excluded=TableExclusions(
            category_missing=60, feature_missing=0, both_missing=0, unclassified=0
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
    )
    res_xss = ResidualResult(
        accuracy="exact",
        computed_from="source",
        records=False,
        values=60,
        tables=[
            ResidualTable(
                source="pattern",
                detector=None,
                state="other",
                occurrences=10,
                distinct=12,
                complete=False,
                untracked=2,
                too_long=1,
                truncated=True,
                listed=[ResidualValue(value="<script>alert(9)</script>", count=7)],
            )
        ],
        detectors=[],
    )
    synth = _with_analyses(
        profile,
        [
            _dummy_analysis("tp0", "text_profile", txt_id, empty_tp),
            _dummy_analysis("fp0", "fingerprint_distinct", txt_id, uniq_fp),
            _dummy_analysis("dl0", "duplicates_report", txt_id, dups_lim),
            _dummy_analysis("rv0", "residual_values", txt_id, res_xss),
            _dummy_analysis("xt0", "category_crosstab", cat_id, zero_xtab, partner=txt_id),
        ],
    )
    ds_view = dataset_views(synth)[0]
    by_name = {c.name: c for c in ds_view.columns}

    txt_html = render_insights_column(synth, ds_view, by_name["txt<script>"], "../index.html")
    html_head = txt_html.split('<script type="application/json"')[0]
    assert "<script>alert(9)</script>" not in html_head
    assert "<img src=x onerror=alert(1)>" not in html_head
    assert "&lt;script&gt;alert(9)&lt;/script&gt;" in txt_html
    assert "all texts distinct" in txt_html
    assert "No comparable rows for this cross-tabulation." in txt_html
    assert isinstance(_all_data(txt_html)[0], dict)

    # Constant fixed-length column renders cleanly without division by zero.
    fixed_html = render_insights_column(synth, ds_view, by_name["fixed"], "../index.html")
    assert "fixed length" in fixed_html
    assert 'id="text-lengths"' in fixed_html

    # RepeatedText model sanity when listed is non-empty.
    fp_rep = FingerprintResult(
        algorithm="blake2b",
        bits=128,
        values=10,
        distinct=8,
        redundant=2,
        unique=False,
        repeated=1,
        repeated_occurrences=3,
        listed=[RepeatedText(digest="abcdef0123456789" * 2, count=3)],
        truncated=False,
    )
    synth2 = _with_analyses(profile, [_dummy_analysis("fp1", "fingerprint_distinct", txt_id, fp_rep)])
    txt_html2 = render_insights_column(synth2, dataset_views(synth2)[0], by_name["txt<script>"], "../index.html")
    assert "abcdef0123456789" in txt_html2
    assert 'data-chart="text-values"' in txt_html2

    # TextBucket sanity check.
    assert TextBucket(low=0, high=0, count=1).count == 1
