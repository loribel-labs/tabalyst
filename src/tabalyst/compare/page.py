# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web page of a comparison, rendered from its ``tabalyst.compare`` document alone.

It reads none of the CSV files and loads nothing from outside. ``details.py`` has
the detail pages, which load a chart library.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import DictLoader, Environment

from tabalyst.compare.document import CompareDocument
from tabalyst.compare.labels import nature_words, script_texts, status_words
from tabalyst.i18n import DEFAULT_LANGUAGE, use_language
from tabalyst.reporting import _environment

if TYPE_CHECKING:
    from tabalyst.compare.details import DetailLinks

PAGE_SUFFIX = ".html"
GENERATOR_META = "Tabalyst Compare"
"""The ``generator`` meta of the page, which tells an earlier page from a foreign file."""


def compare_page_path(document: Path) -> Path:
    """Beside the document, with the extension ``.html``
    (``orders.compare.json`` gives ``orders.compare.html``)."""
    return document.with_suffix(PAGE_SUFFIX)


def static(name: str) -> str:
    """The text of a file of ``static/``, to inline in a page."""
    return files("tabalyst").joinpath(f"static/{name}").read_text(encoding="utf-8")


def environment() -> Environment:
    """The template environment of the pages of Compare: the one of the report, with
    the templates of Compare to load by name. It writes in the active language."""
    environment = _environment()
    environment.loader = DictLoader(
        {
            name: files("tabalyst")
            .joinpath(f"templates/{name}")
            .read_text(encoding="utf-8")
            for name in (
                "compare.html",
                "compare_files.html",
                "compare_parts.html",
                "compare_details.html",
                "compare_files_details.html",
            )
        }
    )
    return environment


def repair_columns(document: CompareDocument) -> list[int]:
    """The positions, from 1, of the columns with a value that differs from the reference
    at the start or in a compared file, in the rows that the three files have."""
    repairs = [item.repair.columns for item in document.compared if item.repair]
    return [
        position
        for position, same in enumerate(zip(*repairs, strict=True), start=1)
        if any(entry.different_at_start or entry.new for entry in same)
    ]


# The values are what the templates read, of any type.
def view(document: CompareDocument) -> dict[str, Any]:
    """What every page of a comparison reads. ``item``, ``rows`` and ``values`` are for
    the pages of one compared file, ``files`` for those of several. Its words are those of
    the active language."""
    compared = document.compared[0]
    return {
        "doc": document,
        "files": document.compared,
        "item": compared,
        "rows": compared.rows,
        "values": compared.values,
        "nature_labels": nature_words(),
        "status_labels": status_words(),
        "script_texts": script_texts(),
        "repair_columns": repair_columns(document),
        "theme_css": static("theme.css"),
        "compare_css": static("compare.css"),
    }


def render_compare_page(
    document: CompareDocument,
    details: DetailLinks | None = None,
    *,
    language: str = DEFAULT_LANGUAGE,
) -> str:
    """The page of a comparison, as one self-contained HTML text. ``details`` links it
    to its detail pages, when they are written. ``language`` is the one of the page
    alone: the document has none. Raises ``ConfigurationError`` for an unknown one."""
    with use_language(language):
        return _render(document, details)


def _render(document: CompareDocument, details: DetailLinks | None) -> str:
    if len(document.compared) > 1:
        return _render_several(document, details)
    compared = document.compared[0]
    return (
        environment()
        .get_template("compare.html")
        .render(
            **view(document),
            details=details,
            generator_meta=GENERATOR_META,
            changed_columns=[
                (position, entry)
                for position, entry in enumerate(compared.columns, start=1)
                if entry.different
            ],
            same_columns=[
                entry.column for entry in compared.columns if not entry.different
            ],
            script=static("compare.js"),
        )
    )


def _render_several(document: CompareDocument, details: DetailLinks | None) -> str:
    # details.py imports this module for its templates.
    from tabalyst.compare.details import column_pages

    return (
        environment()
        .get_template("compare_files.html")
        .render(
            **view(document),
            details=details,
            generator_meta=GENERATOR_META,
            pages=[page for page in column_pages(document) if page.different],
            same_columns=[
                entry.column
                for entry in document.across_files.columns
                if not entry.different
            ],
            # The keys of the reference are the same whatever the compared file.
            reference_notices=[
                notice
                for notice in document.compared[0].notices
                if notice.code in ("reference_keys_repeated", "reference_keys_empty")
            ],
            script=static("compare.js"),
        )
    )
