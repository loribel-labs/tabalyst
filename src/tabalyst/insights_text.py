# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Text dashboard and shared structural/pattern/form/crosstab views for Tabalyst Insights.

Pure: read from ``ReportProfile``, ``DatasetView`` and ``ColumnView`` alone
(``docs/dev/insights/design.md`` 4.7). Never reads a source file; enforces strict
``mask`` / ``hide`` exposure rules and pre-computes every chart figure in Python.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from tabalyst.i18n import N_, gettext, ngettext, num, word
from tabalyst.insights_numeric import MAX_DIMENSIONS, number
from tabalyst.models import ReportProfile
from tabalyst.report_codes import code_text
from tabalyst.report_insights import CLASS_WORDS, is_valid_forms_result
from tabalyst.report_labels import FEATURE_WORDS, TABLE_REASONS
from tabalyst.report_views import CharacterMapView, ColumnView, DatasetView
from tabalyst.scanner.models import LengthCount, StringLengths
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    CrosstabResult,
    DuplicateResult,
    DuplicatesLimited,
    FingerprintResult,
    FormsResult,
    FrequencyTable,
    LengthDistribution,
    PatternCounts,
    ResidualResult,
    TextBucket,
    TextProfileResult,
)

_HIDDEN = {"mask", "hide"}
TEXT_FAMILIES = frozenset({"text", "contact", "geographic", "web_network", "other"})
MAX_BAR_ITEMS = 30
MAX_TABLE_ROWS = 100
MAX_CROSSTABS = MAX_DIMENSIONS


# The states of the values a detector leaves out, as the page has always written them.
_RESIDUAL_STATES = {
    "other": N_("other"),
    "invalid": N_("invalid"),
    "not_matched": N_("not matched"),
}


def _share(part: float, whole: float, places: int = 1) -> str:
    return num(part / whole, f".{places}%") if whole else num(0, ".0%")


def _pct(part: float, whole: float, places: int = 2) -> float:
    return round(100 * part / whole, places) if whole else 0.0


def _bucket_label(bucket: TextBucket) -> str:
    if bucket.low == bucket.high:
        return num(bucket.low)
    return gettext("{low} to {high}").format(low=num(bucket.low), high=num(bucket.high))


def _digit_label(index: int) -> str:
    if index == 0:
        return gettext("0% (none)")
    if index == 1:
        return gettext("up to 10%")
    return gettext("{low} to {high}").format(
        low=num((index - 1) / 10, ".0%"), high=num(index / 10, ".0%")
    )


# --- Shared structural & relational views (reused by insights_identifiers) ----------------


@dataclass(frozen=True, slots=True)
class LengthRow:
    """One length entry of an accessible length distribution table."""

    length: int
    count: str
    share: str
    cumulative: str


@dataclass(frozen=True, slots=True)
class LengthsView:
    """Length distribution metrics and rows."""

    count: int
    min_length: int
    max_length: int
    mean_length: str
    median_length: str
    fixed: bool
    rows: list[LengthRow]
    more: int


@dataclass(frozen=True, slots=True)
class PatternRowView:
    """One pattern row in an accessible patterns table."""

    render: str
    family: str
    occurrences: str
    share_occ: str
    distinct: str
    share_dist: str


@dataclass(frozen=True, slots=True)
class PatternsView:
    """Validated or inferred pattern summary and rows."""

    source: str
    total_values: int
    matched: int
    outside: int
    excluded: int
    has_distinct: bool
    rows: list[PatternRowView]
    notes: list[str]


@dataclass(frozen=True, slots=True)
class ResidualItemRow:
    """One listed residual value."""

    value: str
    count: str
    share: str
    first_record: str


@dataclass(frozen=True, slots=True)
class ResidualTableView:
    """One residual table (pattern or detector state)."""

    title: str
    occurrences: str
    distinct: str
    complete: bool
    untracked: int
    too_long: int
    truncated: bool
    reasons: list[tuple[str, str]]
    rows: list[ResidualItemRow]


@dataclass(frozen=True, slots=True)
class ResidualsView:
    """All residual tables and replayed detector coverage for a column."""

    values: int
    tables: list[ResidualTableView]
    detectors: list[tuple[str, str, str, str, str, str]]


@dataclass(frozen=True, slots=True)
class FormRowView:
    """One mask or detector class count."""

    form: str
    count: str
    share: str


@dataclass(frozen=True, slots=True)
class FormsView:
    """Validated sensitive forms (``mask`` exposure only)."""

    values: int
    forms: int
    complete: bool
    untracked: int
    min_count: int
    other_forms: int
    other_values: str
    other_share: str
    masks: list[FormRowView]
    detector_label: str | None
    classes: list[FormRowView]
    class_other: str
    class_unclassified: str


@dataclass(frozen=True, slots=True)
class DuplicateValueRow:
    """One repeated value row."""

    value: str
    count: str
    extra: str
    share: str
    first_record: str


@dataclass(frozen=True, slots=True)
class DuplicatesView:
    """Repeated value metrics and listed items."""

    limited: bool
    values: str
    distinct: str
    repeated_distinct: str
    redundant: str
    unique: bool
    complete: bool
    untracked: int
    truncated: bool
    rows: list[DuplicateValueRow]
    notes: list[str]


@dataclass(frozen=True, slots=True)
class CrosstabTableRow:
    """One category row of an accessible contingency table."""

    label: str
    rows: str
    classified: str
    coverage: str
    dominant: str
    purity: str
    counts: list[str]


@dataclass(frozen=True, slots=True)
class CrosstabView:
    """One ``category_crosstab`` pair formatted for HTML tables."""

    title: str
    category_display: str
    feature_label: str
    counted: int
    rows: int
    cramers_v: str
    corrected_v: str
    association_note: str
    purity_forward: str
    purity_reverse: str
    baseline: str
    left_out: list[tuple[str, str]]
    class_headers: list[str]
    table_rows: list[CrosstabTableRow]


def build_lengths_view(
    column: ColumnView, deep_lengths: LengthDistribution | None
) -> tuple[LengthsView | None, dict[str, object] | None]:
    """Build length distribution view and passive chart payload."""
    source: LengthDistribution | StringLengths | None = deep_lengths
    if source is None and column.field.string_lengths.status == "complete":
        source = column.field.string_lengths.value
    if source is None or source.count == 0 or not source.length_histogram:
        return None, None
    ordered: list[LengthCount] = sorted(source.length_histogram, key=lambda item: item.length)
    total = source.count
    cumulative = 0
    rows: list[LengthRow] = []
    bins: list[list[int | float]] = []
    for item in ordered:
        cumulative += item.count
        share_pct = _pct(item.count, total, 2)
        cum_pct = _pct(cumulative, total, 2)
        bins.append([item.length, item.count, share_pct, cum_pct])
        if len(rows) < MAX_TABLE_ROWS:
            rows.append(
                LengthRow(
                    length=item.length,
                    count=num(item.count),
                    share=_share(item.count, total, 2),
                    cumulative=_share(cumulative, total, 2),
                )
            )
    view = LengthsView(
        count=total,
        min_length=source.min_length,
        max_length=source.max_length,
        mean_length=number(float(source.mean_length)),
        median_length=number(float(source.median_length)),
        fixed=source.min_length == source.max_length,
        rows=rows,
        more=max(0, len(ordered) - len(rows)),
    )
    payload: dict[str, object] = {
        "count": total,
        "min": source.min_length,
        "max": source.max_length,
        "mean": round(float(source.mean_length), 2),
        "median": round(float(source.median_length), 2),
        "fixed": source.min_length == source.max_length,
        "bins": bins,
    }
    return view, payload


def build_patterns_view(
    column: ColumnView, deep_patterns: PatternCounts | None
) -> tuple[PatternsView | None, dict[str, object] | None]:
    """Build pattern coverage view and passive chart payload (exposure-safe)."""
    if column.exposure in _HIDDEN:
        return None, None
    family_keys = (
        {fam.id: fam.key for fam in column.patterns.families}
        if column.patterns.status == "complete"
        else {}
    )
    if deep_patterns is not None and deep_patterns.values > 0:
        total = deep_patterns.values
        excluded = sum(deep_patterns.excluded.model_dump().values())
        outside = deep_patterns.outside_patterns()
        flat: list[tuple[str, str, int, int, bool]] = []
        for fam in deep_patterns.families:
            fam_label = family_keys.get(fam.id, fam.id)
            for pat in fam.patterns:
                flat.append(
                    (
                        pat.render,
                        fam_label,
                        pat.occurrences,
                        pat.distinct.count,
                        pat.distinct.accuracy == "exact",
                    )
                )
        if not flat and outside == 0 and excluded == 0:
            return None, None
        flat.sort(key=lambda item: (-item[2], -item[3], item[0]))
        total_distinct = sum(item[3] for item in flat)
        rows = [
            PatternRowView(
                render=render,
                family=fam_label,
                occurrences=num(occ),
                share_occ=_share(occ, total),
                distinct=("" if exact else "≥ ") + num(dist),
                share_dist=_share(dist, total_distinct) if total_distinct else "-",
            )
            for render, fam_label, occ, dist, exact in flat[:MAX_TABLE_ROWS]
        ]
        chart_items = [
            {
                "label": render,
                "family": fam_label,
                "occ": occ,
                "dist": dist,
                "exact": exact,
                "share_occ": _pct(occ, total, 1),
                "kind": "pattern",
            }
            for render, fam_label, occ, dist, exact in flat[:MAX_BAR_ITEMS]
        ]
        if len(flat) > MAX_BAR_ITEMS:
            rest_occ = sum(item[2] for item in flat[MAX_BAR_ITEMS:])
            rest_dist = sum(item[3] for item in flat[MAX_BAR_ITEMS:])
            chart_items.append(
                {
                    # One text in English ("1 patterns"); French has two forms.
                    "label": ngettext(
                        "(other {count} patterns)",
                        "(other {count} patterns)",
                        len(flat) - MAX_BAR_ITEMS,
                    ).format(count=num(len(flat) - MAX_BAR_ITEMS)),
                    "family": "",
                    "occ": rest_occ,
                    "dist": rest_dist,
                    "exact": False,
                    "share_occ": _pct(rest_occ, total, 1),
                    "kind": "other",
                }
            )
        if outside > 0:
            chart_items.append(
                {
                    "label": gettext("(outside patterns)"),
                    "family": "",
                    "occ": outside,
                    "dist": 0,
                    "exact": True,
                    "share_occ": _pct(outside, total, 1),
                    "kind": "outside",
                }
            )
        if excluded > 0:
            chart_items.append(
                {
                    "label": gettext("(excluded)"),
                    "family": "",
                    "occ": excluded,
                    "dist": 0,
                    "exact": True,
                    "share_occ": _pct(excluded, total, 1),
                    "kind": "excluded",
                }
            )
        notes: list[str] = []
        if deep_patterns.computed_from == "samples":
            notes.append(gettext("Computed from complete distinct samples of the Scan."))
        if excluded:
            exc = deep_patterns.excluded
            parts = [
                label.format(count=num(count))
                for label, count in (
                    (gettext("{count} non-string"), exc.non_string),
                    (gettext("{count} too long"), exc.too_long),
                    (gettext("{count} too complex"), exc.too_complex),
                )
                if count
            ]
            if parts:
                notes.append(gettext("Excluded from pattern matching: {parts}.").format(parts=", ".join(parts)))
        view = PatternsView(
            source="second_pass",
            total_values=total,
            matched=deep_patterns.matched,
            outside=outside,
            excluded=excluded,
            has_distinct=True,
            rows=rows,
            notes=notes,
        )
        payload: dict[str, object] = {
            "total": total,
            "has_distinct": True,
            "items": chart_items,
        }
        return view, payload

    pv = column.patterns
    if pv.status == "complete" and pv.entry is not None and pv.rows:
        entry = pv.entry
        total_occ = entry.population.occurrences
        total_dist = entry.population.distinct
        flat_scan = [
            (p.render, fam.key, p.o, p.d, entry.population.complete)
            for fam in pv.families
            for p in fam.patterns
        ]
        flat_scan.sort(key=lambda item: (-item[2], -item[3], item[0]))
        rows = [
            PatternRowView(
                render=render,
                family=fam_key,
                occurrences=num(occ),
                share_occ=_share(occ, total_occ),
                distinct=num(dist),
                share_dist=_share(dist, total_dist),
            )
            for render, fam_key, occ, dist, _ in flat_scan[:MAX_TABLE_ROWS]
        ]
        outside_dist, outside_occ = entry.outside_patterns()
        chart_items = [
            {
                "label": render,
                "family": fam_key,
                "occ": occ,
                "dist": dist,
                "exact": exact,
                "share_occ": _pct(occ, total_occ, 1),
                "kind": "pattern",
            }
            for render, fam_key, occ, dist, exact in flat_scan[:MAX_BAR_ITEMS]
        ]
        if outside_occ > 0:
            chart_items.append(
                {
                    "label": gettext("(outside patterns)"),
                    "family": "",
                    "occ": outside_occ,
                    "dist": outside_dist,
                    "exact": entry.population.complete,
                    "share_occ": _pct(outside_occ, total_occ, 1),
                    "kind": "outside",
                }
            )
        notes = (
            [gettext("Counts come from all distinct values stored by the Scan.")]
            if entry.population.complete
            else [gettext("Counts come from the Scan's distinct value sample, not validated on the full source.")]
        )
        return (
            PatternsView(
                source="scan",
                total_values=total_occ,
                matched=max(0, total_occ - outside_occ),
                outside=outside_occ,
                excluded=0,
                has_distinct=True,
                rows=rows,
                notes=notes,
            ),
            {"total": total_occ, "has_distinct": True, "items": chart_items},
        )
    return None, None


def build_residuals_view(
    column: ColumnView, result: ResidualResult | None
) -> tuple[ResidualsView | None, dict[str, object] | None]:
    """Build residual values view and passive chart payload (never under mask/hide)."""
    if result is None or column.exposure in _HIDDEN:
        return None, None
    tables: list[ResidualTableView] = []
    bars: list[dict[str, object]] = []
    for tbl in result.tables:
        title = (
            gettext("Unmatched by any pattern")
            if tbl.source == "pattern"
            else gettext("{detector}: {state}").format(
                detector=code_text(tbl.detector or ""), state=word(_RESIDUAL_STATES, tbl.state)
            )
        )
        bars.append(
            {
                "label": title,
                "count": tbl.occurrences,
                "distinct": tbl.distinct,
                "share": _pct(tbl.occurrences, result.values, 1),
                "complete": tbl.complete,
            }
        )
        tables.append(
            ResidualTableView(
                title=title,
                occurrences=num(tbl.occurrences),
                distinct=num(tbl.distinct),
                complete=tbl.complete,
                untracked=tbl.untracked,
                too_long=tbl.too_long,
                truncated=tbl.truncated,
                reasons=[
                    (code_text(item.reason.replace("_", " ")), num(item.count))
                    for item in (tbl.reasons or [])
                ],
                rows=[
                    ResidualItemRow(
                        value=item.value,
                        count=num(item.count),
                        share=_share(item.count, result.values),
                        first_record=num(item.first_record) if item.first_record else "-",
                    )
                    for item in tbl.listed[:MAX_TABLE_ROWS]
                ],
            )
        )
    detectors = [
        (
            det.detector,
            num(det.eligible),
            num(det.matched),
            num(det.ambiguous),
            num(det.invalid),
            num(det.not_matched),
        )
        for det in result.detectors
    ]
    if not tables and not detectors:
        return None, None
    view = ResidualsView(values=result.values, tables=tables, detectors=detectors)
    payload = (
        {"total": result.values, "items": bars}
        if any(item["count"] for item in bars)  # type: ignore[truthy-bool]
        else None
    )
    return view, payload


def build_forms_view(
    column: ColumnView, result: FormsResult | None
) -> tuple[FormsView | None, dict[str, object] | None]:
    """Build sensitive forms view and passive chart payload (``mask`` exposure only)."""
    if result is None or column.exposure != "mask" or not is_valid_forms_result(result):
        return None, None
    total = result.values
    masks = [
        FormRowView(form=item.form, count=num(item.count), share=_share(item.count, total))
        for item in result.listed[:MAX_TABLE_ROWS]
    ]
    mask_items: list[dict[str, object]] = [
        {
            "label": item.form,
            "count": item.count,
            "share": _pct(item.count, total, 1),
            "kind": "form",
        }
        for item in result.listed[:MAX_BAR_ITEMS]
    ]
    if result.other_values > 0:
        mask_items.append(
            {
                "label": gettext("(other {count} masks < {minimum})").format(
                    count=num(result.other_forms), minimum=result.min_count
                ),
                "count": result.other_values,
                "share": _pct(result.other_values, total, 1),
                "kind": "other",
            }
        )
    if result.untracked > 0:
        mask_items.append(
            {
                "label": gettext("(untracked)"),
                "count": result.untracked,
                "share": _pct(result.untracked, total, 1),
                "kind": "other",
            }
        )
    classes_obj = result.classes
    class_rows: list[FormRowView] = []
    class_items: list[dict[str, object]] = []
    detector_label: str | None = None
    class_other = "0"
    class_unclassified = "0"
    if classes_obj is not None:
        detector_label = CLASS_WORDS.get(classes_obj.detector, classes_obj.detector)
        class_rows = [
            FormRowView(form=item.form, count=num(item.count), share=_share(item.count, total))
            for item in classes_obj.listed
        ]
        class_items = [
            {
                "label": item.form,
                "count": item.count,
                "share": _pct(item.count, total, 1),
                "kind": "class",
            }
            for item in classes_obj.listed
        ]
        if classes_obj.other:
            class_other = num(classes_obj.other)
            class_items.append(
                {
                    "label": gettext("(other classes)"),
                    "count": classes_obj.other,
                    "share": _pct(classes_obj.other, total, 1),
                    "kind": "other",
                }
            )
        if classes_obj.unclassified:
            class_unclassified = num(classes_obj.unclassified)
            class_items.append(
                {
                    "label": gettext("(unclassified)"),
                    "count": classes_obj.unclassified,
                    "share": _pct(classes_obj.unclassified, total, 1),
                    "kind": "other",
                }
            )
    view = FormsView(
        values=total,
        forms=result.forms,
        complete=result.complete,
        untracked=result.untracked,
        min_count=result.min_count,
        other_forms=result.other_forms,
        other_values=num(result.other_values),
        other_share=_share(result.other_values, total),
        masks=masks,
        detector_label=detector_label,
        classes=class_rows,
        class_other=class_other,
        class_unclassified=class_unclassified,
    )
    payload: dict[str, object] = {
        "total": total,
        "min_count": result.min_count,
        "masks": mask_items,
        "classes": class_items,
    }
    return view, payload


def build_duplicates_view(
    column: ColumnView,
    result: DuplicateResult | DuplicatesLimited | None,
) -> tuple[DuplicatesView | None, dict[str, object] | None]:
    """Build repeated-values view and passive chart payload (values suppressed under mask/hide)."""
    if result is None:
        return None, None
    hidden = column.exposure in _HIDDEN
    if isinstance(result, DuplicatesLimited):
        view = DuplicatesView(
            limited=True,
            values=num(result.values_read),
            distinct="≥ " + num(result.distinct),
            repeated_distinct="≥ " + num(result.repeated),
            redundant=gettext("not established"),
            unique=False,
            complete=False,
            untracked=0,
            truncated=False,
            rows=[],
            notes=[
                gettext(
                    "Memory budget stopped duplicate tracking: distinct and repeated counts are lower bounds."
                )
            ],
        )
        return view, None

    repeated = result.repeated
    notes: list[str] = []
    if result.computed_from == "samples":
        notes.append(gettext("Computed from complete distinct samples: first record index is unavailable."))
    if hidden:
        notes.append(gettext("Values are withheld by the column's exposure setting."))
    elif not result.unique and not repeated.complete:
        notes.append(
            gettext("{count} occurrences belong to repeated values beyond the tracked table.").format(
                count=num(repeated.untracked)
            )
        )
    rows: list[DuplicateValueRow] = []
    items: list[dict[str, object]] = []
    if not hidden and not result.unique:
        for entry in repeated.listed[:MAX_TABLE_ROWS]:
            val_text = " | ".join(entry.value) if isinstance(entry.value, list) else entry.value
            rows.append(
                DuplicateValueRow(
                    value=val_text,
                    count=num(entry.count),
                    extra=num(max(0, entry.count - 1)),
                    share=_share(entry.count, result.values),
                    first_record=num(entry.first_record) if entry.first_record else "-",
                )
            )
            if len(items) < MAX_BAR_ITEMS:
                items.append(
                    {
                        "label": val_text,
                        "count": entry.count,
                        "extra": max(0, entry.count - 1),
                        "share": _pct(entry.count, result.values, 2),
                        "first_record": entry.first_record,
                    }
                )
    view = DuplicatesView(
        limited=False,
        values=num(result.values),
        distinct=num(result.distinct),
        repeated_distinct=num(repeated.distinct),
        redundant=num(result.redundant),
        unique=result.unique,
        complete=repeated.complete,
        untracked=repeated.untracked,
        truncated=repeated.truncated,
        rows=rows,
        notes=notes,
    )
    payload = {"total": result.values, "items": items} if items else None
    return view, payload


def _crosstab_sort_key(
    entry: tuple[CrosstabResult, str, str],
) -> tuple[float, float, int, str, str]:
    result, _, partner_name = entry
    assoc = result.association
    corrected = -1.0 if assoc.corrected is None else assoc.corrected
    cramers = -1.0 if assoc.cramers_v is None else assoc.cramers_v
    return (-corrected, -cramers, -result.counted, partner_name.casefold(), result.feature.kind)


def build_crosstabs_view(
    entries: Sequence[tuple[CrosstabResult, str, str]],
) -> tuple[list[CrosstabView], list[dict[str, object]]]:
    """Build views and passive stacked-bar payloads for ``category_crosstab`` pairs."""
    ranked = sorted(entries, key=_crosstab_sort_key)[:MAX_CROSSTABS]
    views: list[CrosstabView] = []
    payload: list[dict[str, object]] = []
    for result, _, partner_name in ranked:
        feature_word = word(FEATURE_WORDS, result.feature.kind)
        title = gettext("{column} ({feature})").format(column=partner_name, feature=feature_word)
        assoc = result.association
        if not assoc.defined or assoc.cramers_v is None:
            cramers = "-"
            corrected = "-"
            note = word(TABLE_REASONS, assoc.reason or "undefined")
        else:
            cramers = num(assoc.cramers_v, ".3f")
            corrected = "-" if assoc.corrected is None else num(assoc.corrected, ".3f")
            note = "" if assoc.stable is not False else gettext("low expected counts")

        excluded = result.excluded
        left_out = [
            (label, num(count))
            for label, count in (
                (gettext("Missing category"), excluded.category_missing),
                (gettext("Missing value"), excluded.feature_missing),
                (gettext("Both missing"), excluded.both_missing),
                (gettext("Unclassified value"), excluded.unclassified),
            )
            if count
        ]
        classes = result.classes.classes
        cats = result.categories.classes
        class_headers = [cls.label for cls in classes]

        table_rows: list[CrosstabTableRow] = []
        cat_labels: list[str] = []
        cat_totals: list[int] = []
        series_counts: list[list[int]] = [[] for _ in classes]
        series_shares: list[list[float]] = [[] for _ in classes]

        for row_idx, (cat_cls, cat_sum) in enumerate(zip(cats, result.by_category, strict=False)):
            row_counts = (
                list(result.counts[row_idx]) if row_idx < len(result.counts) else [0] * len(classes)
            )
            dom_label = (
                classes[cat_sum.dominant].label
                if cat_sum.dominant is not None and cat_sum.dominant < len(classes)
                else "-"
            )
            table_rows.append(
                CrosstabTableRow(
                    label=cat_cls.label,
                    rows=num(cat_sum.rows),
                    classified=num(cat_sum.classified),
                    coverage="-" if cat_sum.coverage is None else num(cat_sum.coverage, ".1%"),
                    dominant=dom_label,
                    purity="-" if cat_sum.purity is None else num(cat_sum.purity, ".1%"),
                    counts=[num(cnt) for cnt in row_counts],
                )
            )
            if cat_sum.classified > 0 and len(cat_labels) < MAX_BAR_ITEMS:
                cat_labels.append(cat_cls.label)
                cat_totals.append(cat_sum.classified)
                for col_idx in range(len(classes)):
                    val = row_counts[col_idx] if col_idx < len(row_counts) else 0
                    series_counts[col_idx].append(val)
                    series_shares[col_idx].append(_pct(val, cat_sum.classified, 1))

        fwd = result.purity.forward.value
        rev = result.purity.reverse.value
        base = result.purity.baseline
        views.append(
            CrosstabView(
                title=title,
                category_display=partner_name,
                feature_label=feature_word,
                counted=result.counted,
                rows=result.rows,
                cramers_v=cramers,
                corrected_v=corrected,
                association_note=note,
                purity_forward="-" if fwd is None else num(fwd, ".1%"),
                purity_reverse="-" if rev is None else num(rev, ".1%"),
                baseline="-" if base is None else num(base, ".1%"),
                left_out=left_out,
                class_headers=class_headers,
                table_rows=table_rows[:MAX_TABLE_ROWS],
            )
        )
        payload.append(
            {
                "title": title,
                "category_display": partner_name,
                "feature_label": feature_word,
                "counted": result.counted,
                "cramers_v": assoc.cramers_v,
                "corrected_v": assoc.corrected,
                "association_note": note,
                "categories": cat_labels,
                "totals": cat_totals,
                "series": [
                    {
                        "label": cls.label,
                        "kind": cls.kind,
                        "counts": series_counts[idx],
                        "shares": series_shares[idx],
                    }
                    for idx, cls in enumerate(classes)
                    if any(series_counts[idx])
                ],
            }
        )
    return views, payload


# --- Text Dashboard -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class FrequencyRow:
    """One row of an accessible top-values frequency table."""

    value: str
    native_type: str
    count: str
    share: str


@dataclass(frozen=True, slots=True)
class FingerprintRow:
    """One repeated long-text digest row."""

    digest: str
    short_digest: str
    count: str
    share: str


@dataclass(frozen=True, slots=True)
class TextCompositionView:
    """Word, line, digit-share and Unicode character breakdown."""

    has_text_profile: bool
    has_characters: bool
    texts: str
    characters: str
    words: str
    mean_words: str
    word_range: str
    lines: str
    max_lines: str
    multi_line: str
    digits: str
    digit_share: str
    word_buckets: list[tuple[str, str, str]]
    line_buckets: list[tuple[str, str, str]]
    digit_buckets: list[tuple[str, str, str]]
    char_total: str
    char_values: str
    char_distinct: str
    char_source: str
    char_categories: list[tuple[str, str, str, str]]
    char_scripts: list[tuple[str, str, str]]
    char_case: list[tuple[str, str, str]]
    char_tiles: list[tuple[str, str, str, str, str]]


@dataclass(frozen=True, slots=True)
class TextValuesView:
    """Top frequent values, repeated digests, duplicates and residuals."""

    frequencies: list[FrequencyRow]
    frequencies_total: int
    frequencies_distinct: int
    frequencies_truncated: bool
    fingerprints_unique: bool | None
    fingerprints_values: int
    fingerprints_distinct: int
    fingerprints_repeated: int
    fingerprints_redundant: int
    fingerprints_algorithm: str
    fingerprints_bits: int
    fingerprints_truncated: bool
    fingerprints: list[FingerprintRow]
    duplicates: DuplicatesView | None
    residuals: ResidualsView | None


@dataclass(frozen=True, slots=True)
class TextDashboard:
    """All sections of a Tabalyst Insights Text column page."""

    kpis: list[tuple[str, str, str, bool]]
    chips: list[tuple[str, str]]
    lengths: LengthsView | None = None
    patterns: PatternsView | None = None
    composition: TextCompositionView | None = None
    values: TextValuesView | None = None
    forms: FormsView | None = None
    crosstabs: list[CrosstabView] = field(default_factory=list)
    has_charts: bool = False
    data: dict[str, object] = field(default_factory=dict)

    @property
    def has_overview(self) -> bool:
        return bool(self.kpis)

    @property
    def has_lengths_section(self) -> bool:
        return self.lengths is not None or self.patterns is not None

    @property
    def has_composition(self) -> bool:
        return self.composition is not None

    @property
    def has_values(self) -> bool:
        return self.values is not None

    @property
    def has_forms(self) -> bool:
        return self.forms is not None

    @property
    def has_relations(self) -> bool:
        return bool(self.crosstabs)


def _find_analyses(
    profile: ReportProfile, dataset_id: str, column_id: str
) -> dict[str, AnalysisResult]:
    """Collect ``complete`` / ``limited`` single-column deep analyses for ``column_id``."""
    deep = profile.analyses.deep if profile.analyses is not None else None
    if deep is None:
        return {}
    found: dict[str, AnalysisResult] = {}
    for item in deep.analyses:
        if item.dataset != dataset_id or item.field != column_id or item.result is None:
            continue
        if item.status not in ("complete", "limited"):
            continue
        found[item.analyzer] = item
    return found


def _build_composition(
    column: ColumnView,
    text_prof: TextProfileResult | None,
    chars: CharacterMapView,
) -> tuple[TextCompositionView | None, dict[str, object] | None, dict[str, object] | None]:
    if column.exposure in _HIDDEN:
        return None, None, None
    has_tp = text_prof is not None
    has_ch = chars.status == "complete" and chars.summary is not None
    if not has_tp and not has_ch:
        return None, None, None

    tp_payload: dict[str, object] | None = None
    word_rows: list[tuple[str, str, str]] = []
    line_rows: list[tuple[str, str, str]] = []
    digit_rows: list[tuple[str, str, str]] = []
    if text_prof is not None:
        total_t = text_prof.texts
        word_rows = [
            (_bucket_label(b), num(b.count), _share(b.count, total_t))
            for b in text_prof.word_buckets
        ]
        line_rows = [
            (_bucket_label(b), num(b.count), _share(b.count, total_t))
            for b in text_prof.line_buckets
        ]
        digit_rows = [
            (_digit_label(i), num(cnt), _share(cnt, total_t))
            for i, cnt in enumerate(text_prof.digit_buckets)
            if cnt
        ]
        tp_views = []
        for key, title, items in (
            (
                "words",
                gettext("Words per text"),
                [
                    {"label": _bucket_label(b), "count": b.count, "share": _pct(b.count, total_t, 1)}
                    for b in text_prof.word_buckets
                ],
            ),
            (
                "lines",
                gettext("Lines per text"),
                [
                    {"label": _bucket_label(b), "count": b.count, "share": _pct(b.count, total_t, 1)}
                    for b in text_prof.line_buckets
                ],
            ),
            (
                "digits",
                gettext("Share of digits"),
                [
                    {"label": _digit_label(i), "count": cnt, "share": _pct(cnt, total_t, 1)}
                    for i, cnt in enumerate(text_prof.digit_buckets)
                    if cnt
                ],
            ),
        ):
            if items:
                tp_views.append({"key": key, "title": title, "total": total_t, "items": items})
        if tp_views:
            tp_payload = {"views": tp_views}

    ch_payload: dict[str, object] | None = None
    char_categories: list[tuple[str, str, str, str]] = []
    char_scripts: list[tuple[str, str, str]] = []
    char_case: list[tuple[str, str, str]] = []
    char_tiles: list[tuple[str, str, str, str, str]] = []
    char_total = "0"
    char_values = "0"
    char_distinct = "0"
    char_source = ""
    if has_ch and chars.summary is not None:
        m = chars.summary
        char_total = num(m.characters)
        char_values = num(m.values)
        char_distinct = num(m.distinct)
        char_source = (
            "second_pass"
            if chars.source == "second_pass"
            else ("scan_exact" if chars.basis == "exact" else "scan_sample")
        )
        char_categories = [
            (c.label, c.name or "", num(c.count), _share(c.count, m.characters))
            for c in chars.categories
        ]
        char_scripts = [
            (s.label, num(s.count), _share(s.count, m.characters)) for s in chars.scripts
        ]
        char_case = [
            (item.label, num(item.count), _share(item.count, m.values)) for item in chars.case
        ]
        char_tiles = [
            (t.symbol, t.codepoint, t.name, num(t.count), _share(t.count, m.characters))
            for t in chars.tiles
        ]
        cat_bars = [
            {"label": c.label, "count": c.count, "share": round(c.share * 100, 1)}
            for c in chars.categories[:15]
        ]
        script_bars = [
            {"label": s.label, "count": s.count, "share": round(s.share * 100, 1)}
            for s in chars.scripts[:15]
        ]
        if cat_bars or script_bars:
            ch_payload = {
                "total_chars": m.characters,
                "categories": cat_bars,
                "scripts": script_bars,
            }

    view = TextCompositionView(
        has_text_profile=has_tp,
        has_characters=has_ch,
        texts=num(text_prof.texts) if text_prof else "0",
        characters=num(text_prof.characters) if text_prof else "0",
        words=num(text_prof.words) if text_prof else "0",
        mean_words=number(float(text_prof.mean_words), 1) if text_prof else "-",
        word_range=(
            gettext("{low} to {high}").format(low=num(text_prof.min_words), high=num(text_prof.max_words))
            if text_prof
            else "-"
        ),
        lines=num(text_prof.lines) if text_prof else "0",
        max_lines=num(text_prof.max_lines) if text_prof else "0",
        multi_line=(
            gettext("{count} ({share})").format(
                count=num(text_prof.multi_line), share=_share(text_prof.multi_line, text_prof.texts)
            )
            if text_prof
            else "-"
        ),
        digits=num(text_prof.digits) if text_prof else "0",
        digit_share=num(float(text_prof.digit_share), ".1%") if text_prof else "-",
        word_buckets=word_rows,
        line_buckets=line_rows,
        digit_buckets=digit_rows,
        char_total=char_total,
        char_values=char_values,
        char_distinct=char_distinct,
        char_source=char_source,
        char_categories=char_categories,
        char_scripts=char_scripts,
        char_case=char_case,
        char_tiles=char_tiles,
    )
    return view, tp_payload, ch_payload


def _build_values_section(
    column: ColumnView,
    freq: FrequencyTable | None,
    fp: FingerprintResult | None,
    dup: DuplicateResult | DuplicatesLimited | None,
    res: ResidualResult | None,
) -> tuple[
    TextValuesView | None,
    dict[str, object] | None,
    dict[str, object] | None,
    dict[str, object] | None,
    dict[str, object] | None,
]:
    if column.exposure in _HIDDEN:
        return None, None, None, None, None

    freq_rows: list[FrequencyRow] = []
    freq_payload: dict[str, object] | None = None
    freq_total = 0
    freq_distinct = 0
    freq_truncated = False
    if freq is not None and freq.values:
        freq_total = freq.count
        freq_distinct = freq.distinct
        freq_truncated = len(freq.values) < freq.distinct
        freq_rows = [
            FrequencyRow(
                value=item.value,
                native_type=item.type,
                count=num(item.count),
                share=_share(item.count, freq.count),
            )
            for item in freq.values[:MAX_TABLE_ROWS]
        ]
        items = [
            {
                "label": item.value,
                "count": item.count,
                "share": _pct(item.count, freq.count, 2),
                "type": item.type,
            }
            for item in freq.values[:MAX_BAR_ITEMS]
        ]
        freq_payload = {"total": freq.count, "items": items}
    elif (
        column.field.values.frequencies.status == "complete"
        and column.field.values.frequencies.value.listed
        and not column.field.values.frequencies.value.truncated
    ):
        listed = column.field.values.frequencies.value.listed
        freq_total = column.field.values.count
        freq_distinct = column.field.values.frequencies.value.distinct
        freq_rows = [
            FrequencyRow(
                value=item.value,
                native_type=item.type,
                count=num(item.count),
                share=_share(item.count, freq_total),
            )
            for item in listed[:MAX_TABLE_ROWS]
        ]
        items = [
            {
                "label": item.value,
                "count": item.count,
                "share": _pct(item.count, freq_total, 2),
                "type": item.type,
            }
            for item in listed[:MAX_BAR_ITEMS]
        ]
        freq_payload = {"total": freq_total, "items": items}

    fp_rows: list[FingerprintRow] = []
    fp_payload: dict[str, object] | None = None
    if fp is not None:
        fp_rows = [
            FingerprintRow(
                digest=item.digest,
                short_digest=f"{item.digest[:16]}...",
                count=num(item.count),
                share=_share(item.count, fp.values),
            )
            for item in fp.listed[:MAX_TABLE_ROWS]
        ]
        if not fp.unique and fp.listed:
            fp_payload = {
                "total": fp.values,
                "items": [
                    {
                        "label": f"{item.digest[:12]}...",
                        "digest": item.digest,
                        "count": item.count,
                        "share": _pct(item.count, fp.values, 2),
                    }
                    for item in fp.listed[:MAX_BAR_ITEMS]
                ],
            }

    dup_view, dup_payload = build_duplicates_view(column, dup)
    res_view, res_payload = build_residuals_view(column, res)
    if not freq_rows and fp is None and dup_view is None and res_view is None:
        return None, None, None, None, None

    # Prefer top frequency bars, else repeated-value bars, else fingerprint bars.
    values_chart = freq_payload or dup_payload or fp_payload
    if freq_payload and dup_payload and not fp_payload:
        # Both exist (e.g., high-cardinality short texts don't usually have both, but keep clean).
        values_chart = freq_payload

    view = TextValuesView(
        frequencies=freq_rows,
        frequencies_total=freq_total,
        frequencies_distinct=freq_distinct,
        frequencies_truncated=freq_truncated,
        fingerprints_unique=None if fp is None else fp.unique,
        fingerprints_values=0 if fp is None else fp.values,
        fingerprints_distinct=0 if fp is None else fp.distinct,
        fingerprints_repeated=0 if fp is None else fp.repeated,
        fingerprints_redundant=0 if fp is None else fp.redundant,
        fingerprints_algorithm="" if fp is None else fp.algorithm,
        fingerprints_bits=0 if fp is None else fp.bits,
        fingerprints_truncated=False if fp is None else fp.truncated,
        fingerprints=fp_rows,
        duplicates=dup_view,
        residuals=res_view,
    )
    return (
        view,
        values_chart,
        fp_payload if freq_payload else None,
        dup_payload if freq_payload else None,
        res_payload,
    )


def text_dashboard(
    profile: ReportProfile,
    dataset: DatasetView,
    column: ColumnView,
    *,
    has_category: bool = False,
) -> TextDashboard | None:
    """Build the Text dashboard for ``column``, or ``None`` if not eligible or hidden.

    Eligible families are ``text``, ``contact``, ``geographic``, ``web_network`` and
    ``other`` (excluding ``numeric``, ``temporal``, ``identifier`` and pure
    ``categorical`` columns). When ``has_category`` is true (the column already has a
    Category dashboard), Text sections are only added when dedicated text/pattern/form
    analyses exist. Under ``hide`` returns ``None``; under ``mask`` only a validated
    ``FormsResult`` (``sensitive_forms``) is permitted.
    """
    if column.classification.family not in TEXT_FAMILIES:
        return None
    if column.exposure == "hide":
        return None

    deep = profile.analyses.deep if profile.analyses is not None else None
    found = _find_analyses(profile, dataset.id, column.id)

    if has_category and not any(
        key in found
        for key in (
            "text_profile",
            "fingerprint_distinct",
            "sensitive_forms",
            "pattern_validation",
            "residual_values",
        )
    ):
        return None

    def _result(name: str, expected: type) -> object | None:
        item = found.get(name)
        return item.result if item is not None and isinstance(item.result, expected) else None

    forms_res = _result("sensitive_forms", FormsResult)
    if column.exposure == "mask":
        forms_view, forms_payload = build_forms_view(
            column, forms_res if isinstance(forms_res, FormsResult) else None
        )
        if forms_view is None:
            return None
        has_form_charts = bool(
            forms_payload
            and (forms_payload.get("masks") or forms_payload.get("classes"))
        )
        return TextDashboard(
            kpis=[],
            chips=[],
            forms=forms_view,
            has_charts=has_form_charts,
            data={"name": column.name, "forms": forms_payload},
        )

    by_id: Mapping[str, ColumnView] = {other.id: other for other in dataset.columns}
    crosstab_entries: list[tuple[CrosstabResult, str, str]] = []
    if deep is not None:
        for item in deep.analyses:
            if (
                item.dataset == dataset.id
                and item.status in ("complete", "limited")
                and isinstance(item.result, CrosstabResult)
                and item.partner == column.id
                and item.field in by_id
                and by_id[item.field].exposure not in _HIDDEN
            ):
                crosstab_entries.append((item.result, item.field, by_id[item.field].name))

    deep_lengths = _result("length_distribution", LengthDistribution)
    lengths_view, lengths_payload = build_lengths_view(
        column, deep_lengths if isinstance(deep_lengths, LengthDistribution) else None
    )
    deep_patterns = _result("pattern_validation", PatternCounts)
    patterns_view, patterns_payload = build_patterns_view(
        column, deep_patterns if isinstance(deep_patterns, PatternCounts) else None
    )

    tp_res = _result("text_profile", TextProfileResult)
    text_prof = tp_res if isinstance(tp_res, TextProfileResult) else None
    comp_view, tp_payload, char_payload = _build_composition(
        column, text_prof, column.characters
    )

    freq_res = _result("exact_frequencies", FrequencyTable)
    fp_res = _result("fingerprint_distinct", FingerprintResult)
    dup_res = _result("duplicates_report", DuplicateResult) or _result(
        "duplicates_report", DuplicatesLimited
    )
    res_res = _result("residual_values", ResidualResult)
    values_view, values_payload, fp_extra_payload, dup_extra_payload, res_payload = _build_values_section(
        column,
        freq_res if isinstance(freq_res, FrequencyTable) else None,
        fp_res if isinstance(fp_res, FingerprintResult) else None,
        dup_res if isinstance(dup_res, (DuplicateResult, DuplicatesLimited)) else None,
        res_res if isinstance(res_res, ResidualResult) else None,
    )

    crosstab_views, crosstab_payload = build_crosstabs_view(crosstab_entries)

    present = column.field.values.count
    rows_total = column.field.occurrences
    missing = column.field.missing.count
    kpis: list[tuple[str, str, str, bool]] = []
    chips: list[tuple[str, str]] = []

    if (
        lengths_view is None
        and patterns_view is None
        and comp_view is None
        and values_view is None
        and not crosstab_views
    ):
        return None

    kpis.append(
        (
            gettext("Completeness"),
            _share(present, rows_total, 2),
            gettext("{count} values · {missing} missing").format(count=num(present), missing=num(missing)),
            bool(missing),
        )
    )
    distinct = column.distinct
    if distinct.kind == "exact" and distinct.value is not None:
        kpis.append(
            (
                gettext("Distinct values"),
                num(distinct.value),
                gettext("{share} of values").format(share=_share(distinct.value, present)),
                False,
            )
        )
    elif fp_res is not None and isinstance(fp_res, FingerprintResult):
        kpis.append(
            (
                gettext("Distinct (fingerprint)"),
                num(fp_res.distinct),
                gettext("every text differs")
                if fp_res.unique
                else gettext("{count} repeated · {bits}-bit {algorithm}").format(
                    count=num(fp_res.repeated), bits=fp_res.bits, algorithm=fp_res.algorithm
                ),
                not fp_res.unique,
            )
        )
    elif distinct.kind == "at_least" and distinct.value is not None:
        kpis.append(
            (
                gettext("Distinct values"),
                "≥ " + num(distinct.value),
                gettext("est. ≈ {count}").format(count=num(round(distinct.estimate)))
                if distinct.estimate is not None
                else gettext("lower bound"),
                False,
            )
        )

    if lengths_view is not None:
        kpis.append(
            (
                gettext("Length (chars)"),
                num(lengths_view.min_length)
                if lengths_view.fixed
                else gettext("{low} to {high}").format(
                    low=num(lengths_view.min_length), high=num(lengths_view.max_length)
                ),
                gettext("fixed length")
                if lengths_view.fixed
                else gettext("mean {mean} · median {median}").format(
                    mean=lengths_view.mean_length, median=lengths_view.median_length
                ),
                False,
            )
        )
    if text_prof is not None:
        kpis.append(
            (
                gettext("Words & lines"),
                gettext("{count} words/text").format(count=num(text_prof.mean_words, ".1f")),
                gettext("{low} to {high} words · {multi} multi-line").format(
                    low=num(text_prof.min_words),
                    high=num(text_prof.max_words),
                    multi=num(text_prof.multi_line),
                ),
                False,
            )
        )
        chips.append((gettext("Total characters"), num(text_prof.characters)))
        chips.append((gettext("Total words"), num(text_prof.words)))
        chips.append((gettext("Digit share"), num(float(text_prof.digit_share), ".1%")))
    if patterns_view is not None:
        chips.append(
            (
                gettext("Pattern coverage"),
                ngettext(
                    "{share} ({count} patterns)",
                    "{share} ({count} patterns)",
                    len(patterns_view.rows),
                ).format(
                    share=_share(patterns_view.matched, patterns_view.total_values),
                    count=num(len(patterns_view.rows)),
                ),
            )
        )
    if column.characters.status == "complete" and column.characters.summary is not None:
        chips.append((gettext("Distinct characters"), num(column.characters.summary.distinct)))

    has_charts = bool(
        lengths_payload
        or patterns_payload
        or tp_payload
        or char_payload
        or values_payload
        or fp_extra_payload
        or dup_extra_payload
        or res_payload
        or any(item["counted"] for item in crosstab_payload)
    )
    return TextDashboard(
        kpis=kpis,
        chips=chips,
        lengths=lengths_view,
        patterns=patterns_view,
        composition=comp_view,
        values=values_view,
        forms=None,
        crosstabs=crosstab_views,
        has_charts=has_charts,
        data={
            "name": column.name,
            "text_lengths": lengths_payload,
            "text_patterns": patterns_payload,
            "text_comp": tp_payload,
            "text_chars": char_payload,
            "text_values": values_payload,
            "text_fingerprints": fp_extra_payload,
            "text_dups": dup_extra_payload,
            "text_residuals": res_payload,
            "text_crosstabs": crosstab_payload,
        },
    )
