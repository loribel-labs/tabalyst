# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A category of ``category_stats`` whose values the Scan lists in full keeps every
one of them, numeric (so that its numbers read as a scale) or text (so that the charts
of Insights show every value); a category the Scan does not list in full keeps its most
frequent values (design 20.23)."""

from __future__ import annotations

from planner_helpers import scan_csv

from tabalyst.config import DeepSettings
from tabalyst.scanner.planner import plan_analyses
from tabalyst.scanner.secondpass import run_second_pass

VALUES = 40


def _rows() -> list[str]:
    # The amount grows with the category, so every pair has a score.
    return [f"{n % VALUES},k{n % VALUES},{(n % VALUES) * 10 + n % 7}" for n in range(2_000)]


def _parameters(tmp_path) -> dict[str, int]:
    result = scan_csv(tmp_path, "level,code,amount", _rows())
    names = {field.id: field.display for field in result.datasets[0].fields}
    plan = plan_analyses(result, forced=True, deep=DeepSettings())
    return {
        names[c.field]: int(c.parameters["max_categories"])
        for c in plan.candidates
        if c.analyzer == "category_stats" and names[c.partner] == "amount"
    }


def test_a_category_listed_in_full_keeps_every_value_numeric_or_text(tmp_path):
    assert _parameters(tmp_path) == {"level": VALUES, "code": VALUES}


def test_a_category_the_scan_does_not_list_in_full_keeps_its_most_frequent(tmp_path):
    result = scan_csv(
        tmp_path,
        "code,amount",
        [f"k{n % VALUES},{(n % VALUES) * 10 + n % 7}" for n in range(2_000)],
        limits={"max_listed_frequencies": 35},
    )
    plan = plan_analyses(result, forced=True, deep=DeepSettings())
    (stats,) = [c for c in plan.candidates if c.analyzer == "category_stats"]
    assert stats.parameters["max_categories"] == 30


def test_the_result_of_a_numeric_category_has_a_group_per_value(tmp_path):
    rows = [f"{n % VALUES},{(n % VALUES) * 10 + n % 7}" for n in range(2_000)]
    result = scan_csv(tmp_path, "level,amount", rows)
    plan = plan_analyses(result, forced=True, deep=DeepSettings())
    document = run_second_pass(result, tmp_path / "data.csv", plan).document
    stats = next(a for a in document.analyses if a.analyzer == "category_stats")
    classes = stats.result.categories.classes
    assert sorted(c.label for c in classes if c.kind == "value") == sorted(map(str, range(VALUES)))
    # The class "other" stays, empty: every value has a group of its own.
    other = [g for c, g in zip(classes, stats.result.groups, strict=True) if c.kind == "other"]
    assert [g.rows for g in other] in ([], [0])
