# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The detail pages of ``tabalyst compare --details`` and the figures they draw: where
the changed rows are and how many values differ in each."""

from __future__ import annotations

import json
import os
import random
import re
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import build_document, compare_csv, render_detail_pages
from tabalyst.compare.details import (
    MAX_COLUMN_PAGES,
    MAX_MAP_COLUMNS,
    is_detail_page,
    retire_pages,
)
from tabalyst.compare.result import MAX_SLICES, SliceCounter
from tabalyst.report_charts import ECHARTS

HEADER = ["id", "name", "city", "amount"]


def _rows(count: int) -> list[list[str]]:
    return [
        [str(n), f"name{n}", f"city{n % 7}", str(n * 10)] for n in range(1, count + 1)
    ]


def _write(path: Path, rows: list[list[str]], header: list[str] = HEADER) -> Path:
    lines = [",".join(header)] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _scenario(tmp_path: Path) -> tuple[Path, Path]:
    """1,000 rows: a block deleted, a few cities changed, one row with 2 changes, one
    row added at the end."""
    reference = _rows(1000)
    compared = [row[:] for row in reference if not 300 < int(row[0]) <= 340]
    for row in compared[:3]:
        row[2] = "Paris"
    compared[10][2], compared[10][3] = "", "<b>1</b>"
    compared.append(["5000", "x", "y", "z"])
    return _write(tmp_path / "old.csv", reference), _write(
        tmp_path / "new.csv", compared
    )


def _run(old: Path, new: Path, *options: str) -> Result:
    return CliRunner().invoke(app, ["compare", str(old), str(new), *options])


# Any: the members of a JSON document.
def _compared(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))["compared"][0]


def _charts(page: str) -> dict[str, Any]:
    found = re.search(r'id="charts-data">(.*?)</script>', page, re.DOTALL)
    assert found is not None
    return json.loads(found.group(1))


# The figures ----------------------------------------------------------------------


def test_slices_do_not_depend_on_the_order_and_stay_bounded() -> None:
    positions = [n * n % 5000 for n in range(700)]
    ordered, shuffled = SliceCounter(), SliceCounter()
    for at in positions:
        ordered.add(at)
    random.Random(3).shuffle(positions)
    for at in positions:
        shuffled.add(at)

    result = ordered.slices(5000)

    assert result == shuffled.slices(5000)
    assert result.rows_per_slice == 32
    assert len(result.counts) == 157 <= MAX_SLICES
    assert sum(result.counts) == 700


@pytest.mark.parametrize(
    ("rows", "width", "slices"), [(0, 1, 0), (200, 1, 200), (201, 2, 101)]
)
def test_the_length_of_the_file_sets_the_slices(
    rows: int, width: int, slices: int
) -> None:
    result = SliceCounter().slices(rows)

    assert (result.rows_per_slice, len(result.counts)) == (width, slices)


def test_document_says_where_the_changed_rows_are(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    entry = build_document(compare_csv(old, new)).compared[0]

    reference = entry.positions.reference
    assert (reference.rows_per_slice, reference.slices) == (8, 125)
    assert sum(found.deleted for found in reference.listed) == entry.rows.deleted == 40
    assert sum(found.modified for found in reference.listed) == entry.rows.modified == 4
    first = reference.listed[0]
    assert (first.first_record, first.last_record, first.modified) == (1, 8, 3)
    (added,) = entry.positions.compared.listed
    assert (added.first_record, added.last_record, added.added) == (961, 961, 1)
    assert [
        (found.different, found.rows, found.share)
        for found in entry.modified_rows_by_changes
    ] == [(1, 3, 0.75), (2, 1, 0.25)]


@pytest.mark.parametrize("key", [None, "id"])
def test_both_methods_give_the_same_positions(tmp_path: Path, key: str | None) -> None:
    old, new = _scenario(tmp_path)

    memory = compare_csv(old, new, key=key, method="memory")
    stream = compare_csv(old, new, key=key, method="stream")

    assert memory.positions == stream.positions
    assert memory.rows_by_changes == stream.rows_by_changes


# The pages ------------------------------------------------------------------------


def test_details_writes_the_charts_the_rows_and_a_page_for_each_modified_column(
    tmp_path: Path,
) -> None:
    old, new = _scenario(tmp_path)

    result = _run(old, new, "--details")

    assert result.exit_code == 0, result.output
    folder = tmp_path / "new.compare"
    names = {path.name for path in folder.iterdir()}
    assert names == {
        "charts-overview.html",
        "rows.html",
        "col-03-city.html",
        "col-04-amount.html",
    }
    assert "(4 detail pages)" in result.stderr
    main = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    pages = {name: (folder / name).read_text(encoding="utf-8") for name in names}
    # Every relative link leads to a page that exists.
    for base, html in [(tmp_path, main), *((folder, html) for html in pages.values())]:
        links = re.findall(r'<a [^>]*href="(?!https:)([^"#]+)', html)
        assert all((base / link).resolve().is_file() for link in links), links
    for name in names:
        assert f'href="new.compare/{name}"' in main


def test_only_the_pages_with_charts_load_the_pinned_library(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    assert _run(old, new, "--details").exit_code == 0
    folder = tmp_path / "new.compare"

    for path in folder.iterdir():
        html = path.read_text(encoding="utf-8")
        tags = re.findall(r"<script src=[^>]*>", html)
        if path.name == "rows.html":
            assert tags == []
            continue
        (tag,) = tags
        assert f'src="{ECHARTS.url}"' in tag
        assert f'integrity="{ECHARTS.integrity}"' in tag
        assert "This chart needs JavaScript and a network connection" in html
    main = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    assert "<script src" not in main and "echarts" not in main.lower()


def test_the_charts_draw_the_figures_of_the_document(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    assert _run(old, new, "--details").exit_code == 0
    entry = _compared(tmp_path / "new.compare.json")

    page = (tmp_path / "new.compare" / "charts-overview.html").read_text("utf-8")
    charts = _charts(page)

    assert set(charts) == {"natures", "map", "deleted", "modified", "added", "changes"}
    assert charts["natures"]["counts"] == [n["count"] for n in entry["natures"]]
    assert charts["map"]["rows"] == ["city", "amount"]
    assert sum(cell[2] for cell in charts["map"]["cells"]) == 5
    assert sum(point[2] for point in charts["deleted"]["points"]) == 40
    assert charts["changes"]["points"] == [[1, 3], [2, 1]]
    column = (tmp_path / "new.compare" / "col-03-city.html").read_text("utf-8")
    assert _charts(column)["natures"]["counts"] == [3, 1]


def test_values_are_escaped_in_the_pages_and_their_data(tmp_path: Path) -> None:
    bad = "</script><b>1</b>"
    reference = _rows(6)
    compared = [row[:] for row in reference]
    compared[0][3] = compared[1][3] = bad
    reference[1][3] = reference[0][3]
    old = _write(tmp_path / "old.csv", reference)
    new = _write(tmp_path / "new.csv", compared)

    for _, html in render_detail_pages(build_document(compare_csv(old, new)), "../x"):
        assert bad not in html


def test_identical_files_have_pages_without_a_chart(tmp_path: Path) -> None:
    old = _write(tmp_path / "old.csv", _rows(5))
    new = _write(tmp_path / "new.csv", _rows(5))

    pages = dict(render_detail_pages(build_document(compare_csv(old, new)), "../x"))

    assert set(pages) == {"charts-overview.html", "rows.html"}
    assert "<script src" not in pages["charts-overview.html"]
    assert "No value differs." in pages["charts-overview.html"]


def test_a_wide_file_has_pages_for_its_most_different_columns_only(
    tmp_path: Path,
) -> None:
    width = MAX_COLUMN_PAGES + 5
    header = [f"c{n}" for n in range(width)]
    reference = [[str(row)] * width for row in range(3 * width)]
    compared = [row[:] for row in reference]
    # The first 5 columns differ once, the others twice.
    for column in range(width):
        compared[3 * column][column] = "x"
        if column >= 5:
            compared[3 * column + 1][column] = "x"
    old = _write(tmp_path / "old.csv", reference, header)
    new = _write(tmp_path / "new.csv", compared, header)

    pages = dict(render_detail_pages(build_document(compare_csv(old, new)), "../x"))

    columns = [name for name in pages if name.startswith("col-")]
    assert len(columns) == MAX_COLUMN_PAGES
    assert columns[0] == "col-06-c5.html"
    overview = pages["charts-overview.html"]
    assert "5 columns have no page" in overview
    assert len(_charts(overview)["map"]["rows"]) == MAX_MAP_COLUMNS


def test_columns_of_the_same_name_have_their_own_pages(tmp_path: Path) -> None:
    header = ["id", "é", "é", "e"]
    old = _write(
        tmp_path / "old.csv", [["1", "a", "b", "c"], ["2", "a", "b", "c"]], header
    )
    new = _write(
        tmp_path / "new.csv", [["1", "a", "x", "c"], ["2", "z", "b", "y"]], header
    )

    assert _run(old, new, "--details").exit_code == 0

    main = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    for name in ("col-02-e.html", "col-03-e.html", "col-04-e.html"):
        assert (tmp_path / "new.compare" / name).is_file()
        # Once in the sidebar, once in the table of the columns.
        assert main.count(f'href="new.compare/{name}"') == 2


# The files ------------------------------------------------------------------------


def test_without_details_no_folder_is_written(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    assert _run(old, new).exit_code == 0

    assert not (tmp_path / "new.compare").exists()
    main = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    assert "new.compare/" not in main


def test_running_again_removes_the_pages_that_are_no_longer_written(
    tmp_path: Path,
) -> None:
    old, new = _scenario(tmp_path)
    assert _run(old, new, "--details").exit_code == 0
    folder = tmp_path / "new.compare"
    notes = folder / "notes.txt"
    notes.write_text("mine", encoding="utf-8")
    foreign = folder / "col-09-mine.html"
    foreign.write_text("mine", encoding="utf-8")
    rows = [row[:] for row in _rows(1000)]
    rows[0][3] = "7"
    _write(new, rows)

    assert _run(old, new, "--details").exit_code == 0
    again = {path.name for path in folder.iterdir()}
    assert _run(old, new).exit_code == 0
    without = {path.name for path in folder.iterdir()}

    kept = {"notes.txt", "col-09-mine.html"}
    assert again == {"charts-overview.html", "rows.html", "col-04-amount.html"} | kept
    assert without == kept


def test_the_folder_is_removed_once_it_is_empty(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    assert _run(old, new, "--details").exit_code == 0

    assert _run(old, new).exit_code == 0

    assert not (tmp_path / "new.compare").exists()


def test_a_linked_folder_is_left_alone(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    assert _run(old, new, "--details").exit_code == 0
    link = tmp_path / "link"
    try:
        os.symlink(tmp_path / "new.compare", link, target_is_directory=True)
    except OSError:
        pytest.skip("symbolic links are not available")

    retire_pages(link)

    assert (tmp_path / "new.compare" / "rows.html").is_file()


def test_a_foreign_page_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    foreign = tmp_path / "new.compare" / "col-03-city.html"
    foreign.parent.mkdir()
    foreign.write_text("mine", encoding="utf-8")

    refused = _run(old, new, "--details")

    assert refused.exit_code == 4
    assert "not a detail page of Compare" in refused.stderr
    assert foreign.read_text(encoding="utf-8") == "mine"
    assert not (tmp_path / "new.compare.json").exists()
    assert _run(old, new, "--details", "--force").exit_code == 0
    assert is_detail_page(foreign)


def test_a_compared_file_is_never_replaced_by_a_detail_page(tmp_path: Path) -> None:
    folder = tmp_path / "result"
    folder.mkdir()
    old = _write(folder / "rows.html", _rows(5))
    new = _write(tmp_path / "new.csv", _rows(4))
    before = old.read_bytes()

    result = _run(old, new, "--details", "--force", "-o", str(tmp_path / "result.json"))

    assert result.exit_code == 4
    assert "never replaces" in result.stderr
    assert old.read_bytes() == before


def test_a_file_in_the_place_of_the_folder_is_refused(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)
    (tmp_path / "new.compare").write_text("mine", encoding="utf-8")

    result = _run(old, new, "--details", "--force")

    assert result.exit_code == 4
    assert (tmp_path / "new.compare").read_text(encoding="utf-8") == "mine"


def test_details_needs_a_document_path_with_an_extension(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    result = _run(old, new, "--details", "-o", str(tmp_path / "result"))

    assert result.exit_code == 4
    assert not (tmp_path / "result").exists()


def test_details_and_no_html_are_refused_together(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    result = _run(old, new, "--details", "--no-html")

    assert result.exit_code == 2
    assert not (tmp_path / "new.compare.json").exists()


# The sidebar ----------------------------------------------------------------------


def _sidebar(html: str) -> str:
    return html[html.index("<aside") : html.index("</aside>")]


@pytest.mark.parametrize("several", [False, True])
@pytest.mark.parametrize("start", [False, True])
def test_the_sidebar_of_each_detail_page_lists_its_sections_and_marks_the_page(
    tmp_path: Path, several: bool, start: bool
) -> None:
    old, new = _scenario(tmp_path)
    compared = [str(new)]
    options = ["--key", "id", "--details", "-o", str(tmp_path / "all.compare.json")]
    if several:
        third = tmp_path / "third.csv"
        third.write_bytes(new.read_bytes())
        # The same key twice, in this file alone.
        with third.open("a", encoding="utf-8", newline="") as handle:
            handle.write(new.read_text(encoding="utf-8").splitlines()[1] + "\n")
        compared.append(str(third))
    if start:
        first = tmp_path / "first.csv"
        first.write_bytes(new.read_bytes())
        options += ["--start", str(first)]

    result = _run(old, new, *compared[1:], *options)

    assert result.exit_code == 0, result.output
    pages = sorted((tmp_path / "all.compare").iterdir())
    assert {"charts-overview.html", "rows.html"} < {page.name for page in pages}
    for page in pages:
        html = page.read_text(encoding="utf-8")
        side = _sidebar(html)
        panels = re.findall(r'<section class="panel" id="([^"]+)"', html)
        assert re.findall(r'href="#([^"]+)"', side) == panels, page.name
        marked = re.findall(r'href="([^"]+)"[^>]*aria-current="page"', side)
        assert marked == [page.name]
        columns = {other.name for other in pages if other.name.startswith("col-")}
        assert columns <= set(re.findall(r'href="([^"]+)"', side))


@pytest.mark.parametrize("several", [False, True])
@pytest.mark.parametrize("details", [False, True])
def test_the_sidebar_of_the_main_page_links_to_what_exists_and_loads_nothing(
    tmp_path: Path, several: bool, details: bool
) -> None:
    old, new = _scenario(tmp_path)
    with old.open("a", encoding="utf-8", newline="") as handle:
        handle.write(old.read_text(encoding="utf-8").splitlines()[1] + "\n")
    first = tmp_path / "first.csv"
    first.write_bytes(new.read_bytes())
    options = ["--key", "id", "--start", str(first)]
    options += ["-o", str(tmp_path / "all.compare.json")]
    if several:
        third = tmp_path / "third.csv"
        third.write_bytes(new.read_bytes())
        options.insert(0, str(third))
    if details:
        options.append("--details")

    result = _run(old, new, *options)

    assert result.exit_code == 0, result.output
    html = (tmp_path / "all.compare.html").read_text(encoding="utf-8")
    side = _sidebar(html)
    sections = re.findall(r'href="#([^"]+)"(?! aria-current)', side)
    blocks = r'<(?:section class="panel"|details class="filebox") id="([^"]+)"'
    # The rows of each of several files are in the block of the file.
    inside = re.compile(r"(modified|deleted|added|keys)-\d")
    assert sections == [
        name for name in re.findall(blocks, html) if not inside.fullmatch(name)
    ]
    pages = set(re.findall(r'href="(all\.compare/[^"]+)"', side))
    folder = tmp_path / "all.compare"
    written = {f"all.compare/{path.name}" for path in folder.glob("*.html")}
    assert pages == written
    assert bool(pages) == details
    assert ('aria-current="page"' in side) == details
    assert not re.search(r"<script[^>]* src=|<link[^>]* href=\"http", html)


def test_every_page_has_the_logo_of_the_report(tmp_path: Path) -> None:
    parts = files("tabalyst").joinpath("templates/report_parts.html")
    logo = parts.read_text(encoding="utf-8").split("macro logo() -%}")[1]
    logo = logo.split("{%-")[0].strip()
    old, new = _scenario(tmp_path)

    assert _run(old, new, "--details").exit_code == 0

    for page in tmp_path.rglob("*.html"):
        assert logo in _sidebar(page.read_text(encoding="utf-8")), page.name
