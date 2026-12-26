# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The words of the natures and notices of a comparison, for its page and its summary."""

from __future__ import annotations

from typing import Final

from tabalyst.compare.natures import Nature
from tabalyst.compare.result import RepairStatus

NATURE_LABELS: Final[dict[Nature, tuple[str, str]]] = {
    "emptied": ("Emptied", "A value became empty."),
    "filled": ("Filled", "An empty value received one."),
    "whitespace": ("Spaces", "Only the spaces differ."),
    "case": ("Letter case", "Only upper and lower case differ."),
    "accents": ("Accents", "Only the accents differ, with or without the case."),
    "same_number": ("Same number", "The same number written in another way."),
    "same_date": ("Same date", "The same date or time in another format."),
    "ambiguous": (
        "Ambiguous",
        "A number or a date that reads in two ways: it may be the same or another.",
    ),
    "leading_zeros": ("Leading zeros", "Only the zeros at the start differ."),
    "other_number": ("Other number", "Another number."),
    "other_date": ("Other date", "Another date or time."),
    "type_changed": (
        "Type changed",
        "One value is a number, a date or a text, the other is not of the same type.",
    ),
    "punctuation": (
        "Punctuation",
        "Only the punctuation differs, with or without the spaces, accents and case.",
    ),
    "other_text": ("Other text", "Another text."),
}
"""The label of each nature and what it means."""

STATUS_LABELS: Final[dict[RepairStatus, tuple[str, str]]] = {
    "repaired": (
        "Repaired",
        "Different at the start, now the value of the reference.",
    ),
    "untouched": (
        "Not touched",
        "Different at the start, still the value of the starting file.",
    ),
    "still_different": (
        "Changed, still different",
        "Different at the start, now another value that is not the one of the reference.",
    ),
    "new": (
        "New difference",
        "The value of the reference at the start, now another one.",
    ),
}
"""The label of what became of a value and what it means."""
