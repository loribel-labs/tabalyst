# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The nature of a difference between two values: what the text itself proves, read
value by value, never a cause."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, time, timedelta
from decimal import MAX_EMAX, MIN_EMIN, ROUND_UP, Context, Decimal
from functools import lru_cache
from typing import Final, Literal, get_args

from tabalyst.scanner.detectors.number import NumberDetector
from tabalyst.scanner.detectors.temporal import DateDetector

Nature = Literal[
    "emptied",
    "filled",
    "whitespace",
    "case",
    "accents",
    "same_number",
    "same_date",
    "ambiguous_number",
    "ambiguous_date",
    "leading_zeros",
    "other_number",
    "other_date",
    "type_changed",
    "punctuation",
    "other_text",
]

NATURES: Final[tuple[Nature, ...]] = get_args(Nature)
"""Every nature, in the order they are tried: a difference has the first that fits."""

DateOrder = Literal["dmy", "mdy"]
"""The order of the day and the month in a date that reads in two ways."""

DATE_ORDERS: Final[tuple[DateOrder, ...]] = get_args(DateOrder)

DateReading = Literal["dmy", "mdy", "both"]
"""The orders that read a date: a single one, or both with two different dates."""

_CACHED_PAIRS: Final = 4096
"""Pairs whose nature is remembered: a repeated change is read once."""

_GAPS: Final = Context(
    prec=2000, rounding=ROUND_UP, Emin=MIN_EMIN, Emax=MAX_EMAX, traps=[]
)
"""Exact for any number a file holds in practice, where the default context would round
at 28 digits. Beyond it, a gap is rounded up, so none is accepted by mistake."""

_CACHED_DATES: Final = 65_536
"""Dates whose order is remembered: a century has fewer days."""

_NUMBER = NumberDetector({})
_NUMBER_CONVENTIONS = tuple(
    NumberDetector({"conventions": (name,)}) for name in ("dot", "comma")
)
_DATE_DETECTORS: Final[dict[DateOrder, DateDetector]] = {
    "mdy": DateDetector({"orders": ("YMD", "MDY")}),
    "dmy": DateDetector({"orders": ("YMD", "DMY")}),
}

# The combining diacritical marks. Other scripts write vowels with combining marks:
# removing those would make different words equal.
_MARKS = re.compile("[\u0300-\u036f]")

_Instant = tuple[str, datetime | time]


@lru_cache(maxsize=_CACHED_PAIRS)
def nature_of(before: str, after: str, date_order: DateOrder | None = None) -> Nature:
    """The nature of the change from ``before`` to ``after``, two different texts.

    Numbers and dates are read as Scan reads them, without the evidence of the other
    values of the column: a change whose reading depends on a convention (``1,234``) or
    on the order of a date (``03/04/2026``) is ambiguous. ``date_order`` settles the
    dates that read in two ways, and only them: ``25/12/2026`` keeps its one reading.
    Numbers and dates are tried before punctuation, or ``3.50`` changed to ``350`` would
    pass for a comma.
    """
    old, new = " ".join(before.split()), " ".join(after.split())
    if old == new:
        return "whitespace"
    if not new:
        return "emptied"
    if not old:
        return "filled"
    if old.casefold() == new.casefold():
        return "case"
    plain_old, plain_new = _plain(old), _plain(new)
    if plain_old == plain_new:
        return "accents"

    old_numbers, new_numbers = _numbers(old), _numbers(new)
    old_dates = frozenset() if old_numbers else _dates(old, date_order)
    new_dates = frozenset() if new_numbers else _dates(new, date_order)
    if old_numbers and new_numbers:
        if not old_numbers & new_numbers:
            return "other_number"
        if len(old_numbers) == len(new_numbers) == 1:
            return "same_number"
        # A plain decimal such as 39.900 is read with its point, as Scan does.
        usual = _usual_number(old)
        same = usual is not None and usual == _usual_number(new)
        return "same_number" if same else "ambiguous_number"
    if old_dates and new_dates:
        if not old_dates & new_dates:
            return "other_date"
        settled = len(old_dates) == len(new_dates) == 1
        return "same_date" if settled else "ambiguous_date"
    if old.lstrip("0") == new.lstrip("0"):
        return "leading_zeros"
    if old_numbers or new_numbers or old_dates or new_dates:
        return "type_changed"

    if old.replace(" ", "") == new.replace(" ", ""):
        return "whitespace"
    if _letters(plain_old) == _letters(plain_new):
        return "punctuation"
    return "other_text"


@lru_cache(maxsize=_CACHED_PAIRS)
def tolerated_gap(before: str, after: str, tolerance: Decimal) -> Decimal | None:
    """The gap between two numbers, exact, when it is at most ``tolerance``, else ``None``.

    Also ``None`` unless both texts read as one number, as ``nature_of`` reads them: a
    date, a text, an empty value and an ambiguous number (``1,234``) have no gap. The way
    the numbers are written does not count: ``3.50`` and ``3.5`` have a gap of 0.
    """
    old, new = " ".join(before.split()), " ".join(after.split())
    first, second = _usual_number(old), _usual_number(new)
    if first is None or second is None:
        return None
    gap = _GAPS.subtract(first, second).copy_abs()
    if gap > tolerance:
        return None
    # 39.900 and 39900 may be the same number: the change is ambiguous.
    if gap and _numbers(old) & _numbers(new):
        return None
    return gap


def one_number(text: str) -> Decimal | None:
    """The number ``text`` is, ``None`` for any other value and for a number that reads in
    two ways: the only values that ``tolerated_gap`` can accept a gap between."""
    return _usual_number(" ".join(text.split()))


@lru_cache(maxsize=_CACHED_PAIRS)
def number_gap(before: str, after: str) -> Decimal | None:
    """What was added to the number ``before`` to give ``after``, exact, as
    ``tolerated_gap`` measures it: ``None`` unless both texts read as one number."""
    old, new = one_number(before), one_number(after)
    return None if old is None or new is None else _GAPS.subtract(new, old)


DateGapProblem = Literal["ambiguous", "not_measured"]


@lru_cache(maxsize=_CACHED_PAIRS)
def date_gap(
    before: str, after: str, date_order: DateOrder | None = None
) -> timedelta | DateGapProblem:
    """The time from the date ``before`` to ``after``. ``ambiguous`` when one of them reads
    in two ways, ``not_measured`` for a time without a date, or when only one of the two
    has an offset from UTC."""
    old = _dates(" ".join(before.split()), date_order)
    new = _dates(" ".join(after.split()), date_order)
    if len(old) > 1 or len(new) > 1:
        return "ambiguous"
    for (old_kind, first), (new_kind, second) in zip(old, new, strict=False):
        if (
            old_kind == new_kind
            and isinstance(first, datetime)
            and isinstance(second, datetime)
        ):
            return second - first
    return "not_measured"


def _plain(text: str) -> str:
    return _MARKS.sub("", unicodedata.normalize("NFD", text)).casefold()


def _letters(text: str) -> str:
    """``text`` without its spaces and punctuation; symbols such as ``+`` stay."""
    return "".join(
        character
        for character in text
        if not character.isspace() and unicodedata.category(character)[0] != "P"
    )


def _decimal(value: object) -> Decimal | None:
    return Decimal(value) if isinstance(value, int | Decimal) else None


def _numbers(text: str) -> frozenset[Decimal]:
    """The numbers ``text`` may be, one per convention that reads it."""
    found = (detector.classify(text) for detector in _NUMBER_CONVENTIONS)
    values = (_decimal(reading.value) for reading in found if reading is not None)
    return frozenset(value for value in values if value is not None)


def _usual_number(text: str) -> Decimal | None:
    reading = _NUMBER.classify(text)
    return None if reading is None else _decimal(reading.value)


def _dates(text: str, date_order: DateOrder | None) -> frozenset[_Instant]:
    """The dates or times ``text`` may be, one per order of day and month, or the one
    of ``date_order`` when it is given and the text reads in both.

    A date is its midnight, so that adding ``00:00`` is a change of format; a date
    and time with an offset never equals one without.
    """
    instants = _instants(text)
    if date_order is not None and date_order in instants:
        return frozenset({instants[date_order]})
    return frozenset(instants.values())


@lru_cache(maxsize=_CACHED_DATES)
def date_reading(text: str) -> DateReading | None:
    """What the order of the day and the month does to ``text``: ``dmy`` or ``mdy`` for a
    date that only this order reads (``25/12/2026``), ``both`` for a date that each order
    reads as another one (``03/04/2026``). ``None`` when the order plays no part."""
    instants = _instants(" ".join(text.split()))
    if len(instants) == 1:
        return next(iter(instants))
    return "both" if len(set(instants.values())) > 1 else None


def is_date(text: str) -> bool:
    """Whether ``text`` reads as a date or a time, in any order."""
    return bool(_instants(" ".join(text.split())))


def _instants(text: str) -> dict[DateOrder, _Instant]:
    """The date or time that each order reads in ``text``, without those that do not."""
    instants: dict[DateOrder, _Instant] = {}
    for order, detector in _DATE_DETECTORS.items():
        reading = detector.classify(text)
        value = None if reading is None else reading.value
        if isinstance(value, datetime):
            instants[order] = ("local" if value.tzinfo is None else "zoned", value)
        elif isinstance(value, date):
            instants[order] = ("local", datetime.combine(value, time()))
        elif isinstance(value, time):
            instants[order] = ("time", value)
    return instants
