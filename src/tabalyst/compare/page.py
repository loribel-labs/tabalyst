# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web page of a comparison, rendered from its ``tabalyst.compare`` document alone.

It reads neither of the two CSV files and loads nothing from outside. ``details.py`` has
the detail pages, which load a chart library.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import DictLoader, Environment

from tabalyst.compare.document import CompareDocument
from tabalyst.compare.labels import NATURE_LABELS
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
    the templates of Compare to load by name."""
    environment = _environment()
    environment.loader = DictLoader(
        {
            name: files("tabalyst")
            .joinpath(f"templates/{name}")
            .read_text(encoding="utf-8")
            for name in ("compare.html", "compare_parts.html", "compare_details.html")
        }
    )
    return environment


# The values are what the templates read, of any type.
def view(document: CompareDocument) -> dict[str, Any]:
    """What every page of a comparison reads. The pages show the first compared file,
    the only one a comparison has for now."""
    compared = document.compared[0]
    return {
        "doc": document,
        "item": compared,
        "rows": compared.rows,
        "values": compared.values,
        "nature_labels": NATURE_LABELS,
        "theme_css": static("theme.css"),
        "compare_css": static("compare.css"),
    }


def render_compare_page(
    document: CompareDocument, details: DetailLinks | None = None
) -> str:
    """The page of a comparison, as one self-contained HTML text. ``details`` links it
    to its detail pages, when they are written."""
    compared = document.compared[0]
    return (
        environment()
        .get_template("compare.html")
        .render(
            **view(document),
            details=details,
            generator_meta=GENERATOR_META,
            changed_columns=[entry for entry in compared.columns if entry.different],
            same_columns=[
                entry.column for entry in compared.columns if not entry.different
            ],
            script=static("compare.js"),
        )
    )
