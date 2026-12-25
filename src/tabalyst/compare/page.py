# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web page of a comparison, rendered from its ``tabalyst.compare`` document alone.

It reads neither of the two CSV files and loads nothing from outside.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

from tabalyst.compare.document import CompareDocument
from tabalyst.compare.labels import NATURE_LABELS
from tabalyst.reporting import _environment

PAGE_SUFFIX = ".html"
GENERATOR_META = "Tabalyst Compare"
"""The ``generator`` meta of the page, which tells an earlier page from a foreign file."""


def compare_page_path(document: Path) -> Path:
    """Beside the document, with the extension ``.html``
    (``orders.compare.json`` gives ``orders.compare.html``)."""
    return document.with_suffix(PAGE_SUFFIX)


def render_compare_page(document: CompareDocument) -> str:
    """The page of a comparison, as one self-contained HTML text. It shows the first
    compared file, the only one a comparison has for now."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/compare.html").read_text(encoding="utf-8")
    )
    compared = document.compared[0]
    return template.render(
        doc=document,
        item=compared,
        rows=compared.rows,
        values=compared.values,
        generator_meta=GENERATOR_META,
        nature_labels=NATURE_LABELS,
        changed_columns=[entry for entry in compared.columns if entry.different],
        same_columns=[
            entry.column for entry in compared.columns if not entry.different
        ],
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        script=resources.joinpath("static/compare.js").read_text(encoding="utf-8"),
    )
