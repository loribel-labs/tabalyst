# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The gaps between the numbers and between the dates of a column (``gaps``): how they
are measured, counted, stored in the document and drawn in the detail pages."""

from __future__ import annotations

import random
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from tabalyst.compare import (
    CompareDocument,
    build_document,
    compare_files,
    load_document,
    parse_tolerances,
    render_detail_pages,
)
from tabalyst.compare.document import ColumnFacts, document_text, every_interval
from tabalyst.compare.gaps import duration_text
from tabalyst.compare.labels import date_gap_words, interval_words, number_gap_words
from tabalyst.i18n import use_language

METHODS = ("memory", "stream")
Pairs = list[tuple[str, str]]


def _write(path: Path, header: str, rows: list[tuple[str, ...]]) -> Path:
    lines = [header, *(",".join(row) for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _document(folder: Path, *files: Pairs, **options: Any) -> CompareDocument:
    """One compared file for each list of values before and after of a column ``v``."""
    rows = [(str(at), before) for at, (before, _) in enumerate(files[0])]
    reference = _write(folder / "ref.csv", "id,v", rows)
    compared = [
        _write(
            folder / f"new{number}.csv",
            "id,v",
            [(str(at), after) for at, (_, after) in enumerate(pairs)],
        )
        for number, pairs in enumerate(files, start=1)
    ]
    return build_document(*compare_files(reference, compared, key="id", **options))


def _column(folder: Path, pairs: Pairs, **options: Any) -> ColumnFacts:
    return _document(folder, pairs, **options).compared[0].columns[1]


@pytest.mark.parametrize("method", METHODS)
def test_numbers_are_counted_by_gap_against_the_reference(
    tmp_path: Path, method: str
) -> None:
    pairs = [("10", "110"), ("5.5", "105.5"), ("7", "4"), ("1", "1.004"), ("3", "3")]
    gaps = _column(tmp_path, pairs, method=method).gaps
    assert gaps.dates is None
    found = gaps.numbers
    assert found is not None
    assert (found.measured, found.increases, found.decreases) == (4, 3, 1)
    assert (found.increases_share, found.decreases_share) == (0.75, 0.25)
    assert (found.smallest, found.largest) == ("0.004", "100")
    assert (found.distinct, found.repeated, found.covered) == (3, 1, 2)
    assert [(e.gap, e.count, e.share) for e in found.listed] == [("100", 2, 0.5)]
    counted = {(e.lower, e.upper): e.count for e in found.intervals if e.count}
    assert counted == {("-5", "-2"): 1, ("0", "0.01"): 1, ("100", "200"): 2}
    # Without a hole between the first and the last.
    for one, following in zip(found.intervals, found.intervals[1:], strict=False):
        assert one.upper == following.lower


@pytest.mark.parametrize(
    ("before", "after", "gap", "interval"),
    [
        ("2026-01-01", "2026-01-02", "P1D", (1, 2)),
        ("2026-01-02", "2026-01-01", "-P1D", (-2, -1)),
        ("2026-01-01", "2026-01-08", "P7D", (2, 8)),
        ("2026-01-01", "2026-01-09", "P8D", (8, 31)),
        ("2026-01-01", "2026-02-01", "P31D", (31, 366)),
        ("2025-01-01", "2026-01-02", "P366D", (366, None)),
        ("2026-01-02", "2025-01-01", "-P366D", (None, -366)),
        ("2026-01-01 10:00:00", "2026-01-01 08:30:00", "-PT1H30M", (-1, 0)),
        ("2026-01-01 10:00:00", "2026-01-03 09:00:00", "P1DT23H", (1, 2)),
    ],
)
def test_dates_are_counted_in_intervals_of_days(
    tmp_path: Path,
    before: str,
    after: str,
    gap: str,
    interval: tuple[int | None, int | None],
) -> None:
    found = _column(tmp_path, [(before, after)]).gaps.dates
    assert found is not None
    assert (found.smallest, found.largest) == (gap, gap)
    assert [(e.lower_days, e.upper_days) for e in found.intervals] == [interval]
    assert found.listed == []


def test_values_that_read_in_two_ways_have_no_gap(tmp_path: Path) -> None:
    numbers = _column(tmp_path, [('"1,234"', "9"), ("1", "2")]).gaps.numbers
    assert numbers is not None
    assert (numbers.measured, numbers.ambiguous) == (1, 1)
    pairs = [("03/04/2026", "05/06/2026")]
    dates = _column(tmp_path, pairs).gaps.dates
    assert dates is not None
    assert (dates.measured, dates.ambiguous) == (0, 1)
    assert (dates.smallest, dates.largest, dates.intervals) == (None, None, [])
    settled = _column(tmp_path, pairs, date_order="dmy").gaps.dates
    assert settled is not None
    assert (settled.ambiguous, settled.smallest) == (0, "P63D")


def test_only_another_number_or_another_date_has_a_gap(tmp_path: Path) -> None:
    pairs = [("a", "b"), ("1.0", "1"), ("", "4"), ("5", ""), ("2026-01-01", "7")]
    gaps = _column(tmp_path, pairs).gaps
    assert (gaps.numbers, gaps.dates) == (None, None)


def test_values_within_the_tolerance_and_ignored_columns_have_no_gap(
    tmp_path: Path,
) -> None:
    pairs = [("10", "10.5"), ("10", "12")]
    found = _column(tmp_path, pairs, tolerances=parse_tolerances(["1"])).gaps.numbers
    assert found is not None
    assert (found.measured, found.smallest) == (1, "2")
    document = _document(tmp_path, pairs, ignore=["v"])
    assert [entry.column for entry in document.compared[0].columns] == ["id"]


def test_every_method_counts_the_same_gaps_as_a_direct_count(tmp_path: Path) -> None:
    chance = random.Random(5)
    pairs = []
    for _ in range(3000):
        before = Decimal(chance.randrange(-50_000, 50_000)).scaleb(-2)
        step = Decimal(chance.choice([0, 1, 100, -100, chance.randrange(9**9)]))
        pairs.append((str(before), str(before + step.scaleb(-2))))
    moved = [Decimal(b) - Decimal(a) for a, b in pairs if Decimal(a) != Decimal(b)]
    found = _column(tmp_path, pairs, method="memory").gaps
    assert found == _column(tmp_path, pairs, method="stream").gaps
    assert found.numbers is not None
    assert found.numbers.measured == len(moved)
    assert found.numbers.increases == sum(gap > 0 for gap in moved)
    counted = Counter(moved)
    assert found.numbers.distinct == len(counted)
    assert found.numbers.repeated == sum(n > 1 for n in counted.values())
    top = found.numbers.listed[0]
    assert (Decimal(top.gap), top.count) in counted.items()
    assert top.count == max(counted.values())
    for entry in found.numbers.intervals:
        lower = Decimal(entry.lower or "-Infinity")
        upper = Decimal(entry.upper or "Infinity")
        if upper <= 0:
            expected = sum(lower < gap <= upper for gap in moved if gap < 0)
        else:
            expected = sum(lower <= gap < upper for gap in moved if gap > 0)
        assert entry.count == expected


@pytest.mark.parametrize(
    ("gap", "text"),
    [
        (timedelta(days=1), "P1D"),
        (-timedelta(hours=1), "-PT1H"),
        (timedelta(days=2, minutes=3, seconds=4, microseconds=500_000), "P2DT3M4.5S"),
        (-timedelta(days=1, hours=2), "-P1DT2H"),
    ],
)
def test_a_duration_is_written_in_iso_8601(gap: timedelta, text: str) -> None:
    assert duration_text(gap) == text


def test_the_gaps_read_in_the_language_of_the_page() -> None:
    assert number_gap_words("1234.5") == "+1,234.5"
    assert number_gap_words("-0.01") == "\u22120.01"
    assert date_gap_words("P1D") == "+1 day"
    assert date_gap_words("-P2DT3H4.5S") == "\u22122 days 3 h 4.5 s"
    with use_language("fr"):
        assert date_gap_words("P2D") == "+2 jours"
        assert number_gap_words("0.5") == "+0,5"


def test_every_interval_has_a_name_of_its_own() -> None:
    for kind in ("numbers", "dates"):
        names = [interval_words(entry) for entry in every_interval(kind)]
        assert len(set(names)) == len(names)


def test_the_column_page_shows_the_gaps_only_when_there_are_some(
    tmp_path: Path,
) -> None:
    document = _document(tmp_path, [("10", "110"), ("20", "120"), ("9", "1")])
    pages = dict(render_detail_pages(document, "main.html"))
    page = next(html for name, html in pages.items() if name.startswith("col-"))
    assert 'id="gaps"' in page
    assert 'data-chart="gaps-numbers"' in page
    assert "+100 to +200" in page
    assert "4 / Examples" in page
    text = dict(render_detail_pages(document, "main.html", language="fr"))
    french = next(html for name, html in text.items() if name.startswith("col-"))
    assert "De combien les valeurs ont changé" in french
    plain = _document(tmp_path, [("a", "b")])
    pages = dict(render_detail_pages(plain, "main.html"))
    page = next(html for name, html in pages.items() if name.startswith("col-"))
    assert 'id="gaps"' not in page
    assert "3 / Examples" in page


def test_the_charts_of_several_files_share_their_intervals_and_scale(
    tmp_path: Path,
) -> None:
    from tabalyst.compare.details import _gap_charts

    first = [("10", "11"), ("10", "11"), ("10", "11")]
    second = [("10", "9"), ("10", "10"), ("10", "60")]
    document = _document(tmp_path, first, second)
    one, other = _gap_charts([item.columns[1] for item in document.compared])
    assert one["numbers"]["labels"] == other["numbers"]["labels"]
    assert one["numbers"]["most"] == other["numbers"]["most"] == 3
    assert sum(one["numbers"]["counts"]) == 3
    assert sum(other["numbers"]["counts"]) == 2
    pages = dict(render_detail_pages(document, "main.html"))
    page = next(html for name, html in pages.items() if name.startswith("col-"))
    assert 'data-chart="gaps-numbers-1"' in page
    assert 'data-chart="gaps-numbers-2"' in page


def test_the_document_with_gaps_is_read_back(tmp_path: Path) -> None:
    document = _document(tmp_path, [("1", "2"), ("2026-01-01", "2026-01-05")])
    path = tmp_path / "out.json"
    path.write_text(document_text(document), encoding="utf-8")
    assert load_document(path.read_text(encoding="utf-8")) == document
