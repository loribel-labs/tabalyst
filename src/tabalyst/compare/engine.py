# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Comparison of CSV files with a reference of the same structure: the method chosen,
then run."""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from dataclasses import replace
from pathlib import Path

from tabalyst.batch import is_same_file
from tabalyst.compare.budget import (
    DEFAULT_MEMORY_BUDGET_MB,
    MIB,
    MethodChoice,
    MethodPlan,
    plan_method,
)
from tabalyst.compare.dateorders import DateOrderSearch, search_date_order
from tabalyst.compare.keystream import (
    KeySearchProgress,
    Progress,
    compare_by_key_as_stream,
)
from tabalyst.compare.memory import compare_in_memory
from tabalyst.compare.natures import DATE_ORDERS, DateOrder
from tabalyst.compare.result import (
    DEFAULT_MAX_EXAMPLES,
    MIN_SIMILARITY,
    CompareResult,
    SourceFile,
    StructureMismatchError,
    check_structure,
)
from tabalyst.compare.rules import (
    AUTO,
    AutoDateOrder,
    DateOrderBy,
    Rules,
    Tolerances,
    order_column,
)
from tabalyst.compare.stream import compare_as_stream
from tabalyst.compare.tempdb import TemporaryStorageError
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError, TabalystError

__all__ = [
    "DEFAULT_MAX_EXAMPLES",
    "DEFAULT_MEMORY_BUDGET_MB",
    "MAX_COMPARED_FILES",
    "MIN_SIMILARITY",
    "CompareResult",
    "ConfirmationRequired",
    "SourceFile",
    "StructureMismatchError",
    "TemporaryStorageError",
    "compare_csv",
    "compare_files",
    "plan_method",
]


MAX_COMPARED_FILES = 20
"""Most files compared with one reference at once: each one adds its examples to the
document and its columns to the pages."""


class ConfirmationRequired(TabalystError):
    """``memory`` was asked for beyond the memory budget and not confirmed.

    Nothing was read. ``plan`` holds the estimate and the budget.
    """

    def __init__(self, plan: MethodPlan) -> None:
        super().__init__(
            "Reading the files in memory needs about "
            f"{plan.memory_estimate_bytes / MIB:,.0f} MiB, beyond the memory budget of "
            f"{plan.memory_budget_bytes / MIB:,.0f} MiB. Nothing was started."
        )
        self.plan = plan


def compare_csv(
    reference: Path,
    compared: Path,
    *,
    config: CsvConfig | None = None,
    key: str | None = None,
    start: Path | None = None,
    date_order: DateOrder | AutoDateOrder | None = None,
    date_order_by: DateOrderBy | None = None,
    ignore: Collection[str] = (),
    tolerances: Tolerances | None = None,
    max_examples: int = DEFAULT_MAX_EXAMPLES,
    method: MethodChoice = "auto",
    memory_budget_mb: int = DEFAULT_MEMORY_BUDGET_MB,
    window: int | None = None,
    confirmed: bool = False,
    temp_dir: Path | None = None,
    on_progress: Callable[[int], None] | None = None,
    on_key_search: Callable[[int], None] | None = None,
    on_order_search: Callable[[int], None] | None = None,
) -> CompareResult:
    """Compare ``compared`` against ``reference`` and count the differences.

    ``on_progress`` receives the compared rows read so far, under ``stream`` only, and
    ``on_key_search`` the percentage done of the search for changed keys. The rest is as
    in ``compare_files``.
    """
    return compare_files(
        reference,
        [compared],
        config=config,
        key=key,
        start=start,
        date_order=date_order,
        date_order_by=date_order_by,
        ignore=ignore,
        tolerances=tolerances,
        max_examples=max_examples,
        method=method,
        memory_budget_mb=memory_budget_mb,
        window=window,
        confirmed=confirmed,
        temp_dir=temp_dir,
        on_progress=None if on_progress is None else lambda _, rows: on_progress(rows),
        on_key_search=None
        if on_key_search is None
        else lambda _, percent: on_key_search(percent),
        on_order_search=on_order_search,
    )[0]


def compare_files(
    reference: Path,
    compared: Sequence[Path],
    *,
    config: CsvConfig | None = None,
    key: str | None = None,
    start: Path | None = None,
    date_order: DateOrder | AutoDateOrder | None = None,
    date_order_by: DateOrderBy | None = None,
    ignore: Collection[str] = (),
    tolerances: Tolerances | None = None,
    max_examples: int = DEFAULT_MAX_EXAMPLES,
    method: MethodChoice = "auto",
    memory_budget_mb: int = DEFAULT_MEMORY_BUDGET_MB,
    window: int | None = None,
    confirmed: bool = False,
    temp_dir: Path | None = None,
    on_progress: Progress | None = None,
    on_key_search: KeySearchProgress | None = None,
    on_order_search: Callable[[int], None] | None = None,
) -> list[CompareResult]:
    """Compare each file with ``reference``, independently, and count the differences:
    one result for each file, in the order given. The reference is read once.

    Several files need a ``key``: a match by order is not safe enough to set results
    side by side. The headers of all the files are checked before the comparison starts.

    Rows are matched by the values of the ``key`` column when it is given, otherwise
    by their order. ``auto`` reads the files whole (``memory``), one compared file at a
    time, when they fit in the memory budget, else as a stream (``stream``). By order, ``stream`` holds
    ``window`` reference rows ahead, sized from the budget by default; by key, it
    indexes the reference rows by key, in memory within the budget and in a temporary
    database under ``temp_dir`` beyond it, deleted on return. The count of the repeated
    changes does the same, whatever the method. Of the rows of a file that share a key,
    only the first is compared; ``reference_keys`` and ``compared_keys`` count the
    others. ``on_progress`` receives the position of the compared file, from 0, and its
    rows read so far, under ``stream`` only; the position is -1 for ``start``.
    ``on_key_search`` receives the same position and the percentage done of the search for
    the keys that were probably changed, whatever the method: it follows the reading of
    each file when rows are matched by key, and is not called when it is short.

    ``start`` is the file the compared ones come from, before they were repaired. It needs
    a ``key`` too. Each result then has a ``repair``: what became of the differences the
    starting file has with the reference, and the new ones.

    ``date_order`` settles the dates that read in two ways (``03/04/2026``), in every file;
    without it, a difference that depends on it is of the nature ``ambiguous_date``. With
    ``date_order_by``, the value that the reference row has in its column gives the order of
    the dates of the matched rows, in every file, and ``date_order`` is only for the rows
    whose value is not listed. ``date_order_groups`` counts the dates of each value.

    ``date_order`` ``auto`` reads the reference and ``start`` once more, before the rest,
    to find these orders (``search_date_order``): one for every row, or one for each value
    of a column, the one of ``date_order_by`` when it is given, without orders. Every result
    then has a ``date_order_search``, and the dates stay ambiguous when nothing is proven.
    ``on_order_search`` receives the rows read for it, both files together.

    The values of the ``ignore`` columns are not compared, in any file, nor used to match
    the rows by order. Two numbers whose gap is within the one of ``tolerances`` for their
    column are not a difference; they are counted apart. Rows are matched by order on
    their texts, whatever the tolerances.

    Raises ``ConfirmationRequired`` when ``memory`` is asked for beyond the budget
    without ``confirmed``, ``StructureMismatchError`` when the headers differ,
    ``InputError`` for an invalid option or a missing column, and
    ``TemporaryStorageError`` when the temporary storage fails; the CSV reading errors
    are ``CsvRecordError``.
    """
    if not compared:
        raise InputError("At least one file to compare is required.")
    if len(compared) > MAX_COMPARED_FILES:
        raise InputError(
            f"At most {MAX_COMPARED_FILES} files can be compared at once: "
            f"{len(compared)} were given."
        )
    if len(compared) > 1 and key is None:
        raise InputError(
            "Comparing several files needs a key column to match their rows (--key)."
        )
    if start is not None and key is None:
        raise InputError(
            "A starting file needs a key column to match its rows (--key)."
        )
    _check_distinct(reference, compared, start)
    if max_examples < 0:
        raise InputError("The number of examples cannot be negative.")
    if window is not None and window < 1:
        raise InputError("The window must hold at least 1 row.")
    if window is not None and method == "memory":
        raise InputError("The window applies to the stream method only.")
    if window is not None and key is not None:
        raise InputError("The window applies to matching by order only.")
    if date_order not in (None, AUTO, *DATE_ORDERS):
        raise InputError(f"Unknown date order {date_order!r}: use dmy, mdy or auto.")
    if date_order == AUTO and date_order_by is not None and date_order_by.orders:
        raise InputError("The date order auto takes a column without orders.")
    config = config or CsvConfig()
    plan = plan_method(
        reference,
        compared,
        start=start,
        method=method,
        memory_budget_mb=memory_budget_mb,
    )
    if plan.requires_confirmation and not confirmed:
        raise ConfirmationRequired(plan)
    header = _check_headers(reference, compared, config, start)
    search: DateOrderSearch | None = None
    if date_order == AUTO:
        # A wrong option stops the command before the files are read for the search.
        Rules(header, key=key, ignored=ignore, tolerances=tolerances)
        if key is not None and key not in header:
            raise InputError(f"Key column {key!r} is not in the header.")
        asked = None if date_order_by is None else date_order_by.column
        if asked is not None:
            order_column(header, asked)
        search = search_date_order(
            reference,
            start,
            columns=header,
            config=config,
            asked=asked,
            key=key,
            ignored=ignore,
            on_rows=on_order_search,
        )
        date_order, date_order_by = search.date_order, search.by
    rules = Rules(
        header,
        key=key,
        ignored=ignore,
        tolerances=tolerances,
        date_order=date_order,
        date_order_by=date_order_by,
    )
    results: list[CompareResult]
    if plan.method == "memory":
        results = compare_in_memory(
            reference,
            compared,
            config=config,
            key=key,
            max_examples=max_examples,
            plan=plan,
            start=start,
            rules=rules,
            temp_dir=temp_dir,
            on_key_search=on_key_search,
        )
    elif key is not None:
        results = compare_by_key_as_stream(
            reference,
            compared,
            config=config,
            key=key,
            max_examples=max_examples,
            plan=plan,
            start=start,
            rules=rules,
            temp_dir=temp_dir,
            on_progress=on_progress,
            on_key_search=on_key_search,
        )
    else:
        results = [
            compare_as_stream(
                reference,
                compared[0],
                config=config,
                max_examples=max_examples,
                plan=plan,
                window=window,
                rules=rules,
                temp_dir=temp_dir,
                on_progress=None
                if on_progress is None
                else lambda rows: on_progress(0, rows),
            )
        ]
    if search is None:
        return results
    return [replace(result, date_order_search=search) for result in results]


def _check_distinct(
    reference: Path, compared: Sequence[Path], start: Path | None
) -> None:
    """Refuse a file given twice among several, which a pattern of the shell easily
    does with the reference or the starting file."""
    if start is not None:
        if is_same_file(reference, start):
            raise InputError(f"{start} is both the reference and the starting file.")
        if any(is_same_file(start, path) for path in compared):
            raise InputError(
                f"{start} is both the starting file and a file to compare."
            )
    if len(compared) == 1:
        return
    for position, path in enumerate(compared):
        if is_same_file(reference, path):
            raise InputError(
                f"{path} is both the reference and a file to compare with it."
            )
        if any(is_same_file(path, other) for other in compared[:position]):
            raise InputError(f"{path} is given twice among the files to compare.")


def _check_headers(
    reference: Path,
    compared: Sequence[Path],
    config: CsvConfig,
    start: Path | None = None,
) -> tuple[str, ...]:
    """The header, the same in every file: a file of another structure is refused before
    any long reading."""
    with open_records(reference, config) as records:
        header = records.header
    for path in compared if start is None else (start, *compared):
        with open_records(path, config) as records:
            try:
                check_structure(header, records.header)
            except StructureMismatchError as exc:
                if len(compared) == 1 and start is None:
                    raise
                raise StructureMismatchError(f"{path}: {exc}") from exc
    return tuple(header)
