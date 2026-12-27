# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The order of the dates given by the value of a column (``--date-order-by``)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    CompareResult,
    DateOrderBy,
    ambiguous_dates_note,
    build_document,
    compare_csv,
    compare_files,
    date_order_by_warnings,
    document_text,
    load_document,
    mixed_dates_warning,
    parse_date_orders,
    render_compare_page,
    render_text,
)
from tabalyst.compare.transformations import Transformation
from tabalyst.errors import ConfigurationError, InputError

METHODS: list[Any] = ["memory", "stream"]
COLUMNS = ["id", "source", "ordered"]
BY = DateOrderBy("source", {"east": "dmy", "west": "mdy"})


def _write(path: Path, rows: list[list[str]], columns: list[str] = COLUMNS) -> Path:
    lines = [",".join(row) for row in [columns, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _files(folder: Path) -> tuple[Path, Path, Path]:
    """Two sources that write their dates in opposite orders, a third one without an
    order, and a cleaning to ISO that is right but for row 4."""
    reference = [
        ["1", "east", "2026-04-03"],
        ["2", "west", "2026-03-04"],
        ["3", "east", "2026-04-25"],
        ["4", "west", "2026-04-26"],
        ["5", "north", "2026-04-03"],
    ]
    start = [
        ["1", "east", "03/04/2026"],
        ["2", "west", "03/04/2026"],
        ["3", "east", "25/04/2026"],
        ["4", "west", "04/26/2026"],
        ["5", "north", "03/04/2026"],
    ]
    cleaned = [*reference[:3], ["4", "west", "2026-04-27"], start[4]]
    return (
        _write(folder / "ref.csv", reference),
        _write(folder / "start.csv", start),
        _write(folder / "new.csv", cleaned),
    )


def _natures(result: CompareResult, column: str = "ordered") -> dict[str, int]:
    [entry] = [e for e in result.column_differences if e.column == column]
    return {nature.nature: nature.count for nature in entry.natures}


# --- Reading the options ---


def test_reads_a_default_order_and_the_order_of_each_value() -> None:
    assert parse_date_orders([]) == (None, None)
    assert parse_date_orders(["DMY"]) == ("dmy", None)
    assert parse_date_orders(["a=b=mdy", "dmy", "=dmy"], "source") == (
        "dmy",
        DateOrderBy("source", {"a=b": "mdy", "": "dmy"}),
    )


@pytest.mark.parametrize(
    ("texts", "column", "message"),
    [
        (["ymd"], None, "not a date order"),
        (["east=ymd"], "source", "not a date order"),
        (["dmy", "mdy"], None, "twice for every row"),
        (["east=dmy", "east=dmy"], "source", "twice for value 'east'"),
        (["east=dmy"], None, "--date-order-by COLUMN"),
        ([], "source", "at least one value"),
        (["dmy"], "source", "at least one value"),
    ],
)
def test_refuses_orders_that_do_not_make_a_rule(
    texts: list[str], column: str | None, message: str
) -> None:
    with pytest.raises(ConfigurationError, match=message):
        parse_date_orders(texts, column)


@pytest.mark.parametrize(
    ("columns", "by", "message"),
    [
        (COLUMNS, DateOrderBy("place", {"east": "dmy"}), "not in the header"),
        (["id", "source", "source"], BY, "several times"),
        (COLUMNS, DateOrderBy("source", {}), "at least one value"),
    ],
)
def test_refuses_a_rule_that_does_not_fit_the_files(
    tmp_path: Path, columns: list[str], by: DateOrderBy, message: str
) -> None:
    path = _write(tmp_path / "a.csv", [["1", "east", "x"]], columns)
    other = _write(tmp_path / "b.csv", [["1", "east", "x"]], columns)
    with pytest.raises(InputError, match=message):
        compare_csv(path, other, date_order_by=by)


# --- Reading the dates ---


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("key", ["id", None])
def test_the_value_of_the_reference_row_gives_the_order(
    tmp_path: Path, method: Any, key: str | None
) -> None:
    reference, start, _ = _files(tmp_path)

    result = compare_csv(reference, start, key=key, method=method, date_order_by=BY)
    assert _natures(result) == {"same_date": 4, "ambiguous_date": 1}

    # The order without a value is for the other rows only.
    result = compare_csv(
        reference, start, key=key, method=method, date_order="mdy", date_order_by=BY
    )
    assert _natures(result) == {"same_date": 4, "other_date": 1}


@pytest.mark.parametrize("method", METHODS)
def test_the_reference_wins_over_the_value_of_the_other_files(
    tmp_path: Path, method: Any
) -> None:
    reference = _write(tmp_path / "a.csv", [["1", "east", "2026-04-03"]])
    compared = _write(tmp_path / "b.csv", [["1", "west", "03/04/2026"]])

    result = compare_csv(reference, compared, key="id", method=method, date_order_by=BY)
    assert _natures(result) == {"same_date": 1}

    # An ignored column still gives the order: only its own differences are left out.
    result = compare_csv(
        reference,
        compared,
        key="id",
        method=method,
        date_order_by=BY,
        ignore=["source"],
    )
    assert (result.changed_values, _natures(result)) == (1, {"same_date": 1})


@pytest.mark.parametrize("method", METHODS)
def test_what_was_repaired_is_read_in_the_order_of_each_row(
    tmp_path: Path, method: Any
) -> None:
    good = _write(
        tmp_path / "good.csv",
        [["1", "east", "2026-04-03"], ["2", "west", "2026-03-04"]],
    )
    kept = _write(
        tmp_path / "kept.csv",
        [["1", "east", "03/04/2026"], ["2", "west", "03/04/2026"]],
    )

    def values(by: DateOrderBy | None, order: Any) -> tuple[int, int]:
        document = build_document(
            compare_csv(
                good,
                kept,
                key="id",
                start=good_copy,
                method=method,
                date_order=order,
                date_order_by=by,
            )
        )
        repair = document.compared[0].repair
        assert repair is not None
        return repair.values.new, repair.values.reformatted

    good_copy = tmp_path / "good-start.csv"
    good_copy.write_bytes(good.read_bytes())
    assert values(None, "dmy") == (1, 1)
    assert values(None, "mdy") == (1, 1)
    assert values(BY, None) == (0, 2)


@pytest.mark.parametrize("method", METHODS)
def test_a_value_still_different_keeps_the_order_of_its_row(
    tmp_path: Path, method: Any
) -> None:
    reference = _write(tmp_path / "ref.csv", [["1", "west", "2026-03-04"]])
    start = _write(tmp_path / "start.csv", [["1", "west", "2026-03-05"]])
    compared = _write(tmp_path / "new.csv", [["1", "west", "03/04/2026"]])

    result = compare_csv(
        reference, compared, key="id", start=start, method=method, date_order_by=BY
    )

    assert result.repair is not None
    [count] = result.repair.columns[2].counts
    [example] = count.examples
    assert (count.nature, example.compared_nature) == ("other_date", "same_date")


@pytest.mark.parametrize("memory_budget_mb", [1, 512])
def test_one_change_with_two_natures_is_listed_twice(
    tmp_path: Path, memory_budget_mb: int
) -> None:
    rows = [[str(n), "east" if n < 3 else "west", "2026-04-03"] for n in range(5)]
    reference = _write(tmp_path / "a.csv", rows)
    compared = _write(tmp_path / "b.csv", [[*row[:2], "03/04/2026"] for row in rows])

    result = compare_csv(
        reference,
        compared,
        key="id",
        date_order_by=BY,
        memory_budget_mb=memory_budget_mb,
    )

    column = result.column_differences[2]
    assert column.transformations.listed == (
        Transformation("2026-04-03", "03/04/2026", "same_date", 3),
        Transformation("2026-04-03", "03/04/2026", "other_date", 2),
    )
    # Read with the month first, 4 March is 30 days earlier.
    assert column.gaps["dates"].repeated.listed == (("-P30D", 2),)


@pytest.mark.parametrize("method", METHODS)
def test_a_changed_key_that_is_a_date_is_read_in_the_order_of_its_row(
    tmp_path: Path, method: Any
) -> None:
    columns = ["day", "source", "a", "b", "c"]
    reference = _write(
        tmp_path / "a.csv",
        [["2026-04-03", "east", "k", "l", "m"], ["2026-03-04", "west", "n", "o", "p"]],
        columns,
    )
    compared = _write(
        tmp_path / "b.csv",
        [["03/04/2026", "east", "k", "l", "m"], ["03/04/2026 ", "west", "n", "o", "p"]],
        columns,
    )

    result = compare_csv(
        reference, compared, key="day", method=method, date_order_by=BY
    )

    assert result.key_changes is not None
    assert result.key_changes.natures == (("same_date", 2),)


# --- What is said of the rule ---


@pytest.mark.parametrize("method", METHODS)
def test_the_document_counts_what_the_order_of_each_value_read(
    tmp_path: Path, method: Any
) -> None:
    reference, start, new = _files(tmp_path)
    results = compare_files(
        reference, [new], key="id", start=start, method=method, date_order_by=BY
    )
    document = build_document(*results)

    assert document.settings.date_order is None
    by = document.settings.date_order_by
    assert by is not None
    assert by.column == "source"
    assert [(o.value, o.date_order) for o in by.orders] == [
        ("east", "dmy"),
        ("west", "mdy"),
    ]
    found = [
        (
            group.value,
            group.date_order,
            group.rows,
            [
                (f.role, f.settled, f.ambiguous, f.day_first, f.month_first)
                for f in group.files
            ],
        )
        for group in document.date_order_groups
    ]
    none = (0, 0, 0, 0)
    assert found == [
        (
            "east",
            "dmy",
            2,
            [("reference", *none), ("start", 1, 0, 1, 0), ("compared", *none)],
        ),
        (
            "west",
            "mdy",
            2,
            [("reference", *none), ("start", 1, 0, 0, 1), ("compared", *none)],
        ),
        (
            None,
            None,
            1,
            [("reference", *none), ("start", 0, 1, 0, 0), ("compared", 0, 1, 0, 0)],
        ),
    ]
    assert load_document(document_text(document)) == document
    # The rule explains the two orders of the column: nothing to warn about.
    assert document.mixed_dates == []
    assert mixed_dates_warning(results) is None
    assert date_order_by_warnings(results) == []
    note = ambiguous_dates_note(results)
    assert note is not None
    assert "'source' in their rows has no order" in note


def test_deleted_rows_count_among_the_rows_of_a_value(tmp_path: Path) -> None:
    reference = _write(tmp_path / "a.csv", [["1", "east", "x"], ["2", "west", "x"]])
    compared = _write(tmp_path / "b.csv", [["1", "east", "x"]])

    results = [compare_csv(reference, compared, key="id", date_order_by=BY)]

    assert [group.rows for group in results[0].date_order_groups] == [1, 1]
    assert date_order_by_warnings(results) == []


def test_a_wrong_rule_is_said(tmp_path: Path) -> None:
    reference, start, _ = _files(tmp_path)
    by = DateOrderBy("source", {"east": "mdy", "West": "mdy"})
    results = [compare_csv(reference, start, key="id", date_order_by=by)]
    document = build_document(*results)

    missing, against = date_order_by_warnings(results)
    assert "no reference row has 'West' in column 'source'" in missing
    assert "'east' (mdy), 1 in start.csv." in against
    [mixed] = document.mixed_dates
    assert [(f.label, f.contradicting) for f in mixed.files] == [("start.csv", 1)]
    page = render_compare_page(document)
    assert "Dates written in both orders" in page
    assert "do not fit the order given for their row" in page
    assert "A value with 0 rows is not in the reference" in page


def test_the_default_order_is_checked_too(tmp_path: Path) -> None:
    reference = _write(tmp_path / "a.csv", [["1", "north", "2026-04-25"]])
    compared = _write(tmp_path / "b.csv", [["1", "north", "25/04/2026"]])

    [_, against] = date_order_by_warnings(
        [compare_csv(reference, compared, key="id", date_order="mdy", date_order_by=BY)]
    )

    assert "the other values (mdy), 1 in b.csv" in against


def test_the_pages_and_the_summary_show_the_rule(tmp_path: Path) -> None:
    reference, start, new = _files(tmp_path)
    copy = tmp_path / "copy.csv"
    copy.write_bytes(new.read_bytes())
    several = compare_files(
        reference, [new, copy], key="id", start=start, date_order_by=BY
    )

    for results, labels in ((several, ["new", "copy"]), (several[:1], ["new"])):
        document = build_document(*results, labels=labels)
        page = render_compare_page(document)
        assert "Order of the dates by value of source" in page
        assert "Other values" in page
        assert "--date-order VALUE=dmy" in page
        french = render_compare_page(document, language="fr")
        assert "Ordre des dates selon la valeur de source" in french
        text = re.sub(r" +", " ", render_text(results, labels))
        assert "Date order by column 'source': dmy for 'east', mdy for 'west'" in text
        assert " 'west' (mdy) 2\n start.csv 1 0 0\n" in text
        assert " other values (no order) 1\n start.csv 0 1 0\n" in text


def test_a_value_is_escaped_in_the_page(tmp_path: Path) -> None:
    reference, start, _ = _files(tmp_path)
    by = DateOrderBy("source", {"<b>east</b>": "dmy"})

    page = render_compare_page(
        build_document(compare_csv(reference, start, key="id", date_order_by=by))
    )

    assert "&lt;b&gt;east&lt;/b&gt;" in page
    assert "<b>east</b>" not in page


def test_without_the_option_nothing_is_said_of_values(tmp_path: Path) -> None:
    reference, start, _ = _files(tmp_path)
    results = [compare_csv(reference, start, key="id")]
    document = build_document(*results)

    assert document.settings.date_order_by is None
    assert document.date_order_groups == []
    assert date_order_by_warnings(results) == []
    assert "date-orders-h" not in render_compare_page(document)
    assert "Date order" not in render_text(results, ["start"])


# --- The command ---


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def test_command_reads_the_order_from_the_column(tmp_path: Path) -> None:
    reference, start, new = _files(tmp_path)
    given = ("--date-order", "east=dmy", "--date-order", "west=MDY")
    arguments = (reference, new, "--start", start, "--key", "id")

    result = _run(*arguments, "--date-order-by", "source", *given)

    assert result.exit_code == 0, result.output
    assert "Warning" not in result.stderr
    assert "Note: 1 different values are dates" in result.stderr
    written = json.loads((tmp_path / "new.compare.json").read_text("utf-8"))
    assert written["settings"]["date_order_by"] == {
        "column": "source",
        "orders": [
            {"value": "east", "date_order": "dmy"},
            {"value": "west", "date_order": "mdy"},
        ],
    }


@pytest.mark.parametrize(
    ("options", "code", "message"),
    [
        (["--date-order", "east=dmy"], 2, "--date-order-by COLUMN"),
        (["--date-order-by", "source"], 2, "at least one value"),
        (["--date-order-by", "place", "--date-order", "a=dmy"], 4, "not in the header"),
    ],
)
def test_command_refuses_a_rule_without_reading_the_rows(
    tmp_path: Path, options: list[str], code: int, message: str
) -> None:
    reference, start, _ = _files(tmp_path)

    result = _run(reference, start, "--key", "id", *options)

    assert result.exit_code == code
    assert message in result.stderr
    assert not (tmp_path / "start.compare.json").exists()


def test_command_refuses_the_column_of_the_order_with_columns(tmp_path: Path) -> None:
    reference, start, _ = _files(tmp_path)

    result = _run(reference, start, "--columns", "--date-order-by", "source")

    assert result.exit_code == 2
    assert "--date-order-by" in result.stderr
