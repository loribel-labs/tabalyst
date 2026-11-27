# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Insights (docs/dev/insights/design.md): the command, the files it writes
beside the source, the profile of the forced second pass and the pages."""

from __future__ import annotations

import csv
import json
import re

import pytest
from typer.testing import CliRunner

from tabalyst import generate_insights, generate_reports
from tabalyst.cli import app
from tabalyst.config import DeepSection, InsightsDeep
from tabalyst.errors import ConfigurationError, TabalystError
from tabalyst.inspector.choices import choice_lines

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _source(tmp_path, name: str = "contacts.csv"):
    path = tmp_path / name
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "city", "amount"])
        for n in range(200):
            writer.writerow([n + 1, ("Paris", "Lyon", "Nice")[n % 3], "" if n % 9 == 0 else n * 1.5])
    return path


def _insights(tmp_path, *args: str):
    return runner.invoke(app, ["insights", str(_source(tmp_path)), *args])


def test_insights_writes_the_main_page_its_profile_and_a_page_per_column(tmp_path):
    result = _insights(tmp_path)

    assert result.exit_code == 0, result.output
    assert "Insights: " in result.output and "contacts.insights.html" in result.output
    assert (tmp_path / "contacts.insights.html").is_file()
    assert (tmp_path / "contacts.insights.json").is_file()
    pages = sorted(path.name for path in (tmp_path / "contacts.insights").iterdir())
    assert pages == ["col-01-id.html", "col-02-city.html", "col-03-amount.html"]
    # Nothing of tabalyst report is written or replaced.
    assert not (tmp_path / "contacts.html").exists()
    assert not (tmp_path / "contacts.json").exists()


def test_insights_profile_is_the_report_profile_with_the_second_pass_forced(tmp_path):
    assert _insights(tmp_path).exit_code == 0
    runner.invoke(app, ["report", str(tmp_path / "contacts.csv"), "--deep"])

    insights = json.loads((tmp_path / "contacts.insights.json").read_text(encoding="utf-8"))
    report = json.loads((tmp_path / "contacts.json").read_text(encoding="utf-8"))
    assert insights["analyses"]["mode"] == "forced"
    assert insights["analyses"]["outcome"] in ("ran", "reused")
    assert insights["datasets"] == report["datasets"]
    # The settings differ only by the listing settings of Insights (its design 2.1), and
    # every result the report computed is the one Insights holds.
    expected = InsightsDeep().apply(DeepSection()).settings().model_dump(mode="json")
    assert insights["analyses"]["deep"]["settings"] == expected
    held = {item["id"]: item for item in insights["analyses"]["deep"]["analyses"]}
    for item in report["analyses"]["deep"]["analyses"]:
        assert held[item["id"]]["result"] == item["result"]


def test_main_page_shows_the_columns_table_with_a_link_to_each_column(tmp_path):
    assert _insights(tmp_path).exit_code == 0

    page = (tmp_path / "contacts.insights.html").read_text(encoding="utf-8")
    assert '<meta name="generator" content="Tabalyst Insights">' in page
    assert '<p class="eyebrow">01 / Structure</p>' in page
    assert 'id="columns-table"' in page
    for href in ("col-01-id.html", "col-02-city.html", "col-03-amount.html"):
        assert f'href="contacts.insights/{href}"' in page
    # Only the Columns section of the report.
    assert re.findall(r'<section class="panel" id="([a-z-]+)"', page) == ["columns"]


def test_column_page_holds_the_header_the_summary_and_the_numbers_by_category(tmp_path):
    assert _insights(tmp_path).exit_code == 0

    page = (tmp_path / "contacts.insights" / "col-02-city.html").read_text(encoding="utf-8")
    assert '<meta name="generator" content="Tabalyst Insights column">' in page
    assert "<h1>city</h1>" in page
    assert "Column insights · contacts.csv" in page
    # The amount does not depend on the city here: Insights lists the pair all the same
    # (list_unassociated), so the page shows the amounts by city.
    assert re.findall(r'<section class="panel" id="([a-z-]+)"', page) == [
        "summary",
        "by-category",
    ]
    assert "What this column holds" in page
    assert 'href="../contacts.insights.html">All columns</a>' in page
    assert 'href="col-01-id.html" rel="prev"' in page
    assert 'href="col-03-amount.html" rel="next"' in page
    # No section to link the flags to.
    assert 'href="#findings"' not in page


def test_numeric_page_lists_every_value_of_a_numeric_category(tmp_path):
    source = tmp_path / "levels.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["level", "amount"])
        for n in range(2_000):
            writer.writerow([n % 40, (n % 40) * 10 + n % 7])

    assert generate_insights([source]).succeeded
    page = (tmp_path / "levels.insights" / "col-02-amount.html").read_text(encoding="utf-8")
    # Every level has a row, beyond the 30 of `max_categories`.
    assert '<code>level</code><span class="n">(40 categories)</span>' in page
    assert "<code>39</code>" in page
    assert "other</code>" not in page
    # A total far above the others leaves the rest readable on a log scale.
    assert "data-cat-ylog" in page
    # The titles name the columns and the measure; the script follows the choices.
    assert "<h2 id=\"by-category-h\">Compare amount across categories</h2>" in page
    assert "<figcaption class=\"subh\" data-cat-bar-title>Mean &amp; median of amount by level</figcaption>" in page
    assert "Distribution of amount inside each value of level (% of the value)" in page
    assert "Variance explained <b>" in page
    assert "data-cat-info" in page


def test_text_category_page_lists_every_value_and_offers_the_largest_first(tmp_path):
    source = tmp_path / "towns.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["town", "amount"])
        for n in range(2_000):
            writer.writerow([f"town {n % 40:02d}", (n % 40) * 10 + n % 7])

    assert generate_insights([source]).succeeded
    page = (tmp_path / "towns.insights" / "col-01-town.html").read_text(encoding="utf-8")
    # The Scan lists the 40 towns in full: each has its bar and its row, no `other`.
    assert '<span class="n">(40 categories)</span>' in page
    assert "<code>town 39</code>" in page
    assert "other</code>" not in page
    # The bars come in the order of the names; a button sorts them by the measure.
    assert 'data-cat-sort aria-pressed="false"' in page
    assert "Descending</button>" in page


def test_a_numeric_column_that_is_also_a_category_gets_a_section_of_its_own(tmp_path):
    source = tmp_path / "levels.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["level", "amount"])
        for n in range(2_000):
            writer.writerow([n % 40, (n % 40) * 10 + n % 7])

    assert generate_insights([source]).succeeded
    page = (tmp_path / "levels.insights" / "col-01-level.html").read_text(encoding="utf-8")
    ids = re.findall(r'<section class="panel" id="([a-z-]+)"', page)
    assert ids[-1] == "as-category" and "by-category" in ids
    assert len(ids) == len(set(ids))
    assert '<a class="rep-tab" href="#as-category"><small>07</small>As a category</a>' in page
    # Each block draws only its own charts, with the library loaded once for the page.
    assert page.count("<div data-ins-scope ") == 2
    assert page.count("integrity=") == 1


def test_insights_refuses_to_replace_its_files_without_force(tmp_path):
    assert _insights(tmp_path).exit_code == 0

    again = _insights(tmp_path)
    assert again.exit_code != 0
    assert "already exists" in again.output
    assert _insights(tmp_path, "--force").exit_code == 0


def test_forced_insights_removes_the_pages_of_columns_the_source_lost(tmp_path):
    assert _insights(tmp_path).exit_code == 0
    stale = tmp_path / "contacts.insights" / "col-09-gone.html"
    stale.write_text(
        (tmp_path / "contacts.insights" / "col-01-id.html").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    foreign = tmp_path / "contacts.insights" / "notes.html"
    foreign.write_text("<p>mine</p>", encoding="utf-8")

    assert _insights(tmp_path, "--force").exit_code == 0
    assert not stale.exists()
    assert foreign.exists()


def test_insights_refuses_a_configuration_without_the_second_pass(tmp_path):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"deep": {"mode": "off"}}), encoding="utf-8")

    with pytest.raises(ConfigurationError, match="deep.mode is off"):
        generate_insights([_source(tmp_path)], config_path=config)
    result = _insights(tmp_path, "--config", str(config))
    assert result.exit_code == 2
    assert "deep.mode is off" in result.output


def test_insights_and_report_write_side_by_side(tmp_path):
    source = _source(tmp_path)
    assert generate_reports([source]).succeeded
    batch = generate_insights([source])

    assert batch.succeeded
    assert batch.successes[0].job.output == tmp_path / "contacts.insights.html"
    assert (tmp_path / "contacts.html").is_file()
    assert (tmp_path / "contacts.insights.html").is_file()


def test_insights_of_a_json_source_keep_the_source(tmp_path):
    source = tmp_path / "orders.json"
    source.write_text(json.dumps([{"id": n, "kind": "a" if n % 2 else "b"} for n in range(50)]), encoding="utf-8")

    batch = generate_insights([source])

    assert batch.succeeded, [failure.error for failure in batch.failures]
    assert json.loads(source.read_text(encoding="utf-8"))[0] == {"id": 0, "kind": "b"}
    assert (tmp_path / "orders.insights.json").is_file()


def test_ambiguous_source_offers_the_insights_commands_to_copy():
    lines = choice_lines("insights", "shop.json", ["$.orders[]", "$.items[]"])

    assert lines[1] == "  tabalyst insights shop.json --collection orders"
    assert lines[-1] == "Or every collection: tabalyst insights shop.json --all-collections"


def test_insights_explicit_output_must_be_html(tmp_path):
    with pytest.raises(TabalystError, match=r"\.html"):
        generate_insights([_source(tmp_path)], output=tmp_path / "out.txt")
