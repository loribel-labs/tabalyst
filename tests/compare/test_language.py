# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The language of the pages of Compare (``--language``): every page, the texts of its
scripts and its figures follow it; the document, the file names and the summary do not."""

from __future__ import annotations

import json
import random
import re
import sys
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from tabalyst.cli import app
from tabalyst.compare import (
    CompareDocument,
    Tolerances,
    build_document,
    compare_files,
    detail_links,
    render_compare_page,
    render_detail_pages,
)
from tabalyst.compare.labels import script_texts
from tabalyst.errors import ConfigurationError
from tabalyst.i18n import PSEUDO, active_language, use_language

# The tests of the languages of the report read the pages the same way.
sys.path.insert(0, str(Path(__file__).parents[1] / "report"))
from i18n_helpers import ENGLISH_FIGURE, page_texts, profile_strings, unmarked

STATIC = Path(__file__).parents[2] / "src" / "tabalyst" / "static"
HEADER = ["id", "city", "amount", "day"]
Rows = list[list[str]]
RULES = {
    "ignore": ["city", "day"],
    "tolerances": Tolerances(Decimal("0.5"), {"amount": Decimal("2.5")}),
}
WEIGHT = Tolerances(None, {"amount": Decimal("1.5")})
NONE_NEAR = Tolerances(Decimal("0.001"))


def _write(path: Path, rows: Rows) -> Path:
    lines = [",".join(row) for row in [HEADER, *rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _files(folder: Path) -> tuple[Path, Path, list[Path]]:
    """Invented files with every kind of row, of notice and of status."""
    draw = random.Random(8)
    good = [
        [str(n), ("Laval", "Québec")[n % 2], f"{n}.50", f"2026-01-{n % 28 + 1:02d}"]
        for n in range(1, 1301)
    ]
    start = [row[:] for row in good if not 40 <= int(row[0]) < 60]
    for row in start:
        if draw.random() < 0.4:
            row[1] = draw.choice([row[1].upper(), f" {row[1]}", "", "Quebec"])
        if draw.random() < 0.3:
            row[2] = draw.choice(["", row[2][:-1], "7", "n/a"])
    start += [["9000", "x", "1", "a"], ["", "y", "1", "a"], ["", "z", "1", "a"]]
    files = []
    for name, share in (("a", 0.8), ("b", 0.3)):
        rows = [row[:] for row in start if draw.random() > 0.05]
        rows += [row[:] for row in good if 40 <= int(row[0]) < 50]
        for row in rows:
            if row[0] and int(row[0]) <= len(good) and draw.random() < share:
                row[1:] = good[int(row[0]) - 1][1:]
        rows += [["9001", "w", "1", "a"], rows[5][:], [rows[6][0], "again", "", ""]]
        rows[8][2], rows[9][2] = "8", "9"
        rows[20][2], rows[21][2] = f"{rows[20][0]}.9", f"{rows[21][0]}.500"
        files.append(_write(folder / f"{name}.csv", rows))
    reference = _write(folder / "ref.csv", [*good, good[2], ["", "", "", ""]])
    return reference, _write(folder / "import.csv", start), files


@pytest.fixture(scope="module")
def documents(tmp_path_factory: pytest.TempPathFactory) -> dict[str, CompareDocument]:
    """One comparison for each layout of the pages, and for each way of reading."""
    folder = tmp_path_factory.mktemp("compare-language")
    reference, start, files = _files(folder)
    asked = {
        "order": (files[:1], {}),
        "window": (files[:1], {"method": "stream", "window": 5}),
        "same": ([start], {"start": files[0], "key": "id"}),
        "key": (files[:1], {"key": "id", "max_examples": 5}),
        "index": (files[:1], {"key": "id", "method": "stream"}),
        "start": (files[:1], {"key": "id", "start": start}),
        "several": (files, {"key": "id", "max_examples": 5}),
        "several-start": (files, {"key": "id", "start": start}),
        "rules": (files[:1], {"key": "id", "start": start, **RULES}),
        "rules-one-column": (files[:1], {"ignore": ["city"], "tolerances": WEIGHT}),
        "rules-nothing-tolerated": ([start], {"key": "id", "tolerances": NONE_NEAR}),
        "several-rules": (files, {"key": "id", "start": start, **RULES}),
    }
    found = {
        name: build_document(*compare_files(reference, compared, **options))
        for name, (compared, options) in asked.items()
    }
    # What only much larger files give: an index on disk and a greedy alignment.
    for name, change in (
        ("index", {"key_index": "disk"}),
        ("order", {"alignment": "approximate"}),
    ):
        entry = found[name].compared[0]
        reading = entry.reading.model_copy(update=change)
        found[f"{name}-large"] = found[name].model_copy(
            update={"compared": [entry.model_copy(update={"reading": reading})]}
        )
    return found


def _pages(document: CompareDocument, language: str) -> dict[str, str]:
    links = detail_links(document, "pages")
    return {
        "main": render_compare_page(document, links, language=language),
        **dict(render_detail_pages(document, "../main.html", language=language)),
    }


def _every_page(
    documents: dict[str, CompareDocument], language: str
) -> Iterator[tuple[str, CompareDocument, str]]:
    for name, document in documents.items():
        for page, html in _pages(document, language).items():
            yield f"{name}/{page}", document, html


def test_no_page_keeps_a_text_that_cannot_be_translated(
    documents: dict[str, CompareDocument],
) -> None:
    left = {
        page: found
        for page, document, html in _every_page(documents, PSEUDO)
        if (found := unmarked(html, profile_strings(document)))  # type: ignore[arg-type]
    }

    assert left == {}


def test_french_pages_are_in_french_with_french_figures(
    documents: dict[str, CompareDocument],
) -> None:
    english = re.compile(
        r"\b(?:the|rows?|values?|columns?|differences? of|matched|repaired|start|share|file)\b"
    )
    for page, document, html in _every_page(documents, "fr"):
        known = profile_strings(document)  # type: ignore[arg-type]
        texts = [text for text in page_texts(html) if text not in known]
        assert '<html lang="fr"' in html, page
        assert [text for text in texts if english.search(text)] == [], page
        figures = [
            text
            for text in texts
            if ENGLISH_FIGURE.search(text) and "0.2.0" not in text and "→" not in text
        ]
        assert figures == [], page


def test_french_words_and_figures_of_the_main_page(
    documents: dict[str, CompareDocument],
) -> None:
    page = _pages(documents["start"], "fr")["main"]

    for text in ("Lignes supprimées", "Casse", "Valeur vidée", "Non touchée"):
        assert text in page
    assert "Changée, toujours différente" in page
    assert re.search(r"\d,\d\d\u00a0% des 1\u202f\d{3} lignes appariées", page)


def test_every_text_of_the_data_stays_as_it_is(tmp_path: Path) -> None:
    reference = _write(tmp_path / "Rows.csv", [["1", "Deleted", "Share", "Before"]])
    compared = _write(tmp_path / "Start.csv", [["1", "Modified", "Share", "Before"]])
    document = build_document(*compare_files(reference, [compared]))

    page = _pages(document, "fr")["main"]

    assert ">Deleted</td>" in page and ">Modified</td>" in page
    assert "Rows.csv" in page and "Start.csv" in page


def test_the_codes_the_scripts_read_are_the_same_in_every_language(
    documents: dict[str, CompareDocument],
) -> None:
    codes = re.compile(
        r'(?:id|class|href|data-(?:sort|natures|different|f\d|files|repeated|kind|chart|file))="[^"]*"'
    )
    french = _every_page(documents, "fr")
    for (page, _, one), (_, _, other) in zip(
        _every_page(documents, "en"), french, strict=True
    ):
        assert codes.findall(one) == codes.findall(other), page


def test_the_scripts_read_only_texts_the_page_gives_them() -> None:
    charts = script_texts()["charts"]
    assert isinstance(charts, dict)
    code = (STATIC / "compare_charts.js").read_text(encoding="utf-8")
    source = Path(__file__).parents[2] / "src/tabalyst/compare"
    drawn = "".join(
        (source / name).read_text(encoding="utf-8")
        for name in ("details.py", "columns_page.py")
    )

    read = set(re.findall(r"\bT\.(\w+)", code))
    # The others are chosen by the data of the chart: its unit, its series or its text.
    assert read <= charts.keys()
    assert all(f'"{name}"' in drawn for name in charts.keys() - read)
    for name in ("compare", "compare_rows", "compare_charts"):
        script = (STATIC / f"{name}.js").read_text(encoding="utf-8")
        assert "'fr-FR' : 'en-US'" in script and " of '" not in script


def test_the_charts_get_their_words_in_the_language_of_the_page(
    documents: dict[str, CompareDocument],
) -> None:
    page = _pages(documents["start"], "fr")["charts-overview.html"]
    found = {
        name: json.loads(body)
        for name, body in re.findall(
            r'id="charts-(data|text)">(.*?)</script>', page, re.DOTALL
        )
    }

    assert found["text"]["perRow"] == "Valeurs différentes dans la ligne"
    assert "Casse" in found["data"]["natures"]["labels"]
    names = [series["name"] for series in found["data"]["statuses"]["series"]]
    assert names == ["Réparée", "Non touchée", "Changée, toujours différente"]


def test_the_language_does_not_leak_between_two_detail_pages(
    documents: dict[str, CompareDocument],
) -> None:
    for _ in render_detail_pages(documents["key"], "../main.html", language="fr"):
        assert active_language() == "en"


def test_pages_are_in_english_unless_told_otherwise(
    documents: dict[str, CompareDocument],
) -> None:
    with use_language("fr"):
        page = render_compare_page(documents["key"])

    assert '<html lang="en"' in page and "Deleted rows" in page


def test_an_unknown_language_is_refused(documents: dict[str, CompareDocument]) -> None:
    with pytest.raises(ConfigurationError, match="Unknown report language"):
        render_compare_page(documents["key"], language="de")


# The command ----------------------------------------------------------------------


def _run(folder: Path, *options: str) -> Result:
    files = [str(folder / name) for name in ("ref.csv", "a.csv", "b.csv")]
    arguments = ["compare", *files, "--key", "id", "--details", *options]
    return CliRunner().invoke(app, arguments)


def test_the_option_changes_the_pages_alone(tmp_path: Path) -> None:
    _files(tmp_path)
    english = _run(tmp_path)
    document = (tmp_path / "ref.compare.json").read_bytes()
    names = sorted(path.name for path in (tmp_path / "ref.compare").iterdir())

    # The pages of the other language are pages of Compare: no --force is needed.
    french = _run(tmp_path, "--language", "fr")

    assert (english.exit_code, french.exit_code) == (0, 0)
    assert french.output == english.output
    assert (tmp_path / "ref.compare.json").read_bytes() == document
    assert sorted(p.name for p in (tmp_path / "ref.compare").iterdir()) == names
    for path in [tmp_path / "ref.compare.html", *(tmp_path / "ref.compare").iterdir()]:
        assert '<html lang="fr"' in path.read_text(encoding="utf-8")


def test_an_unknown_language_stops_before_any_file_is_written(tmp_path: Path) -> None:
    _files(tmp_path)

    result = _run(tmp_path, "--language", "de")

    assert result.exit_code == 2
    assert "Unknown report language: 'de'" in result.output
    assert not list(tmp_path.glob("*.compare*"))
