# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The ignored columns (``--ignore``) and the tolerance on the numbers
(``--tolerance``): what counts as a difference, by every method, and how it is told."""

from __future__ import annotations

import json
import random
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    CompareDocument,
    CompareResult,
    Tolerances,
    build_document,
    compare_csv,
    compare_files,
    detail_links,
    load_document,
    parse_tolerances,
    render_compare_page,
    render_detail_pages,
)
from tabalyst.compare.natures import tolerated_gap
from tabalyst.compare.result import status_of
from tabalyst.compare.rules import decimal_text
from tabalyst.errors import ConfigurationError, InputError

HEADER = ["id", "name", "weight", "price", "updated"]
METHODS = ("memory", "stream")
Rows = list[list[str]]
Row = tuple[str, ...]


def _write(path: Path, rows: Rows, header: list[str] = HEADER) -> Path:
    lines = [",".join(row) for row in [header, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _rows(count: int) -> Rows:
    return [
        [str(n), f"item {n}", f"{n}.50", f"{n * 3}.10", f"2026-01-{n % 28 + 1:02d}"]
        for n in range(1, count + 1)
    ]


def _tolerance(every: str | None = None, **columns: str) -> Tolerances:
    return Tolerances(
        None if every is None else Decimal(every),
        {name: Decimal(value) for name, value in columns.items()},
    )


def _document(*paths: Path, **options: Any) -> CompareDocument:
    document = build_document(*compare_files(paths[0], paths[1:], **options))
    return load_document(document.model_dump_json())


# --- Reading a tolerance ---


def test_reads_a_tolerance_for_every_column_and_for_named_ones() -> None:
    tolerances = parse_tolerances(["0.01", "weight=.5", "a=b=2"])

    assert tolerances.every == Decimal("0.01")
    assert tolerances.columns == {"weight": Decimal("0.5"), "a=b": Decimal(2)}
    assert tolerances.of("weight") == Decimal("0.5")
    assert tolerances.of("price") == Decimal("0.01")


@pytest.mark.parametrize(
    "text",
    ["", "-1", "+1", "1,5", "5%", "1e-3", "nan", "inf", "weight", "weight=", "٣"],
)
def test_refuses_a_tolerance_that_is_not_a_plain_number(text: str) -> None:
    with pytest.raises(ConfigurationError, match="is not a tolerance"):
        parse_tolerances([text])


@pytest.mark.parametrize("texts", [["1", "2"], ["weight=1", "weight=2"]])
def test_refuses_a_tolerance_given_twice(texts: list[str]) -> None:
    with pytest.raises(ConfigurationError, match="twice"):
        parse_tolerances(texts)


@pytest.mark.parametrize(
    ("value", "text"),
    [("0.50", "0.5"), ("0.00", "0"), ("100", "100"), ("0.0000001", "0.0000001")],
)
def test_writes_a_gap_as_plain_digits(value: str, text: str) -> None:
    assert decimal_text(Decimal(value)) == text


# --- The gap of two values ---


@pytest.mark.parametrize(
    ("before", "after", "tolerance", "gap"),
    [
        ("0.1", "0.3", "0.2", "0.2"),  # 0.3 - 0.1 > 0.2 in binary
        ("0.1", "0.30000000000000000001", "0.2", None),
        ("3.50", "3.5", "0", "0"),
        ("10", "9", "1", "1"),
        ("10", "8.99", "1", None),
        ("-1", "1", "2", "2"),
        ("1234.5", "1,234.6", "0.1", "0.1"),
        ("1234,5", "1234.5", "0", "0"),
        (
            "123456789012345678901234567890.1",
            "123456789012345678901234567890",
            "0.1",
            "0.1",
        ),
        ("1.5", " 1.5 ", "0", "0"),
    ],
)
def test_the_gap_is_exact_and_the_bound_is_within(
    before: str, after: str, tolerance: str, gap: str | None
) -> None:
    expected = None if gap is None else Decimal(gap)

    assert tolerated_gap(before, after, Decimal(tolerance)) == expected
    assert tolerated_gap(after, before, Decimal(tolerance)) == expected


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("1,234", "1.234"),
        ("1,234", "1235"),
        ("2026-01-01", "2026-01-02"),
        ("10:30", "10:31"),
        ("abc", "abd"),
        ("", "0"),
        ("5%", "6%"),
        ("007", "7"),
        ("$5", "$6"),
        ("1E999999999", "1"),
    ],
)
def test_dates_texts_and_ambiguous_numbers_are_never_tolerated(
    before: str, after: str
) -> None:
    assert tolerated_gap(before, after, Decimal(1_000_000)) is None


# --- The columns named ---


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"ignore": ["nope"]}, "--ignore: column 'nope' is not in the header"),
        ({"tolerances": _tolerance(nope="1")}, "--tolerance: column 'nope' is not"),
        ({"ignore": ["id"], "key": "id"}, "'id' is the key column"),
        ({"tolerances": _tolerance(id="1"), "key": "id"}, "'id' is the key column"),
        ({"ignore": ["price"], "tolerances": _tolerance(price="1")}, "choose one"),
        ({"ignore": HEADER}, "Every column is ignored"),
    ],
)
def test_refuses_a_column_it_cannot_apply_before_any_reading(
    tmp_path: Path, options: dict[str, Any], message: str
) -> None:
    reference = _write(tmp_path / "a.csv", _rows(5))
    read: list[int] = []

    with pytest.raises(InputError, match=message):
        compare_csv(reference, reference, on_progress=read.append, **options)
    assert read == []


def test_files_must_still_have_the_ignored_columns(tmp_path: Path) -> None:
    reference = _write(tmp_path / "a.csv", _rows(5))
    other = _write(tmp_path / "b.csv", [r[:-1] for r in _rows(5)], HEADER[:-1])

    with pytest.raises(InputError):
        compare_csv(reference, other, ignore=["updated"])


# --- Ignored columns ---


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("key", [None, "id"])
def test_an_ignored_column_makes_no_difference_and_is_named(
    tmp_path: Path, method: str, key: str | None
) -> None:
    rows = _rows(60)
    changed = [[*row[:4], "2030-12-31"] for row in rows]
    changed[7][1] = "renamed"
    del changed[30]
    document = _document(
        _write(tmp_path / "a.csv", rows),
        _write(tmp_path / "b.csv", changed),
        key=key,
        method=method,
        ignore=["updated"],
    )

    item = document.compared[0]
    assert (item.rows.deleted, item.rows.modified, item.rows.added) == (1, 1, 0)
    assert item.rows.unchanged == 58
    assert item.values.different == 1
    assert item.values.compared == 59 * 4
    assert document.settings.ignored_columns == ["updated"]
    # Left out of the facts, never given with 0 difference.
    assert [entry.column for entry in item.columns] == HEADER[:-1]
    assert [e.column for e in document.across_files.columns] == HEADER[:-1]
    # Its values stay visible in the rows shown whole.
    assert document.columns == HEADER
    assert item.examples.deleted.rows[0].values == rows[30]


def test_rows_with_the_same_key_that_differ_by_an_ignored_column_are_exact_copies(
    tmp_path: Path,
) -> None:
    rows = _rows(5)
    path = _write(
        tmp_path / "a.csv",
        [*rows, [*rows[0][:4], "later"], [*rows[1][:3], "9", "later"]],
    )
    for method in METHODS:
        document = _document(path, path, key="id", method=method, ignore=["updated"])
        keys = document.reference.keys
        assert keys is not None
        assert (keys.exact_copies, keys.conflicts) == (1, 1)
        differences = keys.examples.conflicts[0].differences
        assert [entry.column for entry in differences] == ["price"]


def test_a_tolerance_does_not_make_two_rows_of_a_key_copies(tmp_path: Path) -> None:
    rows = _rows(3)
    path = _write(tmp_path / "a.csv", [*rows, [*rows[0][:2], "1.5", *rows[0][3:]]])
    document = _document(path, path, key="id", tolerances=_tolerance("1"))

    assert document.reference.keys is not None
    assert document.reference.keys.conflicts == 1


# --- The tolerance ---


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("key", [None, "id"])
def test_a_row_with_tolerated_gaps_only_is_unchanged_with_its_own_count(
    tmp_path: Path, method: str, key: str | None
) -> None:
    rows = _rows(40)
    changed = [row[:] for row in rows]
    changed[0][2] = "1.5"  # the same number
    changed[1][2] = "2.75"  # 0.25
    changed[2][2] = "4.00"  # 0.5, the bound
    changed[3][2] = "5.01"  # beyond
    changed[4][2], changed[4][3] = "5.6", "15.2"  # price is not within 0.01
    document = _document(
        _write(tmp_path / "a.csv", rows),
        _write(tmp_path / "b.csv", changed),
        key=key,
        method=method,
        tolerances=_tolerance("0.01", weight="0.5"),
    )

    item = document.compared[0]
    assert (item.rows.unchanged, item.rows.unchanged_tolerated) == (38, 3)
    assert item.rows.modified == 2
    assert (item.values.different, item.values.tolerated) == (2, 4)
    facts = {entry.column: entry for entry in item.columns}
    assert (facts["weight"].different, facts["weight"].tolerated) == (1, 4)
    assert facts["weight"].tolerance == "0.5"
    assert facts["weight"].largest_tolerated_gap == "0.5"
    assert (facts["price"].tolerance, facts["price"].tolerated) == ("0.01", 0)
    assert facts["price"].largest_tolerated_gap is None
    assert document.settings.tolerances.every == "0.01"
    assert document.settings.tolerances.columns[0].column == "weight"
    if key:
        assert facts["id"].tolerance is None
    # A modified row shows its differences alone.
    shown = {m.reference_record: m.changes for m in item.examples.modified.rows}
    assert [change.column for change in shown[5]] == ["price"]


def test_without_an_option_the_counts_are_those_of_the_texts(tmp_path: Path) -> None:
    changed = _rows(3)
    changed[0][2] = "1.5"
    document = _document(
        _write(tmp_path / "a.csv", _rows(3)), _write(tmp_path / "b.csv", changed)
    )

    item = document.compared[0]
    assert (item.values.different, item.values.tolerated) == (1, 0)
    assert document.settings.ignored_columns == []
    assert document.settings.tolerances.every is None
    assert document.settings.tolerances.columns == []


def test_rows_are_matched_by_order_on_their_texts(tmp_path: Path) -> None:
    """A row whose every value is only near the reference is not matched with it."""
    header = ["a", "b"]
    reference = _write(tmp_path / "a.csv", [["1.0", "2.0"]], header)
    compared = _write(tmp_path / "b.csv", [["1.1", "2.1"]], header)
    for method in METHODS:
        result = compare_csv(
            reference, compared, method=method, tolerances=_tolerance("1")
        )
        assert (result.deleted_rows, result.added_rows) == (1, 1)


# --- Since the start ---


@pytest.mark.parametrize(
    ("start", "compared", "near_at_start", "near_now", "status"),
    [
        ("10", "10", False, False, None),
        ("10", "10.1", False, True, None),
        ("10.1", "10", True, False, None),
        ("10.1", "10.2", True, True, None),
        ("10.1", "50", True, False, "new"),
        ("50", "10", False, False, "repaired"),
        ("50", "10.1", False, True, "repaired_within_tolerance"),
        ("50", "50", False, False, "untouched"),
        ("50", "51", False, False, "still_different"),
    ],
)
def test_the_status_of_a_value_follows_the_tolerance(
    start: str, compared: str, near_at_start: bool, near_now: bool, status: str | None
) -> None:
    found = status_of(
        "10",
        start,
        compared,
        "other_number",
        tolerated_at_start=near_at_start,
        tolerated_now=near_now,
    )

    assert found == status


def _near(before: str, after: str, limit: Decimal | None) -> bool:
    """A reading of the test files alone: a tolerance on plain decimal numbers."""
    try:
        return limit is not None and abs(Decimal(before) - Decimal(after)) <= limit
    except ArithmeticError:
        return False


def _files(folder: Path, seed: int) -> tuple[Path, Path, list[Path]]:
    """A reference, a starting file and two files made from it, with near values, far
    ones, texts, missing, added and repeated rows, out of order."""
    draw = random.Random(seed)
    good = _rows(300)

    def damage(rows: Rows, share: float) -> Rows:
        kept = [row[:] for row in rows if draw.random() > 0.05]
        for row in kept:
            for at in (1, 2, 3, 4):
                if draw.random() < share:
                    near = row[at]
                    if at in (2, 3) and near[:1].isdigit():
                        steps = ("0", "0.01", "0.1", "0.11", "5")
                        near = str(Decimal(near) + Decimal(draw.choice(steps)))
                    row[at] = draw.choice([near, near, near, "", "n/a"])
        kept += [[f"new{n}", "x", "1", "1", "z"] for n in range(draw.randint(1, 4))]
        kept += [draw.choice(kept)[:] for _ in range(4)]
        draw.shuffle(kept)
        return kept

    start = damage(good, 0.3)
    repaired = [good[int(r[0]) - 1] if r[0].isdigit() else r for r in start]
    near = [
        [*r[:2], str(Decimal(r[2]) + Decimal("0.1")), *r[3:]] if r[2] else r
        for r in repaired
    ]
    files = [
        damage(
            [draw.choice(three) for three in zip(start, repaired, near, strict=True)], x
        )
        for x in (0.15, 0.05)
    ]
    return (
        _write(folder / "ref.csv", [*good, good[4]]),
        _write(folder / "start.csv", start),
        [_write(folder / f"{at}.csv", rows) for at, rows in enumerate(files)],
    )


def _by_key(path: Path) -> dict[str, Row]:
    rows: dict[str, Row] = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        row = tuple(line.split(","))
        rows.setdefault(row[0], row)
    return rows


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("seed", range(4))
def test_every_method_gives_the_counts_of_a_plain_reading(
    tmp_path: Path, seed: int, method: str
) -> None:
    reference, start, files = _files(tmp_path, seed)
    limits = {
        "weight": Decimal("0.1"),
        "price": Decimal("0.01"),
        "name": Decimal("0.01"),
    }
    results = compare_files(
        reference,
        files,
        key="id",
        start=start,
        method=method,
        confirmed=True,
        ignore=["updated"],
        tolerances=_tolerance("0.01", weight="0.1"),
    )
    old, begun = _by_key(reference), _by_key(start)
    for path, result in zip(files, results, strict=True):
        new = _by_key(path)
        different, tolerated = Counter[str](), Counter[str]()
        rows, statuses = Counter[str](), Counter[str]()
        gaps: dict[str, Decimal] = {}
        for name, before in old.items():
            if name not in new:
                rows["deleted"] += 1
                continue
            kinds = set()
            for at, column in enumerate(HEADER[1:4], start=1):
                one, two = before[at], new[name][at]
                near = one != two and _near(one, two, limits[column])
                if near:
                    tolerated[column] += 1
                    kinds.add("near")
                    gap = abs(Decimal(one) - Decimal(two))
                    gaps[column] = max(gap, gaps.get(column, gap))
                elif one != two:
                    different[column] += 1
                    kinds.add("far")
                if name in begun:
                    first = begun[name][at]
                    right = first == one or _near(one, first, limits[column])
                    if right:
                        status = "new" if one != two and not near else ""
                    elif one == two:
                        status = "repaired"
                    elif near:
                        status = "repaired_within_tolerance"
                    else:
                        status = "untouched" if first == two else "still_different"
                    statuses[status] += 1
            rows["modified" if "far" in kinds else "unchanged"] += 1
            rows["near"] += kinds == {"near"}

        assert tolerated and rows["near"] and statuses["repaired_within_tolerance"]
        assert result.deleted_rows == rows["deleted"]
        assert result.modified_rows == rows["modified"]
        assert result.unchanged_rows == rows["unchanged"]
        assert result.tolerated_rows == rows["near"]
        found = {entry.column: entry for entry in result.column_differences}
        assert list(found) == HEADER[:4]
        for column in HEADER[1:4]:
            assert found[column].different == different[column]
            assert found[column].tolerated == tolerated[column]
            assert found[column].largest_tolerated_gap == gaps.get(column)
        _check_repairs(result, statuses)


def _check_repairs(result: CompareResult, statuses: Counter[str]) -> None:
    document = build_document(result)
    repair = document.compared[0].repair
    assert repair is not None
    values = repair.values
    assert values.repaired == statuses["repaired"]
    assert values.repaired_within_tolerance == statuses["repaired_within_tolerance"]
    assert values.untouched == statuses["untouched"]
    assert values.still_different == statuses["still_different"]
    assert values.new + values.reformatted == statuses["new"]
    # The differences of both comparisons are all accounted for.
    now = values.different_now + values.different_in_restored_rows
    assert now == document.compared[0].values.different
    assert document.start is not None
    before = values.different_at_start + values.different_in_lost_rows
    assert before == document.start.values.different
    assert [entry.column for entry in repair.columns] == HEADER[:4]


@pytest.mark.parametrize("seed", range(4))
def test_both_methods_by_order_agree_with_ignored_columns(
    tmp_path: Path, seed: int
) -> None:
    draw = random.Random(seed)
    rows = _rows(400)
    changed = [[*row[:4], str(draw.random())] for row in rows if draw.random() > 0.1]
    for row in changed:
        if draw.random() < 0.2:
            row[1] = "other"
        if draw.random() < 0.2:
            row[2] = str(Decimal(row[2]) + Decimal("0.1"))
    reference = _write(tmp_path / "a.csv", rows)
    compared = _write(tmp_path / "b.csv", changed)
    counts = []
    for method in METHODS:
        found = compare_csv(
            reference,
            compared,
            method=method,
            ignore=["updated"],
            tolerances=_tolerance(weight="0.1"),
        )
        counts.append((found.deleted_rows, found.modified_rows, found.added_rows))
        counts.append(
            (found.tolerated_rows, found.tolerated_values, found.changed_values)
        )
    assert counts[:2] == counts[2:]
    assert counts[0] == (400 - len(changed), sum(r[1] == "other" for r in changed), 0)


def test_by_order_a_column_that_always_changes_no_longer_hides_the_rows(
    tmp_path: Path,
) -> None:
    header = ["name", "updated"]
    reference = _write(tmp_path / "a.csv", [[f"n{n}", "1"] for n in range(50)], header)
    compared = _write(
        tmp_path / "b.csv", [[f"n{n}", "2"] for n in range(5, 50)], header
    )
    for method in METHODS:
        found = compare_csv(reference, compared, method=method, ignore=["updated"])
        assert (found.deleted_rows, found.modified_rows, found.added_rows) == (5, 0, 0)


# --- The pages ---


def _every_page(document: CompareDocument) -> dict[str, str]:
    return {
        "main": render_compare_page(document, detail_links(document, "pages")),
        **dict(render_detail_pages(document, "../main.html")),
    }


@pytest.mark.parametrize("count", [1, 2])
def test_every_page_tells_the_ignored_columns_and_the_tolerances(
    tmp_path: Path, count: int
) -> None:
    reference, start, files = _files(tmp_path, 1)
    document = _document(
        reference,
        *files[:count],
        key="id",
        start=start,
        ignore=["name"],
        tolerances=_tolerance("0.01", weight="0.1"),
    )
    pages = _every_page(document)

    for name, html in pages.items():
        assert "1 ignored column: <code>name</code>" in html, name
        assert "0.1 for <code>weight</code>, 0.01 for the other columns" in html, name
    main = pages["main"]
    assert "Values within the tolerance" in main
    assert "Repaired within tolerance" in main
    assert 'name <small class="muted">(ignored)</small>' in main
    # A page keeps the number of its column in the files, whatever is ignored.
    assert "col-03-weight.html" in pages
    assert not any("name" in page for page in pages)
    for entry in detail_links(document, "pages").columns.values():
        assert entry.removeprefix("pages/") in pages


def test_a_column_with_tolerated_gaps_only_is_not_said_to_be_the_same(
    tmp_path: Path,
) -> None:
    changed = _rows(5)
    changed[0][2] = "1.6"
    changed[1][1] = "other"
    document = _document(
        _write(tmp_path / "a.csv", _rows(5)),
        _write(tmp_path / "b.csv", changed),
        tolerances=_tolerance("0.1"),
    )
    html = render_compare_page(document)

    assert "No difference in 3 columns" in html
    assert "<code>weight</code>" not in html


def test_the_pages_say_nothing_of_the_options_when_they_are_not_given(
    tmp_path: Path,
) -> None:
    reference, start, files = _files(tmp_path, 1)
    pages = _every_page(_document(reference, *files, key="id", start=start))

    for name, html in pages.items():
        assert "within the tolerance" not in html.lower(), name
        assert "ignored" not in html, name


# --- The command ---


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


@pytest.mark.parametrize("count", [1, 2])
def test_command_prints_and_writes_what_it_leaves_out(
    tmp_path: Path, count: int
) -> None:
    reference, start, files = _files(tmp_path, 2)
    output = tmp_path / "out.json"
    result = _run(
        *(reference, *files[:count], "-o", output, "--key", "id", "--start", start),
        *("--ignore", "name", "--ignore", "updated"),
        *("--tolerance", "0.01", "--tolerance", "weight=0.10"),
    )

    assert result.exit_code == 0, result.output
    assert "Ignored      name, updated" in result.output
    assert "Tolerance    0.1 for weight, 0.01 for the other columns" in result.output
    assert "Values within the tolerance by column" in result.output
    assert "Repaired within tolerance" in result.output
    settings = json.loads(output.read_text(encoding="utf-8"))["settings"]
    assert settings["ignored_columns"] == ["name", "updated"]
    assert settings["tolerances"] == {
        "every": "0.01",
        "columns": [{"column": "weight", "tolerance": "0.1"}],
    }


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        (["--ignore", "nope"], 4),
        (["--tolerance", "nope=1"], 4),
        (["--tolerance", "1%"], 2),
        (["--tolerance", "1", "--tolerance", "2"], 2),
        (["--columns", "--ignore", "name"], 2),
        (["--columns", "--tolerance", "1"], 2),
    ],
)
def test_command_refuses_a_wrong_option_and_writes_nothing(
    tmp_path: Path, arguments: list[str], code: int
) -> None:
    reference = _write(tmp_path / "a.csv", _rows(3))
    compared = _write(tmp_path / "b.csv", _rows(3))
    result = _run(reference, compared, *arguments)

    assert result.exit_code == code, result.output
    assert sorted(path.name for path in tmp_path.iterdir()) == ["a.csv", "b.csv"]
