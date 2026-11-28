# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of the dedicated Relationships detail page (``charts-relationships.html``).

Each test carries ``@contract("<lot>")`` and stays skipped until that lot is listed in
``ENABLED_LOTS``. Lot ``0`` checks the baseline invariants already guaranteed by
``DatasetRelations``, ``report_relations``, ``report_charts``, and the contract/ADR files
without modifying production code. The contract is ``docs/dev/report/relationships-details.md``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

import pytest

from tabalyst.models import FORMAT_REVISION
from tabalyst.relations_models import DatasetRelations
from tabalyst.report_charts import CHART_FILES, ECHARTS, TOPIC_TITLES
from tabalyst.report_relations import relations_presentation
from tabalyst.reporting import DISPLAY_LIMITS

ENABLED_LOTS: set[str] = {
    "0",  # lot 0: baseline invariants, contract & ADR presence
    # "1",  # lot 1: passive full presentation adapter & charts-relationships template
    # "2",  # lot 2: --details integration (service.py), cross-links & browser checks
}

F = TypeVar("F", bound=Callable[..., object])

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONTRACT_PATH = _REPO_ROOT / "docs" / "dev" / "report" / "relationships-details.md"
_ADR_PATH = _REPO_ROOT / "docs" / "dev" / "adr" / "2026-11-27-relationships-details-chart-page.md"


def contract(lot: str) -> Callable[[F], F]:
    """Skip tests for unimplemented lots until ``ENABLED_LOTS`` enables them."""

    def decorate(test: F) -> F:
        return cast(
            F,
            pytest.mark.skipif(
                lot not in ENABLED_LOTS,
                reason=f"Relationships details lot {lot} is not implemented yet",
            )(test),
        )

    return decorate


def _to_implement(lot: str) -> None:
    pytest.fail(
        f"Relationships details contract test for lot {lot} is enabled but still a skeleton"
    )


# ------------------------------------------------------------------ lot 0: baseline invariants


@contract("0")
def test_contract_and_adr_documents_exist_and_align() -> None:
    contract_text = _CONTRACT_PATH.read_text(encoding="utf-8")
    adr_text = _ADR_PATH.read_text(encoding="utf-8")

    assert "charts-relationships.html" in contract_text
    assert "Tabalyst chart page" in contract_text
    assert "2026-11-27-relationships-details-chart-page" in contract_text
    assert "charts-relationships.html" in adr_text
    assert "tabalyst insights" in contract_text


@contract("0")
def test_baseline_revision_and_chart_registry_invariants() -> None:
    assert FORMAT_REVISION >= 8
    assert "missing" in CHART_FILES
    assert "missing" in TOPIC_TITLES
    assert ECHARTS.version and ECHARTS.integrity.startswith("sha384-")
    assert DISPLAY_LIMITS["relations"] == 5
    assert DISPLAY_LIMITS["relation_exceptions"] == 5
    assert DISPLAY_LIMITS["relation_rules"] == 3


@contract("0")
def test_relations_presentation_returns_unavailable_when_relations_absent() -> None:
    empty = relations_presentation(None, [])
    assert empty.available is False
    assert empty.status == "unavailable"

    unavailable = DatasetRelations.model_validate(
        {
            "status": "empty",
            "available": False,
            "summary": {
                "equivalence_class_count": 0,
                "categorical_count": 0,
                "primary_count": 0,
                "secondary_count": 0,
                "correlation_count": 0,
                "primary_correlation_count": 0,
                "withheld_count": 0,
            },
        }
    )
    pres = relations_presentation(unavailable, [])
    assert pres.available is False
    assert pres.status == "empty"


# ------------------------------------------------------------------ lot 1: passive presentation & page


@contract("1")
def test_chart_registry_registers_relationships_topic() -> None:
    """Lot 1: CHART_FILES and TOPIC_TITLES expose 'relationships' -> charts-relationships.html."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_renders_all_primary_and_secondary_without_caps() -> None:
    """Lot 1: renders >5 primary cards, all listed exceptions, all rules, and secondary cards."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_is_strictly_passive_without_analyses_access() -> None:
    """Lot 1: renders solely from DatasetRelations with profile.analyses set to None."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_enforces_mask_and_hide_exposure() -> None:
    """Lot 1: never leaks withheld columns or raw values in HTML tables or ECharts JSON."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_includes_echarts_sri_and_offline_fallback() -> None:
    """Lot 1: loads pinned ECHARTS with SRI/no-referrer, inline JSON payload, and tables first."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_secondary_details_collapsed_and_filter_attrs_present() -> None:
    """Lot 1: secondary matrices sit inside collapsed <details>; toolbar data-* attrs present."""
    _to_implement("1")


@contract("1")
def test_full_relationships_page_supports_multi_dataset_sections() -> None:
    """Lot 1: renders one section per available dataset with #<dataset.id> anchors."""
    _to_implement("1")


# ------------------------------------------------------------------ lot 2: --details integration & links


@contract("2")
def test_details_writes_charts_relationships_page_and_keeps_report_self_contained() -> None:
    """Lot 2: --details writes charts-relationships.html; report.html loads no CDN."""
    _to_implement("2")


@contract("2")
def test_report_and_column_pages_link_to_charts_relationships_under_details() -> None:
    """Lot 2: report.html (#relationships & sidebar) and involved col-NN-*.html link to page."""
    _to_implement("2")


@contract("2")
def test_no_relationships_writes_no_page_and_force_retires_stale_page() -> None:
    """Lot 2: empty/unavailable relations write no file; --force retires obsolete page safely."""
    _to_implement("2")


@contract("2")
def test_existing_charts_relationships_requires_force_and_preserves_user_files() -> None:
    """Lot 2: collision protection and generator check prevent overwriting user files."""
    _to_implement("2")


@contract("2")
def test_insights_layout_never_writes_or_links_charts_relationships() -> None:
    """Lot 2: tabalyst insights (layout='insights') stays strictly unchanged."""
    _to_implement("2")
