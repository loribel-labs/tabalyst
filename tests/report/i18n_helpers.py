# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""What the tests of the languages read of a page: its texts, the ones nobody can
translate yet and the figures written the English way (docs/dev/report/i18n.md 6)."""

import re
import unicodedata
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
        # The same texts in the order of the page, flagged when they are text and not an attribute.
        self.flow: list[tuple[bool, str]] = []
        self._open: list[str] = []
        self._join = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "wbr":
            # A name broken for the line (``order_<wbr>id``) is still one text.
            self._join = True
        if tag in _SILENT:
            self._open.append(tag)
        values = [value for name, value in attrs if name in _READ and value]
        self.texts += values
        self.flow += [(False, value) for value in values]

    def handle_endtag(self, tag: str) -> None:
        if self._open and self._open[-1] == tag:
            self._open.pop()

    def handle_data(self, data: str) -> None:
        joined, self._join = self._join, False
        if self._open:
            return
        if joined and self.texts and self.flow and self.flow[-1][0]:
            self.texts[-1] += data
            self.flow[-1] = (True, self.flow[-1][1] + data)
        else:
            self.texts.append(data)
            self.flow.append((True, data))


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


# Names and units no language changes: the product, the formats, the units of a size.
INVARIANT_WORDS = frozenset(
    {
        "tabalyst", "report", "csv", "json", "jsonl", "excel", "xlsx", "utc", "kb", "mb", "gb",
        "utf", "sig", "sha", "github", "insights", "compare",
    }
)


def _is_known(text: str, known: set[str]) -> bool:
    """A text that is a string of the profile, or joins strings of the profile with the
    separators of the page (``a / b``, ``a | Tabalyst``)."""
    return text in known or all(
        part in known or part.lower() in INVARIANT_WORDS for part in re.split(r" [|/·] ", text)
    )


def _is_character_name(text: str) -> bool:
    """A Unicode character name (``LATIN SMALL LETTER E``): the name the standard gives, in English."""
    try:
        unicodedata.lookup(text)
    except KeyError:
        return False
    return True


def _only_names(outside: str, known: set[str]) -> bool:
    """What is left of a text once its marked parts are taken out is made of names of the profile
    (``date_a → date_b (⟦days⟧)``: two names around a translated unit)."""
    tokens = [token for token in re.split(r"[\s,←→()|/·]+", outside) if token]
    return all(token in known or token.lower() in INVARIANT_WORDS for token in tokens)


def unmarked(html: str, known: set[str]) -> list[str]:
    """The texts with a word outside the marks of the test language that are not a string
    of the profile: what is not translatable yet. A sentence that holds a tag (``<b>``,
    ``<code>``) is one text for the catalogue, so its marks open in a node and close in
    another: the depth of the marks is followed across the nodes of the page."""
    opening, closing = PSEUDO_MARKS
    parser = _Texts()
    parser.feed(html)
    found: list[str] = []
    depth = 0
    for is_text, raw in parser.flow:
        text = re.sub(r"[ \t\r\n]+", " ", " ".join(raw.split(" ")).strip())
        if not text:
            continue
        # An attribute holds its marks on its own; a node of text may leave them open.
        level = depth if is_text else 0
        outside = []
        for character in text:
            if character == opening:
                level += 1
            elif character == closing:
                level = max(level - 1, 0)
            elif level == 0:
                outside.append(character)
        if is_text:
            depth = level
        words = re.findall(r"[^\W\d_]{2,}", "".join(outside))
        if (
            any(word.lower() not in INVARIANT_WORDS for word in words)
            and not _is_known(text, known)
            and not _only_names("".join(outside), known)
            and not _is_character_name(text)
        ):
            found.append(text)
    return found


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


def rendered_insights(
    profile: ReportProfile, directory: Path, language: str
) -> dict[str, str]:
    """Every Insights page of ``profile`` written in ``language`` under ``directory``, by file name."""
    service._write_report(
        profile,
        directory / "source.csv",
        directory / "source.csv",
        directory / "insights.html",
        directory / "insights.json",
        directory / "executions.json",
        force=True,
        details=False,
        started=perf_counter(),
        on_progress=None,
        language=language,  # type: ignore[arg-type]
        layout="insights",
    )
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(directory.rglob("*.html"))
    }
