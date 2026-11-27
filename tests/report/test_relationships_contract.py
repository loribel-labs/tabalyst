# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of Report Relationships (JSON-first and passive HTML), enabled lot by lot.

Each test carries ``@contract("<lot>")`` and stays skipped until that lot is listed in
``ENABLED_LOTS``. Lot ``0`` checks the mathematical invariants already guaranteed by the
current arithmetic helpers without modifying production code. The contract is
``docs/dev/report/relationships.md``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

import pytest

from tabalyst.config import CrosstabSettings
from tabalyst.models import FORMAT_REVISION, AnalysesBlock
from tabalyst.report_config import ReportConfig
from tabalyst.report_profile import build_profile
from tabalyst.report_relations_deduction import LOW_LIFT_THRESHOLD, dataset_relations
from tabalyst.report_schema import report_schema
from tabalyst.scanner import ScanConfig, scan
from tabalyst.scanner.config import ExposureSettings
from tabalyst.scanner.crosstab import baseline_share, purity_forward
from tabalyst.scanner.features import FEATURES
from tabalyst.scanner.planner import AnalysisRequest, default_registry, plan_analyses
from tabalyst.scanner.planner.crosstabs import explicit_proposals, explore_dataset
from tabalyst.scanner.planner.facts import scan_facts
from tabalyst.scanner.secondpass import run_second_pass
from tabalyst.scanner.secondpass.replay import CellReader

ENABLED_LOTS: set[str] = {
    "0",  # lot 0: baseline invariants (pure arithmetic already present)
    "1",  # lot 1: planner & features (FEATURES precedence, value_direction)
    "2",  # lot 2: JSON deductions (DatasetRelations, format_revision 8)
    "3",  # lot 3: passive HTML rendering (12 / Relationships)
}

F = TypeVar("F", bound=Callable[..., object])


def contract(lot: str) -> Callable[[F], F]:
    """Skip tests for unimplemented lots until ``ENABLED_LOTS`` enables them."""

    def decorate(test: F) -> F:
        return cast(
            F,
            pytest.mark.skipif(
                lot not in ENABLED_LOTS,
                reason=f"Relationships lot {lot} is not implemented yet",
            )(test),
        )

    return decorate


def _to_implement(lot: str) -> None:
    pytest.fail(f"Relationships contract test for lot {lot} is enabled but still a skeleton")


# ------------------------------------------------------------------ lot 0: invariants


@contract("0")
def test_purity_forward_is_at_least_baseline_on_non_empty_tables() -> None:
    for table in (
        [[10, 0], [0, 10]],
        [[50, 10], [40, 2]],
        [[8, 4, 2], [3, 9, 1], [0, 0, 5]],
    ):
        forward = purity_forward(table).value
        base = baseline_share(table)
        assert forward is not None and base is not None
        assert forward >= base - 1e-12


@contract("0")
def test_empty_table_has_undefined_baseline_and_purity() -> None:
    assert purity_forward([[0, 0], [0, 0]]).value is None
    assert baseline_share([[0, 0], [0, 0]]) is None


# ------------------------------------------------------------------ lot 1: planner & features


def _scan_csv(tmp_path: Path, header: str, rows: list[str]):
    path = tmp_path / "data.csv"
    path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    config = ScanConfig(exposure=ExposureSettings(sensitive_values="show"))
    return scan(path, config=config, workers=1)


def _display_map(result) -> dict[str, str]:
    return {field.id: field.display for field in result.datasets[0].fields}


@contract("1")
def test_features_precedence_prefers_value_over_derived_features(tmp_path: Path) -> None:
    """FEATURES must prioritize value ahead of pattern, prefix, and length."""
    assert FEATURES == ("value", "pattern", "prefix", "length")

    # 1-1 bijection where pattern, length, prefix, and value all score 1.0.
    rows = [
        "Mr,Male" if i % 2 == 0 else "Ms,Female"
        for i in range(400)
    ]
    result = _scan_csv(tmp_path, "title,gender", rows)
    plan = plan_analyses(result, registry=default_registry().runnable())
    names = _display_map(result)
    tables = [c for c in plan.candidates if c.analyzer == "category_crosstab"]
    selected = [c for c in tables if c.selection.state == "selected"]
    assert [(names[c.field], names[c.partner], c.parameters["feature"]) for c in selected] == [
        ("title", "gender", "value")
    ]
    rejected_derived = [
        c for c in tables if c.selection.state == "rejected" and c.selection.reason == "redundant_feature"
    ]
    assert {"prefix", "length"} <= {c.parameters["feature"] for c in rejected_derived}

    # Even when value is unstable (rare provinces) and prefix merges rare classes into
    # a stable proxy with equal or lower score, value still leads in explore_dataset.
    unstable_dir = tmp_path / "unstable"
    unstable_dir.mkdir()
    prov_rows = []
    rare_names = {f"P{k}": f"Zone{k}x" for k in range(10)}
    for i in range(500):
        if i % 20 == 0 and (i // 20) < 10:
            code = f"P{i // 20}"
            name = rare_names[code]
        elif i % 2 == 0:
            code, name = "QC", "Quebec"
        else:
            code, name = "ON", "Ontario"
        prov_rows.append(f"{code},{name}")
    prov_scan = _scan_csv(unstable_dir, "prov,pname", prov_rows)
    facts = scan_facts(prov_scan)
    _, proposals = explore_dataset(
        prov_scan,
        prov_scan.datasets[0],
        facts,
        CellReader(prov_scan.config),
        CrosstabSettings(),
    )
    leading = [p for p in proposals if not p.redundant]
    assert [(p.first.display, p.second.display, p.feature) for p in leading] == [
        ("prov", "pname", "value")
    ]


@contract("1")
def test_value_direction_prevents_reverse_fallback_to_length_or_prefix(tmp_path: Path) -> None:
    """When both columns offer value, the non-canonical direction does not fall back to length/prefix."""
    # Pair 1: 1-1 bijection (4 distinct each, tie broken by field order).
    # Pair 2: asymmetric low cardinality (contract_type has 3, contract_status has 4).
    types = ["auto", "home", "life"]
    statuses = ["active", "hold", "closed", "pending"]
    provs = [("QC", "Quebec"), ("ON", "Ontario"), ("BC", "British Columbia"), ("AB", "Alberta")]
    rows = []
    for i in range(600):
        p_code, p_name = provs[i % 4]
        ctype = types[(i // 4) % 3]
        cstatus = statuses[(i // 4) % 3] if i % 10 != 0 else statuses[3]
        rows.append(f"{p_code},{p_name},{cstatus},{ctype}")
    result = _scan_csv(tmp_path, "province_code,province_name,contract_status,contract_type", rows)
    plan = plan_analyses(result, forced=True, registry=default_registry().runnable())
    names = _display_map(result)
    pairs = {
        (names[c.field], names[c.partner], c.parameters["feature"])
        for c in plan.candidates
        if c.analyzer == "category_crosstab"
    }
    assert ("province_code", "province_name", "value") in pairs
    assert not any(f == "province_name" and p == "province_code" for f, p, _ in pairs)
    assert ("contract_type", "contract_status", "value") in pairs
    assert not any(f == "contract_status" and p == "contract_type" for f, p, _ in pairs)


@contract("1")
def test_high_cardinality_targets_keep_pattern_and_prefix_features(tmp_path: Path) -> None:
    """Columns exceeding max_distinct (e.g. postal_code, customer_id) still use pattern/prefix."""
    prefixes = ["H1A", "M5V", "V6B", "T2P", "K1A"]
    rows = [f"P{i % 5},{prefixes[i % 5]}-{100 + i:03d}" for i in range(500)]
    result = _scan_csv(tmp_path, "province_code,postal_code", rows)
    plan = plan_analyses(result, registry=default_registry().runnable())
    names = _display_map(result)
    selected = [
        c for c in plan.candidates if c.analyzer == "category_crosstab" and c.selection.state == "selected"
    ]
    assert len(selected) == 1
    assert names[selected[0].field] == "province_code"
    assert names[selected[0].partner] == "postal_code"
    assert selected[0].parameters["feature"] in ("prefix", "pattern")


@contract("1")
def test_explicit_request_allows_non_canonical_direction(tmp_path: Path) -> None:
    """explicit_proposals must still evaluate an explicitly requested reverse direction."""
    types = ["auto", "home", "life"]
    statuses = ["active", "hold", "closed", "pending"]
    rows = [
        f"{statuses[i % 3] if i % 8 != 0 else statuses[3]},{types[i % 3]}"
        for i in range(360)
    ]
    result = _scan_csv(tmp_path, "contract_status,contract_type", rows)
    facts = scan_facts(result)
    by_name = {f.display: f for f in facts}
    proposals = explicit_proposals(
        result,
        result.datasets[0],
        by_name["contract_status"],
        by_name["contract_type"],
        ("value",),
        CellReader(result.config),
        CrosstabSettings(),
    )
    assert len(proposals) == 1
    assert proposals[0].reasons == ()
    assert proposals[0].exploration is not None and proposals[0].exploration.score is not None

    plan = plan_analyses(
        result,
        requests=[
            AnalysisRequest(
                "category_crosstab",
                field="contract_status",
                partner="contract_type",
                feature="value",
            )
        ],
        automatic=False,
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(result, tmp_path / "data.csv", plan)
    [entry] = [a for a in outcome.document.analyses if a.analyzer == "category_crosstab"]
    assert entry.status == "complete"
    assert entry.result.categories.display == "contract_status"
    assert entry.result.classes.display == "contract_type"
    assert entry.result.feature.kind == "value"


# ------------------------------------------------------------------ lot 2: JSON deductions


def _build_profile_with_deep(
    tmp_path: Path,
    header: str,
    rows: list[str],
    *,
    requests: list[AnalysisRequest] | None = None,
    forced: bool = True,
    exposure: str = "show",
):
    csv_path = tmp_path / "data.csv"
    csv_path.write_text(header + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    scan_config = ScanConfig.model_validate(
        {"exposure": {"sensitive_values": exposure}}
    )
    result = scan(csv_path, config=scan_config, workers=1)
    plan = plan_analyses(
        result,
        requests=requests or (),
        automatic=requests is None,
        forced=forced and requests is None,
        registry=default_registry().runnable(),
    )
    outcome = run_second_pass(result, csv_path, plan)
    analyses = AnalysesBlock(
        mode="forced" if forced else "auto",
        outcome="ran",
        deep=outcome.document,
    )
    profile = build_profile(
        result,
        ReportConfig(scan=result.config),
        analyses=analyses,
    )
    return result, profile


def _col_ids(profile) -> dict[str, str]:
    return {col.name: col.id for col in profile.report.datasets[0].columns}


def _find_cat(relations, col_ids: dict[str, str], cat: str, col: str, feature: str | None = None):
    cat_id, col_id = col_ids[cat], col_ids[col]
    matches = [
        item
        for item in relations.categorical
        if item.category_id == cat_id
        and item.column_id == col_id
        and (feature is None or item.feature == feature)
    ]
    assert matches, f"Missing relation {cat} -> {col} ({feature})"
    return matches[0]


@contract("2")
def test_report_format_revision_is_7_and_schema_includes_relations(tmp_path: Path) -> None:
    """ReportProfile emits format_revision 8 (bumped after date_stats took 7) and DatasetProfile.relations."""
    jsonschema = pytest.importorskip("jsonschema")
    rows = ["Mr,Male" if i % 2 == 0 else "Ms,Female" for i in range(120)]
    _, profile = _build_profile_with_deep(tmp_path, "title,gender", rows)

    assert FORMAT_REVISION == 8
    assert profile.format_revision == 8
    rel = profile.report.datasets[0].relations
    assert rel is not None
    assert rel.status == "complete"
    assert rel.available is True
    payload = profile.model_dump(mode="json")
    jsonschema.Draft202012Validator(report_schema()).validate(payload)


@contract("2")
def test_lift_formula_and_low_signal_threshold(tmp_path: Path) -> None:
    """lift = purity_forward - baseline; lift < 0.02 or unstable without rules sets low_signal."""
    # High-baseline low-lift pair: 91% of targets are "A001" regardless of category.
    low_lift_rows: list[str] = []
    for i in range(400):
        cat = f"C{i % 4}"
        target = "A001" if (i % 10 != 0 or cat == "C0") else "B002"
        low_lift_rows.append(f"{cat},{target}")
    dir_low = tmp_path / "low_lift"
    dir_low.mkdir()
    _, prof_low = _build_profile_with_deep(
        dir_low,
        "cat,target",
        low_lift_rows,
        requests=[
            AnalysisRequest("category_crosstab", field="cat", partner="target", feature="value")
        ],
    )
    ids_low = _col_ids(prof_low)
    rel_low = prof_low.report.datasets[0].relations
    assert rel_low is not None
    item_low = _find_cat(rel_low, ids_low, "cat", "target", "value")
    assert item_low.purity_forward is not None and item_low.baseline is not None
    assert item_low.lift == pytest.approx(item_low.purity_forward - item_low.baseline)
    assert item_low.lift < LOW_LIFT_THRESHOLD
    assert item_low.low_signal is True
    assert item_low.tier == "secondary"
    assert "low_lift" in item_low.tier_reasons

    # Unstable table with zero candidate rules -> low_signal=True and unstable_no_rule.
    dir_unstable = tmp_path / "unstable"
    dir_unstable.mkdir()
    unstable_rows = [
        f"c{i % 12},t{(i * 7 + i // 12) % 6}" for i in range(48)
    ]
    _, prof_unstable = _build_profile_with_deep(
        dir_unstable,
        "cat,target",
        unstable_rows,
        requests=[
            AnalysisRequest("category_crosstab", field="cat", partner="target", feature="value")
        ],
    )
    ids_u = _col_ids(prof_unstable)
    rel_u = prof_unstable.report.datasets[0].relations
    assert rel_u is not None
    item_u = _find_cat(rel_u, ids_u, "cat", "target", "value")
    assert item_u.stable is False
    assert item_u.rules == []
    assert item_u.low_signal is True
    assert "unstable_no_rule" in item_u.tier_reasons
    assert item_u.tier == "secondary"

    # Undefined score (all 300 rows share one pattern -> single_class) -> low_signal=True and undefined_score.
    dir_undef = tmp_path / "undef"
    dir_undef.mkdir()
    undef_rows = [f"c{i % 3},{i:06d}" for i in range(300)]
    _, prof_undef = _build_profile_with_deep(
        dir_undef,
        "cat,target",
        undef_rows,
        requests=[
            AnalysisRequest("category_crosstab", field="cat", partner="target", feature="pattern")
        ],
    )
    ids_ud = _col_ids(prof_undef)
    rel_ud = prof_undef.report.datasets[0].relations
    assert rel_ud is not None
    item_ud = _find_cat(rel_ud, ids_ud, "cat", "target", "pattern")
    assert item_ud.corrected_cramers_v is None
    assert item_ud.low_signal is True
    assert "undefined_score" in item_ud.tier_reasons


@contract("2")
def test_equivalence_classes_detect_bijections_and_canonical_representative(tmp_path: Path) -> None:
    """1-1 bijections with empty other axes form an equivalence class with a deterministic canonical column."""
    # gender (pos 1, 5 missing) vs title (pos 2, 0 missing) vs salutation (pos 3, 0 missing)
    # Canonical representative must be title (most present values, then lowest position).
    rows = []
    for i in range(180):
        title = ("Mr", "Ms", "Dr")[i % 3]
        sal = ("M", "F", "X")[i % 3]
        gender = "" if i < 6 else ("Male", "Female", "Other")[i % 3]
        rows.append(f"{gender},{title},{sal}")
    _, profile = _build_profile_with_deep(
        tmp_path,
        "gender,title,salutation",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="salutation", feature="value"),
            AnalysisRequest("category_crosstab", field="gender", partner="salutation", feature="value"),
        ],
    )
    ids = _col_ids(profile)
    rel = profile.report.datasets[0].relations
    assert rel is not None
    assert rel.summary.equivalence_class_count == 1
    [eq] = rel.equivalence_classes
    assert eq.id == "eq:01"
    assert eq.canonical_column_id == ids["title"]
    assert eq.member_column_ids == [ids["title"], ids["salutation"], ids["gender"]]
    assert eq.cardinality == 3
    t_to_s = _find_cat(rel, ids, "title", "salutation", "value")
    assert t_to_s.relation_kind == "equivalence"
    assert t_to_s.tier == "primary"
    assert t_to_s.other_class is False
    for row in t_to_s.rows:
        assert sum(cell.share or 0.0 for cell in row.cells) == pytest.approx(1.0)


@contract("2")
def test_equivalent_member_marks_redundant_third_column_relations_secondary(tmp_path: Path) -> None:
    """Relations on a non-canonical member shadowed by the canonical column get equivalent_via and tier=secondary."""
    prefixes = ["H1A", "M5V", "V6B", "T2P"]
    rows = []
    for i in range(320):
        code = ("QC", "ON", "BC", "AB")[i % 4]
        name = ("Quebec", "Ontario", "British Columbia", "Alberta")[i % 4]
        postal = f"{prefixes[i % 4]}-{100 + (i % 50):03d}"
        rows.append(f"{code},{name},{postal}")
    _, profile = _build_profile_with_deep(
        tmp_path,
        "province_code,province_name,postal_code",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="province_code", partner="province_name", feature="value"),
            AnalysisRequest("category_crosstab", field="province_code", partner="postal_code", feature="prefix"),
            AnalysisRequest("category_crosstab", field="province_name", partner="postal_code", feature="prefix"),
        ],
    )
    ids = _col_ids(profile)
    rel = profile.report.datasets[0].relations
    assert rel is not None
    canon_edge = _find_cat(rel, ids, "province_code", "postal_code", "prefix")
    shadow_edge = _find_cat(rel, ids, "province_name", "postal_code", "prefix")
    assert canon_edge.tier == "primary"
    assert canon_edge.equivalent_via is None
    assert shadow_edge.equivalent_via == canon_edge.id
    assert "equivalent_member" in shadow_edge.tier_reasons
    assert shadow_edge.tier == "secondary"


@contract("2")
def test_functional_dependencies_and_direct_transitivity_reduction(tmp_path: Path) -> None:
    """A->B exact functional + B->C => A->C gets transitive_via and tier=secondary when lift adds <= 0.01."""
    # agency_code (4 values) -> branch (2 values): N->1 functional dependency.
    # branch (2 values) -> region (2 values, 95% pure)
    # agency_code -> region has the same/no extra lift => transitive via [agency->branch, branch->region].
    agencies = [
        ("A1", "East"),
        ("A2", "East"),
        ("A3", "West"),
        ("A4", "West"),
    ]
    rows = []
    for i in range(400):
        ag, br = agencies[i % 4]
        reg = br if i % 20 != 0 else ("West" if br == "East" else "East")
        rows.append(f"{ag},{br},{reg}")
    _, profile = _build_profile_with_deep(
        tmp_path,
        "agency_code,branch,region",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="agency_code", partner="branch", feature="value"),
            AnalysisRequest("category_crosstab", field="branch", partner="region", feature="value"),
            AnalysisRequest("category_crosstab", field="agency_code", partner="region", feature="value"),
        ],
    )
    ids = _col_ids(profile)
    rel = profile.report.datasets[0].relations
    assert rel is not None
    ab = _find_cat(rel, ids, "agency_code", "branch", "value")
    bc = _find_cat(rel, ids, "branch", "region", "value")
    ac = _find_cat(rel, ids, "agency_code", "region", "value")
    assert ab.relation_kind == "functional_dependency"
    assert ab.tier == "primary"
    assert bc.tier == "primary"
    assert ac.transitive_via == [ab.id, bc.id]
    assert "transitive_relation" in ac.tier_reasons
    assert ac.tier == "secondary"


@contract("2")
def test_mirror_pairing_marks_weaker_direction_secondary(tmp_path: Path) -> None:
    """Weaker reverse direction gets mirror_of and tier_reasons=['redundant_mirror']."""
    rows = [
        f"{'M' if n % 2 else 'F'}{n % 3},{'H' if n % 2 else 'F'}{n % 3}"
        for n in range(240)
    ]
    _, profile = _build_profile_with_deep(
        tmp_path,
        "civility,sex",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="civility", partner="sex", feature="value"),
            AnalysisRequest("category_crosstab", field="sex", partner="civility", feature="value"),
        ],
    )
    ids = _col_ids(profile)
    rel = profile.report.datasets[0].relations
    assert rel is not None
    forward = _find_cat(rel, ids, "civility", "sex", "value")
    reverse = _find_cat(rel, ids, "sex", "civility", "value")
    assert forward.mirror_of is None
    assert forward.tier == "primary"
    assert reverse.mirror_of == forward.id
    assert reverse.tier_reasons == ["redundant_mirror"]
    assert reverse.tier == "secondary"


@contract("2")
def test_relations_json_contains_no_free_text_sentences(tmp_path: Path) -> None:
    """report.datasets[].relations holds codes, IDs, counts, booleans, and numbers only."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'},{i % 10},{2 * (i % 10) + 1}"
        for i in range(200)
    ]
    _, profile = _build_profile_with_deep(tmp_path, "title,gender,x,y", rows)
    rel = profile.report.datasets[0].relations
    assert rel is not None
    data = rel.model_dump(mode="json")

    assert data["status"] in {"complete", "empty", "unavailable"}
    assert rel.summary.primary_count + rel.summary.secondary_count == rel.summary.categorical_count
    assert rel.summary.categorical_count == len(rel.categorical)
    assert rel.summary.correlation_count == len(rel.correlations)
    for item in rel.categorical:
        assert item.relation_kind in {
            "equivalence",
            "functional_dependency",
            "near_functional",
            "association",
        }
        assert item.tier in {"primary", "secondary"}
        assert set(item.tier_reasons) <= {
            "redundant_feature",
            "redundant_mirror",
            "equivalent_member",
            "transitive_relation",
            "low_lift",
            "unstable_no_rule",
            "undefined_score",
        }
        if item.strength_code is not None:
            assert item.strength_code in {"negligible", "weak", "moderate", "strong", "unstable"}
        if item.association_reason is not None:
            assert " " not in item.association_reason
    for corr in rel.correlations:
        assert corr.tier in {"primary", "secondary"}
        if corr.strength_code is not None:
            assert corr.strength_code in {"negligible", "weak", "moderate", "strong"}
        if corr.reason is not None:
            assert " " not in corr.reason


@contract("2")
def test_mask_and_hide_exposure_never_leak_into_relations(tmp_path: Path) -> None:
    """Columns with exposure mask/hide are omitted from relations and counted in withheld_count."""
    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},secret{i % 2}@example.com,{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(200)
    ]
    # First compute analyses on an exposed scan, then evaluate relations with exposure="mask" and "hide".
    show_dir = tmp_path / "show"
    show_dir.mkdir()
    _, show_profile = _build_profile_with_deep(
        show_dir,
        "title,email,gender",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="email", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
        ],
        exposure="show",
    )
    assert show_profile.analyses is not None
    dataset_show = show_profile.report.datasets[0]
    ids = {col.name: col.id for col in dataset_show.columns}

    for mode in ("mask", "hide"):
        masked_cols = [
            col.model_copy(update={"exposure": mode}) if col.name == "email" else col
            for col in dataset_show.columns
        ]
        masked_dataset = dataset_show.model_copy(update={"columns": masked_cols})
        rel = dataset_relations(masked_dataset, show_profile.analyses)
        assert rel.summary.withheld_count == 1
        assert all(
            ids["email"] not in (item.category_id, item.column_id)
            for item in rel.categorical
        )
        assert all(
            ids["email"] not in eq.member_column_ids
            for eq in rel.equivalence_classes
        )
        serialized = json.dumps(rel.model_dump(mode="json"))
        assert "secret0@example.com" not in serialized
        assert "secret1@example.com" not in serialized


@contract("2")
def test_relations_json_is_deterministic(tmp_path: Path) -> None:
    """Repeated builds on the same scan/analyses produce identical relations JSON."""
    rows = [
        f"{'A' if i % 2 == 0 else 'B'},{'X' if i % 2 == 0 else 'Y'},{i % 5},{i % 5 * 3}"
        for i in range(200)
    ]
    result, profile1 = _build_profile_with_deep(tmp_path, "c1,c2,n1,n2", rows)
    profile2 = build_profile(result, ReportConfig(scan=result.config), analyses=profile1.analyses)

    rel1 = profile1.report.datasets[0].relations
    rel2 = profile2.report.datasets[0].relations
    assert rel1 is not None and rel2 is not None
    assert rel1.model_dump(mode="json") == rel2.model_dump(mode="json")


@contract("2")
def test_relations_when_analyses_is_none_or_disabled(tmp_path: Path) -> None:
    """When analyses is None or disabled, DatasetRelations is still attached with available=False."""
    csv_path = tmp_path / "data.csv"
    csv_path.write_text("a,b\n1,x\n2,y\n", encoding="utf-8")
    result = scan(csv_path, workers=1)

    prof_none = build_profile(result, ReportConfig(scan=result.config), analyses=None)
    rel_none = prof_none.report.datasets[0].relations
    assert rel_none is not None
    assert rel_none.status == "unavailable"
    assert rel_none.available is False
    assert rel_none.categorical == []
    assert rel_none.correlations == []
    assert rel_none.summary.categorical_count == 0
    assert rel_none.summary.withheld_count == 0

    prof_off = build_profile(
        result,
        ReportConfig(scan=result.config),
        analyses=AnalysesBlock(mode="off", outcome="disabled"),
    )
    rel_off = prof_off.report.datasets[0].relations
    assert rel_off is not None
    assert rel_off.status == "unavailable"
    assert rel_off.available is False


# ------------------------------------------------------------------ lot 3: passive HTML


@contract("3")
def test_html_renders_passively_from_stored_relations_without_recomputing(
    tmp_path: Path,
) -> None:
    """render_report reads dataset.relations directly and performs zero graph/score computation."""
    from tabalyst.reporting import render_report

    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(120)
    ]
    _, profile = _build_profile_with_deep(
        tmp_path,
        "title,gender",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value")
        ],
    )
    rel = profile.report.datasets[0].relations
    assert rel is not None and len(rel.categorical) == 1

    # Tamper stored relations (demote to secondary with custom reason) and drop analyses:
    # the HTML must reflect the stored JSON verbatim without recomputing from analyses.
    tampered_cat = rel.categorical[0].model_copy(
        update={
            "tier": "secondary",
            "tier_reasons": ["low_lift"],
            "lift": 0.005,
        }
    )
    tampered_rel = rel.model_copy(
        update={
            "summary": rel.summary.model_copy(
                update={"primary_count": 0, "secondary_count": 1}
            ),
            "categorical": [tampered_cat],
        }
    )
    tampered_ds = profile.report.datasets[0].model_copy(update={"relations": tampered_rel})
    tampered_profile = profile.model_copy(
        update={
            "analyses": None,
            "report": profile.report.model_copy(update={"datasets": [tampered_ds]}),
        }
    )

    html = render_report(tampered_profile)
    section = html.split('id="relationships"')[1].split("</section>")[0]
    assert 'class="rel-card"' not in section
    assert '<details class="rel-secondary">' in section
    assert "Low lift (&lt; 2 pp)" in section
    assert "+0.5 pp" in section


@contract("3")
def test_html_separates_primary_blocks_from_collapsed_secondary_details(
    tmp_path: Path,
) -> None:
    """12 / Relationships renders summary strip, primary cards, collapsed <details> for secondary, and non-causality note."""
    from tabalyst.reporting import DISPLAY_LIMITS, render_report

    prefixes = ["H1A", "M5V", "V6B", "T2P"]
    rows = []
    for i in range(320):
        title = ("Mr", "Ms", "Dr", "Mx")[i % 4]
        gender = ("Male", "Female", "Other", "Neutral")[i % 4]
        postal = f"{prefixes[i % 4]}-{100 + (i % 40):03d}"
        rows.append(f"{title},{gender},{postal},{i % 10},{2 * (i % 10)}")
    _, profile = _build_profile_with_deep(
        tmp_path,
        "title,gender,postal_code,x,y",
        rows,
        requests=[
            AnalysisRequest("category_crosstab", field="title", partner="gender", feature="value"),
            AnalysisRequest("category_crosstab", field="title", partner="postal_code", feature="prefix"),
            AnalysisRequest("category_crosstab", field="gender", partner="postal_code", feature="prefix"),
            AnalysisRequest("pearson_correlation", field="x", partner="y"),
        ],
    )
    rel = profile.report.datasets[0].relations
    assert rel is not None
    assert rel.summary.equivalence_class_count == 1
    assert rel.summary.primary_count >= 2
    assert rel.summary.secondary_count >= 1

    html = render_report(profile)
    section = html.split('id="relationships"')[1].split("</section>")[0]
    assert "1-1 value equivalences" in section
    assert "Primary relationships" in section
    assert "Correlations between numeric columns" in section
    assert "do not imply causality or domain validity" in section
    assert 'class="rel-card"' in section
    assert '<details class="rel-secondary">' in section
    assert '<details class="rel-secondary" open' not in section

    secondary_block = section.split('<details class="rel-secondary">')[1].split("</details>")[0]
    assert "rel-sec-table" in secondary_block
    assert "rel-grid" not in secondary_block

    # Verify primary cards cap at DISPLAY_LIMITS["relations"].
    primary_item = next(c for c in rel.categorical if c.tier == "primary")
    many_primary = [
        primary_item.model_copy(update={"id": f"{primary_item.id}:{idx}"})
        for idx in range(DISPLAY_LIMITS["relations"] + 3)
    ]
    capped_rel = rel.model_copy(
        update={
            "summary": rel.summary.model_copy(
                update={
                    "primary_count": len(many_primary),
                    "secondary_count": 0,
                    "categorical_count": len(many_primary),
                }
            ),
            "categorical": many_primary,
        }
    )
    capped_ds = profile.report.datasets[0].model_copy(update={"relations": capped_rel})
    capped_profile = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [capped_ds]})}
    )
    capped_html = render_report(capped_profile)
    capped_section = capped_html.split('id="relationships"')[1].split("</section>")[0]
    assert capped_section.count('<article class="rel-card">') == DISPLAY_LIMITS["relations"]
    assert (
        f"Showing detailed matrices for the first {DISPLAY_LIMITS['relations']} of {len(many_primary)} primary relationships"
        in capped_section
    )


@contract("3")
def test_html_omits_relationships_section_when_relations_is_none(tmp_path: Path) -> None:
    """Older revision <= 7 documents with relations=None omit #relationships instead of recomputing."""
    from tabalyst.reporting import render_report

    rows = [
        f"{'Mr' if i % 2 == 0 else 'Ms'},{'Male' if i % 2 == 0 else 'Female'}"
        for i in range(120)
    ]
    _, profile = _build_profile_with_deep(tmp_path, "title,gender", rows)
    assert profile.analyses is not None

    ds_no_rel = profile.report.datasets[0].model_copy(update={"relations": None})
    older_profile = profile.model_copy(
        update={"report": profile.report.model_copy(update={"datasets": [ds_no_rel]})}
    )

    html = render_report(older_profile)
    assert 'id="relationships"' not in html
    assert ">Relationships<" not in html
