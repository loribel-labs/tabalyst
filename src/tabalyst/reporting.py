# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Render self-contained analysis results as an interactive HTML report."""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from functools import cache
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from jinja2 import DictLoader, Environment, StrictUndefined
from markupsafe import Markup, escape

from tabalyst._version import get_version
from tabalyst.config import InsightsCharts
from tabalyst.errors import InputError
from tabalyst.i18n import (
    DEFAULT_LANGUAGE,
    N_,
    active_language,
    gettext,
    ngettext,
    num,
    num_text,
    pgettext,
    translated,
    use_language,
)
from tabalyst.i18n import word as lookup
from tabalyst.insights_categories import category_dashboard
from tabalyst.insights_dates import date_dashboard
from tabalyst.insights_identifiers import identifier_dashboard
from tabalyst.insights_numeric import numeric_dashboard
from tabalyst.insights_text import text_dashboard
from tabalyst.models import ReportProfile
from tabalyst.report_charts import (
    ECHARTS,
    TOPIC_TITLES,
    MissingSection,
    RelationshipSection,
)
from tabalyst.report_codes import code_text
from tabalyst.report_column_page import Neighbour, column_page
from tabalyst.report_config import ReportConfig
from tabalyst.report_deep import column_analyses, second_pass_view
from tabalyst.report_details import details_withheld, exposed_evidence, printed_details
from tabalyst.report_finding_details import exposed_variant_groups
from tabalyst.report_guide_labels import (
    THEME_HINTS,
    brief_groups,
    brief_text,
    clue_questions,
    clue_text,
    clue_titles,
    correlation_text,
    glossary,
    note_text,
    priority_view,
    reading_lines,
    relation_text,
    role_text,
    section_text,
    theme_figure,
    theme_titles,
    use_titles,
)
from tabalyst.report_insights import (
    FAMILY_ORDER,
    dataset_insights,
    family_title,
    scan_insight,
)
from tabalyst.report_labels import (
    ACCURACY_TITLES,
    ACCURACY_WORDS,
    ASSESSMENT_LABELS,
    ASSESSMENT_TITLES,
    DEEP_REASONS,
    DETAILS_STATES,
    DETAILS_TITLES,
    FAMILY_LABELS,
    GRANULARITY_WORDS,
    HIGHLIGHT_TITLES,
    INSIGHT_FAMILY_LABELS,
    INSIGHT_METRIC_LABELS,
    MODE_WORDS,
    ORIGIN_WORDS,
    OUTCOME_WORDS,
    PAGE_NO_EXAMPLE,
    PREVIEW_CHECKS_TITLE,
    PROFILE_STATUS_WORDS,
    SIGNAL_CLASS_WORDS,
    TABLE_AT_LEAST,
    TABLE_MORE,
    TECHNICAL_TYPE_WORDS,
    TYPE_LABELS,
    UNIT_NOUNS,
    format_insight_metric,
    format_number,
    highlight_accuracy,
    highlight_text,
    plural,
)
from tabalyst.report_preview import percent_text
from tabalyst.report_profile import build_views
from tabalyst.report_relations import relations_presentation
from tabalyst.report_script import chart_script, insights_script, script
from tabalyst.report_sections import (
    cardinality_view,
    character_entries,
    character_view,
    limits_view,
    pattern_entries,
    pattern_view,
    quality_view,
    rows_view,
)
from tabalyst.report_summary import attach_summaries, has_summaries
from tabalyst.report_table import column_table, finding_detail_views
from tabalyst.report_uniqueness import uniqueness_settings
from tabalyst.report_views import (
    ColumnAnalyses,
    ColumnView,
    DatasetView,
    InsightCard,
    InsightColumnRef,
    InsightFeaturedCardView,
    InsightsPresentation,
    InsightSummaryRowView,
    LimitView,
    PatternRow,
    QualityItem,
)
from tabalyst.scan_document import load_report
from tabalyst.scan_reuse import read_json_document
from tabalyst.scanner.models import FieldResult
from tabalyst.scanner.secondpass.models import DistinctCount

# Sections of the report that are not written: empty set when every section is active.
HIDDEN_SECTIONS: frozenset[str] = frozenset()


def cell_text(values: list[str | None]) -> str:
    """The text of a cell of the row sample: the values of an items path joined,
    a JSON null written ``null``."""
    return ", ".join("null" if value is None else value for value in values)


# Most rows a section prints, whatever the report keeps: the document holds
# them all, the page stays light (HTML-07). A paged table shows 25 at a time.
DISPLAY_LIMITS = {
    "findings": 500,
    "patterns": 400,
    "limits": 500,
    "rows": 300,
    "relations": 5,
    "relation_exceptions": 5,
    "relation_rules": 3,
    "insights": 25,
    "special_characters": 20,
}


def format_seconds(seconds: float) -> str:
    """Display elapsed time with no more than two decimal places."""
    return num_text(f"{seconds:.2f}".rstrip("0").rstrip("."))


COMPACT_UNITS = ((1_000, "K"), (1_000_000, "M"), (1_000_000_000, "B"))
# The units of ``format_compact`` and ``format_size`` where a language has its own; a
# no-break space then keeps them beside their figure.
_UNITS = {
    "fr": {
        "K": "\u00a0k",
        "M": "\u00a0M",
        "B": "\u00a0Md",
        " KB": "\u00a0Ko",
        " MB": "\u00a0Mo",
    }
}


def _unit(suffix: str) -> str:
    return _UNITS.get(active_language(), {}).get(suffix, suffix)


def format_compact(number: int) -> str:
    """A count in at most five characters for the navigation: ``999``, ``99.9K``,
    ``100K``, ``1.2M``.

    One decimal below 100 of a unit, none from 100; a figure that rounds to 1000 of a
    unit takes the next one (999,960 is ``1.0M``, never ``1000.0K``). The full figure
    stays in the section itself; only the side counters are shortened.
    """
    if abs(number) < 1_000:
        return str(number)
    sign = "-" if number < 0 else ""
    for index, (limit, suffix) in enumerate(COMPACT_UNITS):
        value = abs(number) / limit
        text = f"{value:.1f}" if round(value, 1) < 100 else f"{value:.0f}"
        if float(text) < 1_000 or index == len(COMPACT_UNITS) - 1:
            return f"{sign}{num_text(text)}{_unit(suffix)}"
    raise AssertionError("unreachable: the last unit always returns")


def format_size(size_bytes: int) -> str:
    """Display source size in KB, switching to MB at one mebibyte."""
    if size_bytes >= 1024**2:
        return f"{num(size_bytes / 1024**2, '.1f')}{_unit(' MB')}"
    return f"{num(size_bytes / 1024, '.1f')}{_unit(' KB')}"


# Separators after which a long name may break: snake case, paths and dates.
# One theme token per family (theme.css), so that the bar of the dashboard card and
# its legend read the same colour in both themes.
FAMILY_COLORS = {family: f"var(--fam-{family})" for family in FAMILY_LABELS}
_BREAKS = re.compile(r"(?<=[_./-])")


def breakable(name: str) -> Markup:
    """``name`` escaped, with a line break opportunity after each separator,
    so that a table squeezed for room narrows its column instead of
    scrolling."""
    return Markup("<wbr>").join(escape(part) for part in _BREAKS.split(name))


def load_profile(path: str | Path) -> ReportProfile:
    """Validate and load a report document (format ``tabalyst.report``)."""
    document = read_json_document(Path(path))
    if not isinstance(document, dict):
        raise InputError(f"Not a report: {path}.")
    return load_report(document, Path(path))


def dataset_views(profile: ReportProfile) -> list[DatasetView]:
    """The projections of a report with the facts of their fields, the figures
    derived from them and the findings of the scan, all read from the document
    (``report_views``, ``report_sections``). A document written without its
    summaries gets them first, once (contract summary-table.md 20.4)."""
    if not has_summaries(profile):
        # What is attached is part of the document, which has no language.
        with use_language(DEFAULT_LANGUAGE):
            attach_summaries(profile)
    return build_dataset_views(profile)


def build_dataset_views(profile: ReportProfile) -> list[DatasetView]:
    """The views of ``dataset_views`` without the check of the summaries."""
    config = ReportConfig.from_presentation(profile.report.config, profile.config)
    datasets = {dataset.id: dataset for dataset in profile.datasets}
    entries = pattern_entries(profile.derived)
    maps = character_entries(profile.derived)
    deep = column_analyses(profile.analyses)
    views = []
    for projection in profile.report.datasets:
        base = datasets[projection.id]
        fields = {field.id: field for field in base.fields}
        names: dict[str, tuple[str, int | None]] = {
            field.id: (field.display, None) for field in base.fields
        }
        names.update(
            (column.id, (column.name or column.path, column.position))
            for column in projection.columns
        )
        quality = quality_view(profile.observations, projection.id, names)
        limits = limits_view(
            profile.observations,
            profile.diagnostics,
            base,
            {column.id for column in projection.columns},
            profile.config.limits,
        )
        # Grouped once: a dataset can have thousands of fields and findings.
        findings: dict[str, list[QualityItem]] = {}
        for item in quality.items:
            findings.setdefault(item.observation.field or "", []).append(item)
        bounded: dict[str, list[LimitView]] = {}
        for limit_item in limits.items:
            bounded.setdefault(limit_item.column_id or "", []).append(limit_item)
        exposure = {column.id: column.exposure for column in projection.columns}
        displays = {field.id: field.display for field in base.fields}
        insights = dataset_insights(profile.analyses, projection.id, exposure, displays)
        # Indexed once: a dataset can have thousands of fields and cards.
        by_field: dict[str, list[InsightCard]] = {}
        for card in insights:
            if card.scope == "dataset":
                continue
            for field_id in card.fields:
                by_field.setdefault(field_id, []).append(card)
        columns = []
        for column in projection.columns:
            field = fields[column.id]
            derived = build_views(field, column.inferred_type, config)
            results = deep.get((projection.id, column.id), ColumnAnalyses())
            exact = (
                results.distinct.distinct
                if isinstance(results.distinct, DistinctCount)
                else None
            )
            columns.append(
                ColumnView(
                    **dict(column),
                    field=field,
                    numeric=derived.numeric,
                    date_profile=derived.date_profile,
                    string_profile=derived.string_profile,
                    distinct=cardinality_view(field, exact),
                    deep=results,
                    insights=_column_insights(
                        by_field.get(column.id, []),
                        column.id,
                        column.name or column.path,
                        field,
                        results,
                        column.exposure,
                    ),
                    quality=findings.get(column.id, []),
                    observations_state=(
                        "unavailable"
                        if not quality.available
                        else "truncated"
                        if quality.truncated
                        else "complete"
                    ),
                    limits=bounded.get(column.id, []),
                    characters=character_view(
                        maps.get((projection.id, column.id)), results.characters
                    ),
                    patterns=pattern_view(
                        field,
                        entries.get((projection.id, column.id)),
                        profile.derived,
                        results.patterns,
                    ),
                )
            )
        views.append(
            DatasetView(
                **{
                    **dict(projection),
                    "columns": columns,
                },
                quality=quality,
                limits=limits,
                rows=rows_view(base),
                patterns_available=bool(entries),
                quality_issue_column_count=sum(c.has_quality_issues for c in columns),
                observation_column_count=sum(c.has_observations for c in columns),
                second_pass=second_pass_view(profile.analyses, projection.id, displays),
                insights=[card for card in insights if card.scope != "column"],
            )
        )
    return views


def _column_insights(
    cards: list[InsightCard],
    column_id: str,
    display: str,
    field: FieldResult,
    results: ColumnAnalyses,
    exposure: str | None,
) -> list[InsightCard]:
    """The cards of a column: ``cards`` (its own analyses and those of a pair it
    belongs to) and what the report derives from its Scan field."""
    derived = scan_insight(field, display, column_id, results.periods, exposure in ("mask", "hide"))
    return [*cards, derived] if derived is not None else list(cards)


def column_page_name(number: int, column: str) -> str:
    """The file name of the page of a column, ``number`` being its position from 1. The
    number keeps apart two names that give the same ASCII text."""
    plain = unicodedata.normalize("NFKD", column).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:48].rstrip("-")
    return f"col-{number:02d}-{slug or 'unnamed'}.html"


def column_pages(
    profile: ReportProfile,
    report_path: Path,
    views: list[DatasetView] | None = None,
) -> list[tuple[Path, DatasetView, ColumnView]]:
    """Name standalone column pages in source order, across all datasets.
    ``views`` are the ``dataset_views`` of ``profile`` when the caller has them."""
    pages = []
    number = 0
    for dataset in views if views is not None else dataset_views(profile):
        for column in dataset.columns:
            number += 1
            path = report_path.with_suffix("") / column_page_name(number, column.name)
            pages.append((path, dataset, column))
    return pages


def _neighbour(
    pages: list[tuple[Path, DatasetView, ColumnView]], index: int, other: int
) -> Neighbour | None:
    """The page at ``other`` as a link from the page at ``index``, if it is in the same dataset."""
    if not 0 <= other < len(pages) or pages[other][1].id != pages[index][1].id:
        return None
    path, _, column = pages[other]
    return Neighbour(name=column.name or "(unnamed)", href=quote(path.name))


def column_neighbours(
    pages: list[tuple[Path, DatasetView, ColumnView]],
) -> dict[tuple[str, str], tuple[Neighbour | None, Neighbour | None]]:
    """The previous and the next page of every column page, within its dataset. The pages
    share one directory, so a link is the file name."""
    return {
        (dataset.id, column.id): (
            _neighbour(pages, index, index - 1),
            _neighbour(pages, index, index + 1),
        )
        for index, (_, dataset, column) in enumerate(pages)
    }


# The macro files the pages import: the insight cards, the tree of patterns, the map of
# characters, and the parts the report and the column pages share with Tabalyst Insights.
MACRO_TEMPLATES = (
    "insights.html",
    "patterns.html",
    "characters.html",
    "report_parts.html",
    "column_parts.html",
    "insights_numeric.html",
    "insights_dates.html",
    "insights_categories.html",
    "insights_text.html",
    "insights_identifiers.html",
    "insights_timeline.html",
    "insights_grouped_time.html",
)


@cache
def _macro_template(name: str) -> str:
    """A shared macro file (the insight cards, the tree of patterns), read once for every page of a run."""
    return files("tabalyst").joinpath(f"templates/{name}").read_text(encoding="utf-8")


def _environment() -> Environment:
    environment = Environment(
        autoescape=True,
        undefined=StrictUndefined,
        extensions=["jinja2.ext.i18n"],
        loader=DictLoader({name: _macro_template(name) for name in MACRO_TEMPLATES}),
    )
    environment.install_gettext_callables(  # type: ignore[attr-defined]
        gettext, ngettext, newstyle=True, pgettext=pgettext
    )
    environment.globals["language"] = active_language()
    # ``plural(n, one, many)`` writes a count and its noun like the ``count`` filter.
    environment.globals["plural"] = plural
    environment.globals["code_text"] = code_text
    environment.filters["code_text"] = code_text
    # A figure by its format (``num``), one that is printed as it is stored
    # (``num_text``), and a value out of 100 as a percentage.
    environment.filters["num"] = num
    environment.filters["num_text"] = lambda value: num_text(str(value))
    environment.filters["percent"] = lambda value, places=1: num_text(
        f"{value:.{places}f}%"
    )
    environment.filters["count"] = num
    environment.filters["number"] = format_number
    environment.filters["seconds"] = format_seconds
    environment.filters["size"] = format_size
    environment.filters["compact"] = format_compact
    # A share in [0, 1] as words ("97.8%") and as a CSS width ("97.8").
    environment.filters["share"] = share_text
    # A percentage already out of 100, with two fixed decimals: words only, since it
    # may read "<0.01%"; a CSS length takes ``pct_width`` (review U7b, bug 7).
    environment.filters["pct"] = lambda value: "–" if value is None else percent_text(float(value))
    environment.filters["printed"] = printed_details
    environment.filters["width"] = lambda share: f"{100 * share:.2f}"
    environment.filters["pct_width"] = percent_width
    environment.filters["breakable"] = breakable
    environment.filters["cell_text"] = cell_text
    return environment


def _labels() -> dict[str, object]:
    """The vocabulary every page prints (``report_labels``)."""
    return {
        "acc_words": translated(ACCURACY_WORDS),
        "acc_titles": translated(ACCURACY_TITLES),
        "origin_words": translated(ORIGIN_WORDS),
        "display_limits": DISPLAY_LIMITS,
        "mode_words": translated(MODE_WORDS),
        "outcome_words": translated(OUTCOME_WORDS),
        "deep_reasons": translated(DEEP_REASONS),
        "family_titles": {family: family_title(family) for family in FAMILY_ORDER},
        "type_labels": translated(TYPE_LABELS),
        "technical_words": translated(TECHNICAL_TYPE_WORDS),
        "status_words": translated(PROFILE_STATUS_WORDS),
        # The unit of a signal, as the plural noun its tile prints.
        "unit_words": {code: ngettext(one, many, 2) for code, (one, many) in UNIT_NOUNS.items()},
        "family_labels": translated(FAMILY_LABELS),
        "highlight_titles": translated(HIGHLIGHT_TITLES),
        "highlight_accuracy": highlight_accuracy(),
        "section_titles": translated(SECTION_TITLES),
        "no_example": gettext(PAGE_NO_EXAMPLE),
        "table_more": gettext(TABLE_MORE),
        "exposed_evidence": exposed_evidence,
        "exposed_variant_groups": exposed_variant_groups,
        "details_withheld": details_withheld,
        "preview_checks_title": gettext(PREVIEW_CHECKS_TITLE),
        "signal_class_words": translated(SIGNAL_CLASS_WORDS),
        "hidden_sections": HIDDEN_SECTIONS,
        "table_at_least": gettext(TABLE_AT_LEAST),
        "details_states": translated(DETAILS_STATES),
        "details_titles": translated(DETAILS_TITLES),
        "granularity_words": translated(GRANULARITY_WORDS),
    }


def _pattern_rows(
    dataset: DatasetView,
) -> list[tuple[ColumnView, PatternRow | None, str]]:
    """One row per pattern of the hierarchy, then the values no pattern holds, with
    the accuracy of the shares (every distinct value, or a sample of them)."""
    rows: list[tuple[ColumnView, PatternRow | None, str]] = []
    for column in dataset.columns:
        entry = column.patterns.entry
        if entry is None:
            continue
        kind = "exact" if entry.population.complete else "sample"
        rows.extend((column, row, kind) for row in column.patterns.rows)
        if column.patterns.outside_distinct:
            rows.append((column, None, kind))
    return rows


def _insights_presentation(
    dataset: DatasetView,
    column_links: dict[tuple[str, str], str],
) -> InsightsPresentation:
    """Build passive HTML presentation objects directly from ``dataset.insights_summary``.

    Never recomputes salience, ranking, or truncation rules from ``analyses``: when
    ``insights_summary`` is absent (older revision <= 8) or unavailable, returns an
    unavailable presentation so ``#insights`` is omitted cleanly.
    """
    summary = dataset.insights_summary
    if summary is None or not summary.available:
        return InsightsPresentation(available=False)

    columns_by_id = {
        column.id: (column.name or column.path or column.id)
        for column in dataset.columns
    }
    cards_by_id = {card.id: card for card in dataset.insights}

    def _col_refs(column_ids: list[str], card_id: str) -> list[InsightColumnRef]:
        refs: list[InsightColumnRef] = []
        for cid in column_ids:
            base_href = column_links.get((dataset.id, cid))
            href = f"{base_href}#c-{card_id}" if base_href else None
            refs.append(
                InsightColumnRef(
                    column_id=cid,
                    name=columns_by_id.get(cid, cid),
                    href=href,
                )
            )
        return refs

    dataset_cards = [
        cards_by_id[item.card_id]
        for item in summary.dataset_items
        if item.card_id in cards_by_id
    ]
    featured_cards = [
        InsightFeaturedCardView(
            card=cards_by_id[item.card_id],
            column_refs=_col_refs(item.column_ids, item.card_id),
        )
        for item in summary.column_items
        if item.featured and item.card_id in cards_by_id
    ]

    summary_rows: list[InsightSummaryRowView] = []
    for item in summary.column_items:
        col_refs = _col_refs(item.column_ids, item.card_id)
        value_text, detail_text = format_insight_metric(
            item.metric_code,
            item.metric_value,
            item.count,
            item.secondary_count,
        )
        summary_rows.append(
            InsightSummaryRowView(
                rank=item.rank,
                card_id=item.card_id,
                family=item.family,
                family_label=lookup(INSIGHT_FAMILY_LABELS, item.family),
                columns=col_refs,
                column_search_text=" ".join(ref.name.lower() for ref in col_refs),
                metric_label=lookup(INSIGHT_METRIC_LABELS, item.metric_code),
                metric_display=value_text,
                metric_detail=detail_text,
                salience=item.salience,
                salience_display=num(item.salience, ".3f"),
                accuracy=item.accuracy,
                featured=item.featured,
                withheld_exposure=item.withheld_exposure,
                quiet=item.metric_value == 0 and item.metric_code != "undefined",
            )
        )

    more_cards: list[InsightCard] = []
    more_omitted_count = 0
    if not column_links:
        remaining = [
            cards_by_id[item.card_id]
            for item in summary.column_items
            if not item.featured and item.card_id in cards_by_id
        ]
        cap = max(0, DISPLAY_LIMITS["insights"])
        more_cards = remaining[:cap]
        more_omitted_count = max(0, len(remaining) - len(more_cards))

    metrics = summary.summary
    return InsightsPresentation(
        available=True,
        total_cards=metrics.total_cards,
        dataset_cards_count=metrics.dataset_cards,
        column_cards_count=metrics.column_cards,
        featured_cards_count=metrics.featured_cards,
        families_count=metrics.families_count,
        columns_covered=metrics.columns_covered,
        withheld_count=metrics.withheld_count,
        dataset_cards=dataset_cards,
        featured_cards=featured_cards,
        summary_rows=summary_rows,
        more_cards=more_cards,
        more_omitted_count=more_omitted_count,
    )


# The reading order of the report (contract docs/dev/report/understand.md 3.1): the four
# groups with the word of their eyebrows and the anchors of their sections, in order.
READING_ORDER: tuple[tuple[str, tuple[str, ...]], ...] = (
    (N_("Understand"), ("overview", "highlights", "distributions", "summary", "sample")),
    (N_("Quality"), ("quality", "column-quality", "observations")),
    (
        N_("Analysis"),
        (
            "columns",
            "structure",
            "transformations",
            "numeric",
            "dates",
            "strings",
            "detectors",
            "patterns",
            "relationships",
            "insights",
        ),
    ),
    (N_("Reference"), ("second-pass", "limits", "settings", "glossary")),
)


# The names of the sections a highlight links to.
SECTION_TITLES = {"relationships": N_("Relationships"), "summary": N_("Column overview")}


# The reading order of a column page (contract understand.md 3.4): what the column
# holds first, then its quality, then the technical reference.
COLUMN_READING_ORDER: tuple[tuple[str, tuple[str, ...]], ...] = (
    (N_("Understand"), ("summary", "values", "shape", "formats", "sample")),
    (N_("Quality"), ("findings", "cleaning")),
    (N_("Reference"), ("limits", "scan-evidence")),
)


def share_text(share: float) -> str:
    """A share of the Understand group as a percentage with two decimals, so that the
    figures of a list align (``65.10%``); a positive share below 0.01% is never 0, and
    a share below 1 is never 100% (``>99.99%``)."""
    return percent_text(100 * share)


def percent_width(percent: float | None) -> str:
    """A percentage out of 100 as a bare number for a CSS width or height, clamped to
    ``[0, 100]``: never the words of ``percent_text``, whose ``<0.01%`` is no length."""
    value = 0.0 if percent is None else min(max(float(percent), 0.0), 100.0)
    return f"{value:.2f}"


def section_numbers(
    shown: set[str],
    order: tuple[tuple[str, tuple[str, ...]], ...] = READING_ORDER,
) -> dict[str, tuple[str, str]]:
    """The group word and the two-digit place of every section ``shown``, counted among
    the sections of its group that the page shows, so that no number is skipped."""
    numbers: dict[str, tuple[str, str]] = {}
    for word, anchors in order:
        present = [anchor for anchor in anchors if anchor in shown]
        for place, anchor in enumerate(present, start=1):
            numbers[anchor] = (gettext(word), f"{place:02d}")
    return numbers


def _page_view(
    dataset: DatasetView,
    prefix: str,
    grammar: str,
    column_links: dict[tuple[str, str], str],
    charts: list[tuple[str, str, str]],
) -> dict[str, object]:
    """What the report template reads about one dataset besides the view.
    ``charts`` are the chart pages that have a section for it, as ``(topic, title, href)``."""
    pattern_rows = _pattern_rows(dataset)
    pattern_columns = [c for c in dataset.columns if c.patterns.status == "complete"]
    sections = {"overview", "observations", "columns", "transformations"}
    if dataset.limits.present:
        sections.add("limits")
    if pattern_columns:
        sections.add("patterns")
    if any(column.date_profile for column in dataset.columns):
        sections.add("dates")
    view = {
        "ds": dataset,
        "table": column_table(dataset),
        "finding_details": {
            (column.id, "variant_groups"): column.summary.finding_details.variants
            for column in dataset.columns
            if column.summary is not None
            and column.summary.finding_details.variants is not None
        },
        "finding_views": finding_detail_views(dataset),
        "insights": _insights_presentation(dataset, column_links),
        "rel": relations_presentation(dataset.relations, dataset.columns),
        "charts": charts,
        # The card of a topic in the dataset panel links to its chart page.
        "card_charts": {topic: href for topic, _, href in charts},
        # Element ids are prefixed only when the report shows several
        # datasets, so single-dataset reports keep their anchors.
        "px": prefix,
        "sections": sections,
        "numeric_columns": [c for c in dataset.columns if c.numeric],
        "date_columns": [c for c in dataset.columns if c.date_profile],
        "string_columns": [c for c in dataset.columns if c.string_profile],
        "detector_rows": [
            (column, detector)
            for column in dataset.columns
            for detector in column.detectors
        ],
        "variant_rows": [
            (column, group)
            for column in dataset.columns
            for group in column.normalization.variant_groups
        ],
        # The limits section is shown only when something was limited.
        "has_limits": dataset.limits.present,
        # The name of a column by its id, for the lists that hold ids (composition).
        "column_names": {column.id: column.name or "(unnamed)" for column in dataset.columns},
        "guide_sections": {
            item.section: item
            for item in (dataset.guide.sections if dataset.guide else [])
        },
        "guide_columns": {
            item.column_id: item
            for item in (dataset.guide.columns if dataset.guide else [])
        },
        "uniqueness_settings": uniqueness_settings(dataset.columns),
        "pattern_columns": pattern_columns,
        "pattern_rows": pattern_rows,
        "pattern_missing": len(dataset.columns) - len(pattern_columns),
        "period_columns": [c for c in dataset.columns if c.deep.periods],
        "pattern_grammar": grammar,
        # The largest sample any column of the dataset keeps in this document.
        "sample_size": max(
            (column.field.values.samples.kept for column in dataset.columns),
            default=0,
        ),
    }
    optional = {
        "highlights": bool(dataset.understand and dataset.understand.highlights.items),
        "distributions": bool(
            dataset.understand and dataset.understand.distributions.items
        ),
        "structure": dataset.structure is not None,
        "numeric": bool(view["numeric_columns"]),
        "dates": bool(view["date_columns"]),
        "strings": bool(view["string_columns"]),
        "detectors": bool(view["detector_rows"]),
        "patterns": bool(pattern_columns),
        "relationships": bool(view["rel"].available),  # type: ignore[attr-defined]
        "insights": bool(view["insights"].available),  # type: ignore[attr-defined]
        "second-pass": dataset.second_pass.available,
        "limits": dataset.limits.present,
    }
    every = {anchor for _, anchors in READING_ORDER for anchor in anchors}
    view["numbers"] = section_numbers(
        {anchor for anchor in every if optional.get(anchor, True)}
    )
    return view


def render_report(
    profile: ReportProfile,
    *,
    column_links: dict[tuple[str, str], str] | None = None,
    views: list[DatasetView] | None = None,
    chart_links: Mapping[str, list[tuple[str, str, str]]] | None = None,
    language: str | None = None,
) -> str:
    """Render exclusively from serialized analysis results; CSV access is unnecessary.
    ``views`` are the ``dataset_views`` of ``profile`` when the caller has them, built in
    the same language; ``chart_links`` the chart pages written beside the report, by
    dataset id, as ``(topic, title, href)``. ``language`` is ``en`` or ``fr``, by default
    the active one (English outside a rendering). The report itself loads no script from
    outside."""
    with use_language(language):
        return _render_report(profile, column_links, views, chart_links)


def _render_report(
    profile: ReportProfile,
    column_links: dict[tuple[str, str], str] | None,
    views: list[DatasetView] | None,
    chart_links: Mapping[str, list[tuple[str, str, str]]] | None,
) -> str:
    """The page of ``render_report`` in the active language."""
    resources = files("tabalyst")
    environment = _environment()
    template = environment.from_string(
        resources.joinpath("templates/report.html").read_text(encoding="utf-8")
    )
    # The semantic colour of each technical type (charter dataviz v1.1). Mixed is a confirmed
    # warning about the data, not brand attention, so it takes the warning gold, not the orange.
    type_colors = {
        "text": "var(--tb-viz-type-text)",
        "mixed": "var(--tb-viz-warning)",
        "integer": "var(--tb-viz-type-integer)",
        "number": "var(--tb-viz-type-number)",
        "boolean": "var(--tb-viz-type-boolean)",
        "date": "var(--tb-viz-type-date)",
        "empty": "var(--tb-viz-type-empty)",
        "complex": "var(--tb-viz-family-other)",
    }
    family_colors = dict(FAMILY_COLORS)
    datasets = views if views is not None else dataset_views(profile)
    several = len(datasets) > 1
    links = column_links or {}
    patterns = profile.derived.patterns if profile.derived else None
    grammar = f"v{patterns.grammar.version}" if patterns else "–"
    pages = [
        _page_view(
            dataset,
            f"d{index}-" if several else "",
            grammar,
            links,
            [
                (topic, gettext(title), href)
                for topic, title, href in (chart_links or {}).get(dataset.id, [])
            ],
        )
        for index, dataset in enumerate(datasets, start=1)
    ]
    return template.render(
        report=profile,
        views=pages,
        tabalyst_version=get_version(),
        source_stem=Path(profile.source.name).stem,
        source_suffix=Path(profile.source.name).suffix,
        type_colors=type_colors,
        family_colors=family_colors,
        **_labels(),
        highlight_text=highlight_text,
        brief_groups=brief_groups(),
        brief_text=brief_text,
        role_text=role_text,
        note_text=note_text,
        priority_view=priority_view,
        clue_titles=clue_titles(),
        theme_titles=theme_titles(),
        theme_hints=translated(THEME_HINTS),
        assessment_labels=translated(ASSESSMENT_LABELS),
        assessment_titles=translated(ASSESSMENT_TITLES),
        theme_figure=theme_figure,
        use_titles=use_titles(),
        clue_questions=clue_questions(),
        clue_text=clue_text,
        section_text=section_text,
        relation_text=relation_text,
        correlation_text=correlation_text,
        glossary=glossary(),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        column_links=links,
    )


def render_column_report(
    profile: ReportProfile,
    dataset: DatasetView,
    column: ColumnView,
    report_href: str,
    previous: Neighbour | None = None,
    following: Neighbour | None = None,
    charts: list[tuple[str, str]] | None = None,
) -> str:
    """Render a self-contained page from one serialized column profile. ``previous``
    and ``following`` link the pages of the neighbouring columns, when they exist;
    ``charts`` the chart pages that name the column, as ``(title, href)``."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/column.html").read_text(encoding="utf-8")
    )
    page = column_page(column, previous, following)
    every = {anchor for _, anchors in COLUMN_READING_ORDER for anchor in anchors}
    absent = {"shape"} if page.shape is None else set()
    if not dataset.rows.rows:
        absent.add("sample")
    ids = [item.id for item in profile.report.datasets]
    prefix = f"d{ids.index(dataset.id) + 1}-" if len(ids) > 1 and dataset.id in ids else ""
    rendered = template.render(
        report=profile,
        ds=dataset,
        column=column,
        page=page,
        reading=reading_lines(dataset.guide, column.id),
        numbers=section_numbers(every - absent, COLUMN_READING_ORDER),
        # The rows of this column in the report: its Column overview and Column quality.
        report_rows={
            "summary": f"{report_href}#{prefix}sum-{column.id}",
            "quality": f"{report_href}#{prefix}q-{column.id}",
        },
        report_href=report_href,
        charts=charts or [],
        tabalyst_version=get_version(),
        diagnostics=[
            item for item in dataset.limits.diagnostics if item.path == column.path
        ],
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        **_labels(),
    )
    return re.sub(r"(?m)^[ \t]+$", "", rendered)


def render_insights_report(
    profile: ReportProfile,
    *,
    column_links: dict[tuple[str, str], str],
    views: list[DatasetView] | None = None,
) -> str:
    """Render the main page of Tabalyst Insights from the report profile alone: the
    Columns table of the report, each column linking to its page in ``column_links``.
    ``views`` are the ``dataset_views`` of ``profile`` when the caller has them."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/insights_index.html").read_text(encoding="utf-8")
    )
    datasets = views if views is not None else dataset_views(profile)
    several = len(datasets) > 1
    return template.render(
        report=profile,
        # Element ids are prefixed only when the page shows several datasets, as in the report.
        views=[
            {"ds": dataset, "px": f"d{index}-" if several else ""}
            for index, dataset in enumerate(datasets, start=1)
        ],
        tabalyst_version=get_version(),
        source_stem=Path(profile.source.name).stem,
        source_suffix=Path(profile.source.name).suffix,
        **_labels(),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        column_links=column_links,
    )


def render_insights_column(
    profile: ReportProfile,
    dataset: DatasetView,
    column: ColumnView,
    index_href: str,
    previous: Neighbour | None = None,
    following: Neighbour | None = None,
    charts: InsightsCharts | None = None,
) -> str:
    """Render the Tabalyst Insights page of one column: the header and the summary of
    its page in the report, for a numeric column the sections of
    ``insights_numeric`` (key figures, histograms, categories, tables) for a date
    column the one of ``insights_dates`` (records per period) and for a category column
    the one of ``insights_categories`` (the numeric columns by category).
    ``index_href`` links back to the main page; ``charts`` says how the charts draw
    the categories (the defaults without it)."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/insights_column.html").read_text(encoding="utf-8")
    )
    categories = category_dashboard(profile, dataset, column)
    rendered = template.render(
        report=profile,
        ds=dataset,
        column=column,
        page=column_page(column, previous, following),
        reading=reading_lines(dataset.guide, column.id),
        report_href=index_href,
        charts=[],
        numeric=numeric_dashboard(profile, dataset, column),
        dates=date_dashboard(profile, dataset, column),
        categories=categories,
        texts=text_dashboard(profile, dataset, column, has_category=categories is not None),
        identifiers=identifier_dashboard(profile, dataset, column),
        library=ECHARTS,
        colored=(charts or InsightsCharts()).max_colored_categories,
        tabalyst_version=get_version(),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        insights_js=insights_script(),
        **_labels(),
    )
    return re.sub(r"(?m)^[ \t]+$", "", rendered)


def render_chart_page(
    profile: ReportProfile,
    topic: str,
    sections: list[MissingSection],
    report_href: str,
) -> str:
    """Render the chart page of ``topic`` from the report JSON alone: one section per
    dataset, each with its tables and the data its chart draws. The page loads
    ``ECHARTS`` from a CDN (``docs/dev/report/chart-pages.md`` 5)."""
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/charts.html").read_text(encoding="utf-8")
    )
    rendered = template.render(
        report=profile,
        title=gettext(TOPIC_TITLES[topic]),
        sections=sections,
        report_href=report_href,
        library=ECHARTS,
        share=lambda part, whole: num(part / whole if whole else 0, ".1%" if whole else ".0%"),
        tabalyst_version=get_version(),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        charts_js=chart_script("charts"),
        **_labels(),
    )
    return re.sub(r"(?m)^[ \t]+$", "", rendered)


def render_relationships_page(
    profile: ReportProfile,
    sections: Sequence[RelationshipSection],
    report_href: str,
) -> str:
    """Render the dedicated ``charts-relationships.html`` page strictly from ``sections``.

    Loads ``ECHARTS`` from CDN with SRI while keeping all HTML tables, cards, and
    client-side filter/sort metadata readable without JavaScript or network access.
    """
    resources = files("tabalyst")
    template = _environment().from_string(
        resources.joinpath("templates/charts_relationships.html").read_text(
            encoding="utf-8"
        )
    )
    rendered = template.render(
        report=profile,
        title=gettext(TOPIC_TITLES["relationships"]),
        sections=sections,
        report_href=report_href,
        library=ECHARTS,
        tabalyst_version=get_version(),
        theme_css=resources.joinpath("static/theme.css").read_text(encoding="utf-8"),
        report_js=script(),
        charts_relationships_js=chart_script("charts_relationships"),
        **_labels(),
    )
    return re.sub(r"(?m)^[ \t]+$", "", rendered)
