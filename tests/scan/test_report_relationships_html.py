# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Passive HTML rendering of section 12 / Relationships from ``dataset.relations``."""

import json
import random
import re

import pytest
from planner_helpers import scan_csv
from scan_helpers import write_text
from table_helpers import branch_rows, coded_rows, run_tables
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.models import AnalysesBlock
from tabalyst.report_config import ReportConfig
from tabalyst.report_profile import build_profile
from tabalyst.report_relations import relations_presentation
from tabalyst.report_relations_deduction import dataset_relations
from tabalyst.reporting import load_profile, render_report
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.secondpass import run_second_pass

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _report(tmp_path, rows, header="branch,client", *options):
    source = write_text(tmp_path, "branches.csv", header + "\n" + "\n".join(rows) + "\n")
    result = runner.invoke(app, ["report", str(source), "--deep", "--yes", *options])
    assert result.exit_code == 0, result.output
    return load_profile(tmp_path / "branches.json")


def _view(profile):
    ds = profile.report.datasets[0]
    return relations_presentation(ds.relations, ds.columns)


def test_the_section_shows_the_counts_and_the_conditional_percentages_before_the_scores(tmp_path):
    rows, _ = branch_rows(exception_every=25, blank_every=40)
    profile = _report(tmp_path, rows)

    html = render_report(profile)

    assert 'id="relationships"' in html and re.search(r"eyebrow\">Analysis / \d\d</p><h2 id=\"relationships-h", html)
    assert html.index('id="relationships"') < html.index('id="second-pass"')
    section = html.split('id="relationships"')[1].split('id="second-pass"')[0]
    assert (
        section.index("rel-grid")
        < section.index('<h4 class="subh2">Exceptions')
        < section.index('<h4 class="subh2">Candidate rules')
    )
    assert re.search(r"9[56]\.\d\d%", section) and "dominant class" in section
    assert "Cramér's V, bias-corrected" in section


def test_the_exceptions_are_visible_with_their_exact_counts_and_first_rows(tmp_path):
    rows, oracle = branch_rows(exception_every=25, blank_every=40)
    profile = _report(tmp_path, rows)

    view = _view(profile)

    [table] = [t for t in view.primary_categorical if t.feature == "pattern"]
    assert table.exceptions.count == 48 and table.exceptions.cells == 12
    first = table.exceptions.listed[0]
    assert first.count == 4 and len(first.examples) == 3
    clients = {client for _, client, _ in oracle}
    assert all(ex.value in clients for ex in first.examples)
    html = render_report(profile)
    assert "48 rows" in html and "Records" in html


def test_a_rule_is_only_a_candidate_and_says_it_is_not_validated(tmp_path):
    rows, _ = branch_rows(exception_every=25)
    profile = _report(tmp_path, rows)

    html = render_report(profile)

    section = html.split('id="relationships"')[1].split('id="second-pass"')[0]
    assert section.count('<span class="pill">candidate</span>') >= 12
    assert "Learned from the data, not validated." in section
    assert "do not imply causality or domain validity" in section


def test_the_features_of_two_columns_make_one_primary_card_and_secondary_summary(tmp_path):
    rows, _ = coded_rows()
    profile = _report(tmp_path, rows)

    view = _view(profile)

    assert len(view.primary_categorical) == 1
    assert len(view.secondary_categorical) == 2
    assert sorted(
        [view.primary_categorical[0].feature, *(t.feature for t in view.secondary_categorical)]
    ) == ["length", "pattern", "prefix"]
    assert all("redundant_feature" in t.tier_reasons for t in view.secondary_categorical)

    html = render_report(profile)
    section = html.split('id="relationships"')[1].split('id="second-pass"')[0]
    assert section.count('<article class="rel-card">') == 1
    assert section.count('<details class="rel-secondary">') == 1
    assert '<details class="rel-secondary" open' not in section
    assert section.count("rel-grid") == 1

    # Every measure stays in the document.
    analyses = json.loads(json.dumps(profile.analyses.model_dump(mode="json")))
    assert len([a for a in analyses["deep"]["analyses"] if a["analyzer"] == "category_crosstab"]) == 3


def test_a_score_on_low_counts_is_unstable_and_never_called_strong(tmp_path):
    rng = random.Random(4)
    rows = []
    for n in range(48):
        branch = n % 12
        client = ("AB12" if rng.random() < 0.8 and branch % 2 else "12-ab")[:4] + str(n)
        rows.append(f"b{branch:02d},{client}")
    profile = _report(tmp_path, rows)

    view = _view(profile)

    all_tables = [*view.primary_categorical, *view.secondary_categorical]
    unstable = [t for t in all_tables if t.strength_code == "unstable"]
    assert unstable, [(t.feature, t.corrected_cramers_v, t.strength_code) for t in all_tables]
    assert all("unstable" in (t.association_note or "") for t in unstable)
    html = render_report(profile)
    assert "Unstable" in html


def test_a_table_without_a_score_says_why_and_shows_no_strength(tmp_path):
    result = scan_csv(tmp_path, "branch,client", [f"b{n % 5},{n:06d}" for n in range(300)])
    outcome = run_tables(result, tmp_path / "data.csv", "branch", "client")
    block = AnalysesBlock(mode="forced", outcome="ran", deep=outcome.document)
    profile = build_profile(result, ReportConfig(scan=result.config), analyses=block)
    ds = profile.report.datasets[0]
    rel = dataset_relations(ds, block)
    view = relations_presentation(rel, ds.columns)

    [table] = view.secondary_categorical
    assert table.corrected_cramers_v is None and table.strength_label is None
    assert table.association_note == "No score: only one class has rows."
    assert table.purity_forward == 1.0
    assert "undefined_score" in table.tier_reasons


def test_what_was_explored_but_not_listed_is_said_in_the_notes(tmp_path):
    rows = [f"b{n % 5},{n:06d}" for n in range(300)]
    profile = _report(tmp_path, rows)

    view = _view(profile)

    # Every table has a single class: none is listed, so there is no section.
    assert not view.available
    assert 'id="relationships"' not in render_report(profile)


def test_the_notes_of_a_section_tell_that_a_sample_may_miss_a_relation(tmp_path):
    rows, _ = branch_rows()
    profile = _report(tmp_path, rows)

    html = render_report(profile)

    section = html.split('id="relationships"')[1].split('id="second-pass"')[0]
    assert "explored on the sampled rows of the interior" in section
    assert "A relation not found in a sample may still exist in the file." in section


def test_correlations_are_listed_with_their_common_rows(tmp_path):
    rng = random.Random(8)
    rows = []
    for n in range(400):
        base = rng.gauss(50, 10)
        rows.append(f"{base:.2f},{base * 2 + rng.gauss(0, 2):.2f},{n % 3}")
    profile = _report(tmp_path, rows, header="price,cost,kind")

    view = _view(profile)

    pair = next(
        c for c in view.correlations if {c.field_name, c.partner_name} == {"price", "cost"}
    )
    assert pair.coefficient is not None and pair.coefficient > 0.95 and pair.pairs == 400
    assert pair.tier == "primary"
    html = render_report(profile)
    assert "Correlations between numeric columns" in html
    assert "price" in html and "cost" in html


def test_a_report_without_relations_has_no_section_and_no_tab(tmp_path):
    profile = _report(tmp_path, [f"u{n},w{n}" for n in range(60)])

    html = render_report(profile)

    assert not _view(profile).available
    assert 'id="relationships"' not in html and ">Relationships<" not in html
    # The sections that follow keep their numbers.
    assert "Reference / 01" in html and "Understand / 04" in html


def test_a_report_without_stored_relations_has_no_relationships_even_if_analyses_exist(tmp_path):
    rows, _ = branch_rows()
    profile = _report(tmp_path, rows)
    ds_without = profile.report.datasets[0].model_copy(update={"relations": None})
    older = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [ds_without]})}
    )

    html = render_report(older)

    assert 'id="relationships"' not in html
    assert ">Relationships<" not in html


def test_a_value_of_the_data_is_escaped_in_the_tables(tmp_path):
    rows = []
    for n in range(240):
        branch = n % 4
        rows.append(f'"<script>alert({branch})</script>",{("AB12" if branch % 2 else "12-ab")}{n}')
    profile = _report(tmp_path, rows)

    html = render_report(profile)

    section = html.split('id="relationships"')[1].split('id="second-pass"')[0]
    assert "<script>alert" not in section and "&lt;script&gt;" in section


def test_a_pair_listed_in_both_directions_prints_the_second_one_collapsed(tmp_path):
    rows = [f"{'M' if n % 2 else 'F'}{n % 3},{'H' if n % 2 else 'F'}{n % 3}" for n in range(600)]
    profile = _report(tmp_path, rows, header="civility,sex")
    # Exploration omits the reverse direction for mutual-value pairs (lot 1).
    view_auto = _view(profile)
    assert [(t.category_name, t.column_name) for t in view_auto.primary_categorical] == [
        ("civility", "sex")
    ]

    # When both directions are explicitly present in analyses, the weaker one goes to secondary
    # as a mirror inside the collapsed <details>.
    scanned = scan_csv(tmp_path, "civility,sex", rows)
    plan = plan_analyses(
        scanned,
        requests=[
            AnalysisRequest("category_crosstab", field="civility", partner="sex", feature="value"),
            AnalysisRequest("category_crosstab", field="sex", partner="civility", feature="value"),
        ],
        automatic=False,
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(scanned, tmp_path / "data.csv", plan)
    both_analyses = AnalysesBlock(mode="forced", outcome="ran", deep=outcome.document)
    both = build_profile(scanned, ReportConfig(scan=scanned.config), analyses=both_analyses)
    view_both = _view(both)

    assert [(t.category_name, t.column_name) for t in view_both.primary_categorical] == [
        ("civility", "sex")
    ]
    assert [(t.category_name, t.column_name) for t in view_both.secondary_categorical] == [
        ("sex", "civility")
    ]
    assert view_both.secondary_categorical[0].reference_note == "Mirror of civility → sex"
    html = render_report(both)
    assert "Mirror of civility → sex" in html
    assert html.count('<article class="rel-card">') == 1
    assert html.count('<details class="rel-secondary">') == 1
