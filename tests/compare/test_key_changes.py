# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The probable changes of keys (``probable_key_changes``): how the deleted and the added
rows are paired, what stays undecided, and how the report says it."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from tabalyst.cli import app
from tabalyst.cli.compare import _Progress
from tabalyst.compare import (
    CompareDocument,
    Tolerances,
    build_document,
    compare_files,
    detail_links,
    parse_tolerances,
    render_compare_page,
    render_detail_pages,
    render_text,
)
from tabalyst.compare.document import ProbableKeyChanges
from tabalyst.compare.keychanges import (
    MAX_NEAR_ROWS,
    KeyChangeFinder,
    KeyChanges,
    rewritten,
)
from tabalyst.compare.rules import Rules

METHODS = ("memory", "stream")
HEADER = ["id", "name", "city", "price"]
Row = tuple[str, ...]


def _write(path: Path, rows: list[Row], header: list[str] = HEADER) -> Path:
    lines = [",".join(row) for row in [tuple(header), *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _document(
    folder: Path, old: list[Row], *files: list[Row], **options: Any
) -> CompareDocument:
    reference = _write(folder / "ref.csv", old)
    compared = [
        _write(folder / f"new{at}.csv", rows) for at, rows in enumerate(files, start=1)
    ]
    options = {"key": "id"} | options
    return build_document(*compare_files(reference, compared, **options))


def _changes(document: CompareDocument) -> ProbableKeyChanges:
    found = document.compared[0].probable_key_changes
    assert found is not None
    return found


def _pairs(changes: ProbableKeyChanges) -> list[tuple[str, str, bool, bool]]:
    return [
        (e.before, e.after, e.same_content, e.rewritten_key) for e in changes.examples
    ]


OLD: list[Row] = [
    ("001", "Ann", "Paris", "10"),
    ("002", "Bob", "Lyon", "20"),
    ("AB3", "Cyd", "Nice", "30"),
    ("AB4", "Dan", "Metz", "40"),
    ("AB5", "Eve", "Lille", "50"),
]
NEW: list[Row] = [
    ("1", "Ann", "Paris", "10"),  # rewritten, same content
    ("X9", "Bob", "Lyon", "20"),  # replaced, same content
    ("ab 3", "Cyd", "Nice", "31"),  # rewritten, another content
    ("ZZ", "Dan", "Metz", "41"),  # replaced, another content: not found
    ("AB5", "Eve", "Lille", "50"),
]


@pytest.mark.parametrize("method", METHODS)
def test_each_clue_finds_its_key_changes(tmp_path: Path, method: str) -> None:
    document = _document(tmp_path, OLD, NEW, method=method)
    item = document.compared[0]
    changes = _changes(document)
    assert _pairs(changes) == [
        ("001", "1", True, True),
        ("002", "X9", True, False),
        ("AB3", "ab 3", False, True),
    ]
    assert (changes.pairs, changes.same_content) == (3, 2)
    assert (changes.rewritten_key, changes.both) == (2, 1)
    assert (changes.undecided_deleted, changes.undecided_added) == (0, 0)
    assert (changes.deleted_share, changes.added_share) == (0.75, 0.75)
    assert changes.natures[0].count == 1
    # No count of the comparison changes.
    assert (item.rows.deleted, item.rows.added, item.rows.matched) == (4, 4, 1)
    notice = next(n for n in item.notices if n.code == "keys_probably_changed")
    assert notice.rows == 3


def test_rows_matched_by_order_have_no_key_change(tmp_path: Path) -> None:
    item = _document(tmp_path, OLD, NEW, key=None).compared[0]
    assert item.probable_key_changes is None


def test_without_deleted_or_added_rows_nothing_is_found(tmp_path: Path) -> None:
    changes = _changes(_document(tmp_path, OLD, OLD[1:]))
    assert changes == ProbableKeyChanges(
        pairs=0,
        deleted_share=0,
        added_share=None,
        same_content=0,
        rewritten_key=0,
        both=0,
        undecided_deleted=0,
        undecided_added=0,
        natures=[],
        examples=[],
    )


@pytest.mark.parametrize("method", METHODS)
def test_a_row_with_two_candidates_is_undecided(tmp_path: Path, method: str) -> None:
    old = [("A", "Ann", "Paris", "10"), ("K", "Kim", "Brest", "1")]
    new = [
        ("B", "Ann", "Paris", "10"),
        ("C", "Ann", "Paris", "10"),
        ("K", "Kim", "Brest", "1"),
    ]
    changes = _changes(_document(tmp_path, old, new, method=method))
    assert changes.pairs == 0
    assert (changes.undecided_deleted, changes.undecided_added) == (1, 2)


def test_two_clues_that_disagree_give_no_pair(tmp_path: Path) -> None:
    old = [("01", "Ann", "Paris", "10")]
    new = [("X", "Ann", "Paris", "10"), ("1", "Zoe", "Rome", "99")]
    changes = _changes(_document(tmp_path, old, new))
    assert changes.pairs == 0
    assert (changes.undecided_deleted, changes.undecided_added) == (1, 2)


def test_a_clue_settles_what_the_other_one_cannot(tmp_path: Path) -> None:
    old = [("01", "Ann", "Paris", "10"), ("02", "Ann", "Paris", "10")]
    new = [("1", "Ann", "Paris", "10"), ("2", "Ann", "Paris", "10")]
    changes = _changes(_document(tmp_path, old, new))
    assert _pairs(changes) == [("01", "1", False, True), ("02", "2", False, True)]
    assert (changes.undecided_deleted, changes.undecided_added) == (0, 0)


def test_a_content_with_one_filled_value_is_no_clue(tmp_path: Path) -> None:
    old = [("A", "Ann", "", ""), ("B", "Bob", "Lyon", "")]
    new = [("X", "Ann", "", ""), ("Y", "Bob", "Lyon", "")]
    changes = _changes(_document(tmp_path, old, new))
    assert _pairs(changes) == [("B", "Y", True, False)]


def test_the_ignored_columns_and_the_tolerance_apply(tmp_path: Path) -> None:
    old = [("A", "Ann", "Paris", "10.00")]
    new = [("X", "Ann", "Rome", "10.01")]
    assert _changes(_document(tmp_path, old, new)).pairs == 0
    options = {"ignore": ["city"], "tolerances": parse_tolerances(["price=0.01"])}
    changes = _changes(_document(tmp_path, old, new, **options))
    assert _pairs(changes) == [("A", "X", True, False)]
    options["tolerances"] = parse_tolerances(["price=0.009"])
    assert _changes(_document(tmp_path, old, new, **options)).pairs == 0


@pytest.mark.parametrize(
    ("key", "plain"),
    [
        ("0012", "12"),
        (" 1 2 ", "12"),
        ("Ab-7", "ab-7"),
        ("000", "0"),
        ("0", "0"),
        ("", None),
        ("  ", None),
    ],
)
def test_a_key_is_read_without_its_spaces_case_and_zeros(
    key: str, plain: str | None
) -> None:
    assert rewritten(key) == plain


def _find(
    rules: Rules, old: list[Row], new: list[Row], folder: Path, budget: int
) -> tuple[KeyChanges, bool]:
    finder = KeyChangeFinder(rules, 0, 10_000, budget, folder)
    try:
        for at, row in new:
            finder.add(at, row)  # type: ignore[arg-type]
        for at, row in old:
            finder.delete(at, row)  # type: ignore[arg-type]
        return finder.result(), finder.on_disk
    finally:
        finder.close()


def _by_hand(rules: Rules, old: list[Row], new: list[Row]) -> dict[str, Any]:
    """Every deleted row against every added one."""

    def alike(one: Row, other: Row) -> bool:
        filled = [sum(bool(v.strip()) for v in row[1:]) for row in (one, other)]
        return min(filled) >= 2 and not any(
            rules.differs(at, one[at], other[at]) for at in range(1, len(one))
        )

    found = [
        {
            (a, b)
            for a, one in enumerate(old)
            for b, two in enumerate(new)
            if test(one, two)
        }
        for test in (
            alike,
            lambda one, two: rewritten(one[0]) == rewritten(two[0]) is not None,
        )
    ]
    alone = [
        {
            (a, b)
            for a, b in links
            if sum(x == a for x, _ in links) == sum(y == b for _, y in links) == 1
        }
        for links in found
    ]
    every = alone[0] | alone[1]
    kept = {
        (a, b)
        for a, b in every
        if sum(x == a for x, _ in every) == sum(y == b for _, y in every) == 1
    }
    links = found[0] | found[1]
    return {
        "pairs": {
            (a + 1, b + 1, (a, b) in alone[0], (a, b) in alone[1]) for a, b in kept
        },
        "deleted": len({a for a, _ in links} - {a for a, _ in kept}),
        "added": len({b for _, b in links} - {b for _, b in kept}),
    }


@pytest.mark.parametrize("tolerance", [None, "0.02"])
def test_the_pairs_are_those_of_a_direct_search(
    tmp_path: Path, tolerance: str | None
) -> None:
    chance = random.Random(3)
    tolerances = Tolerances() if tolerance is None else parse_tolerances([tolerance])
    rules = Rules(tuple(HEADER), key="id", tolerances=tolerances)
    alone = 0
    for _ in range(150):

        def row() -> Row:
            key = chance.choice(["", "0", "00", " "]) + str(chance.randrange(1, 60))
            price = f"{chance.randrange(300) / 100:.2f}"
            return (
                key,
                chance.choice(["a", "b", ""]),
                chance.choice(["c", "d", "1.00", "1.01"]),
                chance.choice([price, price, price, "", "n/a"]),
            )

        old, new = ([row() for _ in range(chance.randrange(1, 25))] for _ in range(2))
        expected = _by_hand(rules, old, new)
        for budget in (10**9, 1):
            numbered = [list(enumerate(rows)) for rows in (old, new)]
            for rows in numbered:
                chance.shuffle(rows)
            changes, on_disk = _find(rules, *numbered, tmp_path, budget)  # type: ignore[arg-type]
            assert on_disk == (budget == 1)
            assert {
                (e.reference_record, e.compared_record, e.same_content, e.rewritten_key)
                for e in changes.examples
            } == expected["pairs"]
            assert changes.pairs == len(expected["pairs"])
            assert changes.undecided_deleted == expected["deleted"]
            assert changes.undecided_added == expected["added"]
        alone += changes.pairs
    assert alone > 100
    assert not list(tmp_path.iterdir())


def test_many_rows_alike_are_undecided(tmp_path: Path) -> None:
    size = MAX_NEAR_ROWS + 10
    old = [(f"A{at}", "same", "same", "1") for at in range(size)]
    new = [(f"B{at}", "same", "same", "1") for at in range(size)]
    changes = _changes(_document(tmp_path, old, new))
    assert changes.pairs == 0
    assert (changes.undecided_deleted, changes.undecided_added) == (size, size)
    # Rows alike among the added ones only have no deleted row that fits.
    changes = _changes(_document(tmp_path, [("A", "x", "y", "1")], new))
    assert (changes.pairs, changes.undecided_added) == (0, 0)


@pytest.mark.parametrize("budget", [1, 1024])
def test_every_method_and_budget_finds_the_same(tmp_path: Path, budget: int) -> None:
    chance = random.Random(8)
    old, new = [], []
    for at in range(4000):
        row = (f"{at:06d}", f"n{at}", f"c{at % 7}", str(at / 4))
        old.append(row)
        key = chance.choice([row[0], row[0], row[0], str(at), f"N{at}"])
        new.append((key, *row[1:]))
    chance.shuffle(new)
    whole = _document(tmp_path, old, new, method="memory", max_examples=30)
    read = _document(
        tmp_path, old, new, method="stream", max_examples=30, memory_budget_mb=budget
    )
    assert _changes(whole) == _changes(read)
    assert _changes(whole).pairs == whole.compared[0].rows.deleted


def test_each_compared_file_has_its_own_key_changes(tmp_path: Path) -> None:
    document = _document(tmp_path, OLD, NEW, OLD)
    found = [item.probable_key_changes for item in document.compared]
    assert [entry.pairs if entry else None for entry in found] == [3, 0]
    page = render_compare_page(document)
    assert 'id="key-changes-1"' in page
    assert 'id="key-changes-2"' not in page
    assert 'href="#key-changes-1"' in page
    rows = dict(render_detail_pages(document, "main.html"))["rows.html"]
    assert 'data-kind="key-changes"' in rows


def test_the_page_shows_the_key_changes_and_the_undecided_rows(tmp_path: Path) -> None:
    old = [*OLD, ("P", "Pat", "Caen", "7")]
    new = [*NEW, ("Q", "Pat", "Caen", "7"), ("R", "Pat", "Caen", "7")]
    document = _document(tmp_path, old, new)
    page = render_compare_page(document, detail_links(document, "out"))
    assert 'id="key-changes"' in page
    assert 'see <a href="#key-changes">' in page
    assert "Undecided: 1 deleted and 2 added rows" in page
    french = render_compare_page(document, language="fr")
    assert "Clés probablement modifiées" in french
    assert "Non départagées" in french
    text = render_text(
        compare_files(tmp_path / "ref.csv", [tmp_path / "new1.csv"], key="id"),
        ["new1.csv"],
    )
    assert "Probable key changes, counted above as deleted and added" in text
    assert "Undecided added rows" in text


def test_the_summary_gives_the_rule_of_half_the_values_by_order_only(
    tmp_path: Path,
) -> None:
    rule = "of its values are unchanged; below that, it is counted as added"
    by_key = render_compare_page(_document(tmp_path, OLD, OLD))
    assert rule not in by_key
    assert "Two rows with the same key are always matched" in by_key
    by_order = render_compare_page(_document(tmp_path, OLD, OLD, key=None))
    assert f"at least 50% {rule}" in by_order


def test_the_command_warns_of_the_probable_key_changes(tmp_path: Path) -> None:
    reference = _write(tmp_path / "ref.csv", OLD)
    compared = _write(tmp_path / "new.csv", NEW)
    arguments = ["compare", str(reference), str(compared), "--key", "id"]
    result = CliRunner().invoke(app, [*arguments, "-o", str(tmp_path / "o.json")])
    assert "was probably changed: 3 in new.csv" in " ".join(result.output.split())
    same = [*arguments[:2], str(reference), "--key", "id", "--force"]
    result = CliRunner().invoke(app, [*same, "-o", str(tmp_path / "o.json")])
    assert "probably changed" not in result.output


# The progress ---------------------------------------------------------------------


@pytest.mark.parametrize("method", METHODS)
def test_the_search_tells_its_progress_for_each_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, method: Any
) -> None:
    monkeypatch.setattr("tabalyst.compare.keychanges.PROGRESS_STEPS", 5)
    reference = _write(tmp_path / "ref.csv", OLD)
    start = _write(tmp_path / "start.csv", NEW)
    files = [_write(tmp_path / "same.csv", OLD), _write(tmp_path / "new.csv", NEW)]
    seen: list[tuple[int, int]] = []

    compare_files(
        reference,
        files,
        key="id",
        start=start,
        method=method,
        on_key_search=lambda position, percent: seen.append((position, percent)),
    )

    # The first file has every key of the reference: nothing is searched.
    assert {position for position, _ in seen} == {-1, 1}
    for position in (-1, 1):
        shares = [percent for at, percent in seen if at == position]
        assert len(shares) > 2
        assert shares == sorted(shares)
        assert shares[-1] == 100
        assert all(percent < 100 for percent in shares[:-1])


def test_rows_without_a_clue_count_in_the_progress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tabalyst.compare.keychanges.PROGRESS_STEPS", 1)
    seen: list[int] = []
    finder = KeyChangeFinder(
        Rules(("id", "name", "city"), key="id"),
        0,
        10,
        1 << 20,
        rows=4,
        on_progress=seen.append,
    )
    finder.add(0, ("", "Ann", ""))  # neither a key nor enough values: no clue
    finder.add(1, ("X", "Bob", "Lyon"))
    finder.delete(0, ("Y", "Cyd", "Nice"))  # like no added row: not stored
    finder.delete(1, ("Z", "Bob", "Lyon"))
    assert seen == [25, 33, 58, 66]
    assert finder.result().pairs == 1
    finder.close()
    assert seen == sorted(seen)
    assert seen[-1] == 100


def test_a_short_search_has_no_progress(tmp_path: Path) -> None:
    seen: list[int] = []
    document = _document(
        tmp_path, OLD, NEW, on_key_search=lambda _, percent: seen.append(percent)
    )
    assert _changes(document).pairs == 3
    assert seen == []


def test_the_terminal_shows_the_search_on_a_line_of_its_own(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stderr.isatty", lambda: True)
    progress = _Progress(["A", "B"])
    progress.show(0, 100_000)
    progress.show(0, 200_000)
    progress.show_key_search(0, 40)
    progress.show_key_search(0, 100)
    progress.show(1, 100_000)
    progress.done()
    assert capsys.readouterr().err.replace("\r", "|") == (
        "|A: Compared 100,000 rows|A: Compared 200,000 rows\n"
        "|A: Searching for changed keys 40%|A: Searching for changed keys 100%\n"
        "|B: Compared 100,000 rows\n"
    )


def test_nothing_is_shown_outside_a_terminal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stderr.isatty", lambda: False)
    progress = _Progress(["A"])
    progress.show_key_search(0, 40)
    progress.done()
    assert capsys.readouterr().err == ""
