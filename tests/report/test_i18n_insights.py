# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The Insights pages in every language (controls 2 and 3 of docs/dev/report/i18n.md 6)."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest
from i18n_helpers import (
    ENGLISH_FIGURE,
    page_texts,
    profile_strings,
    rendered_insights,
    unmarked,
)
from typer.testing import CliRunner

from tabalyst import generate_insights
from tabalyst.cli import app
from tabalyst.i18n import PSEUDO, use_language
from tabalyst.report_script import insights_script, insights_texts
from tabalyst.reporting import load_profile

ROWS = 1_500
# Texts of the Insights pages that cannot be translated: never raise it (the pages are translated).
UNTRANSLATABLE = 0
DEMO = Path(__file__).resolve().parents[2] / "examples" / "showcase" / "insurance-insights"
# The figure of a rule, written in the sentence itself.
FIXED = re.compile(r"beyond 1\.5 interquartile ranges|1\.5× IQR")


def _source(directory: Path) -> Path:
    """Numbers, dates, categories, an identifier and texts, with blanks."""
    path = directory / "orders.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["order_id", "city", "status", "amount", "units", "day", "note"])
        for n in range(ROWS):
            writer.writerow(
                [
                    f"A{n:05d}",
                    ("Paris", "Lyon", "Nice", "Lille", "Metz", "Brest")[n % 6],
                    "" if n % 7 == 0 else ("open", "closed", "Closed")[n % 3],
                    f"{(n * 37 % 9000) + n % 10 / 10:.2f}",
                    n % 40 * 250,
                    f"{2020 + n % 5}-{n % 12 + 1:02d}-{n % 28 + 1:02d}",
                    "" if n % 7 == 0 else f"note {n} of the clerk",
                ]
            )
    return path


@pytest.fixture(scope="module")
def insights(tmp_path_factory) -> dict[str, Path]:
    """The Insights of one source by language, each in its own folder."""
    root = tmp_path_factory.mktemp("insights-i18n")
    patch = pytest.MonkeyPatch()
    source = _source(root)
    folders = {}
    for language in ("en", "fr"):
        patch.setenv("TABALYST_HOME", str(root / f"home-{language}"))
        folders[language] = root / language
        batch = generate_insights(
            [source], output_dir=root / language, language=language, confirmed=True
        )
        assert batch.succeeded, batch.failures
    patch.undo()
    return folders


def _pages(folder: Path) -> dict[str, str]:
    return {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(folder.rglob("*.html"))
    }


def _by_file_name(folder: Path) -> dict[str, str]:
    return {Path(name).name: page for name, page in _pages(folder).items()}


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
        return {k: _timeless(v) for k, v in value.items() if k not in MEASURED}
    return [_timeless(v) for v in value] if isinstance(value, list) else value


def test_the_insights_profile_does_not_depend_on_the_language(insights):
    profiles = [
        _timeless(json.loads((insights[language] / "orders.insights.json").read_text(encoding="utf-8")))
        for language in ("en", "fr")
    ]

    assert profiles[0] == profiles[1]


def test_every_insights_page_declares_its_language(insights):
    for language in ("en", "fr"):
        pages = _pages(insights[language])
        assert len(pages) > 3
        for name, page in pages.items():
            assert f'<html lang="{language}"' in page, name


def test_a_french_insights_page_keeps_no_english_sentence(insights):
    pages = _by_file_name(insights["fr"])
    main = pages["orders.insights.html"]
    for sentence in ("Dataset insights", "Skip to insights", "Print / PDF"):
        assert sentence not in main
    columns = [page for name, page in pages.items() if name.startswith("col-")]
    assert columns
    for page in columns:
        for sentence in ("Skip to column insights", "Column insights", "All columns"):
            assert sentence not in page
    assert any("Chiffres clés" in page for page in columns)


def test_every_insights_script_gets_its_texts_first_in_the_language_of_its_page(insights):
    for language in ("en", "fr"):
        scripted = [
            page
            for page in _pages(insights[language]).values()
            if "const T = window.TABALYST_INSIGHTS_TEXT" in page
        ]
        assert scripted
        for page in scripted:
            texts = page.find("window.TABALYST_INSIGHTS_TEXT={")
            assert 0 <= texts < page.find("const T = window.TABALYST_INSIGHTS_TEXT")
    assert '"legend": "Légende"' in "".join(_pages(insights["fr"]).values())
    assert '"legend": "Legend"' in "".join(_pages(insights["en"]).values())


def test_the_script_reads_only_texts_the_page_gives_it():
    code = (Path(__file__).resolve().parents[2] / "src" / "tabalyst" / "static" / "insights.js").read_text(
        encoding="utf-8"
    )
    read = set(re.findall(r"\bT\.([A-Za-z]+)", code))
    given = set(insights_texts())

    assert read <= given, sorted(read - given)
    assert given <= read, sorted(given - read)


def test_the_script_writes_its_figures_as_the_language_does():
    code = insights_script()

    assert "const locale = fr ? 'fr-FR' : 'en-US'" in code
    assert "toLocaleString('en-US'" not in code


def test_the_texts_of_the_script_follow_the_language():
    with use_language("fr"):
        french = insights_texts()
    with use_language("en"):
        english = insights_texts()

    assert english["legend"] == "Legend" and french["legend"] == "Légende"
    assert english["cumulative"] == "Cumulative %" and french["cumulative"] == "% cumulé"
    assert english["units"] == {"T": "T", "B": "B", "M": "M", "k": "k"}
    assert french["units"] == {"T": "\u00a0Bn", "B": "\u00a0Md", "M": "\u00a0M", "k": "\u00a0k"}


def test_french_insights_pages_write_their_figures_in_french(insights):
    known = profile_strings(load_profile(insights["fr"] / "orders.insights.json"))
    left = [
        (name, text)
        for name, page in _pages(insights["fr"]).items()
        for text in page_texts(page)
        if text not in known and ENGLISH_FIGURE.search(FIXED.sub("", text))
    ]

    assert left == []
    assert "1\u202f500" in _by_file_name(insights["fr"])["orders.insights.html"]


def test_no_insights_page_gains_a_text_that_cannot_be_translated(tmp_path):
    profile = load_profile(DEMO / "insights.json")
    known = profile_strings(profile)
    # The name of the file without its extension is printed apart from it.
    known |= {Path(text).stem for text in known if text.endswith((".csv", ".json"))}
    left: set[str] = set()
    for page in rendered_insights(profile, tmp_path, PSEUDO).values():
        left |= set(unmarked(page, known))

    assert len(left) <= UNTRANSLATABLE, sorted(left)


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


def test_the_setting_gives_the_language_of_the_insights_pages(source, tmp_path):
    config = tmp_path / "settings.json"
    config.write_text('{"report": {"language": "fr"}}', encoding="utf-8")

    assert generate_insights([source], config_path=config, confirmed=True).succeeded
    assert _language(tmp_path / "small.insights.html") == "fr"


def test_the_option_wins_over_the_setting_for_the_insights_pages(source, tmp_path):
    config = tmp_path / "settings.json"
    config.write_text('{"report": {"language": "fr"}}', encoding="utf-8")
    result = CliRunner().invoke(
        app, ["insights", str(source), "-c", str(config), "--language", "en", "-y"]
    )

    assert result.exit_code == 0, result.output
    assert _language(tmp_path / "small.insights.html") == "en"


def test_an_unknown_language_stops_before_any_insights_file_is_written(source, tmp_path):
    result = CliRunner().invoke(app, ["insights", str(source), "--language", "es", "-y"])

    assert result.exit_code != 0
    assert not (tmp_path / "small.insights.html").exists()


def test_the_insights_option_is_hidden_until_the_documentation_shows_it():
    assert "--language" not in CliRunner().invoke(app, ["insights", "--help"]).output
