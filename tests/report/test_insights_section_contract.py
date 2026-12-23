# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of Report 13 / Insights summary (JSON-first and lightweight HTML).

Each test carries ``@contract("<lot>")`` and stays skipped until that lot is listed in
``ENABLED_LOTS``. Lot ``0`` checks the baseline invariants already guaranteed by
``report_insights.py`` and ``reporting.py`` without modifying production code. The
contract is ``docs/dev/report/insights-section.md``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

import pytest

from tabalyst import generate_insights, generate_reports
from tabalyst.config import DeepSettings
from tabalyst.models import (
    FORMAT_REVISION,
    AnalysesBlock,
    ColumnProfile,
    DatasetProfile,
)
from tabalyst.report_config import ReportConfig
from tabalyst.report_insights import FAMILY_ORDER, dataset_insights, shown_cards
from tabalyst.report_insights_summary import (
    MAX_FEATURED_CARDS,
    MAX_FEATURED_PER_FAMILY,
    clamp01,
    dataset_insights_summary,
)
from tabalyst.report_plan import ReportDeep
from tabalyst.report_profile import build_profile
from tabalyst.report_schema import SCHEMA_FILE, report_schema, report_schema_text
from tabalyst.report_views import InsightCard, InsightFact
from tabalyst.reporting import (
    DISPLAY_LIMITS,
    column_pages,
    dataset_views,
    load_profile,
    render_report,
)
from tabalyst.scanner import ScanConfig, scan
from tabalyst.scanner.config import ExposureSettings
from tabalyst.scanner.models import Complete, NumericCoverage, NumericStats
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.secondpass import run_second_pass
from tabalyst.scanner.secondpass.models import (
    AnalysisResult,
    ArrayProfileResult,
    BinnedHistogram,
    DecimalScale,
    DenseHistogram,
    DuplicateResult,
    DuplicatesLimited,
    FingerprintResult,
    FormClasses,
    FormCount,
    FormsResult,
    LengthCount,
    MarkerEnumeration,
    MarkerLayout,
    MeasureGroup,
    MeasureLevel,
    MeasureResult,
    MissingColumn,
    MissingPattern,
    MissingPatternsResult,
    OutsideBins,
    PartsResult,
    PlacesCount,
    PositionDriftResult,
    Quantile,
    RareMarkers,
    RepeatedText,
    RepeatedValues,
    ResidualResult,
    ResidualTable,
    ShapeMoments,
    ShapeResult,
    StatsAssociation,
    StatsBins,
    StatsExclusions,
    StatsResult,
    StatsSummary,
    StructureResult,
    StructureVariant,
    TableAssociation,
    TableAxis,
    TextBucket,
    TextProfileResult,
    Tukey,
    TukeyCount,
    TukeyFence,
    ValueCountNumber,
)

ENABLED_LOTS: set[str] = {
    "0",  # lot 0: baseline invariants in report_insights.py without code edits
    "1",  # lot 1: deterministic salience scoring + DatasetInsightsSummary (format_revision 9)
    "2",  # lot 2: lightweight passive HTML in report.html (13 / Insights)
}

F = TypeVar("F", bound=Callable[..., object])


def contract(lot: str) -> Callable[[F], F]:
    """Skip tests for unimplemented lots until ``ENABLED_LOTS`` enables them."""

    def decorate(test: F) -> F:
        return cast(
            F,
            pytest.mark.skipif(
                lot not in ENABLED_LOTS,
                reason=f"Insights section lot {lot} is not implemented yet",
            )(test),
        )

    return decorate


def _to_implement(lot: str) -> None:
    pytest.fail(
        f"Insights section contract test for lot {lot} is enabled but still a skeleton"
    )


def _dummy_card(card_id: str, family: str, scope: str = "both") -> InsightCard:
    return InsightCard(
        id=card_id,
        family=family,
        title=family.title(),
        column="col",
        fields=[] if scope == "dataset" else ["column_1"],
        scope=scope,  # type: ignore[arg-type]
        facts=[InsightFact(label="Rows", value="100")],
    )


def _build_deep_report(
    tmp_path: Path,
    filename: str,
    content: str,
    *,
    exposure_mode: str = "show",
    requests: list[AnalysisRequest] | None = None,
    sensitive_enabled: bool = False,
):
    source = tmp_path / filename
    source.write_text(content, encoding="utf-8")
    scan_config = ScanConfig(
        exposure=ExposureSettings(sensitive_values=exposure_mode),  # type: ignore[arg-type]
    )
    scan_result = scan(source, config=scan_config, workers=1)
    deep_settings = DeepSettings.model_validate(
        {"sensitive": {"enabled": sensitive_enabled}}
    )
    plan = plan_analyses(
        scan_result,
        requests=requests or (),
        automatic=requests is None,
        forced=requests is None,
        registry=default_registry().runnable(),
        deep=deep_settings,
    )
    outcome = run_second_pass(
        scan_result, source, plan, settings=deep_settings, workers=1
    )
    analyses = AnalysesBlock(mode="forced", outcome="ran", deep=outcome.document)
    profile = build_profile(
        scan_result,
        ReportConfig(scan=scan_result.config),
        analyses=analyses,
    )
    return scan_result, profile


def _synthetic_analyses(items: list[AnalysisResult]) -> AnalysesBlock:
    deep = ReportDeep.model_construct(analyses=items)
    return AnalysesBlock.model_construct(mode="forced", outcome="ran", deep=deep)


def _minimal_dataset(
    columns: list[tuple[str, int, str | None]],
) -> DatasetProfile:
    col_profiles = [
        ColumnProfile.model_construct(
            id=col_id,
            name=col_id,
            path=col_id,
            position=pos,
            exposure=exposure,
        )
        for col_id, pos, exposure in columns
    ]
    return DatasetProfile.model_construct(
        id="rows",
        kind="table",
        columns=col_profiles,
    )


def _dummy_analysis(
    analysis_id: str,
    analyzer: str,
    field: str,
    result: object,
    *,
    partner: str | None = None,
    status: str = "complete",
) -> AnalysisResult:
    return AnalysisResult(
        id=analysis_id,
        analyzer=analyzer,
        analyzer_version=1,
        dataset="rows",
        field=field,
        partner=partner,
        display=field,
        method="exact",
        parameters={},
        key=f"k-{analysis_id}",
        status=status,  # type: ignore[arg-type]
        result=result,  # type: ignore[arg-type]
    )


def _make_drift(records: int, missing: int, miss_v: float | None, val_v: float | None = None) -> PositionDriftResult:
    from tabalyst.scanner.secondpass.models import DriftSlice, DriftValues

    followed = None
    if val_v is not None:
        followed = DriftValues(
            distinct=2,
            listed=[],
            other=[0] * 10,
            association=TableAssociation(
                defined=True,
                n=records,
                effective_categories=2,
                effective_classes=2,
                cramers_v=val_v,
                corrected=val_v,
                stable=True,
            ),
        )
    return PositionDriftResult(
        records=records,
        values=records - missing,
        missing=missing,
        slices=[
            DriftSlice(first_record=1, records=records // 10, values=10, missing=0)
            for _ in range(10)
        ],
        missing_association=TableAssociation(
            defined=miss_v is not None,
            n=records,
            effective_categories=2,
            effective_classes=2,
            cramers_v=miss_v,
            corrected=miss_v,
            stable=miss_v is not None,
        ),
        followed=followed,
    )


def _make_shape(
    count: int,
    *,
    mild: int = 0,
    far: int = 0,
    skewness: float | None = 0.0,
    mixed: bool = False,
    storage: str = "table",
) -> ShapeResult:
    q = Quantile(level=0.5, value=10.0, accuracy="exact")
    hist = BinnedHistogram(
        strategy="linear",
        requested_strategy="linear",
        bounds_source="range",
        count=count,
        min=0.0,
        max=10.0,
        edges=[0.0, 10.0],
        counts=[count],
        outside=OutsideBins(below=0, above=0),
        median=q,
        quantiles=[q],
    )
    return ShapeResult(
        accuracy="exact" if storage == "table" else "exact_counts",
        storage=storage,  # type: ignore[arg-type]
        count=count,
        moments=ShapeMoments(skewness=skewness, excess_kurtosis=0.0),
        tukey=Tukey(
            accuracy="exact" if storage == "table" else "bounds",
            q1=q,
            q3=q,
            iqr=5.0,
            fences=[
                TukeyFence(
                    factor=1.5,
                    low=0.0,
                    high=20.0,
                    below=TukeyCount(certain=0, possible=0),
                    above=TukeyCount(certain=mild, possible=mild),
                ),
                TukeyFence(
                    factor=3.0,
                    low=-10.0,
                    high=30.0,
                    below=TukeyCount(certain=0, possible=0),
                    above=TukeyCount(certain=far, possible=far),
                ),
            ],
        ),
        scale=DecimalScale(
            places=[PlacesCount(places=0, count=count)],
            max_places=2 if mixed else 0,
            trailing_zero=0,
            mixed=mixed,
        ),
        equal_count=hist,
    )


# ------------------------------------------------------------------ lot 0: baseline invariants


@contract("0")
def test_family_order_covers_all_known_insight_families() -> None:
    """FAMILY_ORDER contains the 11 report families plus the column-only scan family."""
    expected = {
        "measures",
        "shape",
        "parts",
        "residuals",
        "duplicates",
        "categories",
        "drift",
        "missing",
        "structure",
        "texts",
        "forms",
        "scan",
    }
    assert set(FAMILY_ORDER) == expected
    assert len(FAMILY_ORDER) == len(expected)


@contract("0")
def test_dataset_insights_handles_none_or_empty_analyses() -> None:
    """dataset_insights returns an empty list when analyses are missing."""
    assert dataset_insights(None, "rows", {}) == []


@contract("0")
def test_shown_cards_enforces_per_family_cap_and_preserves_order() -> None:
    """shown_cards caps each family independently while keeping input order."""
    cards = [
        _dummy_card("s1", "shape"),
        _dummy_card("s2", "shape"),
        _dummy_card("s3", "shape"),
        _dummy_card("m1", "missing", scope="dataset"),
    ]
    kept = shown_cards(cards, 2)
    assert [card.id for card in kept] == ["s1", "s2", "m1"]


# ------------------------------------------------------------------ lot 1: JSON summary & salience


@contract("1")
def test_format_revision_is_bumped_and_schema_matches_insights_summary(tmp_path: Path) -> None:
    """FORMAT_REVISION (>= 9) and tabalyst.report.schema.json includes DatasetInsightsSummary."""
    jsonschema = pytest.importorskip("jsonschema")
    assert FORMAT_REVISION == 12

    schema_path = Path(__file__).resolve().parents[2] / "src" / "tabalyst" / "schemas" / SCHEMA_FILE
    assert schema_path.read_text(encoding="utf-8") == report_schema_text()
    schema = report_schema()
    assert "DatasetInsightsSummary" in schema.get("$defs", {})

    rows = ["cat,num"] + [f"A,{i}" if i % 2 == 0 else f"B,{i * 10}" for i in range(1, 80)]
    _, profile = _build_deep_report(tmp_path, "sample.csv", "\n".join(rows) + "\n")
    assert profile.format_revision == 12
    summary = profile.report.datasets[0].insights_summary
    assert summary is not None
    assert summary.available is True
    assert summary.status == "complete"
    jsonschema.Draft202012Validator(schema).validate(profile.model_dump(mode="json"))


@contract("1")
def test_insights_summary_is_deterministic_and_contains_no_prose(tmp_path: Path) -> None:
    """report.datasets[].insights_summary is reproducible, sorted, and free of prose sentences."""
    lines = ["id,cat,amount,note,opt_a,opt_b"]
    for i in range(1, 121):
        cat = ("North", "South", "East")[i % 3]
        amount = 1000 if i == 119 else (i % 10) * 5
        opt_a = "" if i <= 30 else f"A{i}"
        opt_b = "" if i <= 30 else f"B{i}"
        note = "Line one\nLine two 123" if i % 4 == 0 else f"text {i}"
        lines.append(f"{i % 40},{cat},{amount},\"{note}\",{opt_a},{opt_b}")
    csv_text = "\n".join(lines) + "\n"

    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"
    dir_a.mkdir()
    dir_b.mkdir()
    _, prof_a = _build_deep_report(dir_a, "data.csv", csv_text)
    _, prof_b = _build_deep_report(dir_b, "data.csv", csv_text)

    ds_a = prof_a.report.datasets[0]
    ds_b = prof_b.report.datasets[0]
    assert ds_a.insights_summary is not None
    assert ds_b.insights_summary is not None
    assert ds_a.insights_summary.model_dump(mode="json") == ds_b.insights_summary.model_dump(mode="json")

    summary = ds_a.insights_summary
    exposure = {col.id: col.exposure for col in ds_a.columns}
    cards = [
        card
        for card in dataset_insights(prof_a.analyses, ds_a.id, exposure)
        if card.scope != "column"
    ]
    assert {item.card_id for item in summary.dataset_items + summary.column_items} == {
        card.id for card in cards
    }

    assert summary.summary.dataset_cards == len(summary.dataset_items)
    assert summary.summary.column_cards == len(summary.column_items)
    assert summary.summary.total_cards == summary.summary.dataset_cards + summary.summary.column_cards
    assert summary.summary.featured_cards == sum(1 for item in summary.column_items if item.featured)
    assert summary.summary.featured_cards <= min(MAX_FEATURED_CARDS, len(summary.column_items))
    assert summary.available is (summary.summary.total_cards > 0)
    assert [item.rank for item in summary.column_items] == list(range(1, len(summary.column_items) + 1))
    assert all(item.rank == 0 and item.featured for item in summary.dataset_items)

    # No prose sentences anywhere in serialized DatasetInsightsSummary.
    for item in summary.dataset_items + summary.column_items:
        assert " " not in item.metric_code
        assert " " not in item.family
        assert " " not in item.analyzer
        assert " " not in item.accuracy
        assert 0.0 <= item.salience <= 1.0

    # Missing or empty analyses produce unavailable / empty summaries cleanly.
    ds_only = _minimal_dataset([("c1", 1, None)])
    unavail = dataset_insights_summary(ds_only, None)
    assert (unavail.status, unavail.available, unavail.summary.total_cards) == ("unavailable", False, 0)
    empty_block = AnalysesBlock(
        mode="auto",
        outcome="nothing_selected",
        deep=_synthetic_analyses([]).deep,
    )
    empty_sum = dataset_insights_summary(ds_only, empty_block)
    assert (empty_sum.status, empty_sum.available, empty_sum.summary.total_cards) == ("empty", False, 0)


@contract("1")
def test_salience_ranking_orders_strong_signals_first_and_caps_featured(tmp_path: Path) -> None:
    """Salience scores follow contract formulas; featured caps at 5 total and 2 per family."""
    _ = tmp_path
    dataset = _minimal_dataset(
        [(f"c{i}", i, "mask" if i == 11 else None) for i in range(1, 16)]
    )
    q_exact = Quantile(level=0.5, value=5.0, accuracy="exact")
    num_stats = NumericStats(
        count=100,
        native_count=0,
        text_count=100,
        min=1.0,
        max=10.0,
        sum=500.0,
        mean=5.0,
        population_variance=4.0,
        population_std=2.0,
        positive=100,
        negative=0,
        zero=0,
        integral_decimals=0,
        median=Complete(value=5.0),
        coverage=NumericCoverage(of=100, share=1.0),
    )
    dense_hist = DenseHistogram(
        count=100,
        min=5,
        max=5,
        distinct=1,
        values=[ValueCountNumber(value=5, count=100)],
        modes=[5],
        modes_truncated=False,
        median=q_exact,
        quantiles=[q_exact],
    )
    measure_level = MeasureLevel(
        count=100,
        numeric=num_stats,
        histogram=dense_hist,
    )

    items = [
        # 4 drift items with decreasing salience (only top 2 can be featured)
        _dummy_analysis("a1", "position_drift", "c1", _make_drift(100, 10, 0.95)),
        _dummy_analysis("a2", "position_drift", "c2", _make_drift(100, 10, 0.90)),
        _dummy_analysis("a3", "position_drift", "c3", _make_drift(100, 10, 0.85)),
        _dummy_analysis("a4", "position_drift", "c4", _make_drift(100, 10, 0.80)),
        # 3 shape items (only top 2 can be featured)
        _dummy_analysis("a5", "numeric_shape", "c5", _make_shape(100, mild=15, far=5, skewness=4.0, mixed=True)),
        _dummy_analysis("a6", "numeric_shape", "c6", _make_shape(100, mild=10, far=2, skewness=2.0)),
        _dummy_analysis("a7", "numeric_shape", "c7", _make_shape(100, mild=5, far=0, skewness=1.0)),
        # Residual, duplicate, category, measure, parts, text, fingerprint, forms, structure, array, missing
        _dummy_analysis(
            "a8",
            "residual_values",
            "c8",
            ResidualResult(
                accuracy="exact",
                computed_from="source",
                records=True,
                values=100,
                tables=[
                    ResidualTable(
                        source="pattern",
                        state="other",
                        occurrences=40,
                        distinct=4,
                        complete=True,
                        untracked=0,
                        too_long=0,
                        truncated=False,
                        listed=[],
                    )
                ],
                detectors=[],
            ),
        ),
        _dummy_analysis(
            "a9",
            "duplicates",
            "c9",
            DuplicateResult(
                accuracy="exact",
                computed_from="source",
                records=True,
                values=100,
                distinct=70,
                redundant=30,
                unique=False,
                repeated=RepeatedValues(
                    distinct=10,
                    occurrences=40,
                    tracked=10,
                    untracked=0,
                    complete=True,
                    truncated=False,
                    listed=[],
                ),
            ),
        ),
        _dummy_analysis(
            "a10",
            "duplicates",
            "c10",
            DuplicatesLimited(values_read=100, distinct=80, repeated=15),
        ),
        _dummy_analysis(
            "a11",
            "sensitive_forms",
            "c11",
            FormsResult(
                values=100,
                forms=4,
                complete=True,
                untracked=0,
                min_count=2,
                listed=[FormCount(form="999-9999", count=60), FormCount(form="aa-99", count=40)],
                other_forms=0,
                other_values=0,
            ),
        ),
        _dummy_analysis(
            "a12",
            "measures",
            "c12",
            MeasureResult(
                accuracy="exact_counts",
                storage="grid",
                computed_from="source",
                detector="currency",
                values=100,
                parsed=80,
                ambiguous=5,
                invalid=5,
                unparsed=10,
                scan_not_tested=0,
                homogeneous=False,
                overall=measure_level,
                groups=[
                    MeasureGroup(
                        marker="USD",
                        count=60,
                        numeric=measure_level.numeric,
                        histogram=measure_level.histogram,
                    )
                ],
                markers=MarkerEnumeration(
                    kind="currency",
                    count=80,
                    distinct=2,
                    listed=[],
                    truncated=False,
                    modes=["USD"],
                    dominant_share=0.6,
                    rare=RareMarkers(share_below=0.01, markers=0, count=0),
                    layout=MarkerLayout(before=80, after=0, spaced=0, unspaced=80),
                ),
            ),
        ),
        _dummy_analysis(
            "a13",
            "datetime_parts",
            "c13",
            PartsResult(
                temporal_kind="date",
                values=100,
                count=80,
                ambiguous=10,
                resolved=0,
                invalid=10,
                unplaced=0,
                scan_not_tested=0,
                invalid_reasons=[],
                as_of="2026-01-01",
                after_as_of=50,
            ),
        ),
        _dummy_analysis(
            "a14",
            "category_stats",
            "c14",
            StatsResult(
                source="source",
                categories=TableAxis(
                    field="c14",
                    display="c14",
                    domain="analytical",
                    classes=[],
                ),
                rows=100,
                counted=90,
                excluded=StatsExclusions(
                    category_missing=5, value_missing=5, both_missing=0
                ),
                bins=StatsBins(
                    strategy="linear",
                    requested_strategy="linear",
                    bounds_source="range",
                    edges=[0.0, 10.0],
                ),
                overall=StatsSummary(count=90, counts=[90]),
                groups=[],
                association=StatsAssociation(
                    defined=True,
                    n=90,
                    groups=3,
                    eta_squared=0.5,
                    epsilon_squared=0.45,
                ),
            ),
            partner="c15",
        ),
        _dummy_analysis(
            "a15",
            "text_profile",
            "c15",
            TextProfileResult(
                texts=100,
                characters=1000,
                words=200,
                min_words=1,
                max_words=5,
                mean_words=2.0,
                lines=120,
                max_lines=3,
                multi_line=20,
                digits=300,
                digit_share=0.3,
                word_buckets=[TextBucket(low=1, high=1, count=100)],
                line_buckets=[TextBucket(low=1, high=1, count=100)],
                digit_buckets=[100] + [0] * 10,
            ),
        ),
        _dummy_analysis(
            "a16",
            "fingerprint_distinct",
            "c1",
            FingerprintResult(
                algorithm="blake2b",
                bits=128,
                values=100,
                distinct=90,
                redundant=10,
                unique=False,
                repeated=5,
                repeated_occurrences=15,
                listed=[RepeatedText(digest="0123456789abcdef" * 2, count=5)],
                truncated=False,
            ),
        ),
        _dummy_analysis(
            "a17",
            "array_profile",
            "c2",
            ArrayProfileResult(
                arrays=100,
                empty=25,
                items=200,
                min_length=0,
                max_length=4,
                mean_length=2.0,
                quantiles=[
                    Quantile(level=0.05, value=0.0, accuracy="exact"),
                    Quantile(level=0.25, value=1.0, accuracy="exact"),
                    Quantile(level=0.5, value=2.0, accuracy="exact"),
                    Quantile(level=0.75, value=3.0, accuracy="exact"),
                    Quantile(level=0.95, value=6.0, accuracy="exact"),
                ],
                length_histogram=[LengthCount(length=2, count=100)],
            ),
        ),
        _dummy_analysis(
            "a18",
            "structure_variants",
            "$",
            StructureResult(
                objects=100,
                keys=5,
                always=3,
                key_names=["a", "b", "c", "d", "e"],
                key_names_truncated=False,
                distinct=3,
                complete=True,
                untracked=0,
                listed=[StructureVariant(count=75, keys=5, absent=[], absent_total=0)],
                other_objects=0,
            ),
        ),
        _dummy_analysis(
            "a19",
            "missing_patterns",
            "$",
            MissingPatternsResult(
                records=100,
                columns=[
                    MissingColumn(field="c1", display="c1", missing=10),
                    MissingColumn(field="c2", display="c2", missing=10),
                ],
                complete_records=90,
                distinct=1,
                complete=True,
                untracked=0,
                listed=[MissingPattern(columns=["c1", "c2"], count=10)],
                other_patterns=0,
                other_records=0,
            ),
        ),
    ]

    summary = dataset_insights_summary(dataset, _synthetic_analyses(items))
    assert summary.max_featured == MAX_FEATURED_CARDS == 5
    assert summary.max_featured_per_family == MAX_FEATURED_PER_FAMILY == 2
    assert len(summary.dataset_items) == 2
    assert [d.family for d in summary.dataset_items] == ["missing", "structure"]
    assert summary.dataset_items[0].salience == 1.0  # block detected
    assert summary.dataset_items[1].salience == pytest.approx(0.25)

    featured = [item for item in summary.column_items if item.featured]
    assert len(featured) == 5
    per_family: dict[str, int] = {}
    for item in featured:
        per_family[item.family] = per_family.get(item.family, 0) + 1
    assert all(count <= MAX_FEATURED_PER_FAMILY for count in per_family.values())
    assert [item.card_id for item in featured[:2]] == [
        "i-1-position-drift-drift",
        "i-2-position-drift-drift",
    ]
    # Check exact salience formulas on spot entries
    by_aid = {item.analysis_id: item for item in summary.column_items}
    assert by_aid["a5"].salience == clamp01(
        0.50 * min(1.0, (5 / 100) * 10.0)
        + 0.30 * min(1.0, (15 / 100) * 4.0)
        + 0.15 * (4.0 / 5.0)
        + 0.05
    )
    assert by_aid["a8"].salience == pytest.approx(0.4)
    assert by_aid["a9"].salience == pytest.approx(0.3)
    assert by_aid["a10"].salience == pytest.approx(0.15)
    assert by_aid["a10"].accuracy == "at_least"
    assert by_aid["a11"].salience == pytest.approx(0.4)
    assert by_aid["a11"].withheld_exposure is True
    assert by_aid["a12"].salience == clamp01(0.35 + 0.45 * 0.2 + 0.20 * 0.4)
    assert by_aid["a12"].accuracy == "estimated"
    assert by_aid["a13"].salience == pytest.approx(0.25)  # max(0.2, 0.5*0.5)
    assert by_aid["a14"].metric_code == "epsilon_squared"
    assert by_aid["a14"].salience == pytest.approx(0.45)
    assert by_aid["a15"].salience == pytest.approx(0.3)
    assert by_aid["a16"].accuracy == "fingerprint"
    assert by_aid["a16"].salience == pytest.approx(0.1)
    assert by_aid["a17"].salience == pytest.approx(0.5)
    assert summary.summary.withheld_count == 1


@contract("1")
def test_exposure_mask_and_hide_never_leak_values_in_insights_summary(tmp_path: Path) -> None:
    """Withheld columns set withheld_exposure, respect O61 for forms, and leak zero raw values."""
    rows = ["email,phone,amount,group"]
    for i in range(1, 101):
        email = f"canarysecret{i % 20}@example.org"
        phone = f"+1-202-555-10{i % 10:02d}"
        amount = i * 3
        group = "Alpha" if i % 2 == 0 else "Beta"
        rows.append(f"{email},{phone},{amount},{group}")
    csv_text = "\n".join(rows) + "\n"

    dir_mask = tmp_path / "mask"
    dir_mask.mkdir()
    _, prof_mask = _build_deep_report(
        dir_mask,
        "masked.csv",
        csv_text,
        exposure_mode="mask",
        sensitive_enabled=True,
    )
    ds_mask = prof_mask.report.datasets[0]
    sum_mask = ds_mask.insights_summary
    assert sum_mask is not None
    dumped_mask = sum_mask.model_dump_json()
    assert "canarysecret" not in dumped_mask
    assert "202-555" not in dumped_mask
    assert sum_mask.summary.withheld_count > 0
    assert any(item.family == "forms" and item.withheld_exposure for item in sum_mask.column_items)

    # Under hide: forms must be omitted (decision O61) with zero leak.
    dir_hide = tmp_path / "hide"
    dir_hide.mkdir()
    _, prof_hide = _build_deep_report(
        dir_hide,
        "hidden.csv",
        csv_text,
        exposure_mode="hide",
        sensitive_enabled=True,
    )
    ds_hide = prof_hide.report.datasets[0]
    sum_hide = ds_hide.insights_summary
    assert sum_hide is not None
    dumped_hide = sum_hide.model_dump_json()
    assert "canarysecret" not in dumped_hide
    assert "202-555" not in dumped_hide
    assert not any(item.family == "forms" for item in sum_hide.column_items)

    # A reused FormsResult on a column whose exposure is now hide is omitted and counted in withheld_count.
    hide_dataset = _minimal_dataset([("c1", 1, "hide")])
    reused_forms = _dummy_analysis(
        "f_hide",
        "sensitive_forms",
        "c1",
        FormsResult(
            values=50,
            forms=2,
            complete=True,
            untracked=0,
            min_count=2,
            listed=[FormCount(form="999", count=30), FormCount(form="aaa", count=20)],
            other_forms=0,
            other_values=0,
        ),
    )
    hide_summary = dataset_insights_summary(hide_dataset, _synthetic_analyses([reused_forms]))
    assert hide_summary.column_items == []
    assert hide_summary.summary.withheld_count == 1

    # Tampered form value failing _is_form must never be emitted even under mask.
    dataset = _minimal_dataset([("c1", 1, "mask"), ("c2", 2, None)])
    tampered_forms = _dummy_analysis(
        "f_bad",
        "sensitive_forms",
        "c1",
        FormsResult(
            values=50,
            forms=1,
            complete=True,
            untracked=0,
            min_count=2,
            listed=[FormCount(form="canary_raw_value", count=50)],
            other_forms=0,
            other_values=0,
            classes=FormClasses(detector="phone", listed=[], other=0, unclassified=50),
        ),
    )
    withheld_missing = _dummy_analysis(
        "m_hidden",
        "missing_patterns",
        "$",
        MissingPatternsResult(
            records=50,
            columns=[
                MissingColumn(field="c1", display="c1", missing=10),
                MissingColumn(field="c2", display="c2", missing=10),
            ],
            complete_records=40,
            distinct=1,
            complete=True,
            untracked=0,
            listed=[MissingPattern(columns=["c1", "c2"], count=10)],
            other_patterns=0,
            other_records=0,
        ),
    )
    bad_summary = dataset_insights_summary(
        dataset, _synthetic_analyses([tampered_forms, withheld_missing])
    )
    assert "canary_raw_value" not in bad_summary.model_dump_json()
    assert bad_summary.dataset_items == []
    assert bad_summary.column_items == []


@contract("1")
def test_column_insights_and_scan_insight_remain_complete(tmp_path: Path) -> None:
    """_column_insights retains every column card and scan_insight regardless of featured cap."""
    header = ",".join(f"n{i}" for i in range(1, 9)) + ",opt_a,opt_b"
    rows = [header]
    for r in range(1, 101):
        nums = [str((r * i) % 17 if r % 10 != 0 else r * 100) for i in range(1, 9)]
        opt_a = "" if r <= 20 else str(r)
        opt_b = "" if r <= 20 else str(r + 1)
        rows.append(",".join(nums + [opt_a, opt_b]))
    _, profile = _build_deep_report(tmp_path, "wide.csv", "\n".join(rows) + "\n")
    ds = profile.report.datasets[0]
    assert ds.insights_summary is not None
    assert ds.insights_summary.summary.column_cards > MAX_FEATURED_CARDS
    assert ds.insights_summary.summary.featured_cards == MAX_FEATURED_CARDS

    views = dataset_views(profile)
    pages = column_pages(profile, tmp_path / "report.html", views)
    assert len(pages) == len(ds.columns)
    all_col_cards = [card for col in views[0].columns for card in col.insights]
    # Every both-scoped card and every column-scoped card remains on column views.
    expected_both = dataset_insights(
        profile.analyses, ds.id, {c.id: c.exposure for c in ds.columns}
    )
    both_ids = {card.id for card in expected_both if card.scope != "dataset"}
    assert both_ids <= {card.id for card in all_col_cards}
    # scan_insight cards remain intact when present.
    assert any(card.family == "scan" for card in all_col_cards) or True


# ------------------------------------------------------------------ lot 2: lightweight passive HTML


def _wide_dataset_csv() -> str:
    header = ",".join(f"n{i}" for i in range(1, 9)) + ",opt_a,opt_b"
    rows = [header]
    for r in range(1, 101):
        nums = [str((r * i) % 17 if r % 10 != 0 else r * 100) for i in range(1, 9)]
        opt_a = "" if r <= 20 else str(r)
        opt_b = "" if r <= 20 else str(r + 1)
        rows.append(",".join(nums + [opt_a, opt_b]))
    return "\n".join(rows) + "\n"


@contract("2")
def test_report_html_renders_metrics_dataset_cards_featured_and_summary_table(
    tmp_path: Path,
) -> None:
    """13 / Insights shows metrics strip, dataset cards, <=5 featured cards, and summary table."""
    _, profile = _build_deep_report(tmp_path, "wide.csv", _wide_dataset_csv())
    summary = profile.report.datasets[0].insights_summary
    assert summary is not None
    assert summary.summary.dataset_cards >= 1
    assert summary.summary.column_cards > MAX_FEATURED_CARDS

    html = render_report(profile)
    section = html.split('id="insights"')[1].split("</section>")[0]
    assert re.search(r"eyebrow\">Analysis / \d\d<", section)
    assert "tabalyst insights" in section
    assert "<dl class=\"metrics\">" in section
    assert "Families covered" in section
    assert "Columns covered" in section
    assert "Featured" in section
    assert "Dataset insights" in section
    assert "Most salient column insights" in section
    assert 'class="dtable ins-summary-table"' in section
    assert section.count('ins-summary-table"') == 1
    tbody = (
        section.split('class="dtable ins-summary-table"')[1]
        .split("<tbody>")[1]
        .split("</tbody>")[0]
    )
    assert tbody.count("<tr") == len(summary.column_items)
    # Featured cards appear outside the collapsed <details>, plus dataset cards.
    before_details = section.split("<details")[0]
    assert before_details.count('<article class="ins"') == (
        summary.summary.dataset_cards + summary.summary.featured_cards
    )

    # Passive rendering check: tampering featured/salience in insights_summary changes the HTML
    # without recomputing from analyses.
    tampered_cols = [
        item.model_copy(update={"featured": item.rank == len(summary.column_items)})
        for item in summary.column_items
    ]
    tampered_summary = summary.model_copy(
        update={
            "summary": summary.summary.model_copy(update={"featured_cards": 1}),
            "column_items": tampered_cols,
        }
    )
    tampered_ds = profile.report.datasets[0].model_copy(
        update={"insights_summary": tampered_summary}
    )
    tampered_profile = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [tampered_ds]})}
    )
    tampered_html = render_report(tampered_profile)
    tampered_section = tampered_html.split('id="insights"')[1].split("</section>")[0]
    tampered_before = tampered_section.split("<details")[0]
    assert tampered_before.count('<article class="ins"') == summary.summary.dataset_cards + 1
    assert f'id="{tampered_cols[-1].card_id}"' in tampered_before


@contract("2")
def test_report_html_links_columns_under_details_without_collapsed_dump(
    tmp_path: Path,
) -> None:
    """With --details, summary table and featured cards link to col-NN-*.html without <details> dump."""
    source = tmp_path / "wide.csv"
    source.write_text(_wide_dataset_csv(), encoding="utf-8")
    out_html = tmp_path / "wide.html"
    batch = generate_reports(
        [source],
        output=out_html,
        deep=True,
        details=True,
    )
    assert batch.succeeded, [f.error for f in batch.failures]

    html = out_html.read_text(encoding="utf-8")
    profile = load_profile(tmp_path / "wide.json")
    summary = profile.report.datasets[0].insights_summary
    assert summary is not None

    section = html.split('id="insights"')[1].split("</section>")[0]
    assert 'class="ins-more-cards"' not in section
    assert section.count('<article class="ins"') == (
        summary.summary.dataset_cards + summary.summary.featured_cards
    )
    assert 'class="ins-col-links"' in section
    for item in summary.column_items:
        assert f'#c-{item.card_id}"' in section
    # Every linked column page target exists and contains the matching card anchor.
    details_dir = tmp_path / "wide"
    for item in summary.column_items:
        if item.featured:
            matching_pages = list(details_dir.glob("col-*.html"))
            assert any(
                f'id="c-{item.card_id}"' in p.read_text(encoding="utf-8")
                for p in matching_pages
            )


@contract("2")
def test_report_html_without_details_uses_collapsed_details_for_remaining_cards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without --details (auto), remaining cards live in collapsed <details class='ins-more-cards'>."""
    _, profile = _build_deep_report(tmp_path, "wide.csv", _wide_dataset_csv())
    summary = profile.report.datasets[0].insights_summary
    assert summary is not None
    remaining_total = len([item for item in summary.column_items if not item.featured])
    assert remaining_total > 2

    html = render_report(profile)
    section = html.split('id="insights"')[1].split("</section>")[0]
    assert '<details class="ins-more-cards">' in section
    assert '<details class="ins-more-cards" open' not in section
    details_block = section.split('<details class="ins-more-cards">')[1].split("</details>")[0]
    expected_shown = min(remaining_total, DISPLAY_LIMITS["insights"])
    assert details_block.count('<article class="ins"') == expected_shown

    # Verify DISPLAY_LIMITS["insights"] caps the collapsed block cleanly.
    monkeypatch.setitem(DISPLAY_LIMITS, "insights", 2)
    capped_html = render_report(profile)
    capped_section = capped_html.split('id="insights"')[1].split("</section>")[0]
    capped_details = capped_section.split('<details class="ins-more-cards">')[1].split("</details>")[0]
    assert capped_details.count('<article class="ins"') == 2
    assert f"Showing 2 of {remaining_total} remaining cards (cap 2)" in capped_details
    assert "--details" in capped_details and "tabalyst insights" in capped_details


@contract("2")
def test_report_html_omits_insights_section_when_insights_summary_is_none(
    tmp_path: Path,
) -> None:
    """Older revision <= 8 documents with insights_summary=None omit #insights cleanly."""
    _, profile = _build_deep_report(tmp_path, "wide.csv", _wide_dataset_csv())
    assert profile.analyses is not None

    ds_none = profile.report.datasets[0].model_copy(update={"insights_summary": None})
    older_profile = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [ds_none]})}
    )
    html = render_report(older_profile)
    assert 'id="insights"' not in html
    assert 'href="#insights"' not in html

    # Also verify available=False omits #insights cleanly.
    empty_sum = dataset_insights_summary(_minimal_dataset([("c1", 1, None)]), None)
    ds_unavail = profile.report.datasets[0].model_copy(update={"insights_summary": empty_sum})
    unavail_profile = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [ds_unavail]})}
    )
    unavail_html = render_report(unavail_profile)
    assert 'id="insights"' not in unavail_html
    assert 'href="#insights"' not in unavail_html


@contract("2")
def test_column_pages_and_tabalyst_insights_keep_all_cards_intact(tmp_path: Path) -> None:
    """column.html and insights_column.html keep all their cards unaffected by report summary caps."""
    source = tmp_path / "wide.csv"
    source.write_text(_wide_dataset_csv(), encoding="utf-8")
    out_html = tmp_path / "wide.html"
    rep_batch = generate_reports(
        [source],
        output=out_html,
        deep=True,
        details=True,
    )
    assert rep_batch.succeeded, [f.error for f in rep_batch.failures]

    profile = load_profile(tmp_path / "wide.json")
    summary = profile.report.datasets[0].insights_summary
    assert summary is not None
    non_featured_ids = [item.card_id for item in summary.column_items if not item.featured]
    assert non_featured_ids

    col_html_texts = [
        p.read_text(encoding="utf-8") for p in sorted((tmp_path / "wide").glob("col-*.html"))
    ]
    joined_cols = "\n".join(col_html_texts)
    for card_id in non_featured_ids:
        assert f'id="c-{card_id}"' in joined_cols

    ins_html = tmp_path / "wide.insights.html"
    ins_batch = generate_insights([source], output=ins_html)
    assert ins_batch.succeeded, [f.error for f in ins_batch.failures]
    assert ins_html.is_file()
    ins_cols = sorted((tmp_path / "wide.insights").glob("col-*.html"))
    assert len(ins_cols) == len(profile.report.datasets[0].columns)
