# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The plain-text report of a comparison, read from its results alone."""

from __future__ import annotations

from collections.abc import Sequence

from tabalyst.compare.labels import NATURE_LABELS
from tabalyst.compare.natures import NATURES, Nature
from tabalyst.compare.result import CompareResult, KeyFacts

RULE = "-" * 63
LABEL_WIDTH = 28
NUMBER_WIDTH = 12
FILES_BY_TABLE = 5
"""Compared files side by side in a table of the terminal; the next ones follow in
another table."""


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


def _natures(result: CompareResult) -> dict[Nature, int]:
    counts = dict.fromkeys(NATURES, 0)
    for column in result.column_differences:
        for entry in column.natures:
            counts[entry.nature] += entry.count
    return counts


def _repeats(keys: KeyFacts) -> str:
    return f"  (exact copies {keys.exact_copies:,}, conflicts {keys.conflicts:,})"


def _keys(name: str, keys: KeyFacts) -> list[str]:
    lines = [_line(f"{name} rows", keys.repeated_rows, _repeats(keys))]
    if keys.empty_rows:
        lines.append(_line("  With an empty key", keys.empty_rows))
    return lines


def repeated_keys_warning(
    results: Sequence[CompareResult], labels: Sequence[str]
) -> str | None:
    """One sentence when a file repeats a key, ``None`` otherwise."""
    result = results[0]
    counted = [(result.reference.name, result.reference_keys)] + [
        (label, entry.compared_keys)
        for entry, label in zip(results, labels, strict=True)
    ]
    parts = [
        f"{keys.repeated_rows:,} in {name}{_repeats(keys)[1:]}"
        for name, keys in counted
        if keys is not None and keys.repeated_rows
    ]
    if not parts:
        return None
    listed = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
    return (
        f"key column {result.key!r} repeats values. Only the first row of each key is "
        f"compared; rows left out: {listed}."
    )


def render_text(results: Sequence[CompareResult], labels: Sequence[str]) -> str:
    """The report as lines of text, ending with a newline: the detail of the only
    compared file, or the counts of several ones side by side."""
    if len(results) > 1:
        return _render_several(results, labels)
    result = results[0]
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
    ]
    if result.reference_keys is not None and result.compared_keys is not None:
        old, new = result.reference_keys, result.compared_keys
        if old.repeated_rows or new.repeated_rows or old.empty_rows or new.empty_rows:
            lines += ["", "Rows left out: their key came earlier in the file"]
            lines += _keys("Reference", old) + _keys("Compared", new)
    lines += [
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
    counts = _natures(result)
    if result.changed_values:
        lines += ["", "Different values by nature"]
        lines += [
            _line(
                NATURE_LABELS[nature][0],
                count,
                _percent(count, result.changed_values),
            )
            for nature, count in sorted(counts.items(), key=lambda item: -item[1])
            if count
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


def _cells(label: str, values: Sequence[str]) -> str:
    return f"  {label:<{LABEL_WIDTH}}" + "".join(
        f"{value:>{NUMBER_WIDTH}}" for value in values
    )


def _render_several(results: Sequence[CompareResult], labels: Sequence[str]) -> str:
    first = results[0]
    lines = [
        "Tabalyst Compare",
        RULE,
        f"Reference    {first.reference.name} ({first.reference_rows:,} rows)",
        *(
            f"{'Compared' if at == 1 else '':<13}[{at}] {label}"
            for at, label in enumerate(labels, start=1)
        ),
        f"Columns      {len(first.columns):,} (same structure)",
        f"Matching     by key column {first.key!r}",
        f"Method       {_method(results[-1])}",
    ]
    counts = [_natures(result) for result in results]
    for start in range(0, len(results), FILES_BY_TABLE):
        part = results[start : start + FILES_BY_TABLE]
        numbers = [f"[{at}]" for at in range(start + 1, start + len(part) + 1)]
        rows: list[tuple[str, list[int]]] = [
            ("Compared rows", [r.compared_rows for r in part]),
            ("Deleted rows", [r.deleted_rows for r in part]),
            ("Matched rows", [r.matched_rows for r in part]),
            ("  Unchanged", [r.unchanged_rows for r in part]),
            ("  Modified", [r.modified_rows for r in part]),
            ("Added rows", [r.added_rows for r in part]),
        ]
        repeated = [
            0 if r.compared_keys is None else r.compared_keys.repeated_rows
            for r in part
        ]
        if any(repeated):
            rows.append(("Rows left out, repeated key", repeated))
        rows.append(("Compared values", [r.compared_values for r in part]))
        rows.append(("Different values", [r.changed_values for r in part]))
        lines += ["", _cells("", numbers)]
        lines += [_cells(name, [f"{n:,}" for n in found]) for name, found in rows]
        lines.append(
            _cells(
                "  Of the compared values",
                [
                    f"{r.changed_values / r.compared_values:.2%}"
                    if r.compared_values
                    else "-"
                    for r in part
                ],
            )
        )
        found_here = counts[start : start + FILES_BY_TABLE]
        natures = [nature for nature in NATURES if any(c[nature] for c in found_here)]
        if natures:
            lines += ["", "Different values by nature"]
            lines += [
                _cells(
                    NATURE_LABELS[nature][0],
                    [f"{c[nature]:,}" for c in found_here],
                )
                for nature in natures
            ]
    return "\n".join(lines) + "\n"
