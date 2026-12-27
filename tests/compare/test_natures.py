# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The nature of a difference, the repeated changes and the examples chosen from them."""

import json
import random
from pathlib import Path
from typing import get_args

import jsonschema
import pytest
from pydantic import ValidationError

from tabalyst.compare import (
    budget,
    build_document,
    compare_csv,
    compare_schema,
    document_text,
    load_document,
    render_compare_page,
)
from tabalyst.compare.labels import NATURE_LABELS
from tabalyst.compare.natures import NATURES, Nature, nature_of
from tabalyst.compare.transformations import (
    MAX_TRANSFORMATIONS,
    ChangeCounter,
    Transformation,
)


@pytest.mark.parametrize(
    ("before", "after", "nature"),
    [
        ("12", "", "emptied"),
        ("12", "  ", "emptied"),
        ("", "12", "filled"),
        ("", " ", "whitespace"),
        ("Paris ", "Paris", "whitespace"),
        ("New  York", "New York", "whitespace"),
        ("a\u00a0b", "a b", "whitespace"),
        ("Jean Paul", "JeanPaul", "whitespace"),
        ("PARIS", "Paris", "case"),
        ("PARIS ", "Paris", "case"),
        ("Montréal", "Montreal", "accents"),
        ("MONTRÉAL", "Montreal", "accents"),
        ("é", "e\u0301", "accents"),
        ("3,50", "3.5", "same_number"),
        ("3.50", "3.5", "same_number"),
        ("1 234", "1234", "same_number"),
        ("39.900", "39.9", "same_number"),
        ("2026-04-13", "13/04/2026", "same_date"),
        ("2026-04-13", "2026-04-13 00:00", "same_date"),
        ("2026-04-13", "13 April 2026", "same_date"),
        ("2026-04-13T10:00Z", "2026-04-13T12:00+02:00", "same_date"),
        ("03/04/2026", "2026-04-03", "ambiguous_date"),
        ("03/04/2026", "04/03/2026", "ambiguous_date"),
        ("1,234", "1234", "ambiguous_number"),
        ("1.234", "1234", "ambiguous_number"),
        ("007", "7", "leading_zeros"),
        ("007", "07", "leading_zeros"),
        ("0012AB", "12AB", "leading_zeros"),
        ("149", "159", "other_number"),
        ("3.50", "350", "other_number"),
        ("-5", "5", "other_number"),
        ("1,234", "99", "other_number"),
        ("2026-04-13", "2026-04-14", "other_date"),
        ("2026-04-13T15:30", "2026-04-13", "other_date"),
        ("2026-04-13T10:00", "2026-04-13T10:00Z", "other_date"),
        ("03/04/2026", "2027-01-01", "other_date"),
        ("12", "N/A", "type_changed"),
        ("2026-04-13", "20260413", "type_changed"),
        ("2026-04-13", "2026-13-45", "type_changed"),
        ("Saint-Jean", "Saint Jean", "punctuation"),
        ("St. Jean", "st jean", "punctuation"),
        ("m²", "m2", "other_text"),
        ("A+B", "AB", "other_text"),
        ("Paris", "Lyon", "other_text"),
    ],
)
def test_a_difference_has_the_first_nature_that_fits(
    before: str, after: str, nature: Nature
) -> None:
    assert nature_of(before, after) == nature


@pytest.mark.parametrize(
    ("before", "after", "day_first", "month_first"),
    [
        ("2026-04-03", "03/04/2026", "same_date", "other_date"),
        ("2026-04-03", "04/03/2026", "other_date", "same_date"),
        ("03/04/2026", "3 April 2026", "same_date", "other_date"),
        # A date that reads in one way keeps its reading, whatever the order.
        ("2026-12-25", "12/25/2026", "same_date", "same_date"),
        ("2026-12-25", "25/12/2026", "same_date", "same_date"),
        # The order says nothing of the numbers.
        ("1,234", "1234", "ambiguous_number", "ambiguous_number"),
    ],
)
def test_the_order_settles_the_dates_that_read_in_two_ways_and_only_them(
    before: str, after: str, day_first: Nature, month_first: Nature
) -> None:
    assert nature_of(before, after, "dmy") == day_first
    assert nature_of(before, after, "mdy") == month_first


@pytest.mark.parametrize(
    "value", ["9" * 5000, "1e999999999", "\x00", "0001-01-01T00:00+14:00", "-", "٣"]
)
def test_unusual_values_have_a_nature(value: str) -> None:
    assert nature_of(value, "12") in NATURES
    assert nature_of("2026-01-01T00:00Z", value) in NATURES


def test_every_nature_has_a_label() -> None:
    assert set(NATURE_LABELS) == set(NATURES) == set(get_args(Nature))


def _changes(count: int) -> list[tuple[int, str, str]]:
    source = random.Random(7)
    changes = [
        (source.randrange(3), f"é{source.randrange(40)}", f"b{source.randrange(4)}")
        for _ in range(count)
    ]
    changes += [(1, f"only{n}", "x") for n in range(50)]
    return changes


@pytest.mark.parametrize("budget_bytes", [1, 5_000])
def test_changes_are_counted_alike_in_memory_and_on_disk_in_any_order(
    tmp_path: Path, budget_bytes: int
) -> None:
    changes = _changes(2_000)
    memory = ChangeCounter(1 << 30)
    disk = ChangeCounter(budget_bytes, tmp_path)
    for change in changes:
        memory.add(*change, "other_text")
    for change in reversed(changes):
        disk.add(*change, "other_text")

    assert (memory.on_disk, disk.on_disk) == (False, True)
    assert disk.results() == memory.results()
    disk.close()
    assert list(tmp_path.iterdir()) == []


def test_the_most_frequent_changes_are_listed_and_all_are_counted() -> None:
    counter = ChangeCounter(1 << 30)
    for n in range(MAX_TRANSFORMATIONS + 5):
        for _ in range(n + 1):
            counter.add(0, f"a{n:02}", "b", "other_text")

    found = counter.results()[0]

    assert found.distinct == MAX_TRANSFORMATIONS + 5
    assert found.repeated == MAX_TRANSFORMATIONS + 4
    assert found.covered == sum(range(2, MAX_TRANSFORMATIONS + 6))
    assert len(found.listed) == MAX_TRANSFORMATIONS
    assert found.listed[0] == Transformation("a24", "b", "other_text", 25)


CITIES = ("Montréal", "Québec", "Laval", "Trois-Rivières")


def _files(tmp_path: Path) -> tuple[Path, Path]:
    """Rows in the same order with several natures of changes, some repeated."""
    old, new = ["id,city,amount,note"], ["id,city,amount,note"]
    for n in range(1, 401):
        city, amount = CITIES[n % 4], f"{n}.50"
        old.append(f"{n},{city},{amount},n{n}")
        if n % 3 == 0:
            city = city.replace("é", "e")
        if n % 10 == 0:
            amount = f"{n}.5"
        if n % 45 == 0:
            amount = ""
        if n != 200:
            new.append(f"{n},{city},{amount},n{n}")
    paths = tmp_path / "old.csv", tmp_path / "new.csv"
    for path, lines in zip(paths, (old, new), strict=True):
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return paths


@pytest.mark.parametrize("key", [None, "id"])
@pytest.mark.parametrize("max_examples", [0, 5, 100])
def test_memory_and_stream_give_the_same_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str | None, max_examples: int
) -> None:
    old, new = _files(tmp_path)
    memory = build_document(
        compare_csv(old, new, key=key, method="memory", max_examples=max_examples)
    )
    monkeypatch.setattr(budget, "MIN_CHANGES_BYTES", 1)
    stream = build_document(
        compare_csv(
            old,
            new,
            key=key,
            method="stream",
            memory_budget_mb=1,
            max_examples=max_examples,
        )
    )

    (one,), (other,) = memory.compared, stream.compared
    assert one.reading.method == "memory" and other.reading.method == "stream"
    assert other.model_copy(update={"reading": one.reading}) == one
    assert stream.reference == memory.reference


def test_the_natures_and_columns_add_up(tmp_path: Path) -> None:
    item = build_document(compare_csv(*_files(tmp_path))).compared[0]

    assert sum(entry.count for entry in item.natures) == item.values.different
    assert sum(column.different for column in item.columns) == item.values.different
    for column in item.columns:
        assert sum(entry.count for entry in column.natures) == column.different
    city = item.columns[1]
    assert city.main_nature == "accents"
    assert [(t.before, t.after) for t in city.transformations.listed] == [
        ("Montréal", "Montreal"),
        ("Québec", "Quebec"),
    ]
    assert city.transformations.covered == city.different


def test_modified_examples_show_every_nature(tmp_path: Path) -> None:
    old, new = _files(tmp_path)

    examples = compare_csv(old, new, max_examples=3).examples.modified

    assert len(examples) == 3
    assert {change.nature for row in examples for change in row.changes} == {
        "accents",
        "same_number",
        "emptied",
    }
    records = [row.reference_record for row in examples]
    assert records == sorted(records)


def test_column_examples_are_the_first_distinct_changes(tmp_path: Path) -> None:
    city = compare_csv(*_files(tmp_path)).column_differences[1]

    (accents,) = city.natures
    assert [(e.reference_record, e.before) for e in accents.examples] == [
        (9, "Québec"),
        (12, "Montréal"),
    ]


def test_the_page_offers_the_table_and_marks_the_spaces(tmp_path: Path) -> None:
    old, new = tmp_path / "old.csv", tmp_path / "new.csv"
    old.write_text("id,city\n1,Paris\n2,</script>\n", encoding="utf-8")
    new.write_text("id,city\n1,Paris \n2,x\n", encoding="utf-8")

    page = render_compare_page(build_document(compare_csv(old, new, key="id")))

    assert 'id="columns-table"' in page
    assert 'title="Space at the end"' in page
    assert "&lt;/script&gt;" in page
    assert page.count("</script>") == 3


def test_a_document_of_revision_1_is_refused(tmp_path: Path) -> None:
    document = build_document(compare_csv(*_files(tmp_path)))
    data = json.loads(document_text(document))
    jsonschema.validate(data, compare_schema())
    data["format_revision"] = 1

    with pytest.raises(ValidationError):
        load_document(json.dumps(data))
