# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Several files compared with one reference: each result is the one of the file alone,
and the document, the pages and the summary show them side by side."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    CompareDocument,
    budget,
    build_document,
    compare_csv,
    compare_files,
    default_labels,
    render_compare_page,
    render_detail_pages,
)
from tabalyst.compare.engine import MAX_COMPARED_FILES, StructureMismatchError
from tabalyst.errors import InputError

HEADER = "id,city,amount,note"


def _write(path: Path, rows: list[list[str]], header: str = HEADER) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [header, *(",".join(row) for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _reference(count: int = 300) -> list[list[str]]:
    return [
        [str(n), ("Laval", "Québec")[n % 2], f"{n}.50", f"n{n}"]
        for n in range(1, count + 1)
    ]


def _scenario(folder: Path) -> tuple[Path, list[Path]]:
    """Files whose keys collide in every way: the same key is unchanged in one file,
    changed, repeated, deleted or added in the others, and the reference repeats one."""
    rows = _reference()
    first = [row[:] for row in rows if row[0] != "7"]
    first[0][1] = "LAVAL"
    first[9][2] = ""
    first += [["900", "x", "1", "a"], first[0][:], ["1", "other", "1", "a"]]
    second = [row[:] for row in reversed(rows) if int(row[0]) > 20]
    for row in second[:30]:
        row[1] = row[1].replace("é", "e")
    second += [["900", "y", "2", "b"], ["900", "z", "3", "c"]]
    third = [row[:] for row in rows]
    third[0][1] = "Lyon"
    reference = [*rows, ["3", "again", "1", "a"], rows[4][:]]
    return _write(folder / "ref.csv", reference), [
        _write(folder / "a.csv", first),
        _write(folder / "b.csv", second),
        _write(folder / "c.csv", third),
        _write(folder / "same.csv", reference),
    ]


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def _charts(page: str) -> dict[str, Any]:
    found = re.search(r'id="charts-data">(.*?)</script>', page, re.DOTALL)
    assert found is not None
    charts: dict[str, Any] = json.loads(found[1])
    return charts


# The comparison -------------------------------------------------------------------


@pytest.mark.parametrize("storage", ["whole", "memory", "disk"])
def test_each_file_has_the_result_it_has_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, storage: str
) -> None:
    reference, files = _scenario(tmp_path)
    if storage == "memory":
        monkeypatch.setattr(budget, "BASE_BYTES", 0)
    method, size = ("memory", 1024) if storage == "whole" else ("stream", 1)

    together = build_document(
        *compare_files(reference, files, key="id", method=method, memory_budget_mb=size)
    )

    assert together.compared[0].reading.key_index == (
        None if storage == "whole" else storage
    )
    for path, item in zip(files, together.compared, strict=True):
        alone = build_document(compare_csv(reference, path, key="id", method="memory"))
        assert item.model_copy(update={"reading": None}) == alone.compared[
            0
        ].model_copy(update={"reading": None})
        assert together.reference == alone.reference


def test_the_order_of_the_files_does_not_change_their_results(tmp_path: Path) -> None:
    reference, files = _scenario(tmp_path)

    def results(paths: list[Path]) -> dict[str, Any]:
        found = compare_files(
            reference, paths, key="id", method="stream", memory_budget_mb=1
        )
        return {r.compared.name: build_document(r).compared[0] for r in found}

    assert results(files) == results(files[::-1])


def test_the_progress_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tabalyst.compare.keystream.PROGRESS_ROWS", 200)
    reference, files = _scenario(tmp_path)
    seen: list[tuple[int, int]] = []

    compare_files(
        reference,
        files[:2],
        key="id",
        method="stream",
        on_progress=lambda position, rows: seen.append((position, rows)),
    )

    assert seen == [(0, 200), (1, 200)]


def test_several_files_need_a_key(tmp_path: Path) -> None:
    reference, files = _scenario(tmp_path)

    with pytest.raises(InputError, match="needs a key column"):
        compare_files(reference, files)


def test_a_file_given_twice_and_the_reference_itself_are_refused(
    tmp_path: Path,
) -> None:
    reference, files = _scenario(tmp_path)

    with pytest.raises(InputError, match="given twice"):
        compare_files(reference, [files[0], files[1], files[0]], key="id")
    with pytest.raises(InputError, match="both the reference and a file"):
        compare_files(reference, [files[0], reference], key="id")


def test_too_many_files_are_refused(tmp_path: Path) -> None:
    reference, files = _scenario(tmp_path)

    with pytest.raises(InputError, match="At most 20 files"):
        compare_files(reference, files * MAX_COMPARED_FILES, key="id")


def test_a_file_of_another_structure_is_named_before_any_comparison(
    tmp_path: Path,
) -> None:
    reference, files = _scenario(tmp_path)
    other = _write(tmp_path / "other.csv", [["1", "a"]], "id,city")
    seen: list[int] = []

    with pytest.raises(StructureMismatchError, match=r"other\.csv: .*amount, note"):
        compare_files(
            reference,
            [files[0], other],
            key="id",
            method="stream",
            on_progress=lambda position, _: seen.append(position),
        )
    assert seen == []


# The document ---------------------------------------------------------------------


def _document(folder: Path) -> CompareDocument:
    reference, files = _scenario(folder)
    return build_document(*compare_files(reference, files, key="id"))


def test_document_adds_the_files_up_without_ranking_them(tmp_path: Path) -> None:
    document = _document(tmp_path)

    assert [item.label for item in document.compared] == [
        "a.csv",
        "b.csv",
        "c.csv",
        "same.csv",
    ]
    across = document.across_files
    total = sum(item.values.different for item in document.compared)
    assert sum(entry.count for entry in across.natures) == total
    assert sum(entry.different for entry in across.columns) == total
    assert [entry.column for entry in across.columns] == HEADER.split(",")
    city = across.columns[1]
    assert (city.files, city.different) == (3, 17)


def test_files_of_the_same_name_are_told_apart_by_their_position() -> None:
    assert default_labels(["a.csv", "b.csv", "a.csv"]) == [
        "a.csv (1)",
        "b.csv",
        "a.csv (3)",
    ]


# The pages ------------------------------------------------------------------------


def test_the_page_shows_the_files_side_by_side_and_loads_nothing(
    tmp_path: Path,
) -> None:
    html = render_compare_page(_document(tmp_path))

    assert "4 files compared with ref.csv" in html
    assert "not a ranking" in html
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert {"file-1", "file-4", "modified-1", "deleted-2", "keys-1", "keys"} <= set(ids)
    assert set(re.findall(r'href="#([^"]+)"', html)) <= set(ids)
    assert "<script src" not in html and "echarts" not in html.lower()


def test_the_detail_pages_are_shared_by_the_files(tmp_path: Path) -> None:
    document = _document(tmp_path)

    pages = dict(render_detail_pages(document, "../x.html"))

    assert set(pages) == {
        "charts-overview.html",
        "rows.html",
        "col-02-city.html",
        "col-03-amount.html",
    }
    charts = _charts(pages["charts-overview.html"])
    assert charts["map"]["rows"] == ["city", "amount"]
    assert charts["map"]["columns"] == ["a.csv", "b.csv", "c.csv", "same.csv"]
    assert charts["natures"]["rows"] == charts["map"]["columns"]
    # One scale for the charts of a kind; a file without a change has no chart.
    assert {name for name in charts if name.startswith("deleted")} == {
        "deleted-1",
        "deleted-2",
    }
    assert charts["deleted-1"]["most"] == charts["deleted-2"]["most"]
    assert charts["deleted-1"]["slices"] == charts["deleted-2"]["slices"]
    column = _charts(pages["col-03-amount.html"])["natures"]
    assert column["cells"] == [[0, 0, 1, 1.0]]
    for html in pages.values():
        ids = re.findall(r'\bid="([^"]+)"', html)
        assert len(ids) == len(set(ids))


def test_labels_and_values_are_escaped(tmp_path: Path) -> None:
    bad = "</script><b>1</b>"
    reference, files = _scenario(tmp_path)
    rows = _reference()
    rows[0][3] = bad
    files[0] = _write(tmp_path / "bad.csv", rows)
    document = build_document(
        *compare_files(reference, files[:2], key="id"), labels=[bad, "b"]
    )

    assert bad not in render_compare_page(document)
    for _, html in render_detail_pages(document, "../x"):
        assert bad not in html


# The command ----------------------------------------------------------------------


def test_command_writes_one_document_and_one_page_beside_the_reference(
    tmp_path: Path,
) -> None:
    reference, files = _scenario(tmp_path / "in")

    result = _run(reference, *files[:2], "--key", "id", "-l", "One", "-l", "Two")

    assert result.exit_code == 0, result.output
    assert sorted(p.name for p in (tmp_path / "in").iterdir()) == sorted(
        ["ref.csv", "a.csv", "b.csv", "c.csv", "same.csv"]
        + ["ref.compare.json", "ref.compare.html"]
    )
    text = (tmp_path / "in" / "ref.compare.json").read_text(encoding="utf-8")
    assert [item["label"] for item in json.loads(text)["compared"]] == ["One", "Two"]
    assert str(tmp_path) not in text
    assert "[1] One" in result.stdout and "[2] Two" in result.stdout
    assert "2 in ref.csv" in result.stderr
    assert "2 in One" in result.stderr and "1 in Two" in result.stderr


def test_summary_continues_in_another_table_beyond_five_files(tmp_path: Path) -> None:
    reference, _ = _scenario(tmp_path)
    files = [
        _write(tmp_path / f"f{n}.csv", _reference()[: 290 + n]) for n in range(1, 8)
    ]

    result = _run(reference, *files, "-k", "id")

    assert result.exit_code == 0, result.output
    lines = [line for line in result.stdout.splitlines() if "Compared rows" in line]
    assert [line.split()[2:] for line in lines] == [
        ["291", "292", "293", "294", "295"],
        ["296", "297"],
    ]


@pytest.mark.parametrize(
    ("labels", "message"),
    [
        (["A"], "given 1 times for 2"),
        (["A", "A"], "must be different"),
        (["A", " "], "cannot be empty"),
    ],
)
def test_command_refuses_labels_that_do_not_name_each_file(
    tmp_path: Path, labels: list[str], message: str
) -> None:
    reference, files = _scenario(tmp_path)
    options = [part for label in labels for part in ("--label", label)]

    result = _run(reference, *files[:2], "-k", "id", *options)

    assert result.exit_code == 2
    assert message in result.stderr
    assert not (tmp_path / "ref.compare.json").exists()


def test_command_advises_labels_for_files_of_the_same_name(tmp_path: Path) -> None:
    reference, _ = _scenario(tmp_path)
    files = [_write(tmp_path / n / "x.csv", _reference()) for n in ("one", "two")]

    result = _run(reference, *files, "-k", "id")

    assert result.exit_code == 0, result.output
    assert "[2] x.csv (2)" in result.stdout
    assert "Use --label" in result.stderr


@pytest.mark.parametrize("position", [0, 1, 2, 3])
def test_command_never_replaces_any_input_even_with_force(
    tmp_path: Path, position: int
) -> None:
    reference, files = _scenario(tmp_path)
    inputs = [reference, *files[:3]]
    before = [path.read_bytes() for path in inputs]

    result = _run(*inputs, "-k", "id", "-o", inputs[position], "--force")

    assert result.exit_code == 4
    assert "is one of the files to compare" in result.stderr
    assert [path.read_bytes() for path in inputs] == before
    assert not list(tmp_path.glob("*.html"))


def test_command_never_replaces_an_input_by_a_page(tmp_path: Path) -> None:
    reference, files = _scenario(tmp_path)
    page = _write(tmp_path / "out.html", _reference())
    detail = _write(tmp_path / "out" / "rows.html", _reference())
    for last in (page, detail):
        before = last.read_bytes()

        result = _run(
            reference, files[0], last, "-k", "id", "--details", "--force",
            "-o", tmp_path / "out.json",
        )  # fmt: skip

        assert result.exit_code == 4
        assert last.read_bytes() == before
        assert not (tmp_path / "out.json").exists()
