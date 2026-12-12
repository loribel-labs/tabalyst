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
from tabalyst.reporting import _environment

PAGE_SUFFIX = ".html"
GENERATOR_META = "Tabalyst Compare"
"""The ``generator`` meta of the page, which tells an earlier page from a foreign file."""


def compare_page_path(document: Path) -> Path:
    """Beside the document, with the extension ``.html``
    (``orders.compare.json`` gives ``orders.compare.html``)."""
    return document.with_suffix(PAGE_SUFFIX)


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def render_compare_page(document: CompareDocument) -> str:
    """The page of a comparison, as one self-contained HTML text."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/compare.html").read_text(encoding="utf-8")
    )
    rows, values = document.rows, document.values
    changed_columns = [entry for entry in document.by_column if entry.different]
    return template.render(
        doc=document,
        rows=rows,
        values=values,
        generator_meta=GENERATOR_META,
        shares={
            "deleted": _share(rows.deleted, rows.reference),
            "unchanged": _share(rows.unchanged, rows.matched),
            "modified": _share(rows.modified, rows.matched),
            "added": _share(rows.added, rows.compared),
            "different": _share(values.different, values.compared),
        },
        changed_columns=changed_columns,
        widest=max((entry.different for entry in changed_columns), default=0),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
    )
