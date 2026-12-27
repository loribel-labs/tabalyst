# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""A starting file (``--start``): what became of its differences, counted apart for the
rows and for the values, and checked against a plain count of the three files."""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    CompareDocument,
    budget,
    build_document,
    compare_columns,
    compare_files,
    mixed_dates_warning,
    render_columns_page,
    render_compare_page,
    render_detail_pages,
)
from tabalyst.compare.engine import StructureMismatchError, plan_method
from tabalyst.compare.natures import nature_of
from tabalyst.compare.result import status_of
from tabalyst.errors import InputError

HEADER = ["id", "city", "amount", "note"]
Rows = list[list[str]]


def _write(path: Path, rows: Rows, header: list[str] = HEADER) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [",".join(row) for row in [header, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _scenario(folder: Path) -> tuple[Path, Path, list[Path]]:
    """Rows lost, restored, added and repeated in every combination of the files."""
    draw = random.Random(4)
    good = [
        [str(n), ("Laval", "Québec")[n % 2], f"{n}.50", f"n{n}"] for n in range(1, 301)
    ]
    start = [row[:] for row in good if not 40 <= int(row[0]) < 60]
    for row in start:
        if draw.random() < 0.4:
            row[1] = row[1].upper()
        if draw.random() < 0.3:
            row[2] = draw.choice(["", row[2][:-1], "7"])
    start += [["900", "x", "1", "a"], ["901", "y", "1", "a"], ["901", "z", "1", "a"]]
    truth = {row[0]: row for row in good}
    files = []
    for name, share in (("a", 0.8), ("b", 0.3)):
        rows = [row[:] for row in start if draw.random() > 0.05]
        rows += [row[:] for row in good if 40 <= int(row[0]) < 50]
        for row in rows:
            for column in (1, 2, 3):
                if draw.random() < share:
                    row[column] = truth.get(row[0], row)[column]
                elif draw.random() < 0.2:
                    row[column] = draw.choice(["Lval", "8", ""])
        rows += [["902", "w", "1", "a"], rows[5][:], [rows[6][0], "again", "", ""]]
        draw.shuffle(rows)
        files.append(_write(folder / f"{name}.csv", rows))
    reference = _write(folder / "ref.csv", [*good, ["3", "again", "1", "a"]])
    return reference, _write(folder / "start.csv", start), files


def _first_rows(path: Path) -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        row = line.split(",")
        rows.setdefault(row[0], row)
    return rows


def _repeats(path: Path) -> Counter[str]:
    """How many later rows repeat each key."""
    keys = Counter(line.split(",")[0] for line in path.read_text("utf-8").split()[1:])
    return Counter({key: count - 1 for key, count in keys.items() if count > 1})


def _document(folder: Path, **options: Any) -> CompareDocument:
    reference, start, files = _scenario(folder)
    return build_document(
        *compare_files(reference, files, key="id", start=start, **options)
    )


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def _small(folder: Path) -> tuple[Path, Path, Path]:
    """One value of each status, one lost row and one restored row."""
    return (
        _write(
            folder / "ref.csv",
            [[str(n), "Laval", "1", "ok"] for n in range(1, 7)],
        ),
        _write(
            folder / "start.csv",
            [[str(n), "LAVAL" if n < 4 else "Laval", "1", "ok"] for n in range(1, 6)],
        ),
        _write(
            folder / "new.csv",
            [
                ["1", "Laval", "1", "ok"],
                ["2", "LAVAL", "1", "ok"],
                ["3", "Lval", "1", "ok"],
                ["4", "Lavall", "1", "ok"],
                ["6", "Laval", "2", "ok"],
            ],
        ),
    )


# The counts -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reference", "start", "compared", "status"),
    [
        ("Laval", "LAVAL", "Laval", "repaired"),
        ("Laval", "LAVAL", "LAVAL", "untouched"),
        ("Laval", "LAVAL", "Lval", "still_different"),
        ("Laval", "Laval", "Lavall", "new"),
        ("2026-04-13", "2026-04-13", "13/04/2026", "reformatted"),
        ("2026-04-03", "2026-04-03", "03/04/2026", "new"),
        ("2026-04-13", "", "13/04/2026", "still_different"),
        ("Laval", "Laval", "Laval", None),
    ],
)
def test_a_value_has_the_status_its_three_values_give(
    reference: str, start: str, compared: str, status: str | None
) -> None:
    nature = None if compared == reference else nature_of(reference, compared)
    assert status_of(reference, start, compared, nature) == status


@pytest.mark.parametrize("storage", ["whole", "memory", "disk"])
def test_the_counts_are_those_of_a_plain_count_of_the_three_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, storage: str
) -> None:
    if storage == "memory":
        monkeypatch.setattr(budget, "BASE_BYTES", 0)
    method, size = ("memory", 1024) if storage == "whole" else ("stream", 1)
    document = _document(tmp_path, method=method, memory_budget_mb=size)
    assert document.compared[0].reading.key_index == (
        None if storage == "whole" else storage
    )

    old, begun = _first_rows(tmp_path / "ref.csv"), _first_rows(tmp_path / "start.csv")
    for item in document.compared:
        new = _first_rows(tmp_path / item.file.name)
        assert item.repair is not None
        rows, values = item.repair.rows, item.repair.values
        assert rows.in_all == len(old.keys() & begun.keys() & new.keys())
        assert rows.lost == len((old.keys() & begun.keys()) - new.keys())
        assert rows.restored == len((old.keys() & new.keys()) - begun.keys())
        assert rows.still_missing == len(old.keys() - begun.keys() - new.keys())
        assert rows.added_kept == len((begun.keys() & new.keys()) - old.keys())
        assert rows.added_removed == len(begun.keys() - old.keys() - new.keys())
        assert rows.added_new == len(new.keys() - old.keys() - begun.keys())
        assert min(rows.lost, rows.restored, rows.still_missing, rows.added_kept) > 0

        found: Counter[tuple[str, str, str]] = Counter()
        for key in old.keys() & begun.keys() & new.keys():
            for name, *three in zip(HEADER, old[key], begun[key], new[key]):
                changed = (
                    None if three[2] == three[0] else nature_of(three[0], three[2])
                )
                status = status_of(*three, changed)
                if status:
                    other = three[2] if status == "new" else three[1]
                    found[name, status, nature_of(three[0], other)] += 1
        counted = {
            (column.column, status, entry.nature): count
            for column in item.repair.columns
            for entry in column.natures
            for status in ("repaired", "untouched", "still_different")
            if (count := getattr(entry, status))
        } | {
            (column.column, "new", entry.nature): entry.count
            for column in item.repair.columns
            for entry in column.new_natures
        }
        assert counted == found
        assert values.repaired == sum(n for k, n in found.items() if k[1] == "repaired")
        assert values.new == sum(n for k, n in found.items() if k[1] == "new")

        emptied = [
            begun[key][at] == old[key][at]
            for key in old.keys() & begun.keys() & new.keys()
            for at in range(len(HEADER))
            if old[key][at] and begun[key][at] and not new[key][at]
        ]
        assert (values.new_emptied, values.still_different_emptied) == (
            sum(emptied),
            len(emptied) - sum(emptied),
        )
        assert values.emptied == len(emptied) > 0

        repeated = [_repeats(tmp_path / name) for name in ("ref.csv", "start.csv")]
        now = _repeats(tmp_path / item.file.name)
        extra = repeated[1] - repeated[0]
        kept = extra & (now - repeated[0])
        assert rows.duplicates_at_start == extra.total()
        assert rows.duplicates_kept == kept.total()
        assert rows.duplicates_removed == (extra - kept).total()
        assert rows.duplicates_new == (now - repeated[0] - kept).total()


def test_every_method_gives_the_same_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def results(**options: Any) -> dict[str, Any]:
        document = _document(tmp_path, **options).model_dump()
        for item in (document["start"], *document["compared"]):
            del item["reading"]
        del document["settings"]
        return document

    whole = results(method="memory")
    assert results(method="stream", memory_budget_mb=1) == whole
    monkeypatch.setattr(budget, "BASE_BYTES", 0)
    assert results(method="stream", memory_budget_mb=64) == whole


def test_every_share_is_given_with_the_counts_that_prove_it(tmp_path: Path) -> None:
    document = _document(tmp_path)
    assert document.start is not None
    for item in document.compared:
        assert item.repair is not None
        rows, values = item.repair.rows, item.repair.values
        assert rows.matched_at_start == rows.in_all + rows.lost
        assert rows.matched_at_start == document.start.rows.matched
        assert rows.missing_at_start == rows.restored + rows.still_missing
        assert rows.missing_at_start == document.start.rows.deleted
        assert rows.added_at_start == rows.added_kept + rows.added_removed
        assert item.rows.deleted == rows.lost + rows.still_missing
        assert item.rows.added == rows.added_kept + rows.added_new
        assert item.rows.matched == rows.in_all + rows.restored
        assert values.checked == rows.in_all * len(HEADER)
        assert values.checked == values.different_at_start + values.correct_at_start
        assert (
            values.different_now
            == values.untouched
            + values.still_different
            + values.new
            + values.reformatted
        )
        assert (
            item.values.different
            == values.different_now + values.different_in_restored_rows
        )
        assert (
            document.start.values.different
            == values.different_at_start + values.different_in_lost_rows
        )
        for counts in (values, *item.repair.natures, *item.repair.columns):
            whole = counts.different_at_start
            assert whole == counts.repaired + counts.untouched + counts.still_different
            assert counts.repaired_share == (counts.repaired / whole if whole else None)
        for parts in (item.repair.natures, item.repair.columns):
            assert sum(p.repaired for p in parts) == values.repaired
            assert sum(p.different_at_start for p in parts) == values.different_at_start


@pytest.mark.parametrize("method", ["memory", "stream"])
def test_duplicates_are_those_the_reference_does_not_have(
    tmp_path: Path, method: Any
) -> None:
    def rows(keys: str) -> Rows:
        return [[key, "Laval", "1", "ok"] for key in keys]

    reference = _write(tmp_path / "ref.csv", rows("aabcd"))
    start = _write(tmp_path / "start.csv", rows("aaabbbccd"))
    compared = _write(tmp_path / "new.csv", rows("aabbcddd"))

    (result,) = compare_files(
        reference, [compared], key="id", start=start, method=method
    )
    repair = build_document(result).compared[0].repair

    # At the start: one a, two b, one c too many. Now: one b, and two d that are new.
    assert repair is not None
    assert repair.rows.duplicates_at_start == 4
    assert repair.rows.duplicates_removed == 3
    assert repair.rows.duplicates_kept == 1
    assert repair.rows.duplicates_new == 2
    assert repair.rows.duplicates_removed_share == 0.75
    assert (repair.rows.start_repeated, repair.rows.compared_repeated) == (5, 4)


def _dates(folder: Path) -> tuple[Path, Path, Path]:
    """Twelve right dates, written day first by the compared file, and one it breaks."""
    days = [f"2026-04-{n:02d}" for n in range(7, 19)]
    good = [[str(n), "Laval", day, "ok"] for n, day in enumerate(days)]
    now = [[a, b, "/".join(reversed(day.split("-"))), d] for a, b, day, d in good]
    now[-1][2] = "01/01/1999"
    return (
        _write(folder / "ref.csv", good),
        _write(folder / "start.csv", good),
        _write(folder / "new.csv", now),
    )


@pytest.mark.parametrize("method", ["memory", "stream"])
def test_reformatted_dates_are_apart_from_the_new_differences(
    tmp_path: Path, method: Any
) -> None:
    reference, start, compared = _dates(tmp_path)

    def values(date_order: Any) -> tuple[int, int, int, list[tuple[str, int]]]:
        (result,) = compare_files(
            reference,
            [compared],
            key="id",
            start=start,
            method=method,
            date_order=date_order,
        )
        document = build_document(result)
        assert document.settings.date_order == date_order
        item = document.compared[0]
        assert item.repair is not None
        found = item.repair.values
        notices = [(n.code, n.values or 0) for n in item.notices]
        assert found.different_now == item.values.different == 12
        return found.new, found.reformatted, found.different_at_start, notices

    # 7 to 12 April read in two ways, 7 April included; 13 to 17 April in one.
    assert values(None) == (7, 5, 0, [("dates_ambiguous", 6)])
    assert values("dmy") == (1, 11, 0, [])
    assert values("mdy") == (7, 5, 0, [])


def test_an_unknown_date_order_is_refused(tmp_path: Path) -> None:
    reference, start, compared = _dates(tmp_path)
    order: Any = "ymd"

    with pytest.raises(InputError, match="Unknown date order"):
        compare_files(reference, [compared], key="id", start=start, date_order=order)


def test_the_modified_rows_have_examples_of_every_status(tmp_path: Path) -> None:
    good = [[str(n), "Laval", "1", "ok"] for n in range(100)]
    reference = _write(tmp_path / "ref.csv", good)
    start = [
        [*row[:1], "Lval", *row[2:]] if n < 90 else row for n, row in enumerate(good)
    ]
    now = [[*row[:1], "Lval", *row[2:]] for row in good]

    (result,) = compare_files(
        reference,
        [_write(tmp_path / "new.csv", now)],
        key="id",
        start=_write(tmp_path / "start.csv", start),
        max_examples=4,
    )

    rows = build_document(result).compared[0].examples.modified.rows
    assert [row.changes[0].status for row in rows] == ["untouched"] * 2 + ["new"] * 2


def test_a_missing_row_is_never_counted_as_altered_values(tmp_path: Path) -> None:
    good = [[str(n), "Laval", "1", "ok"] for n in range(1, 11)]
    reference = _write(tmp_path / "ref.csv", good)
    start = _write(tmp_path / "start.csv", good[:8])
    compared = _write(tmp_path / "new.csv", good[2:9])

    (result,) = compare_files(reference, [compared], key="id", start=start)
    repair = build_document(result).compared[0].repair

    assert repair is not None
    assert repair.values.different_at_start == repair.values.new == 0
    assert repair.values.repaired_share is None
    assert (repair.rows.lost, repair.rows.restored, repair.rows.still_missing) == (
        2,
        1,
        1,
    )


def test_examples_show_the_three_values_and_their_records(tmp_path: Path) -> None:
    reference, start, compared = _small(tmp_path)
    (result,) = compare_files(reference, [compared], key="id", start=start)
    item = build_document(result).compared[0]
    assert item.repair is not None

    city = item.repair.columns[1]
    assert [
        (e.status, e.key, e.reference, e.start, e.compared) for e in city.examples
    ] == [
        ("repaired", "1", "Laval", "LAVAL", "Laval"),
        ("untouched", "2", "Laval", "LAVAL", "LAVAL"),
        ("still_different", "3", "Laval", "LAVAL", "Lval"),
        ("new", "4", "Laval", "Laval", "Lavall"),
    ]
    still = city.examples[2]
    assert (still.start_nature, still.compared_nature) == ("case", "other_text")
    assert (city.examples[0].compared_nature, city.examples[3].start_nature) == (
        None,
        None,
    )
    assert [
        (c.start, c.status) for m in item.examples.modified.rows for c in m.changes
    ] == [
        ("LAVAL", "untouched"),
        ("LAVAL", "still_different"),
        ("Laval", "new"),
        (None, None),
    ]
    assert [row.in_start for row in item.examples.deleted.rows] == [True]


def test_without_a_starting_file_nothing_is_said_of_it(tmp_path: Path) -> None:
    reference, _, files = _scenario(tmp_path)
    document = build_document(*compare_files(reference, files, key="id"))
    begun = _document(tmp_path)

    assert document.start is None
    for item, same in zip(document.compared, begun.compared, strict=True):
        assert item.repair is None
        assert all(row.in_start is None for row in item.examples.deleted.rows)
        assert (item.rows, item.columns, item.positions) == (
            same.rows,
            same.columns,
            same.positions,
        )
    assert "starting file" not in render_compare_page(document)


# What is refused ------------------------------------------------------------------


def test_a_starting_file_needs_a_key(tmp_path: Path) -> None:
    reference, start, compared = _small(tmp_path)

    with pytest.raises(InputError, match="starting file needs a key"):
        compare_files(reference, [compared], start=start)


def test_a_starting_file_that_is_also_another_input_is_refused(tmp_path: Path) -> None:
    reference, start, compared = _small(tmp_path)

    with pytest.raises(InputError, match="both the reference and the starting file"):
        compare_files(reference, [compared], key="id", start=reference)
    with pytest.raises(InputError, match="both the starting file and a file"):
        compare_files(reference, [compared, start], key="id", start=start)


def test_a_starting_file_of_another_structure_is_named(tmp_path: Path) -> None:
    reference, _, compared = _small(tmp_path)
    other = _write(tmp_path / "other.csv", [["1", "a"]], ["id", "city"])

    with pytest.raises(StructureMismatchError, match=r"other\.csv: "):
        compare_files(reference, [compared], key="id", start=other)


def test_the_memory_estimate_counts_the_starting_file(tmp_path: Path) -> None:
    reference, start, compared = _small(tmp_path)

    without = plan_method(reference, [compared]).memory_estimate_bytes
    plan = plan_method(reference, [compared], start=start)

    assert plan.memory_estimate_bytes == without + 10 * start.stat().st_size


# The pages and the command --------------------------------------------------------


@pytest.mark.parametrize("several", [False, True])
def test_the_pages_show_the_repairs_and_link_to_pages_that_exist(
    tmp_path: Path, several: bool
) -> None:
    reference, start, files = _scenario(tmp_path)
    results = compare_files(
        reference, files if several else files[:1], key="id", start=start
    )
    document = build_document(*results)
    pages = dict(render_detail_pages(document, "../main.html"))

    for page in (render_compare_page(build_document(*results)), *pages.values()):
        ids = re.findall(r'\bid="([^"]+)"', page)
        assert len(ids) == len(set(ids))
        assert set(re.findall(r'href="#([^"]+)"', page)) <= set(ids)
        links = set(re.findall(r'href="([a-z0-9-]+\.html)"', page))
        assert links <= set(pages)
    overview = pages["charts-overview.html"]
    data = re.search(r'id="charts-data">(.*?)</script>', overview, re.DOTALL)
    assert data is not None
    charts = json.loads(data[1])
    drawn = set(re.findall(r'data-chart="([^"]+)"', overview))
    assert (
        drawn
        == set(charts)
        >= {
            "statuses",
            "repairs",
            "repairs-columns",
            "new",
            "new-natures",
        }
    )
    assert charts["repairs"]["columns"][-1] == "Duplicates"
    assert charts["repairs"]["texts"] == {
        str(len(charts["repairs"]["columns"]) - 1): "cellRemoved"
    }
    values = [item.repair.values for item in document.compared if item.repair]
    assert [one["counts"] for one in charts["new"]["series"]] == [
        [one.new for one in values],
        [one.reformatted for one in values],
    ]


def test_a_column_repaired_everywhere_keeps_its_page(tmp_path: Path) -> None:
    reference, start, _ = _small(tmp_path)
    fixed = _write(
        tmp_path / "fixed.csv", [[str(n), "Laval", "1", "ok"] for n in range(1, 7)]
    )

    result = _run(reference, fixed, "--start", start, "--key", "id", "--details")

    assert result.exit_code == 0, result.output
    page = (tmp_path / "fixed.compare" / "col-02-city.html").read_text("utf-8")
    assert "3 of 3" not in page and "Repaired" in page and "LAVAL" in page
    main = (tmp_path / "fixed.compare.html").read_text("utf-8")
    assert 'href="fixed.compare/col-02-city.html"' in main
    assert "3 of 3" in main


def test_values_of_the_starting_file_are_escaped(tmp_path: Path) -> None:
    reference, _, compared = _small(tmp_path)
    start = _write(tmp_path / "start.csv", [["1", "<b>x</b>", "1", "ok"]])
    document = build_document(
        *compare_files(reference, [compared], key="id", start=start)
    )

    for page in (
        render_compare_page(document),
        *(html for _, html in render_detail_pages(document, "../main.html")),
    ):
        assert "<b>x</b>" not in page


def test_command_prints_the_repairs_with_their_shares(tmp_path: Path) -> None:
    reference, start, compared = _small(tmp_path)

    result = _run(reference, compared, "--start", start, "--key", "id")

    assert result.exit_code == 0, result.output
    text = re.sub(r" +", " ", result.output)
    assert "Since the starting file start.csv" in text
    assert "Different at the start 3\n Repaired 1\n Share 33.33%" in text
    assert "Lost since the start 1" in text


def test_command_reads_the_dates_in_the_order_asked_for(tmp_path: Path) -> None:
    reference, start, compared = _dates(tmp_path)
    arguments = (reference, compared, "--start", start, "--key", "id")

    asked = _run(*arguments)
    assert asked.exit_code == 0, asked.output
    assert "Note: 6 different values are dates that read in two ways" in asked.output
    assert "--date-order dmy" in (tmp_path / "new.compare.html").read_text("utf-8")

    told = _run(*arguments, "--date-order", "DMY")
    assert told.exit_code == 0, told.output
    assert "read in two ways" not in told.output
    assert re.search(r"Reformatted date +11\n +Share +22.92%", told.output)
    assert _run(*arguments, "--date-order", "ymd").exit_code == 2


def test_command_prints_the_duplicates_removed_with_their_share(tmp_path: Path) -> None:
    good = [[str(n), "Laval", "1", "ok"] for n in range(5)]
    reference = _write(tmp_path / "ref.csv", good)
    start = _write(tmp_path / "start.csv", [*good, *good[:4]])
    compared = _write(tmp_path / "new.csv", [*good, good[0]])

    result = _run(reference, compared, "--start", start, "--key", "id")

    text = re.sub(r" +", " ", result.output)
    assert "Duplicates at the start 4\n Duplicates removed 3\n Share 75.00%" in text


def test_command_never_replaces_the_starting_file_even_with_force(
    tmp_path: Path,
) -> None:
    reference, start, compared = _small(tmp_path)
    before = start.read_bytes()

    result = _run(reference, compared, "-s", start, "-k", "id", "-o", start, "--force")

    assert result.exit_code == 4
    assert "never replaces" in result.output
    assert start.read_bytes() == before


DATED = ["id", "ordered"]


def _mixed(folder: Path) -> tuple[Path, Path, Path]:
    """A starting file that writes its dates in both orders, and a cleaning to ISO that
    read every one with the day first."""
    reference = [
        ["1", "2026-04-25"],
        ["2", "2026-04-26"],
        ["3", "2026-04-03"],
        ["4", "2026-04-05"],
    ]
    start = [
        ["1", "25/04/2026"],
        ["2", "04/26/2026"],
        ["3", "03/04/2026"],
        ["4", "04/05/2026"],
    ]
    cleaned = [*reference[:3], ["4", "2026-05-04"]]
    return (
        _write(folder / "ref.csv", reference, DATED),
        _write(folder / "start.csv", start, DATED),
        _write(folder / "new.csv", cleaned, DATED),
    )


@pytest.mark.parametrize("method", ["memory", "stream"])
@pytest.mark.parametrize("order", [None, "dmy", "mdy"])
def test_dates_in_both_orders_in_a_column_are_said(
    tmp_path: Path, order: Any, method: Any
) -> None:
    reference, start, new = _mixed(tmp_path)
    results = compare_files(
        reference, [new], key="id", start=start, date_order=order, method=method
    )
    document = build_document(*results)

    [mixed] = document.mixed_dates
    assert mixed.column == "ordered"
    assert [file.model_dump() for file in mixed.files] == [
        {
            "role": "start",
            "label": "start.csv",
            "day_first": 1,
            "month_first": 1,
            "contradicting": 0 if order is None else 1,
        }
    ]
    warning = mixed_dates_warning(results)
    assert warning is not None
    assert "1 day first and 1 month first in start.csv" in warning
    page = render_compare_page(document)
    assert "Dates written in both orders" in page
    assert ("some may be read wrong" in page) == (order is not None)


def test_dates_in_another_order_in_each_file_are_said(tmp_path: Path) -> None:
    reference = _write(tmp_path / "a.csv", [["1", "25/04/2026"]], DATED)
    files = [
        _write(tmp_path / "b.csv", [["1", "04/25/2026"]], DATED),
        _write(tmp_path / "c.csv", [["1", "2026-04-25"]], DATED),
    ]
    document = build_document(*compare_files(reference, files, key="id"))

    assert [
        (file.role, file.label, file.day_first, file.month_first)
        for file in document.mixed_dates[0].files
    ] == [("reference", "a.csv", 1, 0), ("compared", "b.csv", 0, 1)]
    assert "Dates écrites dans les deux ordres" in render_compare_page(
        document, language="fr"
    )


def test_dates_in_one_order_give_no_warning(tmp_path: Path) -> None:
    reference = _write(tmp_path / "a.csv", [["1", "2026-04-25"], ["2", "x"]], DATED)
    new = _write(tmp_path / "b.csv", [["1", "25/04/2026"], ["2", "04/26/2026"]], DATED)
    results = compare_files(reference, [new], key="id")

    # The second value is a date that replaces a text: no date was compared with it.
    assert build_document(*results).mixed_dates == []
    assert mixed_dates_warning(results) is None


def test_command_warns_of_dates_in_both_orders(tmp_path: Path) -> None:
    reference, start, new = _mixed(tmp_path)

    result = _run(
        reference, new, "--key", "id", "--start", start, "--date-order", "dmy"
    )

    assert result.exit_code == 0
    assert (
        "Warning: dates are written in both orders (column 'ordered': " in result.stderr
    )
    assert "--date-order dmy reads every date" in result.stderr


def _assert_tools_reach_their_table(page: str) -> int:
    """Every table to sort has the toolbar that ``compare.js`` looks for, and each filter
    and each sort reads an attribute that the columns have. Returns the tables seen."""
    tables = {
        name: body
        for name, body in re.findall(
            r'<table[^>]* id="([^"]+)"[^>]*>(.*?)</table>', page, re.DOTALL
        )
        if "data-sort=" in body
    }
    toolbars = re.findall(
        r'<div class="tools"[^>]* data-table="([^"]+)"[^>]*>(.*?)</div>',
        page,
        re.DOTALL,
    )
    assert sorted(name for name, _ in toolbars) == sorted(tables)
    for name, tools in toolbars:
        assert 'data-filter="name"' in tools
        assert "data-shown-count" in tools
        assert tools.count("<select") == tools.count(
            "<select data-filter="
        ) + tools.count("<select data-measure-filter") + len(
            re.findall(r'<select id="[^"]+" data-filter=', tools)
        )
        first = re.search(r"<tbody[^>]*>", tables[name])
        assert first is not None
        wanted = re.findall(r'data-filter="([^"]+)"', tools)
        wanted += re.findall(r'data-sort="([^"]+)"', tables[name])
        for attribute in wanted:
            assert f'data-{attribute}="' in first[0]
    return len(tables)


def test_the_tables_to_sort_have_the_tools_of_the_script(tmp_path: Path) -> None:
    reference, start, files = _scenario(tmp_path)
    one = build_document(*compare_files(reference, files[:1], key="id", start=start))
    several = build_document(*compare_files(reference, files, key="id", start=start))
    columns = compare_columns([reference, *files])

    assert _assert_tools_reach_their_table(render_compare_page(one)) == 2
    assert _assert_tools_reach_their_table(render_compare_page(several)) == 2
    assert _assert_tools_reach_their_table(render_columns_page(columns)) == 1
