# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""CLI adapter for Compare: options, the JSON document and the web page beside the
compared file, the text summary in the terminal, exit codes."""

import json
import sys
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from tabalyst.batch import is_same_file, write_text_atomic
from tabalyst.cli.confirm import EXIT_CONFIRMATION_REQUIRED, is_interactive
from tabalyst.cli.terminal import error_exit_code
from tabalyst.compare import (
    build_document,
    compare_csv,
    compare_page_path,
    document_text,
    render_compare_page,
    render_text,
    repeated_keys_warning,
)
from tabalyst.compare.budget import DEFAULT_MEMORY_BUDGET_MB, MIB, MethodPlan
from tabalyst.compare.document import FORMAT
from tabalyst.compare.engine import DEFAULT_MAX_EXAMPLES, plan_method
from tabalyst.compare.page import GENERATOR_META
from tabalyst.config import CsvConfig
from tabalyst.errors import ConfigurationError, InputError, TabalystError

DOCUMENT_SUFFIX = ".compare.json"
# The generator meta sits in the first lines of a page; reading this much is enough.
PAGE_HEAD_BYTES = 2048


class CompareMethod(StrEnum):
    AUTO = "auto"
    MEMORY = "memory"
    STREAM = "stream"


def default_document_path(compared: Path) -> Path:
    """``<stem>.compare.json`` beside the compared file."""
    return compared.with_name(compared.stem + DOCUMENT_SUFFIX)


def _csv_config(delimiter: str | None, encoding: str | None) -> CsvConfig:
    values = {
        name: value
        for name, value in (("delimiter", delimiter), ("encoding", encoding))
        if value is not None
    }
    try:
        return CsvConfig(**values)
    except ValidationError as exc:
        message = "; ".join(str(error["msg"]) for error in exc.errors())
        raise ConfigurationError(message) from exc


def _is_compare_document(path: Path) -> bool:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return False
    return isinstance(document, dict) and document.get("format") == FORMAT


def _is_compare_page(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            head = handle.read(PAGE_HEAD_BYTES)
    except OSError:
        return False
    return f'<meta name="generator" content="{GENERATOR_META} ' in head


def _check_outputs(
    document: Path, page: Path | None, *, inputs: tuple[Path, Path], force: bool
) -> None:
    """Refuse to replace a compared file, always, and unless forced any other file
    that is not an earlier Compare output."""
    for path in (document, page):
        if path is not None and any(is_same_file(path, source) for source in inputs):
            raise InputError(
                f"{path} is one of the two compared files: Compare never replaces "
                "them, even with --force. Choose another path with --output."
            )
    if force:
        return
    checks = [(document, _is_compare_document, "a Compare document")]
    if page is not None:
        checks.append((page, _is_compare_page, "a Compare page"))
    for path, owned, what in checks:
        if path.exists() and not owned(path):
            raise InputError(
                f"{path} exists and is not {what}. Use --force to replace it."
            )


def _confirm(plan: MethodPlan, *, assume_yes: bool) -> bool:
    """Whether ``memory`` may go beyond the budget; stops the command when it may not.

    Nothing to confirm, or ``--yes``: it proceeds. In a terminal the estimate is shown
    and the user asked, no being the default. Outside a terminal nothing is asked.
    """
    if not plan.requires_confirmation or assume_yes:
        return True
    typer.echo(
        f"Reading both files in memory needs about "
        f"{plan.memory_estimate_bytes / MIB:,.0f} MiB, beyond the memory budget of "
        f"{plan.memory_budget_bytes / MIB:,.0f} MiB.",
        err=True,
    )
    if not is_interactive():
        typer.echo(
            "Nothing was started. Outside a terminal this needs --yes to run.",
            err=True,
        )
        raise typer.Exit(EXIT_CONFIRMATION_REQUIRED)
    if not typer.confirm("Start it?", default=False, err=True):
        typer.echo("Nothing was started.", err=True)
        raise typer.Exit(EXIT_CONFIRMATION_REQUIRED)
    return True


class _Progress:
    """The compared rows read, on one rewritten line of a terminal's standard error."""

    def __init__(self) -> None:
        self._shown = False

    def show(self, rows: int) -> None:
        if not sys.stderr.isatty():
            return
        typer.echo(f"\rCompared {rows:,} rows", err=True, nl=False)
        self._shown = True

    def done(self) -> None:
        if self._shown:
            typer.echo("", err=True)


def compare_command(
    reference: Annotated[
        Path, typer.Argument(help="The reference CSV file (the original).")
    ],
    compared: Annotated[
        Path, typer.Argument(help="The CSV file to compare with the reference.")
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help=(
                "JSON document path (default: <compared stem>.compare.json beside "
                "it); the web page goes beside it with the extension .html."
            ),
        ),
    ] = None,
    key: Annotated[
        str | None,
        typer.Option(
            "--key",
            "-k",
            help=(
                "Match rows by this column instead of their order; exact whatever the "
                "order. When a value is repeated in a file, only its first row is "
                "compared and the others are counted apart. Beyond the memory budget the reference is "
                "indexed in a temporary database."
            ),
        ),
    ] = None,
    max_examples: Annotated[
        int,
        typer.Option(
            "--max-examples",
            min=0,
            help="Rows kept as examples for each kind of difference.",
        ),
    ] = DEFAULT_MAX_EXAMPLES,
    method: Annotated[
        CompareMethod,
        typer.Option(
            "--method",
            help=(
                "memory reads both files whole and pairs rows most faithfully; stream "
                "reads them row by row in bounded memory. auto: memory within the "
                "memory budget, stream beyond it."
            ),
        ),
    ] = CompareMethod.AUTO,
    memory_budget_mb: Annotated[
        int,
        typer.Option(
            "--memory-budget-mb",
            min=1,
            help="Memory the comparison may use, in MiB; it chooses the method.",
        ),
    ] = DEFAULT_MEMORY_BUDGET_MB,
    window: Annotated[
        int | None,
        typer.Option(
            "--window",
            min=1,
            help=(
                "Reference rows the stream method keeps ahead when matching by order: "
                "the longest block of deleted rows it recognizes (default: sized "
                "from the memory budget)."
            ),
        ),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Start without asking when --method memory exceeds the budget.",
        ),
    ] = False,
    no_html: Annotated[
        bool,
        typer.Option("--no-html", help="Write the JSON document only, no web page."),
    ] = False,
    delimiter: Annotated[
        str | None,
        typer.Option("--delimiter", help="One-character CSV delimiter."),
    ] = None,
    encoding: Annotated[
        str | None,
        typer.Option("--encoding", help="CSV text encoding."),
    ] = None,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help=(
                "Replace existing files at the output paths, never one of the two "
                "compared files."
            ),
        ),
    ] = False,
) -> None:
    """Count the rows deleted and the values modified between two CSV files.

    Both files must have the same columns in the same order. Writes a JSON document
    and a web page beside the compared file and prints a summary.
    """
    document_path = output or default_document_path(compared)
    page_path = None if no_html else compare_page_path(document_path)
    written = [document_path] if page_path is None else [document_path, page_path]
    try:
        config = _csv_config(delimiter, encoding)
        _check_outputs(
            document_path, page_path, inputs=(reference, compared), force=force
        )
        plan = plan_method(
            reference,
            compared,
            method=method.value,
            memory_budget_mb=memory_budget_mb,
        )
        confirmed = _confirm(plan, assume_yes=yes)
        progress = _Progress()
        result = compare_csv(
            reference,
            compared,
            config=config,
            key=key,
            max_examples=max_examples,
            method=method.value,
            memory_budget_mb=memory_budget_mb,
            window=window,
            confirmed=confirmed,
            on_progress=progress.show,
        )
        progress.done()
        document = build_document(result)
        write_text_atomic(document_path, document_text(document))
        if page_path is not None:
            write_text_atomic(page_path, render_compare_page(document))
    except TabalystError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(error_exit_code(exc)) from exc
    except OSError as exc:
        typer.echo(f"Error: cannot write the report: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(render_text(result), nl=False)
    warning = repeated_keys_warning(result)
    if warning is not None:
        typer.echo(f"Warning: {warning}", err=True)
    for path in written:
        typer.echo(f"Written {path}", err=True)
