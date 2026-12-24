# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The words and rows that print the identifier uniqueness of a column and of a dataset.

Reads the stored ``identifier_uniqueness`` member only (contract identifier-uniqueness.md 8):
it decides nothing, the case A to E comes from its codes. The models are never serialized.
"""

from __future__ import annotations

from typing import Literal

from tabalyst.i18n import gettext, ngettext, num
from tabalyst.identifier_uniqueness.models import IdentifierUniqueness
from tabalyst.identifier_uniqueness.near_unique import (
    ABSOLUTE_CAP,
    MIN_POPULATION,
    RELATIVE_DIVISOR,
)
from tabalyst.report_labels import (
    UNIQUENESS_ACCURACY,
    UNIQUENESS_CARDINALITY_SOURCES,
    UNIQUENESS_CASES,
    UNIQUENESS_IDENTITIES,
    UNIQUENESS_MISSING_SOURCES,
    UNIQUENESS_NEAR_BOUNDS,
    UNIQUENESS_NEAR_CAVEAT,
    UNIQUENESS_NEAR_TITLES,
    UNIQUENESS_NEAR_TOO_SMALL,
    UNIQUENESS_ORIGINS,
    UNIQUENESS_PROOF_SOURCES,
    UNIQUENESS_REASONS,
    UNIQUENESS_REJECTIONS,
    UNIQUENESS_STATUS_WORDS,
    UNIQUENESS_TITLES,
)
from tabalyst.report_views import ColumnView
from tabalyst.result_model import ResultModel

Case = Literal["A", "B", "C", "D", "E"]


class UniquenessRow(ResultModel):
    """A figure of the block; ``None`` is printed as not established, never as 0."""

    label: str
    figure: int | None


class UniquenessNear(ResultModel):
    """The non-binding near-unique reading under the figures of case C."""

    signal: str
    title: str
    text: str
    caveat: str | None


class UniquenessView(ResultModel):
    """The block of a column page and the short line of the Summary."""

    case: Case
    title: str
    text: str
    # The qualification the Summary prints; ``None`` unless the rule concluded.
    short: str | None
    status: str
    status_word: str
    caveat: str | None
    rows: list[UniquenessRow]
    near: UniquenessNear | None
    evidence: list[str]
    rejected: list[str]


class UniquenessSettings(ResultModel):
    """What the Analysis settings say of the uniqueness of a dataset's identifiers."""

    rule_version: int
    columns: int
    lines: list[str]


def _n(value: int) -> str:
    return num(value)


def _and_chain(items: list[str]) -> str:
    """``a``, ``a and b``, ``a and b and c``."""
    text = items[0]
    for item in items[1:]:
        text = gettext("{head} and {last}").format(head=text, last=item)
    return text


def uniqueness_case(item: IdentifierUniqueness) -> Case:
    """The case A to E of the specification 11.2 for a stored object.

    A column that lacks a value is case E whatever the rule concluded among the records that have
    one: the figures are printed with it (lot 10)."""
    if item.reason == "missing_ids":
        return "E"
    if item.interpretation == "raw_unique":
        return "A"
    if item.interpretation == "unique_after_row_deduplication":
        return "B"
    if item.interpretation == "repeated_between_distinct_records":
        return "C"
    return "D"


def _text(case: Case, item: IdentifierUniqueness) -> str:
    scope, why = item.scope, item.explanation
    if case == "A":
        return gettext("Unique across all {count} source records. No missing IDs.").format(
            count=_n(scope.source_records)
        )
    if case == "B":
        copies = why.duplicate_row_extra_copies or 0
        distinct = scope.distinct_records or 0
        return ngettext(
            "{count} repeated ID occurrence is fully explained by {count} exact duplicate "
            "row. No ID conflicts remain among {distinct} distinct records.",
            "{count} repeated ID occurrences are fully explained by {count} exact duplicate "
            "rows. No ID conflicts remain among {distinct} distinct records.",
            copies,
        ).format(count=_n(copies), distinct=_n(distinct))
    if case == "C":
        explained = why.id_repetitions_explained or 0
        residual = why.id_repetitions_residual or 0
        total = explained + residual
        return ngettext(
            "{count} repetition: {explained} explained by exact duplicate rows, "
            "{residual} remain between distinct records.",
            "{count} repetitions: {explained} explained by exact duplicate rows, "
            "{residual} remain between distinct records.",
            total,
        ).format(count=_n(total), explained=_n(explained), residual=_n(residual))
    if case == "E":
        return _missing_text(item)
    if item.status == "failed":
        return gettext(
            "The measures of this column contradict each other. "
            "No conclusion about uniqueness after deduplication."
        )
    return gettext(
        "The exact number of distinct IDs or duplicate rows is unavailable. "
        "No conclusion about uniqueness after deduplication."
    )


def _missing_text(item: IdentifierUniqueness) -> str:
    """Case E: the records without an ID, and, when the copies were counted, what is left of the
    repetitions among the rows that have one (cahier 5.4)."""
    scope, why = item.scope, item.explanation
    base = gettext(
        "Uniqueness after deduplication cannot be established: some records have no ID."
    )
    if item.interpretation not in ("unique_among_present_ids", "repeated_between_distinct_records"):
        return base
    copies = why.id_repetitions_explained or 0
    residual = why.id_repetitions_residual or 0
    present = scope.eligible_id_values
    rows = present - copies
    sentences = [
        ngettext(
            "{count} record has no ID.",
            "{count} records have no ID.",
            scope.missing_id_positions,
        ).format(count=_n(scope.missing_id_positions)),
        ngettext(
            "Among the {count} record that has one,",
            "Among the {count} records that have one,",
            present,
        ).format(count=_n(present))
        + " "
        + ngettext(
            "{count} is an exact copy of a row.",
            "{count} are exact copies of rows.",
            copies,
        ).format(count=_n(copies)),
    ]
    if residual == 0:
        sentences.append(
            gettext("No ID repeats between the {rows} distinct rows that have one.").format(
                rows=_n(rows)
            )
        )
    else:
        sentences.append(
            ngettext(
                "{count} ID repetition remains between the {rows} distinct rows that have one.",
                "{count} ID repetitions remain between the {rows} distinct rows that have one.",
                residual,
            ).format(count=_n(residual), rows=_n(rows))
        )
    return " ".join(sentences)


def _short(case: Case, item: IdentifierUniqueness) -> str | None:
    if item.status != "complete":
        return None
    if case in ("A", "B"):
        return gettext(UNIQUENESS_TITLES[UNIQUENESS_CASES[case]])
    if case == "C":
        residual = item.explanation.id_repetitions_residual or 0
        return ngettext(
            "{count} ID repetition remains between distinct records",
            "{count} ID repetitions remain between distinct records",
            residual,
        ).format(count=_n(residual))
    return None


def _near(item: IdentifierUniqueness) -> UniquenessNear | None:
    """The near-unique reading, which only the case C stores (contract 14)."""
    near = item.near_unique
    if near is None:
        return None
    count = near.residual_repetitions
    records = _n(near.distinct_records)
    if near.signal == "population_too_small":
        text = ngettext(
            "{count} repetition among {records} distinct records: {reason}",
            "{count} repetitions among {records} distinct records: {reason}",
            count,
        ).format(
            count=_n(count),
            records=records,
            reason=gettext(UNIQUENESS_NEAR_TOO_SMALL).format(minimum=_n(MIN_POPULATION)),
        )
        caveat = None
    else:
        bound = (
            gettext(UNIQUENESS_NEAR_BOUNDS[near.limiting_bound]).format(
                divisor=_n(RELATIVE_DIVISOR), cap=_n(ABSOLUTE_CAP)
            )
            if near.limiting_bound
            else ""
        )
        if near.signal == "near_unique":
            sentence = ngettext(
                "{count} repetition among {records} distinct records, within the tolerance "
                "of {tolerance} (set by {bound}).",
                "{count} repetitions among {records} distinct records, within the tolerance "
                "of {tolerance} (set by {bound}).",
                count,
            )
        else:
            sentence = ngettext(
                "{count} repetition among {records} distinct records, above the tolerance "
                "of {tolerance} (set by {bound}).",
                "{count} repetitions among {records} distinct records, above the tolerance "
                "of {tolerance} (set by {bound}).",
                count,
            )
        text = sentence.format(
            count=_n(count), records=records, tolerance=_n(near.tolerance), bound=bound
        )
        caveat = gettext(UNIQUENESS_NEAR_CAVEAT)
    return UniquenessNear(
        signal=near.signal,
        title=gettext(UNIQUENESS_NEAR_TITLES[near.signal]),
        text=text,
        caveat=caveat,
    )


def _evidence(item: IdentifierUniqueness) -> list[str]:
    lines = []
    cardinality = item.evidence.id_cardinality
    if cardinality:
        lines.append(
            gettext("Distinct IDs: {accuracy}, from {source}, {domain} values.").format(
                accuracy=gettext(UNIQUENESS_ACCURACY[cardinality.accuracy]),
                source=gettext(UNIQUENESS_CARDINALITY_SOURCES[cardinality.source]),
                domain=cardinality.domain,
            )
        )
    counted = item.evidence.missing_id_copies
    rows = item.evidence.duplicate_rows
    if rows:
        line = gettext("Duplicate rows: {accuracy}, from {source}, comparing {identity}.").format(
            accuracy=gettext(UNIQUENESS_ACCURACY[rows.accuracy]),
            source=gettext(UNIQUENESS_PROOF_SOURCES[rows.source]),
            identity=gettext(UNIQUENESS_IDENTITIES[rows.identity]),
        )
        if rows.report:
            line += " " + gettext("Report {name}, {origin}.").format(
                name=rows.report.name,
                origin=gettext(UNIQUENESS_ORIGINS[rows.report.origin]),
            )
        lines.append(line)
    if counted:
        lines.append(
            gettext(
                "Copies of rows without an ID: {accuracy}, from {source}, comparing {identity}."
            ).format(
                accuracy=gettext(UNIQUENESS_ACCURACY[counted.accuracy]),
                source=gettext(UNIQUENESS_MISSING_SOURCES[counted.source]),
                identity=gettext(UNIQUENESS_IDENTITIES[counted.identity]),
            )
        )
    return lines


def _rejected(item: IdentifierUniqueness) -> list[str]:
    return [
        gettext("A Dedup report was not used: {reason}.").format(
            reason=gettext(UNIQUENESS_REJECTIONS[proof.reason])
        )
        for proof in item.evidence.rejected
    ]


def uniqueness_view(item: IdentifierUniqueness | None) -> UniquenessView | None:
    """The block of one column, from its stored object; ``None`` outside identifiers."""
    if item is None:
        return None
    case = uniqueness_case(item)
    scope, why = item.scope, item.explanation
    caveat = None
    if item.status != "complete" and item.reason:
        counted = item.reason == "missing_ids" and item.explanation.id_repetitions_residual is not None
        caveat = gettext(
            UNIQUENESS_REASONS["missing_ids_counted" if counted else item.reason]
        )
    failed = item.status == "failed"
    return UniquenessView(
        case=case,
        title=gettext(UNIQUENESS_TITLES[UNIQUENESS_CASES[case]]),
        text=_text(case, item),
        short=_short(case, item),
        status=item.status,
        status_word=gettext(UNIQUENESS_STATUS_WORDS[item.status]),
        caveat=caveat,
        rows=[]
        if failed
        else [
            UniquenessRow(label=gettext("Source records"), figure=scope.source_records),
            UniquenessRow(label=gettext("Distinct IDs"), figure=item.raw.id_distinct),
            UniquenessRow(
                label=gettext("Repeated ID occurrences, all rows"),
                figure=item.raw.id_redundant,
            ),
            UniquenessRow(
                label=gettext("Explained by exact duplicate rows"),
                figure=why.id_repetitions_explained,
            ),
            *(
                [
                    UniquenessRow(
                        label=gettext("Copies of rows without an ID"),
                        figure=why.duplicate_row_extra_copies_without_id,
                    )
                ]
                if why.duplicate_row_extra_copies_without_id is not None
                else []
            ),
            UniquenessRow(label=gettext("Distinct rows"), figure=scope.distinct_records),
            UniquenessRow(
                label=gettext("Left between distinct records"),
                figure=why.id_repetitions_residual,
            ),
        ],
        near=_near(item),
        evidence=_evidence(item),
        rejected=_rejected(item),
    )


def page_type_name(view: UniquenessView | None) -> str | None:
    """The type name of an identifier whose uniqueness was assessed, so that the page never
    says Unique ID of a column with exact row copies (contract 8, language rule); ``None``
    leaves the usual name."""
    if view is None or view.case not in ("A", "B", "C"):
        return None
    return view.title if view.case in ("A", "B") else gettext("ID")


def uniqueness_settings(columns: list[ColumnView]) -> UniquenessSettings | None:
    """The proofs behind the uniqueness of the identifier columns of a dataset, as the
    Analysis settings print them; ``None`` when no column has one."""
    items = [
        c.summary.identifier_uniqueness
        for c in columns
        if c.summary is not None and c.summary.identifier_uniqueness is not None
    ]
    if not items:
        return None
    lines = []
    sources = {
        i.evidence.duplicate_rows.source
        for i in items
        if i.evidence.duplicate_rows and i.evidence.duplicate_rows.accuracy == "exact"
    }
    if sources:
        lines.append(
            gettext("Exact duplicate rows read from {sources}.").format(
                sources=_and_chain(
                    sorted(gettext(UNIQUENESS_PROOF_SOURCES[source]) for source in sources)
                )
            )
        )
    elif not all(i.interpretation == "raw_unique" for i in items):
        lines.append(gettext("No exact count of duplicate rows was available."))
    reports = {
        (r.name, r.origin)
        for i in items
        if i.evidence.duplicate_rows and (r := i.evidence.duplicate_rows.report)
    }
    lines += [
        gettext("Dedup report {name}, {origin}.").format(
            name=name, origin=gettext(UNIQUENESS_ORIGINS[origin])
        )
        for name, origin in sorted(reports)
    ]
    refused = sorted({p.reason for i in items for p in i.evidence.rejected})
    lines += [
        gettext("A Dedup report was not used: {reason}.").format(
            reason=gettext(UNIQUENESS_REJECTIONS[r])
        )
        for r in refused
    ]
    models = sorted({i.near_unique.model_version for i in items if i.near_unique})
    if models:
        lines.append(
            gettext("Near-unique reading, model version {models}.").format(
                models=_and_chain([str(model) for model in models])
            )
        )
    if any(i.evidence.missing_id_copies for i in items):
        lines.append(gettext("Copies of the rows without an ID counted by the second pass."))
    lines.append(gettext("The qualification reads no data and does not run Dedup."))
    return UniquenessSettings(
        rule_version=items[0].rule_version, columns=len(items), lines=lines
    )
