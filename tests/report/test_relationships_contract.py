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

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

import pytest

from tabalyst.config import CrosstabSettings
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


@contract("2")
def test_report_format_revision_is_7_and_schema_includes_relations() -> None:
    """ReportProfile emits format_revision 7 and DatasetProfile.relations."""
    _to_implement("2")


@contract("2")
def test_lift_formula_and_low_signal_threshold() -> None:
    """lift = purity_forward - baseline; lift < 0.02 or unstable without rules sets low_signal."""
    _to_implement("2")


@contract("2")
def test_equivalence_classes_detect_bijections_and_canonical_representative() -> None:
    """1-1 bijections with empty other axes form an equivalence class with a deterministic canonical column."""
    _to_implement("2")


@contract("2")
def test_equivalent_member_marks_redundant_third_column_relations_secondary() -> None:
    """Relations on a non-canonical member shadowed by the canonical column get equivalent_via and tier=secondary."""
    _to_implement("2")


@contract("2")
def test_functional_dependencies_and_direct_transitivity_reduction() -> None:
    """A->B exact functional + B->C => A->C gets transitive_via and tier=secondary when lift adds <= 0.01."""
    _to_implement("2")


@contract("2")
def test_mirror_pairing_marks_weaker_direction_secondary() -> None:
    """Weaker reverse direction gets mirror_of and tier_reasons=['redundant_mirror']."""
    _to_implement("2")


@contract("2")
def test_relations_json_contains_no_free_text_sentences() -> None:
    """report.datasets[].relations holds codes, IDs, counts, booleans, and numbers only."""
    _to_implement("2")


@contract("2")
def test_mask_and_hide_exposure_never_leak_into_relations() -> None:
    """Columns with exposure mask/hide are omitted from relations and counted in withheld_count."""
    _to_implement("2")


@contract("2")
def test_relations_json_is_deterministic() -> None:
    """Repeated builds on the same scan/analyses produce identical relations JSON."""
    _to_implement("2")


@contract("2")
def test_relations_when_analyses_is_none_or_disabled() -> None:
    """When analyses is None or empty, DatasetRelations is still attached with available=False."""
    _to_implement("2")


# ------------------------------------------------------------------ lot 3: passive HTML


@contract("3")
def test_html_renders_passively_from_stored_relations_without_recomputing() -> None:
    """render_report reads dataset.relations directly and performs zero graph/score computation."""
    _to_implement("3")


@contract("3")
def test_html_separates_primary_blocks_from_collapsed_secondary_details() -> None:
    """12 / Relationships renders summary strip, primary cards, collapsed <details> for secondary, and non-causality note."""
    _to_implement("3")


@contract("3")
def test_html_omits_relationships_section_when_relations_is_none() -> None:
    """Older revision <= 6 documents with relations=None omit #relationships instead of recomputing."""
    _to_implement("3")
