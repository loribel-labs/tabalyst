# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Identifier column dashboard for Tabalyst Insights.

Builds passive JSON chart payloads and accessible HTML table data for identifier
columns from ``column.summary.identifier_uniqueness``, whole-row duplicates,
and structural/pattern/form second-pass analyses while strictly honouring
``mask`` and ``hide`` exposure rules.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from tabalyst.i18n import N_, gettext, ngettext, num, word
from tabalyst.identifier_uniqueness.models import IdentifierUniqueness
from tabalyst.insights_text import (
    CrosstabView,
    DuplicatesView,
    FormsView,
    LengthsView,
    PatternsView,
    ResidualsView,
    build_crosstabs_view,
    build_duplicates_view,
    build_forms_view,
    build_lengths_view,
    build_patterns_view,
    build_residuals_view,
)
from tabalyst.models import ReportProfile
from tabalyst.report_labels import UNIQUENESS_ACCURACY
from tabalyst.report_uniqueness import UniquenessView, uniqueness_view
from tabalyst.report_views import ColumnView, DatasetView
from tabalyst.scanner.planner.facts import ROOT_FIELD
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    CrosstabResult,
    DuplicateResult,
    DuplicateRowsResult,
    DuplicatesLimited,
    FormsResult,
    LengthDistribution,
    PatternCounts,
    ResidualResult,
)

_HIDDEN = frozenset({"mask", "hide"})
# The accuracy of the whole-row counts as the page has always written it, code included.
_ROWS_ACCURACY = {"exact": N_("exact"), "lower_bound": N_("lower_bound")}


def _fmt_int(value: int | None) -> str:
    return gettext("not established") if value is None else num(value)


def _share(part: float, whole: float, places: int = 1) -> str:
    return num(part / whole, f".{places}%") if whole else num(0, ".0%")


def _pct(part: float, whole: float, places: int = 2) -> float:
    return round(100 * part / whole, places) if whole else 0.0


@dataclass(frozen=True)
class DuplicateRowsSummary:
    """Dataset-level whole-row duplicate counts paired with an identifier page."""

    records: str
    distinct_rows: str
    extra_copies: str
    duplicate_groups: str
    copy_share: str
    accuracy: str
    storage: str
    has_copies: bool


@dataclass(frozen=True)
class UniquenessSectionView:
    """View model for the ``#id-uniqueness`` section of an Identifier page."""

    view: UniquenessView
    kpis: list[tuple[str, str, str, bool]]
    near_kpis: list[tuple[str, str, str, bool]]
    has_chart: bool
    has_near_chart: bool


@dataclass(frozen=True)
class IdentifierDashboard:
    """Everything needed to render the Identifier sections on an Insights column page."""

    uniqueness: UniquenessSectionView | None = None
    duplicates: DuplicatesView | None = None
    duplicate_rows: DuplicateRowsSummary | None = None
    lengths: LengthsView | None = None
    patterns: PatternsView | None = None
    residuals: ResidualsView | None = None
    forms: FormsView | None = None
    crosstabs: list[CrosstabView] = field(default_factory=list)
    has_charts: bool = False
    data: dict[str, object] = field(default_factory=dict)

    @property
    def has_uniqueness(self) -> bool:
        return self.uniqueness is not None

    @property
    def has_duplicates(self) -> bool:
        return self.duplicates is not None or self.duplicate_rows is not None

    @property
    def has_structure(self) -> bool:
        return any(
            (
                self.lengths,
                self.patterns,
                self.residuals,
                self.forms,
                self.crosstabs,
            )
        )


def _find_column_analyses(
    profile: ReportProfile,
    dataset_id: str,
    column_id: str,
) -> dict[str, AnalysisResult]:
    """Return usable completed or limited deep analyses for ``column_id``."""
    found: dict[str, AnalysisResult] = {}
    if profile.analyses is None or profile.analyses.deep is None:
        return found
    for item in profile.analyses.deep.analyses:
        if (
            item.dataset == dataset_id
            and item.field == column_id
            and item.status in ("complete", "limited")
        ):
            found[item.analyzer] = item
    return found


def _find_duplicate_rows(
    profile: ReportProfile,
    dataset_id: str,
) -> DuplicateRowsResult | None:
    """Return dataset-level whole-row duplicate counts when present and usable."""
    if profile.analyses is None or profile.analyses.deep is None:
        return None
    for item in profile.analyses.deep.analyses:
        if (
            item.dataset == dataset_id
            and item.field == ROOT_FIELD
            and item.status in ("complete", "limited")
            and isinstance(item.result, DuplicateRowsResult)
        ):
            return item.result
    return None


def _build_uniqueness_section(
    uq: IdentifierUniqueness,
) -> tuple[UniquenessSectionView, dict[str, object] | None, dict[str, object] | None] | None:
    """Build KPIs, decomposition segments and near-unique chart payloads."""
    view = uniqueness_view(uq)
    if view is None:
        return None

    scope = uq.scope
    raw = uq.raw
    exp = uq.explanation
    total = scope.source_records

    distinct_sub = ""
    if uq.evidence.id_cardinality is not None:
        distinct_sub = gettext("{accuracy} · {count} present").format(
            accuracy=word(UNIQUENESS_ACCURACY, uq.evidence.id_cardinality.accuracy),
            count=num(scope.eligible_id_values),
        )

    explained_sub = ""
    if exp.duplicate_row_extra_copies_without_id:
        explained_sub = gettext("+ {count} without ID").format(
            count=num(exp.duplicate_row_extra_copies_without_id)
        )

    residual_attn = (
        exp.id_repetitions_residual is not None and exp.id_repetitions_residual > 0
    )
    kpis: list[tuple[str, str, str, bool]] = [
        (
            gettext("Source records"),
            _fmt_int(total),
            # One text in English (a count of 1 reads "1 sources" there); French has two forms.
            ngettext("{count} sources", "{count} sources", len(view.evidence)).format(
                count=num(len(view.evidence))
            ),
            False,
        ),
        (gettext("Distinct IDs"), _fmt_int(raw.id_distinct), distinct_sub, False),
        (
            gettext("Explained by row copies"),
            _fmt_int(exp.id_repetitions_explained),
            explained_sub,
            False,
        ),
        (
            gettext("Residual repetitions"),
            _fmt_int(exp.id_repetitions_residual),
            gettext("between distinct records") if exp.id_repetitions_residual is not None else "",
            residual_attn,
        ),
    ]
    if scope.missing_id_positions > 0 or view.case == "E":
        kpis.append(
            (
                gettext("Missing IDs"),
                _fmt_int(scope.missing_id_positions),
                _share(scope.missing_id_positions, total) if total else "",
                scope.missing_id_positions > 0,
            )
        )

    uq_payload: dict[str, object] | None = None
    if uq.status != "failed" and raw.id_distinct is not None and total > 0:
        segments: list[dict[str, object]] = []
        accounted = 0
        if raw.id_distinct > 0:
            segments.append(
                {
                    "label": gettext("Distinct IDs"),
                    "value": raw.id_distinct,
                    "share": _pct(raw.id_distinct, total),
                    "kind": "ok",
                }
            )
            accounted += raw.id_distinct
        if exp.id_repetitions_explained is not None and exp.id_repetitions_residual is not None:
            if exp.id_repetitions_explained > 0:
                segments.append(
                    {
                        "label": gettext("Explained by duplicate rows"),
                        "value": exp.id_repetitions_explained,
                        "share": _pct(exp.id_repetitions_explained, total),
                        "kind": "info",
                    }
                )
                accounted += exp.id_repetitions_explained
            if exp.id_repetitions_residual > 0:
                segments.append(
                    {
                        "label": gettext("Residual repetitions"),
                        "value": exp.id_repetitions_residual,
                        "share": _pct(exp.id_repetitions_residual, total),
                        "kind": "warn",
                    }
                )
                accounted += exp.id_repetitions_residual
        elif raw.id_redundant is not None and raw.id_redundant > 0:
            segments.append(
                {
                    "label": gettext("Redundant ID occurrences"),
                    "value": raw.id_redundant,
                    "share": _pct(raw.id_redundant, total),
                    "kind": "warn",
                }
            )
            accounted += raw.id_redundant

        if scope.missing_id_positions > 0:
            segments.append(
                {
                    "label": gettext("Missing ID positions"),
                    "value": scope.missing_id_positions,
                    "share": _pct(scope.missing_id_positions, total),
                    "kind": "muted",
                }
            )
            accounted += scope.missing_id_positions

        if accounted < total:
            remainder = total - accounted
            segments.append(
                {
                    "label": gettext("Unestablished remainder"),
                    "value": remainder,
                    "share": _pct(remainder, total),
                    "kind": "muted",
                }
            )

        if segments:
            uq_payload = {
                "case": view.case,
                "total": total,
                "segments": segments,
            }

    near_kpis: list[tuple[str, str, str, bool]] = []
    near_payload: dict[str, object] | None = None
    nu = uq.near_unique
    if nu is not None:
        near_kpis.append(
            (
                gettext("Residual repetitions"),
                _fmt_int(nu.residual_repetitions),
                _share(nu.residual_repetitions, nu.distinct_records, 3),
                nu.signal == "not_near_unique",
            )
        )
        near_kpis.append(
            (
                gettext("Distinct records"),
                _fmt_int(nu.distinct_records),
                "",
                False,
            )
        )
        if nu.signal in ("near_unique", "not_near_unique") and nu.tolerance > 0:
            bound_note = (
                gettext("limiting bound: {bound}").format(bound=nu.limiting_bound)
                if nu.limiting_bound
                else ""
            )
            near_kpis.append(
                (
                    gettext("Near-unique tolerance"),
                    _fmt_int(nu.tolerance),
                    bound_note,
                    False,
                )
            )
            near_payload = {
                "signal": nu.signal,
                "residual": nu.residual_repetitions,
                "tolerance": nu.tolerance,
                "distinct_records": nu.distinct_records,
                "limiting_bound": nu.limiting_bound or "",
                "residual_share": _pct(nu.residual_repetitions, nu.distinct_records, 4),
                "tolerance_share": _pct(nu.tolerance, nu.distinct_records, 4),
            }

    sec_view = UniquenessSectionView(
        view=view,
        kpis=kpis,
        near_kpis=near_kpis,
        has_chart=uq_payload is not None,
        has_near_chart=near_payload is not None,
    )
    return sec_view, uq_payload, near_payload


def _build_duplicate_rows_summary(res: DuplicateRowsResult) -> DuplicateRowsSummary:
    return DuplicateRowsSummary(
        records=num(res.records),
        distinct_rows=num(res.distinct_rows),
        extra_copies=num(res.extra_copies),
        duplicate_groups=num(res.duplicate_groups),
        copy_share=_share(res.extra_copies, res.records),
        accuracy=word(_ROWS_ACCURACY, res.accuracy),
        storage=res.storage,
        has_copies=res.extra_copies > 0,
    )


def identifier_dashboard(
    profile: ReportProfile,
    dataset: DatasetView,
    column: ColumnView,
) -> IdentifierDashboard | None:
    """Build the Identifier dashboard for ``column``, or ``None`` if not eligible.

    Eligible columns have ``classification.family == "identifier"`` or a populated
    ``summary.identifier_uniqueness`` object. Respects exposure strictly:
    - Under ``hide``: keeps only integer/code ``identifier_uniqueness`` and whole-row
      ``duplicate_rows_count`` aggregates; withholds all values, lengths, patterns,
      residuals, forms and crosstabs.
    - Under ``mask``: keeps ``identifier_uniqueness``, whole-row counts, aggregate
      ``duplicates_report`` counts (without values) and validated ``sensitive_forms``.
    """
    uq = column.summary.identifier_uniqueness if column.summary is not None else None
    if column.classification.family != "identifier" and uq is None:
        return None

    uq_section: UniquenessSectionView | None = None
    uq_payload: dict[str, object] | None = None
    near_payload: dict[str, object] | None = None
    if uq is not None:
        built_uq = _build_uniqueness_section(uq)
        if built_uq is not None:
            uq_section, uq_payload, near_payload = built_uq

    dup_rows_res = _find_duplicate_rows(profile, dataset.id)
    dup_rows_summary = (
        _build_duplicate_rows_summary(dup_rows_res) if dup_rows_res is not None else None
    )

    if column.exposure == "hide":
        data: dict[str, object] = {
            "name": column.name,
            "id_uniqueness": uq_payload,
            "id_near": near_payload,
        }
        has_charts = uq_payload is not None or near_payload is not None
        if uq_section is None and dup_rows_summary is None:
            return None
        return IdentifierDashboard(
            uniqueness=uq_section,
            duplicate_rows=dup_rows_summary,
            has_charts=has_charts,
            data=data,
        )

    found = _find_column_analyses(profile, dataset.id, column.id)

    def _result(name: str, expected: type) -> object | None:
        item = found.get(name)
        return item.result if item is not None and isinstance(item.result, expected) else None

    dup_res = _result("duplicates_report", DuplicateResult) or _result(
        "duplicates_report", DuplicatesLimited
    )
    dup_view, dup_payload = build_duplicates_view(
        column,
        dup_res if isinstance(dup_res, (DuplicateResult, DuplicatesLimited)) else None,
    )

    if column.exposure == "mask":
        if dup_view is not None:
            notes = list(dup_view.notes)
            notes.append(gettext("Repeated identifier values are withheld by the mask exposure policy."))
            dup_view = replace(dup_view, rows=[], notes=notes)
        forms_res = _result("sensitive_forms", FormsResult)
        forms_view, forms_payload = build_forms_view(
            column, forms_res if isinstance(forms_res, FormsResult) else None
        )
        data = {
            "name": column.name,
            "id_uniqueness": uq_payload,
            "id_near": near_payload,
            "id_forms": forms_payload,
        }
        has_form_charts = bool(
            forms_payload and (forms_payload.get("masks") or forms_payload.get("classes"))
        )
        has_charts = uq_payload is not None or near_payload is not None or has_form_charts
        if (
            uq_section is None
            and dup_view is None
            and dup_rows_summary is None
            and forms_view is None
        ):
            return None
        return IdentifierDashboard(
            uniqueness=uq_section,
            duplicates=dup_view,
            duplicate_rows=dup_rows_summary,
            forms=forms_view,
            has_charts=has_charts,
            data=data,
        )

    deep = profile.analyses.deep if profile.analyses is not None else None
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
    res_res = _result("residual_values", ResidualResult)
    residuals_view, residuals_payload = build_residuals_view(
        column, res_res if isinstance(res_res, ResidualResult) else None
    )
    xtabs_view, xtabs_payload = build_crosstabs_view(crosstab_entries)

    data = {
        "name": column.name,
        "id_uniqueness": uq_payload,
        "id_near": near_payload,
        "id_dups": dup_payload,
        "id_lengths": lengths_payload,
        "id_patterns": patterns_payload,
        "id_residuals": residuals_payload,
        "id_crosstabs": xtabs_payload or None,
    }
    has_charts = any(
        (
            uq_payload,
            near_payload,
            dup_payload,
            lengths_payload,
            patterns_payload,
            residuals_payload,
            xtabs_payload,
        )
    )
    if (
        uq_section is None
        and dup_view is None
        and dup_rows_summary is None
        and lengths_view is None
        and patterns_view is None
        and residuals_view is None
        and not xtabs_view
    ):
        return None
    return IdentifierDashboard(
        uniqueness=uq_section,
        duplicates=dup_view,
        duplicate_rows=dup_rows_summary,
        lengths=lengths_view,
        patterns=patterns_view,
        residuals=residuals_view,
        crosstabs=xtabs_view,
        has_charts=has_charts,
        data=data,
    )
