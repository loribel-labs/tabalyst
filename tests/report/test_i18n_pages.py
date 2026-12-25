# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The pages of one source in every language, with the same profile (controls 2 and 3 of
docs/dev/report/i18n.md 6)."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest
from i18n_helpers import (
    ENGLISH_FIGURE,
    numeric_cells,
    page_texts,
    profile_strings,
    rendered,
    unmarked,
)
from typer.testing import CliRunner

from tabalyst import analyze, generate_insights, generate_reports, render_report
from tabalyst.cli import app
from tabalyst.errors import ConfigurationError
from tabalyst.i18n import PSEUDO, gettext, use_language
from tabalyst.reporting import load_profile

ROWS = 1_500
# Texts of each page that cannot be translated yet: lower a bound when a lot makes texts
# translatable, never raise it. A new sentence goes through ``_()`` or ``gettext``.
UNTRANSLATABLE = {"report.html": 0, "column pages": 0, "chart pages": 0}
# The figure of a rule, written in the sentence itself: its translation carries the comma.
FIXED = re.compile(r"beyond 1\.5 interquartile ranges|1\.5× IQR")


def _source(directory: Path) -> Path:
    """Whole numbers over a thousand, decimals, dates, blanks, categories and texts."""
    path = directory / "orders.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["order_id", "city", "region", "status", "amount", "units", "day", "note"]
        )
        for n in range(ROWS):
            city = n % 6
            writer.writerow(
                [
                    f"A{n:05d}",
                    ("Paris", "Lyon", "Nice", "Lille", "Metz", "Brest")[city],
                    ("North", "South", "East")[city % 3],
                    "" if n % 7 == 0 else ("open", "closed", "Closed")[n % 3],
                    f"{(n * 37 % 9000) + n % 10 / 10:.2f}",
                    n % 40 * 250,
                    f"{2020 + n % 5}-{n % 12 + 1:02d}-{n % 28 + 1:02d}",
                    "" if n % 7 == 0 else f"note {n} of the clerk",
                ]
            )
    return path


@pytest.fixture(scope="module")
def reports(tmp_path_factory) -> dict[str, Path]:
    """The report of one source by language, each in its own folder."""
    root = tmp_path_factory.mktemp("i18n")
    patch = pytest.MonkeyPatch()
    source = _source(root)
    folders = {}
    for language in ("en", "fr"):
        # A Scan kept by the first report would be reused by the second one.
        patch.setenv("TABALYST_HOME", str(root / f"home-{language}"))
        folders[language] = root / language
        batch = generate_reports(
            [source], output_dir=root / language, details=True, language=language
        )
        assert batch.succeeded, batch.failures
    patch.undo()
    return folders


def _pages(folder: Path) -> dict[str, str]:
    return {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(folder.rglob("*.html"))
    }


# The dates, durations and memory, which differ between any two runs.
MEASURED = {
    "peak_memory_bytes",
    "generated_at",
    "started_at",
    "processing_seconds",
    "duration_seconds",
    "timings",
}


def _timeless(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _timeless(item) for key, item in value.items() if key not in MEASURED
        }
    return [_timeless(item) for item in value] if isinstance(value, list) else value


def _profile(folder: Path) -> object:
    return _timeless(json.loads((folder / "orders.json").read_text(encoding="utf-8")))


def test_the_profile_does_not_depend_on_the_language(reports):
    assert _profile(reports["en"]) == _profile(reports["fr"])
    assert '"language"' not in (reports["fr"] / "orders.json").read_text(
        encoding="utf-8"
    )


def test_every_page_declares_its_language(reports):
    english, french = _pages(reports["en"]), _pages(reports["fr"])

    assert english.keys() == french.keys() and len(french) > 8
    assert all('<html lang="en"' in page for page in english.values())
    assert all('<html lang="fr"' in page for page in french.values())


def test_what_the_scripts_and_the_styles_read_is_the_same_in_every_language(reports):
    """Sorting, filters and bars read these attributes: a comma there breaks them."""
    read = re.compile(r'\s(?:data-v|data-s|data-kind|style|id|href)="[^"]*"')
    sentence = re.compile(r' data-v="[^"]* [^"]*"')
    word = re.compile(r' data-v="([^"]*)"')
    english, french = _pages(reports["en"]), _pages(reports["fr"])

    def shown_word(ours: str, theirs: str) -> bool:
        """A filter of words (the part of a row, a type, a status) lists the word the
        cell shows, so its value is that word in the language of the page."""
        one, other = word.fullmatch(ours), word.fullmatch(theirs)
        if not one or not other:
            return False
        with use_language("fr"):
            return gettext(one.group(1)) == other.group(1)

    for name, page in english.items():
        ours, theirs = read.findall(page), read.findall(french[name])
        assert len(ours) == len(theirs), name
        # The Summary column is searched by its sentence, which has a language.
        differ = [
            pair
            for pair in zip(ours, theirs, strict=True)
            if pair[0] != pair[1]
            and not sentence.fullmatch(pair[0])
            and not shown_word(*pair)
        ]
        assert differ == [], name


def test_every_page_that_runs_the_script_gives_it_its_texts_first(reports):
    pages = _pages(reports["en"])

    scripted = {
        name: page for name, page in pages.items() if "const T = window.TABALYST_TEXT" in page
    }
    assert "orders.html" in scripted
    for name, page in scripted.items():
        texts = page.find("window.TABALYST_TEXT={")
        assert 0 <= texts < page.find("const T = window.TABALYST_TEXT"), name


def _by_file_name(folder: Path) -> dict[str, str]:
    return {Path(name).name: page for name, page in _pages(folder).items()}


def test_every_chart_page_gives_its_script_its_texts_first(reports):
    for language in ("en", "fr"):
        pages = _by_file_name(reports[language])
        for name in ("charts-missing.html", "charts-relationships.html"):
            page = pages[name]
            texts = page.find("window.TABALYST_CHART_TEXT={")
            assert 0 <= texts < page.find("const T = window.TABALYST_CHART_TEXT"), name


def test_the_chart_pages_write_their_figures_as_the_language_does(reports):
    english = _by_file_name(reports["en"])["charts-missing.html"]
    french = _by_file_name(reports["fr"])["charts-missing.html"]
    assert "const locale = root.lang === 'fr' ? 'fr-FR' : 'en-US'" in english
    assert "Combinaisons de valeurs manquantes" in french
    assert "Combinations of missing values" not in french


def test_a_french_column_page_keeps_no_english_sentence(reports):
    page = _by_file_name(reports["fr"])["col-01-order-id.html"]
    for sentence in ("What this column holds", "Skip to column report", "Scan evidence", "Print / PDF"):
        assert sentence not in page
    assert "Ce que contient cette colonne" in page


def test_a_sorted_column_of_numbers_never_reads_a_figure_of_the_language(reports):
    """``report.js`` sorts on ``data-v``, else on the displayed text: a formatted figure
    needs ``data-v``."""
    for name, page in _pages(reports["fr"]).items():
        assert numeric_cells(page) == [], name

    table = (
        '<table><thead><tr><th>Name</th><th data-kind="num">Rows</th></tr></thead>'
        '<tr><th>a</th><td data-v="1500">1,500</td></tr><tr><th>b</th><td>1,600</td></tr></table>'
    )
    assert numeric_cells(table) == ["1,600"]


def test_french_pages_write_their_figures_in_french(reports):
    known = profile_strings(load_profile(reports["fr"] / "orders.json"))
    left = [
        (name, text)
        for name, page in _pages(reports["fr"]).items()
        for text in page_texts(page)
        if text not in known and ENGLISH_FIGURE.search(FIXED.sub("", text))
    ]
    main = _pages(reports["fr"])["orders.html"]

    assert left == []
    assert "1\u202f500" in main and not any(
        "1,500" in text for text in page_texts(main)
    )
    assert re.search(r"\d,\d\d\u00a0%", main)


def test_a_document_without_its_summaries_gets_them_in_english(reports):
    rebuilt = []
    for language in ("en", "fr"):
        bare = load_profile(reports["en"] / "orders.json")
        for dataset in bare.report.datasets:
            dataset.guide = None
        render_report(bare, language=language)
        rebuilt.append(bare)

    assert rebuilt[0].report.datasets[0].guide is not None
    assert rebuilt[0] == rebuilt[1]


def test_render_report_writes_english_unless_told_otherwise(reports):
    profile = load_profile(reports["en"] / "orders.json")

    assert render_report(profile) == render_report(profile, language="en")
    assert '<html lang="fr"' in render_report(profile, language="fr")
    with pytest.raises(ConfigurationError):
        render_report(profile, language="es")


def test_no_page_gains_a_text_that_cannot_be_translated(reports, tmp_path):
    profile = load_profile(reports["en"] / "orders.json")
    known = profile_strings(profile)
    left: dict[str, set[str]] = {name: set() for name in UNTRANSLATABLE}
    for name, page in rendered(profile, tmp_path, PSEUDO).items():
        kind = {"col": "column pages", "charts": "chart pages"}.get(
            name.split("-")[0], name
        )
        left[kind] |= set(unmarked(page, known))

    counts = {name: len(texts) for name, texts in left.items()}
    assert all(counts[name] <= bound for name, bound in UNTRANSLATABLE.items()), counts


# The option, the setting and the API ------------------------------------------


@pytest.fixture
def source(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("TABALYST_HOME", str(tmp_path / "home"))
    path = tmp_path / "small.csv"
    path.write_text("id,city\n1,Paris\n2,Lyon\n3,Nice\n", encoding="utf-8")
    return path


def _language(page: Path) -> str:
    found = re.search(r'<html lang="([^"]+)"', page.read_text(encoding="utf-8"))
    assert found is not None
    return found.group(1)


def test_the_option_wins_over_the_setting(source, tmp_path):
    config = tmp_path / "settings.json"
    config.write_text('{"report": {"language": "fr"}}', encoding="utf-8")
    run = CliRunner().invoke
    page = tmp_path / "small.html"

    assert run(app, ["report", str(source), "-c", str(config)]).exit_code == 0
    assert _language(page) == "fr"
    result = run(
        app, ["report", str(source), "-c", str(config), "--language", "en", "-f"]
    )
    assert result.exit_code == 0, result.output
    assert _language(page) == "en"


def test_an_unknown_language_stops_before_any_file_is_written(source, tmp_path):
    result = CliRunner().invoke(app, ["report", str(source), "--language", "es"])

    assert result.exit_code != 0
    assert "Unknown report language: 'es'" in result.output
    assert not (tmp_path / "small.html").exists()
    with pytest.raises(ConfigurationError):
        analyze(source, tmp_path / "other.html", language="es")
    assert not (tmp_path / "other.html").exists()


def test_the_option_is_hidden_until_the_page_is_translated():
    assert "--language" not in CliRunner().invoke(app, ["report", "--help"]).output


def test_analyze_takes_the_language(source, tmp_path):
    analyze(source, tmp_path / "api.html", language="fr")

    assert _language(tmp_path / "api.html") == "fr"


def test_insights_pages_stay_in_english_until_their_lot(source, tmp_path):
    config = tmp_path / "settings.json"
    config.write_text('{"report": {"language": "fr"}}', encoding="utf-8")

    assert generate_insights([source], config_path=config).succeeded
    assert _language(tmp_path / "small.insights.html") == "en"
