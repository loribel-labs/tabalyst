# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The comparison of the columns of several CSV files (``tabalyst compare --columns``):
each file is scanned alone, then its measures are set against those of the previous one.

No row is matched and nothing is measured here: every figure comes from Scan, but for
the distributions of ``distributions.py``, which are asked for.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

from tabalyst import __version__
from tabalyst.batch import is_same_file
from tabalyst.compare.columns_document import (
    CHANGE_CODES,
    Aspect,
    ChangeCode,
    ChangeCount,
    ColumnChange,
    ColumnFacts,
    ColumnInFile,
    ColumnsDocument,
    ColumnsFile,
    ColumnsSettings,
    ColumnsSummary,
    ComparedColumn,
    DateChange,
    DateFacts,
    DistinctFacts,
    FileChange,
    ListedValue,
    ListStatus,
    MissingFacts,
    Moved,
    Number,
    NumericChange,
    NumericFacts,
    TemporalFacts,
    TypeFacts,
    ValueInFile,
    ValueRow,
    ValuesChange,
    ValuesFound,
)
from tabalyst.compare.distributions import (
    ColumnDistributions,
    ColumnView,
    FileView,
    Measured,
    column_distributions,
    measured,
    read_again,
)
from tabalyst.compare.document import default_labels
from tabalyst.config import CsvConfig
from tabalyst.csv_records import open_records
from tabalyst.errors import InputError
from tabalyst.models import ReportGenerator
from tabalyst.progress import ProgressCallback, ProgressEvent
from tabalyst.scanner.api import scan
from tabalyst.scanner.config import HARD_CAPS, EnumerationSettings, ScanConfig
from tabalyst.scanner.models import (
    CardinalityComplete,
    CardinalityLimited,
    Complete,
    FieldResult,
    NotApplicable,
)
from tabalyst.scanner.readers.factory import replay_config
from tabalyst.scanner.secondpass.replay import CellReader

MAX_COLUMNS_FILES = 20

#: The most values of a short list of text, as many as an enumeration of Scan.
SHORT_LIST_VALUES = EnumerationSettings().maximum_distinct
"""Most files compared at once: each one adds a column to every table of the page."""

_ColumnId = tuple[str, int]
"""The name of a column and its occurrence among the columns of the file of that name."""

_NOTHING = ValuesFound(status="not_verifiable", count=None, listed=[])


@dataclass(frozen=True)
class _Column:
    """What is kept of a scanned column: its facts and the values Scan lists."""

    facts: ColumnFacts
    listed: dict[str, int]
    measured: Measured | None = None
    """What its distributions need, when they are asked for."""


@dataclass(frozen=True)
class _File:
    view: FileView
    rows: int
    columns: dict[_ColumnId, _Column]


def compare_columns(
    paths: Sequence[Path],
    *,
    labels: Sequence[str] | None = None,
    config: ScanConfig | None = None,
    distributions: bool = False,
    on_progress: ProgressCallback | None = None,
) -> ColumnsDocument:
    """Compare the columns of CSV files, each file with the previous one of ``paths``.

    Every file is scanned in turn with the same ``config``; nothing is written.
    ``labels`` names the files, in the same order. ``distributions`` adds those of each
    column, over intervals common to the files; a file whose column has too many distinct
    numbers for Scan is then read a second time. Raises ``InputError`` for fewer than
    2 files or more than 20, a file given twice or a file that cannot be read; the
    headers of all the files are read before the first scan.
    """
    if len(paths) < 2:
        raise InputError("At least two files are needed to compare their columns.")
    if len(paths) > MAX_COLUMNS_FILES:
        raise InputError(
            f"At most {MAX_COLUMNS_FILES} files can be compared at once: "
            f"{len(paths)} were given."
        )
    for position, path in enumerate(paths):
        if any(is_same_file(path, other) for other in paths[:position]):
            raise InputError(f"{path} is given twice among the files to compare.")
    settings = _scan_settings(config)
    for path in paths:
        with open_records(path, settings.csv):
            pass
    if labels is None:
        labels = default_labels([path.name for path in paths])
    files = [
        _scan_file(
            path, settings, distributions, _numbered(on_progress, index, len(paths))
        )
        for index, path in enumerate(paths, start=1)
    ]
    return _document(files, labels, settings, distributions, on_progress)


def _scan_settings(config: ScanConfig | None) -> ScanConfig:
    """The settings of every scan, without two analyses that no figure here reads."""
    config = ScanConfig() if config is None else config
    return config.model_copy(
        update={
            "pattern_inference": config.pattern_inference.model_copy(
                update={"enabled": False}
            ),
            "observations": config.observations.model_copy(update={"enabled": False}),
        }
    )


def _numbered(
    callback: ProgressCallback | None, index: int, total: int
) -> ProgressCallback | None:
    if callback is None:
        return None

    def forward(event: ProgressEvent) -> None:
        callback(replace(event, index=index, total=total))

    return forward


def _every_value_listed(config: ScanConfig) -> ScanConfig:
    """The same settings with every counted value listed: the counts of the numbers are
    then those of the first reading. ``_listed`` still keeps ``max_listed_values``."""
    limits = config.limits
    listed = max(
        limits.max_listed_frequencies,
        min(limits.max_distinct_per_field, HARD_CAPS["max_listed_frequencies"]),
    )
    return config.model_copy(
        update={"limits": limits.model_copy(update={"max_listed_frequencies": listed})}
    )


def _scan_file(
    path: Path,
    config: ScanConfig,
    distributions: bool,
    on_progress: ProgressCallback | None,
) -> _File:
    """Scan one file and keep only what is compared: a whole result is much larger."""
    try:
        result = scan(
            path,
            config=_every_value_listed(config) if distributions else config,
            on_progress=on_progress,
        )
    except InputError as exc:
        # The errors of a record name its line, not its file.
        if str(path) in str(exc):
            raise
        raise InputError(f"{path}: {exc}") from exc
    rows = result.scope.records_analyzed
    seen: Counter[str] = Counter()
    columns: dict[_ColumnId, _Column] = {}
    dataset = result.datasets[0]
    reread = replay_config(result)
    reader = CellReader(reread) if distributions else None
    most = config.limits.max_listed_frequencies
    for position, field in enumerate(dataset.fields, start=1):
        seen[field.name] += 1
        columns[field.name, seen[field.name]] = replace(
            _column(field, position, rows, most),
            measured=measured(dataset, field, reader) if reader else None,
        )
    view = FileView(path=path, source=result.source, csv=reread.csv)
    return _File(view=view, rows=rows, columns=columns)


# The measures of a column --------------------------------------------------------


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _column(field: FieldResult, position: int, rows: int, most: int) -> _Column:
    status, listed = _listed(field, most)
    kind = field.classification
    return _Column(
        facts=ColumnFacts(
            position=position,
            values=field.values.count,
            type=TypeFacts(family=kind.family, type=kind.type, state=kind.state),
            missing=MissingFacts(
                count=field.missing.count, share=_share(field.missing.count, rows)
            ),
            distinct=_distinct(field),
            list_status=status,
            numeric=_numeric(field),
            temporal=_temporal(field),
        ),
        listed=listed,
    )


def _distinct(field: FieldResult) -> DistinctFacts:
    found = field.values.cardinality
    if isinstance(found, CardinalityComplete):
        return DistinctFacts(count=found.value, accuracy="exact")
    if isinstance(found, NotApplicable):
        return DistinctFacts(count=0, accuracy="exact")
    if isinstance(found, CardinalityLimited):
        if found.estimate is not None:
            return DistinctFacts(
                count=round(found.estimate.value), accuracy="estimated"
            )
        if found.lower_bound is not None:
            return DistinctFacts(count=found.lower_bound, accuracy="at_least")
    return DistinctFacts(count=None, accuracy="unknown")


def _listed(field: FieldResult, most: int) -> tuple[ListStatus, dict[str, int]]:
    """The ``most`` first values Scan lists with their counts, and whether they are all
    of them: the distributions, which need more, do not change what is compared."""
    if not field.values.count:
        return "complete", {}
    if field.exposure == "hide":
        return "hidden", {}
    found = field.values.frequencies
    if not isinstance(found, Complete):
        return "unavailable", {}
    listed: dict[str, int] = {}
    for entry in found.value.listed[:most]:
        listed[entry.value] = listed.get(entry.value, 0) + entry.count
    if field.exposure == "mask":
        # Two values with one mask are one entry: a mask never proves a value.
        return "masked", listed
    truncated = found.value.truncated or len(found.value.listed) > most
    return ("truncated" if truncated else "complete"), listed


def _numeric(field: FieldResult) -> NumericFacts | None:
    if not isinstance(field.numeric, Complete):
        return None
    found = field.numeric.value
    median = found.median
    return NumericFacts(
        count=found.count,
        of=found.coverage.of,
        min=found.min,
        max=found.max,
        mean=found.mean,
        median=median.value if isinstance(median, Complete) else None,
    )


def _temporal(field: FieldResult) -> TemporalFacts | None:
    if not isinstance(field.temporal, Complete):
        return None
    found = field.temporal.value
    return TemporalFacts(
        count=found.count,
        ambiguous=found.ambiguous,
        kinds=[
            DateFacts(kind=kind.kind, count=kind.count, min=kind.min, max=kind.max)
            for kind in found.kinds
        ],
    )


# A column against the previous file ----------------------------------------------


def _difference(after: Number, before: Number) -> Number:
    """``after - before`` on the decimal digits, so that 0.3 - 0.1 is 0.2."""
    if isinstance(after, int) and isinstance(before, int):
        return after - before
    return float(Decimal(str(after)) - Decimal(str(before)))


def _numeric_change(
    before: NumericFacts | None, after: NumericFacts | None
) -> NumericChange | None:
    if before is None or after is None:
        return None
    return NumericChange(
        min=_difference(after.min, before.min),
        max=_difference(after.max, before.max),
        mean=_difference(after.mean, before.mean),
        median=None
        if before.median is None or after.median is None
        else _difference(after.median, before.median),
    )


_PARSERS = {
    "date": date.fromisoformat,
    "datetime_naive": datetime.fromisoformat,
    "datetime_aware": datetime.fromisoformat,
    "time": time.fromisoformat,
}


def _moved(kind: str, before: str, after: str) -> Moved:
    """Parsed, since the text of two instants with an offset does not follow time."""
    parse = _PARSERS[kind]
    old, new = parse(before), parse(after)
    if old == new:
        return "same"
    return "earlier" if new < old else "later"  # type: ignore[operator]


def _date_changes(
    before: TemporalFacts | None, after: TemporalFacts | None
) -> list[DateChange]:
    if before is None or after is None:
        return []
    old = {entry.kind: entry for entry in before.kinds}
    return [
        DateChange(
            kind=entry.kind,
            min=_moved(entry.kind, old[entry.kind].min, entry.min),
            max=_moved(entry.kind, old[entry.kind].max, entry.max),
        )
        for entry in after.kinds
        if entry.kind in old
    ]


def _only_in(owner: _Column, other: _Column) -> ValuesFound:
    """The listed values of ``owner`` that ``other`` does not have."""
    status = owner.facts.list_status
    if other.facts.list_status != "complete" or status not in ("complete", "truncated"):
        return _NOTHING
    found = [
        ListedValue(value=value, count=count, share=_share(count, owner.facts.values))
        for value, count in owner.listed.items()
        if value not in other.listed
    ]
    return ValuesFound(
        status="complete" if status == "complete" else "partial",
        count=len(found),
        listed=found,
    )


def _change(
    before: _Column | None,
    after: _Column | None,
    rows: tuple[int, int],
    aspects: Sequence[Aspect],
) -> ColumnChange:
    """What happened to a column between two files of ``rows`` rows."""
    if before is None or after is None:
        return ColumnChange(
            status="added" if after else "removed" if before else "absent",
            changes=[],
            missing_share=None,
            distinct=None,
            numeric=None,
            dates=[],
            values=None,
            not_verifiable=False,
        )
    old, new = before.facts, after.facts
    numeric = _numeric_change(old.numeric, new.numeric)
    dates = _date_changes(old.temporal, new.temporal)
    values = None
    if "values" in aspects:
        values = ValuesChange(new=_only_in(after, before), gone=_only_in(before, after))
    found: dict[ChangeCode, bool] = {
        "type": (old.type.family, old.type.type) != (new.type.family, new.type.type),
        # The shares as fractions: a division would tell equal ones apart.
        "missing": old.missing.count * rows[1] != new.missing.count * rows[0],
        "numeric_range": numeric is not None and bool(numeric.min or numeric.max),
        "date_range": any(
            (entry.min, entry.max) != ("same", "same") for entry in dates
        ),
        "values_new": values is not None and bool(values.new.count),
        "values_gone": values is not None and bool(values.gone.count),
    }
    codes = [code for code in CHANGE_CODES if found[code]]
    shares = old.missing.share, new.missing.share
    exact = old.distinct.accuracy == new.distinct.accuracy == "exact"
    return ColumnChange(
        status="changed" if codes else "unchanged",
        changes=codes,
        missing_share=None
        if shares[0] is None or shares[1] is None
        else shares[1] - shares[0],
        distinct=new.distinct.count - old.distinct.count
        if exact and new.distinct.count is not None and old.distinct.count is not None
        else None,
        numeric=numeric,
        dates=dates,
        values=values,
        not_verifiable=values is not None
        and "not_verifiable" in (values.new.status, values.gone.status),
    )


# The document --------------------------------------------------------------------


def _is_short_list(facts: ColumnFacts) -> bool:
    """Whether a text column holds a few values that repeat, twice each on average.

    Scan needs 500 values to call a column an enumeration: without this reading, a new
    status in an export of 200 rows would be passed over in silence."""
    distinct = facts.distinct.count
    return (
        facts.type.family == "text"
        and facts.list_status == "complete"
        and distinct is not None
        and distinct <= SHORT_LIST_VALUES
        and distinct * 2 <= facts.values
    )


def _aspects(columns: Sequence[_Column | None]) -> list[Aspect]:
    """What a column is compared on: decided over all the files, so that a column read
    as numbers in one and as a list of values in another keeps the figures of both."""
    families = {column.facts.type.family for column in columns if column is not None}
    if any(column is not None and _is_short_list(column.facts) for column in columns):
        families.add("categorical")
    asked: tuple[tuple[Aspect, str], ...] = (
        ("numeric", "numeric"),
        ("temporal", "temporal"),
        ("values", "categorical"),
    )
    return [aspect for aspect, family in asked if family in families]


def _kept(column: _Column | None, aspects: Sequence[Aspect]) -> _Column | None:
    """The column without the figures it is not compared on: the numbers of a column of
    identifiers have no meaning."""
    if column is None:
        return None
    return replace(
        column,
        facts=column.facts.model_copy(
            update={
                name: None for name in ("numeric", "temporal") if name not in aspects
            }
        ),
        listed=column.listed if "values" in aspects else {},
    )


def _value_rows(columns: Sequence[_Column | None]) -> list[ValueRow]:
    totals: Counter[str] = Counter()
    for column in columns:
        if column is not None:
            totals.update(column.listed)

    def cell(column: _Column | None, value: str) -> ValueInFile | None:
        if column is None:
            return None
        count = column.listed.get(value)
        if count is None and column.facts.list_status == "complete":
            count = 0
        share = None if count is None else _share(count, column.facts.values)
        return ValueInFile(count=count, share=share)

    return [
        ValueRow(value=value, by_file=[cell(column, value) for column in columns])
        for value, _ in sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    ]


def _compared_column(identity: _ColumnId, files: Sequence[_File]) -> ComparedColumn:
    found = [file.columns.get(identity) for file in files]
    aspects = _aspects(found)
    columns = [_kept(column, aspects) for column in found]
    steps = [
        _change(before, after, (old.rows, new.rows), aspects)
        for before, after, old, new in zip(
            columns, columns[1:], files, files[1:], strict=False
        )
    ]
    codes = {code for step in steps for code in step.changes}
    return ComparedColumn(
        column=identity[0],
        occurrence=identity[1],
        files=sum(column is not None for column in columns),
        compared_on=aspects,
        changes=[code for code in CHANGE_CODES if code in codes],
        steps=sum(step.status not in ("unchanged", "absent") for step in steps),
        by_file=[
            ColumnInFile(facts=column.facts if column else None, since_previous=step)
            for column, step in zip(columns, [None, *steps], strict=True)
        ],
        values=_value_rows(columns) if "values" in aspects else [],
        distributions=None,
        largest_shift=None,
    )


def _column_view(column: _Column | None) -> ColumnView | None:
    if column is None:
        return None
    assert column.measured is not None
    facts = column.facts
    numeric = facts.numeric
    return ColumnView(
        index=facts.position - 1,
        present=facts.values,
        numbers=numeric.count if numeric else 0,
        limits=(numeric.min, numeric.max) if numeric else None,
        listed=facts.list_status == "complete",
        measured=column.measured,
    )


def _with_distributions(
    columns: Sequence[ComparedColumn],
    files: Sequence[_File],
    on_progress: ProgressCallback | None,
) -> list[ComparedColumn]:
    """The columns with their distributions. The intervals come from every Scan, so the
    files that need it are read again once they are all known."""
    found: list[ColumnDistributions] = [
        column_distributions(
            [
                _column_view(file.columns.get((column.column, column.occurrence)))
                for file in files
            ],
            column.compared_on,
            column.values,
        )
        for column in columns
    ]
    read_again([file.view for file in files], found, on_progress)
    done = []
    for column, waiting in zip(columns, found, strict=True):
        results = waiting.result()
        shifts = [e.largest_shift for e in results if e.largest_shift is not None]
        done.append(
            column.model_copy(
                update={
                    "distributions": results,
                    "largest_shift": max(shifts, default=None),
                }
            )
        )
    return done


def column_label(column: ComparedColumn) -> str:
    """The name of a column, with its number among those that share it."""
    if column.occurrence == 1:
        return column.column
    return f"{column.column} ({column.occurrence})"


def _file_change(
    columns: Sequence[ComparedColumn], files: Sequence[_File], at: int
) -> FileChange | None:
    if at == 0:
        return None
    names: dict[str, list[str]] = {}
    codes: Counter[ChangeCode] = Counter()
    not_verifiable = 0
    for column in columns:
        change = column.by_file[at].since_previous
        assert change is not None
        names.setdefault(change.status, []).append(column_label(column))
        codes.update(change.changes)
        not_verifiable += change.not_verifiable
    before, after = files[at - 1].rows, files[at].rows
    return FileChange(
        rows_difference=after - before,
        rows_change=(after - before) / before if before else None,
        added=names.get("added", []),
        removed=names.get("removed", []),
        changed=len(names.get("changed", [])),
        unchanged=len(names.get("unchanged", [])),
        not_verifiable=not_verifiable,
        changes=[
            ChangeCount(code=code, columns=codes[code])
            for code in CHANGE_CODES
            if codes[code]
        ],
    )


def column_identities(headers: Iterable[Iterable[str]]) -> list[_ColumnId]:
    """The columns of files with these headers, in the order of the document: the one of
    the first file, then the columns each later file adds."""
    found: dict[_ColumnId, None] = {}
    for header in headers:
        seen: Counter[str] = Counter()
        for name in header:
            seen[name] += 1
            found[name, seen[name]] = None
    return list(found)


def _document(
    files: Sequence[_File],
    labels: Sequence[str],
    config: ScanConfig,
    distributions: bool,
    on_progress: ProgressCallback | None,
) -> ColumnsDocument:
    identities = column_identities([n for n, _ in file.columns] for file in files)
    columns = [_compared_column(identity, files) for identity in identities]
    if distributions:
        columns = _with_distributions(columns, files, on_progress)
    everywhere = [column for column in columns if column.files == len(files)]
    changed = sum(bool(column.changes) for column in everywhere)
    return ColumnsDocument(
        generator=ReportGenerator(version=__version__),
        settings=ColumnsSettings(
            delimiter=config.csv.delimiter,
            sensitive_values=config.exposure.sensitive_values,
            max_listed_values=config.limits.max_listed_frequencies,
            distributions=distributions,
        ),
        summary=ColumnsSummary(
            columns=len(columns),
            changed=changed,
            unchanged=len(everywhere) - changed,
            in_some_files=len(columns) - len(everywhere),
        ),
        files=[
            ColumnsFile(
                name=file.view.source.name,
                label=label,
                size_bytes=file.view.source.size_bytes,
                sha256=file.view.source.sha256,
                # Only a source that is not a text has none.
                encoding=file.view.source.encoding or "",
                rows=file.rows,
                columns=len(file.columns),
                since_previous=_file_change(columns, files, at),
            )
            for at, (file, label) in enumerate(zip(files, labels, strict=True))
        ],
        columns=columns,
    )


def scan_config(csv: CsvConfig) -> ScanConfig:
    """The settings of Scan by default, with the way of reading the CSV files."""
    return ScanConfig(csv=csv)
