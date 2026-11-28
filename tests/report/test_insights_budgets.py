# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The candidate budgets of Insights (docs/dev/insights/design.md 2.1): wider listing
budgets than the Report, never a setting that changes a result."""

from __future__ import annotations

import csv
import json
import random
import re

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.config import DeepSection, InsightsDeep, SettingsFile

runner = CliRunner()
CATEGORIES = 6
NUMBERS = 5


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


@pytest.fixture
def source(tmp_path):
    """Six categories and five numbers that each category moves: 30 pairs, more than
    the 20 the Report lists."""
    rng = random.Random(21)
    path = tmp_path / "wide.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [*(f"cat{c}" for c in range(CATEGORIES)), *(f"num{n}" for n in range(NUMBERS))]
        )
        for _ in range(300):
            codes = [rng.randrange(3 + c % 2) for c in range(CATEGORIES)]
            effect = sum(code * (c + 1) * 10 for c, code in enumerate(codes))
            writer.writerow(
                [
                    *("abcd"[code] for code in codes),
                    *(f"{effect * (n + 1) + rng.uniform(0, 5):.2f}" for n in range(NUMBERS)),
                ]
            )
    return path


def _pairs(profile_path) -> int:
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    return sum(
        1
        for item in profile["analyses"]["deep"]["analyses"]
        if item["analyzer"] == "category_stats" and item["status"] == "complete"
    )


def test_insights_lists_more_pairs_than_the_report_and_the_report_reuses_them(
    source, tmp_path
):
    insights = runner.invoke(app, ["insights", str(source), "--yes"])
    assert insights.exit_code == 0, insights.output
    report = runner.invoke(app, ["report", str(source), "--deep", "--yes"])
    assert report.exit_code == 0, report.output

    assert _pairs(source.with_name("wide.insights.json")) == CATEGORIES * NUMBERS
    report_profile = source.with_name("wide.json")
    assert _pairs(report_profile) == 20
    assert json.loads(report_profile.read_text(encoding="utf-8"))["analyses"]["outcome"] == "reused"
    # The shared second-pass document keeps the pairs the Report did not list.
    (stored,) = (tmp_path.parent / f"{tmp_path.name}-home").rglob("deep.json")
    deep = json.loads(stored.read_text(encoding="utf-8"))
    kept = {item["id"] for item in deep["analyses"] if item["analyzer"] == "category_stats"}
    assert len(kept) == CATEGORIES * NUMBERS


def test_the_budgets_of_insights_come_from_its_own_object(source, tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({"insights": {"deep": {"stats": {"max_candidates": 7}}}}), encoding="utf-8"
    )
    result = runner.invoke(app, ["insights", str(source), "--yes", "--config", str(config)])
    assert result.exit_code == 0, result.output

    assert _pairs(source.with_name("wide.insights.json")) == 7


def test_apply_replaces_the_budgets_and_keeps_every_key_setting():
    section = DeepSection.model_validate(
        {"bins": 40, "stats": {"max_categories": 12, "max_candidates": 3}}
    )
    applied = InsightsDeep().apply(section)

    assert (applied.stats.max_candidates, applied.stats.max_work) == (200, 5_000_000)
    assert applied.date_stats.max_candidates == 200
    assert (
        applied.grouped_temporal.max_candidates,
        applied.grouped_temporal.max_work,
        applied.grouped_temporal.list_unassociated,
    ) == (200, 5_000_000, True)
    assert (applied.bins, applied.stats.max_categories) == (40, 12)
    assert applied.date_stats.max_months == section.date_stats.max_months
    assert applied.grouped_temporal.max_categories == section.grouped_temporal.max_categories


@pytest.mark.parametrize(
    ("insights", "named"),
    [
        ({"deep": {"stats": {"max_categories": 50}}}, "deep.stats.max_categories"),
        ({"deep": {"date_stats": {"max_months": 24}}}, "deep.date_stats.max_months"),
        (
            {"deep": {"grouped_temporal": {"max_categories": 15}}},
            "deep.grouped_temporal.max_categories",
        ),
        (
            {"deep": {"grouped_temporal": {"max_distinct": 50}}},
            "deep.grouped_temporal.max_distinct",
        ),
        ({"deep": {"bins": 20}}, "deep.bins"),
    ],
)
def test_a_setting_that_changes_a_result_is_refused_under_insights(insights, named):
    with pytest.raises(ValidationError, match=named.replace(".", r"\.")):
        SettingsFile.model_validate({"insights": insights})


def test_an_unknown_budget_is_refused_under_insights():
    with pytest.raises(ValidationError, match="Extra inputs"):
        SettingsFile.model_validate({"insights": {"deep": {"stats": {"max_pairs": 5}}}})


def test_the_colored_categories_of_the_charts_come_from_the_insights_object(source, tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({"insights": {"charts": {"max_colored_categories": 5}}}), encoding="utf-8"
    )
    result = runner.invoke(app, ["insights", str(source), "--yes", "--config", str(config)])
    assert result.exit_code == 0, result.output

    pages = sorted((tmp_path / "wide.insights").glob("col-*.html"))
    colored = {
        value
        for page in pages
        for value in re.findall(r'data-colored="(\d+)"', page.read_text(encoding="utf-8"))
    }
    assert colored == {"5"}


def test_more_than_twenty_colored_categories_is_refused():
    with pytest.raises(ValidationError, match="less than or equal to 20"):
        SettingsFile.model_validate({"insights": {"charts": {"max_colored_categories": 21}}})
