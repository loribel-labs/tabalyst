# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The numbers of a column by part of a date on the Insights pages
(docs/dev/insights/design.md 4.4 and 4.5): the By date section of a numeric column, the
Numbers over time section of a date column, read from ``date_stats``."""

from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from datetime import date

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.insights_numeric import number
from tabalyst.insights_timeline import WEEKDAYS, years_of
from tabalyst.scanner.secondpass.models import (
    DateStatsExclusions,
    DateStatsResult,
    MomentSummary,
    PeriodMoments,
    StatsAssociation,
)

runner = CliRunner()
ROWS = 400


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path.parent / f"{tmp_path.name}-home"))


def _rows() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for n in range(ROWS):
        amount = "" if n % 11 == 0 else f"{10 + (n % 4) * 40 + (n * 7919 % 97) / 3:.2f}"
        rows.append((amount, f"{2024 + n % 2}-{n % 12 + 1:02d}-{n % 27 + 1:02d}"))
    return rows


@pytest.fixture
def pages(tmp_path):
    path = tmp_path / "sales.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "amount", "sold_on"])
        for n, (amount, sold_on) in enumerate(_rows()):
            writer.writerow([n + 1, amount, sold_on])
    result = runner.invoke(app, ["insights", str(path), "--yes"])
    assert result.exit_code == 0, result.output
    folder = tmp_path / "sales.insights"
    return {item.name: item.read_text(encoding="utf-8") for item in folder.iterdir()}


def _data(page: str) -> dict:
    found = re.search(r'<script type="application/json" data-ins-data>(.*?)</script>', page, re.DOTALL)
    assert found is not None
    return json.loads(found.group(1).replace("\\u0026", "&"))


def _oracle(part) -> dict[str, list[float]]:
    groups: dict[str, list[float]] = defaultdict(list)
    for amount, sold_on in _rows():
        if amount:
            groups[part(date.fromisoformat(sold_on))].append(float(amount))
    return groups


def _view(page: str, key: str) -> list[list]:
    timeline = _data(page)["timelines"][0]
    return next(view["rows"] for view in timeline["views"] if view["key"] == key)


def test_numeric_page_draws_the_numbers_by_month_year_and_weekday_of_each_date(pages):
    page = pages["col-02-amount.html"]

    assert '<p class="eyebrow">05 / By date</p>' in page
    assert _data(page)["timelines"][0]["display"] == "sold_on"
    for key, part in (
        ("period", lambda d: f"{d.year}-{d.month:02d}"),
        ("year", lambda d: str(d.year)),
        ("weekday", lambda d: WEEKDAYS[d.weekday()]),
    ):
        oracle = _oracle(part)
        rows = {row[0]: row for row in _view(page, key) if row[1]}
        assert {label: row[1] for label, row in rows.items()} == {
            label: len(values) for label, values in oracle.items()
        }
        for label, values in oracle.items():
            assert rows[label][2] == pytest.approx(math.fsum(values), rel=1e-12)


def test_date_page_lists_the_numeric_columns_over_time_in_tables(pages):
    page = pages["col-03-sold-on.html"]

    assert '<p class="eyebrow">03 / Numbers over time</p>' in page
    assert 'href="#by-date"' in page
    assert "<summary>By month" in page and "<summary>By year" in page
    assert "<summary>By day of the week" in page
    assert "<summary>By hour" not in page
    assert _data(page)["timelines"][0]["display"] == "amount"


def test_the_tables_hold_the_figures_without_javascript(pages):
    page = pages["col-02-amount.html"]
    oracle = _oracle(lambda d: str(d.year))
    total = math.fsum(oracle["2024"])

    assert '<th scope="row">2024</th><td class="num">' in page
    assert f"<td class=\"num\">{number(total)}</td>" in page


def _month(period: str, values: list[float]) -> PeriodMoments:
    total = math.fsum(values)
    return PeriodMoments(
        period=period,
        count=len(values),
        rows=len(values) + 1,
        value_missing=1,
        min=min(values),
        max=max(values),
        sum=total,
        mean=total / len(values),
        std=0.0,
        positive=len(values),
    )


def test_years_merge_the_months_exactly_for_counts_and_extremes():
    association = StatsAssociation(defined=False, n=0, groups=0, reason="too_few_rows")
    result = DateStatsResult(
        source="source",
        temporal_kind="date",
        granularity="month",
        date="column_1",
        date_display="d",
        rows=9,
        counted=6,
        excluded=DateStatsExclusions(
            date_missing=0, value_missing=3, both_missing=0, ambiguous=0, unplaced=0
        ),
        overall=MomentSummary(count=6, rows=9, value_missing=3),
        periods=[
            _month("2024-01", [1.0, 2.0]),
            _month("2024-05", [10.0]),
            _month("2025-02", [4.0, 5.0, 6.0]),
        ],
        weekdays=[],
        hours=[],
        by_period=association,
    )

    years = {group.label: group for group in years_of(result)}

    assert list(years) == ["2024", "2025"]
    assert (years["2024"].count, years["2024"].rows, years["2024"].sum) == (3, 5, 13.0)
    assert (years["2024"].min, years["2024"].max) == (1.0, 10.0)
    assert years["2025"].mean == 5.0
