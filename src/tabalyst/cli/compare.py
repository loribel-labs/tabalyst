# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""CLI adapter for Compare: options, the JSON document and the web page beside the
compared file or the reference, the text summary in the terminal, exit codes."""

import json
import sys
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import typer
from pydantic import ValidationError

from tabalyst.batch import is_same_file, write_text_atomic
from tabalyst.cli.confirm import EXIT_CONFIRMATION_REQUIRED, is_interactive
from tabalyst.cli.terminal import ProgressPrinter, error_exit_code
from tabalyst.compare import (
    ambiguous_dates_note,
    build_document,
    columns_document_text,
    compare_columns,
    compare_files,
    compare_page_path,
    date_order_by_warnings,
    date_order_search_warning,
    default_labels,
    detail_links,
    details_directory,
    document_text,
    mixed_dates_warning,
    parse_date_orders,
    parse_tolerances,
    probable_key_changes_warning,
    render_columns_detail_pages,
    render_columns_page,
    render_columns_text,
    render_compare_page,
    render_detail_pages,
    render_text,
    repeated_keys_warning,
)
from tabalyst.compare.budget import DEFAULT_MEMORY_BUDGET_MB, MIB, MethodPlan
from tabalyst.compare.columns import scan_config
from tabalyst.compare.columns_document import FORMAT as COLUMNS_FORMAT
from tabalyst.compare.columns_page import possible_column_pages
from tabalyst.compare.details import is_detail_page, possible_pages, retire_pages
from tabalyst.compare.document import FORMAT
from tabalyst.compare.engine import DEFAULT_MAX_EXAMPLES, plan_method
from tabalyst.compare.keystream import START_POSITION
from tabalyst.compare.page import GENERATOR_META
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import ConfigurationError, InputError, TabalystError
from tabalyst.i18n import DEFAULT_LANGUAGE, check_language

DOCUMENT_SUFFIX = ".compare.json"
COLUMNS_SUFFIX = ".columns.json"
# The options of the comparison of rows, by parameter: --columns matches no row.
ROW_OPTIONS = {
    "key": "--key",
    "start": "--start",
    "date_order": "--date-order",
    "date_order_by": "--date-order-by",
    "ignore": "--ignore",
    "tolerance": "--tolerance",
    "max_examples": "--max-examples",
    "method": "--method",
    "memory_budget_mb": "--memory-budget-mb",
    "window": "--window",
    "yes": "--yes",
}
DETAILS_WITHOUT_HTML = "--details writes web pages: remove --no-html."
# The generator meta sits in the first lines of a page; reading this much is enough.
PAGE_HEAD_BYTES = 2048


class CompareMethod(StrEnum):
    AUTO = "auto"
    MEMORY = "memory"
    STREAM = "stream"


def default_document_path(reference: Path, compared: Sequence[Path]) -> Path:
    """``<stem>.compare.json`` beside the compared file, or beside the reference and
    named after it when several files are compared with it."""
    source = compared[0] if len(compared) == 1 else reference
    return source.with_name(source.stem + DOCUMENT_SUFFIX)


def _labels(
    asked: list[str] | None, compared: Sequence[Path], what: str = "compared file(s)"
) -> list[str]:
    """The label of each file; refuses labels that do not name them all apart."""
    if not asked:
        return default_labels([path.name for path in compared])
    labels = [label.strip() for label in asked]
    if len(labels) != len(compared):
        raise ConfigurationError(
            f"--label is given {len(labels)} times for {len(compared)} {what}: "
            "give it once for each file, in the same order."
        )
    if not all(labels):
        raise ConfigurationError("A --label cannot be empty.")
    if len(set(labels)) != len(labels):
        raise ConfigurationError("Each --label must be different.")
    return labels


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
    """Whether a file is a result of Compare, of its rows or of its columns."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return False
    return isinstance(document, dict) and document.get("format") in (
        FORMAT,
        COLUMNS_FORMAT,
    )


def _is_compare_page(path: Path) -> bool:
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            head = handle.read(PAGE_HEAD_BYTES)
    except OSError:
        return False
    return f'<meta name="generator" content="{GENERATOR_META} ' in head


def _check_outputs(
    document: Path, page: Path | None, *, inputs: Sequence[Path], force: bool
) -> None:
    """Refuse to replace a compared file, always, and unless forced any other file
    that is not an earlier Compare output."""
    for path in (document, page):
        if path is not None and any(is_same_file(path, source) for source in inputs):
            raise InputError(
                f"{path} is one of the files to compare: Compare never replaces "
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


def _check_details(
    directory: Path,
    document: Path,
    names: list[str],
    *,
    inputs: Sequence[Path],
    force: bool,
) -> None:
    """Refuse a folder that cannot hold the detail pages, a page that would replace a
    compared file, always, and unless forced any file that is not a detail page."""
    if directory == document:
        raise InputError(
            f"--details needs a document path with an extension, such as "
            f"{document}.json: its folder is named without it."
        )
    if directory.exists() and not directory.is_dir():
        raise InputError(
            f"The detail pages need the folder {directory}, but a file has this name. "
            "Choose another path with --output."
        )
    if not directory.exists():
        return
    for path in (directory / name for name in names):
        if not path.exists():
            continue
        if any(is_same_file(path, source) for source in inputs):
            raise InputError(
                f"{path} is one of the files to compare: Compare never replaces "
                "them, even with --force. Choose another path with --output."
            )
        if not path.is_file():
            raise InputError(f"{path} is not a file: Compare cannot replace it.")
        if not force and not is_detail_page(path):
            raise InputError(
                f"{path} exists and is not a detail page of Compare. "
                "Use --force to replace it."
            )


def _confirm(plan: MethodPlan, *, assume_yes: bool) -> bool:
    """Whether ``memory`` may go beyond the budget; stops the command when it may not.

    Nothing to confirm, or ``--yes``: it proceeds. In a terminal the estimate is shown
    and the user asked, no being the default. Outside a terminal nothing is asked.
    """
    if not plan.requires_confirmation or assume_yes:
        return True
    typer.echo(
        f"Reading the files in memory needs about "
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
    """The compared rows read, on one rewritten line of a terminal's standard error for
    each compared file, then the search for its changed keys on another one."""

    def __init__(self, labels: Sequence[str]) -> None:
        self._labels = labels
        # The file and the step of the current line.
        self._shown: tuple[int | None, str] | None = None

    def show(self, position: int, rows: int) -> None:
        self._line(position, "rows", f"Compared {rows:,} rows")

    def show_key_search(self, position: int, percent: int) -> None:
        self._line(position, "keys", f"Searching for changed keys {percent}%")

    def show_order_search(self, rows: int) -> None:
        self._line(None, "orders", f"Searching for the date order: {rows:,} rows read")

    def _line(self, position: int | None, step: str, text: str) -> None:
        """``position`` is ``None`` for a step that no compared file has."""
        if not sys.stderr.isatty():
            return
        if self._shown not in (None, (position, step)):
            typer.echo("", err=True)
        if position is None:
            name = ""
        elif position == START_POSITION:
            name = "Starting file: "
        else:
            name = f"{self._labels[position]}: " if len(self._labels) > 1 else ""
        typer.echo(f"\r{name}{text}", err=True, nl=False)
        self._shown = (position, step)

    def done(self) -> None:
        if self._shown is not None:
            typer.echo("", err=True)


def _same_name_note(paths: Sequence[Path], label: list[str] | None) -> None:
    if not label and len({path.name for path in paths}) < len(paths):
        typer.echo(
            "Note: several compared files have the same name. Use --label once for each "
            "file to name them in the results.",
            err=True,
        )


def _compare_columns(
    context: typer.Context,
    paths: Sequence[Path],
    *,
    output: Path | None,
    label: list[str] | None,
    no_html: bool,
    language: str,
    delimiter: str | None,
    encoding: str | None,
    details: bool,
    force: bool,
) -> None:
    """``--columns``: scan each file and set its columns against the previous one, with
    the distributions and a page for each column when ``details`` is asked for."""
    document_path = output or paths[0].with_name(paths[0].stem + COLUMNS_SUFFIX)
    page_path = None if no_html else compare_page_path(document_path)
    details_path = details_directory(document_path)
    detail_names: list[str] = []
    try:
        given = [
            option
            for name, option in ROW_OPTIONS.items()
            if (source := context.get_parameter_source(name)) is not None
            and source.name != "DEFAULT"
        ]
        if given:
            raise ConfigurationError(
                f"--columns matches no row: remove {', '.join(given)}."
            )
        if details and no_html:
            raise ConfigurationError(DETAILS_WITHOUT_HTML)
        page_language = check_language(language)
        labels = _labels(label, paths, "files, the first one included")
        config = scan_config(_csv_config(delimiter, encoding))
        _check_outputs(document_path, page_path, inputs=paths, force=force)
        if details:
            headers = []
            for source_path in paths:
                with open_records(source_path, config.csv) as records:
                    headers.append(records.header)
            _check_details(
                details_path,
                document_path,
                possible_column_pages(headers),
                inputs=paths,
                force=force,
            )
        document = compare_columns(
            paths,
            labels=labels,
            config=config,
            distributions=details,
            on_progress=ProgressPrinter(sys.stderr.isatty()),
        )
        write_text_atomic(document_path, columns_document_text(document))
        if page_path is not None:
            folder = None
            if details:
                for name, html in render_columns_detail_pages(
                    document, f"../{quote(page_path.name)}", language=page_language
                ):
                    write_text_atomic(details_path / name, html)
                    detail_names.append(name)
                folder = quote(details_path.name)
            write_text_atomic(
                page_path,
                render_columns_page(document, folder, language=page_language),
            )
            retire_pages(details_path, keep=detail_names)
    except TabalystError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(error_exit_code(exc)) from exc
    except OSError as exc:
        typer.echo(f"Error: cannot write the report: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(render_columns_text(document), nl=False)
    _same_name_note(paths, label)
    for path in (document_path, page_path):
        if path is not None:
            typer.echo(f"Written {path}", err=True)
    _written_details(details_path, detail_names)


def _written_details(directory: Path, names: Sequence[str]) -> None:
    if names:
        typer.echo(f"Written {directory} ({len(names):,} detail pages)", err=True)


def compare_command(
    context: typer.Context,
    reference: Annotated[
        Path, typer.Argument(help="The reference CSV file (the original).")
    ],
    compared: Annotated[
        list[Path],
        typer.Argument(
            help=(
                "The CSV file to compare with the reference, or several of them (at "
                "most 20) to see side by side; several files need --key."
            )
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help=(
                "JSON document path (default: <compared stem>.compare.json beside "
                "it, or <reference stem>.compare.json beside the reference with "
                "several files); the web page goes beside it with the extension .html."
            ),
        ),
    ] = None,
    columns: Annotated[
        bool,
        typer.Option(
            "--columns",
            help=(
                "Compare the columns instead of the rows, for files of a similar "
                "structure such as yearly exports: 2 to 20 files, each compared with the "
                "previous one from the measures of Scan. Writes "
                "<first stem>.columns.json and its web page; --details adds the "
                "distributions. The options about rows do not apply."
            ),
        ),
    ] = False,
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
    start: Annotated[
        Path | None,
        typer.Option(
            "--start",
            "-s",
            help=(
                "The starting CSV file, that the compared files were made from to get "
                "closer to the reference: the results then tell which of its differences "
                "are repaired, not touched or changed but still different, and which "
                "are new. Needs --key."
            ),
        ),
    ] = None,
    date_order: Annotated[
        list[str] | None,
        typer.Option(
            "--date-order",
            metavar="dmy|mdy|auto|VALUE=dmy|VALUE=mdy",
            help=(
                "How to read the dates that read in two ways, such as 03/04/2026, in "
                "every file: dmy, day first, or mdy, month first. Default: they stay "
                "ambiguous. A date that reads in one way does not change. With "
                "--date-order-by, VALUE=dmy is for the rows that have this value; repeat "
                "it for each value. auto searches for the order in the reference and the "
                "starting file, and for the column it depends on."
            ),
        ),
    ] = None,
    date_order_by: Annotated[
        str | None,
        typer.Option(
            "--date-order-by",
            metavar="COLUMN",
            help=(
                "The column whose value in the reference row gives the order of the dates "
                "of the row, in every file, with --date-order VALUE=dmy for each value. A "
                "value without an order keeps the one of --date-order dmy or mdy, if any. "
                "With --date-order auto, the order of each value is searched for."
            ),
        ),
    ] = None,
    ignore: Annotated[
        list[str] | None,
        typer.Option(
            "--ignore",
            metavar="COLUMN",
            help=(
                "A column not to compare, in any file, such as an update date; the "
                "results list it. Repeat it for each column. The files must still have "
                "the same columns."
            ),
        ),
    ] = None,
    tolerance: Annotated[
        list[str] | None,
        typer.Option(
            "--tolerance",
            metavar="NUMBER|COLUMN=NUMBER",
            help=(
                "The largest gap between two numbers that is not a difference, the "
                "number itself included: 0.01 for every column, weight=0.5 for one. "
                "Repeat it for each column; the one of a column wins. The values within "
                "it are counted apart. Dates, texts and ambiguous numbers have none."
            ),
        ),
    ] = None,
    label: Annotated[
        list[str] | None,
        typer.Option(
            "--label",
            "-l",
            help=(
                "Name of a compared file in the results, instead of its file name. "
                "Repeat it once for each file, in the same order; with --columns, the "
                "first file has one too."
            ),
        ),
    ] = None,
    max_examples: Annotated[
        int,
        typer.Option(
            "--max-examples",
            min=0,
            help="Rows kept as examples for each kind of difference and each file.",
        ),
    ] = DEFAULT_MAX_EXAMPLES,
    method: Annotated[
        CompareMethod,
        typer.Option(
            "--method",
            help=(
                "memory reads the files whole and pairs rows most faithfully; stream "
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
    details: Annotated[
        bool,
        typer.Option(
            "--details/--no-details",
            help=(
                "Also write the detail pages in a folder beside the web page: the "
                "charts, which load Apache ECharts from a CDN, a page for each "
                "modified column (at most 100) and the rows. With --columns: the "
                "distributions, with a page for each column."
            ),
        ),
    ] = False,
    language: Annotated[
        str,
        typer.Option(
            "--language",
            help="Language of the pages: en (default) or fr. The JSON does not change.",
            show_default=False,
        ),
    ] = DEFAULT_LANGUAGE,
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
                "Replace existing files at the output paths, never one of the files to "
                "compare."
            ),
        ),
    ] = False,
) -> None:
    """Count the rows deleted and the values modified between CSV files.

    The files must have the same columns in the same order. Writes a JSON document
    and a web page beside the compared file and prints a summary. Several files are each
    compared with the reference and shown side by side. ``--start`` gives the file they
    were made from, to tell what is repaired and what is new. ``--details`` adds a
    folder of detail pages with charts. ``--ignore`` leaves a column out and
    ``--tolerance`` accepts a gap between two numbers. ``--date-order`` settles the dates
    that read in two ways, by the value of a column with ``--date-order-by``. ``--columns`` compares the columns of files that
    may differ in structure, without matching rows, and with ``--details`` their distributions. ``--language fr`` writes the pages in
    French.
    """
    if columns:
        _compare_columns(
            context,
            [reference, *compared],
            output=output,
            label=label,
            no_html=no_html,
            language=language,
            delimiter=delimiter,
            encoding=encoding,
            details=details,
            force=force,
        )
        return
    document_path = output or default_document_path(reference, compared)
    inputs = (reference, *compared) if start is None else (reference, start, *compared)
    page_path = None if no_html else compare_page_path(document_path)
    details_path = details_directory(document_path)
    written = [document_path] if page_path is None else [document_path, page_path]
    detail_names: list[str] = []
    try:
        if details and no_html:
            raise ConfigurationError(DETAILS_WITHOUT_HTML)
        # An unknown language stops the command before any file is read.
        page_language = check_language(language)
        labels = _labels(label, compared)
        tolerances = parse_tolerances(tolerance or [])
        order, orders_by_value = parse_date_orders(date_order or [], date_order_by)
        config = _csv_config(delimiter, encoding)
        _check_outputs(document_path, page_path, inputs=inputs, force=force)
        if details:
            # The names of the pages come from the columns: reading the header now
            # refuses a foreign file before the comparison, not after it.
            with open_records(reference, config) as records:
                names = possible_pages(records.header)
            _check_details(
                details_path, document_path, names, inputs=inputs, force=force
            )
        plan = plan_method(
            reference,
            compared,
            start=start,
            method=method.value,
            memory_budget_mb=memory_budget_mb,
        )
        confirmed = _confirm(plan, assume_yes=yes)
        progress = _Progress(labels)
        results = compare_files(
            reference,
            compared,
            config=config,
            key=key,
            start=start,
            date_order=order,
            date_order_by=orders_by_value,
            ignore=ignore or [],
            tolerances=tolerances,
            max_examples=max_examples,
            method=method.value,
            memory_budget_mb=memory_budget_mb,
            window=window,
            confirmed=confirmed,
            on_progress=progress.show,
            on_key_search=progress.show_key_search,
            on_order_search=progress.show_order_search,
        )
        progress.done()
        document = build_document(*results, labels=labels)
        write_text_atomic(document_path, document_text(document))
        if page_path is not None:
            links = None
            if details:
                for name, html in render_detail_pages(
                    document,
                    f"../{quote(page_path.name)}",
                    language=page_language,
                ):
                    write_text_atomic(details_path / name, html)
                    detail_names.append(name)
                links = detail_links(document, quote(details_path.name))
            write_text_atomic(
                page_path,
                render_compare_page(document, links, language=page_language),
            )
            retire_pages(details_path, keep=detail_names)
    except TabalystError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(error_exit_code(exc)) from exc
    except OSError as exc:
        typer.echo(f"Error: cannot write the report: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(render_text(results, labels), nl=False)
    warning = repeated_keys_warning(results, labels)
    if warning is not None:
        typer.echo(f"Warning: {warning}", err=True)
    changed_keys = probable_key_changes_warning(results, labels)
    if changed_keys is not None:
        typer.echo(f"Warning: {changed_keys}", err=True)
    unfound = date_order_search_warning(results)
    if unfound is not None:
        typer.echo(f"Warning: {unfound}", err=True)
    mixed = mixed_dates_warning(results, labels)
    if mixed is not None:
        typer.echo(f"Warning: {mixed}", err=True)
    for text in date_order_by_warnings(results, labels):
        typer.echo(f"Warning: {text}", err=True)
    note = ambiguous_dates_note(results)
    if note is not None and mixed is None:
        typer.echo(f"Note: {note}", err=True)
    _same_name_note(compared, label)
    for path in written:
        typer.echo(f"Written {path}", err=True)
    _written_details(details_path, detail_names)
