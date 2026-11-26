# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The pairs of ``category_stats`` whose score on the row sample is 0: left out of
the plan by default, listed after the others with ``deep.stats.list_unassociated``
(design 20.23, Insights design 2.1)."""

from __future__ import annotations

from planner_helpers import scan_csv
from stats_helpers import region_rows

from tabalyst.config import DeepSettings, StatsSettings
from tabalyst.scanner.planner import plan_analyses
from tabalyst.scanner.secondpass.document import analysis_key


def _listed(tmp_path, **stats) -> list[str]:
    result = scan_csv(tmp_path, "region,price,noise", region_rows())
    ids = {field.id: field.display for field in result.datasets[0].fields}
    plan = plan_analyses(
        result, forced=True, deep=DeepSettings(stats=StatsSettings(**stats))
    )
    return [
        f"{ids[c.field]}>{ids[c.partner]}"
        for c in plan.candidates
        if c.analyzer == "category_stats"
    ]


def test_a_pair_scored_zero_on_the_sample_is_not_listed_by_default(tmp_path):
    assert _listed(tmp_path) == ["region>price"]


def test_list_unassociated_lists_the_pair_scored_zero_after_the_others(tmp_path):
    assert _listed(tmp_path, list_unassociated=True) == ["region>price", "region>noise"]


def test_the_setting_is_not_part_of_the_key_of_a_result(tmp_path):
    result = scan_csv(tmp_path, "region,price,noise", region_rows())

    def key(settings: DeepSettings) -> str:
        plan = plan_analyses(result, forced=True, deep=settings)
        first = next(c for c in plan.candidates if c.analyzer == "category_stats")
        return analysis_key(plan.base, first)

    wide = DeepSettings(stats=StatsSettings(list_unassociated=True))
    assert key(DeepSettings()) == key(wide)
