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
        (lambda: about(0.001), "less than 1%", "moins de 1\u00a0%"),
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
        assert overview_share(fact) == "plus de 99,99\u00a0%"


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
        "compare",
        "compare_details",
        "compare_files",
        "compare_files_details",
        "compare_parts",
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


# The words and the sentences written in Python (lot 1) ------------------------


def _use_catalogue(tmp_path, monkeypatch, messages: dict[str, str]) -> None:
    """A French catalogue of ``messages`` in place of the one of the package."""
    path = tmp_path / "locales" / "fr" / "LC_MESSAGES" / "tabalyst.mo"
    path.parent.mkdir(parents=True)
    header = "Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n > 1);\n"
    path.write_bytes(_catalogue({"": header, **messages}))
    monkeypatch.setattr(i18n, "files", lambda _: tmp_path)
    i18n._catalogue.cache_clear()


@pytest.fixture
def catalogue(tmp_path, monkeypatch):
    """``_use_catalogue`` with its cache cleared on both sides of the test."""
    yield lambda messages: _use_catalogue(tmp_path, monkeypatch, messages)
    i18n._catalogue.cache_clear()


def test_a_marked_text_is_kept_and_translated_where_it_is_printed(catalogue):
    table = {"a": i18n.N_("Column"), "b": i18n.N_("Row")}
    catalogue({"Column": "Colonne"})

    assert table == {"a": "Column", "b": "Row"}
    with use_language("fr"):
        assert i18n.translated(table) == {"a": "Colonne", "b": "Row"}
        assert i18n.word(table, "a") == "Colonne"
    assert i18n.translated(table) == table


def test_a_word_read_in_a_context_has_a_translation_of_its_own(catalogue):
    catalogue({"Numeric": "Nombre", "menu\x04Numeric": "Nombres"})

    with use_language("fr"):
        assert gettext("Numeric") == "Nombre"
        assert i18n.pgettext("menu", "Numeric") == "Nombres"
        assert i18n.pgettext("other", "Numeric") == "Numeric"
        assert _environment().from_string("{{ pgettext('menu', 'Numeric') }}").render() == (
            "Nombres"
        )
    assert i18n.pgettext("menu", "Numeric") == "Numeric"
    with use_language(PSEUDO):
        assert i18n.pgettext("menu", "Numeric") == "\u27e6Numeric\u27e7"


def test_a_code_without_a_word_is_shown_as_it_is_or_as_its_default():
    table = {"a": i18n.N_("Column")}

    assert i18n.word(table, "z") == "z"
    assert i18n.word(table, "z", "unknown") == "unknown"


def test_a_pair_of_forms_is_kept_for_a_count_to_choose(catalogue):
    forms = i18n.NP_("column", "columns")
    catalogue({"column\0columns": "colonne\0colonnes"})

    assert forms == ("column", "columns")
    with use_language("fr"):
        assert [ngettext(*forms, n) for n in (0, 1, 2)] == ["colonne", "colonne", "colonnes"]
    assert [ngettext(*forms, n) for n in (0, 1, 2)] == ["columns", "column", "columns"]


def test_a_plain_word_takes_the_singular_form_of_its_plural_entry(catalogue):
    """A catalogue holds one entry by English text: ``pattern`` in a table and
    ``1 pattern``, ``2 patterns`` beside a figure are one plural entry."""
    catalogue({"pattern\0patterns": "motif\0motifs"})

    with use_language("fr"):
        assert gettext("pattern") == "motif"
        assert gettext("something else") == "something else"


def test_the_catalogue_files_are_up_to_date():
    """The three files are the result of the three steps: nobody edits ``.pot`` by hand."""
    script = Path(tabalyst.__file__).parents[2] / "scripts" / "i18n_catalog.py"
    if not script.is_file():
        pytest.skip("the catalogue script is not part of an installed package")
    import importlib.util

    spec = importlib.util.spec_from_file_location("i18n_catalog", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.stale() == [], "run: python scripts/i18n_catalog.py all"


def test_the_catalogue_files_do_not_name_the_version_of_babel():
    """Another version of Babel that finds the same texts writes the same files."""
    locales = SOURCES / "locales"
    files = [path for path in locales.rglob("tabalyst.*") if path.suffix in {".pot", ".po", ".mo"}]

    assert len(files) >= 3
    for path in files:
        assert re.search(rb"Generated-By: Babel \d", path.read_bytes()) is None, path.name


def test_a_text_with_two_plural_forms_is_refused_and_a_plain_use_of_it_is_not():
    script = Path(tabalyst.__file__).parents[2] / "scripts" / "i18n_catalog.py"
    if not script.is_file():
        pytest.skip("the catalogue script is not part of an installed package")
    import importlib.util

    spec = importlib.util.spec_from_file_location("i18n_catalog", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    plural = ("a.py", 1, ("value", "values"), [], None)
    plain = ("b.py", 2, "value", [], None)
    other = ("c.py", 3, ("value", "valeurs"), [], None)
    module._refuse_clashes([plural, plain])
    with pytest.raises(SystemExit):
        module._refuse_clashes([plural, other])


def test_every_catalogue_text_with_variables_has_the_same_ones_in_both_forms():
    """A plural entry whose forms name different variables cannot be formatted by one call."""
    pot = Path(tabalyst.__file__).parent / "locales" / "tabalyst.pot"
    text = pot.read_text(encoding="utf-8")
    variables = re.compile(r"\{(\w+)\}")
    bad: list[str] = []
    for block in text.split("\n\n"):
        one = re.search(r'^msgid ((?:".*"\n?)+)', block, re.MULTILINE)
        many = re.search(r'^msgid_plural ((?:".*"\n?)+)', block, re.MULTILINE)
        if one and many and set(variables.findall(one.group(1))) - set(
            variables.findall(many.group(1))
        ) - {"count"}:
            bad.append(one.group(1)[:60])
    assert bad == []


_VARIABLES = re.compile(r"\{[A-Za-z_]\w*(?:[!:][^{}]*)?\}|%\(\w+\)[sd]|%%")
_TAGS = re.compile(r"</?([a-z]+)")


def _shape(text: str) -> tuple[list[str], list[str]]:
    """What a translation must keep of its English text: the variables and the tags."""
    return sorted(_VARIABLES.findall(text)), sorted(_TAGS.findall(text))


def _catalogue_defects(catalogue) -> dict[str, list[str]]:
    """The entries of a catalogue that control 4 refuses, by kind."""
    defects: dict[str, list[str]] = {"missing": [], "fuzzy": [], "changed": [], "dash": []}
    for message in catalogue:
        if not message.id:
            continue
        sources = message.id if isinstance(message.id, tuple) else (message.id,)
        forms = message.string if isinstance(message.string, tuple) else (message.string,)
        if not all(forms):
            defects["missing"].append(sources[0])
            continue
        if message.fuzzy:
            defects["fuzzy"].append(sources[0])
        for index, form in enumerate(forms):
            if _shape(form) != _shape(sources[min(index, len(sources) - 1)]):
                defects["changed"].append(f"{sources[0]!r} -> {form!r}")
            if "\u2014" in form:
                defects["dash"].append(form)
    return defects


@pytest.mark.parametrize(
    "language", [language for language in i18n.LANGUAGES if language != "en"]
)
def test_every_text_of_the_catalogue_is_translated_with_the_variables_of_the_english(
    language,
):
    """Control 4: a text missing, marked fuzzy, or that lost or gained a variable or a tag
    of the English one fails, so a page never prints half in English or breaks a format.
    The translations never use the em dash either."""
    pofile = pytest.importorskip("babel.messages.pofile")
    path = SOURCES / "locales" / language / "LC_MESSAGES" / "tabalyst.po"
    with path.open("rb") as stream:
        catalogue = pofile.read_po(stream, locale=language)
    assert _catalogue_defects(catalogue) == {
        "missing": [],
        "fuzzy": [],
        "changed": [],
        "dash": [],
    }


def test_control_4_finds_a_missing_a_fuzzy_and_a_changed_translation():
    catalog = pytest.importorskip("babel.messages.catalog")
    catalogue = catalog.Catalog(locale="fr")
    catalogue.add("Column", "")
    catalogue.add("Row", "Ligne", flags=["fuzzy"])
    catalogue.add("{count} values", "valeurs")
    catalogue.add(("%(num)s column", "%(num)s columns"), ("%(num)s colonne", "colonnes"))
    catalogue.add("<b>{n}</b> rows", "{n} lignes")
    catalogue.add("Values", "Valeurs \u2014 toutes")
    catalogue.add("Kept", "Gardé")

    defects = _catalogue_defects(catalogue)

    assert defects["missing"] == ["Column"]
    assert defects["fuzzy"] == ["Row"]
    assert [line.split(" -> ")[0] for line in defects["changed"]] == [
        "'{count} values'",
        "'%(num)s column'",
        "'<b>{n}</b> rows'",
    ]
    assert defects["dash"] == ["Valeurs \u2014 toutes"]


def _limit_diagnostic(code: str, message: str, **extra):
    from tabalyst.scanner.models import Diagnostic

    return Diagnostic(
        code=code,
        level="warning",
        message=message,
        count=extra.pop("count", 1),
        dataset=None,
        field=extra.pop("field", None),
        detector=None,
        details=extra.pop("details", {}),
        locations=[],
    )


def test_a_limit_of_the_scan_is_written_again_in_the_language_of_the_page(catalogue):
    from types import SimpleNamespace

    from tabalyst.report_sections import printed_diagnostic
    from tabalyst.scanner.config import LimitSettings
    from tabalyst.scanner.diagnostic_texts import LIMIT_TEXTS, english_limit_text

    limits = LimitSettings()
    stored = english_limit_text("field_limit", max_fields=limits.max_fields)
    diagnostic = _limit_diagnostic("field_limit", stored)
    dataset = SimpleNamespace(fields=[], id="d")
    catalogue({LIMIT_TEXTS["field_limit"]: "Plus de {max_fields} chemins de champs."})

    assert printed_diagnostic(diagnostic, dataset, limits) == stored
    with use_language("fr"):
        assert (
            printed_diagnostic(diagnostic, dataset, limits)
            == f"Plus de {limits.max_fields} chemins de champs."
        )


def test_a_limit_scanned_with_other_settings_keeps_the_sentence_the_scan_stored(catalogue):
    from types import SimpleNamespace

    from tabalyst.report_sections import printed_diagnostic
    from tabalyst.scanner.config import LimitSettings
    from tabalyst.scanner.diagnostic_texts import LIMIT_TEXTS, english_limit_text

    limits = LimitSettings()
    stored = english_limit_text("depth_limit", max_depth=limits.max_depth + 1)
    diagnostic = _limit_diagnostic("depth_limit", stored)
    catalogue({LIMIT_TEXTS["depth_limit"]: "Contenu au-delà de {max_depth} niveaux."})

    with use_language("fr"):
        assert printed_diagnostic(diagnostic, SimpleNamespace(fields=[], id="d"), limits) == stored


def test_the_measures_a_field_left_limited_are_named_by_the_diagnostic():
    from types import SimpleNamespace

    from tabalyst.report_sections import printed_diagnostic
    from tabalyst.scanner.config import LimitSettings
    from tabalyst.scanner.diagnostic_texts import english_limit_text

    stored = english_limit_text("measures_limited", field="Amount", measures="median, mode")
    diagnostic = _limit_diagnostic(
        "measures_limited", stored, field="f1", details={"measures": ["median", "mode"]}
    )
    dataset = SimpleNamespace(fields=[SimpleNamespace(id="f1", display="Amount")], id="d")

    assert printed_diagnostic(diagnostic, dataset, LimitSettings()) == stored


def test_a_pair_of_columns_is_named_from_its_two_columns_and_its_feature(catalogue):
    from types import SimpleNamespace

    from tabalyst.report_deep import pair_display

    pair = SimpleNamespace(
        field="a", partner="b", display="A and B (prefix)", parameters={"feature": "prefix"}
    )
    alone = SimpleNamespace(field="a", partner=None, display="A", parameters={})
    catalogue(
        {
            "{first} and {second}": "{first} et {second}",
            "{names} ({feature})": "{names} ({feature})",
            "prefix": "préfixe",
        }
    )
    displays = {"a": "A", "b": "B"}

    assert pair_display(pair, displays) == "A and B (prefix)"
    assert pair_display(pair, None) == "A and B (prefix)"
    assert pair_display(pair, {"a": "A"}) == "A and B (prefix)"
    assert pair_display(alone, displays) == "A"
    with use_language("fr"):
        assert pair_display(pair, displays) == "A et B (préfixe)"


def test_the_names_of_a_block_are_cut_out_of_one_sentence_the_language_writes():
    from tabalyst.report_insights import MissingBlock, block_line

    block = MissingBlock(
        fields=("a", "b", "c"), displays=("A", "B", "C"), records=5, share=0.912, exact=True
    )
    line = block_line(block)

    assert [(part.text, part.code) for part in line.parts] == [
        ("A", True),
        (", ", False),
        ("B", True),
        (" and ", False),
        ("C", True),
        (
            (
                " go missing together: 5 records lack all three, at least 91.2% of the "
                "records that lack any one of them."
            ),
            False,
        ),
    ]
