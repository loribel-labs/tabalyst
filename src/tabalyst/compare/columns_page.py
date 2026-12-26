# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web page and the plain-text summary of a comparison of columns, read from its
``tabalyst.compare.columns`` document alone."""

from __future__ import annotations

from typing import Final

from tabalyst.compare.columns import column_label
from tabalyst.compare.columns_document import (
    CHANGE_CODES,
    ChangeCode,
    ColumnsDocument,
    ComparedColumn,
)
from tabalyst.compare.labels import script_texts
from tabalyst.compare.page import GENERATOR_META, environment, static
from tabalyst.i18n import DEFAULT_LANGUAGE, N_, NC_, gettext, pgettext, use_language
from tabalyst.report_labels import family_type_label, format_number

RULE = "-" * 63
FILES_BY_TABLE = 5
"""Files side by side in a table of the terminal; the next ones follow in another."""
MAX_PAGE_VALUES = 50
"""Values of a column the page prints; the document lists them all."""

CHANGE_LABELS: Final[dict[ChangeCode, tuple[str, str]]] = {
    "type": (
        NC_("column change", "Type"),
        N_("Scan reads another type in the values."),
    ),
    "missing": (
        NC_("column change", "Missing values"),
        N_("The share of rows without a value is not the same."),
    ),
    "numeric_range": (
        NC_("column change", "Range of numbers"),
        N_("The minimum or the maximum is not the same."),
    ),
    "date_range": (
        NC_("column change", "Range of dates"),
        N_("The first or the last date is not the same."),
    ),
    "values_new": (
        NC_("column change", "New values"),
        N_("The list has values that the previous file does not have."),
    ),
    "values_gone": (
        NC_("column change", "Values gone"),
        N_("Values of the previous file are not in the list any more."),
    ),
}
"""The label of each code of change and what it means, in English."""

DATE_KINDS: Final[dict[str, str]] = {
    "date": N_("Dates"),
    "datetime_naive": N_("Dates and times without a time zone"),
    "datetime_aware": N_("Dates and times with a time zone"),
    "time": N_("Times"),
}


def signed(value: float) -> str:
    """A difference with its sign, written like the figures of the page."""
    text = format_number(value)
    return f"+{text}" if value > 0 else text


def render_columns_page(
    document: ColumnsDocument, *, language: str = DEFAULT_LANGUAGE
) -> str:
    """The page of a comparison of columns, as one self-contained HTML text. Raises
    ``ConfigurationError`` for an unknown ``language``."""
    # details.py loads the templates of this package through page.py.
    from tabalyst.compare.details import Section

    with use_language(language):
        templates = environment()
        templates.filters["signed"] = signed
        return templates.get_template("compare_columns.html").render(
            doc=document,
            files=document.files,
            kind="main",
            generator_meta=GENERATOR_META,
            sections=[
                Section("summary", gettext("Summary")),
                Section("columns", gettext("Columns"), len(document.columns)),
            ],
            overview_href=None,
            script_texts=script_texts(),
            change_labels={
                code: (pgettext("column change", label), gettext(meaning))
                for code, (label, meaning) in CHANGE_LABELS.items()
            },
            date_kinds={code: gettext(label) for code, label in DATE_KINDS.items()},
            max_values=MAX_PAGE_VALUES,
            column_label=column_label,
            type_name=family_type_label,
            theme_css=static("theme.css"),
            compare_css=static("compare.css"),
            script=static("compare.js"),
            nav_script=static("compare_nav.js"),
        )


# The summary of the terminal, in English ------------------------------------------


def _row(label: str, values: list[str]) -> str:
    return f"  {label:<28}" + "".join(f"{value:>12}" for value in values)


def _cell(column: ComparedColumn, at: int) -> str:
    """What the summary says of a column in one file, against the previous one."""
    entry = column.by_file[at]
    change = entry.since_previous
    if change is None or change.status == "absent":
        return "-" if entry.facts is None else "present"
    if change.status == "changed":
        count = len(change.changes)
        return f"{count} change{'' if count == 1 else 's'}"
    return "same" if change.status == "unchanged" else change.status


def render_columns_text(document: ColumnsDocument) -> str:
    """The summary as lines of text, ending with a newline: the counts of each file, then
    the columns that are not the same in every file."""
    files = document.files
    total = document.summary
    lines = [
        "Tabalyst Compare, columns",
        RULE,
        *(
            f"{'Files' if at == 1 else '':<13}[{at}] {file.label}"
            for at, file in enumerate(files, start=1)
        ),
        (
            f"{'Columns':<13}{total.columns:,}: {total.changed:,} changed, "
            f"{total.unchanged:,} without a change found, "
            f"{total.in_some_files:,} not in every file"
        ),
        "Each file is compared with the previous one.",
    ]
    shown = [column for column in document.columns if column.steps]
    for start in range(0, len(files), FILES_BY_TABLE):
        part = files[start : start + FILES_BY_TABLE]
        changes = [file.since_previous for file in part]
        lines += [
            "",
            _row("", [f"[{at}]" for at in range(start + 1, start + len(part) + 1)]),
            _row("Rows", [f"{file.rows:,}" for file in part]),
            _row("Columns", [f"{file.columns:,}" for file in part]),
        ]
        for label, name in (
            ("  Added", "added"),
            ("  Removed", "removed"),
            ("  Changed", "changed"),
        ):
            values = []
            for change in changes:
                found = getattr(change, name) if change else None
                count = len(found) if isinstance(found, list) else found
                values.append("-" if count is None else f"{count:,}")
            lines.append(_row(label, values))
        for code in CHANGE_CODES:
            counts = [
                None
                if change is None
                else sum(e.columns for e in change.changes if e.code == code)
                for change in changes
            ]
            if any(counts):
                lines.append(
                    _row(
                        f"    {CHANGE_LABELS[code][0]}",
                        ["-" if count is None else f"{count:,}" for count in counts],
                    )
                )
        if shown:
            lines += ["", "Columns with a change"]
            lines += [
                _row(
                    column_label(column) or "(unnamed)",
                    [_cell(column, at) for at in range(start, start + len(part))],
                )
                for column in shown
            ]
    if any(f.since_previous and f.since_previous.not_verifiable for f in files):
        lines += [
            "",
            "Note: the new or gone values of some columns cannot be verified: Scan lists",
            f"at most {document.settings.max_listed_values:,} values of a column.",
        ]
    return "\n".join(lines) + "\n"
