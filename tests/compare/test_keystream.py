# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Compare by key under ``stream``: the index in memory, then on disk."""

import json
from pathlib import Path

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
from tabalyst.compare.keyindex import Claim, KeyIndex, row_bytes
from tabalyst.errors import InputError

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
    assert stream.changes_by_column == memory.changes_by_column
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


@pytest.mark.parametrize("disk", [False, True])
@pytest.mark.parametrize("repeated_in", ["reference", "compared"])
def test_stream_by_key_refuses_a_repeated_key_like_memory(
    tmp_path: Path, disk: bool, repeated_in: str
) -> None:
    reference, compared = _rows(10), _rows(10)
    target = reference if repeated_in == "reference" else compared
    target[6][0] = target[2][0]
    old, new = _pair(tmp_path, reference, compared)

    with pytest.raises(InputError) as memory:
        compare_csv(old, new, key="id", method="memory")
    with pytest.raises(InputError) as stream:
        _stream(old, new, disk=disk)

    assert str(stream.value) == str(memory.value)
    assert "data record 7" in str(stream.value)


def test_stream_by_key_refuses_an_added_key_repeated(tmp_path: Path) -> None:
    compared = _rows(5) + [["x", "a", "b", "c"], ["x", "d", "e", "f"]]
    old, new = _pair(tmp_path, _rows(5), compared)

    with pytest.raises(InputError, match="repeats a value in new.csv"):
        _stream(old, new, disk=True)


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
    reference, compared = _rows(10), _rows(10)
    compared[8][0] = compared[1][0]
    old, new = _pair(tmp_path, reference, compared)
    temp = tmp_path / "temp"
    temp.mkdir()

    with pytest.raises(InputError, match="repeats a value"):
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
            assert index.add(row[0], at, row)
            storages.append(index.storage)
        assert storages[0] == "memory"
        assert storages[-1] == "disk"
        assert not index.add(rows[3][0], 99, rows[3])

        assert index.claim("5", 0) == (4, rows[4])
        assert index.claim("5", 1) is Claim.REPEATED
        assert index.claim("zz", 2) is Claim.ADDED
        assert index.claim("zz", 3) is Claim.REPEATED
        unclaimed = list(index.unclaimed())
        assert [record for record, _ in unclaimed] == [n for n in range(40) if n != 4]
        assert unclaimed[0][1] == rows[0]
    finally:
        index.close()
    assert list(tmp_path.iterdir()) == []


def test_document_and_page_say_the_key_index_went_to_disk(tmp_path: Path) -> None:
    old, new = _keyed_scenario(tmp_path)

    document = build_document(_stream(old, new, disk=True))
    page = render_compare_page(document)

    assert document.settings.method == "stream"
    assert document.settings.key_index == "disk"
    assert document.settings.window is None
    assert "in a temporary database on disk" in page
    jsonschema.validate(json.loads(document_text(document)), compare_schema())

    in_memory = build_document(compare_csv(old, new, key="id", method="memory"))
    assert in_memory.settings.key_index is None


def test_command_matches_by_key_as_a_stream(tmp_path: Path) -> None:
    old, new = _keyed_scenario(tmp_path)

    result = CliRunner().invoke(
        app,
        ["compare", str(old), str(new), "--key", "id", "--method", "stream"],
    )

    assert result.exit_code == 0, result.output
    assert "Method       stream, reference indexed by key in memory" in result.stdout
    document = json.loads((tmp_path / "new.compare.json").read_text(encoding="utf-8"))
    assert document["settings"]["key_index"] == "memory"
