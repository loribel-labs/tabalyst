# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web page of a comparison, rendered from its ``tabalyst.compare`` document alone.

It reads none of the CSV files and loads nothing from outside. ``details.py`` has
the detail pages, which load a chart library.
"""

from __future__ import annotations

from dataclasses import replace
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import DictLoader, Environment

from tabalyst.compare.document import CompareDocument
from tabalyst.compare.labels import (
    date_gap_words,
    interval_words,
    nature_words,
    number_gap_words,
    script_texts,
    status_words,
)
from tabalyst.compare.natures import NATURES, Nature
from tabalyst.compare.result import start_statuses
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
                "compare_columns.html",
                "compare_columns_details.html",
                "compare_files.html",
                "compare_parts.html",
                # The logo, so that every report has the same one.
                "report_parts.html",
                "compare_details.html",
                "compare_files_details.html",
            )
        }
    )
    return environment


def has_tolerances(document: CompareDocument) -> bool:
    """Whether a tolerance was given, for one column or for all."""
    tolerances = document.settings.tolerances
    return tolerances.every is not None or bool(tolerances.columns)


def tolerated_columns(document: CompareDocument) -> list[int]:
    """The positions, from 1, among the compared columns, of those where a file has a
    value that differs within the tolerance."""
    return [
        position
        for position, same in enumerate(
            zip(*(item.columns for item in document.compared), strict=True), start=1
        )
        if any(entry.tolerated for entry in same)
    ]


def _same_columns(document: CompareDocument) -> list[str]:
    """The columns whose values are the same texts in every file. Those with a tolerated
    gap are not: they have a table of their own."""
    tolerated = set(tolerated_columns(document))
    return [
        entry.column
        for position, entry in enumerate(document.across_files.columns, start=1)
        if not entry.different and position not in tolerated
    ]


def repair_columns(document: CompareDocument) -> list[int]:
    """The positions, from 1, among the compared columns, of those with a value that differs from the reference
    at the start or in a compared file, in the rows that the three files have."""
    repairs = [item.repair.columns for item in document.compared if item.repair]
    return [
        position
        for position, same in enumerate(zip(*repairs, strict=True), start=1)
        if any(e.different_at_start or e.new or e.reformatted for e in same)
    ]


def _known(found: set[Nature | None]) -> list[Nature]:
    return [nature for nature in NATURES if nature in found]


def repair_natures(document: CompareDocument) -> list[Nature]:
    """The natures found since the start: at the start, or among the new differences."""
    found: set[Nature | None] = set(new_nature_codes(document))
    for item in document.compared:
        if item.repair:
            found.update(
                entry.nature
                for entry in item.repair.natures
                if entry.different_at_start
            )
            if item.repair.values.reformatted:
                found.add("same_date")
    return _known(found)


def new_nature_codes(document: CompareDocument) -> list[Nature]:
    """The natures of the new differences of any compared file."""
    return _known(
        {
            entry.nature
            for item in document.compared
            if item.repair
            for entry in item.repair.new_natures
        }
    )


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
        "gap_words": {"numbers": number_gap_words, "dates": date_gap_words},
        "interval_words": interval_words,
        "compared_columns": [e.column for e in document.across_files.columns],
        "has_tolerances": has_tolerances(document),
        "tolerated_columns": tolerated_columns(document),
        "start_statuses": start_statuses(has_tolerances(document)),
        "repair_columns": repair_columns(document),
        "repair_natures": repair_natures(document),
        "new_nature_codes": new_nature_codes(document),
        "theme_css": static("theme.css"),
        "compare_css": static("compare.css"),
        "nav_script": static("compare_nav.js"),
    }


# The values are what the templates read, of any type.
def _main_view(
    document: CompareDocument, details: DetailLinks | None
) -> dict[str, Any]:
    """What the main page reads besides ``view``: its sidebar and the detail pages."""
    # details.py imports this module for its templates.
    from tabalyst.compare.details import column_pages, main_sections

    pages = column_pages(document)
    links = details.columns if details else {}
    return {
        **view(document),
        "kind": "main",
        "details": details,
        "generator_meta": GENERATOR_META,
        "sections": main_sections(document),
        "pages": [page for page in pages if page.different],
        "main_href": "#content",
        "overview_href": details.overview if details else None,
        "rows_href": details.rows if details else None,
        "column_entries": [
            replace(page, page=links[page.position])
            for page in pages
            if page.position in links
        ],
        "position": None,
        "script": static("compare.js") + static("compare_examples.js"),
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
            **_main_view(document, details),
            changed_columns=[
                (position, entry)
                for position, entry in enumerate(compared.columns, start=1)
                if entry.different
            ],
            same_columns=_same_columns(document),
        )
    )


def _render_several(document: CompareDocument, details: DetailLinks | None) -> str:
    return (
        environment()
        .get_template("compare_files.html")
        .render(
            **_main_view(document, details),
            same_columns=_same_columns(document),
            # The keys of the reference are the same whatever the compared file.
            reference_notices=[
                notice
                for notice in document.compared[0].notices
                if notice.code in ("reference_keys_repeated", "reference_keys_empty")
            ],
            # Told beside the natures: the option that settles them is for every file.
            date_notices=[]
            if document.mixed_dates and document.settings.date_order_by is None
            else [
                (item, notice)
                for item in document.compared
                for notice in item.notices
                if notice.code == "dates_ambiguous"
            ],
        )
    )
