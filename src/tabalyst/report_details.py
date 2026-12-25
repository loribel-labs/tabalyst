# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Details of a column: representative values and complementary measures.

Built with the Report from the column view (contract summary-table.md 7.2, 20) and
stored in the column summary. Every value of the source goes through the exposure
of the column, here again whatever the document holds.
"""

from __future__ import annotations

from collections.abc import Mapping

from tabalyst.i18n import gettext, ngettext, num
from tabalyst.report_labels import (
    DETAILS_MEASURES,
    DETAILS_NOTES,
    format_number,
)
from tabalyst.report_views import ColumnView
from tabalyst.scanner.exposure import ExposureGate, ExposureMode
from tabalyst.summary_models import (
    ColumnValues,
    DetailExample,
    DetailMeasure,
    Details,
    DetailsAccuracy,
    DetailsState,
)

# Detector keys listed at most (domains, area codes): a short reading aid.
KEYS_LISTED = 5
STATES: dict[ExposureMode, DetailsState] = {"show": "shown", "mask": "masked", "hide": "hidden"}
SHAPED_TYPES = ("email", "phone", "postal_code", "url", "ip_address", "uuid")


def details_link(
    column_links: Mapping[tuple[str, str], str] | None, dataset_id: str, column_id: str
) -> str | None:
    """The page of a column, or ``None`` when ``--details`` did not write it
    (CA-28: no link to a missing page)."""
    if not column_links:
        return None
    return column_links.get((dataset_id, column_id)) or None


def _gate(column: ColumnView) -> ExposureGate:
    mode: ExposureMode = column.exposure or "show"
    return ExposureGate(mode)


def _examples(column: ColumnView, gate: ExposureGate) -> list[DetailExample]:
    """The first values of the profile, as many as the cell of the old table
    showed, through the gate (masks merged, nothing when hidden)."""
    taken = column.value_profile.values[: len(column.examples)]
    present = column.field.values.count
    cut = {item.value for item in taken if item.truncated}
    kept = gate.counts((item.value, item.count) for item in taken)
    return [
        DetailExample(
            value=value,
            count=count,
            share=count / present if present else None,
            truncated=value in cut,
        )
        for value, count in kept.items()
    ]


def exposed_values(column: ColumnView) -> ColumnValues:
    """The examples and the values of ``column.value_profile`` as the Columns and the
    Numeric tables may print them, through the exposure of the column.

    Runs when the Report is built, where the column still holds its raw values; the
    result is stored in the column summary and no page reads ``column.examples`` or
    ``column.value_profile`` (the document does not serialize them).
    """
    gate = _gate(column)
    counts = gate.counts((item.value, item.count) for item in column.value_profile.values)
    return ColumnValues(
        selection=column.value_profile.selection,
        sampled_distinct_count=column.value_profile.sampled_distinct_count,
        examples=gate.examples(list(column.examples)),
        values=list(counts.items()),
        cut=[
            exposed
            for item in column.value_profile.values
            if item.truncated and (exposed := gate.value(item.value)) is not None
        ],
    )


def exposed_evidence(column: ColumnView, values: list[str]) -> list[str]:
    """The examples of a detector outcome (matched, invalid...) through the exposure
    of the column, here again whatever the document holds (CA-19)."""
    return _gate(column).examples(list(values))


def details_withheld(column: ColumnView) -> bool:
    """Whether the free-form details of a detector stay off the column page: they may
    hold values of the source, so only a column shown as it is lists them."""
    return (column.exposure or "show") != "show"


def _measure(
    name: str,
    value: float | str,
    accuracy: DetailsAccuracy = "exact",
    label: str | None = None,
) -> DetailMeasure:
    return DetailMeasure(
        name=name,
        label=label or gettext(DETAILS_MEASURES[name]),
        value=value,
        accuracy=accuracy,
    )


def _text_measures(column: ColumnView) -> list[DetailMeasure]:
    profile = column.string_profile
    if profile is None:
        return []
    if profile.fixed_length is not None:
        return [_measure("fixed_length", profile.fixed_length)]
    return [
        _measure("minimum_length", profile.minimum_length),
        _measure("maximum_length", profile.maximum_length),
        _measure("mean_length", profile.mean_length),
    ]


def _temporal_measures(column: ColumnView) -> list[DetailMeasure]:
    profile = column.date_profile
    if profile is None:
        return []
    found = [
        _measure("format", item.count, label=item.format) for item in profile.formats
    ]
    if profile.resolved_ambiguous_order:
        found.append(_measure("resolved_order", profile.resolved_ambiguous_order))
    return found


def _keys(detector_details: Mapping[str, object]) -> list[DetailMeasure]:
    """The first keys the detector published (domains, area codes)."""
    block = detector_details.get("keys")
    if not isinstance(block, dict) or block.get("status") not in ("complete", "limited"):
        return []
    entries = block.get("keys")
    if not isinstance(entries, list):
        return []
    accuracy: DetailsAccuracy = (
        "exact" if block.get("status") == "complete" else "lower_bound"
    )
    return [
        _measure("key", int(entry["occurrences"]), accuracy, label=str(entry["key"]))
        for entry in entries[:KEYS_LISTED]
        if isinstance(entry, dict) and "key" in entry and "occurrences" in entry
    ]


def _shaped_measures(column: ColumnView, shown: bool) -> list[DetailMeasure]:
    kind = column.classification.type
    detector = next((item for item in column.detectors if item.id == kind), None)
    if detector is None:
        return []
    partial = detector.adaptive is not None or bool(
        detector.coverage and detector.coverage.not_tested
    )
    accuracy: DetailsAccuracy = "lower_bound" if partial else "exact"
    found = [_measure("matched_percent", detector.matched_percent, accuracy)]
    found.extend(
        _measure("format", item.count, accuracy, label=item.format)
        for item in detector.formats
    )
    # Keys are values of the source: listed only when the column is shown.
    if shown:
        found.extend(_keys(detector.details))
    return found


def _mixed_measures(column: ColumnView) -> list[DetailMeasure]:
    return [
        _measure("representation", count, label=name)
        for name, count in sorted(column.type_counts.items())
        if count
    ]


def _measures(column: ColumnView, shown: bool) -> list[DetailMeasure]:
    family = column.classification.family
    kind = column.classification.type
    if family == "numeric":
        stats = column.numeric
        return [] if stats is None else [_measure("mean", stats.mean)]
    if family == "temporal":
        return _temporal_measures(column)
    if family == "text":
        return _text_measures(column)
    if kind == "mixed":
        return _mixed_measures(column)
    if kind in SHAPED_TYPES:
        return _shaped_measures(column, shown)
    return []


def _distinct_total(column: ColumnView) -> tuple[int | None, DetailsAccuracy]:
    view = column.distinct
    if view.kind == "not_counted" or view.value is None:
        return None, "exact"
    return view.value, "exact" if view.kind == "exact" else "lower_bound"


def _listing_note(examples: int, total: int | None, accuracy: DetailsAccuracy) -> str:
    """Why the list is not the whole column, never worded as exhaustive."""
    if not examples:
        return gettext(DETAILS_NOTES["none"])
    sample = gettext(DETAILS_NOTES["sample"])
    if total is None:
        return sample
    if accuracy == "lower_bound":
        sentence = ngettext(
            "{count} value of at least {total} distinct values; {note}",
            "{count} values of at least {total} distinct values; {note}",
            examples,
        )
    else:
        sentence = ngettext(
            "{count} value of {total} distinct values; {note}",
            "{count} values of {total} distinct values; {note}",
            examples,
        )
    return sentence.format(count=num(examples), total=format_number(total), note=sample)


def printed_details(details: Details) -> Details:
    """The Details as a page prints them. The document holds its note and the names of its
    measures in English; they are written again from its counts and codes, in the language
    of the page (docs/dev/report/i18n.md 6)."""
    note = details.note
    if note is not None and details.state == "shown":
        note = _listing_note(len(details.examples), details.total, details.total_accuracy)
    elif note is not None:
        note = gettext(DETAILS_NOTES[details.state])
    measures = [
        measure.model_copy(
            update={
                "label": gettext(DETAILS_MEASURES[measure.name])
                if measure.name in DETAILS_MEASURES
                else measure.label
            }
        )
        for measure in details.measures
    ]
    return details.model_copy(update={"note": note, "measures": measures})


def details_for(column: ColumnView) -> Details:
    """The Details of a column. Alert examples are not here: they belong to the
    preview of the alert (RF-18)."""
    gate = _gate(column)
    state = STATES[gate.mode]
    examples = _examples(column, gate)
    total: int | None = None
    accuracy: DetailsAccuracy = "exact"
    exhaustive = False
    if state == "shown":
        total, accuracy = _distinct_total(column)
        exhaustive = (
            column.value_profile.selection == "complete"
            and accuracy == "exact"
            and total is not None
            and len(examples) == total
        )
        note = None if exhaustive else _listing_note(len(examples), total, accuracy)
    else:
        note = gettext(DETAILS_NOTES[state])
    return Details(
        state=state,
        examples=examples,
        exhaustive=exhaustive,
        total=total,
        total_accuracy=accuracy,
        note=note,
        measures=_measures(column, state == "shown"),
    )
