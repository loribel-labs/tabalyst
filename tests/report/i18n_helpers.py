# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What the tests of the languages read of a page: its texts, the ones nobody can
translate yet and the figures written the English way (docs/dev/report/i18n.md 6)."""

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from time import perf_counter

from tabalyst import service
from tabalyst.i18n import PSEUDO_MARKS
from tabalyst.models import ReportProfile
from tabalyst.report_labels import DETAILS_MEASURES

# Elements whose text is not prose: code of the page, values of the source, drawings.
_SILENT = {"script", "style", "code", "svg", "pre", "kbd"}
# Attributes a reader reads or hears.
_READ = {"title", "aria-label", "placeholder", "alt", "data-label"}
# ``12.5%`` and ``0.52``, but neither a version, a date nor a path. ``1,234`` cannot be told from
# a French decimal, so the modules themselves are checked for it.
ENGLISH_FIGURE = re.compile(r"(?<![\w.,/-])\d+\.\d+(?![\w.])")


class _Texts(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.texts: list[str] = []
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SILENT:
            self._open.append(tag)
        self.texts += [value for name, value in attrs if name in _READ and value]

    def handle_endtag(self, tag: str) -> None:
        if self._open and self._open[-1] == tag:
            self._open.pop()

    def handle_data(self, data: str) -> None:
        if not self._open:
            self.texts.append(data)


def page_texts(html: str) -> list[str]:
    """The texts a reader meets in a page, attributes included, spaces collapsed."""
    parser = _Texts()
    parser.feed(html)
    found = (" ".join(text.split(" ")).strip() for text in parser.texts)
    return [re.sub(r"[ \t\r\n]+", " ", text) for text in found if text]


class _Cells(HTMLParser):
    """The cells a sort reads by their text: no ``data-v``, in a column of numbers. A row
    header is a cell too, and a preview may hold a table of its own."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cells: list[str] = []
        self._tables: list[list[bool]] = []
        self._columns: list[int] = []
        self._head = False
        self._reading = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "table":
            self._tables.append([])
            self._columns.append(-1)
        elif not self._tables:
            return
        elif tag == "thead":
            self._head = True
        elif tag == "tr":
            self._columns[-1] = -1
        elif tag == "th" and self._head:
            self._tables[-1].append(values.get("data-kind") == "num")
        elif tag in {"th", "td"}:
            self._columns[-1] += 1
            kinds, column = self._tables[-1], self._columns[-1]
            if "data-v" not in values and column < len(kinds) and kinds[column]:
                self.cells.append("")
                self._reading = len(self._tables)

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self._tables:
            self._tables.pop()
            self._columns.pop()
        elif tag == "thead":
            self._head = False
        elif tag in {"th", "td"} and self._reading == len(self._tables):
            self._reading = 0

    def handle_data(self, data: str) -> None:
        if self._reading:
            self.cells[-1] += data


def numeric_cells(html: str) -> list[str]:
    """The texts ``report.js`` reads as numbers to sort a table."""
    parser = _Cells()
    parser.feed(html)
    return parser.cells


def _strings(value: object, written: frozenset[str]) -> Iterator[str]:
    if isinstance(value, str):
        yield re.sub(r"[ \t\r\n]+", " ", value).strip()
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            if key not in written:
                yield from _strings(item, written)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item, written)


def profile_strings(profile: ReportProfile) -> set[str]:
    """Every string of the profile that no language changes: names, values and codes, but
    not the few English sentences it holds (docs/dev/report/i18n.md 4)."""
    document = profile.model_dump(mode="json")
    analyses = document.pop("analyses", None)
    # ``city and postal_code (prefix)``: the name of a pair, in the analyses only.
    return (
        set(_strings(document, frozenset({"note", "message"})))
        | set(_strings(analyses, frozenset({"note", "message", "display"})))
    ) - set(DETAILS_MEASURES.values())


def unmarked(html: str, known: set[str]) -> list[str]:
    """The texts with a word outside the marks of the test language that are not a string
    of the profile: what is not translatable yet."""
    opening, closing = PSEUDO_MARKS
    marked = re.compile(f"{opening}[^{closing}]*{closing}")
    return [
        text
        for text in page_texts(html)
        if text not in known and re.search(r"[^\W\d_]{2,}", marked.sub("", text))
    ]


def rendered(profile: ReportProfile, directory: Path, language: str) -> dict[str, str]:
    """Every page of ``profile`` with its details, written in ``language`` under
    ``directory``, by file name."""
    service._write_report(
        profile,
        directory / "source.csv",
        directory / "source.csv",
        directory / "report.html",
        directory / "report.json",
        directory / "executions.json",
        force=True,
        details=True,
        started=perf_counter(),
        on_progress=None,
        language=language,  # type: ignore[arg-type]
    )
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(directory.rglob("*.html"))
    }
