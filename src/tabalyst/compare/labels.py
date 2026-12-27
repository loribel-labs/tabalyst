# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The words of the natures and statuses of a comparison, for its pages and its summary,
and the texts that the scripts of its pages write."""

from __future__ import annotations

import re
from collections.abc import Mapping
from decimal import Decimal
from typing import Final, TypeVar

from tabalyst.compare.document import DateInterval, NumberInterval
from tabalyst.compare.natures import Nature
from tabalyst.compare.result import RepairStatus
from tabalyst.i18n import N_, NC_, gettext, ngettext, num, num_text, pgettext

_K = TypeVar("_K")

NATURE_LABELS: Final[dict[Nature, tuple[str, str]]] = {
    "emptied": (NC_("nature", "Emptied"), N_("A value became empty.")),
    "filled": (NC_("nature", "Filled"), N_("An empty value received one.")),
    "whitespace": (NC_("nature", "Spaces"), N_("Only the spaces differ.")),
    "case": (NC_("nature", "Letter case"), N_("Only upper and lower case differ.")),
    "accents": (
        NC_("nature", "Accents"),
        N_("Only the accents differ, with or without the case."),
    ),
    "same_number": (
        NC_("nature", "Same number"),
        N_("The same number written in another way."),
    ),
    "same_date": (
        NC_("nature", "Same date"),
        N_("The same date or time in another format."),
    ),
    "ambiguous_number": (
        NC_("nature", "Ambiguous number"),
        N_("A number that reads in two ways: it may be the same or another."),
    ),
    "ambiguous_date": (
        NC_("nature", "Ambiguous date"),
        N_(
            "A date whose day and month read in two ways: it may be the same or another."
        ),
    ),
    "leading_zeros": (
        NC_("nature", "Leading zeros"),
        N_("Only the zeros at the start differ."),
    ),
    "other_number": (NC_("nature", "Other number"), N_("Another number.")),
    "other_date": (NC_("nature", "Other date"), N_("Another date or time.")),
    "type_changed": (
        NC_("nature", "Type changed"),
        N_(
            "One value is a number, a date or a text, the other is not of the same type."
        ),
    ),
    "punctuation": (
        NC_("nature", "Punctuation"),
        N_(
            "Only the punctuation differs, with or without the spaces, accents and case."
        ),
    ),
    "other_text": (NC_("nature", "Other text"), N_("Another text.")),
}
"""The label of each nature and what it means, in English: the summary of the terminal
prints it, the pages read ``nature_words``."""

STATUS_LABELS: Final[dict[RepairStatus, tuple[str, str]]] = {
    "repaired": (
        NC_("status", "Repaired"),
        N_("Different at the start, now the value of the reference."),
    ),
    "repaired_within_tolerance": (
        NC_("status", "Repaired within tolerance"),
        N_(
            "Different at the start, now a number close enough to the one of the reference "
            "for the tolerance of the column."
        ),
    ),
    "untouched": (
        NC_("status", "Not touched"),
        N_("Different at the start, still the value of the starting file."),
    ),
    "still_different": (
        NC_("status", "Changed, still different"),
        N_(
            "Different at the start, now another value that is not the one of the reference."
        ),
    ),
    "new": (
        NC_("status", "New difference"),
        N_("Correct at the start, now another value."),
    ),
    "reformatted": (
        NC_("status", "Reformatted date"),
        N_(
            "The date of the reference at the start, now the same date written otherwise."
        ),
    ),
}
"""The label of what became of a value and what it means, in English."""


def _translated(
    context: str, words: Mapping[_K, tuple[str, str]]
) -> dict[_K, tuple[str, str]]:
    return {
        code: (pgettext(context, label), gettext(meaning))
        for code, (label, meaning) in words.items()
    }


def nature_words() -> dict[Nature, tuple[str, str]]:
    """``NATURE_LABELS`` in the active language."""
    return _translated("nature", NATURE_LABELS)


def status_words() -> dict[RepairStatus, tuple[str, str]]:
    """``STATUS_LABELS`` in the active language."""
    return _translated("status", STATUS_LABELS)


_DATE_INTERVALS: Final[dict[tuple[int | None, int | None], str]] = {
    (None, -366): N_("Over 365 days earlier"),
    (-366, -31): N_("31 to 365 days earlier"),
    (-31, -8): N_("8 to 30 days earlier"),
    (-8, -2): N_("2 to 7 days earlier"),
    (-2, -1): N_("1 day earlier"),
    (-1, 0): N_("Less than 1 day earlier"),
    (0, 1): N_("Less than 1 day later"),
    (1, 2): N_("1 day later"),
    (2, 8): N_("2 to 7 days later"),
    (8, 31): N_("8 to 30 days later"),
    (31, 366): N_("31 to 365 days later"),
    (366, None): N_("Over 365 days later"),
}
_DURATION: Final = re.compile(
    r"(-?)P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?)?"
)


def number_gap_words(gap: str) -> str:
    """A gap between two numbers with its sign, as the active language writes it."""
    # A gap too long to be written out keeps its exponent.
    text = gap if "E" in gap else f"{Decimal(gap):,f}"
    sign = "" if gap.startswith("-") or gap == "0" else "+"
    return num_text(sign + text).replace("-", "\u2212")


def date_gap_words(gap: str) -> str:
    """An ISO 8601 duration of the document in words, with its sign: ``+1 day 2 h``."""
    found = _DURATION.fullmatch(gap)
    if found is None:
        return gap
    sign, days, hours, minutes, seconds = found.groups()
    parts = []
    if days:
        parts.append(ngettext("%(num)s day", "%(num)s days", int(days)))
        parts[0] %= {"num": num(int(days))}
    parts += [
        f"{num_text(value)} {unit}"
        for value, unit in ((hours, "h"), (minutes, "min"), (seconds, "s"))
        if value
    ]
    return ("\u2212" if sign else "+") + " ".join(parts)


def interval_words(interval: NumberInterval | DateInterval) -> str:
    """The name of an interval of gaps, in the active language."""
    if isinstance(interval, DateInterval):
        return gettext(_DATE_INTERVALS[interval.lower_days, interval.upper_days])
    lower, upper = interval.lower, interval.upper
    if lower is None or upper is None:
        text = (
            gettext("%(bound)s or less")
            if lower is None
            else gettext("%(bound)s or more")
        )
        return text % {"bound": number_gap_words(upper or lower or "0")}
    return gettext("%(first)s to %(last)s") % {
        "first": number_gap_words(lower),
        "last": number_gap_words(upper),
    }


def script_texts() -> dict[str, str | dict[str, str]]:
    """The texts that the scripts of the pages fill and write, in the active language:
    the counts under the filters, the button of the theme and, in ``charts``, the words of
    the charts."""
    return {
        "theme": {
            "auto": gettext("Theme: auto (system). Click to change."),
            "light": gettext("Theme: light. Click to change."),
            "dark": gettext("Theme: dark. Click to change."),
        },
        "columns": gettext("Columns shown: %(visible)s of %(total)s"),
        "rows": gettext("%(count)s of %(total)s rows"),
        "charts": {
            "differences": gettext("%(count)s differences"),
            "times": gettext("%(count)s times"),
            "records": gettext("Records %(first)s to %(last)s"),
            "deleted": gettext("%(count)s deleted rows"),
            "modified": gettext("%(count)s modified rows"),
            "added": gettext("%(count)s added rows"),
            "statusPart": gettext(
                "%(name)s: %(count)s values, %(share)s of the differences at the start"
            ),
            "newValues": gettext("%(name)s: %(count)s values"),
            "cellRemoved": gettext("%(count)s of %(of)s duplicates removed, %(share)s"),
            "cellNew": gettext(
                "%(count)s new differences, %(share)s of those of the file"
            ),
            "cellRepaired": gettext("%(count)s of %(of)s repaired, %(share)s"),
            "perRow": gettext("Different values in the row"),
            "changes": gettext("%(count)s rows with %(different)s different values"),
            "cell": gettext("%(count)s differences, %(share)s of the column"),
            "cellFile": gettext("%(count)s differences, %(share)s of the file"),
            "present": gettext("%(name)s: %(share)s (%(count)s)"),
            "cellPresent": gettext("%(count)s values, %(share)s of the values present"),
            "cellRows": gettext("%(count)s differences, %(share)s of the matched rows"),
        },
    }
