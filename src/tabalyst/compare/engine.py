# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Comparison of two CSV files of the same structure: the method chosen, then run."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tabalyst.compare.budget import (
    DEFAULT_MEMORY_BUDGET_MB,
    MIB,
    MethodChoice,
    MethodPlan,
    plan_method,
)
from tabalyst.compare.keystream import compare_by_key_as_stream
from tabalyst.compare.memory import compare_in_memory
from tabalyst.compare.result import (
    DEFAULT_MAX_EXAMPLES,
    MIN_SIMILARITY,
    CompareResult,
    SourceFile,
    StructureMismatchError,
)
from tabalyst.compare.stream import compare_as_stream
from tabalyst.compare.tempdb import TemporaryStorageError
from tabalyst.config import CsvConfig
from tabalyst.errors import InputError, TabalystError

__all__ = [
    "DEFAULT_MAX_EXAMPLES",
    "DEFAULT_MEMORY_BUDGET_MB",
    "MIN_SIMILARITY",
    "CompareResult",
    "ConfirmationRequired",
    "SourceFile",
    "StructureMismatchError",
    "TemporaryStorageError",
    "compare_csv",
    "plan_method",
]


class ConfirmationRequired(TabalystError):
    """``memory`` was asked for beyond the memory budget and not confirmed.

    Nothing was read. ``plan`` holds the estimate and the budget.
    """

    def __init__(self, plan: MethodPlan) -> None:
        super().__init__(
            "Reading both files in memory needs about "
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
    max_examples: int = DEFAULT_MAX_EXAMPLES,
    method: MethodChoice = "auto",
    memory_budget_mb: int = DEFAULT_MEMORY_BUDGET_MB,
    window: int | None = None,
    confirmed: bool = False,
    temp_dir: Path | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> CompareResult:
    """Compare ``compared`` against ``reference`` and count the differences.

    Rows are matched by the values of the ``key`` column when it is given, otherwise
    by their order. ``auto`` reads both files whole (``memory``) when they fit in the
    memory budget, else as a stream (``stream``). By order, ``stream`` holds
    ``window`` reference rows ahead, sized from the budget by default; by key, it
    indexes the reference rows by key, in memory within the budget and in a temporary
    database under ``temp_dir`` beyond it, deleted on return. The count of the repeated
    changes does the same, whatever the method. Of the rows of a file that share a key,
    only the first is compared; ``reference_keys`` and ``compared_keys`` count the
    others. ``on_progress`` receives the compared rows read so far, under ``stream``
    only.

    Raises ``ConfirmationRequired`` when ``memory`` is asked for beyond the budget
    without ``confirmed``, ``StructureMismatchError`` when the headers differ,
    ``InputError`` for an invalid option or a missing key column, and
    ``TemporaryStorageError`` when the temporary storage fails; the CSV reading errors
    are ``CsvRecordError``.
    """
    if max_examples < 0:
        raise InputError("The number of examples cannot be negative.")
    if window is not None and window < 1:
        raise InputError("The window must hold at least 1 row.")
    if window is not None and method == "memory":
        raise InputError("The window applies to the stream method only.")
    if window is not None and key is not None:
        raise InputError("The window applies to matching by order only.")
    config = config or CsvConfig()
    plan = plan_method(
        reference, compared, method=method, memory_budget_mb=memory_budget_mb
    )
    if plan.requires_confirmation and not confirmed:
        raise ConfirmationRequired(plan)
    if plan.method == "memory":
        return compare_in_memory(
            reference,
            compared,
            config=config,
            key=key,
            max_examples=max_examples,
            plan=plan,
            temp_dir=temp_dir,
        )
    if key is not None:
        return compare_by_key_as_stream(
            reference,
            compared,
            config=config,
            key=key,
            max_examples=max_examples,
            plan=plan,
            temp_dir=temp_dir,
            on_progress=on_progress,
        )
    return compare_as_stream(
        reference,
        compared,
        config=config,
        max_examples=max_examples,
        plan=plan,
        window=window,
        temp_dir=temp_dir,
        on_progress=on_progress,
    )
