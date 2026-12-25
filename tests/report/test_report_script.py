# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The texts of ``report.js`` come from the page, in its language (docs/dev/report/i18n.md 4)."""

import json
import re
from importlib.resources import files

from tabalyst.i18n import PSEUDO, PSEUDO_MARKS, use_language
from tabalyst.report_script import chart_script, chart_texts, script, script_texts

SCRIPT = files("tabalyst").joinpath("static/report.js").read_text(encoding="utf-8")


def _leaves(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _leaves(item)]
    if isinstance(value, list):
        return [text for item in value for text in _leaves(item)]
    return []


def test_every_text_the_script_reads_is_given_by_the_page():
    texts = script_texts()
    menu = texts["menu"]
    assert isinstance(menu, dict)

    assert set(re.findall(r"\bT\.(\w+)", SCRIPT)) <= set(texts)
    assert set(re.findall(r"\bM\.(\w+)", SCRIPT)) <= set(menu)


def test_the_script_writes_no_sentence_of_its_own():
    # Every English text of the table is one the script no longer holds.
    kept = [
        text
        for text in _leaves(script_texts())
        if any(f"{quote}{text}{quote}" in SCRIPT for quote in "'\"`")
        or (" " in text.strip() and text.strip(" ,") in SCRIPT)
    ]

    assert kept == []


def test_the_texts_are_set_before_the_script_in_the_active_language():
    english = script()
    with use_language(PSEUDO):
        pseudo = script()

    opening, closing = PSEUDO_MARKS
    table = json.loads(
        pseudo.split("\n", 1)[0].removeprefix("window.TABALYST_TEXT=").rstrip(";")
    )
    assert english.startswith("window.TABALYST_TEXT={")
    assert english.endswith(SCRIPT)
    assert all(
        text.startswith(opening) and text.endswith(closing) for text in _leaves(table)
    )


def test_a_translation_can_never_close_the_script_element(monkeypatch):
    monkeypatch.setattr(
        "tabalyst.report_script.gettext", lambda message: "</script><b>" + message
    )

    assert "</script>" not in script().split("\n", 1)[0]


def test_every_text_a_chart_script_reads_is_given_by_the_page():
    for name in ("charts", "charts_relationships"):
        code = files("tabalyst").joinpath(f"static/{name}.js").read_text(encoding="utf-8")
        texts = chart_texts(name)

        assert set(re.findall(r"\bT\.(\w+)", code)) <= set(texts)
        # A chart script writes no sentence of its own.
        kept = [
            text
            for text in _leaves(texts)
            if " " in text and any(f"{quote}{text}{quote}" in code for quote in "'\"`")
        ]
        assert kept == []


def test_the_chart_texts_are_set_before_the_script_in_the_active_language():
    with use_language(PSEUDO):
        pseudo = chart_script("charts")

    opening, closing = PSEUDO_MARKS
    table = json.loads(
        pseudo.split("\n", 1)[0].removeprefix("window.TABALYST_CHART_TEXT=").rstrip(";")
    )
    assert chart_script("charts").startswith("window.TABALYST_CHART_TEXT={")
    assert all(text.startswith(opening) and text.endswith(closing) for text in _leaves(table))
