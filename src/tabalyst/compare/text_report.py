# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The plain-text report of a comparison, read from a ``CompareResult`` alone."""

from __future__ import annotations

from tabalyst.compare.result import CompareResult

RULE = "-" * 63
LABEL_WIDTH = 28
NUMBER_WIDTH = 12


def _percent(part: int, whole: int) -> str:
    if whole == 0:
        return ""
    return f"  ({part / whole:.2%} of {whole:,})"


def _line(label: str, value: int, note: str = "") -> str:
    return f"  {label:<{LABEL_WIDTH}}{value:>{NUMBER_WIDTH},}{note}"


def _method(result: CompareResult) -> str:
    reading = result.reading
    if reading.method == "stream" and reading.key_index is not None:
        where = "in memory" if reading.key_index == "memory" else "on disk"
        return f"stream, reference indexed by key {where}"
    if reading.method == "stream":
        return f"stream, window of {reading.window:,} reference rows"
    return "memory"


def render_text(result: CompareResult) -> str:
    """The report as lines of text, ending with a newline."""
    matching = (
        "row order" if result.matching == "order" else f"key column {result.key!r}"
    )
    lines = [
        "Tabalyst Compare",
        RULE,
        f"Reference    {result.reference.name}",
        f"Compared     {result.compared.name}",
        f"Columns      {len(result.columns):,} (same structure)",
        f"Matching     by {matching}",
        f"Method       {_method(result)}",
        "",
        "Rows",
        _line("Reference rows", result.reference_rows),
        _line("Compared rows", result.compared_rows),
        _line(
            "Deleted rows",
            result.deleted_rows,
            _percent(result.deleted_rows, result.reference_rows),
        ),
        _line("Matched rows", result.matched_rows),
        _line(
            "  Unchanged",
            result.unchanged_rows,
            _percent(result.unchanged_rows, result.matched_rows),
        ),
        _line(
            "  Modified",
            result.modified_rows,
            _percent(result.modified_rows, result.matched_rows),
        ),
        _line("Added rows", result.added_rows),
        "",
        "Values",
        _line("Reference values", result.reference_values),
        _line("Compared values", result.compared_values),
        _line(
            "Different values",
            result.changed_values,
            _percent(result.changed_values, result.compared_values),
        ),
    ]
    changed = [
        (name, count) for name, count in result.changes_by_column.items() if count
    ]
    if changed:
        lines += ["", "Different values by column"]
        lines += [_line(name, count) for name, count in changed]
    if result.added_rows:
        lines += [
            "",
            "Note: added rows match no reference row; the compared file is",
            "expected to hold only deleted or modified rows.",
        ]
        if result.reading.method == "stream" and result.matching == "order":
            lines += [
                "Some may be a block of deleted rows longer than the window:",
                "the counts are then an estimate (see --window).",
            ]
    return "\n".join(lines) + "\n"
