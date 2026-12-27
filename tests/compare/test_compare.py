# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Compare: rows deleted, modified and added between two CSV files."""

import json
import re
from pathlib import Path

import jsonschema
import pytest
from typer.testing import CliRunner

import tabalyst
from tabalyst.cli import app
from tabalyst.compare import (
    StructureMismatchError,
    budget,
    build_document,
    compare_csv,
    compare_schema,
    compare_schema_text,
    document_text,
    load_document,
    render_compare_page,
    render_text,
)
from tabalyst.compare.document import SCHEMA_FILE
from tabalyst.compare.engine import CompareResult, ConfirmationRequired
from tabalyst.errors import InputError

HEADER = ["id", "name", "city", "amount"]


def _rows(count: int) -> list[list[str]]:
    return [
        [str(n), f"name{n}", f"city{n % 7}", str(n * 10)] for n in range(1, count + 1)
    ]


def _write(path: Path, rows: list[list[str]], header: list[str] = HEADER) -> Path:
    lines = [",".join(header)] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _pair(
    tmp_path: Path, old: list[list[str]], new: list[list[str]]
) -> tuple[Path, Path]:
    return _write(tmp_path / "old.csv", old), _write(tmp_path / "new.csv", new)


def test_identical_files_have_no_difference(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(20), _rows(20))

    result = compare_csv(old, new)

    assert result.unchanged_rows == 20
    assert (result.deleted_rows, result.modified_rows, result.added_rows) == (0, 0, 0)
    assert result.changed_values == 0
    assert result.compared_values == 80


def test_counts_deleted_rows_and_modified_values_by_order(tmp_path: Path) -> None:
    reference = _rows(100)
    compared = [row[:] for n, row in enumerate(reference) if n not in {4, 50, 51, 99}]
    compared[10][1] = "changed"
    compared[10][3] = "999"
    compared[60][2] = "elsewhere"
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new)

    assert result.deleted_rows == 4
    assert result.modified_rows == 2
    assert result.unchanged_rows == 94
    assert result.added_rows == 0
    assert result.changed_values == 3
    assert result.changes_by_column == {"id": 0, "name": 1, "city": 1, "amount": 1}


def test_a_modified_row_next_to_a_deleted_row_is_matched_to_its_original(
    tmp_path: Path,
) -> None:
    reference = _rows(10)
    compared = [row[:] for n, row in enumerate(reference) if n != 3]
    compared[3][3] = "0"  # the row after the deleted one, originally id 5
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new)

    assert (result.deleted_rows, result.modified_rows, result.changed_values) == (
        1,
        1,
        1,
    )


def test_a_row_mostly_rewritten_is_counted_as_added(tmp_path: Path) -> None:
    reference = _rows(5)
    compared = [row[:] for row in reference]
    compared[2] = ["x", "y", "z", "w"]
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new)

    assert (result.deleted_rows, result.added_rows, result.modified_rows) == (1, 1, 0)


def test_large_gap_of_modified_rows_uses_the_greedy_alignment(tmp_path: Path) -> None:
    reference = _rows(1200)
    compared = [row[:] for n, row in enumerate(reference) if n % 100 != 7]
    for row in compared:
        row[3] = "changed"
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new)

    assert result.deleted_rows == 12
    assert result.modified_rows == 1188
    assert result.changed_values == 1188
    assert result.added_rows == 0


def test_matches_rows_by_key_whatever_their_order(tmp_path: Path) -> None:
    reference = _rows(10)
    compared = [row[:] for row in reversed(reference) if row[0] not in {"2", "7"}]
    compared[0][1] = "renamed"
    compared.append(["42", "new", "city", "1"])
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new, key="id")

    assert result.matching == "key"
    assert (result.deleted_rows, result.added_rows) == (2, 1)
    assert (result.modified_rows, result.changed_values) == (1, 1)


def test_unknown_key_column_is_refused(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(3))

    with pytest.raises(InputError, match="not in the header"):
        compare_csv(old, new, key="missing")


@pytest.mark.parametrize(
    ("header", "detail"),
    [
        (["id", "name", "city"], "missing from the compared file: amount"),
        (["id", "name", "city", "amount", "extra"], "not in the reference file: extra"),
        (["id", "city", "name", "amount"], "another order"),
    ],
)
def test_different_structure_is_an_error(
    tmp_path: Path, header: list[str], detail: str
) -> None:
    old = _write(tmp_path / "old.csv", [])
    new = _write(tmp_path / "new.csv", [], header)

    with pytest.raises(StructureMismatchError, match=detail):
        compare_csv(old, new)


def test_text_report_shows_the_counts(tmp_path: Path) -> None:
    reference = _rows(10)
    compared = [row[:] for row in reference[1:]]
    compared[0][2] = "moved"
    old, new = _pair(tmp_path, reference, compared)

    text = render_text([compare_csv(old, new)], ["new.csv"])

    assert text.startswith("Tabalyst Compare\n")
    assert "Deleted rows" in text and "(10.00% of 10)" in text
    assert re.search(r"Modified +1  \(11\.11% of 9\)", text)
    assert re.search(r"Different values +1  \(2\.78% of 36\)", text)
    assert "city" in text.split("Different values by column")[1]


def test_examples_name_the_records_and_the_values_that_differ(tmp_path: Path) -> None:
    reference = _rows(10)
    compared = [row[:] for n, row in enumerate(reference) if n != 3]
    compared[5][2] = "moved"  # originally the 7th data row
    compared.append(["x", "y", "z", "w"])
    old, new = _pair(tmp_path, reference, compared)

    examples = compare_csv(old, new).examples

    assert [(row.record, row.values[0]) for row in examples.deleted] == [(4, "4")]
    assert [(row.record, row.values[0]) for row in examples.added] == [(10, "x")]
    (modified,) = examples.modified
    assert (modified.reference_record, modified.compared_record) == (7, 6)
    assert modified.key is None
    assert [(c.column, c.before, c.after) for c in modified.changes] == [
        ("city", "city0", "moved")
    ]


def test_examples_carry_the_key_value_when_rows_are_matched_by_key(
    tmp_path: Path,
) -> None:
    reference = _rows(5)
    compared = [row[:] for row in reversed(reference)]
    compared[0][3] = "0"
    old, new = _pair(tmp_path, reference, compared)

    (modified,) = compare_csv(old, new, key="id").examples.modified

    assert (modified.key, modified.reference_record, modified.compared_record) == (
        "5",
        5,
        1,
    )


def test_examples_are_bounded_while_the_counts_stay_exact(tmp_path: Path) -> None:
    reference = _rows(30)
    compared = [row[:] for n, row in enumerate(reference) if n % 3]
    old, new = _pair(tmp_path, reference, compared)

    result = compare_csv(old, new, max_examples=4)
    document = build_document(result)

    assert result.deleted_rows == 10
    assert document.compared[0].examples.deleted.total == 10
    assert [row.record for row in document.compared[0].examples.deleted.rows] == [
        1,
        4,
        7,
        10,
    ]


def test_a_large_gap_is_reported_as_an_approximate_alignment(tmp_path: Path) -> None:
    reference = _rows(1200)
    compared = [row[:] for row in reference]
    for row in compared:
        row[3] = "changed"
    old, new = _pair(tmp_path, reference, compared)

    assert compare_csv(old, new).alignment == "approximate"
    assert compare_csv(old, new, key="id").alignment == "exact"


def test_document_describes_the_files_and_the_counts(tmp_path: Path) -> None:
    reference = _rows(10)
    compared = [row[:] for row in reference[1:]]
    compared[0][2] = "moved"
    old, new = _pair(tmp_path, reference, compared)

    document = build_document(compare_csv(old, new))
    data = json.loads(document_text(document))

    assert data["format"] == "tabalyst.compare"
    assert data["reference"]["name"] == "old.csv"
    assert data["reference"]["size_bytes"] == old.stat().st_size
    assert len(data["compared"][0]["file"]["sha256"]) == 64
    assert data["settings"]["matching"] == "order"
    (compared_file,) = data["compared"]
    assert compared_file["rows"] == {
        "reference": 10,
        "compared": 9,
        "deleted": 1,
        "matched": 9,
        "unchanged": 8,
        "modified": 1,
        "added": 0,
        "reference_repeated": 0,
        "compared_repeated": 0,
        "deleted_share": 0.1,
        "unchanged_share": 8 / 9,
        "unchanged_tolerated": 0,
        "unchanged_tolerated_share": 0.0,
        "modified_share": 1 / 9,
        "added_share": 0.0,
    }
    assert compared_file["values"] == {
        "reference": 40,
        "compared": 36,
        "different": 1,
        "different_share": 1 / 36,
        "tolerated": 0,
        "tolerated_share": 0.0,
    }
    assert [
        (column["column"], column["different"], column["main_nature"])
        for column in compared_file["columns"]
    ] == [
        ("id", 0, None),
        ("name", 0, None),
        ("city", 1, "other_text"),
        ("amount", 0, None),
    ]
    assert data["reference"]["keys"] is None
    assert load_document(document_text(document)) == document


def test_the_committed_schema_is_the_generated_one() -> None:
    committed = Path(tabalyst.__file__).parent / "schemas" / SCHEMA_FILE
    assert committed.read_text(encoding="utf-8") == compare_schema_text()


def test_a_document_is_valid_against_the_schema(tmp_path: Path) -> None:
    reference = _rows(10)
    compared = [row[:] for row in reference[2:]]
    compared[0][1] = "changed"
    old, new = _pair(tmp_path, reference, compared)
    schema = compare_schema()

    jsonschema.Draft202012Validator.check_schema(schema)
    data = json.loads(document_text(build_document(compare_csv(old, new))))
    jsonschema.validate(data, schema)


def test_page_shows_the_counts_and_escapes_the_values(tmp_path: Path) -> None:
    reference = _rows(6)
    compared = [row[:] for row in reference[1:]]
    compared[0][1] = "<b>bold</b>"
    old, new = _pair(tmp_path, reference, compared)

    page = render_compare_page(build_document(compare_csv(old, new)))

    assert page.startswith("<!doctype html>")
    assert '<meta name="generator" content="Tabalyst Compare ' in page
    assert "&lt;b&gt;bold&lt;/b&gt;" in page and "<b>bold</b>" not in page
    assert "Deleted rows" in page and "name2" in page
    assert "<script src" not in page


def test_command_writes_the_document_and_the_page_beside_the_compared_file(
    tmp_path: Path,
) -> None:
    old, new = _pair(tmp_path, _rows(5), _rows(4))

    result = CliRunner().invoke(app, ["compare", str(old), str(new)])

    assert result.exit_code == 0, result.output
    document = json.loads((tmp_path / "new.compare.json").read_text(encoding="utf-8"))
    assert document["compared"][0]["rows"]["deleted"] == 1
    page = (tmp_path / "new.compare.html").read_text(encoding="utf-8")
    assert "Tabalyst Compare" in page
    assert "Deleted rows" in result.stdout
    assert not (tmp_path / "new.compare.txt").exists()


def test_command_with_no_html_writes_the_document_only(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(3))
    output = tmp_path / "out" / "diff.json"

    result = CliRunner().invoke(
        app, ["compare", str(old), str(new), "-o", str(output), "--no-html"]
    )

    assert result.exit_code == 0, result.output
    assert output.exists()
    assert not (tmp_path / "out" / "diff.html").exists()


def test_command_replaces_its_own_earlier_outputs(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(3))

    first = CliRunner().invoke(app, ["compare", str(old), str(new)])
    second = CliRunner().invoke(app, ["compare", str(old), str(new)])

    assert (first.exit_code, second.exit_code) == (0, 0)


def test_command_exits_4_on_a_different_structure(tmp_path: Path) -> None:
    old = _write(tmp_path / "old.csv", _rows(2))
    new = _write(tmp_path / "new.csv", [r[:3] for r in _rows(2)], HEADER[:3])

    result = CliRunner().invoke(app, ["compare", str(old), str(new)])

    assert result.exit_code == 4
    assert "same structure" in result.stderr
    assert not (tmp_path / "new.compare.json").exists()
    assert not (tmp_path / "new.compare.html").exists()


@pytest.mark.parametrize("name", ["new.compare.json", "new.compare.html"])
def test_command_does_not_replace_a_foreign_file_without_force(
    tmp_path: Path, name: str
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(3))
    foreign = tmp_path / name
    foreign.write_text("my notes\n", encoding="utf-8")

    refused = CliRunner().invoke(app, ["compare", str(old), str(new)])
    kept = foreign.read_text(encoding="utf-8")
    forced = CliRunner().invoke(app, ["compare", str(old), str(new), "--force"])

    assert refused.exit_code == 4
    assert kept == "my notes\n"
    assert forced.exit_code == 0
    assert foreign.read_text(encoding="utf-8") != "my notes\n"


def _assert_inputs_are_kept(old: Path, new: Path, *options: str) -> None:
    """The command is refused, names no other cause and changes no file."""
    before = old.read_bytes(), new.read_bytes()
    folder = sorted(old.parent.iterdir())

    result = CliRunner().invoke(app, ["compare", str(old), str(new), *options])

    assert result.exit_code == 4, result.output
    assert "one of the files to compare" in result.stderr
    assert (old.read_bytes(), new.read_bytes()) == before
    assert sorted(old.parent.iterdir()) == folder


@pytest.mark.parametrize("name", ["old.csv", "new.csv"])
@pytest.mark.parametrize("force", [[], ["--force"]])
def test_command_never_writes_the_document_over_a_compared_file(
    tmp_path: Path, name: str, force: list[str]
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(2))

    _assert_inputs_are_kept(old, new, "-o", str(tmp_path / name), *force)


def test_command_never_writes_the_page_over_a_compared_file(tmp_path: Path) -> None:
    old = _write(tmp_path / "old.html", _rows(3))
    new = _write(tmp_path / "new.csv", _rows(2))
    output = tmp_path / "old.json"

    _assert_inputs_are_kept(old, new, "-o", str(output), "--force")

    without_page = CliRunner().invoke(
        app, ["compare", str(old), str(new), "-o", str(output), "--no-html"]
    )
    assert without_page.exit_code == 0, without_page.output


@pytest.mark.parametrize("name", ["new.compare.json", "new.compare.html"])
def test_command_never_writes_a_default_output_over_the_reference(
    tmp_path: Path, name: str
) -> None:
    old = _write(tmp_path / name, _rows(3))
    new = _write(tmp_path / "new.csv", _rows(2))

    _assert_inputs_are_kept(old, new, "--force")


def test_command_recognizes_a_compared_file_by_a_relative_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(2))
    (tmp_path / "sub").mkdir()
    monkeypatch.chdir(tmp_path / "sub")

    _assert_inputs_are_kept(old, new, "-o", "../old.csv", "--force")


def test_command_recognizes_a_compared_file_written_in_another_case(
    tmp_path: Path,
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(2))
    other_case = tmp_path / "OLD.CSV"
    if not other_case.exists():
        pytest.skip("the file system tells upper and lower case apart")

    _assert_inputs_are_kept(old, new, "-o", str(other_case), "--force")


@pytest.mark.parametrize("linked", ["input", "output"])
def test_command_recognizes_a_compared_file_through_a_symbolic_link(
    tmp_path: Path, linked: str
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(2))
    link = tmp_path / "link.csv"
    try:
        link.symlink_to(old)
    except OSError:
        pytest.skip("symbolic links are not available")
    source, output = (link, old) if linked == "input" else (old, link)

    _assert_inputs_are_kept(source, new, "-o", str(output), "--force")

    assert link.is_symlink()


def test_command_recognizes_a_compared_file_through_a_hard_link(
    tmp_path: Path,
) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(2))
    link = tmp_path / "link.csv"
    try:
        link.hardlink_to(old)
    except OSError:
        pytest.skip("hard links are not available")

    _assert_inputs_are_kept(old, new, "-o", str(link), "--force")


# ------------------------------------------------------------------ methods


def _scenario(tmp_path: Path) -> tuple[Path, Path]:
    """Deletions, a block of deletions, modifications and one row rewritten."""
    reference = _rows(300)
    compared = [
        row[:]
        for n, row in enumerate(reference)
        if n not in {0, 4, 50, 299} and not 120 <= n < 140
    ]
    compared[3][1] = "changed"
    compared[10][3] = "999"
    compared[60][2] = "elsewhere"
    compared[61][2] = "elsewhere"
    compared[200] = ["x", "y", "z", "w"]
    return _pair(tmp_path, reference, compared)


def _counts(result: CompareResult) -> tuple[int, ...]:
    return (
        result.deleted_rows,
        result.modified_rows,
        result.unchanged_rows,
        result.added_rows,
        result.changed_values,
    )


def test_stream_and_memory_agree_when_the_order_is_kept(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    memory = compare_csv(old, new, method="memory")
    stream = compare_csv(old, new, method="stream")

    assert stream.reading.method == "stream"
    assert _counts(stream) == _counts(memory)
    assert stream.column_differences == memory.column_differences
    assert stream.examples == memory.examples
    assert (stream.reference, stream.compared) == (memory.reference, memory.compared)


def test_auto_reads_as_a_stream_beyond_the_memory_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _scenario(tmp_path)

    within = compare_csv(old, new)
    monkeypatch.setattr(budget, "MEMORY_FACTOR", 1_000_000)
    beyond = compare_csv(old, new, memory_budget_mb=1)

    assert within.reading.method == "memory"
    assert within.reading.window is None
    assert beyond.reading.method == "stream"
    assert beyond.reading.memory_estimate_bytes > beyond.reading.memory_budget_bytes
    assert beyond.reading.window == budget.MIN_WINDOW


def test_window_grows_with_the_budget_and_never_falls_below_its_floor() -> None:
    usable = budget.rows_budget(1024 * budget.MIB)
    assert usable < 1024 * budget.MIB - budget.BASE_BYTES
    assert budget.window_for(1024 * budget.MIB, 1000) == usable // 1000
    assert budget.window_for(1, 1000) == budget.MIN_WINDOW


def test_row_cost_counts_the_tuple_and_its_strings() -> None:
    short = budget.row_cost([("a1", "b2")] * 3)
    long = budget.row_cost([("a1" * 50, "b2" * 50)] * 3)

    assert short > budget.ROW_INDEX_BYTES
    assert long - short == 2 * 98


def test_a_block_of_deletions_longer_than_the_window_is_flagged(
    tmp_path: Path,
) -> None:
    reference = _rows(200)
    compared = [row[:] for n, row in enumerate(reference) if not 50 <= n < 80]
    old, new = _pair(tmp_path, reference, compared)

    wide = compare_csv(old, new, method="stream", window=40)
    narrow = compare_csv(old, new, method="stream", window=10)

    assert (wide.deleted_rows, wide.added_rows, wide.alignment) == (30, 0, "exact")
    assert narrow.added_rows > 0
    assert narrow.alignment == "approximate"


def test_window_is_refused_when_matching_by_key(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(5), _rows(5))

    with pytest.raises(InputError, match="matching by order only"):
        compare_csv(old, new, key="id", method="stream", window=10)


def test_memory_beyond_the_budget_needs_a_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _pair(tmp_path, _rows(5), _rows(4))
    monkeypatch.setattr(budget, "MEMORY_FACTOR", 1_000_000)

    with pytest.raises(ConfirmationRequired, match="Nothing was started"):
        compare_csv(old, new, method="memory", memory_budget_mb=1)
    result = compare_csv(old, new, method="memory", memory_budget_mb=1, confirmed=True)

    assert result.reading.method == "memory"
    assert result.deleted_rows == 1


def test_document_and_page_name_the_stream_method(tmp_path: Path) -> None:
    old, new = _scenario(tmp_path)

    document = build_document(compare_csv(old, new, method="stream", window=500))
    page = render_compare_page(document)

    assert document.compared[0].reading.method == "stream"
    assert document.compared[0].reading.window == 500
    assert document.settings.memory_budget_mb == budget.DEFAULT_MEMORY_BUDGET_MB
    assert "read row by row" in page
    jsonschema.validate(json.loads(document_text(document)), compare_schema())


def test_command_stops_with_code_3_when_memory_is_forced_beyond_the_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, new = _pair(tmp_path, _rows(5), _rows(4))
    monkeypatch.setattr(budget, "MEMORY_FACTOR", 1_000_000)
    arguments = ["compare", str(old), str(new), "--method", "memory"]
    arguments += ["--memory-budget-mb", "1"]

    refused = CliRunner().invoke(app, arguments)
    assert refused.exit_code == 3
    assert "needs --yes" in refused.stderr
    assert not (tmp_path / "new.compare.json").exists()

    accepted = CliRunner().invoke(app, [*arguments, "--yes"])
    assert accepted.exit_code == 0, accepted.output
    assert "Method       memory" in accepted.stdout


def test_command_refuses_a_window_with_the_memory_method(tmp_path: Path) -> None:
    old, new = _pair(tmp_path, _rows(3), _rows(3))

    result = CliRunner().invoke(
        app, ["compare", str(old), str(new), "--method", "memory", "--window", "5"]
    )

    assert result.exit_code == 4
    assert "stream method only" in result.stderr
