# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""CLI adapter for Tabalyst Insights."""

import sys
from pathlib import Path
from typing import Annotated

import typer

from tabalyst.cli.confirm import (
    EXIT_CONFIRMATION_REQUIRED,
    Decision,
    confirm_second_pass,
)
from tabalyst.cli.report import print_batch_result
from tabalyst.cli.terminal import (
    COLLECTION_HELP,
    ProgressPrinter,
    batch_exit_code,
    collection_paths,
    error_exit_code,
    error_text,
)
from tabalyst.deep_store import ConfirmationRequired
from tabalyst.errors import TabalystError
from tabalyst.insights_service import generate_insights
from tabalyst.scanner.planner import Confirmation


def insights_command(
    inputs: Annotated[
        list[str],
        typer.Argument(
            metavar="INPUT...",
            help=(
                "One or more CSV, JSON, JSONL or Excel (.xlsx, .xlsm) files, or "
                "scan documents with --scan, or non-recursive glob patterns."
            ),
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Explicit HTML filename of the main page, for a single input.",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-d",
            help=(
                "Directory for the pages, named after their source files; "
                "required by --all-collections with several inputs."
            ),
        ),
    ] = None,
    delimiter: Annotated[
        str | None,
        typer.Option("--delimiter", help="Override the one-character CSV delimiter."),
    ] = None,
    encoding: Annotated[
        str | None,
        typer.Option("--encoding", help="Override the CSV text encoding."),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="JSON configuration file."),
    ] = None,
    collection: Annotated[
        list[str] | None,
        typer.Option("--collection", help=COLLECTION_HELP),
    ] = None,
    all_collections: Annotated[
        bool,
        typer.Option(
            "--all-collections",
            help=(
                "Write the insights of every visible collection of a JSON file or "
                "Excel workbook, as <name>.<collection>.insights.html; needs -d "
                "with several inputs."
            ),
        ),
    ] = False,
    from_scan: Annotated[
        bool,
        typer.Option(
            "--scan",
            help=(
                "Start from scan documents written by tabalyst scan; the second "
                "pass still reads each source again."
            ),
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Replace all existing insights files."),
    ] = False,
    quiet: Annotated[
        bool,
        typer.Option("--quiet", "-q", help="Suppress success messages."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detected input details."),
    ] = False,
    no_progress: Annotated[
        bool,
        typer.Option(
            "--no-progress",
            help="Disable interactive file and phase progress.",
        ),
    ] = False,
    workers: Annotated[
        int | None,
        typer.Option(
            "--workers",
            min=1,
            help=(
                "Processes that analyze values: 1 for one process. By default, "
                "files of 16 MiB or more use one per spare processor."
            ),
        ),
    ] = None,
    dedup_report: Annotated[
        Path | None,
        typer.Option(
            "--dedup-report",
            help=(
                "A Dedup report (.dedup.json), or the folder holding the one of each "
                "source, that proves the copies of rows behind the uniqueness of "
                "identifier columns. CSV sources only. Without it, the report beside "
                "each source is tried."
            ),
        ),
    ] = None,
    language: Annotated[
        str | None,
        typer.Option(
            "--language",
            help="Language of the pages: en (default) or fr. The JSON does not change.",
            # Shown with the documentation of the languages (docs/dev/report/i18n.md 2).
            hidden=True,
        ),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help=(
                "Start a costly second pass without asking. Outside a terminal, a "
                "costly second pass needs it (exit code 3)."
            ),
        ),
    ] = False,
) -> None:
    """Write a page of every column of a dataset with Tabalyst Insights.

    Always runs the second pass, as tabalyst report --deep, and asks first when it
    is costly.
    """
    if quiet and verbose:
        raise typer.BadParameter("--quiet and --verbose cannot be used together.")

    progress = ProgressPrinter(
        enabled=not quiet and not no_progress and sys.stderr.isatty()
    )
    decisions: list[Decision] = []

    def confirm(confirmation: Confirmation) -> bool:
        decisions.append(confirm_second_pass(confirmation, assume_yes=yes))
        return decisions[-1] is Decision.PROCEED

    try:
        batch = generate_insights(
            inputs,
            output=output,
            output_dir=output_dir,
            separator=delimiter,
            encoding=encoding,
            collections=collection_paths(collection),
            config_path=config,
            force=force,
            on_progress=progress,
            from_scan=from_scan,
            workers=workers,
            all_collections=all_collections,
            confirm=confirm,
            dedup_report=dedup_report,
            language=language,
        )
    except ConfirmationRequired as exc:
        if decisions and decisions[-1] is Decision.DECLINED:
            typer.echo("Nothing was started.", err=True)
        raise typer.Exit(EXIT_CONFIRMATION_REQUIRED) from exc
    except TabalystError as exc:
        typer.echo(f"Error: {error_text(exc, 'insights')}", err=True)
        raise typer.Exit(error_exit_code(exc)) from exc

    print_batch_result(
        batch, quiet=quiet, verbose=verbose, label="Insights", command="insights"
    )
    if batch.failures:
        raise typer.Exit(
            batch_exit_code(failure.error for failure in batch.failures)
        )
