# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The detail pages of a comparison (``--details``): the charts, one page per modified
column and the rows, rendered from the ``tabalyst.compare`` document alone, and the
folder that holds them."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tabalyst.compare.document import (
    ColumnFacts,
    ColumnNature,
    ComparedFile,
    CompareDocument,
)
from tabalyst.compare.labels import NATURE_LABELS
from tabalyst.compare.natures import Nature
from tabalyst.compare.page import environment, static, view
from tabalyst.report_charts import ECHARTS
from tabalyst.reporting import column_page_name

OVERVIEW_PAGE: Final = "charts-overview.html"
ROWS_PAGE: Final = "rows.html"
MAX_COLUMN_PAGES: Final = 100
"""Columns with a page of their own, those with the most differences: a page weighs
about 300 KB, so a very wide file would write gigabytes."""

MAX_MAP_COLUMNS: Final = 50
"""Columns the heat map draws, those with the most differences; its table has all."""

GENERATOR_META: Final = "Tabalyst detail page of Compare"
"""The ``generator`` meta of the detail pages. It does not start as the one of the main
page does, so that neither is taken for the other."""

_PAGE_HEAD_BYTES: Final = 2048
_COLUMN_PAGE: Final = re.compile(r"col-\d{2,}-[a-z0-9-]+\.html")

Json = dict[str, object]


@dataclass(frozen=True)
class ColumnPage:
    """A modified column and its page, ``None`` beyond ``MAX_COLUMN_PAGES``."""

    facts: ColumnFacts
    page: str | None

    @property
    def by_nature(self) -> dict[Nature, ColumnNature]:
        """The natures of the column, to look one up."""
        return {entry.nature: entry for entry in self.facts.natures}


@dataclass(frozen=True)
class DetailLinks:
    """The links of the main page to the detail pages; ``columns`` follows the modified
    columns in the order of the files."""

    overview: str
    rows: str
    columns: tuple[str | None, ...]


def details_directory(document: Path) -> Path:
    """The folder of the detail pages, beside the document and without its extension
    (``orders.compare.json`` gives ``orders.compare``)."""
    return document.with_suffix("")


def possible_pages(columns: Sequence[str]) -> list[str]:
    """Every file name the detail pages of files with these columns may take."""
    return [OVERVIEW_PAGE, ROWS_PAGE] + [
        column_page_name(number, name) for number, name in enumerate(columns, start=1)
    ]


def column_pages(compared: ComparedFile) -> list[ColumnPage]:
    """The modified columns in the order of the files, with the page of each."""
    changed = [
        (number, entry)
        for number, entry in enumerate(compared.columns, start=1)
        if entry.different
    ]
    most = sorted(changed, key=lambda item: (-item[1].different, item[0]))
    kept = {number for number, _ in most[:MAX_COLUMN_PAGES]}
    return [
        ColumnPage(
            entry, column_page_name(number, entry.column) if number in kept else None
        )
        for number, entry in changed
    ]


def detail_links(document: CompareDocument, folder: str) -> DetailLinks:
    """The links from the main page to its detail pages in ``folder``, already quoted."""
    pages = column_pages(document.compared[0])
    return DetailLinks(
        overview=f"{folder}/{OVERVIEW_PAGE}",
        rows=f"{folder}/{ROWS_PAGE}",
        columns=tuple(
            None if entry.page is None else f"{folder}/{entry.page}" for entry in pages
        ),
    )


def render_detail_pages(
    document: CompareDocument, main_href: str
) -> Iterator[tuple[str, str]]:
    """The file name and the HTML of each detail page, one at a time: together they may
    weigh tens of megabytes. ``main_href`` leads back to the main page."""
    compared = document.compared[0]
    pages = column_pages(compared)
    template = environment().get_template("compare_details.html")
    shared = {
        **view(document),
        "generator_meta": GENERATOR_META,
        "main_href": main_href,
        "overview_href": OVERVIEW_PAGE,
        "rows_href": ROWS_PAGE,
        "pages": pages,
        "library": ECHARTS,
        "column": None,
        "previous": None,
        "following": None,
        "charts": {},
    }
    charts_script = static("compare_charts.js")

    yield (
        OVERVIEW_PAGE,
        template.render(
            **shared
            | {
                "kind": "overview",
                "charts": _overview_charts(compared),
                "script": charts_script,
                "without_page": sum(entry.page is None for entry in pages),
                "map_columns": MAX_MAP_COLUMNS,
            }
        ),
    )
    yield (
        ROWS_PAGE,
        template.render(
            **shared | {"kind": "rows", "script": static("compare_rows.js")}
        ),
    )
    written = [entry for entry in pages if entry.page is not None]
    for at, entry in enumerate(written):
        yield (
            entry.page or "",
            template.render(
                **shared
                | {
                    "kind": "column",
                    "column": entry.facts,
                    "previous": written[at - 1] if at else None,
                    "following": written[at + 1] if at + 1 < len(written) else None,
                    "charts": _column_charts(entry.facts),
                    "script": charts_script,
                }
            ),
        )


def _bars(labels: list[str], counts: list[int], unit: str) -> Json:
    return {"kind": "bars", "labels": labels, "counts": counts, "unit": unit}


def _overview_charts(compared: ComparedFile) -> Json:
    """What the charts of the overview draw, by the name of the chart; a chart with
    nothing to draw is left out."""
    charts: Json = {}
    if compared.natures:
        charts["natures"] = _bars(
            [NATURE_LABELS[entry.nature][0] for entry in compared.natures],
            [entry.count for entry in compared.natures],
            "differences",
        )
        charts["map"] = _heat_map(compared)
    reference, added = compared.positions.reference, compared.positions.compared
    for kind in ("deleted", "modified"):
        points = [
            [entry.first_record, entry.last_record, getattr(entry, kind)]
            for entry in reference.listed
            if getattr(entry, kind)
        ]
        if points:
            charts[kind] = _slices(
                kind, points, reference.rows_per_slice, reference.slices
            )
    if added.listed:
        charts["added"] = _slices(
            "added",
            [[e.first_record, e.last_record, e.added] for e in added.listed],
            added.rows_per_slice,
            added.slices,
        )
    if compared.modified_rows_by_changes:
        charts["changes"] = {
            "kind": "histogram",
            "points": [
                [entry.different, entry.rows]
                for entry in compared.modified_rows_by_changes
            ],
        }
    return charts


def _slices(series: str, points: list[list[int]], width: int, slices: int) -> Json:
    return {
        "kind": "slices",
        "series": series,
        "points": points,
        "width": width,
        "slices": slices,
    }


def _heat_map(compared: ComparedFile) -> Json:
    columns = [entry for entry in compared.columns if entry.different]
    columns.sort(key=lambda entry: -entry.different)
    natures = [entry.nature for entry in compared.natures]
    return {
        "kind": "map",
        "columns": [entry.column for entry in columns[:MAX_MAP_COLUMNS]],
        "natures": [NATURE_LABELS[nature][0] for nature in natures],
        # Nature, column, differences, share of the differences of the column.
        "cells": [
            [natures.index(found.nature), row, found.count, found.share]
            for row, entry in enumerate(columns[:MAX_MAP_COLUMNS])
            for found in entry.natures
        ],
    }


def _column_charts(column: ColumnFacts) -> Json:
    charts: Json = {
        "natures": _bars(
            [NATURE_LABELS[entry.nature][0] for entry in column.natures],
            [entry.count for entry in column.natures],
            "differences",
        )
    }
    repeated = column.transformations.listed
    if repeated:
        charts["repeated"] = _bars(
            [
                f"{change.before or '(empty)'} → {change.after or '(empty)'}"
                for change in repeated
            ],
            [change.count for change in repeated],
            "times",
        )
    return charts


def is_detail_page(path: Path) -> bool:
    """Whether an existing file is a detail page that Compare wrote."""
    try:
        with path.open("rb") as handle:
            head = handle.read(_PAGE_HEAD_BYTES).decode("utf-8", errors="replace")
    except OSError:
        return False
    return f'<meta name="generator" content="{GENERATOR_META} ' in head


def retire_pages(directory: Path, keep: Collection[str] = ()) -> None:
    """Delete the detail pages of an earlier comparison that are not in ``keep``, then
    the folder if nothing is left. Any file Compare did not write stays; a folder that
    is a link is left alone. Raises ``OSError`` when a page cannot be deleted."""
    if not directory.is_dir() or directory.is_symlink():
        return
    for path in list(directory.iterdir()):
        named = path.name in (OVERVIEW_PAGE, ROWS_PAGE) or _COLUMN_PAGE.fullmatch(
            path.name
        )
        if path.name in keep or not named or path.is_symlink() or not path.is_file():
            continue
        if is_detail_page(path):
            path.unlink()
    if not any(directory.iterdir()):
        directory.rmdir()
