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
from typing import Any, Final, NamedTuple

from tabalyst.compare.document import (
    ColumnFacts,
    ColumnNature,
    ComparedFile,
    CompareDocument,
    DateGaps,
    NumberGaps,
    ReferenceSlice,
    RepairCounts,
    RowsByChanges,
    every_interval,
)
from tabalyst.compare.gaps import GAP_KINDS, GapKind
from tabalyst.compare.labels import interval_words, nature_words, status_words
from tabalyst.compare.natures import Nature
from tabalyst.compare.page import (
    environment,
    has_tolerances,
    new_nature_codes,
    repair_columns,
    static,
    view,
)
from tabalyst.compare.result import RepairStatus, start_statuses
from tabalyst.i18n import DEFAULT_LANGUAGE, gettext, use_language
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

_START_COLORS: Final[dict[RepairStatus, str]] = {
    "repaired": "added",
    "repaired_within_tolerance": "near",
    "untouched": "deleted",
    "still_different": "bar",
}

# The data of a chart is free-form JSON, read by the script alone.
Json = dict[str, Any]


@dataclass(frozen=True)
class ColumnPage:
    """A column modified in at least one file, or in the starting file alone, and its
    page, ``None`` beyond ``MAX_COLUMN_PAGES``. ``position`` is the one of the column
    among the compared ones, from 1, and ``by_file`` follows the compared files."""

    position: int
    column: str
    different: int
    files: int
    natures: tuple[Nature, ...]
    by_file: tuple[ColumnFacts, ...]
    page: str | None

    @property
    def facts(self) -> ColumnFacts:
        """The column in the first compared file, the only one of most comparisons."""
        return self.by_file[0]

    @property
    def by_nature(self) -> dict[Nature, ColumnNature]:
        """The natures of the column, to look one up."""
        return {entry.nature: entry for entry in self.facts.natures}


@dataclass(frozen=True)
class DetailLinks:
    """The links of the main page to the detail pages; ``columns`` has those of the
    columns with a page, by position from 1."""

    overview: str
    rows: str
    columns: dict[int, str]


class Section(NamedTuple):
    """A section of a page in its sidebar: the ``id`` of its panel, its name, what
    it counts and, among several files, the one it is about."""

    anchor: str
    name: str
    total: int | None = None
    file: str | None = None


def details_directory(document: Path) -> Path:
    """The folder of the detail pages, beside the document and without its extension
    (``orders.compare.json`` gives ``orders.compare``)."""
    return document.with_suffix("")


def possible_pages(columns: Sequence[str]) -> list[str]:
    """Every file name the detail pages of files with these columns may take."""
    return [OVERVIEW_PAGE, ROWS_PAGE] + [
        column_page_name(number, name) for number, name in enumerate(columns, start=1)
    ]


def _page_names(document: CompareDocument) -> list[str]:
    """The page of each compared column, numbered as the column is in the files so that
    ``possible_pages`` has it whatever is ignored."""
    ignored = document.settings.ignored_columns
    return [
        column_page_name(number, name)
        for number, name in enumerate(document.columns, start=1)
        if name not in ignored
    ]


def column_pages(document: CompareDocument) -> list[ColumnPage]:
    """The modified columns in the order of the files, with the page of each: one page
    for all the compared files, so that their number does not multiply the pages."""
    repaired = set(repair_columns(document))
    changed = [
        (number, entry)
        for number, entry in enumerate(document.across_files.columns, start=1)
        if entry.different or number in repaired
    ]
    most = sorted(changed, key=lambda item: (-item[1].different, item[0]))
    kept = {number for number, _ in most[:MAX_COLUMN_PAGES]}
    names = _page_names(document)
    pages = []
    for number, entry in changed:
        by_file = tuple(item.columns[number - 1] for item in document.compared)
        found = {nature.nature for facts in by_file for nature in facts.natures}
        pages.append(
            ColumnPage(
                position=number,
                column=entry.column,
                different=entry.different,
                files=entry.files,
                natures=tuple(
                    nature.nature
                    for nature in document.across_files.natures
                    if nature.nature in found
                ),
                by_file=by_file,
                page=names[number - 1] if number in kept else None,
            )
        )
    return pages


def detail_links(document: CompareDocument, folder: str) -> DetailLinks:
    """The links from the main page to its detail pages in ``folder``, already quoted."""
    pages = column_pages(document)
    return DetailLinks(
        overview=f"{folder}/{OVERVIEW_PAGE}",
        rows=f"{folder}/{ROWS_PAGE}",
        columns={
            entry.position: f"{folder}/{entry.page}"
            for entry in pages
            if entry.page is not None
        },
    )


def render_detail_pages(
    document: CompareDocument, main_href: str, *, language: str = DEFAULT_LANGUAGE
) -> Iterator[tuple[str, str]]:
    """The file name and the HTML of each detail page, one at a time: together they may
    weigh tens of megabytes. ``main_href`` leads back to the main page, ``language`` is
    the one of the pages. Raises ``ConfigurationError`` for an unknown language."""
    pages = _pages(document, main_href)
    while True:
        # The language is active only while a page is made: a generator that yields inside
        # the block would leave its caller in that language.
        with use_language(language):
            page = next(pages, None)
        if page is None:
            return
        yield page


def _pages(document: CompareDocument, main_href: str) -> Iterator[tuple[str, str]]:
    several = len(document.compared) > 1
    every = column_pages(document)
    pages = [entry for entry in every if entry.different]
    template = environment().get_template(
        "compare_files_details.html" if several else "compare_details.html"
    )
    shared = {
        **view(document),
        "generator_meta": GENERATOR_META,
        "main_href": main_href,
        "overview_href": OVERVIEW_PAGE,
        "rows_href": ROWS_PAGE,
        "pages": pages,
        "library": ECHARTS,
        "column": None,
        "position": None,
        "column_hrefs": {entry.position: entry.page for entry in every if entry.page},
        "previous": None,
        "following": None,
        "charts": {},
        "column_entries": [entry for entry in every if entry.page],
    }
    charts_script = static("compare_charts.js") + static("compare_examples.js")

    yield (
        OVERVIEW_PAGE,
        template.render(
            **shared
            | {
                "kind": "overview",
                "sections": _overview_sections(document, pages),
                "charts": _files_charts(document, pages) | _repair_charts(document)
                if several
                else _overview_charts(document.compared[0]) | _repair_charts(document),
                "script": charts_script,
                "slices_by_file": _slices_by_file(document) if several else [],
                "changes_by_file": _changes_by_file(document) if several else [],
                "without_page": sum(entry.page is None for entry in pages),
                "map_columns": MAX_MAP_COLUMNS,
            }
        ),
    )
    yield (
        ROWS_PAGE,
        template.render(
            **shared
            | {
                "kind": "rows",
                "sections": _rows_sections(document),
                "script": static("compare_rows.js"),
            }
        ),
    )
    written = [entry for entry in every if entry.page is not None]
    for at, entry in enumerate(written):
        yield (
            entry.page or "",
            template.render(
                **shared
                | {
                    "kind": "column",
                    "sections": _column_sections(document, entry),
                    "column": entry if several else entry.facts,
                    "position": entry.position,
                    "previous": written[at - 1] if at else None,
                    "following": written[at + 1] if at + 1 < len(written) else None,
                    "charts": (
                        _column_files_charts(document, entry)
                        if several
                        else _column_charts(entry.facts)
                    )
                    | _statuses(
                        document,
                        [
                            item.repair.columns[entry.position - 1]
                            for item in document.compared
                            if item.repair
                        ],
                    ),
                    "script": charts_script,
                }
            ),
        )


def main_sections(document: CompareDocument) -> list[Section]:
    """The sections of the main page, in its order and in the active language."""
    columns = sum(1 for entry in document.across_files.columns if entry.different)
    sections = [Section("summary", gettext("Summary")), *_repair_section(document)]
    if len(document.compared) == 1:
        return [
            *sections,
            Section("columns", gettext("Columns"), columns),
            *_rows_sections(document),
        ]
    return [
        *sections,
        Section("natures", gettext("Natures")),
        Section("columns", gettext("Columns"), columns),
        # The rows of a file are in one block to unfold.
        *(
            Section(f"file-{at}", item.label)
            for at, item in enumerate(document.compared, start=1)
        ),
        *_shared_keys_section(document),
    ]


def _overview_sections(
    document: CompareDocument, pages: Sequence[ColumnPage]
) -> list[Section]:
    one = document.compared[0] if len(document.compared) == 1 else None
    return [
        Section("natures", gettext("Natures"), one.values.different if one else None),
        Section("map", gettext("Columns"), len(pages)),
        Section("positions", gettext("Positions")),
        Section(
            "changes", gettext("Modified rows"), one.rows.modified if one else None
        ),
        *_repair_section(document),
        *([Section("new", gettext("New differences"))] if document.start else []),
    ]


def _column_sections(document: CompareDocument, column: ColumnPage) -> list[Section]:
    if len(document.compared) > 1:
        return [
            Section("natures", gettext("Files"), len(document.compared)),
            *(
                Section(f"file-{at}", item.label, facts.different)
                for at, (item, facts) in enumerate(
                    zip(document.compared, column.by_file, strict=True), start=1
                )
            ),
            *_repair_section(document),
        ]
    return [
        Section("natures", gettext("Natures"), column.different),
        Section(
            "repeated",
            gettext("Repeated changes"),
            column.facts.transformations.repeated,
        ),
        *(
            [Section("gaps", gettext("Gaps"), measured_gaps(column.facts))]
            if has_gaps(column.facts)
            else []
        ),
        Section("examples", gettext("Examples")),
        *_repair_section(document),
    ]


def _repair_section(document: CompareDocument) -> list[Section]:
    return [Section("repairs", gettext("Since the start"))] if document.start else []


def _rows_sections(document: CompareDocument) -> list[Section]:
    several = len(document.compared) > 1
    keys = gettext("Repeated keys")
    sections = []
    for at, item in enumerate(document.compared, start=1):
        end, file = (f"-{at}", item.label) if several else ("", None)
        examples = item.examples
        found = [
            ("modified", gettext("Modified rows"), examples.modified.total),
            ("deleted", gettext("Deleted rows"), examples.deleted.total),
        ]
        if examples.added.total:
            found.append(("added", gettext("Added rows"), examples.added.total))
        changes = item.probable_key_changes
        if changes and (changes.pairs or changes.undecided_deleted):
            found.append(
                ("key-changes", gettext("Probable key changes"), changes.pairs)
            )
        # Several files share the repeated keys of the reference, told once at the end.
        repeated = item.rows.compared_repeated
        if not several:
            repeated += item.rows.reference_repeated
        if repeated:
            found.append(("keys", keys, repeated))
        sections += [Section(kind + end, name, n, file) for kind, name, n in found]
    return sections + (_shared_keys_section(document) if several else [])


def _shared_keys_section(document: CompareDocument) -> list[Section]:
    reference = document.reference
    repeated = reference.keys.repeated_rows if reference.keys else 0
    if not repeated:
        return []
    return [Section("keys", gettext("Repeated keys"), repeated, reference.name)]


def _gaps_of(column: ColumnFacts, kind: GapKind) -> NumberGaps | DateGaps | None:
    return column.gaps.numbers if kind == "numbers" else column.gaps.dates


def has_gaps(column: ColumnFacts) -> bool:
    """Whether the column has a difference between two numbers or two dates."""
    return any(_gaps_of(column, kind) is not None for kind in GAP_KINDS)


def measured_gaps(column: ColumnFacts) -> int:
    """The differences of the column with a gap."""
    found = (_gaps_of(column, kind) for kind in GAP_KINDS)
    return sum(gaps.measured for gaps in found if gaps is not None)


def _gap_charts(columns: Sequence[ColumnFacts]) -> list[Json]:
    """The charts of the gaps of a column in each file, by kind. Those of a kind have the
    same intervals and the same scale, so that the files can be read against each other."""
    charts: list[Json] = [{} for _ in columns]
    for kind in GAP_KINDS:
        intervals = every_interval(kind)
        counts = [
            {interval_words(entry): entry.count for entry in found.intervals}
            if (found := _gaps_of(facts, kind)) is not None
            else {}
            for facts in columns
        ]
        names = [interval_words(entry) for entry in intervals]
        drawn = [
            at
            for at, name in enumerate(names)
            if any(count.get(name) for count in counts)
        ]
        if not drawn:
            continue
        shown = range(drawn[0], drawn[-1] + 1)
        most = max(max(count.values(), default=0) for count in counts)
        # The intervals of the decreases are the first half.
        middle = len(intervals) // 2
        for chart, count in zip(charts, counts, strict=True):
            if count:
                chart[kind] = _bars(
                    [names[at] for at in shown],
                    [count.get(names[at], 0) for at in shown],
                    "differences",
                ) | {
                    "colors": ["near" if at < middle else "added" for at in shown],
                    # One file fills its own scale.
                    "most": most if len(columns) > 1 else None,
                }
    return charts


def _bars(labels: list[str], counts: list[int], unit: str) -> Json:
    return {"kind": "bars", "labels": labels, "counts": counts, "unit": unit}


def _overview_charts(compared: ComparedFile) -> Json:
    """What the charts of the overview draw, by the name of the chart; a chart with
    nothing to draw is left out."""
    charts: Json = {}
    if compared.natures:
        charts["natures"] = _bars(
            [nature_words()[entry.nature][0] for entry in compared.natures],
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


def _statuses(document: CompareDocument, blocks: Sequence[RepairCounts]) -> Json:
    """One stacked bar for each file: what became of the differences at the start."""
    if not any(block.different_at_start for block in blocks):
        return {}
    words = status_words()
    return {
        "statuses": {
            "kind": "stack",
            "rows": _labels(document),
            "series": [
                {
                    "name": words[status][0],
                    "color": _START_COLORS[status],
                    "counts": [getattr(block, status) for block in blocks],
                    "shares": [getattr(block, f"{status}_share") for block in blocks],
                }
                for status in start_statuses(has_tolerances(document))
            ],
        }
    }


def _repaired_cell(at: int, row: int, entry: RepairCounts) -> list[Any]:
    return [at, row, entry.repaired, entry.repaired_share, entry.different_at_start]


def _repair_charts(document: CompareDocument) -> Json:
    """The charts of a comparison with a starting file. A cell without a difference at the
    start is left out, unlike one where nothing is repaired."""
    repairs = [item.repair for item in document.compared if item.repair]
    charts = _statuses(document, [repair.values for repair in repairs])
    if not repairs:
        return charts
    charts |= _new_charts(document)
    if "statuses" not in charts:
        return charts
    several = len(repairs) > 1
    natures = [
        nature.nature
        for nature in repairs[0].natures
        if any(
            entry.different_at_start
            for repair in repairs
            for entry in repair.natures
            if entry.nature == nature.nature
        )
    ]
    words = nature_words()
    labels = [words[nature][0] for nature in natures]
    started = [
        (
            position,
            sum(repair.columns[position].different_at_start for repair in repairs),
        )
        for position in range(len(repairs[0].columns))
    ]
    most = sorted((item for item in started if item[1]), key=lambda item: -item[1])
    drawn = [position for position, _ in most[:MAX_MAP_COLUMNS]]
    cells = [
        _repaired_cell(natures.index(entry.nature), row, entry)
        for row, repair in enumerate(repairs)
        for entry in repair.natures
        if entry.different_at_start
    ]
    # The duplicates are rows: a column of their own, beside the natures of the values.
    duplicates = [
        [
            len(labels),
            row,
            repair.rows.duplicates_removed,
            repair.rows.duplicates_removed_share,
            repair.rows.duplicates_at_start,
        ]
        for row, repair in enumerate(repairs)
        if repair.rows.duplicates_at_start
    ]
    charts["repairs"] = heat_map(
        _labels(document),
        [*labels, gettext("Duplicates")] if duplicates else labels,
        cells + duplicates,
        "cellRepaired",
    ) | {"texts": {len(labels): "cellRemoved"} if duplicates else {}}
    charts["repairs-columns"] = heat_map(
        [repairs[0].columns[position].column for position in drawn],
        _labels(document) if several else labels,
        [
            _repaired_cell(at, row, repair.columns[position])
            for row, position in enumerate(drawn)
            for at, repair in enumerate(repairs)
            if repair.columns[position].different_at_start
        ]
        if several
        else [
            _repaired_cell(natures.index(entry.nature), row, entry)
            for row, position in enumerate(drawn)
            for entry in repairs[0].columns[position].natures
        ],
        "cellRepaired",
    )
    return charts


def _new_charts(document: CompareDocument) -> Json:
    """What differs since the start: the new differences beside the reformatted dates, on
    one scale, then the natures of the new differences."""
    repairs = [item.repair for item in document.compared if item.repair]
    if not any(r.values.new or r.values.reformatted for r in repairs):
        return {}
    words = status_words()
    shown: list[tuple[RepairStatus, str]] = [("new", "deleted"), ("reformatted", "bar")]
    charts: Json = {
        "new": {
            "kind": "stack",
            "rows": _labels(document),
            "series": [
                {
                    "name": words[status][0],
                    "color": color,
                    "counts": [getattr(repair.values, status) for repair in repairs],
                }
                for status, color in shown
            ],
        }
    }
    natures = new_nature_codes(document)
    names = [nature_words()[nature][0] for nature in natures]
    if natures and len(repairs) == 1:
        found = {entry.nature: entry.count for entry in repairs[0].new_natures}
        charts["new-natures"] = _bars(
            names, [found[nature] for nature in natures], "differences"
        )
    elif natures:
        charts["new-natures"] = heat_map(
            _labels(document),
            names,
            [
                [natures.index(entry.nature), row, entry.count, entry.share]
                for row, repair in enumerate(repairs)
                for entry in repair.new_natures
            ],
            "cellNew",
        )
    return charts


def _slices(series: str, points: list[list[int]], width: int, slices: int) -> Json:
    return {
        "kind": "slices",
        "series": series,
        "points": points,
        "width": width,
        "slices": slices,
    }


def heat_map(
    rows: list[str], columns: list[str], cells: list[list[Any]], text: str
) -> Json:
    """A heat map; a cell is its column, its row, its count and its share."""
    # The shares of the matched rows are often tiny: the scale goes to the highest one.
    most = 1 if text != "cellRows" else max(cell[3] for cell in cells)
    return {
        "kind": "map",
        "rows": rows,
        "columns": columns,
        "cells": cells,
        "text": text,
        "most": most,
    }


def _labels(document: CompareDocument) -> list[str]:
    return [item.label for item in document.compared]


def _files_charts(document: CompareDocument, pages: Sequence[ColumnPage]) -> Json:
    """What the overview of several files draws. The charts of a kind have the same
    ``most``, the top of their scale, so that the files can be read against each other."""
    charts: Json = {}
    words = nature_words()
    natures = [entry.nature for entry in document.across_files.natures]
    if natures:
        charts["natures"] = heat_map(
            _labels(document),
            [words[nature][0] for nature in natures],
            [
                [natures.index(entry.nature), row, entry.count, entry.share]
                for row, item in enumerate(document.compared)
                for entry in item.natures
            ],
            "cellFile",
        )
        drawn = sorted(pages, key=lambda page: -page.different)[:MAX_MAP_COLUMNS]
        charts["map"] = heat_map(
            [page.column for page in drawn],
            _labels(document),
            [
                [at, row, facts.different, facts.matched_share]
                for row, page in enumerate(drawn)
                for at, facts in enumerate(page.by_file)
                if facts.different
            ],
            "cellRows",
        )
    for kind in ("deleted", "modified", "added", "changes"):
        found = {
            at: chart
            for at, item in enumerate(document.compared, start=1)
            if isinstance(chart := _overview_charts(item).get(kind), dict)
        }
        tops = [point[-1] for chart in found.values() for point in chart["points"]]
        widest = [chart["points"][-1][0] for chart in found.values()]
        for at, chart in found.items():
            charts[f"{kind}-{at}"] = chart | {"most": max(tops), "widest": max(widest)}
    return charts


@dataclass(frozen=True)
class _FilesSlice:
    """The changes of each file in one slice of the reference, ``None`` without one."""

    first: int
    last: int
    by_file: tuple[ReferenceSlice | None, ...]


def _slices_by_file(document: CompareDocument) -> list[_FilesSlice]:
    # The slices depend on the length of the reference only: every file has the same.
    listed = [
        {entry.first_record: entry for entry in item.positions.reference.listed}
        for item in document.compared
    ]
    ends = {first: entry.last_record for one in listed for first, entry in one.items()}
    return [
        _FilesSlice(first, ends[first], tuple(one.get(first) for one in listed))
        for first in sorted(ends)
    ]


def _changes_by_file(
    document: CompareDocument,
) -> list[tuple[int, tuple[RowsByChanges | None, ...]]]:
    listed = [
        {entry.different: entry for entry in item.modified_rows_by_changes}
        for item in document.compared
    ]
    return [
        (different, tuple(one.get(different) for one in listed))
        for different in sorted({different for one in listed for different in one})
    ]


def _column_files_charts(document: CompareDocument, column: ColumnPage) -> Json:
    charts: Json = {}
    words = nature_words()
    if column.natures:
        charts["natures"] = heat_map(
            _labels(document),
            [words[nature][0] for nature in column.natures],
            [
                [column.natures.index(entry.nature), row, entry.count, entry.share]
                for row, facts in enumerate(column.by_file)
                for entry in facts.natures
            ],
            "cell",
        )
    for at, facts in enumerate(column.by_file, start=1):
        if facts.transformations.listed:
            charts[f"repeated-{at}"] = _repeated_bars(facts)
    for at, drawn in enumerate(_gap_charts(column.by_file), start=1):
        charts |= {f"gaps-{kind}-{at}": chart for kind, chart in drawn.items()}
    return charts


def _heat_map(compared: ComparedFile) -> Json:
    columns = [entry for entry in compared.columns if entry.different]
    columns.sort(key=lambda entry: -entry.different)
    natures = [entry.nature for entry in compared.natures]
    words = nature_words()
    return heat_map(
        [entry.column for entry in columns[:MAX_MAP_COLUMNS]],
        [words[nature][0] for nature in natures],
        [
            [natures.index(found.nature), row, found.count, found.share]
            for row, entry in enumerate(columns[:MAX_MAP_COLUMNS])
            for found in entry.natures
        ],
        "cell",
    )


def _column_charts(column: ColumnFacts) -> Json:
    charts: Json = {}
    if column.natures:
        charts["natures"] = _bars(
            [nature_words()[entry.nature][0] for entry in column.natures],
            [entry.count for entry in column.natures],
            "differences",
        )
    if column.transformations.listed:
        charts["repeated"] = _repeated_bars(column)
    charts |= {
        f"gaps-{kind}": chart for kind, chart in _gap_charts([column])[0].items()
    }
    return charts


def _repeated_bars(column: ColumnFacts) -> Json:
    repeated = column.transformations.listed
    empty = gettext("(empty)")
    return _bars(
        [f"{change.before or empty} → {change.after or empty}" for change in repeated],
        [change.count for change in repeated],
        "times",
    )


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
