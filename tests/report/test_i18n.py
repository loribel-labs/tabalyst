# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The active language, its texts and its figures (docs/dev/report/i18n.md 3 to 5)."""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

import tabalyst
from tabalyst import i18n
from tabalyst.config import PresentationSettings, SettingsFile, settings_from_layer
from tabalyst.errors import ConfigurationError
from tabalyst.i18n import (
    PSEUDO,
    active_language,
    check_language,
    gettext,
    ngettext,
    num,
    num_text,
    use_language,
)
from tabalyst.report_config import ReportConfig
from tabalyst.report_guide_labels import about, plain_number
from tabalyst.report_labels import format_number
from tabalyst.report_overview import _share as overview_share
from tabalyst.report_preview import percent_text
from tabalyst.reporting import (
    _environment,
    format_compact,
    format_seconds,
    format_size,
    percent_width,
)
from tabalyst.scanner.config import ScanConfig
from tabalyst.summary_models import OverviewFact

SOURCES = Path(tabalyst.__file__).parent


def _catalogue(messages: dict[str, str]) -> bytes:
    """A compiled catalogue (``.mo``), as msgfmt writes it."""
    pairs = sorted((key.encode(), value.encode()) for key, value in messages.items())
    count, start = len(pairs), 28
    ids = b"".join(key + b"\0" for key, _ in pairs)
    texts = b"".join(value + b"\0" for _, value in pairs)
    offsets: list[tuple[int, int]] = []
    for part, base in ((0, start + 16 * count), (1, start + 16 * count + len(ids))):
        at = base
        for pair in pairs:
            offsets.append((len(pair[part]), at))
            at += len(pair[part]) + 1
    header = struct.pack("<7I", 0x950412DE, 0, count, start, start + 8 * count, 0, 0)
    return (
        header + b"".join(struct.pack("<2I", *item) for item in offsets) + ids + texts
    )


@pytest.fixture
def french(tmp_path, monkeypatch):
    """A French catalogue of a few texts, in place of the one of the package."""
    path = tmp_path / "locales" / "fr" / "LC_MESSAGES" / "tabalyst.mo"
    path.parent.mkdir(parents=True)
    path.write_bytes(
        _catalogue(
            {
                "": "Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n > 1);\n",
                "Column": "Colonne",
                "%(count)s column is empty.\0%(count)s columns are empty.": (
                    "%(count)s colonne est vide.\0%(count)s colonnes sont vides."
                ),
                "Named %(name)s": "Nom : %(name)s",
            }
        )
    )
    monkeypatch.setattr(i18n, "files", lambda _: tmp_path)
    i18n._catalogue.cache_clear()
    yield
    i18n._catalogue.cache_clear()


def test_english_is_active_outside_a_rendering():
    assert active_language() == "en"


def test_the_language_is_restored_after_the_block_even_on_an_error():
    with pytest.raises(ValueError), use_language("fr"):
        assert active_language() == "fr"
        with use_language("en"):
            assert active_language() == "en"
        with use_language(None):
            assert active_language() == "fr"
        raise ValueError

    assert active_language() == "en"


@pytest.mark.parametrize("value", ["es", "FR", "", PSEUDO])
def test_an_unknown_language_is_a_clear_error(value):
    with pytest.raises(ConfigurationError, match="Choose one of: en, fr"):
        check_language(value)


def test_the_setting_accepts_the_languages_of_the_report_only():
    assert settings_from_layer({}).report.language == "en"
    assert settings_from_layer({"report": {"language": "fr"}}).report.language == "fr"
    with pytest.raises(ConfigurationError, match="report.language"):
        settings_from_layer({"report": {"language": "es"}})


def test_the_language_is_not_among_the_settings_the_profile_stores():
    settings = SettingsFile.model_validate({"report": {"language": "fr"}})

    assert "language" not in PresentationSettings.model_fields
    assert (
        "language"
        not in ReportConfig.from_settings(settings, ScanConfig()).model_dump()
    )


def test_a_text_without_translation_stays_in_english(french):
    with use_language("fr"):
        assert gettext("Column") == "Colonne"
        assert gettext("Row") == "Row"
    assert gettext("Column") == "Column"


@pytest.mark.parametrize(
    ("number", "english", "translated"),
    [
        (0, "%(count)s columns are empty.", "%(count)s colonne est vide."),
        (1, "%(count)s column is empty.", "%(count)s colonne est vide."),
        (2, "%(count)s columns are empty.", "%(count)s colonnes sont vides."),
    ],
)
def test_the_plural_follows_the_language(french, number, english, translated):
    forms = ("%(count)s column is empty.", "%(count)s columns are empty.")

    assert ngettext(*forms, number) == english
    with use_language("fr"):
        assert ngettext(*forms, number) == translated


def test_templates_translate_sentences_and_escape_their_values(french):
    source = (
        "{{ _('Column') }}|{{ _('Named %(name)s', name=name) }}|"
        "{% trans count=n %}{{ count }} column is empty."
        "{% pluralize %}{{ count }} columns are empty.{% endtrans %}"
    )
    with use_language("fr"):
        page = _environment().from_string(source).render(name="<b>", n=0)
    english = _environment().from_string(source).render(name="<b>", n=0)

    assert page == "Colonne|Nom : &lt;b&gt;|0 colonne est vide."
    assert english == "Column|Named &lt;b&gt;|0 columns are empty."


def test_the_test_language_marks_every_translated_text():
    with use_language(PSEUDO):
        assert gettext("Column") == "\u27e6Column\u27e7"
        assert ngettext("a row", "rows", 3) == "\u27e6rows\u27e7"
        assert num(1234.5, ",.1f") == "1,234.5"


@pytest.mark.parametrize(
    ("write", "english", "french_text"),
    [
        (lambda: num(1234567), "1,234,567", "1\u202f234\u202f567"),
        (lambda: num(-1234.5, ",.2f"), "-1,234.50", "-1\u202f234,50"),
        (lambda: num(0.125, ".1%"), "12.5%", "12,5\u00a0%"),
        (lambda: num(0.5, "+.3f"), "+0.500", "+0,500"),
        (lambda: num_text("<0.01%"), "<0.01%", "<0,01\u00a0%"),
        (lambda: format_number(1234.5), "1,234.5", "1\u202f234,5"),
        (lambda: format_number(12345678901.0 * 10), "1.2346e+11", "1,2346e+11"),
        (lambda: percent_text(99.996), ">99.99%", ">99,99\u00a0%"),
        (lambda: about(0.001), "less than 1%", "less than 1\u00a0%"),
        (lambda: plain_number(2.50), "2.5", "2,5"),
        (lambda: format_seconds(1.20), "1.2", "1,2"),
        (lambda: format_compact(999), "999", "999"),
        (lambda: format_compact(99_940), "99.9K", "99,9\u00a0k"),
        (lambda: format_compact(999_960), "1.0M", "1,0\u00a0M"),
        (lambda: format_compact(-2_500_000_000), "-2.5B", "-2,5\u00a0Md"),
        (lambda: format_size(348_160), "340.0 KB", "340,0\u00a0Ko"),
        (lambda: format_size(3 * 1024**2), "3.0 MB", "3,0\u00a0Mo"),
        # A CSS length keeps its point.
        (lambda: percent_width(12.5), "12.50", "12.50"),
    ],
)
def test_figures_follow_the_language(write, english, french_text):
    assert write() == english
    with use_language("fr"):
        assert write() == french_text


def test_a_share_rounded_to_everything_is_not_written_so_in_any_language():
    fact = OverviewFact(name="top_share", value=0.99999, accuracy="exact")

    assert overview_share(fact) == "more than 99.99%"
    with use_language("fr"):
        assert overview_share(fact) == "more than 99,99\u00a0%"


def test_the_report_modules_write_no_figure_without_the_language():
    """A bare format is a figure that stays English in every page (i18n.md 5)."""
    bare = re.compile(r"\{[^{}:!]+:\+?(?:,(?:\.\d+[f%g])?|\.\d+[f%g])\}")
    # A CSS length, and the steps of a rounding whose result goes through ``num_text``.
    allowed = (
        'environment.filters["width"] = ',
        'return f"{value:.2f}"',
        'text = f"{value:.1f}" if round(value, 1) < 100',
    )
    found = [
        f"{path.name}:{number}: {line.strip()}"
        for path in sorted([*SOURCES.glob("report_*.py"), SOURCES / "reporting.py"])
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if bare.search(line)
        and "num_text(" not in line
        and not line.strip().startswith(allowed)
    ]
    assert found == []


@pytest.mark.parametrize(
    "name",
    [
        "report",
        "report_parts",
        "column",
        "column_parts",
        "patterns",
        "characters",
        "insights",
        "charts",
        "charts_relationships",
    ],
)
def test_the_templates_write_no_figure_without_the_language(name):
    text = (SOURCES / "templates" / f"{name}.html").read_text(encoding="utf-8")
    bare = [
        text[max(0, match.start() - 60) : match.end()]
        for match in re.finditer(r"'%[+.\d]*f' *\| *format|round\(\d\)\)? *\}\}%", text)
        if not re.search(r"(?:width|--w):\{\{[^{}]*$", text[: match.start()])
    ]
    assert bare == []
    # ``_`` is the translation function: a template that assigns it loses it.
    assert "set _ " not in text
