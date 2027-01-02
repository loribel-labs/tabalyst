# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The catalogue of the report languages: extract, update, compile and check.

    python scripts/i18n_catalog.py extract    # code and templates -> tabalyst.pot
    python scripts/i18n_catalog.py update     # tabalyst.pot -> tabalyst.po of each language
    python scripts/i18n_catalog.py compile    # tabalyst.po -> tabalyst.mo, shipped in the package
    python scripts/i18n_catalog.py check      # nothing to do: the three steps are up to date

Babel is a development tool (``pip install -e .[dev]``), never a dependency of the package
(contract ``docs/dev/report/i18n.md`` 7). The English text is the key, so a text without a
translation prints in English: ``update`` never guesses a translation (no fuzzy match).
"""

from __future__ import annotations

import argparse
import io
import re
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from babel.messages import Catalog
from babel.messages import catalog as babel_catalog
from babel.messages.extract import extract_from_dir
from babel.messages.mofile import write_mo
from babel.messages.pofile import read_po, write_po

# Babel writes its version in the header of each file (``Generated-By``). Left out, so that
# another version that finds the same texts writes the same files.
babel_catalog.VERSION = ""

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "tabalyst"
LOCALES = PACKAGE / "locales"
TEMPLATE = LOCALES / "tabalyst.pot"

# ``N_`` marks a text translated later, where it is printed (``tabalyst.i18n``).
KEYWORDS = {
    "gettext": None,
    "ngettext": (1, 2),
    "N_": None,
    "NP_": (1, 2),
    # ``plural(count, one, many)``: a count with its noun, the two forms being the message.
    "plural": (2, 3),
    "_plural": (2, 3),
    "_": None,
    # A word read in a context, where another language needs two words for one English one.
    "pgettext": ((1, "c"), 2),
    "NC_": ((1, "c"), 2),
}
METHODS = [
    ("templates/**.html", "jinja2"),
    ("**.py", "python"),
]
OPTIONS = {
    "templates/**.html": {
        "extensions": "jinja2.ext.i18n",
        "newstyle_gettext": "true",
    },
}
# A line a translator reads before a text: the comment that precedes a call, if it starts
# with this tag.
COMMENT_TAGS = ["i18n:"]
# The same file whatever the day, so that an unchanged catalogue is an unchanged file.
CREATED = datetime(2026, 12, 24, tzinfo=UTC)
BRACES = re.compile(r"\{[A-Za-z_][A-Za-z_0-9]*(?:[!:][^{}]*)?\}")

# The plural rule of each language, as ``gettext`` reads it. Written here and not taken from
# the CLDR rules that Babel knows: French writes zero as a singular and has two forms in the
# files (``n > 1``), where CLDR adds a third one for millions (``1 000 000 colonnes``).
PLURALS = {"fr": "nplurals=2; plural=(n > 1);"}

HEADER = (
    "Tabalyst Report texts\n"
    "The English text is the key. Maintainer documentation: docs/dev/report/i18n.md\n"
    "Words of the French translation: docs/dev/report/i18n-lexicon-fr.md"
)


def languages() -> list[str]:
    """The languages that have a folder under ``locales/``."""
    return sorted(path.name for path in LOCALES.iterdir() if path.is_dir())


def _header(catalog: Catalog) -> None:
    """The header of a file, the same whatever the day or the person (no date of the
    machine, no name), so that an unchanged catalogue is an unchanged file."""
    catalog.project = "Tabalyst"
    catalog.version = ""
    catalog.msgid_bugs_address = ""
    catalog.last_translator = ""
    catalog.language_team = ""
    catalog.creation_date = CREATED
    catalog.revision_date = CREATED
    catalog.fuzzy = False


def _flag_braces(catalog: Catalog) -> None:
    """Mark the texts that hold ``{name}`` variables, so that a translator and the checks see them."""
    for message in catalog:
        if message.id and BRACES.search(
            " ".join(
                str(part)
                for part in (message.id if isinstance(message.id, tuple) else (message.id,))
            )
        ):
            message.flags.add("python-brace-format")


def _refuse_clashes(found: Iterable[tuple[str, int, object, list[str], str | None]]) -> None:
    """Stop when one English text has two different plural forms: a catalogue holds one
    entry by singular text, and the second would silently replace the first. A text that is
    plain in a place and plural in another is fine: it is one plural entry, and ``gettext``
    answers the plain use with its first form (``i18n._Translations``)."""
    plurals: dict[tuple[str | None, str], set[str]] = {}
    where: dict[tuple[str | None, str], list[str]] = {}
    for filename, line, message, _comments, context in found:
        if not isinstance(message, tuple) or not message[0]:
            continue
        key = (context, message[0])
        plurals.setdefault(key, set()).add(str(message[1]))
        where.setdefault(key, []).append(f"{Path(filename).as_posix()}:{line}")
    clashes = [key for key, forms in plurals.items() if len(forms) > 1]
    if clashes:
        lines = [f"{key[1]!r}: {sorted(plurals[key])} {where[key][:4]}" for key in clashes]
        raise SystemExit("One text with two plural forms:\n" + "\n".join(lines))


def extract() -> Catalog:
    """The texts of the package, in the order of their files."""
    catalog = Catalog(
        project="Tabalyst",
        header_comment=f"# {HEADER.replace(chr(10), chr(10) + '# ')}\n",
        creation_date=CREATED,
        charset="utf-8",
    )
    found = extract_from_dir(
        str(PACKAGE),
        method_map=METHODS,
        options_map=OPTIONS,
        keywords=KEYWORDS,
        comment_tags=COMMENT_TAGS,
        strip_comment_tags=True,
    )
    messages = list(found)
    _refuse_clashes(messages)
    for filename, line, message, comments, context in messages:
        catalog.add(
            message,
            None,
            [(Path(filename).as_posix(), line)],
            auto_comments=comments,
            context=context,
        )
    _flag_braces(catalog)
    _header(catalog)
    return catalog


def _text(catalog: Catalog, *, locale: bool = False) -> str:
    """``catalog`` as the bytes of its file; lines of the code are left out so that moving
    a text in a module does not change the file."""
    stream = io.BytesIO()
    write_po(
        stream,
        catalog,
        width=100,
        include_lineno=False,
        sort_by_file=True,
        include_previous=False,
        omit_header=False,
        ignore_obsolete=not locale,
    )
    return stream.getvalue().decode("utf-8")


def _same(path: Path, text: str) -> bool:
    return path.is_file() and path.read_bytes().decode("utf-8") == text.replace(
        "\r\n", "\n"
    )


def _write(path: Path, text: str) -> bool:
    """Write ``text`` unless the file already holds it; ``True`` when the file changed."""
    if _same(path, text):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return True


def extracted_text() -> str:
    return _text(extract())


def updated(language: str) -> str:
    """``tabalyst.po`` of ``language`` after the texts of ``tabalyst.pot``."""
    template = read_po(io.BytesIO(TEMPLATE.read_bytes()))
    path = LOCALES / language / "LC_MESSAGES" / "tabalyst.po"
    if path.is_file():
        catalog = read_po(io.BytesIO(path.read_bytes()), locale=language)
    else:
        catalog = Catalog(locale=language, charset="utf-8")
    catalog.update(
        template,
        no_fuzzy_matching=True,
        update_header_comment=False,
        update_creation_date=False,
    )
    catalog.header_comment = template.header_comment
    headers = dict(catalog.mime_headers)
    headers["Plural-Forms"] = PLURALS[language]
    catalog.mime_headers = list(headers.items())
    _header(catalog)
    return _text(catalog, locale=True)


def compiled(language: str) -> bytes:
    """``tabalyst.mo`` of ``language``: the translations that are done and not fuzzy."""
    path = LOCALES / language / "LC_MESSAGES" / "tabalyst.po"
    catalog = read_po(io.BytesIO(path.read_bytes()), locale=language)
    stream = io.BytesIO()
    write_mo(stream, catalog, use_fuzzy=False)
    return stream.getvalue()


def run(step: str) -> list[str]:
    """Do ``step``; returns what is out of date (``check``) or what was written."""
    changed: list[str] = []
    if step in {"extract", "all"} and _write(TEMPLATE, extracted_text()):
        changed.append(str(TEMPLATE.relative_to(ROOT)))
    if step in {"update", "all"}:
        for language in languages():
            path = LOCALES / language / "LC_MESSAGES" / "tabalyst.po"
            if _write(path, updated(language)):
                changed.append(str(path.relative_to(ROOT)))
    if step in {"compile", "all"}:
        for language in languages():
            target = LOCALES / language / "LC_MESSAGES" / "tabalyst.mo"
            data = compiled(language)
            if not target.is_file() or target.read_bytes() != data:
                target.write_bytes(data)
                changed.append(str(target.relative_to(ROOT)))
    return changed


def stale() -> list[str]:
    """The files of the catalogue that the three steps would change."""
    found: list[str] = []
    if not _same(TEMPLATE, extracted_text()):
        found.append(str(TEMPLATE.relative_to(ROOT)))
        return found
    for language in languages():
        folder = LOCALES / language / "LC_MESSAGES"
        if not _same(folder / "tabalyst.po", updated(language)):
            found.append(str((folder / "tabalyst.po").relative_to(ROOT)))
        elif (
            not (folder / "tabalyst.mo").is_file()
            or (folder / "tabalyst.mo").read_bytes() != compiled(language)
        ):
            found.append(str((folder / "tabalyst.mo").relative_to(ROOT)))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["extract", "update", "compile", "all", "check"])
    step = parser.parse_args(argv).step
    if step == "check":
        old = stale()
        for name in old:
            print(f"out of date: {name}")
        if old:
            print("run: python scripts/i18n_catalog.py all")
        return 1 if old else 0
    for name in run(step):
        print(f"written: {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
