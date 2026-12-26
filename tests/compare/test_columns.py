# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The comparison of the columns of several files (``--columns``): each file against the
previous one, from the measures of Scan alone, in its document, its page and its summary."""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import jsonschema
import pytest
from typer.testing import CliRunner, Result

import tabalyst
from tabalyst.cli import app
from tabalyst.compare import (
    ColumnsDocument,
    columns_document_text,
    columns_schema,
    columns_schema_text,
    compare_columns,
    load_columns_document,
    render_columns_page,
)
from tabalyst.compare.columns import MAX_COLUMNS_FILES
from tabalyst.compare.columns_document import SCHEMA_FILE, ColumnChange, ComparedColumn
from tabalyst.errors import InputError
from tabalyst.i18n import PSEUDO
from tabalyst.scanner.api import scan
from tabalyst.scanner.config import ScanConfig
from tabalyst.scanner.models import Complete

# The tests of the languages of the report read the pages the same way.
sys.path.insert(0, str(Path(__file__).parents[1] / "report"))
from i18n_helpers import ENGLISH_FIGURE, page_texts, profile_strings, unmarked

Rows = list[list[object]]


def _write(path: Path, header: list[str], rows: Rows) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def _one(folder: Path, *files: list[object], name: str = "x") -> ComparedColumn:
    """The column ``name`` of files that have it alone beside a number of row."""
    paths = [
        _write(
            folder / f"{at}.csv", ["n", name], [[n, v] for n, v in enumerate(values)]
        )
        for at, values in enumerate(files)
    ]
    document = compare_columns(paths)
    return next(column for column in document.columns if column.column == name)


def _last(column: ComparedColumn) -> ColumnChange:
    change = column.by_file[-1].since_previous
    assert change is not None
    return change


def _years(folder: Path) -> list[Path]:
    """Invented yearly orders: a new status, a wider range, a renamed column, a list of
    values that becomes too long and a column that comes and goes."""
    found = []
    for at, statuses in enumerate((3, 4, 300)):
        header = ["id", "day", "status", "amount", "city" if at < 2 else "town", "flag"]
        rows: Rows = [
            [
                f"K{n:05d}",
                f"{2023 + at}-{n % 12 + 1:02d}-{n % 28 + 1:02d}",
                f"s{n % statuses}",
                "" if n % 10 < at else f"{n * (at + 1) / 4}",
                ("Laval", "Québec")[n % 2],
                ("yes", "no")[n % 2],
            ]
            for n in range(600 + 100 * at)
        ]
        if at == 1:
            header, rows = header[:-1], [row[:-1] for row in rows]
        found.append(_write(folder / f"{2023 + at}.csv", header, rows))
    return found


@pytest.fixture(scope="module")
def years(tmp_path_factory: pytest.TempPathFactory) -> ColumnsDocument:
    return compare_columns(_years(tmp_path_factory.mktemp("compare-columns")))


# The comparison -------------------------------------------------------------------


def test_every_figure_of_a_column_is_the_one_of_scan(tmp_path: Path) -> None:
    paths = _years(tmp_path)
    document = compare_columns(paths)

    for at, path in enumerate(paths):
        result = scan(path)
        assert document.files[at].rows == result.scope.records_analyzed
        for field in result.datasets[0].fields:
            column = next(c for c in document.columns if c.column == field.name)
            facts = column.by_file[at].facts
            assert facts is not None
            kind = field.classification
            assert (facts.type.family, facts.type.type) == (kind.family, kind.type)
            assert facts.missing.count == field.missing.count
            assert facts.values == field.values.count
            if facts.numeric is not None:
                assert isinstance(field.numeric, Complete)
                stats = field.numeric.value
                assert (facts.numeric.min, facts.numeric.max, facts.numeric.mean) == (
                    stats.min,
                    stats.max,
                    stats.mean,
                )
                assert facts.numeric.median == stats.median.value


def test_a_renamed_column_is_removed_then_added(years: ColumnsDocument) -> None:
    change = years.files[2].since_previous

    assert change is not None
    assert change.removed == ["city"]
    assert change.added == ["flag", "town"]
    assert years.files[0].since_previous is None
    assert years.summary.in_some_files == 3


def test_a_column_that_comes_back_is_not_compared_across_the_gap(
    years: ColumnsDocument,
) -> None:
    flag = next(column for column in years.columns if column.column == "flag")

    steps = [entry.since_previous.status for entry in flag.by_file[1:]]  # type: ignore[union-attr]
    assert steps == ["removed", "added"]
    assert flag.changes == [] and flag.steps == 2


def test_the_order_of_the_columns_changes_nothing(tmp_path: Path) -> None:
    rows: Rows = [[n, f"t{n % 3}"] for n in range(100)]
    one = _write(tmp_path / "a.csv", ["n", "kind"], rows)
    other = _write(tmp_path / "b.csv", ["kind", "n"], [row[::-1] for row in rows])

    document = compare_columns([one, other])

    assert document.summary.unchanged == 2
    assert all(column.changes == [] for column in document.columns)


def test_columns_of_the_same_name_are_told_apart_by_occurrence(tmp_path: Path) -> None:
    one = _write(tmp_path / "a.csv", ["x", "x", ""], [[1, "a", "b"], [2, "a", "b"]])
    other = _write(tmp_path / "b.csv", ["x"], [[1], [2]])

    document = compare_columns([one, other])

    assert [(c.column, c.occurrence, c.files) for c in document.columns] == [
        ("x", 1, 2),
        ("x", 2, 1),
        ("", 1, 1),
    ]
    change = document.files[1].since_previous
    assert change is not None and change.removed == ["x (2)", ""]


def test_a_new_and_a_gone_value_are_told_between_complete_lists(tmp_path: Path) -> None:
    column = _one(tmp_path, ["a", "b"] * 50, ["b", "b", "b", "c"] * 25)
    values = _last(column).values

    assert values is not None
    assert [(v.value, v.count, v.share) for v in values.new.listed] == [("c", 25, 0.25)]
    assert [(v.value, v.count, v.share) for v in values.gone.listed] == [("a", 50, 0.5)]
    assert _last(column).changes == ["values_new", "values_gone"]
    assert {row.value: [c and c.count for c in row.by_file] for row in column.values} == {
        "b": [50, 75],
        "a": [50, 0],
        "c": [0, 25],
    }


def test_the_values_of_a_free_text_are_not_compared(tmp_path: Path) -> None:
    names = [f"name {n} of a person" for n in range(40)]
    column = _one(tmp_path, list(names), [*names[1:], "someone else entirely"])

    assert column.compared_on == [] and column.values == []
    assert _last(column).values is None


def test_a_value_is_never_gone_from_a_list_that_is_not_complete(tmp_path: Path) -> None:
    short = [f"v{n % 3}" for n in range(1000)]
    long = [f"w{n % 200}" for n in range(1000)]
    column = _one(tmp_path, short, long, short)
    to_long = column.by_file[1].since_previous
    back = column.by_file[2].since_previous

    assert to_long is not None and to_long.values is not None
    assert back is not None and back.values is not None
    # The first list is complete, so what is not in it is new; there are more.
    assert (to_long.values.new.status, to_long.values.new.count) == ("partial", 100)
    assert (to_long.values.gone.status, to_long.values.gone.count) == (
        "not_verifiable",
        None,
    )
    assert back.values.new.status == "not_verifiable"
    assert back.values.gone.status == "partial"
    assert to_long.not_verifiable and back.not_verifiable
    row = next(row for row in column.values if row.value == "v0")
    assert [cell and cell.count for cell in row.by_file] == [334, None, 334]


def test_masked_values_prove_nothing(tmp_path: Path) -> None:
    config = ScanConfig.model_validate({"exposure": {"sensitive_values": "mask"}})
    mails = [f"user{n % 3}@example.com" for n in range(600)]
    paths = [
        _write(tmp_path / f"{at}.csv", ["m"], [[value] for value in values])
        for at, values in enumerate((mails, ["a", "b", "c"] * 200))
    ]

    document = compare_columns(paths, config=config)

    facts = document.columns[0].by_file[0].facts
    assert facts is not None and facts.list_status == "masked"
    values = _last(document.columns[0]).values
    assert values is not None
    assert {values.new.status, values.gone.status} == {"not_verifiable"}
    assert "user1@" not in columns_document_text(document)


def test_the_range_of_numbers_changes_but_not_the_mean_alone(tmp_path: Path) -> None:
    base: list[object] = [n / 10 for n in range(1, 500)]
    same_limits: list[object] = [0.1, *[40.5 + n / 1000 for n in range(400)], 49.9]
    wider: list[object] = [*base, 60.3]
    column = _one(tmp_path, base, same_limits, wider)
    first = column.by_file[1].since_previous

    assert first is not None and first.numeric is not None
    assert "numeric_range" not in first.changes and first.numeric.mean > 0
    assert "numeric_range" in _last(column).changes
    numeric = _last(column).numeric
    # On the decimal digits: a float gives 10.399999999999999.
    assert numeric is not None and (numeric.min, numeric.max) == (0, 10.4)


def test_instants_are_compared_in_time_and_not_as_text(tmp_path: Path) -> None:
    before = [f"2024-01-{n % 28 + 1:02d}T10:00:00+02:00" for n in range(60)]
    after = [f"2024-01-{n % 28 + 1:02d}T09:00:00+01:00" for n in range(60)]
    column = _one(tmp_path, list(before), list(after))

    dates = _last(column).dates
    assert [(d.kind, d.min, d.max) for d in dates] == [
        ("datetime_aware", "same", "same")
    ]
    assert "date_range" not in _last(column).changes


def test_the_same_share_of_missing_values_is_not_a_change(tmp_path: Path) -> None:
    third = ["", "a", "b"]
    column = _one(tmp_path, third * 30, third * 77, ["", "", "b"] * 30)
    first = column.by_file[1].since_previous

    assert first is not None and "missing" not in first.changes
    assert "missing" in _last(column).changes
    assert _last(column).missing_share == pytest.approx(1 / 3)


def test_a_file_without_a_row_is_compared(tmp_path: Path) -> None:
    column = _one(tmp_path, ["a", "b"] * 20, [])
    change = _last(column)

    assert "type" in change.changes and "values_gone" in change.changes
    assert "missing" not in change.changes and change.missing_share is None


def test_the_files_that_cannot_be_compared_are_refused(tmp_path: Path) -> None:
    path = _write(tmp_path / "a.csv", ["x"], [[1]])
    broken = tmp_path / "broken.csv"
    broken.write_text("x,y\n1\n", encoding="utf-8")

    with pytest.raises(InputError, match="At least two files"):
        compare_columns([path])
    with pytest.raises(InputError, match="given twice"):
        compare_columns([path, tmp_path / "." / "a.csv"])
    with pytest.raises(InputError, match="At most 20 files"):
        compare_columns([path] * (MAX_COLUMNS_FILES + 1))
    with pytest.raises(InputError, match=r"broken\.csv.*expected 2 fields"):
        compare_columns([path, broken])


# The document and the page --------------------------------------------------------


def test_the_committed_schema_of_the_columns_is_the_generated_one() -> None:
    committed = Path(tabalyst.__file__).parent / "schemas" / SCHEMA_FILE
    assert committed.read_text(encoding="utf-8") == columns_schema_text()


def test_the_document_follows_its_schema_and_reads_back(years: ColumnsDocument) -> None:
    text = columns_document_text(years)

    jsonschema.Draft202012Validator(columns_schema()).validate(json.loads(text))
    assert load_columns_document(text) == years


def test_the_counts_of_a_file_add_up(years: ColumnsDocument) -> None:
    for before, after in zip(years.files, years.files[1:], strict=False):
        change = after.since_previous
        assert change is not None
        common = change.changed + change.unchanged
        assert common + len(change.added) == after.columns
        assert common + len(change.removed) == before.columns
        assert change.rows_difference == after.rows - before.rows


def test_no_page_of_columns_keeps_a_text_that_cannot_be_translated(
    years: ColumnsDocument,
) -> None:
    html = render_columns_page(years, language=PSEUDO)

    assert unmarked(html, profile_strings(years)) == []  # type: ignore[arg-type]


def test_the_french_page_has_french_words_and_figures(years: ColumnsDocument) -> None:
    html = render_columns_page(years, language="fr")
    known = profile_strings(years)  # type: ignore[arg-type]
    texts = [text for text in page_texts(html) if text not in known]

    for text in ("Valeurs nouvelles", "Colonne absente", "Non vérifiable", "Retirée"):
        assert text in html
    english = re.compile(r"\b(?:the|rows?|values?|missing|added|removed|changed)\b")
    assert [text for text in texts if english.search(text)] == []
    assert [t for t in texts if ENGLISH_FIGURE.search(t) and "0.2.0" not in t] == []


def test_the_page_escapes_the_data_and_loads_nothing(tmp_path: Path) -> None:
    rows: Rows = [["<img src=x>"], ["<b>b</b>"]] * 20
    paths = [
        _write(tmp_path / f"{name}.csv", ["<script>x"], rows) for name in ("a", "b")
    ]
    html = render_columns_page(compare_columns(paths, labels=["<i>one", "two"]))

    assert "<img src=x>" not in html and "<b>b</b>" not in html
    assert "<script>x" not in html and "<i>one" not in html
    assert not re.search(r'<(?:script|link|img)[^>]+(?:src|href)="http', html)


# The command ----------------------------------------------------------------------


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def test_the_command_writes_beside_the_first_file(tmp_path: Path) -> None:
    paths = _years(tmp_path)
    labels = [word for name in ("A", "B", "C") for word in ("--label", name)]

    result = _run(*paths, "--columns", *labels)

    assert result.exit_code == 0, result.output
    assert "4 changed" not in result.output and "not in every file" in result.output
    document = load_columns_document(
        (tmp_path / "2023.columns.json").read_text(encoding="utf-8")
    )
    assert [file.label for file in document.files] == ["A", "B", "C"]
    assert (tmp_path / "2023.columns.html").is_file()
    # Its own results are replaced without --force, in either language.
    again = _run(*paths, "--columns", "--language", "fr")
    assert again.exit_code == 0, again.output


@pytest.mark.parametrize(
    "option",
    [
        ("--key", "id"),
        ("--start", "2024.csv"),
        ("--max-examples", "100"),
        ("--method", "auto"),
        ("--memory-budget-mb", "1024"),
        ("--window", "5"),
        ("--yes",),
        ("--details",),
    ],
)
def test_an_option_about_rows_is_refused_even_at_its_default(
    tmp_path: Path, option: tuple[str, ...]
) -> None:
    result = _run(*_years(tmp_path), "--columns", *option)

    assert result.exit_code == 2
    assert f"remove {option[0]}." in result.output
    assert not list(tmp_path.glob("*.columns.*"))


def test_a_label_is_needed_for_the_first_file_too(tmp_path: Path) -> None:
    result = _run(*_years(tmp_path), "--columns", "--label", "A", "--label", "B")

    assert result.exit_code == 2
    assert "the first one included" in result.output


def test_a_compared_file_is_never_replaced(tmp_path: Path) -> None:
    paths = _years(tmp_path)
    before = paths[1].read_bytes()

    result = _run(*paths, "--columns", "-o", paths[1], "--force")

    assert result.exit_code == 4
    assert paths[1].read_bytes() == before


def test_without_the_option_a_different_structure_is_still_refused(
    tmp_path: Path,
) -> None:
    paths = _years(tmp_path)

    result = _run(paths[0], paths[1])

    assert result.exit_code == 4
    assert "do not have the same structure" in result.output


def test_the_counted_texts_agree_with_a_count_of_one(tmp_path: Path) -> None:
    paths = [
        _write(tmp_path / "a.csv", ["id", "old"], [[1, "x"], [2, "x"]]),
        _write(tmp_path / "b.csv", ["id"], [[1], [3]]),
    ]
    document = compare_columns(paths)
    assert document.summary.in_some_files == 1
    english = render_columns_page(document)
    assert "Not in every file: 1." in english
    assert "Columns shown: %(visible)s of %(total)s" in english
    french = render_columns_page(document, language="fr").replace("\u00a0", " ")
    assert "Pas dans tous les fichiers : 1." in french
    assert "Colonnes affichées : %(visible)s sur %(total)s" in french
