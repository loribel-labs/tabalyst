# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The plain-text report of a comparison, read from its results alone."""

from __future__ import annotations

from collections.abc import Sequence

from tabalyst.compare.dateorders import (
    MAX_ORDER_VALUES,
    MIN_PROOF_ROWS,
    DateOrderSearch,
    Proofs,
)
from tabalyst.compare.document import (
    date_order_groups,
    default_labels,
    mixed_dates,
    options_text,
)
from tabalyst.compare.labels import NATURE_LABELS, STATUS_LABELS
from tabalyst.compare.natures import NATURES, Nature
from tabalyst.compare.result import (
    REPAIR_STATUSES,
    SINCE_STATUSES,
    START_STATUSES,
    CompareResult,
    KeyFacts,
    RepairResult,
    RepairStatus,
    start_statuses,
)
from tabalyst.compare.rules import decimal_text

RULE = "-" * 63
LABEL_WIDTH = 28
NUMBER_WIDTH = 12
FILES_BY_TABLE = 5
"""Compared files side by side in a table of the terminal; the next ones follow in
another table."""
MAX_MIXED_COLUMNS = 5
"""Columns with dates in both orders that the warning names."""
MAX_LISTED_ORDERS = 12
"""Values whose order the summary lists: a search can find hundreds of them, all in the
document."""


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
    counted = [(result.reference.name, result.reference_keys)]
    if result.repair is not None:
        start = result.repair.start
        counted.append((f"{start.compared.name} (start)", start.compared_keys))
    counted += [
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


def _start_line(result: CompareResult) -> list[str]:
    if result.repair is None:
        return []
    start = result.repair.start.compared
    return [f"Start        {start.name} ({start.rows:,} rows)"]


def _scope_lines(result: CompareResult) -> list[str]:
    """What the comparison leaves out: its ignored columns and its tolerances."""
    lines = []
    if result.ignored_columns:
        lines.append(f"Ignored      {', '.join(result.ignored_columns)}")
    tolerances = result.tolerances
    if tolerances:
        given = [
            f"{decimal_text(tolerances.columns[name])} for {name}"
            for name in dict.fromkeys(result.columns)
            if name in tolerances.columns
        ]
        if tolerances.every is not None:
            which = "the other columns" if given else "every column"
            given.append(f"{decimal_text(tolerances.every)} for {which}")
        lines.append(f"Tolerance    {', '.join(given)}")
    by = result.date_order_by
    if by is not None:
        orders = [f"{order} for {value!r}" for value, order in by.orders.items()]
        if len(orders) > MAX_LISTED_ORDERS:
            left = len(orders) - MAX_LISTED_ORDERS
            orders = [*orders[:MAX_LISTED_ORDERS], f"and {left:,} more"]
        if result.date_order is not None:
            orders.append(f"{result.date_order} for the other values")
        lines.append(f"Date order   by column {by.column!r}: {', '.join(orders)}")
    if result.date_order_search is not None:
        lines += _search_lines(result.date_order_search)
    return lines


def _search_lines(search: DateOrderSearch) -> list[str]:
    """What ``--date-order auto`` found, and the options that do without it."""
    if search.outcome == "not_found":
        return ["Date order   searched for, not found: the dates stay ambiguous"]
    lines = []
    if search.date_order is not None:
        lines.append(f"Date order   {search.date_order} for every row")
    lines.append("             found by --date-order auto")
    if search.others:
        lines.append(f"             other columns that fit: {', '.join(search.others)}")
    by = search.by
    if by is None or len(by.orders) <= MAX_LISTED_ORDERS:
        lines.append(f"             same as {options_text(search.options)}")
    return lines


def _search_proofs(result: CompareResult) -> list[str]:
    """The rows that prove each order found, or that prove none for the column asked for."""
    search = result.date_order_search
    if search is None:
        return []
    names = [result.reference.name]
    if result.repair is not None:
        names.append(result.repair.start.compared.name)

    def files(proofs: Sequence[Proofs]) -> list[str]:
        return [
            _cells(f"  {name}", [f"{entry.day_first:,}", f"{entry.month_first:,}"])
            for name, entry in zip(names, proofs, strict=True)
        ]

    lines = [
        "",
        "Proofs of the date order: rows with a date that reads in one order only",
        _cells("", ["Day first", "Month first"]),
    ]
    if not search.values:
        return [*lines, "  Every row", *files(search.files)]
    for value in search.values[:MAX_LISTED_ORDERS]:
        lines.append(f"  {value.value!r} ({value.date_order or 'no order'})")
        lines += files(value.files)
    left = len(search.values) - MAX_LISTED_ORDERS
    if left > 0:
        lines.append(f"  and {left:,} more values, in the document")
    return lines


def _date_orders(results: Sequence[CompareResult], labels: Sequence[str]) -> list[str]:
    """What the order of each value read, one line for each file that has dates."""
    groups = date_order_groups(results, labels)
    if not groups:
        return []
    lines = [
        "",
        "Dates by order, among those that differ from the reference",
        _cells("", ["Rows", "Settled", "Ambiguous", "Contrary"]),
    ]
    for group in groups:
        name = "other values" if group.value is None else repr(group.value)
        lines.append(
            _cells(f"{name} ({group.date_order or 'no order'})", [f"{group.rows:,}"])
        )
        lines += [
            _cells(
                f"  {file.label}",
                [
                    "",
                    *(
                        f"{count:,}"
                        for count in (file.settled, file.ambiguous, file.contradicting)
                    ),
                ],
            )
            for file in group.files
            if file.settled or file.ambiguous or file.day_first or file.month_first
        ]
    return lines


def _statuses(result: CompareResult) -> dict[RepairStatus, int]:
    counts = dict.fromkeys(REPAIR_STATUSES, 0)
    if result.repair is not None:
        for column in result.repair.columns:
            for entry in column.counts:
                counts[entry.status] += entry.count
    return counts


def _emptied(repair: RepairResult) -> int:
    return sum(
        column.still_different_emptied
        + sum(
            entry.count
            for entry in column.counts
            if (entry.status, entry.nature) == ("new", "emptied")
        )
        for column in repair.columns
    )


def probable_key_changes_warning(
    results: Sequence[CompareResult], labels: Sequence[str]
) -> str | None:
    """One sentence when rows were probably found again under another key, else ``None``."""
    parts = [
        f"{result.key_changes.pairs:,} in {label}"
        for result, label in zip(results, labels, strict=True)
        if result.key_changes is not None and result.key_changes.pairs
    ]
    if not parts:
        return None
    listed = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
    return (
        f"the key {results[0].key!r} of some rows was probably changed: {listed}. Each of "
        "them is still counted as a deleted row and an added one."
    )


def ambiguous_dates_note(results: Sequence[CompareResult]) -> str | None:
    """One sentence when a difference depends on the order of a date, else ``None``."""
    count = sum(_natures(result)["ambiguous_date"] for result in results)
    if not count:
        return None
    said = f"{count:,} different values are dates that read in two ways, such as 03/04/2026. "
    by = results[0].date_order_by
    search = results[0].date_order_search
    if search is not None and search.problem == "no_column":
        # One order for every row would read some of these dates wrong.
        return said.rstrip()
    if by is None:
        said += "Use --date-order dmy or --date-order mdy to settle them"
        # The search was made: its own warning says why it found nothing.
        return f"{said}{'.' if search else ', or --date-order auto to search for the order.'}"
    if search is not None:
        return said + (
            f"The value of {by.column!r} in their rows proves no order: give it with "
            "--date-order VALUE=dmy or --date-order VALUE=mdy, beside the options that the "
            "summary gives for the other values."
        )
    return said + (
        f"The value of {by.column!r} in their rows has no order: add it with "
        "--date-order VALUE=dmy or --date-order VALUE=mdy."
    )


def date_order_search_warning(results: Sequence[CompareResult]) -> str | None:
    """One sentence when ``--date-order auto`` found no order, with what to do."""
    search = results[0].date_order_search
    if search is None or search.problem is None:
        return None
    proof = "a date that reads in one order only, such as 25/12/2026"
    reason = {
        "no_proof": f"no row has {proof}",
        "few_proofs": f"fewer than {MIN_PROOF_ROWS} rows of a file have {proof}",
        "no_column": "the dates are written in both orders and no column explains them "
        "without a contrary date",
        "no_value": f"no value of column {search.asked!r} has {MIN_PROOF_ROWS} rows of a "
        f"file with {proof}, and none in the other order",
        "too_many_values": f"column {search.asked!r} has more than {MAX_ORDER_VALUES:,} "
        "values",
    }[search.problem]
    said = (
        f"--date-order auto found no order: {reason}. The dates such as 03/04/2026 stay "
        "ambiguous."
    )
    if search.problem != "no_column":
        return said
    return said + (
        " If you know the column, name it with --date-order-by COLUMN: the order of each "
        "value is then searched for on its own."
    )


def date_order_by_warnings(
    results: Sequence[CompareResult], labels: Sequence[str] | None = None
) -> list[str]:
    """What does not fit the order given to each value of ``--date-order-by``: a value that
    the reference lacks, and dates that read only in the other order."""
    by = results[0].date_order_by
    if by is None:
        return []
    if labels is None:
        labels = default_labels([result.compared.name for result in results])
    groups = date_order_groups(results, labels)
    found = []
    missing = [repr(group.value) for group in groups if not group.rows]
    if missing:
        found.append(
            f"no reference row has {', '.join(missing)} in column {by.column!r}: the "
            "values of --date-order are exact, check how they are written."
        )
    against = [
        f"{'the other values' if group.value is None else repr(group.value)} "
        f"({group.date_order}), "
        + " and ".join(
            f"{file.contradicting:,} in {file.label}"
            for file in group.files
            if file.contradicting
        )
        for group in groups
        if any(file.contradicting for file in group.files)
    ]
    if against:
        found.append(
            "some dates read only in the other order than the one of their row: "
            f"{'; '.join(against)}. The dates such as 03/04/2026 of these rows may be read "
            "wrong and count as another date: check the orders given."
        )
    return found


def mixed_dates_warning(
    results: Sequence[CompareResult], labels: Sequence[str] | None = None
) -> str | None:
    """What to know when a column has dates in both orders, else ``None``. With
    ``--date-order-by``, see ``date_order_by_warnings``."""
    if results[0].date_order_by is not None:
        return None
    if labels is None:
        labels = default_labels([result.compared.name for result in results])
    mixed = mixed_dates(results, labels)
    if not mixed:
        return None
    columns = "; ".join(
        f"column {entry.column!r}: "
        + ", ".join(
            f"{file.day_first:,} day first and {file.month_first:,} month first "
            f"in {file.label}"
            for file in entry.files
        )
        for entry in mixed[:MAX_MIXED_COLUMNS]
    )
    if len(mixed) > MAX_MIXED_COLUMNS:
        columns += f"; and {len(mixed) - MAX_MIXED_COLUMNS:,} more"
    order = results[0].date_order
    searched = results[0].date_order_search is not None
    advice = (
        "--date-order dmy or mdy would read some of the dates such as 03/04/2026 wrong: "
        "leave it out"
        + (
            "."
            if searched
            else ", or search for the column that gives the order with --date-order auto."
        )
        if order is None
        else f"--date-order {order} reads every date such as 03/04/2026 in one order: some "
        "may be read wrong and count as another date. Leave the option out to keep them "
        "apart, as ambiguous."
    )
    return f"dates are written in both orders ({columns}). {advice}"


def _repairs(results: Sequence[CompareResult], numbers: Sequence[str]) -> list[str]:
    """What became of the starting file: rows and values apart, one column by file."""
    repairs = [result.repair for result in results]
    found = [repair for repair in repairs if repair is not None]
    if not found:
        return []
    width = len(found[0].columns)
    counts = [_statuses(result) for result in results]
    before = [sum(c[status] for status in START_STATUSES) for c in counts]
    correct = [
        repair.rows_in_all * width - different
        for repair, different in zip(found, before, strict=True)
    ]

    def shares(parts: Sequence[int], wholes: Sequence[int]) -> str:
        return _cells(
            "    Share",
            [
                f"{part / whole:.2%}" if whole else "-"
                for part, whole in zip(parts, wholes, strict=True)
            ],
        )

    def line(name: str, values: Sequence[int]) -> str:
        return _cells(name, [f"{value:,}" for value in values])

    duplicates = [
        0 if r.start.compared_keys is None else r.start.compared_keys.extra_rows
        for r in found
    ]
    removed = [
        extra - r.duplicates_kept for extra, r in zip(duplicates, found, strict=True)
    ]
    lines = ["", f"Since the starting file {found[0].start.compared.name}"]
    if len(results) > 1:
        lines.append(_cells("", numbers))
    lines += [
        "Rows",
        line("In the three files", [r.rows_in_all for r in found]),
        line(
            "Lost since the start",
            [r.start.matched_rows - r.rows_in_all for r in found],
        ),
        line("Missing at the start", [r.start.deleted_rows for r in found]),
        line("  Restored", [r.restored_rows for r in found]),
        line("Added at the start", [r.start.added_rows for r in found]),
        line("  Removed", [r.start.added_rows - r.added_kept for r in found]),
        line("Duplicates at the start", duplicates),
        line("  Duplicates removed", removed),
        *([shares(removed, duplicates)] if any(duplicates) else []),
        "Values of the rows in the three files",
        line("Different at the start", before),
    ]
    for status in start_statuses(bool(results[0].tolerances)):
        values = [c[status] for c in counts]
        lines += [line(f"  {STATUS_LABELS[status][0]}", values), shares(values, before)]
    lines.append(line("Correct at the start", correct))
    for status in SINCE_STATUSES:
        values = [c[status] for c in counts]
        lines += [
            line(f"  {STATUS_LABELS[status][0]}", values),
            shares(values, correct),
        ]
    return [*lines, line("Emptied since the start", [_emptied(r) for r in found])]


def _key_changes(result: CompareResult) -> list[str]:
    changes = result.key_changes
    if changes is None:
        return []
    lines = []
    if changes.pairs:
        lines = [
            _line(
                "Same row, other key",
                changes.pairs,
                _percent(changes.pairs, result.deleted_rows).replace(
                    ")", " deleted rows)"
                ),
            ),
            _line("  Same content", changes.same_content),
            _line("  Same key rewritten", changes.rewritten_key),
            _line("  Both", changes.both),
        ]
    if changes.undecided_deleted or changes.undecided_added:
        lines += [
            _line("Undecided deleted rows", changes.undecided_deleted),
            _line("Undecided added rows", changes.undecided_added),
        ]
    if not lines:
        return []
    return ["", "Probable key changes, counted above as deleted and added", *lines]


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
        *_start_line(result),
        f"Compared     {result.compared.name}",
        f"Columns      {len(result.columns):,} (same structure)",
        f"Matching     by {matching}",
        *_scope_lines(result),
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
        *(
            [_line("    Within the tolerance", result.tolerated_rows)]
            if result.tolerances
            else []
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
    lines += _key_changes(result)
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
    if result.tolerances:
        lines.append(
            _line(
                "Within the tolerance",
                result.tolerated_values,
                _percent(result.tolerated_values, result.compared_values),
            )
        )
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
    if result.tolerated_values:
        lines += ["", "Values within the tolerance by column"]
        lines += [
            _line(
                entry.column,
                entry.tolerated,
                f"  (largest gap {decimal_text(entry.largest_tolerated_gap)})",
            )
            for entry in result.column_differences
            if entry.largest_tolerated_gap is not None
        ]
    lines += _search_proofs(results[0])
    lines += _date_orders(results, labels)
    lines += _repairs(results, [])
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
        *_start_line(first),
        *(
            f"{'Compared' if at == 1 else '':<13}[{at}] {label}"
            for at, label in enumerate(labels, start=1)
        ),
        f"Columns      {len(first.columns):,} (same structure)",
        f"Matching     by key column {first.key!r}",
        *_scope_lines(first),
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
            *(
                [("    Within the tolerance", [r.tolerated_rows for r in part])]
                if first.tolerances
                else []
            ),
            ("  Modified", [r.modified_rows for r in part]),
            ("Added rows", [r.added_rows for r in part]),
        ]
        repeated = [
            0 if r.compared_keys is None else r.compared_keys.repeated_rows
            for r in part
        ]
        if any(repeated):
            rows.append(("Rows left out, repeated key", repeated))
        changes = [r.key_changes for r in part if r.key_changes is not None]
        if any(entry.pairs for entry in changes):
            rows.append(("Probable key changes", [entry.pairs for entry in changes]))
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
        if first.tolerances:
            lines.append(
                _cells(
                    "Within the tolerance", [f"{r.tolerated_values:,}" for r in part]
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
        tolerated = [
            same
            for same in zip(*(r.column_differences for r in part), strict=True)
            if any(entry.tolerated for entry in same)
        ]
        if tolerated:
            lines += ["", "Values within the tolerance by column"]
            lines += [
                _cells(same[0].column, [f"{entry.tolerated:,}" for entry in same])
                for same in tolerated
            ]
        lines += _repairs(part, numbers)
    lines += _search_proofs(results[0])
    lines += _date_orders(results, labels)
    return "\n".join(lines) + "\n"
