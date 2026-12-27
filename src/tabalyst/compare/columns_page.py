# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The web pages and the plain-text summary of a comparison of columns, read from its
``tabalyst.compare.columns`` document alone: the main page, which loads nothing from
outside, and the pages of the distributions (``--details``), which load a chart library."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Final

from tabalyst.compare.columns import column_identities, column_label
from tabalyst.compare.columns_document import (
    CHANGE_CODES,
    ChangeCode,
    ColumnsDocument,
    ComparedColumn,
    Distribution,
    DistributionKind,
    Number,
)
from tabalyst.compare.details import GENERATOR_META as DETAIL_META
from tabalyst.compare.details import MAX_COLUMN_PAGES, Json, Section, heat_map
from tabalyst.compare.labels import script_texts
from tabalyst.compare.page import GENERATOR_META, environment, static
from tabalyst.i18n import (
    DEFAULT_LANGUAGE,
    N_,
    NC_,
    gettext,
    num_text,
    pgettext,
    use_language,
)
from tabalyst.report_charts import ECHARTS
from tabalyst.report_labels import family_type_label, format_number
from tabalyst.reporting import column_page_name

RULE = "-" * 63
FILES_BY_TABLE = 5
"""Files side by side in a table of the terminal; the next ones follow in another."""
MAX_PAGE_VALUES = 50
"""Values of a column the page prints; the document lists them all."""
MAX_DRAWN_VALUES = 20
"""Values of a list that a chart draws, the most frequent; its table has more."""
MAX_BAR_FILES = 4
"""Files whose shares of a value are drawn as bars side by side; a heat map beyond."""
MAX_TEXT_SHIFTS = 10
"""Columns with the largest shifts that the summary of the terminal lists."""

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


DISTRIBUTION_LABELS: Final[dict[DistributionKind, tuple[str, str]]] = {
    "numbers": (
        NC_("distribution", "Numbers"),
        N_("The share of the values present in each interval of numbers."),
    ),
    "years": (
        NC_("distribution", "Dates by year"),
        N_(
            "The share of the values present in each year. A year in progress looks lower "
            "than a full one."
        ),
    ),
    "lengths": (
        NC_("distribution", "Lengths of the texts"),
        N_("The share of the values present for each number of characters."),
    ),
    "values": (
        NC_("distribution", "List of values"),
        N_("The share of the values present for each value of the list."),
    ),
}
"""The title of each kind of distribution and what its chart shows, in English."""


def signed(value: float) -> str:
    """A difference with its sign, written like the figures of the page."""
    text = format_number(value)
    return f"+{text}" if value > 0 else text


@dataclass(frozen=True)
class DistributionPage:
    """A column with a page of distributions. ``position`` is its place in the document,
    from 1, and ``page`` the link to its page."""

    position: int
    entry: ComparedColumn
    page: str

    # What the sidebar and the links between the pages read of every kind of page.
    different: ClassVar[None] = None

    @property
    def column(self) -> str:
        """The name to print, empty for a column without a name."""
        return column_label(self.entry) if self.entry.column else ""

    @property
    def shift(self) -> float | None:
        """The largest shift of its distributions."""
        return self.entry.largest_shift


def possible_column_pages(headers: Iterable[Iterable[str]]) -> list[str]:
    """Every file name the pages of files with these headers may take."""
    return [
        column_page_name(number, name)
        for number, (name, _) in enumerate(column_identities(headers), start=1)
    ]


def _has_counts(column: ComparedColumn) -> bool:
    return any(
        entry is not None and entry.counts is not None
        for found in column.distributions or ()
        for entry in found.by_file
    )


def distribution_pages(
    document: ColumnsDocument, folder: str = ""
) -> list[DistributionPage]:
    """The columns that have a page, in the order of the document, with its link from the
    parent of ``folder``: those with a distribution, at most ``MAX_COLUMN_PAGES``, the
    ones that shift the most."""
    found = [
        (number, column)
        for number, column in enumerate(document.columns, start=1)
        if _has_counts(column)
    ]
    most = sorted(found, key=lambda item: (-(item[1].largest_shift or 0), item[0]))
    kept = {number for number, _ in most[:MAX_COLUMN_PAGES]}
    start = f"{folder}/" if folder else ""
    return [
        DistributionPage(
            number, column, start + column_page_name(number, column.column)
        )
        for number, column in found
        if number in kept
    ]


def _distribution_words() -> dict[DistributionKind, tuple[str, str]]:
    return {
        code: (pgettext("distribution", label), gettext(meaning))
        for code, (label, meaning) in DISTRIBUTION_LABELS.items()
    }


def interval_labels(found: Distribution) -> list[str]:
    """The names of the intervals of a distribution, in the active language."""
    intervals = found.intervals or []
    widths = [e.upper - e.lower for e in intervals if e.upper > e.lower]
    # Enough decimals to tell apart the bounds of the narrowest interval.
    decimals = 2 - math.floor(math.log10(min(widths))) if widths else 6

    def bound(value: Number) -> str:
        if found.kind == "years":
            return str(value)
        if isinstance(value, int):
            return format_number(value)
        if abs(value) >= 1e15 or decimals > 15:
            return num_text(f"{value:.10g}")
        text = f"{value:,.{max(1, decimals)}f}".rstrip("0").rstrip(".")
        return num_text("0" if text == "-0" else text)

    return [
        bound(entry.lower)
        if entry.lower == entry.upper
        else gettext("%(first)s to %(last)s")
        % {"first": bound(entry.lower), "last": bound(entry.upper)}
        for entry in intervals
    ]


def _chart(found: Distribution, column: ComparedColumn, files: Sequence[str]) -> Json:
    """What the chart of a distribution draws. A file without counts has no series, and
    the others keep their colour."""
    if found.kind != "values":
        return {
            "kind": "curves",
            "labels": interval_labels(found),
            "files": files,
            "series": _series(found, None),
        }
    names = [row.value or gettext("(empty)") for row in column.values]
    if len(files) <= MAX_BAR_FILES:
        return {
            "kind": "groups",
            "labels": names[:MAX_DRAWN_VALUES],
            "files": files,
            "series": _series(found, MAX_DRAWN_VALUES),
        }
    cells = [
        [at, row, count, share]
        for at, entry in enumerate(found.by_file)
        if entry is not None and entry.counts is not None and entry.shares is not None
        for row, (count, share) in enumerate(
            zip(entry.counts[:MAX_DRAWN_VALUES], entry.shares, strict=False)
        )
        if count
    ]
    drawn = heat_map(names[:MAX_DRAWN_VALUES], list(files), cells, "cellPresent")
    return drawn | {"most": max((cell[3] for cell in cells), default=1)}


def _series(found: Distribution, most: int | None) -> list[Json]:
    return [
        {"file": at, "counts": entry.counts[:most], "shares": entry.shares[:most]}
        for at, entry in enumerate(found.by_file)
        if entry is not None and entry.counts is not None and entry.shares is not None
    ]


def _shared_view(document: ColumnsDocument) -> dict[str, Any]:
    """What the main page and the pages of the distributions both read."""
    return {
        "doc": document,
        "files": document.files,
        "overview_href": None,
        "script_texts": script_texts(),
        "distribution_labels": _distribution_words(),
        "max_values": MAX_PAGE_VALUES,
        "column_label": column_label,
        "theme_css": static("theme.css"),
        "compare_css": static("compare.css"),
        "nav_script": static("compare_nav.js"),
    }


def render_columns_detail_pages(
    document: ColumnsDocument, main_href: str, *, language: str = DEFAULT_LANGUAGE
) -> Iterator[tuple[str, str]]:
    """The file name and the HTML of the page of each column with a distribution, one at a
    time. ``main_href`` leads back to the main page. Raises ``ConfigurationError`` for an
    unknown ``language``."""
    pages = distribution_pages(document)
    for at, page in enumerate(pages):
        # Closed before each page is given: the caller must not be left in the language.
        with use_language(language):
            html = _detail_page(document, main_href, pages, at)
        yield page.page, html


def _detail_page(
    document: ColumnsDocument,
    main_href: str,
    pages: Sequence[DistributionPage],
    at: int,
) -> str:
    page = pages[at]
    column = page.entry
    shown = [
        found
        for found in column.distributions or ()
        if any(
            entry is not None and entry.counts is not None for entry in found.by_file
        )
    ]
    words = _distribution_words()
    labels = [file.label for file in document.files]
    return (
        environment()
        .get_template("compare_columns_details.html")
        .render(
            **_shared_view(document),
            kind="column",
            generator_meta=DETAIL_META,
            main_href=main_href,
            column=column,
            title=page.column or gettext("(unnamed)"),
            distributions=shown,
            interval_labels=interval_labels,
            sections=[Section(found.kind, words[found.kind][0]) for found in shown],
            column_entries=pages,
            position=page.position,
            previous=pages[at - 1] if at else None,
            following=pages[at + 1] if at + 1 < len(pages) else None,
            charts={found.kind: _chart(found, column, labels) for found in shown},
            max_drawn=MAX_DRAWN_VALUES,
            library=ECHARTS,
            script=static("compare_charts.js"),
        )
    )


def render_columns_page(
    document: ColumnsDocument,
    folder: str | None = None,
    *,
    language: str = DEFAULT_LANGUAGE,
) -> str:
    """The page of a comparison of columns, as one self-contained HTML text. ``folder``,
    already quoted, links it to the pages of the distributions when they are written.
    Raises ``ConfigurationError`` for an unknown ``language``."""
    with use_language(language):
        templates = environment()
        templates.filters["signed"] = signed
        pages = distribution_pages(document, folder) if folder else []
        return templates.get_template("compare_columns.html").render(
            **_shared_view(document),
            kind="main",
            generator_meta=GENERATOR_META,
            main_href="#content",
            column_entries=pages,
            position=None,
            links={page.position: page.page for page in pages},
            without_page=sum(map(_has_counts, document.columns)) - len(pages)
            if folder
            else 0,
            sections=[
                Section("summary", gettext("Summary")),
                Section("columns", gettext("Columns"), len(document.columns)),
            ],
            change_labels={
                code: (pgettext("column change", label), gettext(meaning))
                for code, (label, meaning) in CHANGE_LABELS.items()
            },
            date_kinds={code: gettext(label) for code, label in DATE_KINDS.items()},
            type_name=family_type_label,
            script=static("compare.js"),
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


def _distribution_lines(document: ColumnsDocument) -> list[str]:
    """The largest shifts of the distributions, and the files read a second time."""
    if not document.settings.distributions:
        return []
    shifted = [
        (column.largest_shift, column)
        for column in document.columns
        if column.largest_shift
    ]
    shifted.sort(key=lambda item: -item[0])
    lines = ["", "Largest distribution shifts since the previous file"]
    lines += [
        _row(column_label(column) or "(unnamed)", [f"{shift:.2%}"])
        for shift, column in shifted[:MAX_TEXT_SHIFTS]
    ] or ["  None"]
    if len(shifted) > MAX_TEXT_SHIFTS:
        lines.append(f"  and {len(shifted) - MAX_TEXT_SHIFTS:,} more, in the results")
    again = sum(
        any(entry and entry.source == "second_reading" for entry in found.by_file)
        for column in document.columns
        for found in column.distributions or ()
    )
    if again:
        lines += [
            "",
            (
                f"Note: {again:,} column{' has' if again == 1 else 's have'} too many distinct "
                "numbers for Scan to count one by one:"
            ),
            "the files were read a second time to count them.",
        ]
    return lines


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
    lines += _distribution_lines(document)
    if any(f.since_previous and f.since_previous.not_verifiable for f in files):
        lines += [
            "",
            "Note: the new or gone values of some columns cannot be verified: Scan lists",
            f"at most {document.settings.max_listed_values:,} values of a column.",
        ]
    return "\n".join(lines) + "\n"
