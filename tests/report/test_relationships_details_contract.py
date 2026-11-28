# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of the dedicated Relationships detail page (``charts-relationships.html``).

Each test carries ``@contract("<lot>")`` and stays skipped until that lot is listed in
``ENABLED_LOTS``. Lot ``0`` checks the baseline invariants already guaranteed by
``DatasetRelations``, ``report_relations``, ``report_charts``, and the contract/ADR files
without modifying production code. The contract is ``docs/dev/report/relationships-details.md``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

import pytest
from typer.testing import CliRunner

from tabalyst import generate_insights
from tabalyst.cli import app
from tabalyst.models import FORMAT_REVISION, AnalysesBlock
from tabalyst.relations_models import (
    DatasetRelations,
    RelationExceptionExample,
    RelationExceptionItem,
    RelationProvidedRuleSummary,
    RelationRuleSummary,
)
from tabalyst.report_charts import (
    CHART_FILES,
    ECHARTS,
    LEFT_OUT_REASONS,
    TOPIC_TITLES,
    relationship_column_charts,
    relationships_sections,
)
from tabalyst.report_config import ReportConfig
from tabalyst.report_profile import build_profile
from tabalyst.report_relations import relations_presentation
from tabalyst.reporting import DISPLAY_LIMITS, render_relationships_page
from tabalyst.scanner import ScanConfig, scan
from tabalyst.scanner.config import ExposureSettings
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.secondpass import run_second_pass

ENABLED_LOTS: set[str] = {
    "0",  # lot 0: baseline invariants, contract & ADR presence
    "1",  # lot 1: passive full presentation adapter & charts-relationships template
    "2",  # lot 2: --details integration (service.py), cross-links & browser checks
}

F = TypeVar("F", bound=Callable[..., object])

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONTRACT_PATH = _REPO_ROOT / "docs" / "dev" / "report" / "relationships-details.md"
_ADR_PATH = _REPO_ROOT / "docs" / "dev" / "adr" / "2026-11-27-relationships-details-chart-page.md"


def contract(lot: str) -> Callable[[F], F]:
    """Skip tests for unimplemented lots until ``ENABLED_LOTS`` enables them."""

    def decorate(test: F) -> F:
        return cast(
            F,
            pytest.mark.skipif(
                lot not in ENABLED_LOTS,
                reason=f"Relationships details lot {lot} is not implemented yet",
            )(test),
        )

    return decorate


def _to_implement(lot: str) -> None:
    pytest.fail(
        f"Relationships details contract test for lot {lot} is enabled but still a skeleton"
    )


# ------------------------------------------------------------------ lot 0: baseline invariants


@contract("0")
def test_contract_and_adr_documents_exist_and_align() -> None:
    contract_text = _CONTRACT_PATH.read_text(encoding="utf-8")
    adr_text = _ADR_PATH.read_text(encoding="utf-8")

    assert "charts-relationships.html" in contract_text
    assert "Tabalyst chart page" in contract_text
    assert "2026-11-27-relationships-details-chart-page" in contract_text
    assert "charts-relationships.html" in adr_text
    assert "tabalyst insights" in contract_text


@contract("0")
def test_baseline_revision_and_chart_registry_invariants() -> None:
    assert FORMAT_REVISION >= 8
    assert "missing" in CHART_FILES
    assert "missing" in TOPIC_TITLES
    assert ECHARTS.version and ECHARTS.integrity.startswith("sha384-")
    assert DISPLAY_LIMITS["relations"] == 5
    assert DISPLAY_LIMITS["relation_exceptions"] == 5
    assert DISPLAY_LIMITS["relation_rules"] == 3


@contract("0")
def test_relations_presentation_returns_unavailable_when_relations_absent() -> None:
    empty = relations_presentation(None, [])
    assert empty.available is False
    assert empty.status == "unavailable"

    unavailable = DatasetRelations.model_validate(
        {
            "status": "empty",
            "available": False,
            "summary": {
                "equivalence_class_count": 0,
                "categorical_count": 0,
                "primary_count": 0,
                "secondary_count": 0,
                "correlation_count": 0,
                "primary_correlation_count": 0,
                "withheld_count": 0,
            },
        }
    )
    pres = relations_presentation(unavailable, [])
    assert pres.available is False
    assert pres.status == "empty"


# ------------------------------------------------------------------ lot 1: passive presentation & page


def _build_profile(
    tmp_path: Path,
    header: str,
    rows: list[str],
    *,
    requests: list[AnalysisRequest] | None = None,
    exposure: str = "show",
):
    csv_path = tmp_path / "data.csv"
    csv_path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    scan_config = ScanConfig(exposure=ExposureSettings(sensitive_values=exposure))
    result = scan(csv_path, config=scan_config, workers=1)
    plan = plan_analyses(
        result,
        requests=requests or (),
        automatic=requests is None,
        forced=requests is None,
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(result, csv_path, plan)
    analyses = AnalysesBlock(
        mode="forced",
        outcome="ran",
        deep=outcome.document,
    )
    return build_profile(result, ReportConfig(scan=result.config), analyses=analyses)


@contract("1")
def test_chart_registry_registers_relationships_topic() -> None:
    """Lot 1: CHART_FILES and TOPIC_TITLES expose 'relationships' -> charts-relationships.html."""
    assert CHART_FILES["relationships"] == "charts-relationships.html"
    assert TOPIC_TITLES["relationships"] == "Relationships"
    assert {"unavailable", "no_relationships", "withheld_columns"} <= set(LEFT_OUT_REASONS)


@contract("1")
def test_full_relationships_page_renders_all_primary_and_secondary_without_caps(
    tmp_path: Path,
) -> None:
    """Lot 1: renders >5 primary cards, all listed exceptions, all rules, and secondary cards."""
    prefixes = ["H1A", "M5V", "V6B", "T2P"]
    rows = []
    for i in range(320):
        title = ("Mr", "Ms", "Dr", "Mx")[i % 4]
        gender = ("Male", "Female", "Other", "Neutral")[i % 4]
        postal = f"{prefixes[i % 4]}-{100 + (i % 40):03d}"
        rows.append(f"{title},{gender},{postal},{i % 10},{2 * (i % 10)}")
    profile = _build_profile(
        tmp_path,
        "title,gender,postal_code,x,y",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="postal_code", feature="prefix"),
            AnalysisRequest("category_crosstab", field="gender", partner="postal_code", feature="prefix"),
            AnalysisRequest("pearson_correlation", field="x", partner="y"),
        ],
    )
    ds = profile.report.datasets[0]
    rel = ds.relations
    assert rel is not None
    primary_template = next(c for c in rel.categorical if c.tier == "primary")
    secondary_items = [c for c in rel.categorical if c.tier == "secondary"]
    assert secondary_items

    many_exceptions = [
        RelationExceptionItem(
            category_label=f"Cat-{idx}",
            class_label=f"Cls-{idx}",
            count=idx + 1,
            examples=[RelationExceptionExample(record=idx + 10, value=f"ex-{idx}")],
        )
        for idx in range(DISPLAY_LIMITS["relation_exceptions"] + 3)
    ]
    many_rules = [
        RelationRuleSummary(
            category_label=f"CatRule-{idx}",
            class_label=f"ClsRule-{idx}",
            support=20,
            confidence=0.95,
            exceptions=1,
        )
        for idx in range(DISPLAY_LIMITS["relation_rules"] + 3)
    ]
    provided_rule = RelationProvidedRuleSummary(
        status="violated",
        category_label="Mr",
        class_label="Male",
        support=80,
        confidence=0.9,
        exceptions=8,
        counter_examples=[
            RelationExceptionItem(
                category_label="Mr",
                class_label="Female",
                count=8,
                examples=[RelationExceptionExample(record=42, value="Female")],
            )
        ],
    )
    many_primary = [
        primary_template.model_copy(
            update={
                "id": f"{primary_template.id}:p{idx}",
                "exceptions": primary_template.exceptions.model_copy(
                    update={
                        "count": len(many_exceptions),
                        "cells": len(many_exceptions),
                        "listed": many_exceptions if idx == 0 else [],
                    }
                ),
                "rules": many_rules if idx == 0 else [],
                "provided_rules": [provided_rule] if idx == 0 else [],
            }
        )
        for idx in range(DISPLAY_LIMITS["relations"] + 2)
    ]
    full_rel = rel.model_copy(
        update={
            "categorical": [*many_primary, *secondary_items],
            "summary": rel.summary.model_copy(
                update={
                    "primary_count": len(many_primary),
                    "secondary_count": len(secondary_items),
                    "categorical_count": len(many_primary) + len(secondary_items),
                }
            ),
        }
    )
    full_profile = profile.model_copy(
        update={
            "report": profile.report.model_copy(
                update={"datasets": [ds.model_copy(update={"relations": full_rel})]}
            )
        }
    )
    col_links = {(ds.id, col.id): f"col-{idx:02d}-{col.name}.html" for idx, col in enumerate(ds.columns, start=1)}
    sections, left = relationships_sections(full_profile, column_links=col_links)
    assert left == []
    assert len(sections) == 1

    html = render_relationships_page(full_profile, sections, "../data.html")
    assert html.count('class="rel-card"') == len(many_primary)
    assert html.count('class="rel-card rel-card-sec"') == len(secondary_items)
    for exc_item in many_exceptions:
        assert exc_item.category_label in html
    for rule_item in many_rules:
        assert rule_item.category_label in html
    assert "Counter-examples:" in html
    assert '<details class="rel-sub"' not in html
    assert "col-01-title.html" in html

    title_col = next(c for c in ds.columns if c.name == "title")
    assert relationship_column_charts(sections, ds.id, title_col.id) == [
        ("Relationships", f"charts-relationships.html#{ds.id}")
    ]


@contract("1")
def test_full_relationships_page_is_strictly_passive_without_analyses_access(
    tmp_path: Path,
) -> None:
    """Lot 1: renders solely from DatasetRelations with profile.analyses set to None."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(120)
    ]
    profile = _build_profile(
        tmp_path,
        "title,gender",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value")
        ],
    )
    ds = profile.report.datasets[0]
    rel = ds.relations
    assert rel is not None and len(rel.categorical) == 1

    tampered_cat = rel.categorical[0].model_copy(
        update={
            "tier": "secondary",
            "tier_reasons": ["low_lift"],
            "lift": 0.005,
        }
    )
    tampered_rel = rel.model_copy(
        update={
            "summary": rel.summary.model_copy(
                update={"primary_count": 0, "secondary_count": 1}
            ),
            "categorical": [tampered_cat],
        }
    )
    tampered_profile = profile.model_copy(
        update={
            "analyses": None,
            "report": profile.report.model_copy(
                update={"datasets": [ds.model_copy(update={"relations": tampered_rel})]}
            ),
        }
    )

    sections, left = relationships_sections(tampered_profile)
    assert left == []
    html = render_relationships_page(tampered_profile, sections, "../data.html")
    assert 'class="rel-card"' not in html
    assert 'class="rel-card rel-card-sec"' in html
    assert "Low lift (&lt; 2 pp)" in html
    assert "+0.5 pp" in html


@contract("1")
def test_full_relationships_page_enforces_mask_and_hide_exposure(tmp_path: Path) -> None:
    """Lot 1: never leaks withheld columns or raw values in HTML tables or ECharts JSON."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},secret{i % 2}@example.com,{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(200)
    ]
    profile = _build_profile(
        tmp_path,
        "title,email,gender",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="email", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
        ],
        exposure="show",
    )
    ds = profile.report.datasets[0]
    email_col = next(c for c in ds.columns if c.name == "email")

    for mode in ("mask", "hide"):
        masked_cols = [
            col.model_copy(update={"exposure": mode}) if col.id == email_col.id else col
            for col in ds.columns
        ]
        masked_profile = profile.model_copy(
            update={
                "report": profile.report.model_copy(
                    update={"datasets": [ds.model_copy(update={"columns": masked_cols})]}
                )
            }
        )
        col_links = {
            (ds.id, col.id): f"col-{idx:02d}-{col.name}.html"
            for idx, col in enumerate(masked_cols, start=1)
        }
        sections, left = relationships_sections(masked_profile, column_links=col_links)
        assert left == []
        assert email_col.id not in sections[0].column_hrefs
        assert relationship_column_charts(sections, ds.id, email_col.id) == []

        html = render_relationships_page(masked_profile, sections, "../data.html")
        assert "secret0@example.com" not in html
        assert "secret1@example.com" not in html
        assert "col-02-email.html" not in html
        payload_match = re.search(r"data-rel-chart-data>(.*?)</script>", html, re.DOTALL)
        assert payload_match is not None
        payload_text = payload_match.group(1)
        assert "secret0@example.com" not in payload_text
        assert email_col.id not in payload_text


@contract("1")
def test_full_relationships_page_includes_echarts_sri_and_offline_fallback(
    tmp_path: Path,
) -> None:
    """Lot 1: loads pinned ECHARTS with SRI/no-referrer, inline JSON payload, and tables first."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'},{i % 10},{2 * (i % 10) + 1}"
        for i in range(160)
    ]
    profile = _build_profile(tmp_path, "title,gender,x,y", rows)
    sections, left = relationships_sections(profile)
    assert left == []

    html = render_relationships_page(profile, sections, "../data.html")
    assert '<meta name="generator" content="Tabalyst chart page">' in html
    assert '<meta name="referrer" content="no-referrer">' in html
    (tag,) = re.findall(r"<script src=[^>]*>", html)
    assert f'src="{ECHARTS.url}"' in tag
    assert f'integrity="{ECHARTS.integrity}"' in tag
    assert 'crossorigin="anonymous"' in tag
    assert 'referrerpolicy="no-referrer"' in tag
    assert 'class="chart-msg"' in html
    assert 'class="dtable rel-grid"' in html
    assert "Pearson r" in html and "Slope" in html and "Intercept" in html and "Spearman" in html

    payload_match = re.search(r"data-rel-chart-data>(.*?)</script>", html, re.DOTALL)
    assert payload_match is not None
    payload = json.loads(payload_match.group(1))
    assert payload["dataset"] == profile.report.datasets[0].id
    assert payload["nodes"]
    assert payload["categorical"] or payload["correlations"]


@contract("1")
def test_full_relationships_page_secondary_details_collapsed_and_filter_attrs_present(
    tmp_path: Path,
) -> None:
    """Lot 1: secondary matrices sit inside collapsed <details>; toolbar data-* attrs present."""
    prefixes = ["H1A", "M5V", "V6B", "T2P"]
    rows = [
        f"{('Mr', 'Ms', 'Dr', 'Mx')[i % 4]},{('Male', 'Female', 'Other', 'Neutral')[i % 4]},{prefixes[i % 4]}-{100 + (i % 40):03d}"
        for i in range(240)
    ]
    profile = _build_profile(
        tmp_path,
        "title,gender,postal_code",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="postal_code", feature="prefix"),
            AnalysisRequest("category_crosstab", field="gender", partner="postal_code", feature="prefix"),
        ],
    )
    sections, _ = relationships_sections(profile)
    html = render_relationships_page(profile, sections, "../data.html")

    assert "data-rel-tools" in html
    assert "data-rel-tier" in html
    assert "data-rel-kind" in html
    assert "data-rel-feature" in html
    assert "data-rel-search" in html
    assert "data-rel-sort" in html
    assert "data-rel-reset" in html
    for attr in (
        "data-order=",
        "data-tier=",
        "data-kind=",
        "data-feature=",
        "data-cols=",
        "data-v=",
        "data-lift=",
        "data-purity=",
        "data-exceptions=",
    ):
        assert attr in html
    assert '<details class="rel-sec-details">' in html
    assert '<details class="rel-sec-details" open' not in html


@contract("1")
def test_full_relationships_page_supports_multi_dataset_sections(tmp_path: Path) -> None:
    """Lot 1: renders one section per available dataset with #<dataset.id> anchors."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(120)
    ]
    profile = _build_profile(
        tmp_path,
        "title,gender",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value")
        ],
    )
    base_ds = profile.report.datasets[0]
    ds_alpha = base_ds.model_copy(update={"id": "ds_alpha"})
    ds_empty = base_ds.model_copy(
        update={
            "id": "ds_empty",
            "relations": DatasetRelations.model_validate(
                {
                    "status": "empty",
                    "available": False,
                    "summary": {
                        "equivalence_class_count": 0,
                        "categorical_count": 0,
                        "primary_count": 0,
                        "secondary_count": 0,
                        "correlation_count": 0,
                        "primary_correlation_count": 0,
                        "withheld_count": 0,
                    },
                }
            ),
        }
    )
    ds_beta = base_ds.model_copy(update={"id": "ds_beta"})
    multi = profile.model_copy(
        update={
            "report": profile.report.model_copy(
                update={"datasets": [ds_alpha, ds_empty, ds_beta]}
            )
        }
    )

    sections, left = relationships_sections(multi)
    assert [s.dataset for s in sections] == ["ds_alpha", "ds_beta"]
    assert [(lo.dataset, lo.reason) for lo in left] == [("ds_empty", "no_relationships")]

    html = render_relationships_page(multi, sections, "../data.html")
    assert 'id="ds_alpha"' in html
    assert 'id="ds_beta"' in html
    assert 'id="ds_empty"' not in html
    assert 'href="#ds_alpha"' in html
    assert 'href="#ds_beta"' in html
    assert 'id="d1-rel-1"' in html
    assert 'id="d3-rel-1"' in html


# ------------------------------------------------------------------ lot 2: --details integration & links


def _write_rel_csv(path: Path, *, with_relations: bool = True, with_email: bool = False) -> Path:
    if with_relations:
        prefixes = ["H1A", "M5V", "V6B", "T2P"]
        rows = []
        for i in range(240):
            title = ("Mr", "Ms", "Dr", "Mx")[i % 4]
            gender = ("Male", "Female", "Other", "Neutral")[i % 4]
            postal = f"{prefixes[i % 4]}-{100 + (i % 40):03d}"
            cols = [title, gender, postal, str(i % 10), str(2 * (i % 10)), "constant"]
            if with_email:
                cols.append(f"user{i % 2}@example.com")
            rows.append(",".join(cols))
        header = "title,gender,postal_code,x,y,note" + (",email" if with_email else "")
    else:
        header = "note"
        rows = ["same" for _ in range(40)]
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


@contract("2")
def test_details_writes_charts_relationships_page_and_keeps_report_self_contained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lot 2: --details writes charts-relationships.html; report.html loads no CDN."""
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    source = _write_rel_csv(tmp_path / "people.csv")
    runner = CliRunner()
    result = runner.invoke(app, ["report", str(source), "--details", "--yes"])
    assert result.exit_code == 0, result.output

    folder = tmp_path / "people"
    rel_page = folder / "charts-relationships.html"
    assert rel_page.exists()
    rel_html = rel_page.read_text(encoding="utf-8")
    assert '<meta name="generator" content="Tabalyst chart page">' in rel_html
    assert f'src="{ECHARTS.url}"' in rel_html
    assert f'integrity="{ECHARTS.integrity}"' in rel_html
    assert 'referrerpolicy="no-referrer"' in rel_html

    report_html = (tmp_path / "people.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=", report_html)
    assert not re.search(r'<link[^>]+href="https?:', report_html)
    assert "cdn.jsdelivr.net" not in report_html
    for col_page in folder.glob("col-*.html"):
        col_html = col_page.read_text(encoding="utf-8")
        assert not re.search(r"<script[^>]+src=", col_html)
        assert "cdn.jsdelivr.net" not in col_html


@contract("2")
def test_report_and_column_pages_link_to_charts_relationships_under_details(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lot 2: report.html (#relationships & sidebar) and involved col-NN-*.html link to page."""
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    source = _write_rel_csv(tmp_path / "people.csv", with_email=True)
    config = tmp_path / "mask.json"
    config.write_text(
        json.dumps({"scan": {"exposure": {"sensitive_values": "mask"}}}),
        encoding="utf-8",
    )
    runner = CliRunner()

    plain = runner.invoke(app, ["report", str(source), "-c", str(config), "--deep", "--yes"])
    assert plain.exit_code == 0, plain.output
    plain_html = (tmp_path / "people.html").read_text(encoding="utf-8")
    assert "charts-relationships.html" not in plain_html
    assert "Open full relationships page" not in plain_html

    detailed = runner.invoke(
        app, ["report", str(source), "-c", str(config), "--details", "--force", "--yes"]
    )
    assert detailed.exit_code == 0, detailed.output

    doc = json.loads((tmp_path / "people.json").read_text(encoding="utf-8"))
    ds_id = doc["report"]["datasets"][0]["id"]
    report_html = (tmp_path / "people.html").read_text(encoding="utf-8")
    expected_href = f'href="people/charts-relationships.html#{ds_id}"'
    assert report_html.count(expected_href) == 2
    assert "Open full relationships page" in report_html

    folder = tmp_path / "people"
    title_html = next(folder.glob("col-*-title.html")).read_text(encoding="utf-8")
    assert f'href="charts-relationships.html#{ds_id}"' in title_html
    note_html = next(folder.glob("col-*-note.html")).read_text(encoding="utf-8")
    assert "charts-relationships.html" not in note_html
    email_html = next(folder.glob("col-*-email.html")).read_text(encoding="utf-8")
    assert "charts-relationships.html" not in email_html

    rel_html = (folder / "charts-relationships.html").read_text(encoding="utf-8")
    assert 'href="../people.html"' in rel_html
    assert "user0@example.com" not in rel_html
    assert "col-07-email.html" not in rel_html


@contract("2")
def test_no_relationships_writes_no_page_and_force_retires_stale_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lot 2: empty/unavailable relations write no file; --force retires obsolete page safely."""
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    source = _write_rel_csv(tmp_path / "people.csv", with_relations=True)
    runner = CliRunner()

    assert runner.invoke(app, ["report", str(source), "--details", "--yes"]).exit_code == 0
    rel_page = tmp_path / "people" / "charts-relationships.html"
    assert rel_page.exists()

    no_details = runner.invoke(app, ["report", str(source), "--force", "--yes"])
    assert no_details.exit_code == 0, no_details.output
    assert not rel_page.exists()
    assert "charts-relationships.html" not in (tmp_path / "people.html").read_text(encoding="utf-8")

    assert runner.invoke(app, ["report", str(source), "--details", "--force", "--yes"]).exit_code == 0
    assert rel_page.exists()

    _write_rel_csv(source, with_relations=False)
    empty_run = runner.invoke(app, ["report", str(source), "--details", "--force", "--yes"])
    assert empty_run.exit_code == 0, empty_run.output
    assert not rel_page.exists()
    assert "no relationships chart for" in empty_run.output
    assert "charts-relationships.html" not in (tmp_path / "people.html").read_text(encoding="utf-8")


@contract("2")
def test_existing_charts_relationships_requires_force_and_preserves_user_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lot 2: collision protection and generator check prevent overwriting user files."""
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    source = _write_rel_csv(tmp_path / "people.csv", with_relations=True)
    runner = CliRunner()

    assert runner.invoke(app, ["report", str(source), "--details", "--yes"]).exit_code == 0
    again = runner.invoke(app, ["report", str(source), "--details", "--yes"])
    assert again.exit_code != 0
    assert "already exists" in again.output

    folder = tmp_path / "people"
    custom = folder / "charts-relationships.html"
    custom.write_text("<p>user authored</p>", encoding="utf-8")
    no_details = runner.invoke(app, ["report", str(source), "--force", "--yes"])
    assert no_details.exit_code == 0, no_details.output
    assert custom.exists()
    assert custom.read_text(encoding="utf-8") == "<p>user authored</p>"


@contract("2")
def test_insights_layout_never_writes_or_links_charts_relationships(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lot 2: tabalyst insights (layout='insights') stays strictly unchanged."""
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    source = _write_rel_csv(tmp_path / "people.csv", with_relations=True)
    batch = generate_insights([source], confirmed=True)
    assert not batch.failures

    insights_dir = tmp_path / "people.insights"
    assert not (insights_dir / "charts-relationships.html").exists()
    index_html = (tmp_path / "people.insights.html").read_text(encoding="utf-8")
    assert "charts-relationships.html" not in index_html
    for col_page in insights_dir.glob("col-*.html"):
        assert "charts-relationships.html" not in col_page.read_text(encoding="utf-8")
