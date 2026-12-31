# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Build ``DatasetProfile.guide``: the summary, the reading of each column, the order
in which to look at the findings, the clues and one conclusion per section, computed
once with the report (contract ``docs/dev/report/guide.md``).

Every rule reads figures the document already holds; none reads the source. A column
whose exposure is ``mask`` or ``hide`` gives no value, only counts of its positions.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from typing import NamedTuple

from tabalyst.models import ColumnProfile, DatasetProfile
from tabalyst.report_guide_models import (
    BriefItem,
    Clue,
    ColumnNote,
    ColumnReading,
    ColumnRole,
    DatasetGuide,
    GuideParam,
    Priority,
    PriorityLevel,
    SectionReading,
)
from tabalyst.report_themes import USE_OF, build_themes, build_uses
from tabalyst.report_understand import MEASURE_TYPES, RECORD_KEYS, _share, _withheld
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.models import Complete
from tabalyst.scanner.secondpass.models import BinnedHistogram
from tabalyst.summary_models import Signal

# The identity of the rules of this module; a change of an order or a threshold bumps it.
RULE_VERSION = 2

# Completeness: the few columns that carry the blanks are named when at most
# ``MAX_CARRIERS`` of them, and at most a third of the columns, hold ``CARRIER_SHARE``.
MAX_CARRIERS = 5
CARRIER_SHARE = 0.9
# A column is mostly empty from half of its positions, partly empty from one in twenty.
MOSTLY_EMPTY = 0.5
PARTLY_EMPTY = 0.05
# A category is dominated by one value from this share of its present values, and even
# when its most frequent value stays within ``EVEN_RATIO`` of an equal split.
DOMINANT_SHARE = 0.9
EVEN_RATIO = 1.25
# A text whose distinct values are at most this part of its values repeats like a list.
REPEATED_TEXT = 0.05
# The average is pulled when it differs from the median by this ratio, close within the
# smaller one.
PULLED_RATIO = 1.25
CLOSE_RATIO = 1.1
# An identifier with this part of repetitions names something the records refer to (the
# customer of an order) rather than the records: normal, so only to check.
OFTEN_REPEATED = 0.1
# Placeholder dates: a year no record of a business reaches, or a year up to 1900 far
# before every other one (9999-12-31 and 1900-01-01 stand for "no date" in many systems).
PLACEHOLDER_HIGH = 2200
PLACEHOLDER_LOW = 1900
PLACEHOLDER_GAP = 30
# Negative values are a clue when they are at most this part of the numbers.
RARE_NEGATIVE = 0.01
# A maximum this many times the median is worth a look.
EXTREME_RATIO = 100
# Near-miss values: a value at least ``NEAR_RATIO`` times rarer than the one it looks like.
NEAR_RATIO = 100
NEAR_MIN_LENGTH = 4
NEAR_PAIRS = 4
NEAR_DISTINCT = 200
# Columns empty together: the same number of blanks, at least this part of the records.
TOGETHER_SHARE = 0.01
TOGETHER_COUNT = 20
MAX_CLUES = 24
SHOWN_CLUES = 6
SHOWN_PRIORITIES = 4
# The families the summary names before "and others".
BRIEF_FAMILIES = 3

LEVELS: tuple[PriorityLevel, ...] = ("fix", "decide", "clean", "check")
# What an Issue asks of the reader; an Error is always ``fix``, an unknown code ``check``.
ISSUE_LEVELS: dict[str, PriorityLevel] = {
    "identifier.repetition": "decide",
    "temporal.ambiguous_date": "decide",
    "temporal.invalid_calendar": "decide",
    "number.ambiguous": "decide",
    "semantic.invalid": "decide",
    "type.mixed": "decide",
    "type.outside_family": "decide",
    "categorical.case_variants": "clean",
    "text.surrounding_whitespace": "clean",
    "text.repeated_whitespace": "clean",
    "pattern.minority": "check",
    "length.minority": "check",
}
_ROLES: dict[str, ColumnRole] = {
    "categorical/enum": "category",
    "categorical/boolean": "yes_no",
    "categorical/constant": "constant",
    "numeric/integer": "whole_number",
    "temporal/time": "time",
    "web_network/uuid": "reference",
    "other/mixed": "mixed",
    "other/empty": "empty",
}
_FAMILY_ROLES: dict[str, ColumnRole] = {
    "identifier": "reference",
    "numeric": "measure",
    "temporal": "date",
    "contact": "contact",
    "geographic": "place",
    "web_network": "web",
    "text": "text",
}
_DIGITS = re.compile(r"\d+")
_LETTERS = re.compile(r"[^\W\d_]+")
_SUFFIX = re.compile(r"[\W_]+\w{0,2}")


class _Column(NamedTuple):
    """A column with its summary (``profile``) and its facts (``view``)."""

    profile: ColumnProfile
    view: ColumnView

    @property
    def id(self) -> str:
        return self.profile.id

    @property
    def missing(self) -> float:
        """The share of the positions of the column without a value."""
        summary = self.profile.summary
        if summary is None:
            return 0.0
        share = summary.findings.missing.share
        return _share(share.numerator, share.denominator)


class _Placeholder(NamedTuple):
    """An isolated year at one end of a date column. ``next_year`` is the first or the
    last year of the other dates."""

    end: str
    year: int
    dates: int
    next_year: int


def _years(column: ColumnView) -> dict[int, int]:
    temporal = column.field.temporal
    years: dict[int, int] = {}
    if isinstance(temporal, Complete):
        for kind in temporal.value.kinds:
            for entry in kind.years or []:
                years[entry.year] = years.get(entry.year, 0) + entry.count
    return years


def placeholder_year(years: dict[int, int]) -> _Placeholder | None:
    """The year that probably stands for "no date", the last one before the first."""
    ordered = sorted(years)
    usual = [year for year in ordered if year < PLACEHOLDER_HIGH]
    if usual and ordered[-1] >= PLACEHOLDER_HIGH:
        count = sum(years[year] for year in ordered if year >= PLACEHOLDER_HIGH)
        return _Placeholder("last", ordered[-1], count, usual[-1])
    if (
        len(ordered) > 1
        and ordered[0] <= PLACEHOLDER_LOW
        and ordered[1] - ordered[0] > PLACEHOLDER_GAP
    ):
        return _Placeholder("first", ordered[0], years[ordered[0]], ordered[1])
    return None


def _placeholder(column: _Column) -> _Placeholder | None:
    if column.profile.classification.family != "temporal" or _withheld(column.profile):
        return None
    return placeholder_year(_years(column.view))


def _placeholder_params(found: _Placeholder) -> dict[str, GuideParam]:
    return {
        "end": found.end,
        "year": found.year,
        "count": found.dates,
        "next_year": found.next_year,
    }


# Columns ----------------------------------------------------------------------


def _key(column: ColumnProfile) -> str | None:
    """The reading that makes an identifier a key of the records, if it has one."""
    found = column.summary.identifier_uniqueness if column.summary else None
    if (
        found is not None
        and found.status == "complete"
        and found.interpretation in RECORD_KEYS
    ):
        return found.interpretation
    return None


def _role(column: _Column) -> tuple[ColumnRole, dict[str, GuideParam]]:
    profile = column.profile
    kind = profile.classification
    key = _key(profile)
    if kind.family == "identifier" and key is not None:
        return "key", {"interpretation": key}
    role = _ROLES.get(f"{kind.family}/{kind.type}") or _FAMILY_ROLES.get(kind.family)
    if role is None:
        return "unknown", {}
    if role == "text":
        distinct, present = column.view.distinct, column.view.field.values.count
        if (
            distinct.kind == "exact"
            and distinct.value is not None
            and 1 < distinct.value <= REPEATED_TEXT * present
        ):
            return "repeated_text", {"distinct": distinct.value}
    return role, {}


def _category_note(column: _Column) -> ColumnNote | None:
    summary = column.profile.summary
    if summary is None or column.profile.classification.type not in ("enum", "boolean"):
        return None
    pairs = summary.values.values
    if summary.values.selection != "complete" or len(pairs) < 2:
        return None
    present = sum(count for _, count in pairs)
    value, count = max(pairs, key=lambda pair: pair[1])
    share = _share(count, present)
    if share >= DOMINANT_SHARE:
        return ColumnNote(
            code="dominant_value", params={"value": value, "share": share}
        )
    if share * len(pairs) <= EVEN_RATIO:
        return ColumnNote(code="even_values", params={"distinct": len(pairs)})
    return None


def _average_note(column: _Column) -> ColumnNote | None:
    """How far the average is from the median, for positive amounts only: a ratio says
    nothing around zero."""
    stats = column.view.numeric
    if stats is None or column.profile.classification.family != "numeric":
        return None
    if stats.median is None or stats.median <= 0 or stats.mean <= 0:
        return None
    params: dict[str, GuideParam] = {"mean": stats.mean, "median": stats.median}
    if stats.mean >= PULLED_RATIO * stats.median:
        return ColumnNote(code="average_above", params=params)
    if stats.median >= PULLED_RATIO * stats.mean:
        return ColumnNote(code="average_below", params=params)
    # A plain integer is as often a code as a quantity: its average may mean nothing.
    if column.profile.classification.type in MEASURE_TYPES and max(
        stats.mean, stats.median
    ) <= CLOSE_RATIO * min(stats.mean, stats.median):
        return ColumnNote(code="average_close", params=params)
    return None


def column_reading(column: _Column) -> ColumnReading:
    """The role of a column, then the notes on its blanks and on its values."""
    role, params = _role(column)
    notes: list[ColumnNote] = []
    if role != "empty":
        missing = column.missing
        if missing >= MOSTLY_EMPTY:
            notes.append(ColumnNote(code="mostly_empty", params={"missing": missing}))
        elif missing >= PARTLY_EMPTY:
            notes.append(ColumnNote(code="partly_empty", params={"missing": missing}))
    if _withheld(column.profile):
        notes.append(ColumnNote(code="withheld"))
    else:
        notes += [
            note for note in (_category_note(column), _average_note(column)) if note
        ]
        found = _placeholder(column)
        if found is not None:
            notes.append(
                ColumnNote(code="placeholder_date", params=_placeholder_params(found))
            )
    return ColumnReading(
        column_id=column.id, role=role, use=USE_OF[role], params=params, notes=notes
    )


# Clues ------------------------------------------------------------------------


def _one_edit(first: str, second: str) -> bool:
    """Whether one insertion, removal or replacement of a character turns one text into
    the other."""
    if len(first) > len(second):
        first, second = second, first
    if len(second) - len(first) > 1:
        return False
    at = next((i for i, char in enumerate(first) if char != second[i]), len(first))
    tail = first[at + 1 :] if len(first) == len(second) else first[at:]
    return tail == second[at + 1 :]


def looks_like(rare: str, frequent: str) -> bool:
    """Whether ``rare`` reads as a slip of ``frequent``: the same letters joined another
    way, a short ending after a separator, or one character apart. Two codes with other
    digits are two codes, and a difference of case alone is already a spelling variant."""
    a, b = rare.casefold().strip(), frequent.casefold().strip()
    if a == b or _DIGITS.findall(a) != _DIGITS.findall(b):
        return False
    letters = "".join(_LETTERS.findall(b))
    if (
        letters
        and len(b) >= NEAR_MIN_LENGTH
        and "".join(_LETTERS.findall(a)) == letters
    ):
        return True
    if (
        len(b) >= NEAR_MIN_LENGTH - 1
        and a.startswith(b)
        and _SUFFIX.fullmatch(a[len(b) :])
    ):
        return True
    return min(len(a), len(b)) >= NEAR_MIN_LENGTH and _one_edit(a, b)


def near_misses(pairs: Sequence[tuple[str, int]]) -> list[tuple[str, int, str]]:
    """The rare values that look like a frequent one, as ``(rare, count, frequent)``, the
    most frequent slips first."""
    ordered = sorted(pairs, key=lambda pair: (-pair[1], pair[0]))
    if len(ordered) > NEAR_DISTINCT:
        return []
    found = []
    for value, count in ordered:
        for frequent, usual in ordered:
            if usual < NEAR_RATIO * count:
                break
            if looks_like(value, frequent):
                found.append((value, count, frequent))
                break
    return found


def _near_clue(column: _Column) -> Clue | None:
    summary = column.profile.summary
    if (
        summary is None
        or column.profile.classification.family not in ("categorical", "text")
        or summary.values.selection != "complete"
        or summary.values.cut
    ):
        return None
    found = near_misses(summary.values.values)
    if not found:
        return None
    return Clue(
        code="near_miss_values",
        column_ids=[column.id],
        params={
            "values": [value for value, _, _ in found[:NEAR_PAIRS]],
            "near": [frequent for _, _, frequent in found[:NEAR_PAIRS]],
            "distinct": len(found),
            "count": sum(count for _, count, _ in found),
        },
    )


def _number_clues(column: _Column) -> list[Clue]:
    numeric = column.view.field.numeric
    if column.profile.classification.family != "numeric" or not isinstance(
        numeric, Complete
    ):
        return []
    facts = numeric.value
    clues = []
    if 0 < facts.negative <= RARE_NEGATIVE * facts.count:
        clues.append(
            Clue(
                code="rare_negative",
                column_ids=[column.id],
                params={
                    "count": facts.negative,
                    "of": facts.count,
                    "minimum": facts.min,
                },
            )
        )
    median = column.view.numeric.median if column.view.numeric else None
    if (
        column.profile.classification.type in MEASURE_TYPES
        and median is not None
        and median > 0
        and facts.max >= EXTREME_RATIO * median
    ):
        clues.append(
            Clue(
                code="extreme_high",
                column_ids=[column.id],
                params={
                    "maximum": facts.max,
                    "median": median,
                    "times": int(facts.max // median),
                },
            )
        )
    return clues


def _together(columns: Sequence[_Column], rows: int) -> list[Clue]:
    """The columns that lack a value for the same number of records. An equal count is
    no proof that the records are the same, so the words say "probably"."""
    groups: dict[int, list[str]] = {}
    for column in columns:
        missing = column.profile.missing_count
        if max(TOGETHER_COUNT, TOGETHER_SHARE * rows) <= missing < rows:
            groups.setdefault(missing, []).append(column.id)
    return [
        Clue(code="empty_together", column_ids=ids, params={"count": missing})
        for missing, ids in sorted(groups.items(), reverse=True)
        if len(ids) > 1
    ]


def build_clues(columns: Sequence[_Column], rows: int) -> list[Clue]:
    """The clues: the first of each code, then the further ones of each code in turn,
    by position of the column, so that the ones shown first cover every kind."""
    shown = [column for column in columns if not _withheld(column.profile)]
    clues: list[Clue] = []
    for column in shown:
        found = _placeholder(column)
        if found is not None:
            clues.append(
                Clue(
                    code="placeholder_date",
                    column_ids=[column.id],
                    params=_placeholder_params(found),
                )
            )
    numbers = [clue for column in shown for clue in _number_clues(column)]
    clues += [clue for clue in numbers if clue.code == "rare_negative"]
    clues += [clue for clue in numbers if clue.code == "extreme_high"]
    clues += [clue for column in shown if (clue := _near_clue(column))]
    clues += _together(columns, rows)
    empty = [column.id for column in columns if MOSTLY_EMPTY <= column.missing < 1]
    if empty:
        clues.append(
            Clue(code="mostly_empty", column_ids=empty, params={"count": len(empty)})
        )
    place: Counter[str] = Counter()
    ranked = []
    for clue in clues:
        place[clue.code] += 1
        ranked.append((place[clue.code], clue))
    return [clue for _, clue in sorted(ranked, key=lambda item: item[0])]


# Priorities -------------------------------------------------------------------


def _date_evidence(ids: Sequence[str], columns: dict[str, _Column]) -> str:
    """The day-month order of the dates that can only be read one way, over the columns
    with ambiguous ones: ``DMY``, ``MDY``, ``both`` or ``none``."""
    orders: set[str] = set()
    for column_id in ids:
        column = columns.get(column_id)
        summary = column.profile.summary if column else None
        if summary is not None and summary.finding_details.dates is not None:
            orders |= {
                reading.order
                for reading in summary.finding_details.dates.readings
                if reading.count
            }
    if not orders:
        return "none"
    return orders.pop() if len(orders) == 1 else "both"


def _priority(signal: Signal, columns: dict[str, _Column]) -> Priority:
    ids = [item.field_id for item in signal.columns]
    params: dict[str, GuideParam] = {}
    if signal.code == "temporal.ambiguous_date":
        params["order"] = _date_evidence(ids, columns)
    elif signal.code == "identifier.repetition":
        copies = [
            column_id
            for column_id in ids
            if column_id in columns
            and _key(columns[column_id].profile) == "unique_after_row_deduplication"
        ]
        if copies:
            params["from_copies"] = copies
    share = _share(signal.total, signal.population) if signal.population else None
    level = ISSUE_LEVELS.get(signal.code, "check")
    if signal.code == "identifier.repetition" and (share or 0) >= OFTEN_REPEATED:
        level = "check"
        params["often"] = 1
    return Priority(
        code=signal.code,
        cls=signal.cls,
        level="fix" if signal.cls == "error" else level,
        total=signal.total,
        unit=signal.unit,
        lower_bound=signal.lower_bound,
        share=share,
        column_ids=ids,
        params=params,
    )


def build_priorities(
    dataset: DatasetProfile, columns: Sequence[_Column]
) -> list[Priority]:
    """The findings and the duplicate records in the order to look at them: by level,
    then the largest share of the values, then the largest count."""
    by_id = {column.id: column for column in columns}
    signals = dataset.table.signals.shown if dataset.table else []
    items = [_priority(signal, by_id) for signal in signals]
    copies = dataset.summary.duplicate_row_count
    if copies:
        items.append(
            Priority(
                code="records.duplicates",
                cls="issue",
                level="decide",
                total=copies,
                unit="records",
                lower_bound=dataset.summary.duplicate_row_status == "limited",
                share=_share(copies, dataset.summary.row_count),
            )
        )
    return sorted(
        items,
        key=lambda item: (
            LEVELS.index(item.level),
            -(item.share or 0.0),
            -item.total,
            item.code,
            item.unit,
        ),
    )


# Summary ----------------------------------------------------------------------


def _completeness(
    dataset: DatasetProfile, columns: Sequence[_Column]
) -> BriefItem | None:
    overview = dataset.understand.overview if dataset.understand else None
    if overview is None or overview.completeness is None:
        return None
    if not overview.missing_cells:
        return BriefItem(code="complete")
    ranked = sorted(
        (column for column in columns if column.profile.missing_count),
        key=lambda column: (-column.profile.missing_count, column.profile.position),
    )
    total = sum(column.profile.missing_count for column in ranked)
    held = 0
    carriers: list[str] = []
    for column in ranked:
        carriers.append(column.id)
        held += column.profile.missing_count
        if held >= CARRIER_SHARE * total:
            break
    params: dict[str, GuideParam] = {"completeness": overview.completeness}
    others = [column.missing for column in columns if column.id not in carriers]
    if carriers and len(carriers) <= MAX_CARRIERS and 3 * len(carriers) <= len(columns):
        params |= {
            "share": _share(held, total),
            "others": len(others),
            # The least filled of the other columns: a promise that holds for each.
            "others_filled": round(1 - max(others), 6),
        }
        return BriefItem(
            code="completeness_concentrated", column_ids=carriers, params=params
        )
    params |= {"columns": len(ranked), "of": len(columns)}
    return BriefItem(code="completeness_spread", params=params)


def _time_span(
    dataset: DatasetProfile, columns: dict[str, _Column]
) -> BriefItem | None:
    highlights = dataset.understand.highlights.items if dataset.understand else []
    item = next((item for item in highlights if item.code == "temporal_coverage"), None)
    if item is None or _withheld(columns[item.column_ids[0]].profile):
        return None
    params: dict[str, GuideParam] = {
        name: item.params[name]
        for name in ("minimum", "maximum", "years", "days")
        if name in item.params
    }
    found = _placeholder(columns[item.column_ids[0]])
    if found is not None:
        # The end that is a placeholder is told by the last or first real year.
        params["placeholder"] = found.end
        params["next_year"] = found.next_year
    return BriefItem(code="time_span", column_ids=item.column_ids[:1], params=params)


def build_brief(
    dataset: DatasetProfile, columns: Sequence[_Column], priorities: Sequence[Priority]
) -> list[BriefItem]:
    """The summary of the dataset, from what it is to where to start."""
    understand, table = dataset.understand, dataset.table
    if understand is None or table is None:
        return []
    items: list[BriefItem | None] = [
        BriefItem(
            code="contents",
            params={
                "records": dataset.summary.row_count,
                "columns": dataset.summary.column_count,
            },
        )
    ]
    key = next((column for column in columns if _key(column.profile)), None)
    if key is not None:
        items.append(
            BriefItem(
                code="record_key",
                column_ids=[key.id],
                params={"interpretation": _key(key.profile) or ""},
            )
        )
    families = understand.composition.families
    if families:
        items.append(
            BriefItem(
                code="families",
                params={
                    "families": [item.family for item in families[:BRIEF_FAMILIES]],
                    "counts": [str(item.count) for item in families[:BRIEF_FAMILIES]],
                    "more": sum(item.count for item in families[BRIEF_FAMILIES:]),
                },
            )
        )
    items.append(_time_span(dataset, {column.id: column for column in columns}))
    items.append(_completeness(dataset, columns))
    if (
        dataset.summary.duplicate_row_count is not None
        and dataset.summary.row_count > 1
    ):
        items.append(
            BriefItem(
                code="duplicates",
                params={
                    "count": dataset.summary.duplicate_row_count,
                    "status": dataset.summary.duplicate_row_status,
                },
            )
        )
    relations = dataset.relations
    if relations is not None and relations.equivalence_classes:
        classes = relations.equivalence_classes
        items.append(
            BriefItem(
                code="repeated_information",
                column_ids=classes[0].member_column_ids,
                # Every member beyond the first repeats what the first says.
                params={
                    "count": sum(len(item.member_column_ids) - 1 for item in classes)
                },
            )
        )
    quality = table.quality
    items.append(
        BriefItem(
            code="quality",
            params={
                "affected": quality.with_errors + quality.with_issues,
                "with_errors": quality.with_errors,
                "of": quality.columns,
                "incomplete": table.signals.incomplete_columns,
            },
        )
    )
    if priorities:
        first = priorities[0]
        items.append(
            BriefItem(
                code="start_with",
                column_ids=first.column_ids,
                params={
                    "finding": first.code,
                    "unit": first.unit,
                    "total": first.total,
                    "accuracy": "lower_bound" if first.lower_bound else "exact",
                },
            )
        )
    return [item for item in items if item is not None]


# Sections ---------------------------------------------------------------------


def _structure_section(dataset: DatasetProfile) -> SectionReading | None:
    if dataset.structure is None:
        return None
    fields = [f for f in dataset.structure.fields if f.absent_count is not None]
    if not fields:
        return None
    return SectionReading(
        section="structure",
        code="structure_optional",
        params={
            "optional": sum(bool(field.absent_count) for field in fields),
            "of": len(fields),
        },
    )


def _relation_section(dataset: DatasetProfile) -> SectionReading | None:
    relations = dataset.relations
    if relations is None or not relations.available:
        return None
    primary = [
        table
        for table in relations.categorical
        if table.tier == "primary" and table.relation_kind != "equivalence"
    ]
    return SectionReading(
        section="relationships",
        code="relationships_found",
        params={
            "same": len(relations.equivalence_classes),
            "exact": sum(table.purity_forward == 1.0 for table in primary),
            "tendencies": sum(table.purity_forward != 1.0 for table in primary),
            "correlations": relations.summary.primary_correlation_count,
        },
    )


def _quality_sections(
    dataset: DatasetProfile, view: DatasetView
) -> list[SectionReading]:
    found = []
    if dataset.table is not None:
        quality = dataset.table.quality
        found.append(
            SectionReading(
                section="column-quality",
                code="column_quality_clear",
                params={"clear": quality.no_finding, "of": quality.columns},
            )
        )
    if view.quality.items:
        remarks = sum(
            item.observation.status == "informational" for item in view.quality.items
        )
        found.append(
            SectionReading(
                section="observations",
                code="observations_mix",
                params={"remarks": remarks, "of": len(view.quality.items)},
            )
        )
    return found


def _type_sections(
    dataset: DatasetProfile,
    columns: Sequence[_Column],
    readings: Sequence[ColumnReading],
) -> list[SectionReading]:
    """The sections of the Detailed analysis that read one type of column."""
    found = []
    numbers = sum(column.view.numeric is not None for column in columns)
    if numbers:
        pulled = [
            reading.column_id
            for reading in readings
            if any(n.code in ("average_above", "average_below") for n in reading.notes)
        ]
        found.append(
            SectionReading(
                section="numeric",
                code="numeric_average",
                column_ids=pulled,
                params={"count": len(pulled), "of": numbers},
            )
        )
    dates = dataset.date_summary
    if dates is not None and dates.present_count:
        found.append(
            SectionReading(
                section="dates",
                code="dates_clear",
                params={
                    "clear": _share(dates.valid_count, dates.present_count),
                    "ambiguous": dates.ambiguous_count,
                },
            )
        )
    texts = [
        (column.id, column.view.string_profile)
        for column in columns
        if column.view.string_profile is not None
    ]
    if texts:
        fixed = [name for name, profile in texts if profile.fixed_length is not None]
        found.append(
            SectionReading(
                section="strings",
                code="strings_fixed",
                column_ids=fixed,
                params={"count": len(fixed), "of": len(texts)},
            )
        )
    if any(column.profile.detectors for column in columns):
        known = [
            column.id
            for column in columns
            if column.profile.classification.family
            in ("contact", "geographic", "web_network", "temporal")
        ]
        found.append(
            SectionReading(
                section="detectors",
                code="detectors_kinds",
                column_ids=known,
                params={"count": len(known), "of": len(columns)},
            )
        )
    shaped = [column for column in columns if column.view.patterns.status == "complete"]
    if shaped:
        single = [
            column.id
            for column in shaped
            if len(column.view.patterns.rows) == 1
            and not column.view.patterns.outside_distinct
        ]
        found.append(
            SectionReading(
                section="patterns",
                code="patterns_single",
                column_ids=single,
                params={"count": len(single), "of": len(shaped)},
            )
        )
    return found


def build_sections(
    dataset: DatasetProfile,
    view: DatasetView,
    columns: Sequence[_Column],
    readings: Sequence[ColumnReading],
) -> list[SectionReading]:
    """One conclusion per section that has something to say about this dataset."""
    uses = Counter(reading.use for reading in readings)
    normalized = [column.normalization for column in dataset.columns]
    found: list[SectionReading | None] = [
        SectionReading(
            section="summary",
            code="summary_roles",
            params={
                "group": uses["group"],
                "measure": uses["measure"],
                "date": uses["time"],
                "find": uses["identify"],
            },
        ),
        *_quality_sections(dataset, view),
        _structure_section(dataset),
        SectionReading(
            section="transformations",
            code="transformations_effect",
            params={
                "cells": dataset.summary.trim_count
                + dataset.summary.collapse_internal_whitespace_count,
                "columns": sum(
                    bool(item.trim_count or item.collapse_internal_whitespace_count)
                    for item in normalized
                ),
            },
        ),
        *_type_sections(dataset, columns, readings),
        _relation_section(dataset),
    ]
    insights = dataset.insights_summary
    if insights is not None and insights.available:
        items = [*insights.dataset_items, *insights.column_items]
        found.append(
            SectionReading(
                section="insights",
                code="insights_notable",
                params={
                    "notable": sum(item.metric_value > 0 for item in items),
                    "of": len(items),
                },
            )
        )
    medians = [
        column.id
        for column in columns
        if isinstance(column.view.deep.histogram, BinnedHistogram)
        and column.view.numeric is not None
        and column.view.numeric.median is not None
    ]
    if medians:
        found.append(
            SectionReading(
                section="second-pass", code="second_pass_medians", column_ids=medians
            )
        )
    if view.limits.items:
        touched = {item.column_id for item in view.limits.items if item.column_id}
        found.append(
            SectionReading(
                section="limits",
                code="limits_effect",
                params={"count": len(view.limits.items), "columns": len(touched)},
            )
        )
    return [item for item in found if item is not None]


def build_guide(dataset: DatasetProfile, view: DatasetView) -> DatasetGuide:
    """The ``guide`` member of ``dataset``, whose summaries, relations, insights and
    ``understand`` member are already filled."""
    columns = sorted(
        (
            _Column(profile, column)
            for profile, column in zip(dataset.columns, view.columns, strict=True)
        ),
        key=lambda column: column.profile.position,
    )
    readings = [column_reading(column) for column in columns]
    priorities = build_priorities(dataset, columns)
    clues = build_clues(columns, dataset.summary.row_count)
    return DatasetGuide(
        rule_version=RULE_VERSION,
        brief=build_brief(dataset, columns, priorities),
        columns=readings,
        uses=build_uses(readings),
        themes=build_themes(dataset),
        priorities=priorities,
        shown_priorities=SHOWN_PRIORITIES,
        clues=clues[:MAX_CLUES],
        shown_clues=SHOWN_CLUES,
        more_clues=max(0, len(clues) - MAX_CLUES),
        sections=build_sections(dataset, view, columns, readings),
    )
