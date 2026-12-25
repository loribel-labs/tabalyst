# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The texts of ``report.js`` in the active language, which the page gives to the script.

The script writes no sentence of its own: it reads ``window.TABALYST_TEXT``, set at the head of
the same ``<script>`` element, and fills the ``%(name)s`` variables itself (docs/dev/report/i18n.md 4).
"""

import json
from importlib.resources import files

from tabalyst.i18n import gettext, ngettext

# The tables that show "N of M <noun>" under their toolbar, by the ``data-noun`` of the table. The
# English noun is a key the script reads, never printed, and every sentence is its own text.
_LIVE = {
    "columns": lambda: gettext("%(visible)s of %(total)s columns"),
    "sample rows": lambda: gettext("%(visible)s of %(total)s sample rows"),
    "findings": lambda: gettext("%(visible)s of %(total)s findings"),
    "paths": lambda: gettext("%(visible)s of %(total)s paths"),
    "groups": lambda: gettext("%(visible)s of %(total)s groups"),
    "analyses": lambda: gettext("%(visible)s of %(total)s analyses"),
    "insights": lambda: gettext("%(visible)s of %(total)s insights"),
    "measures": lambda: gettext("%(visible)s of %(total)s measures"),
    "patterns": lambda: gettext("%(visible)s of %(total)s patterns"),
    "detections": lambda: gettext("%(visible)s of %(total)s detections"),
    "date columns": lambda: gettext("%(visible)s of %(total)s date columns"),
    "string columns": lambda: gettext("%(visible)s of %(total)s string columns"),
}


def script_texts() -> dict[str, object]:
    """Every text of ``report.js`` in the active language, by the name the script reads."""
    return {
        "theme": {
            "auto": gettext("Theme: auto (system). Click to change."),
            "light": gettext("Theme: light. Click to change."),
            "dark": gettext("Theme: dark. Click to change."),
        },
        "collapse": gettext("Collapse %(name)s"),
        "expand": gettext("Expand %(name)s"),
        # The forms of one table and of several, chosen by the script (more than one table).
        "resetAll": [
            ngettext(
                "Reset filters and sorting in %(count)s table",
                "Reset filters and sorting in %(count)s tables",
                count,
            )
            for count in (1, 2)
        ],
        "live": {noun: text() for noun, text in _LIVE.items()},
        "shown": gettext("%(shown)s shown, "),
        "sortBy": gettext("Sort by %(label)s"),
        "sortAscending": gettext("Sort by %(label)s (ascending)"),
        "sortDescending": gettext("Sort by %(label)s (descending)"),
        "filterBy": gettext("Filter %(label)s"),
        "filterActive": gettext("Filter %(label)s (active)"),
        "operators": {
            "equal": gettext("Equal to"),
            "greater": gettext("Greater than"),
            "greaterOrEqual": gettext("Greater than or equal"),
            "less": gettext("Less than"),
            "lessOrEqual": gettext("Less than or equal"),
            "between": gettext("Between (inclusive)"),
        },
        "menu": {
            "search": gettext("Search"),
            "searchValues": gettext("Search values"),
            "selectAll": gettext("Select all"),
            "selectNone": gettext("Select none"),
            "values": gettext("Values"),
            "empty": gettext("(empty)"),
            "comparison": gettext("Comparison"),
            "minimum": gettext("Minimum"),
            "minimumInclusive": gettext("Minimum (inclusive)"),
            "maximum": gettext("Maximum"),
            "maximumInclusive": gettext("Maximum (inclusive)"),
            "value": gettext("Value"),
            "reversed": gettext("Minimum must not exceed maximum."),
            "containing": gettext("Filter values containing"),
            "drag": gettext("Drag to move this filter"),
            "move": gettext("Move filter"),
            "closeFilter": gettext("Close filter"),
            "clear": gettext("Clear"),
        },
        "close": gettext("Close"),
        "copied": gettext("Copied"),
        "selectToCopy": gettext("Select to copy"),
    }


def script() -> str:
    """The content of the ``<script>`` element: the texts, then ``report.js``."""
    # ``<`` never ends the element early, whatever a translation says.
    texts = json.dumps(script_texts(), ensure_ascii=False).replace("<", "\\u003c")
    code = files("tabalyst").joinpath("static/report.js").read_text(encoding="utf-8")
    return f"window.TABALYST_TEXT={texts};\n{code}"


def chart_texts(name: str) -> dict[str, object]:
    """The texts of ``static/<name>.js`` (a chart script) in the active language, by the name the
    script reads from ``T``."""
    if name == "charts":
        return {
            "records": gettext("%(count)s records, %(share)s"),
            "withoutValue": gettext("%(count)s records without a value, %(share)s"),
            "drawn": ngettext("%(shown)s of %(total)s combinations drawn", "%(shown)s of %(total)s combinations drawn", 2),
            "drawnOne": ngettext("%(shown)s of %(total)s combinations drawn", "%(shown)s of %(total)s combinations drawn", 1),
        }
    return {
        "expandMatrices": gettext("Expand visible matrices"),
        "collapseMatrices": gettext("Collapse visible matrices"),
        "live": gettext("%(visible)s of %(total)s relationships"),
        "edge": gettext("%(kind)s (%(feature)s, %(tier)s)"),
        "cramersV": gettext("Cramér's V: %(value)s"),
        "pearson": gettext("Pearson r = %(value)s (%(tier)s)"),
        "tiers": {"primary": gettext("primary"), "secondary": gettext("secondary")},
    }


def chart_script(name: str) -> str:
    """The content of the ``<script>`` element of a chart page: its texts, then ``static/<name>.js``."""
    texts = json.dumps(chart_texts(name), ensure_ascii=False).replace("<", "\\u003c")
    code = files("tabalyst").joinpath(f"static/{name}.js").read_text(encoding="utf-8")
    return f"window.TABALYST_CHART_TEXT={texts};\n{code}"
