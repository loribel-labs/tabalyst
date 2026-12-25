# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The chart pages of a Report (``docs/dev/report/chart-pages.md``): what each page
draws, read from the report JSON alone, and the library the pages load.

Pure: no file, no source. ``reporting.render_chart_page`` prints what this module
builds and ``static/charts.js`` draws it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from urllib.parse import quote

from tabalyst.i18n import N_, gettext, num, num_text
from tabalyst.models import ColumnProfile, ReportProfile
from tabalyst.relations_models import DatasetRelations
from tabalyst.report_insights import block_line, missing_blocks
from tabalyst.report_relations import RelationsPresentation, relations_presentation
from tabalyst.report_views import InsightLine
from tabalyst.scanner.secondpass.models import MissingPatternsResult


@dataclass(frozen=True, slots=True)
class Library:
    """A script the detail pages load from a CDN, pinned to one published file:
    ``integrity`` is the SRI hash of that file, so it cannot be swapped."""

    name: str
    version: str
    url: str
    integrity: str


# Moving to an embedded copy changes this constant and the templates, nothing else
# (chart-pages.md 5). The hash was computed from the published file.
ECHARTS = Library(
    name="Apache ECharts",
    version="6.1.0",
    url="https://cdn.jsdelivr.net/npm/echarts@6.1.0/dist/echarts.min.js",
    integrity="sha384-C2iskrW/uPW46KzOjrvJIQo4YkV8lkD+QS0CrDN18IIPIpT/g2USu8bTP3nvmIAD",
)

# The patterns the plot draws; the table lists every pattern the result lists.
DRAWN = 20
# The file of each topic, stable once released.
CHART_FILES = {
    "missing": "charts-missing.html",
    "relationships": "charts-relationships.html",
}
TOPIC_TITLES = {
    "missing": N_("Missing values"),
    "relationships": N_("Relationships"),
}
# Why a dataset has no section on a chart page, in words.
LEFT_OUT_REASONS = {
    "no_missing_values": N_("fewer than two columns lack a value"),
    "too_many_columns": N_("more columns lack a value than deep.missing.max_columns allows"),
    "withheld_columns": N_("a column that lacks values is withheld by the exposure setting"),
    "analysis_failed": N_("the second pass did not count the combinations"),
    "unavailable": N_("relationships were not computed for this dataset"),
    "no_relationships": N_("no categorical relationship or numeric correlation met the reporting criteria"),
}
_HIDDEN = {"mask", "hide"}


@dataclass(frozen=True, slots=True)
class ColumnRow:
    """A column that lacks values: the set size of the plot, with the link to its
    column page."""

    field: str
    display: str
    position: int
    missing: int
    share: str
    href: str | None


@dataclass(frozen=True, slots=True)
class PatternRow:
    """A listed pattern: the exact set of columns some records lack a value in."""

    names: tuple[str, ...]
    size: int
    count: int
    share: str


@dataclass(frozen=True, slots=True)
class MissingSection:
    """The combinations of missing values of one dataset, as its section of
    ``charts-missing.html`` prints and draws them. ``data`` is what ``charts.js``
    reads: the columns in document order, their counts, and each listed pattern as
    its count and the positions of its columns."""

    dataset: str
    result: MissingPatternsResult
    lacking: int
    columns: list[ColumnRow]
    patterns: list[PatternRow]
    lines: list[InsightLine]
    data: dict[str, object] = field(default_factory=dict)

    @property
    def drawn(self) -> int:
        """The patterns the plot draws at first."""
        return min(DRAWN, len(self.patterns))


@dataclass(frozen=True, slots=True)
class LeftOut:
    """A dataset without a section on a chart page, and why (a key of ``LEFT_OUT_REASONS``)."""

    topic: str
    dataset: str
    reason: str

    @property
    def words(self) -> str:
        """The reason in words."""
        return gettext(LEFT_OUT_REASONS[self.reason])


def _share(part: int, whole: int) -> str:
    return num(part / whole, ".1%") if whole else num_text("0%")


def _reason(profile: ReportProfile, dataset: str) -> str:
    """Why a dataset has no combinations, from the plan of the second pass."""
    deep = profile.analyses.deep if profile.analyses is not None else None
    if deep is None:
        return "analysis_failed"
    for candidate in deep.plan.candidates:
        if candidate.analyzer == "missing_patterns" and candidate.dataset == dataset:
            if "too_many_columns" in candidate.applicability.reasons:
                return "too_many_columns"
            return "analysis_failed"
    return "no_missing_values"


def missing_sections(
    profile: ReportProfile,
    column_links: Mapping[tuple[str, str], str] | None = None,
) -> tuple[list[MissingSection], list[LeftOut]]:
    """The sections of ``charts-missing.html``, one per dataset with combinations
    counted, in the order of the report, and the datasets left out with their reason.

    ``column_links`` maps a dataset and a field id to the href of its column page,
    relative to the folder of the detail pages. A result that names a column the
    report withholds is left out whole: its counts would describe that column.
    """
    links = column_links or {}
    found: dict[str, MissingPatternsResult] = {}
    deep = profile.analyses.deep if profile.analyses is not None else None
    for item in deep.analyses if deep is not None else []:
        if item.analyzer != "missing_patterns" or item.status not in ("complete", "limited"):
            continue
        if isinstance(item.result, MissingPatternsResult):
            found[item.dataset] = item.result
    sections: list[MissingSection] = []
    left: list[LeftOut] = []
    for dataset in profile.datasets:
        exposure = {field.id: field.exposure for field in dataset.fields}
        result = found.get(dataset.id)
        if result is None:
            left.append(LeftOut("missing", dataset.id, _reason(profile, dataset.id)))
            continue
        if any(exposure.get(column.field) in _HIDDEN for column in result.columns):
            left.append(LeftOut("missing", dataset.id, "withheld_columns"))
            continue
        sections.append(_section(dataset.id, result, links))
    return sections, left


def _section(
    dataset: str, result: MissingPatternsResult, links: Mapping[tuple[str, str], str]
) -> MissingSection:
    position = {column.field: index for index, column in enumerate(result.columns)}
    names = {column.field: column.display for column in result.columns}
    columns = sorted(
        (
            ColumnRow(
                field=column.field,
                display=column.display,
                position=position[column.field],
                missing=column.missing,
                share=_share(column.missing, result.records),
                href=links.get((dataset, column.field)),
            )
            for column in result.columns
        ),
        key=lambda row: (-row.missing, position[row.field]),
    )
    patterns = [
        PatternRow(
            names=tuple(names[name] for name in pattern.columns),
            size=len(pattern.columns),
            count=pattern.count,
            share=_share(pattern.count, result.records),
        )
        for pattern in result.listed
    ]
    data: dict[str, object] = {
        "records": result.records,
        "columns": [column.display for column in result.columns],
        "missing": [column.missing for column in result.columns],
        "patterns": [
            [pattern.count, [position[name] for name in pattern.columns]]
            for pattern in result.listed
        ],
        "drawn": DRAWN,
    }
    return MissingSection(
        dataset=dataset,
        result=result,
        lacking=result.records - result.complete_records,
        columns=columns,
        patterns=patterns,
        lines=[block_line(block) for block in missing_blocks(result)],
        data=data,
    )


def column_charts(
    sections: list[MissingSection], dataset: str, field_id: str
) -> list[tuple[str, str]]:
    """The chart pages that name a column, as ``(title, href)`` from a page of the
    same folder: ``charts-missing.html#<dataset>`` for a column that lacks values."""
    return [
        (gettext(TOPIC_TITLES["missing"]), f"{CHART_FILES['missing']}#{quote(section.dataset, safe='')}")
        for section in sections
        if section.dataset == dataset
        and any(column.field == field_id for column in section.result.columns)
    ]


@dataclass(frozen=True, slots=True)
class RelationshipSection:
    """The complete Relationships section of one dataset for ``charts-relationships.html``.

    Built passively from ``DatasetProfile.relations`` and ``dataset.columns`` without
    reading ``profile.analyses`` or recomputing metrics.
    """

    dataset: str
    prefix: str
    presentation: RelationsPresentation
    column_hrefs: dict[str, str]
    involved_columns: frozenset[str]
    data: dict[str, object] = field(default_factory=dict)


def _strip_withheld_relations(
    relations: DatasetRelations, hidden: set[str]
) -> DatasetRelations:
    """Defense-in-depth guard ensuring masked/hidden columns never leak even on tampered models."""
    if not hidden:
        return relations
    categorical = [
        item
        for item in relations.categorical
        if item.category_id not in hidden and item.column_id not in hidden
    ]
    correlations = [
        item
        for item in relations.correlations
        if item.field_id not in hidden and item.partner_id not in hidden
    ]
    equivalences = [
        eq
        for eq in relations.equivalence_classes
        if not any(member in hidden for member in eq.member_column_ids)
    ]
    removed = (len(relations.categorical) - len(categorical)) + (
        len(relations.correlations) - len(correlations)
    )
    if removed == 0 and len(equivalences) == len(relations.equivalence_classes):
        return relations
    primary_count = sum(1 for item in categorical if item.tier == "primary")
    primary_corr = sum(1 for item in correlations if item.tier == "primary")
    available = bool(categorical or correlations)
    summary = relations.summary.model_copy(
        update={
            "equivalence_class_count": len(equivalences),
            "categorical_count": len(categorical),
            "primary_count": primary_count,
            "secondary_count": len(categorical) - primary_count,
            "correlation_count": len(correlations),
            "primary_correlation_count": primary_corr,
            "withheld_count": relations.summary.withheld_count + removed,
        }
    )
    status = (
        "empty"
        if not available and relations.status == "complete"
        else relations.status
    )
    return relations.model_copy(
        update={
            "status": status,
            "available": available,
            "summary": summary,
            "equivalence_classes": equivalences,
            "categorical": categorical,
            "correlations": correlations,
        }
    )


def _relationships_payload(
    dataset: str,
    columns: Sequence[ColumnProfile],
    pres: RelationsPresentation,
) -> tuple[frozenset[str], dict[str, object]]:
    """Build passive ECharts JSON payload and involved column set from ``RelationsPresentation``."""
    involved: set[str] = set()
    degree: dict[str, int] = {}
    eq_of: dict[str, str] = {}
    names: dict[str, str] = {
        col.id: (col.name or col.path or col.id) for col in columns
    }

    for eq in pres.equivalences:
        for member in eq.members:
            involved.add(member.column_id)
            names.setdefault(member.column_id, member.name)
            eq_of[member.column_id] = eq.id

    categorical_payload: list[dict[str, object]] = []
    for t in (*pres.primary_categorical, *pres.secondary_categorical):
        involved.add(t.category_id)
        involved.add(t.column_id)
        names.setdefault(t.category_id, t.category_name)
        names.setdefault(t.column_id, t.column_name)
        degree[t.category_id] = degree.get(t.category_id, 0) + 1
        degree[t.column_id] = degree.get(t.column_id, 0) + 1
        categorical_payload.append(
            {
                "id": t.id,
                "anchor": t.anchor,
                "source": t.category_id,
                "target": t.column_id,
                "sourceName": t.category_name,
                "targetName": t.column_name,
                "tier": t.tier,
                "kind": t.relation_kind,
                "kindLabel": t.relation_kind_label,
                "feature": t.feature,
                "featureLabel": t.feature_label,
                "v": t.corrected_cramers_v,
                "lift": t.lift,
                "purity": t.purity_forward,
                "exceptions": t.exceptions.count,
            }
        )

    correlation_payload: list[dict[str, object]] = []
    for c in pres.correlations:
        involved.add(c.field_id)
        involved.add(c.partner_id)
        names.setdefault(c.field_id, c.field_name)
        names.setdefault(c.partner_id, c.partner_name)
        if c.defined and c.coefficient is not None:
            degree[c.field_id] = degree.get(c.field_id, 0) + 1
            degree[c.partner_id] = degree.get(c.partner_id, 0) + 1
            correlation_payload.append(
                {
                    "id": c.id,
                    "source": c.field_id,
                    "target": c.partner_id,
                    "sourceName": c.field_name,
                    "targetName": c.partner_name,
                    "tier": c.tier,
                    "r": c.coefficient,
                    "r2": c.r_squared,
                    "strength": c.strength_code,
                    "strengthLabel": c.strength_label,
                }
            )

    ordered_ids = [col.id for col in columns if col.id in involved]
    seen = set(ordered_ids)
    for col_id in sorted(involved):
        if col_id not in seen:
            ordered_ids.append(col_id)

    nodes_payload = [
        {
            "id": col_id,
            "name": names.get(col_id, col_id),
            "eq": eq_of.get(col_id),
            "degree": degree.get(col_id, 0),
        }
        for col_id in ordered_ids
    ]

    payload: dict[str, object] = {
        "dataset": dataset,
        "nodes": nodes_payload,
        "categorical": categorical_payload,
        "correlations": correlation_payload,
        "equivalences": [
            {
                "id": eq.id,
                "canonical": eq.canonical_column_id,
                "members": [m.column_id for m in eq.members],
            }
            for eq in pres.equivalences
        ],
    }
    return frozenset(involved), payload


def relationships_sections(
    profile: ReportProfile,
    column_links: Mapping[tuple[str, str], str] | None = None,
) -> tuple[list[RelationshipSection], list[LeftOut]]:
    """The sections of ``charts-relationships.html``, one per dataset with available
    relationships, in report order, and the datasets left out with their reason.

    Reads solely from ``profile.report.datasets[].relations`` and ``dataset.columns``
    (never ``profile.analyses``). Masked/hidden columns never receive links or entries.
    """
    links = column_links or {}
    several = len(profile.report.datasets) > 1
    sections: list[RelationshipSection] = []
    left: list[LeftOut] = []
    for index, dataset in enumerate(profile.report.datasets, start=1):
        rel = dataset.relations
        if rel is None or rel.status == "unavailable":
            left.append(LeftOut("relationships", dataset.id, "unavailable"))
            continue
        hidden = {col.id for col in dataset.columns if col.exposure in _HIDDEN}
        safe_rel = _strip_withheld_relations(rel, hidden)
        if not safe_rel.available:
            reason = (
                "withheld_columns"
                if safe_rel.summary.withheld_count > 0
                else "no_relationships"
            )
            left.append(LeftOut("relationships", dataset.id, reason))
            continue
        prefix = f"d{index}-" if several else ""
        pres = relations_presentation(safe_rel, dataset.columns, anchor_prefix=prefix)
        hrefs = {
            col_id: href
            for (ds_id, col_id), href in links.items()
            if ds_id == dataset.id and col_id not in hidden
        }
        involved, payload = _relationships_payload(dataset.id, dataset.columns, pres)
        sections.append(
            RelationshipSection(
                dataset=dataset.id,
                prefix=prefix,
                presentation=pres,
                column_hrefs=hrefs,
                involved_columns=involved,
                data=payload,
            )
        )
    return sections, left


def relationship_column_charts(
    sections: Sequence[RelationshipSection], dataset: str, field_id: str
) -> list[tuple[str, str]]:
    """Return ``[(title, href)]`` linking a column page to ``charts-relationships.html``
    iff ``field_id`` appears in a non-withheld relationship of ``dataset``."""
    return [
        (
            gettext(TOPIC_TITLES["relationships"]),
            f"{CHART_FILES['relationships']}#{quote(section.dataset, safe='')}",
        )
        for section in sections
        if section.dataset == dataset and field_id in section.involved_columns
    ]
