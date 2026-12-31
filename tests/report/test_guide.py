# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The plain reading of a dataset: ``DatasetProfile.guide`` and its words.

The contract is ``docs/dev/report/guide.md``.
"""

import csv
import json
import re
from pathlib import Path
from typing import Any, get_args

import pytest

import tabalyst.report_guide as guide_module
import tabalyst.report_themes as themes_module
from tabalyst import generate_reports
from tabalyst.report_guide import looks_like, near_misses, placeholder_year
from tabalyst.report_guide_labels import (
    ADVICE,
    BRIEF_GROUPS,
    CLUE_QUESTIONS,
    CLUE_TITLES,
    GLOSSARY,
    LEVEL_WORDS,
    ROLE_WORDS,
    THEME_HINTS,
    THEME_TITLES,
    USE_TITLES,
    about,
    plain_number,
)
from tabalyst.report_guide_models import (
    BriefCode,
    ClueCode,
    ColumnRole,
    ColumnUse,
    PriorityLevel,
    ThemeCode,
)
from tabalyst.report_labels import FINDING_NOUNS
from tabalyst.report_themes import THEME_OF, USE_OF
from tabalyst.reporting import build_dataset_views, load_profile, render_report

ROWS = 400
HEADER = ["customer_id", "contract", "amount", "end_date", "claim_date", "claim_status", "email"]


def _rows() -> list[list[str]]:
    rows = []
    for index in range(ROWS):
        contract = "travel_X" if index == 7 else ("travel" if index % 2 else "home")
        amount = -500 if index == 11 else (900_000 if index == 12 else 100 + index % 50)
        end = "9999-12-31" if index == 20 else f"20{20 + index % 5}-05-{1 + index % 28:02d}"
        claimed = index % 10 == 0
        rows.append(
            [
                f"CUS-{index:05d}",
                contract,
                f"{amount}.25",
                end,
                f"2024-06-{1 + index % 28:02d}" if claimed else "",
                ("open" if index % 20 else "closed") if claimed else "",
                "not-an-email" if index == 30 else f"user{index}@example.com",
            ]
        )
    return [*rows, rows[0], rows[1]]


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any], str]:
    root = tmp_path_factory.mktemp("guide")
    source = root / "r.csv"
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(HEADER)
        writer.writerows(_rows())
    generate_reports([source], output_dir=root / "out")
    out = root / "out"
    document = json.loads((out / "r.json").read_text(encoding="utf-8"))
    return out, document, (out / "r.html").read_text(encoding="utf-8")


def _dataset(document: dict[str, Any]) -> dict[str, Any]:
    return document["report"]["datasets"][0]


def _ids(document: dict[str, Any]) -> dict[str, str]:
    return {column["name"]: column["id"] for column in _dataset(document)["columns"]}


def test_summary_goes_from_what_the_data_is_to_where_to_start(built) -> None:
    _, document, _ = built
    codes = [item["code"] for item in _dataset(document)["guide"]["brief"]]
    assert codes[0] == "contents"
    assert codes[-2:] == ["quality", "start_with"]
    order = list(get_args(BriefCode))
    assert codes == sorted(codes, key=order.index)


def test_every_column_has_one_reading_in_the_order_of_the_file(built) -> None:
    _, document, _ = built
    dataset = _dataset(document)
    readings = dataset["guide"]["columns"]
    assert [r["column_id"] for r in readings] == [c["id"] for c in dataset["columns"]]
    ids = _ids(document)
    roles = {r["column_id"]: r["role"] for r in readings}
    assert roles[ids["customer_id"]] in {"key", "reference"}
    assert roles[ids["end_date"]] == "date"
    assert roles[ids["email"]] == "contact"


def test_priorities_go_from_wrong_values_to_what_may_be_right(built) -> None:
    _, document, _ = built
    priorities = _dataset(document)["guide"]["priorities"]
    ranks = [list(get_args(PriorityLevel)).index(p["level"]) for p in priorities]
    assert ranks == sorted(ranks)
    assert all(p["level"] == "fix" for p in priorities if p["cls"] == "error")
    duplicates = next(p for p in priorities if p["code"] == "records.duplicates")
    assert duplicates["total"] == 2


def test_clues_find_what_no_check_reports(built) -> None:
    _, document, _ = built
    ids = _ids(document)
    clues = {
        (clue["code"], *clue["column_ids"]): clue["params"]
        for clue in _dataset(document)["guide"]["clues"]
    }
    assert clues[("placeholder_date", ids["end_date"])]["year"] == 9999
    assert clues[("rare_negative", ids["amount"])]["count"] == 1
    assert ("extreme_high", ids["amount"]) in clues
    near = clues[("near_miss_values", ids["contract"])]
    assert (near["values"], near["near"]) == (["travel_X"], ["travel"])
    assert ("empty_together", ids["claim_date"], ids["claim_status"]) in clues


def test_clues_change_no_error_nor_issue_count(built) -> None:
    _, document, _ = built
    dataset = _dataset(document)
    listed = {(p["code"], p["unit"]) for p in dataset["guide"]["priorities"]}
    signals = {(s["code"], s["unit"]) for s in dataset["table"]["signals"]["shown"]}
    assert listed - signals == {("records.duplicates", "records")}


@pytest.mark.parametrize("exposure", ["mask", "hide"])
def test_a_withheld_column_gives_no_value_to_the_guide(built, exposure: str) -> None:
    out, document, _ = built
    profile = load_profile(out / "r.json")
    dataset = profile.report.datasets[0]
    ids = _ids(document)
    withheld = {ids["contract"], ids["amount"], ids["end_date"]}
    for column in dataset.columns:
        if column.id in withheld:
            column.exposure = exposure
    guide = guide_module.build_guide(dataset, build_dataset_views(profile)[0])
    text = guide.model_dump_json()
    for value in ("travel", "900000", "9999", "-500"):
        assert value not in text
    values = {"near_miss_values", "rare_negative", "extreme_high", "placeholder_date"}
    assert not [c for c in guide.clues if c.code in values and withheld & set(c.column_ids)]


def test_the_guide_is_the_same_on_every_build(built) -> None:
    out, document, _ = built
    profile = load_profile(out / "r.json")
    guide = guide_module.build_guide(
        profile.report.datasets[0], build_dataset_views(profile)[0]
    )
    assert guide.model_dump(mode="json") == _dataset(document)["guide"]


def test_rendering_reads_the_guide_and_computes_nothing(built, monkeypatch) -> None:
    out, _, html = built
    profile = load_profile(out / "r.json")

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the page computed the guide")

    for name in dir(guide_module):
        if name.startswith("build_"):
            monkeypatch.setattr(guide_module, name, refuse)
    assert render_report(profile) == html


def test_the_page_shows_the_summary_the_priorities_the_clues_and_the_glossary(built) -> None:
    _, document, html = built
    for anchor in ("brief", "priorities", "clues", "glossary"):
        assert f'id="{anchor}"' in html, anchor
    guide = _dataset(document)["guide"]
    assert html.count('<li class="pri ') == len(guide["priorities"])
    assert html.count('<li class="clue">') == len(guide["clues"])
    assert html.count('<span class="read">') == len(guide["columns"])
    for section in guide["sections"]:
        body = re.search(rf'id="{section["section"]}-b">(.{{0,40}})', html, re.DOTALL)
        assert body and '<p class="take">' in body.group(1), section["section"]


def test_values_of_the_file_are_escaped_in_the_sentences(tmp_path: Path) -> None:
    source = tmp_path / "x.csv"
    rows = ["<b>bold</b>"] * 300 + ["<b>bold</b>_X"] * 2 + ["plain"] * 100
    source.write_text("kind,n\n" + "".join(f"{v},{i}\n" for i, v in enumerate(rows)), "utf-8")
    generate_reports([source], output_dir=tmp_path / "out")
    html = (tmp_path / "out" / "x.html").read_text(encoding="utf-8")
    assert "<b>bold</b>" not in html


@pytest.mark.parametrize(
    ("rare", "frequent"),
    [
        ("travel_X", "travel"),
        ("autos", "auto"),
        ("direct debit", "direct_debit"),
        ("AG--PR-002", "AG-PR-002"),
        ("chequ", "cheque"),
    ],
)
def test_a_slip_looks_like_its_frequent_value(rare: str, frequent: str) -> None:
    assert looks_like(rare, frequent)


@pytest.mark.parametrize(
    ("rare", "frequent"),
    [("qc", "QC"), ("AG-PR-003", "AG-PR-002"), ("ON", "AB"), ("home", "travel"), ("M", "F")],
)
def test_distinct_values_and_case_variants_are_not_slips(rare: str, frequent: str) -> None:
    assert not looks_like(rare, frequent)


def test_a_value_as_frequent_as_the_other_is_not_a_near_miss() -> None:
    assert near_misses([("auto", 500), ("autos", 400)]) == []
    assert near_misses([("auto", 500), ("autos", 2)]) == [("autos", 2, "auto")]


def test_only_an_isolated_year_is_a_placeholder() -> None:
    assert placeholder_year({2020: 5, 2021: 5}) is None
    assert placeholder_year({9999: 5}) is None
    assert placeholder_year({1899: 1, 1901: 2, 1902: 2}) is None
    last = placeholder_year({2020: 5, 2027: 1, 9999: 2})
    assert last and (last.end, last.year, last.dates, last.next_year) == ("last", 9999, 2, 2027)
    first = placeholder_year({1900: 3, 1990: 5})
    assert first and (first.end, first.year, first.next_year) == ("first", 1900, 1990)


def test_every_code_has_its_words() -> None:
    assert set(ROLE_WORDS) | {"repeated_text"} == set(get_args(ColumnRole))
    assert set(CLUE_TITLES) == set(CLUE_QUESTIONS) == set(get_args(ClueCode))
    assert set(LEVEL_WORDS) == set(get_args(PriorityLevel))
    assert {code for _, codes in BRIEF_GROUPS for code in codes} == set(get_args(BriefCode))
    assert set(FINDING_NOUNS) <= set(ADVICE)


def test_the_glossary_is_in_alphabetical_order_without_repetition() -> None:
    terms = [term.casefold() for term, _ in GLOSSARY]
    assert terms == sorted(set(terms))


def test_a_share_is_never_rounded_to_none_or_all() -> None:
    assert [about(x) for x in (0, 0.0001, 0.5, 0.9999, 1)] == [
        "0%",
        "less than 1%",
        "50%",
        "more than 99%",
        "100%",
    ]
    assert [plain_number(x) for x in (1200, 1200.0, 0.0012, -3.456)] == [
        "1,200",
        "1,200",
        "0.0012",
        "-3.46",
    ]


def test_an_identifier_that_repeats_often_is_only_to_check(tmp_path: Path) -> None:
    source = tmp_path / "orders.csv"
    lines = [f"ORD-{i:05d},CUS-{i % 60:05d},{i}.5" for i in range(300)]
    source.write_text("order_id,customer_id,total\n" + "\n".join(lines), "utf-8")
    generate_reports([source], output_dir=tmp_path / "out")
    document = json.loads((tmp_path / "out" / "orders.json").read_text(encoding="utf-8"))
    found = [
        item
        for item in _dataset(document)["guide"]["priorities"]
        if item["code"] == "identifier.repetition"
    ]
    assert [item["level"] for item in found] == ["check"]


def test_the_themes_are_always_the_same_five_and_repeat_the_findings(built) -> None:
    _, document, _ = built
    dataset = _dataset(document)
    themes = {theme["theme"]: theme for theme in dataset["guide"]["themes"]}
    assert list(themes) == list(get_args(ThemeCode))
    found = {
        (item["code"], item["unit"], item["total"])
        for name, theme in themes.items()
        if name != "completeness"
        for item in theme["findings"]
    }
    assert found == {
        (item["code"], item["unit"], item["total"]) for item in dataset["guide"]["priorities"]
    }
    ids = _ids(document)
    assert ids["email"] in themes["validity"]["column_ids"]
    missing = themes["completeness"]
    assert missing["findings"][0]["total"] == dataset["summary"]["missing_count"]
    assert set(missing["column_ids"]) == {ids["claim_date"], ids["claim_status"]}


def test_every_finding_code_has_a_theme() -> None:
    assert set(FINDING_NOUNS) - {"presence.empty_column", "values.constant_column"} == set(THEME_OF)
    assert set(THEME_OF.values()) | {"completeness"} == set(get_args(ThemeCode))
    assert set(THEME_TITLES) == set(THEME_HINTS) == set(get_args(ThemeCode))


@pytest.mark.parametrize(
    ("states", "expected"),
    [
        ({"none_detected", "not_applicable"}, "none_detected"),
        ({"none_detected", "partial"}, "partial"),
        ({"none_detected", "not_assessed"}, "partial"),
        ({"not_assessed", "failed", "not_applicable"}, "not_assessed"),
        ({"not_applicable"}, "not_applicable"),
        (set(), "not_applicable"),
    ],
)
def test_nothing_found_is_not_said_when_a_check_did_not_run(states, expected) -> None:
    assert themes_module._state(False, states) == expected
    assert themes_module._state(True, states) == "detected"


def test_a_theme_says_when_the_duplicates_were_not_looked_for(built) -> None:
    out, _, _ = built
    dataset = load_profile(out / "r.json").report.datasets[0]
    dataset.summary.duplicate_row_status = "disabled"
    dataset.summary.duplicate_row_count = None
    for column in dataset.columns:
        column.summary.findings.issues.items = []
        column.summary.findings.issues.assessments = []
    uniqueness = themes_module.build_themes(dataset)[1]
    assert (uniqueness.theme, uniqueness.state) == ("uniqueness", "not_assessed")


def test_the_uses_group_the_roles_and_filter_the_column_overview(built) -> None:
    _, document, html = built
    guide = _dataset(document)["guide"]
    assert set(USE_OF) == set(get_args(ColumnRole))
    assert set(USE_TITLES) == set(get_args(ColumnUse))
    uses = {item["use"]: item["column_ids"] for item in guide["uses"]}
    for reading in guide["columns"]:
        assert reading["use"] == USE_OF[reading["role"]]
        assert (reading["column_id"] in uses.get(reading["use"], [])) == bool(reading["use"])
    for use, ids in uses.items():
        assert f'data-mode="use-{use}"' in html
        for column_id in ids:
            row = re.search(rf'<tr id="sum-{column_id}"[^>]*data-flags="([^"]*)"', html)
            assert row and f"use-{use}" in row.group(1).split()


def test_the_page_prints_the_five_themes_before_the_priorities(built) -> None:
    _, _, html = built
    assert html.count('<li class="theme ') == 5
    assert html.index('id="quality"') < html.index('id="themes"') < html.index('id="priorities"')
