# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Batch execution of Tabalyst Insights: the profile of a Report with the second
pass forced, written with a main page and a page for every column."""

from collections.abc import Callable, Sequence
from pathlib import Path

from tabalyst.progress import ProgressCallback
from tabalyst.report_service import BatchReportResult, run_report_batch
from tabalyst.scanner.planner import Confirmation
from tabalyst.service import ConfigPath


def generate_insights(
    input_specs: Sequence[str | Path],
    *,
    output: str | Path | None = None,
    output_dir: str | Path | None = None,
    separator: str | None = None,
    encoding: str | None = None,
    collections: Sequence[str] | None = None,
    config_path: ConfigPath | None = None,
    force: bool = False,
    on_progress: ProgressCallback | None = None,
    from_scan: bool = False,
    workers: int | None = None,
    all_collections: bool = False,
    confirmed: bool = False,
    confirm: Callable[[Confirmation], bool] | None = None,
    dedup_report: str | Path | None = None,
    language: str | None = None,
) -> BatchReportResult:
    """Plan and write the Insights of one or more sources without depending on the CLI.

    Each source gets ``<stem>.insights.html``, its profile ``<stem>.insights.json`` (the
    profile ``tabalyst report --deep`` writes) and the folder ``<stem>.insights/`` with a
    page for every column. The options mean what they mean for ``generate_reports``, which
    this follows step by step, except that the second pass is always forced: a costly one
    is not started before it is confirmed (``confirmed`` or ``confirm``), and
    ``ConfirmationRequired`` is raised otherwise. This function never prompts.

    ``language`` is the language of the pages, ``en`` or ``fr``; the JSON is the same in
    every language.

    Raises ``ConfigurationError`` when ``deep.mode`` is ``off`` in the configuration.
    """
    return run_report_batch(
        input_specs,
        layout="insights",
        output=output,
        output_dir=output_dir,
        separator=separator,
        encoding=encoding,
        collections=collections,
        config_path=config_path,
        force=force,
        details=False,
        on_progress=on_progress,
        from_scan=from_scan,
        workers=workers,
        all_collections=all_collections,
        deep=True,
        confirmed=confirmed,
        confirm=confirm,
        dedup_report=dedup_report,
        language=language,
    )
