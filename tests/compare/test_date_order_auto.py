# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The search for the order of the dates (``--date-order auto``)."""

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
    date_order_search_warning,
    dateorders,
    document_text,
    load_document,
    mixed_dates_warning,
    parse_date_orders,
    render_compare_page,
    render_text,
)
from tabalyst.compare.dateorders import (
    MAX_ORDER_VALUES,
    MIN_PROOF_ROWS,
    DateOrderSearch,
    Proofs,
    search_date_order,
)
from tabalyst.compare.document import options_text
from tabalyst.compare.natures import date_reading
from tabalyst.config import CsvConfig
from tabalyst.errors import ConfigurationError, InputError

METHODS: list[Any] = ["memory", "stream"]
COLUMNS = ["id", "source", "city", "ordered"]
ORDERS = {"east": "dmy", "west": "mdy"}
ROWS = 24
"""Rows of each source: 12 of them have a date with one reading."""


def _write(path: Path, rows: list[list[str]], columns: list[str] = COLUMNS) -> Path:
    lines = [",".join(row) for row in [columns, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _text(order: str, day: int) -> str:
    """A day of March 2026: it reads in two ways up to the 12th, but for the 3rd."""
    return f"{day:02}/03/2026" if order == "dmy" else f"03/{day:02}/2026"


def _rows(
    orders: dict[str, str] | None = None, days: range = range(1, ROWS + 1)
) -> list[list[str]]:
    """One row for each day and source. The sources share the cities, and ``iso`` writes
    ISO dates."""
    rows = []
    for source, order in (ORDERS if orders is None else orders).items():
        for day in days:
            text = f"2026-03-{day:02}" if order == "iso" else _text(order, day)
            rows.append([f"{source}{day}", source, f"city{day % 3}", text])
    return rows


def _iso(rows: list[list[str]]) -> list[list[str]]:
    """The same rows after a right cleaning."""
    return [[*row[:3], f"2026-03-{int(row[0][4:]):02}"] for row in rows]


def _search(
    reference: Path, start: Path | None = None, **options: Any
) -> DateOrderSearch:
    with reference.open(encoding="utf-8") as lines:
        columns = next(lines).rstrip("\n").split(",")
    return search_date_order(
        reference, start, columns=columns, config=CsvConfig(), **options
    )


def _natures(result: CompareResult) -> dict[str, int]:
    return {
        nature.nature: nature.count for nature in result.column_differences[-1].natures
    }


# --- Reading the options ---


def test_auto_is_read_alone_or_with_a_column() -> None:
    assert parse_date_orders([" Auto"]) == ("auto", None)
    assert parse_date_orders(["auto"], "source") == ("auto", DateOrderBy("source"))
    # A value may be written "auto": only the word alone asks for the search.
    assert parse_date_orders(["auto=dmy"], "source") == (
        None,
        DateOrderBy("source", {"auto": "dmy"}),
    )


@pytest.mark.parametrize("other", ["dmy", "east=dmy", "auto"])
def test_auto_refuses_another_order(other: str) -> None:
    with pytest.raises(ConfigurationError, match="searches for every order"):
        parse_date_orders([other, "auto"], "source")


def test_the_function_refuses_auto_with_orders(tmp_path: Path) -> None:
    path = _write(tmp_path / "a.csv", _rows())
    other = _write(tmp_path / "b.csv", _rows())
    with pytest.raises(InputError, match="a column without orders"):
        compare_csv(
            path,
            other,
            date_order="auto",
            date_order_by=DateOrderBy("source", {"a": "dmy"}),
        )


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"date_order_by": DateOrderBy("place")}, "not in the header"),
        ({"key": "place"}, "Key column 'place' is not in the header"),
        ({"ignore": ["place"]}, "--ignore"),
    ],
)
def test_a_wrong_option_stops_before_the_search(
    tmp_path: Path, options: dict[str, Any], message: str
) -> None:
    path = _write(tmp_path / "a.csv", _rows())
    other = _write(tmp_path / "b.csv", _rows())
    read: list[int] = []
    with pytest.raises(InputError, match=message):
        compare_csv(
            path, other, date_order="auto", on_order_search=read.append, **options
        )
    assert read == []


# --- What is found ---


def test_finds_the_column_and_the_order_of_each_value(tmp_path: Path) -> None:
    read: list[int] = []
    found = _search(_write(tmp_path / "a.csv", _rows()), on_rows=read.append)

    assert (found.outcome, found.column, found.problem) == ("by_column", "source", None)
    assert found.by == DateOrderBy("source", {"east": "dmy", "west": "mdy"})
    # The 3rd of March is the same day in both orders: it proves nothing.
    assert found.files == (Proofs(48, 12, 12, 22),)
    assert [(v.value, v.files) for v in found.values] == [
        ("east", (Proofs(24, 12, 0, 11),)),
        ("west", (Proofs(24, 0, 12, 11),)),
    ]
    assert found.options == (
        "--date-order-by",
        "source",
        "--date-order",
        "east=dmy",
        "--date-order",
        "west=mdy",
    )
    assert read == [48]


@pytest.mark.parametrize("order", ["dmy", "mdy"])
def test_one_order_needs_no_column(tmp_path: Path, order: str) -> None:
    found = _search(
        _write(tmp_path / "a.csv", _rows({"east": order, "west": order, "ny": "iso"}))
    )

    assert (found.outcome, found.date_order) == ("one_order", order)
    assert found.by is None
    assert found.options == ("--date-order", order)


def test_the_starting_file_proves_what_the_reference_does_not(tmp_path: Path) -> None:
    rows = _rows({"east": "dmy", "west": "mdy", "main": "iso"})
    reference = _write(tmp_path / "a.csv", rows)
    raw = _write(
        tmp_path / "s.csv", _rows({"east": "dmy", "west": "mdy", "main": "dmy"})
    )

    alone = _search(reference)
    both = _search(reference, raw)

    assert alone.by == DateOrderBy("source", {"east": "dmy", "west": "mdy"})
    assert [value.date_order for value in alone.values] == ["dmy", "mdy", None]
    assert both.by == DateOrderBy(
        "source", {"east": "dmy", "west": "mdy", "main": "dmy"}
    )
    assert both.values[2].files == (Proofs(24), Proofs(24, 12, 0, 11))


def test_a_reference_in_iso_leaves_the_proofs_to_the_starting_file(
    tmp_path: Path,
) -> None:
    raw = _rows()
    found = _search(
        _write(tmp_path / "a.csv", _iso(raw)), _write(tmp_path / "s.csv", raw)
    )

    # Without an ISO date for candidate: each one is too rare to prove an order.
    assert (found.column, found.others) == ("source", ())


def test_a_value_that_only_the_starting_file_has_is_left_out(tmp_path: Path) -> None:
    rows = _rows()
    typo = [[row[0], "East", *row[2:]] if row[1] == "east" else row for row in rows]
    found = _search(_write(tmp_path / "a.csv", rows), _write(tmp_path / "s.csv", typo))

    assert [value.value for value in found.values] == ["east", "west"]
    assert found.values[0].files == (Proofs(24, 12, 0, 11), Proofs())


def test_the_column_with_the_fewest_values_is_kept(tmp_path: Path) -> None:
    columns = ["id", "agency", "source", "ordered"]
    rows = [
        [row[0], f"{row[1]}-{n % 2}", row[1], row[3]]
        for n, row in enumerate(_rows(days=range(1, 25)) + _rows(days=range(1, 25)))
    ]
    found = _search(_write(tmp_path / "a.csv", rows, columns))

    assert (found.column, found.others) == ("source", ("agency",))


def test_the_column_that_settles_the_most_dates_is_kept(tmp_path: Path) -> None:
    columns = ["id", "agency", "source", "ordered"]
    # One value, but for a few rows of each agency: these have too few proofs.
    rows = [
        [row[0], f"{row[1]}-{row[2]}" if int(row[0][4:]) < 13 else row[1], *row[1::2]]
        for row in _rows()
    ]
    found = _search(_write(tmp_path / "a.csv", rows, columns))

    assert found.column == "source"
    # The rest of its rows would stay ambiguous.
    assert found.others == ("agency",)


# --- What proves nothing ---


@pytest.mark.parametrize(
    ("days", "problem"),
    [(range(1, 13), "no_proof"), (range(1, 13 + MIN_PROOF_ROWS - 1), "few_proofs")],
)
def test_too_few_proofs_find_nothing(tmp_path: Path, days: range, problem: str) -> None:
    found = _search(_write(tmp_path / "a.csv", _rows({"east": "dmy"}, days)))

    assert (found.outcome, found.problem) == ("not_found", problem)
    assert (found.by, found.date_order, found.options) == (None, None, ())


def test_the_proofs_are_rows_and_not_dates(tmp_path: Path) -> None:
    columns = ["id", "a", "b", "c", "d"]
    rows = [[str(n), *["25/12/2026"] * 4] for n in range(MIN_PROOF_ROWS - 1)]

    found = _search(_write(tmp_path / "a.csv", rows, columns))

    assert found.problem == "few_proofs"
    assert found.files[0].day_first == MIN_PROOF_ROWS - 1


def test_the_proofs_of_two_files_are_not_added(tmp_path: Path) -> None:
    rows = _rows({"east": "dmy"}, range(13, 13 + MIN_PROOF_ROWS - 1))
    found = _search(_write(tmp_path / "a.csv", rows), _write(tmp_path / "s.csv", rows))

    # The starting file repeats the rows of the reference: it proves nothing more.
    assert found.problem == "few_proofs"


def test_one_contrary_date_rules_out_a_column(tmp_path: Path) -> None:
    rows = _rows()
    rows[0][3] = "03/25/2026"
    path = _write(tmp_path / "a.csv", rows)

    found = _search(path)
    assert (found.outcome, found.problem) == ("not_found", "no_column")

    # The column asked for keeps the order of its other values.
    found = _search(path, asked="source")
    assert found.outcome == "by_column"
    assert [value.date_order for value in found.values] == [None, "mdy"]


def test_a_contrary_date_of_the_starting_file_counts_too(tmp_path: Path) -> None:
    rows = _rows()
    wrong = [*rows[:-1], [*rows[-1][:3], "25/03/2026"]]
    found = _search(_write(tmp_path / "a.csv", rows), _write(tmp_path / "s.csv", wrong))

    assert found.problem == "no_column"


def test_a_date_column_does_not_explain_itself(tmp_path: Path) -> None:
    columns = ["id", "source", "seen", "ordered"]
    seen = {"east": "16/09/2026", "west": "09/16/2026"}
    rows = [[row[0], row[1], seen[row[1]], row[3]] for row in _rows()]
    path = _write(tmp_path / "a.csv", rows, columns)

    assert _search(path).others == ()
    without = [[row[0], "x", *row[2:]] for row in rows]
    assert _search(_write(tmp_path / "b.csv", without, columns)).problem == "no_column"


def test_the_key_is_never_the_column(tmp_path: Path) -> None:
    columns = ["id", "ordered"]
    rows = [[row[1], row[3]] for row in _rows()]
    path = _write(tmp_path / "a.csv", rows, columns)

    assert _search(path).column == "id"
    assert _search(path, key="id").problem == "no_column"


def test_the_dates_of_an_ignored_column_prove_nothing(tmp_path: Path) -> None:
    columns = ["id", "source", "updated", "ordered"]
    rows = [[row[0], row[1], "12/25/2026", row[3]] for row in _rows({"east": "dmy"})]
    path = _write(tmp_path / "a.csv", rows, columns)

    assert _search(path).problem == "no_column"
    assert _search(path, ignored=["updated"]).date_order == "dmy"
    # An ignored column can still give the order of the others.
    both = _write(tmp_path / "b.csv", _rows())
    assert _search(both, ignored=["source"]).column == "source"


def test_a_column_with_too_many_values_is_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dateorders, "MAX_ORDER_VALUES", 1)
    path = _write(tmp_path / "a.csv", _rows())

    assert _search(path).problem == "no_column"
    found = _search(path, asked="source")
    assert (found.problem, found.values) == ("too_many_values", ())


def test_the_batches_do_not_change_what_is_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write(tmp_path / "a.csv", _rows())
    whole = _search(path)
    monkeypatch.setattr(dateorders, "BATCH_ROWS", 7)

    assert _search(path) == whole


def test_a_column_named_twice_is_never_found(tmp_path: Path) -> None:
    rows = [[row[0], row[1], row[1], row[3]] for row in _rows()]
    path = _write(tmp_path / "a.csv", rows, ["id", "source", "source", "ordered"])

    assert _search(path).problem == "no_column"


@pytest.mark.parametrize(
    "text",
    [
        "25/12/2026",
        "12-25-2026",
        "3.4.2026",
        " 03/04/2026 ",
        "03/03/2026",
        "2026-04-03",
        "2026/04/03",
        "3 April 2026",
        "03/04-2026",
        "03/04/26",
        "03/04/2026 10:00",
        "45/45/2026",
        "12:30",
        "1,234",
        "",
    ],
)
def test_the_quick_filter_agrees_with_the_reading_of_a_date(text: str) -> None:
    marks = dateorders._marks([text])

    assert bool(marks) == (date_reading(text) is not None)


# --- The comparison ---


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("key", ["id", None])
def test_auto_compares_as_the_options_it_gives(
    tmp_path: Path, method: Any, key: str | None
) -> None:
    rows = _rows()
    reference = _write(tmp_path / "a.csv", rows)
    compared = _write(tmp_path / "b.csv", _iso(rows))

    found = compare_csv(reference, compared, key=key, method=method, date_order="auto")
    given = compare_csv(
        reference,
        compared,
        key=key,
        method=method,
        date_order_by=DateOrderBy("source", {"east": "dmy", "west": "mdy"}),
    )

    assert _natures(found) == {"same_date": 48}
    assert found.date_order_search is not None
    assert given.date_order_search is None
    assert found.date_order_groups == given.date_order_groups
    assert found.column_differences == given.column_differences


def test_a_compared_file_proves_nothing(tmp_path: Path) -> None:
    rows = _rows({"east": "dmy"}, range(1, 13))
    reference = _write(tmp_path / "a.csv", rows)
    swapped = _write(
        tmp_path / "b.csv",
        [[*row[:3], f"03/{n + 13}/2026"] for n, row in enumerate(rows)],
    )

    result = compare_csv(reference, swapped, key="id", date_order="auto")

    assert result.date_order_search is not None
    assert result.date_order_search.problem == "no_proof"
    assert result.date_order is None


# --- What is said ---


def _compared(tmp_path: Path, *, files: int = 1) -> list[CompareResult]:
    rows = _rows({"east": "dmy", "west": "mdy", "main": "iso"})
    reference = _write(tmp_path / "a.csv", rows)
    raw = _write(
        tmp_path / "raw.csv", _rows({"east": "dmy", "west": "mdy", "main": "dmy"})
    )
    cleaned = [_write(tmp_path / f"new{n}.csv", _iso(rows)) for n in range(files)]
    return compare_files(reference, cleaned, key="id", start=raw, date_order="auto")


def test_the_document_holds_the_orders_and_their_proofs(tmp_path: Path) -> None:
    document = build_document(*_compared(tmp_path))
    found = document.date_order_search

    assert found is not None
    assert (found.outcome, found.problem) == ("by_column", None)
    assert (found.asked_column, found.column) == (None, "source")
    assert (found.min_rows, found.max_values) == (MIN_PROOF_ROWS, MAX_ORDER_VALUES)
    assert [(f.role, f.label, f.rows) for f in found.files] == [
        ("reference", "a.csv", 72),
        ("start", "raw.csv", 72),
    ]
    assert [
        (v.value, v.date_order, [f.day_first_rows for f in v.files])
        for v in found.values
    ] == [("east", "dmy", [12, 12]), ("west", "mdy", [0, 0]), ("main", "dmy", [0, 12])]
    assert found.options_text == (
        "--date-order-by source --date-order east=dmy --date-order west=mdy "
        "--date-order main=dmy"
    )
    by = document.settings.date_order_by
    assert by is not None
    assert [(o.value, o.date_order) for o in by.orders] == [
        ("east", "dmy"),
        ("west", "mdy"),
        ("main", "dmy"),
    ]
    assert load_document(document_text(document)) == document


@pytest.mark.parametrize("files", [1, 2])
def test_the_page_and_the_summary_show_what_was_found(
    tmp_path: Path, files: int
) -> None:
    results = _compared(tmp_path, files=files)
    labels = [f"new{n}" for n in range(files)]
    document = build_document(*results, labels=labels)

    page = render_compare_page(document)
    assert "Search for the order of the dates" in page
    assert "explains them without a contrary date" in page
    assert "--date-order east=dmy --date-order west=mdy --date-order main=dmy" in page
    assert "in the order found for the value of" in page
    french = render_compare_page(document, language="fr")
    assert "Recherche de l’ordre des dates" in french
    assert "Search for" not in french

    text = re.sub(r" +", " ", render_text(results, labels))
    assert "Date order by column 'source': dmy for 'east', mdy for 'west'" in text
    assert "found by --date-order auto" in text
    assert "same as --date-order-by source --date-order east=dmy" in text
    assert " 'main' (dmy)\n a.csv 0 0\n raw.csv 12 0\n" in text
    assert date_order_search_warning(results) is None
    assert date_order_by_warnings(results) == []
    assert mixed_dates_warning(results) is None
    assert ambiguous_dates_note(results) is None


def test_one_order_is_shown(tmp_path: Path) -> None:
    rows = _rows({"east": "dmy"})
    reference = _write(tmp_path / "a.csv", rows)
    results = [
        compare_csv(
            reference, _write(tmp_path / "b.csv", _iso(rows)), date_order="auto"
        )
    ]
    document = build_document(*results)

    assert document.settings.date_order == "dmy"
    assert "written with the day first" in render_compare_page(document)
    text = render_text(results, ["b.csv"])
    assert "Date order   dmy for every row" in text
    assert "same as --date-order dmy" in text
    assert "  Every row\n" in text


@pytest.mark.parametrize(
    ("rows", "column", "said", "shown"),
    [
        (_rows(days=range(1, 13)), None, "no row has a date", "No row has a date"),
        (
            _rows({"east": "dmy"}, range(1, 15)),
            None,
            "fewer than 10 rows",
            "Fewer than 10 rows",
        ),
        (
            [[row[0], "x", *row[2:]] for row in _rows()],
            None,
            "name it with --date-order-by COLUMN",
            "no column explains them",
        ),
        (
            _rows(),
            "city",
            "no value of column 'city' has 10 rows",
            "No value of <code>city</code>",
        ),
        (
            [[row[0], f"{row[1]}{n}", *row[2:]] for n, row in enumerate(_rows() * 21)],
            "source",
            "column 'source' has more than 1,000 values",
            "has more than 1,000 values",
        ),
    ],
)
def test_the_reason_is_said_when_nothing_is_found(
    tmp_path: Path,
    rows: list[list[str]],
    column: str | None,
    said: str,
    shown: str,
) -> None:
    reference = _write(tmp_path / "a.csv", rows)
    compared = _write(tmp_path / "b.csv", _iso(rows))
    by = None if column is None else DateOrderBy(column)
    results = [compare_csv(reference, compared, date_order="auto", date_order_by=by)]

    warning = date_order_search_warning(results)
    assert warning is not None
    assert warning.startswith("--date-order auto found no order: ")
    assert said in warning
    assert _natures(results[0])["ambiguous_date"] > 0
    document = build_document(*results)
    assert document.date_order_search is not None
    assert document.date_order_search.options_text is None
    page = render_compare_page(document)
    assert "No order was found" in page
    assert shown in page
    assert "searched for, not found" in render_text(results, ["b.csv"])
    # The search was made: nothing advises it again.
    for text in (ambiguous_dates_note(results), mixed_dates_warning(results), page):
        assert "use <code>--date-order auto" not in (text or "")
        assert "with --date-order auto" not in (text or "")


def test_a_value_without_proof_is_counted(tmp_path: Path) -> None:
    rows = _rows() + _rows({"main": "dmy"}, range(1, 13))
    reference = _write(tmp_path / "a.csv", rows)
    results = [
        compare_csv(
            reference, _write(tmp_path / "b.csv", _iso(rows)), date_order="auto"
        )
    ]

    assert _natures(results[0]) == {"same_date": 49, "ambiguous_date": 11}
    note = ambiguous_dates_note(results)
    assert note is not None
    assert "'source' in their rows proves no order" in note


def test_without_auto_the_messages_name_it(tmp_path: Path) -> None:
    rows = _rows()
    reference = _write(tmp_path / "a.csv", rows)
    results = [compare_csv(reference, _write(tmp_path / "b.csv", _iso(rows)))]
    document = build_document(*results)

    assert document.date_order_search is None
    assert date_order_search_warning(results) is None
    note, mixed = ambiguous_dates_note(results), mixed_dates_warning(results)
    assert note is not None
    assert note.endswith("or --date-order auto to search for the order.")
    assert mixed is not None
    assert mixed.endswith("with --date-order auto.")
    page = render_compare_page(document)
    assert "date-search-h" not in page
    assert "use <code>--date-order auto</code>" in page


def test_a_value_is_escaped_in_the_page(tmp_path: Path) -> None:
    page = render_compare_page(
        build_document(
            compare_csv(
                _write(tmp_path / "a.csv", _rows({"<b>e</b>": "dmy", "west": "mdy"})),
                _write(tmp_path / "b.csv", _rows({"<b>e</b>": "dmy", "west": "mdy"})),
                date_order="auto",
            )
        )
    )

    assert "&lt;b&gt;e&lt;/b&gt;=dmy" in page
    assert "<b>e</b>" not in page


def test_the_options_to_copy_are_quoted() -> None:
    assert (
        options_text(["--date-order-by", "source name", "--date-order", "=dmy"])
        == '--date-order-by "source name" --date-order =dmy'
    )
    assert options_text(["$a=dmy", "it's=mdy", "Québec=dmy"]) == (
        "'$a=dmy' \"it's=mdy\" Québec=dmy"
    )


# --- The command ---


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def test_command_searches_for_the_order(tmp_path: Path) -> None:
    rows = _rows()
    reference = _write(tmp_path / "a.csv", rows)
    compared = _write(tmp_path / "b.csv", _iso(rows))

    result = _run(reference, compared, "--key", "id", "--date-order", "auto")

    assert result.exit_code == 0, result.output
    assert "Warning" not in result.stderr
    assert "Note" not in result.stderr
    written = json.loads((tmp_path / "b.compare.json").read_text("utf-8"))
    assert written["date_order_search"]["column"] == "source"

    result = _run(
        *(reference, compared, "--key", "id", "--date-order", "auto"),
        *("--date-order-by", "city"),
    )
    assert result.exit_code == 0, result.output
    assert "Warning: --date-order auto found no order" in result.stderr


def test_command_refuses_auto_with_an_order(tmp_path: Path) -> None:
    path = _write(tmp_path / "a.csv", _rows())

    result = _run(path, path, "--date-order", "auto", "--date-order", "dmy")

    assert result.exit_code == 2
    assert "searches for every order" in result.stderr
