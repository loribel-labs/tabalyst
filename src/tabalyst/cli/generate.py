# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""CLI adapter for Tabalyst Generate."""

import os
import sys
from pathlib import Path
from typing import Annotated

import typer

from tabalyst.cli.terminal import error_exit_code
from tabalyst.errors import ConfigurationError, TabalystError
from tabalyst.generate_service import (
    GenerateProgress,
    GenerateResult,
    build_generate_plan,
    generate_datasets,
    list_available_anomaly_profiles,
)

PHASE_NAMES = {"rows": "generating rows", "errors": "injecting errors", "publish": "writing files"}
# Below this, a phase is noise in the report.
MIN_REPORTED_SECONDS = 0.05


def format_duration(seconds: float) -> str:
    """A duration for people: tenths of a second under a minute, then minutes and seconds."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(round(seconds), 60)
    if minutes < 60:
        return f"{minutes}m {rest:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m"


class GenerateProgressPrinter:
    """One rewritten standard error line per stage, with the time left once it is known."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled
        self._stage: str | None = None
        self._stage_start = 0.0
        self._width = 0

    def __call__(self, event: GenerateProgress) -> None:
        if not self.enabled or not event.total:
            return
        if event.stage != self._stage:
            self._stage = event.stage
            self._stage_start = event.elapsed_seconds
        spent = event.elapsed_seconds - self._stage_start
        message = f"{event.stage} {event.done:,}/{event.total:,} ({100 * event.done // event.total}%)"
        if event.done >= event.total:
            message += f" - {format_duration(spent)}"
        elif event.done and spent >= 1:
            message += (f" - {format_duration(spent)}, "
                        f"about {format_duration(spent * (event.total - event.done) / event.done)} left")
        finished = event.done >= event.total
        typer.echo(f"\r{message.ljust(self._width)}", nl=finished, err=True)
        self._width = 0 if finished else max(self._width, len(message))


def timing_report(result: GenerateResult) -> str:
    """The closing line: rows, total time, rate and where the time went."""
    rows = sum(result.row_counts.values()) if len(result.row_counts) == 1 else None
    text = f"Done in {format_duration(result.seconds)}"
    if rows is not None:
        text = f"{rows:,} rows in {format_duration(result.seconds)}"
        if result.seconds > 0:
            processes = f", {result.workers} processes" if result.workers > 1 else ""
            text += f" ({rows / result.seconds:,.0f} rows/s{processes})"
    changed = sum(result.anomaly_counts.values())
    if changed:
        profiles = {key.split("/", 1)[1] for key in result.anomaly_counts if "/" in key}
        text += f", {changed:,} cells changed"
        if len(profiles) > 1:
            text += f" in {len(profiles)} profiles"
    parts = [f"{PHASE_NAMES[name]} {format_duration(value)}"
             for name, value in result.timings.items()
             if name in PHASE_NAMES and value >= MIN_REPORTED_SECONDS]
    return f"{text}: {', '.join(parts)}" if len(parts) > 1 else text


def created_lines(result: GenerateResult) -> list[str]:
    """What a run wrote: each main file, then each folder of other files with its count.

    The stale metadata files a forced run deleted follow, so nothing changes in the
    destination without a line saying so.
    """
    lines = [f"Created: {path}" for path in result.main_paths]
    for folder, paths in result.folders.items():
        count = f"{len(paths)} file" + ("s" if len(paths) > 1 else "")
        lines.append(f"Other files: {folder}{os.sep} ({count})")
    lines.extend(f"Removed: {path}" for path in result.removed)
    return lines


def generate_command(
    definition: Annotated[
        Path | None,
        typer.Argument(help="Generate definition or package directory."),
    ] = None,
    example: Annotated[
        str | None,
        typer.Option("--example", help="Packaged example: crm, ecommerce, insurance, or computer."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="The main CSV file (with --anomaly-profile: the CSV with errors); the other files go to the folder FILE/ beside it."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", "-d", help="Directory of the main CSV files; the other files of each go to a folder named after it."),
    ] = None,
    rows: Annotated[
        int | None,
        typer.Option("--rows", help="Number of generated rows."),
    ] = None,
    seed: Annotated[
        int | None,
        typer.Option("--seed", help="Root random seed."),
    ] = None,
    as_of_date: Annotated[
        str | None,
        typer.Option("--as-of-date", help="Reference date (YYYY-MM-DD)."),
    ] = None,
    year: Annotated[
        int | None,
        typer.Option("--year", help="Generation period: the whole calendar year. Excludes --start-date and --end-date. Refused by Computer."),
    ] = None,
    start_date: Annotated[
        str | None,
        typer.Option("--start-date", help="First day of the generation period, included (YYYY-MM-DD). Needs --end-date. Refused by Computer."),
    ] = None,
    end_date: Annotated[
        str | None,
        typer.Option("--end-date", help="Last day of the generation period, included (YYYY-MM-DD). Needs --start-date. Refused by Computer."),
    ] = None,
    anomaly_profile: Annotated[
        str | None,
        typer.Option("--anomaly-profile", help="Inject errors. Computer: dirty_realistic, dirty_stress, unit_variants, unit_variants_extended, rule_breaks; every example has rule_breaks; several, comma separated, with -d. Available profiles can be viewed with --list-profiles."),
    ] = None,
    list_profiles: Annotated[
        bool,
        typer.Option("--list-profiles", help="List available anomaly profiles for the package or packaged examples."),
    ] = False,
    request: Annotated[
        Path | None,
        typer.Option("--request", help="JSON generation request."),
    ] = None,
    generation_profile: Annotated[
        str | None,
        typer.Option("--generation-profile", help="Catalog selection profile."),
    ] = None,
    output_profile: Annotated[
        str | None,
        typer.Option("--output-profile", help="Output column profile."),
    ] = None,
    market: Annotated[
        str | None,
        typer.Option("--market", help="Offer market: ca or us."),
    ] = None,
    locales: Annotated[
        str | None,
        typer.Option("--locales", help="Locales: en, fr or en,fr (Insurance defaults to en; Computer defaults to en with -o, en,fr with -d)."),
    ] = None,
    unit_style: Annotated[
        str | None,
        typer.Option("--unit-style", help="Computer values: numeric or localized units."),
    ] = None,
    unit_columns: Annotated[
        str | None,
        typer.Option("--unit-columns", help="Comma-separated Computer measurement columns to format with units."),
    ] = None,
    validate_only: Annotated[
        bool,
        typer.Option("--validate-only", help="Validate a package without writing."),
    ] = False,
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Replace existing artifacts."),
    ] = False,
    metadata: Annotated[
        bool,
        typer.Option("--metadata", help="Write the generation metadata, even for a plain CSV. By default it is written only when the dataset has a folder of other files anyway."),
    ] = False,
    no_metadata: Annotated[
        bool,
        typer.Option("--no-metadata", help="Do not write the optional generation metadata."),
    ] = False,
    relational: Annotated[
        bool,
        typer.Option("--relational", help="Insurance: generate 4 relational tables (customers/clients, contracts/contrats, claims/reclamations, payments/paiements) with ground truth."),
    ] = False,
    row_order: Annotated[
        str,
        typer.Option("--row-order", help="Sampling row ordering for Insurance: default, branch, chronological, agency, shuffled."),
    ] = "default",
    english: Annotated[
        bool,
        typer.Option("--english", help="Insurance: generate English column names and localized categorical values."),
    ] = False,
    no_progress: Annotated[
        bool,
        typer.Option("--no-progress", help="Hide the progress line. It is also hidden outside a terminal."),
    ] = False,
    workers: Annotated[
        int | None,
        typer.Option(
            "--workers", min=1,
            help=("Computer: processes that generate the rows, 1 for one process. By default, "
                  "5,000 rows or more use one per spare processor, at most 6."),
        ),
    ] = None,
) -> None:
    """Validate and generate datasets from a definition or package."""
    try:
        if metadata and no_metadata:
            raise ConfigurationError("--metadata and --no-metadata cannot be combined.")
        if list_profiles:
            if output is not None or output_dir is not None:
                raise ConfigurationError("--list-profiles does not take a destination.")
            profiles_by_pkg = list_available_anomaly_profiles(definition, example=example)
            if len(profiles_by_pkg) == 1:
                pkg_id, prof_list = next(iter(profiles_by_pkg.items()))
                typer.echo(f"Available anomaly profiles for {pkg_id}:", err=True)
                for p in prof_list:
                    targets = p.get("targets")
                    targets_str = f"targets {', '.join(targets)}" if isinstance(targets, list) and targets else ""
                    min_rows = p.get("min_rows")
                    min_str = f", min {min_rows:,} rows" if isinstance(min_rows, int) else ""
                    details = f" ({targets_str}{min_str})" if targets_str or min_str else ""
                    typer.echo(f"  {p['id']}{details}", err=True)
            else:
                typer.echo("Available anomaly profiles by example:\n", err=True)
                for pkg_id, prof_list in sorted(profiles_by_pkg.items()):
                    typer.echo(f"{pkg_id}:", err=True)
                    for p in prof_list:
                        targets = p.get("targets")
                        targets_str = f"targets {', '.join(targets)}" if isinstance(targets, list) and targets else ""
                        min_rows = p.get("min_rows")
                        min_str = f", min {min_rows:,} rows" if isinstance(min_rows, int) else ""
                        details = f" ({targets_str}{min_str})" if targets_str or min_str else ""
                        typer.echo(f"  {p['id']}{details}", err=True)
                    typer.echo("", err=True)
            return
        cli_locales = locales
        if (example == "insurance" or (definition is not None and "insurance" in str(definition))) and locales is None and not english:
            cli_locales = "en"
        plan = build_generate_plan(
            definition, example=example, output=output, output_dir=output_dir,
            rows=rows, seed=seed, as_of_date=as_of_date,
            year=year, start_date=start_date, end_date=end_date,
            anomaly_profile=anomaly_profile, force=force, request=request,
            generation_profile=generation_profile, output_profile=output_profile,
            market=market, locales=cli_locales, unit_style=unit_style,
            unit_columns=unit_columns,
            validate_only=validate_only, workers=workers,
            relational=relational,
            row_order=row_order,
            english=english,
            metadata=True if metadata else False if no_metadata else None,
        )
        if validate_only:
            typer.echo("Valid Generate package.", err=True)
            return
        result = generate_datasets(
            plan, on_progress=GenerateProgressPrinter(not no_progress and sys.stderr.isatty()),
        )
    except TabalystError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(error_exit_code(exc)) from exc
    for line in created_lines(result):
        typer.echo(line, err=True)
    typer.echo(timing_report(result), err=True)
