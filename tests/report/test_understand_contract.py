# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of the Report Understand work, enabled lot by lot.

Each test names the lot that provides its behavior with ``understand_lot``; a lot
missing from ``UNDERSTAND_ENABLED_LOTS`` (``tests/report/conftest.py``) is skipped.
The contract is ``docs/dev/report/understand.md``.
"""

import csv
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from tabalyst import generate_reports
from tabalyst.reporting import load_profile, render_report

GROUPS = ["understand", "quality", "analysis", "reference"]
# Anchors of 0.8.5 that the small dataset below shows (CA-6).
KEPT_ANCHORS = [
    "overview",
    "summary",
    "observations",
    "columns",
    "transformations",
    "sample",
    "settings",
]
PROVINCES = ["Ontario"] * 30 + ["Quebec"] * 18 + ["Alberta"] * 7 + ["Manitoba"] * 5


def _rows() -> list[list[str]]:
    start = date(2015, 1, 1)
    return [
        [
            f"CUS-{index:04d}",
            PROVINCES[index],
            "F" if index % 2 else "M",
            (start + timedelta(days=61 * index)).isoformat(),
            f"{100 + 37 * index}.50",
            "CA",
            f"user{index}@example.com",
        ]
        for index in range(len(PROVINCES))
    ]


HEADER = ["customer_id", "province", "gender", "start_date", "premium", "country", "email"]


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any], str]:
    root = tmp_path_factory.mktemp("understand")
    source = root / "r.csv"
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(HEADER)
        writer.writerows(_rows())
    generate_reports([source], output_dir=root / "out")
    out = root / "out"
    document = json.loads((out / "r.json").read_text(encoding="utf-8"))
    return out, document, (out / "r.html").read_text(encoding="utf-8")


def _understand(document: dict[str, Any]) -> dict[str, Any]:
    return document["report"]["datasets"][0]["understand"]


def _match(pattern: str, html: str) -> str:
    """The first markup of ``html`` that ``pattern`` finds."""
    match = re.search(pattern, html, flags=re.DOTALL)
    assert match, f"nothing matches {pattern}"
    return match.group(0)


def _group(html: str, name: str) -> str:
    """The markup of one navigation group, up to the next group."""
    match = re.search(
        rf'data-group="{name}".*?(?=data-group="|</nav>)', html, flags=re.DOTALL
    )
    assert match, f"no navigation group {name}"
    return match.group(0)


@pytest.mark.understand_lot("1")
def test_navigation_shows_the_four_groups_in_order(built) -> None:
    _, _, html = built
    found = re.findall(r'data-group="([a-z]+)"', html)
    assert [g for i, g in enumerate(found) if g not in found[:i]] == GROUPS


@pytest.mark.understand_lot("1")
def test_every_kept_section_anchor_is_still_present(built) -> None:
    _, _, html = built
    for anchor in KEPT_ANCHORS:
        assert f'id="{anchor}"' in html, anchor


@pytest.mark.understand_lot("1")
def test_the_understand_group_never_uses_the_attention_colour(built) -> None:
    _, _, html = built
    assert " attn" not in _group(html, "understand")


@pytest.mark.understand_lot("2")
def test_column_overview_has_no_findings_and_column_quality_has_them(built) -> None:
    _, _, html = built
    overview = _match(r'id="summary".*?</section>', html)
    quality = _match(r'id="column-quality".*?</section>', html)
    heads = re.compile(r'<span class="ht">([^<]+)</span>')
    assert not {"Missing", "Errors", "Issues"} & set(heads.findall(overview))
    assert {"Missing", "Errors", "Issues"} <= set(heads.findall(quality))
    assert 'class="c-fl"' not in overview


@pytest.mark.understand_lot("3")
def test_overview_matches_the_dataset_summary_and_the_source(built) -> None:
    _, document, _ = built
    summary = document["report"]["datasets"][0]["summary"]
    overview = _understand(document)["overview"]
    assert overview["records"] == summary["row_count"]
    assert overview["cells"] == summary["cell_count"]
    assert overview["present_cells"] + overview["missing_cells"] == overview["cells"]
    assert overview["size_bytes"] == document["source"]["size_bytes"]
    assert overview["duplicate_records"]["status"] == summary["duplicate_row_status"]


@pytest.mark.understand_lot("3")
def test_composition_lists_every_column_once(built) -> None:
    _, document, _ = built
    composition = _understand(document)["composition"]
    ids = [cid for family in composition["families"] for cid in family["column_ids"]]
    columns = document["report"]["datasets"][0]["columns"]
    assert sorted(ids) == sorted(column["id"] for column in columns)
    counts = [family["count"] for family in composition["families"]]
    assert counts == sorted(counts, reverse=True)


@pytest.mark.understand_lot("3")
def test_each_technical_type_lists_the_classification_types_of_its_columns(built) -> None:
    _, document, _ = built
    columns = {c["id"]: c for c in document["report"]["datasets"][0]["columns"]}
    for technical in _understand(document)["composition"]["technical"]:
        assert sum(item["count"] for item in technical["types"]) == technical["count"]
        counts = [item["count"] for item in technical["types"]]
        assert counts == sorted(counts, reverse=True)
        for item in technical["types"]:
            for cid in item["column_ids"]:
                column = columns[cid]
                assert column["inferred_type"] == technical["type"]
                assert column["classification"]["type"] == item["type"]
        repeats = [item["type"] for item in technical["types"]] == [technical["type"]]
        assert technical["declined"] is not repeats


@pytest.mark.understand_lot("3")
def test_preview_names_the_first_rows_of_the_sample(built) -> None:
    _, document, _ = built
    preview = _understand(document)["preview"]
    assert preview["row_count"] == 5
    assert preview["records"] == [1, 2, 3, 4, 5]


@pytest.mark.understand_lot("7")
def test_the_data_preview_prints_the_records_of_the_preview_first(built) -> None:
    _, document, html = built
    preview = _understand(document)["preview"]
    table = _match(r'id="sample-table".*?</table>', html)
    rows = [int(n) for n in re.findall(r'<th scope="row" class="rn" data-v="(\d+)"', table)]
    assert rows[: len(preview["records"])] == preview["records"]
    assert f'data-page-size="{preview["row_count"]}"' in table


@pytest.mark.understand_lot("4")
def test_highlights_follow_the_code_order_and_the_cap(built) -> None:
    from tabalyst.report_understand import HIGHLIGHT_CODES

    _, document, _ = built
    highlights = _understand(document)["highlights"]
    codes = [item["code"] for item in highlights["items"]]
    assert len(codes) <= highlights["max_items"] == 16
    assert highlights["shown_items"] == 8
    # One of each code first, in code order; the further ones of a code come after.
    first = [code for index, code in enumerate(codes) if code not in codes[:index]]
    assert first == sorted(first, key=HIGHLIGHT_CODES.index)
    assert codes[: len(first)] == first
    assert "record_identifier" in codes and "temporal_coverage" in codes


@pytest.mark.understand_lot("4")
def test_highlights_are_the_same_on_every_build(built, tmp_path: Path) -> None:
    out, document, _ = built
    generate_reports([out.parent / "r.csv"], output_dir=tmp_path)
    again = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert _understand(again)["highlights"] == _understand(document)["highlights"]


@pytest.mark.understand_lot("4")
def test_further_numeric_columns_are_plain_measures(built) -> None:
    _, document, _ = built
    codes = [item["code"] for item in _understand(document)["highlights"]["items"]]
    assert codes.count("main_measure") <= 1
    if "measure" in codes:
        assert codes.index("main_measure") < codes.index("measure")


@pytest.mark.understand_lot("4")
def test_a_hidden_column_gives_no_highlight_value(built) -> None:
    from tabalyst.report_understand import build_highlights

    out, _, _ = built
    dataset = load_profile(out / "r.json").report.datasets[0]
    hidden = {c.id for c in dataset.columns if c.name in {"start_date", "premium"}}
    for column in dataset.columns:
        if column.id in hidden:
            column.exposure = "hide"
    highlights = build_highlights(dataset)
    for item in highlights.items:
        if item.code in {"temporal_coverage", "main_measure", "measure", "category_concentration"}:
            assert not hidden & set(item.column_ids)
    withheld = {(w.code, w.reason) for w in highlights.withheld}
    assert ("temporal_coverage", "exposure") in withheld
    assert ("main_measure", "exposure") in withheld


@pytest.mark.understand_lot("4")
def test_the_report_prints_the_highlights_with_their_links(built) -> None:
    _, document, html = built
    items = _understand(document)["highlights"]["items"]
    section = html[html.index('id="highlights"') : html.index("</section>", html.index('id="highlights"'))]
    assert section.count('class="hl hl-') == len(items)
    shown = _understand(document)["highlights"]["shown_items"]
    if len(items) > shown:
        assert f"Show {len(items) - shown} more" in section
    assert "identifies each record" in section
    assert 'href="#sum-' in section
    assert "attn" not in section


@pytest.mark.understand_lot("5")
def test_distributions_are_capped_and_their_shares_add_up(built) -> None:
    _, document, _ = built
    distributions = _understand(document)["distributions"]
    assert len(distributions["items"]) <= distributions["max_items"] == 12
    assert distributions["shown_items"] == 6
    for item in distributions["items"]:
        shares = sum(bar["share"] for bar in item["bars"])
        shares += (item.get("other") or {}).get("share", 0)
        assert shares == pytest.approx(1, abs=1e-3)


@pytest.mark.understand_lot("5")
def test_a_hidden_column_gives_no_value_to_highlights_or_distributions(built) -> None:
    from tabalyst.report_summary import attach_summaries

    out, _, _ = built
    profile = load_profile(out / "r.json")
    dataset = profile.report.datasets[0]
    hidden = {c.id for c in dataset.columns if c.name in {"province", "email"}}
    for column in dataset.columns:
        if column.id in hidden:
            column.exposure = "hide"
    understand = attach_summaries(profile).report.datasets[0].understand
    assert understand is not None
    data = understand.model_dump(mode="json")
    for item in data["distributions"]["items"]:
        assert item["column_id"] not in hidden
    for item in data["highlights"]["items"]:
        if set(item["column_ids"]) & hidden:
            assert "values" not in item["params"]
    assert "Ontario" not in json.dumps(data)


@pytest.mark.understand_lot("5")
def test_rendering_reads_the_document_and_computes_nothing(built, monkeypatch) -> None:
    import tabalyst.report_understand as module

    out, _, _ = built
    profile = load_profile(out / "r.json")

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the page computed the understand block")

    for name in dir(module):
        if name.startswith("build_"):
            monkeypatch.setattr(module, name, refuse)
    html = render_report(profile)
    assert 'id="highlights"' in html and 'id="distributions"' in html


@pytest.mark.understand_lot("3")
def test_a_technical_type_is_not_declined_when_its_only_type_repeats_it() -> None:
    from tabalyst.report_understand import _technical
    from tabalyst.report_understand_models import TechnicalType

    same = TechnicalType(family="numeric", type="integer", count=2, column_ids=["a", "b"])
    other = TechnicalType(family="identifier", type="id", count=1, column_ids=["c"])
    assert _technical("integer", 2, 0.5, [same]).declined is False
    assert _technical("integer", 3, 0.75, [same, other]).declined is True
    assert _technical("text", 1, 0.25, [other]).declined is True


@pytest.mark.understand_lot("3")
def test_each_type_chip_of_a_family_filters_the_columns_of_its_type(built) -> None:
    _, document, html = built
    card = _match(r'class="rcard comp-fam".*?class="rcard comp-tech"', html)
    for family in _understand(document)["composition"]["families"]:
        for item in family["types"]:
            assert f'class="ct-chip" data-ct="{item["type"]}"' in card
            for cid in item["column_ids"]:
                assert f'<li data-ct="{item["type"]}"><a href="#sum-{cid}"' in card
