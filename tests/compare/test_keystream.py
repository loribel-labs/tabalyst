# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Compare by key under ``stream``: the index in memory, then on disk."""

import json
from pathlib import Path
from typing import Literal

import jsonschema
import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.compare import (
    budget,
    build_document,
    compare_csv,
    compare_schema,
    document_text,
    keystream,
    render_compare_page,
)
from tabalyst.compare.engine import CompareResult
from tabalyst.compare.keyindex import KeyIndex, Paired, Repeated, row_bytes
from tabalyst.csv_records import CsvRecordError

HEADER = ["id", "name", "city", "amount"]


def _rows(count: int) -> list[list[str]]:
    return [
        [str(n), f"name{n}", f"city{n % 7}", str(n * 10)] for n in range(1, count + 1)
    ]


def _write(path: Path, rows: list[list[str]]) -> Path:
    lines = [",".join(HEADER)] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _pair(
    tmp_path: Path, old: list[list[str]], new: list[list[str]]
) -> tuple[Path, Path]:
    return _write(tmp_path / "old.csv", old), _write(tmp_path / "new.csv", new)


def _keyed_scenario(tmp_path: Path) -> tuple[Path, Path]:
    """The compared file in reverse order, keys deleted and added, values modified."""
    reference = _rows(300)
    compared = [row[:] for n, row in enumerate(reference) if n not in {0, 7, 150, 299}]
    compared[3][1] = "changed"
    compared[40][3] = "999"
    compared[41][2] = "elsewhere"
    compared[200][1] = "again"
    compared += [["new1", "a", "b", "c"], ["new2", "d", "e", "f"]]
    compared.reverse()
    return _pair(tmp_path, reference, compared)


def _counts(result: CompareResult) -> tuple[int, ...]:
    return (
        result.deleted_rows,
        result.modified_rows,
        result.unchanged_rows,
        result.added_rows,
        result.changed_values,
    )


def _stream(old: Path, new: Path, *, disk: bool, **options: object) -> CompareResult:
    # A budget of 1 MiB leaves no room for the index besides the interpreter, so it
    # moves to disk at the first row.
    budget_mb = 1 if disk else 1024
    return compare_csv(
        old, new, key="id", method="stream", memory_budget_mb=budget_mb, **options
    )  # type: ignore[arg-type]


@pytest.mark.parametrize("disk", [False, True])
def test_stream_by_key_agrees_with_memory_whatever_the_order(
    tmp_path: Path, disk: bool
) -> None:
    old, new = _keyed_scenario(tmp_path)

    memory = compare_csv(old, new, key="id", method="memory")
    stream = _stream(old, new, disk=disk)

    assert stream.reading.method == "stream"
    assert stream.reading.key_index == ("disk" if disk else "memory")
    assert stream.reading.window is None
    assert _counts(stream) == _counts(memory) == (4, 4, 292, 2, 4)
    assert stream.alignment == "exact"
    assert stream.column_differences == memory.column_differences
    assert stream.examples == memory.examples
    assert (stream.reference, stream.compared) == (memory.reference, memory.compared)


@pytest.mark.parametrize("disk", [False, True])
def test_stream_by_key_keeps_examples_in_file_order_with_their_key(
    tmp_path: Path, disk: bool
) -> None:
    old, new = _keyed_scenario(tmp_path)

    examples = _stream(old, new, disk=disk, max_examples=2).examples

    assert [row.record for row in examples.deleted] == [1, 8]
    assert [row.values[0] for row in examples.added] == ["new2", "new1"]
    modified = examples.modified
    assert [row.reference_record for row in modified] == [5, 43]
    assert [row.key for row in modified] == ["5", "43"]
    assert modified[0].changes[0].after == "changed"


def _repeated_scenario(tmp_path: Path) -> tuple[Path, Path]:
    """Copies and conflicts in both files, on kept, modified, deleted and added keys,
    and rows without a key."""
    reference = _rows(30)
    reference += [
        reference[2][:],
        ["5", "other", "city5", "50"],
        reference[4][:],
        reference[9][:],
        ["", "a", "b", "c"],
        ["", "a", "b", "d"],
    ]
    compared = [row[:] for row in _rows(30) if row[0] != "10"]
    compared[2][1] = "changed"
    compared += [
        compared[2][:],
        _rows(3)[2],  # the reference row, not the first compared row of the key
        ["x", "a", "b", "c"],
        ["x", "a", "b", "c"],
        ["x", "a", "z", "z"],
    ]
    compared.reverse()
    return _pair(tmp_path, reference, compared)


@pytest.mark.parametrize("disk", [False, True])
def test_repeated_keys_are_counted_apart_like_memory(
    tmp_path: Path, disk: bool
) -> None:
    old, new = _repeated_scenario(tmp_path)

    memory = compare_csv(old, new, key="id", method="memory")
    stream = _stream(old, new, disk=disk)

    assert stream.reference_keys == memory.reference_keys
    assert stream.compared_keys == memory.compared_keys
    assert stream.column_differences == memory.column_differences
    assert stream.examples == memory.examples
    assert _counts(stream) == _counts(memory)
    keys = memory.reference_keys
    assert keys is not None
    assert (keys.distinct, keys.repeated_keys) == (31, 4)
    assert (keys.exact_copies, keys.conflicts, keys.empty_rows) == (3, 2, 2)
    keys = memory.compared_keys
    assert keys is not None
    assert (keys.distinct, keys.repeated_keys) == (30, 2)
    assert (keys.exact_copies, keys.conflicts, keys.empty_rows) == (0, 4, 0)


@pytest.mark.parametrize("method", ["memory", "stream"])
def test_the_rows_of_each_file_add_up_with_repeated_keys(
    tmp_path: Path, method: Literal["memory", "stream"]
) -> None:
    old, new = _repeated_scenario(tmp_path)

    result = compare_csv(old, new, key="id", method=method)
    rows = build_document(result).compared[0].rows

    assert rows.reference == rows.deleted + rows.matched + rows.reference_repeated
    assert rows.compared == rows.added + rows.matched + rows.compared_repeated
    assert rows.matched == rows.unchanged + rows.modified


@pytest.mark.parametrize("disk", [False, True])
def test_a_repeated_key_is_compared_by_its_first_row(
    tmp_path: Path, disk: bool
) -> None:
    reference, compared = _rows(5), _rows(5)
    compared[1][1] = "first"
    compared.append(["2", "second", "city2", "20"])
    compared.append(compared[1][:])
    old, new = _pair(tmp_path, reference, compared)

    result = _stream(old, new, disk=disk)

    (modified,) = result.examples.modified
    assert modified.changes[0].after == "first"
    keys = result.compared_keys
    assert keys is not None
    (conflict,) = keys.conflict_examples
    assert (conflict.key, conflict.first_record, conflict.record) == ("2", 2, 6)
    (difference,) = conflict.differences
    assert (difference.column, difference.first, difference.repeated) == (
        "name",
        "first",
        "second",
    )
    (copy,) = keys.copy_examples
    assert (copy.first_record, copy.record, copy.differences) == (2, 7, ())


def test_command_warns_about_a_repeated_key_and_succeeds(tmp_path: Path) -> None:
    old, new = _repeated_scenario(tmp_path)

    result = CliRunner().invoke(app, ["compare", str(old), str(new), "--key", "id"])

    assert result.exit_code == 0, result.output
    assert "Warning: key column 'id' repeats values." in result.stderr
    assert "5 in old.csv (exact copies 3, conflicts 2)" in result.stderr
    assert "their key came earlier" in result.stdout
    text = (tmp_path / "new.compare.json").read_text(encoding="utf-8")
    jsonschema.validate(json.loads(text), compare_schema())
    codes = [notice["code"] for notice in json.loads(text)["compared"][0]["notices"]]
    assert codes == [
        "reference_keys_repeated",
        "compared_keys_repeated",
        "reference_keys_empty",
        "rows_added",
    ]
    page = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    assert "Rows left out because their key came earlier" in page


def test_command_without_a_repeated_key_gives_no_warning(tmp_path: Path) -> None:
    old, new = _keyed_scenario(tmp_path)

    result = CliRunner().invoke(app, ["compare", str(old), str(new), "--key", "id"])

    assert "Warning" not in result.stderr


def test_auto_matches_by_key_as_a_stream_beyond_the_memory_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _keyed_scenario(tmp_path)
    monkeypatch.setattr(budget, "MEMORY_FACTOR", 1_000_000)

    result = compare_csv(old, new, key="id", memory_budget_mb=1)

    assert result.reading.method == "stream"
    assert result.reading.key_index == "disk"
    assert result.deleted_rows == 4


def test_the_temporary_database_exists_during_the_run_and_is_deleted_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _keyed_scenario(tmp_path)
    temp = tmp_path / "temp"
    temp.mkdir()
    seen: list[list[str]] = []
    monkeypatch.setattr(keystream, "PROGRESS_ROWS", 100)

    _stream(
        old,
        new,
        disk=True,
        temp_dir=temp,
        on_progress=lambda _: seen.append([p.name for p in temp.iterdir()]),
    )

    assert seen
    assert all(len(names) == 1 for names in seen)
    assert seen[0][0].startswith("tabalyst-compare-")
    assert list(temp.iterdir()) == []


def test_the_temporary_database_is_deleted_when_the_comparison_fails(
    tmp_path: Path,
) -> None:
    old, new = _pair(tmp_path, _rows(10), _rows(10))
    with new.open("a", encoding="utf-8") as handle:
        handle.write("11,short\n")
    temp = tmp_path / "temp"
    temp.mkdir()

    with pytest.raises(CsvRecordError):
        _stream(old, new, disk=True, temp_dir=temp)

    assert list(temp.iterdir()) == []


def test_index_moves_to_disk_when_its_accounted_bytes_pass_the_budget(
    tmp_path: Path,
) -> None:
    rows = [tuple(row) for row in _rows(50)]
    budget_bytes = 20 * (row_bytes(rows[0]) + 200)
    index = KeyIndex(budget_bytes, tmp_path)
    try:
        storages = []
        for at, row in enumerate(rows[:40]):
            assert index.add(row[0], at, row) is None
            storages.append(index.storage)
        assert storages[0] == "memory"
        assert storages[-1] == "disk"
        assert index.add(rows[3][0], 99, rows[3]) == Repeated(3, rows[3], 1, 1, 0)
        assert index.add(rows[3][0], 100, rows[5]) == Repeated(3, rows[3], 2, 2, 0)

        index.next_file()
        changed = ("5", "changed", "", "")
        assert index.claim("5", 0, changed) == Paired(4, rows[4])
        assert index.claim("5", 1, rows[4]) == Repeated(0, changed, 1, 0, 0)
        assert index.claim("5", 2, rows[4]) == Repeated(0, changed, 2, 0, 0)
        added = ("zz", "", "", "")
        assert index.claim("zz", 3, added) is None
        assert index.claim("zz", 4, added) == Repeated(3, added, 1, 0, 0)
        unclaimed = list(index.unclaimed())
        assert [record for record, _, _ in unclaimed] == [
            n for n in range(40) if n != 4
        ]
        assert unclaimed[0][1] == rows[0]

        # The next file finds the reference as it was, not what the first one left.
        index.next_file()
        assert index.claim("zz", 0, added) is None
        assert index.claim("5", 1, rows[4]) == Paired(4, rows[4])
        assert index.claim("5", 2, changed) == Repeated(1, rows[4], 1, 0, 0)
        assert len(list(index.unclaimed())) == 39
    finally:
        index.close()
    assert list(tmp_path.iterdir()) == []


def test_document_and_page_say_the_key_index_went_to_disk(tmp_path: Path) -> None:
    old, new = _keyed_scenario(tmp_path)

    document = build_document(_stream(old, new, disk=True))
    page = render_compare_page(document)

    assert document.compared[0].reading.method == "stream"
    assert document.compared[0].reading.key_index == "disk"
    assert document.compared[0].reading.window is None
    assert "in a temporary database on disk" in page
    jsonschema.validate(json.loads(document_text(document)), compare_schema())

    in_memory = build_document(compare_csv(old, new, key="id", method="memory"))
    assert in_memory.compared[0].reading.key_index is None


def test_command_matches_by_key_as_a_stream(tmp_path: Path) -> None:
    old, new = _keyed_scenario(tmp_path)

    result = CliRunner().invoke(
        app,
        ["compare", str(old), str(new), "--key", "id", "--method", "stream"],
    )

    assert result.exit_code == 0, result.output
    assert "Method       stream, reference indexed by key in memory" in result.stdout
    document = json.loads((tmp_path / "new.compare.json").read_text(encoding="utf-8"))
    assert document["compared"][0]["reading"]["key_index"] == "memory"
