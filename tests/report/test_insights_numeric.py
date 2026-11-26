# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numeric sections of a Tabalyst Insights column page
(docs/dev/insights/design.md 4.4): key figures, histograms, numbers by category, dates
and detailed tables, read from the second pass."""

from __future__ import annotations

import csv
import json
import re

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.report_charts import ECHARTS

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


@pytest.fixture
def pages(tmp_path):
    path = tmp_path / "sales.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "region", "amount", "sold_on"])
        for n in range(400):
            writer.writerow(
                [
                    n + 1,
                    ("north", "south", "east", "west")[n % 4],
                    "" if n % 11 == 0 else round(10 + (n % 4) * 40 + (n * 7919 % 97) / 3, 2),
                    f"2025-{n % 12 + 1:02d}-{n % 27 + 1:02d}",
                ]
            )
    result = runner.invoke(app, ["insights", str(path), "--yes"])
    assert result.exit_code == 0, result.output
    folder = tmp_path / "sales.insights"
    return {item.name: item.read_text(encoding="utf-8") for item in folder.iterdir()}


def _data(page: str) -> dict:
    found = re.search(r'<script type="application/json" data-ins-data>(.*?)</script>', page, re.DOTALL)
    assert found is not None
    return json.loads(found.group(1).replace("\\u0026", "&"))


def test_numeric_column_page_has_the_five_numeric_sections(pages):
    page = pages["col-03-amount.html"]

    for eyebrow in (
        "02 / Key figures",
        "03 / Distribution",
        "04 / By category",
        "05 / By date",
        "06 / Detailed tables",
    ):
        assert f'<p class="eyebrow">{eyebrow}</p>' in page
    assert 'id="over-time"' not in page


def test_text_column_page_has_no_numeric_section(pages):
    page = pages["col-02-region.html"]

    assert 'id="key-figures"' not in page
    assert 'id="distribution"' not in page


def test_charts_load_the_pinned_library_with_its_hash(pages):
    page = pages["col-03-amount.html"]

    assert f'src="{ECHARTS.url}" integrity="{ECHARTS.integrity}"' in page


def test_histogram_tables_hold_every_class_and_add_up_to_the_values(pages):
    page = pages["col-03-amount.html"]
    data = _data(page)

    for key in ("linear", "log", "equal_count"):
        bins = data["histograms"][key]["bins"]
        assert sum(count for _, _, count in bins) == data["present"]
    assert "<summary>Equal widths" in page
    assert "<summary>Logarithmic" in page
    assert "<summary>Equal counts (quantiles)" in page


def test_numbers_by_category_list_the_categories_of_the_dataset(pages):
    page = pages["col-03-amount.html"]
    data = _data(page)

    dimension = next(item for item in data["dimensions"] if item["display"] == "region")
    assert {group["label"] for group in dimension["groups"]} == {"north", "south", "east", "west"}
    assert sum(group["count"] for group in dimension["groups"]) == data["present"]
    assert "<code>north</code>" in page


def test_date_column_page_counts_its_dates_by_period(pages):
    page = pages["col-04-sold-on.html"]
    data = _data(page)

    assert '<p class="eyebrow">02 / Over time</p>' in page
    series = data["series"][0]
    assert series["display"] == "sold_on"
    assert sum(count for _, count in series["periods"]) == 400
    assert 'id="key-figures"' not in page
    assert f"Records per {series['granularity']}" in page


def test_key_figures_state_the_completeness_of_the_column(pages):
    page = pages["col-03-amount.html"]

    assert "<dt>Completeness</dt>" in page
    assert "<dt>Total</dt>" in page


def test_categories_follow_the_order_their_labels_imply():
    from tabalyst.insights_numeric import natural_order

    def order(labels):
        return natural_order(labels, lambda x: x, lambda x: x != "other")

    assert order(["11-50", "51-200", "1-10", "1001+", "201-1000"]) == [
        "1-10", "11-50", "51-200", "201-1000", "1001+",
    ]
    assert order(["wed", "mon", "fri"]) == ["mon", "wed", "fri"]
    assert order(["other", "M", "S", "XL"]) == ["S", "M", "XL", "other"]
    assert order(["paris", "Nice", "lyon"]) == ["lyon", "Nice", "paris"]
    assert order(["GPU 10", "other", "GPU 2"]) == ["GPU 2", "GPU 10", "other"]


def test_category_column_page_lists_the_numeric_columns_by_its_values(pages):
    page = pages["col-02-region.html"]
    data = _data(page)

    assert '<p class="eyebrow">02 / By category</p>' in page
    assert 'id="key-figures"' not in page
    assert data["name"] == "region"
    dimension = next(item for item in data["dimensions"] if item["display"] == "amount")
    assert {group["label"] for group in dimension["groups"]} == {"north", "south", "east", "west"}
