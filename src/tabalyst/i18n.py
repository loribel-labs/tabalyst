# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The language of the pages: which one is active, its texts and its figures.

English is the source language and the default. The language is set for the time of a
rendering and never reaches a JSON document (contract ``docs/dev/report/i18n.md``).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from gettext import GNUTranslations, NullTranslations
from importlib.resources import files
from typing import Literal, get_args

from tabalyst.errors import ConfigurationError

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
        return GNUTranslations(stream)


def gettext(message: str) -> str:
    """``message`` in the active language, or unchanged when it has no translation."""
    return _catalogue(_active.get()).gettext(message)


def ngettext(one: str, many: str, number: int) -> str:
    """The form of a message that agrees with ``number`` in the active language."""
    return _catalogue(_active.get()).ngettext(one, many, number)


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
