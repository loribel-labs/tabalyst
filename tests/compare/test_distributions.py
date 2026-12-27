# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The distributions of the columns of several files (``--columns --details``): counts in
common intervals, checked against a count of their own, and the shift from file to file."""

from __future__ import annotations

import csv
import json
import random
import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import jsonschema
import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    ColumnsDocument,
    columns_document_text,
    columns_schema,
    compare_columns,
    load_columns_document,
    render_columns_detail_pages,
    render_columns_page,
    render_columns_text,
)
from tabalyst.compare.columns_document import Distribution, DistributionInFile
from tabalyst.compare.columns_page import distribution_pages, possible_column_pages
from tabalyst.compare.distributions import MAX_INTERVALS, SECOND_READING
from tabalyst.errors import InputError
from tabalyst.i18n import PSEUDO
from tabalyst.progress import ProgressEvent, ProgressPhase
from tabalyst.scanner.config import ScanConfig

# The tests of the languages of the report read the pages the same way.
sys.path.insert(0, str(Path(__file__).parents[1] / "report"))
from i18n_helpers import ENGLISH_FIGURE, page_texts, profile_strings, unmarked

Values = Sequence[object]


def _write(path: Path, header: list[str], rows: Sequence[Values]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def _files(folder: Path, *files: Values) -> list[Path]:
    """Files with a number of row and a column ``x`` of these values."""
    return [
        _write(folder / f"{at}.csv", ["n", "x"], list(enumerate(values)))
        for at, values in enumerate(files)
    ]


def _all(
    folder: Path, *files: Values, config: ScanConfig | None = None
) -> list[Distribution]:
    paths = _files(folder, *files)
    document = compare_columns(paths, distributions=True, config=config)
    found = document.columns[1].distributions
    assert found is not None
    return found


def _one(
    folder: Path, *files: Values, config: ScanConfig | None = None
) -> Distribution:
    (found,) = _all(folder, *files, config=config)
    return found


def _counted(entry: DistributionInFile | None) -> list[int]:
    assert entry is not None and entry.status == "counted" and entry.counts is not None
    return entry.counts


def _by_hand(found: Distribution, values: Values) -> list[int]:
    """The counts of the intervals as they are written in the document."""
    assert found.intervals is not None
    numbers = [value for value in values if isinstance(value, int | float)]
    return [
        sum(
            one.lower <= value
            and (value < one.upper or one.upper_included)
            and value <= one.upper
            for value in numbers
        )
        for one in found.intervals
    ]


@pytest.fixture(scope="module")
def mixed(tmp_path_factory: pytest.TempPathFactory) -> ColumnsDocument:
    """Three invented files with every kind of distribution, and a column that comes."""
    folder = tmp_path_factory.mktemp("mixed")
    paths = []
    for at in range(3):
        draw = random.Random(at)
        header = ["id", "amount", "day", "status", "note"] + ["late"] * (at > 0)
        rows = [
            [
                f"K{at}{n:04d}",
                1e9 if n == 5 else round(draw.lognormvariate(4, 0.5), 2),
                f"{2020 + at - n % 3}-03-{1 + n % 28:02d}",
                draw.choice(["paid", "due", "lost"][: 2 + (at > 1)]),
                "word " * (2 + n % (9 + at)) + str(draw.random()),
            ]
            + [n % 7] * (at > 0)
            for n in range(400)
        ]
        paths.append(_write(folder / f"{2020 + at}.csv", header, rows))
    return compare_columns(paths, distributions=True)


# The counts ----------------------------------------------------------------------


@pytest.mark.parametrize("decimals", [0, 3])
def test_the_counts_are_those_of_a_count_by_hand(tmp_path: Path, decimals: int) -> None:
    draw = random.Random(3)
    files = [
        [round(draw.gauss(50 * at, 400), decimals or None) for _ in range(700)]
        for at in range(3)
    ]

    found = _one(tmp_path, *files)

    assert found.kind == "numbers" and found.binning == "equal"
    assert found.intervals is not None and 20 < len(found.intervals) <= MAX_INTERVALS
    for values, entry in zip(files, found.by_file, strict=True):
        assert _counted(entry) == _by_hand(found, values)
        assert sum(_counted(entry)) == len(values)
        assert entry is not None and entry.others == 0


def test_every_interval_of_integers_holds_as_many_integers(tmp_path: Path) -> None:
    found = _one(tmp_path, list(range(1, 101)) * 4, list(range(1, 101)) * 4)

    assert found.intervals is not None
    assert {one.upper - one.lower for one in found.intervals} == {3}
    assert set(_counted(found.by_file[0])) == {16}


def test_few_integers_have_an_interval_each(tmp_path: Path) -> None:
    found = _one(tmp_path, [1, 2, 2, 4] * 50, [1, 2, 4, 4] * 50)

    assert found.binning == "each" and found.intervals is not None
    assert [(one.lower, one.upper) for one in found.intervals] == [
        (n, n) for n in range(1, 5)
    ]
    assert _counted(found.by_file[0]) == [50, 100, 0, 50]


def test_an_extreme_value_makes_the_intervals_follow_the_quantiles(
    tmp_path: Path,
) -> None:
    usual: list[float] = [n + 0.5 for n in range(600)]
    files = [usual, [*usual, 1e12]]

    found = _one(tmp_path, *files)

    assert found.binning == "quantiles" and found.intervals is not None
    assert found.intervals[-1].upper == 1e12
    for values, entry in zip(files, found.by_file, strict=True):
        assert _counted(entry) == _by_hand(found, values)
        assert max(_counted(entry)) < 0.1 * len(values)


def test_a_value_repeated_in_most_rows_keeps_equal_intervals(tmp_path: Path) -> None:
    values = [0.0] * 900 + [n + 0.25 for n in range(100)]

    assert _one(tmp_path, values, values).binning == "equal"


def test_what_is_not_a_number_is_counted_apart(tmp_path: Path) -> None:
    values: Values = [*range(500), *["n/k"] * 7, *[""] * 5]

    entry = _one(tmp_path, values, values).by_file[0]

    assert sum(_counted(entry)) == 500
    assert entry is not None and entry.others == 7
    assert entry.shares is not None and entry.others_share is not None
    assert sum(entry.shares) + entry.others_share == pytest.approx(1)


def test_too_many_distinct_numbers_are_counted_by_a_second_reading(
    tmp_path: Path,
) -> None:
    draw = random.Random(1)
    files: list[Values] = [
        [round(draw.gauss(0, 90), 4) for _ in range(900)],
        [n % 50 for n in range(900)],
    ]
    config = ScanConfig.model_validate({"limits": {"max_distinct_per_field": 200}})
    events: list[ProgressEvent] = []

    paths = _files(tmp_path, *files)
    document = compare_columns(
        paths, distributions=True, config=config, on_progress=events.append
    )

    (found,) = document.columns[1].distributions or []
    sources = [entry and entry.source for entry in found.by_file]
    assert sources == ["second_reading", "scan"]
    for values, entry in zip(files, found.by_file, strict=True):
        assert _counted(entry) == _by_hand(found, values)
    again = [event for event in events if event.stage == SECOND_READING]
    # The number of row is distinct in each row: both files are read again for it.
    assert {event.source for event in again} == set(paths)
    assert "numbers of 2 columns" in {event.detail for event in again}
    assert again[-1].phase is ProgressPhase.COMPLETE
    assert "read a second time" in render_columns_text(document)


def test_a_file_that_changes_before_the_second_reading_is_refused(
    tmp_path: Path,
) -> None:
    paths = _files(tmp_path, range(900), range(900))
    config = ScanConfig.model_validate({"limits": {"max_distinct_per_field": 200}})

    def change(event: ProgressEvent) -> None:
        if event.stage == SECOND_READING and event.phase is ProgressPhase.READING:
            paths[0].write_text(
                paths[0].read_text(encoding="utf-8").replace("899", "898"),
                encoding="utf-8",
            )

    with pytest.raises(InputError, match="changed while"):
        compare_columns(paths, distributions=True, config=config, on_progress=change)


def test_dates_are_counted_by_year_with_the_empty_years(tmp_path: Path) -> None:
    days = [[f"{year}-05-{1 + n % 28:02d}" for n in range(60)] for year in (2019, 2022)]

    found = next(d for d in _all(tmp_path, *days) if d.kind == "years")

    assert found.intervals is not None
    assert [one.lower for one in found.intervals] == [2019, 2020, 2021, 2022]
    assert [_counted(entry) for entry in found.by_file] == [
        [60, 0, 0, 0],
        [0, 0, 0, 60],
    ]
    assert found.largest_shift == 1


def test_a_list_of_values_is_counted_in_the_order_of_the_column(tmp_path: Path) -> None:
    files = [["a"] * 60 + ["b"] * 40, ["a"] * 30 + ["b"] * 50 + ["c"] * 20]
    document = compare_columns(_files(tmp_path, *files), distributions=True)
    column = document.columns[1]

    (found,) = column.distributions or []

    assert found.kind == "values" and found.intervals is None
    names = [row.value for row in column.values]
    for values, entry in zip(files, found.by_file, strict=True):
        assert _counted(entry) == [Counter(values)[str(name)] for name in names]
    assert found.largest_shift == pytest.approx(0.3)


def test_texts_are_counted_by_length(tmp_path: Path) -> None:
    texts = [
        ["x" * (5 + n % 20) + f"-{n * at:06d}" for n in range(500)] for at in (3, 7)
    ]

    found = _one(tmp_path, *texts)

    assert found.kind == "lengths" and found.intervals is not None
    assert (found.intervals[0].lower, found.intervals[-1].upper) == (12, 31)
    assert _counted(found.by_file[0]) == [25] * 20


# The shift -----------------------------------------------------------------------


def test_the_shift_does_not_depend_on_the_number_of_rows(tmp_path: Path) -> None:
    found = _one(tmp_path, [1, 2, 3] * 40, [1, 2, 3] * 110, [1, 1, 3] * 50)

    shifts = [entry and entry.shift for entry in found.by_file]
    assert shifts[:2] == [None, 0]
    assert shifts[2] == pytest.approx(1 / 3)


def test_the_shift_marks_no_column_as_changed(tmp_path: Path) -> None:
    files = [[1, *[2] * 98, 9], [1, *[8] * 98, 9]]

    document = compare_columns(_files(tmp_path, *files), distributions=True)

    column = document.columns[1]
    assert column.largest_shift == pytest.approx(0.98)
    change = column.by_file[1].since_previous
    assert change is not None and "numeric_range" not in change.changes


def test_a_shift_is_never_measured_across_a_missing_file(tmp_path: Path) -> None:
    paths = [
        _write(tmp_path / "a.csv", ["n", "x"], [[n, n % 5] for n in range(100)]),
        _write(tmp_path / "b.csv", ["n"], [[n] for n in range(100)]),
        _write(tmp_path / "c.csv", ["n", "x"], [[n, n % 3] for n in range(100)]),
    ]
    document = compare_columns(paths, distributions=True)

    column = next(one for one in document.columns if one.column == "x")

    (found, *_) = column.distributions or []
    assert found.by_file[1] is None
    assert column.largest_shift is None


def test_the_distributions_change_no_other_figure(
    mixed: ColumnsDocument, tmp_path: Path
) -> None:
    # A list beyond 100 values: the distributions list it whole, the comparison does not.
    files = [[f"v{n % 150}" for n in range(3000)], [f"v{n % 90}" for n in range(3000)]]
    paths = _files(tmp_path, *files)

    plain = compare_columns(paths).model_dump(exclude={"generated_at"})
    full = compare_columns(paths, distributions=True).model_dump(
        exclude={"generated_at"}
    )

    assert plain["settings"].pop("distributions") is False
    assert full["settings"].pop("distributions") is True
    for column in plain["columns"]:
        assert column.pop("distributions") is None
        assert column.pop("largest_shift") is None
    for column in full["columns"]:
        assert column.pop("distributions") is not None
        column.pop("largest_shift")
    assert plain == full


@pytest.mark.parametrize("exposure", ["mask", "hide"])
def test_a_masked_column_gives_no_distribution(tmp_path: Path, exposure: str) -> None:
    config = ScanConfig.model_validate({"exposure": {"sensitive_values": exposure}})
    mails = [f"user{n}@example.com" for n in range(300)]

    document = compare_columns(
        _files(tmp_path, mails, mails), distributions=True, config=config
    )

    assert document.columns[1].largest_shift is None
    for found in document.columns[1].distributions or []:
        assert {entry and entry.status for entry in found.by_file} == {"withheld"}
    assert [page.column for page in distribution_pages(document)] == ["n"]


# The document and the pages ------------------------------------------------------


def _pages(document: ColumnsDocument, language: str = "en") -> dict[str, str]:
    return dict(render_columns_detail_pages(document, "../a.html", language=language))


def test_the_document_with_distributions_follows_its_schema(
    mixed: ColumnsDocument,
) -> None:
    text = columns_document_text(mixed)

    jsonschema.Draft202012Validator(columns_schema()).validate(json.loads(text))
    assert load_columns_document(text) == mixed
    kinds = {found.kind for one in mixed.columns for found in one.distributions or []}
    assert kinds == {"numbers", "years", "lengths", "values"}


def test_each_page_prints_the_exact_counts(mixed: ColumnsDocument) -> None:
    pages = _pages(mixed)

    for entry in distribution_pages(mixed):
        html = pages[entry.page]
        for found in entry.entry.distributions or []:
            assert f'id="{found.kind}"' in html
            for one in filter(None, found.by_file):
                for count in _counted(one):
                    assert f"{count:,}" in html


def test_the_main_page_links_every_page_and_loads_nothing(
    mixed: ColumnsDocument,
) -> None:
    html = render_columns_page(mixed, "a")

    for name in _pages(mixed):
        assert f'href="a/{name}"' in html
    assert 'data-sort="shift"' in html
    assert not re.search(r'<(?:script|link|img)[^>]+(?:src|href)="http', html)


def test_no_page_of_distributions_keeps_a_text_that_cannot_be_translated(
    mixed: ColumnsDocument,
) -> None:
    known = profile_strings(mixed)  # type: ignore[arg-type]
    pages = [render_columns_page(mixed, "a", language=PSEUDO)]
    pages += _pages(mixed, PSEUDO).values()

    assert [unmarked(html, known) for html in pages] == [[] for _ in pages]


def test_the_french_pages_have_french_words_and_figures(mixed: ColumnsDocument) -> None:
    known = profile_strings(mixed)  # type: ignore[arg-type]
    english = re.compile(r"\b(?:the|rows?|values?|share|interval|shift|to)\b")

    for html in _pages(mixed, "fr").values():
        assert "Écart de distribution" in html
        texts = [text for text in page_texts(html) if text not in known]
        assert [text for text in texts if english.search(text)] == []
        found = [text for text in texts if ENGLISH_FIGURE.search(text)]
        assert [
            text for text in found if "0.2.0" not in text and "ECharts" not in text
        ] == []


def test_the_pages_escape_the_data(tmp_path: Path) -> None:
    rows = [["</script><img src=x>"], ["<b>b</b>"]] * 20
    paths = [_write(tmp_path / f"{n}.csv", ["<script>x"], rows) for n in "ab"]
    document = compare_columns(paths, labels=["<i>one", "two"], distributions=True)

    (html,) = _pages(document).values()

    for text in ("<img src=x>", "<b>b</b>", "<script>x", "<i>one"):
        assert text not in html


def test_many_files_and_empty_ones_have_their_pages(tmp_path: Path) -> None:
    values: list[Values] = [["a", "b", ""] * (20 + at) for at in range(6)]
    document = compare_columns(_files(tmp_path, *values, []), distributions=True)

    pages = _pages(document)

    assert len(pages) == 2
    assert '"kind": "map"' in next(html for name, html in pages.items() if "x" in name)


# The command ---------------------------------------------------------------------


def _run(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["compare", *map(str, arguments)])


def test_the_command_writes_a_page_per_column(tmp_path: Path) -> None:
    paths = _files(tmp_path, [1, 2, 3] * 30, [1, 2, 2] * 30)

    result = _run(*paths, "--columns", "--details")

    assert result.exit_code == 0, result.output
    assert "Largest distribution shifts" in result.output
    names = sorted(path.name for path in (tmp_path / "0.columns").iterdir())
    assert names == possible_column_pages([["n", "x"]])
    page = (tmp_path / "0.columns" / names[1]).read_text(encoding="utf-8")
    assert 'href="../0.columns.html"' in page
    # Pages of an earlier run are not left beside a main page that no longer links them.
    assert _run(*paths, "--columns").exit_code == 0
    assert not list(tmp_path.glob("0.columns/*.html"))


def test_the_command_never_replaces_a_page_it_did_not_write(tmp_path: Path) -> None:
    paths = _files(tmp_path, [1, 2, 3], [1, 2, 2])
    (tmp_path / "0.columns").mkdir()
    own = tmp_path / "0.columns" / possible_column_pages([["n", "x"]])[0]
    own.write_text("mine", encoding="utf-8")

    result = _run(*paths, "--columns", "--details")

    assert result.exit_code != 0
    assert own.read_text(encoding="utf-8") == "mine"
    assert not (tmp_path / "0.columns.json").exists()


def test_details_without_a_page_are_refused(tmp_path: Path) -> None:
    result = _run(*_files(tmp_path, [1], [2]), "--columns", "--details", "--no-html")

    assert result.exit_code == 2
    assert not list(tmp_path.glob("*.columns*"))
