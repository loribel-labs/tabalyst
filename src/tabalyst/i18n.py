# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The language of the pages: which one is active, its texts and its figures.

English is the source language and the default. The language is set for the time of a
rendering and never reaches a JSON document (contract ``docs/dev/report/i18n.md``).
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from gettext import GNUTranslations, NullTranslations
from importlib.resources import files
from typing import Literal, TypeVar, get_args

from tabalyst.errors import ConfigurationError

_K = TypeVar("_K")

Language = Literal["en", "fr"]
LANGUAGES: tuple[Language, ...] = get_args(Language)
DEFAULT_LANGUAGE: Language = "en"

PSEUDO = "x-pseudo"
"""A language of the tests only: it wraps every translated text in ``PSEUDO_MARKS``, so
that a text without marks in a page is one that nobody can translate yet."""
PSEUDO_MARKS = ("\u27e6", "\u27e7")

NARROW_NO_BREAK_SPACE = "\u202f"
NO_BREAK_SPACE = "\u00a0"

# What replaces the marks of a figure written the English way, by language. A language
# that is not here writes its figures as English does. The narrow space is also what
# ``toLocaleString('fr-FR')`` writes in a browser.
_FIGURE_MARKS: dict[str, dict[int, str]] = {
    "fr": str.maketrans(
        {",": NARROW_NO_BREAK_SPACE, ".": ",", "%": f"{NO_BREAK_SPACE}%"}
    ),
}

_active: ContextVar[str] = ContextVar("tabalyst_language", default=DEFAULT_LANGUAGE)


def check_language(value: str) -> Language:
    """``value`` as a language of the report.

    Raises ``ConfigurationError`` for any other one, the test language included.
    """
    for language in LANGUAGES:
        if value == language:
            return language
    raise ConfigurationError(
        f"Unknown report language: {value!r}. Choose one of: {', '.join(LANGUAGES)}."
    )


def active_language() -> str:
    """The language of the page being rendered; English outside a rendering."""
    return _active.get()


@contextmanager
def use_language(language: str | None) -> Iterator[None]:
    """Write the texts and the figures in ``language`` inside the block; ``None`` keeps
    the active one."""
    if language is None:
        yield
        return
    if language != PSEUDO:
        check_language(language)
    token = _active.set(language)
    try:
        yield
    finally:
        _active.reset(token)


class _PseudoTranslations(NullTranslations):
    """The catalogue of ``PSEUDO``: the English text between marks."""

    def gettext(self, message: str) -> str:
        return message.join(PSEUDO_MARKS)

    def ngettext(self, msgid1: str, msgid2: str, n: int) -> str:
        return super().ngettext(msgid1, msgid2, n).join(PSEUDO_MARKS)

    def pgettext(self, context: str, message: str) -> str:
        return message.join(PSEUDO_MARKS)


class _Translations(GNUTranslations):
    """A compiled catalogue that also answers a plain ``gettext`` with the singular form
    of a plural entry of the same text.

    A catalogue holds one entry by English text, so a word that is a plain message in a
    table (``"pattern"``) and a plural one beside a figure (``"1 pattern"``,
    ``"2 patterns"``) is one plural entry, whose first form is the plain word.
    """

    def gettext(self, message: str) -> str:
        found = self._catalog.get(message)  # type: ignore[attr-defined]
        if found is None:
            found = self._catalog.get((message, 0))  # type: ignore[attr-defined]
        if found is None:
            return super().gettext(message)
        return str(found)


@cache
def _catalogue(language: str) -> NullTranslations:
    """The translations of ``language``, read once. Without a compiled catalogue, every
    text stays in English."""
    if language == PSEUDO:
        return _PseudoTranslations()
    path = files("tabalyst").joinpath(f"locales/{language}/LC_MESSAGES/tabalyst.mo")
    if language == DEFAULT_LANGUAGE or not path.is_file():
        return NullTranslations()
    with path.open("rb") as stream:
        return _Translations(stream)


def gettext(message: str) -> str:
    """``message`` in the active language, or unchanged when it has no translation."""
    return _catalogue(_active.get()).gettext(message)


def ngettext(one: str, many: str, number: int) -> str:
    """The form of a message that agrees with ``number`` in the active language."""
    return _catalogue(_active.get()).ngettext(one, many, number)


def pgettext(context: str, message: str) -> str:
    """``message`` in the active language, as it reads in ``context``: for an English word
    that two places of the page need in two different words of another language (a menu
    entry beside a type, a table header beside a type). English prints ``message``."""
    return _catalogue(_active.get()).pgettext(context, message)


def N_(message: str) -> str:
    """Mark ``message`` for the catalogue and keep it as it is: it is translated later,
    where it is printed (``gettext``, ``translated``). For the tables of words of a
    module, which are built once at import, before any language is chosen."""
    return message


def NC_(context: str, message: str) -> str:
    """Mark ``message`` read in ``context`` (``pgettext``) for the catalogue, and keep it as it
    is: for a table of words that is read later, where it is printed."""
    return message


def word(words: Mapping[str, str], code: str, default: str | None = None) -> str:
    """The text of ``code`` in a table of ``N_`` texts, in the active language. A code that
    the table does not know is shown spelled out (``default``, else the code itself),
    never hidden."""
    text = words.get(code)
    return gettext(text) if text is not None else code if default is None else default


def NP_(one: str, many: str) -> tuple[str, str]:
    """Mark a noun phrase and its plural for the catalogue, like ``ngettext`` would, and keep
    the pair: ``ngettext(*pair, count)`` writes it where it is printed."""
    return one, many


def translated(words: Mapping[_K, str]) -> dict[_K, str]:
    """A table of words (``N_`` texts by code) in the active language, read at the time of
    use, never at the import of the module."""
    return {code: gettext(text) for code, text in words.items()}


def num_text(text: str) -> str:
    """A figure already written the English way (``1,234.5``, ``12.50%``), as the active
    language writes it. Only for a figure: the words of a sentence hold the same marks."""
    marks = _FIGURE_MARKS.get(_active.get())
    return text if marks is None else text.translate(marks)


def num(value: float, spec: str = ",") -> str:
    """``value`` formatted by ``spec`` (as the built-in ``format``: ``,`` by default,
    ``.1%``, ``,.2f``, ``+.3f``), then written as the active language does.

    For what a reader reads, never for a CSS length or a value a script parses.
    """
    return num_text(format(value, spec))
