# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract checks for the packaged CRM demonstration."""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from datetime import date
from pathlib import Path

from generate_outputs import produced

from tabalyst.generate_service import build_generate_plan, generate_datasets


def test_crm_example_accounts_and_profile(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    dirty_dir = tmp_path / "dirty"
    generate_datasets(build_generate_plan(example="crm", rows=500, output_dir=clean_dir))
    generate_datasets(build_generate_plan(
        example="crm", rows=500, anomaly_profile="dirty_realistic",
        output_dir=dirty_dir,
    ))
    clean = produced(clean_dir, "crm-contacts.csv")
    assert clean.read_bytes() == produced(dirty_dir, clean.name).read_bytes()

    with clean.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 500
    assert len({row["contact_id"] for row in rows}) == 500
    accounts: dict[str, tuple[str, ...]] = {}
    for row in rows:
        account = tuple(row[field] for field in (
            "company_name", "industry", "company_size", "country",
            "city", "province_code", "postal_code",
        ))
        assert accounts.setdefault(row["company_id"], account) == account
        assert row["email"] == "" or row["email"].endswith(".example")
        assert row["country"] == "Canada"
        if row["opportunity_stage"] == "None":
            assert not any(row[field] for field in (
                "opportunity_amount", "opportunity_probability",
                "opportunity_close_date",
            ))
    assert len(accounts) == 400

    summary = json.loads((produced(dirty_dir, "crm-contacts.dirty_realistic.summary.json")).read_text())
    assert summary["total_rows"] == 500
    assert summary["events"] > 0
    assert summary["changed_cells"] == summary["events"]
    assert summary["operations"][0]["requested_rows"] == 30


OWNERS = {
    "key_accounts": {"Avery Bouchard", "Riley Thompson"},
    "montreal": {"Jordan Tremblay", "Camille Gagnon"},
    "toronto": {"Alex Chen", "Priya Sharma"},
    "QC": {"Taylor Roy", "Morgan Lee", "Maxime Côté", "Émilie Lavoie", "Olivier Pelletier",
           "Sophie Bergeron", "Gabriel Leblanc", "Julie Fortin", "Mathieu Gauthier", "Isabelle Morin"},
    "ON": {"Ryan Mitchell", "Emma Wilson", "Kevin Nguyen"},
    "other": {"Sam Patel"},
}


def _territory(row: dict[str, str]) -> str:
    """The first rule of the owner that the row meets: amount, then city, then province."""
    if row["opportunity_amount"] and float(row["opportunity_amount"]) >= 75000:
        return "key_accounts"
    if row["city"] in {"Montréal", "Toronto"}:
        return {"Montréal": "montreal", "Toronto": "toronto"}[row["city"]]
    return row["province_code"] if row["province_code"] in {"QC", "ON"} else "other"


def _crm_rows(tmp_path: Path, rows: int) -> list[dict[str, str]]:
    generate_datasets(build_generate_plan(example="crm", rows=rows, output_dir=tmp_path))
    with (produced(tmp_path, "crm-contacts.csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_crm_owners_are_assigned_by_amount_then_city_then_province(tmp_path: Path) -> None:
    rows = _crm_rows(tmp_path, 20000)
    seen: dict[str, set[str]] = {}
    for row in rows:
        if row["owner"]:
            seen.setdefault(_territory(row), set()).add(row["owner"])
    assert seen == OWNERS


def test_crm_close_dates_rarely_fall_on_a_weekend(tmp_path: Path) -> None:
    rows = _crm_rows(tmp_path, 20000)
    days = Counter(date.fromisoformat(row["opportunity_close_date"]).weekday()
                   for row in rows if row["opportunity_close_date"])
    total = sum(days.values())
    assert (days[5] + days[6]) / total < 0.05
    assert 0 < days[6] < days[5]


def test_crm_accounts_follow_the_weight_of_their_city_within_its_province(tmp_path: Path) -> None:
    """400 accounts land within two of the share of their city, and each city keeps its province."""
    from tabalyst.generate_references import CommonReferences

    tables = CommonReferences().tables
    cities = tables["geography/cities_ca.csv"]
    provinces = {row["province_code"]: int(row["weight"]) for row in tables["geography/provinces_ca.csv"]}
    within: Counter[str] = Counter()
    for city in cities:
        within[city["province_code"]] += int(city["weight"])
    accounts = {row["company_id"]: (row["province_code"], row["city"]) for row in _crm_rows(tmp_path, 4000)}
    assert len(accounts) == 400
    counts = Counter(accounts.values())
    home = {city["city_name"]: city["province_code"] for city in cities}
    assert all(home[city] == province for province, city in counts)
    for city in cities:
        code = city["province_code"]
        expected = 400 * provinces[code] / sum(provinces.values()) * int(city["weight"]) / within[code]
        assert abs(counts[(code, city["city_name"])] - expected) < 2
    by_province = Counter(province for province, _ in accounts.values())
    assert by_province["QC"] > by_province["ON"] > max(
        count for code, count in by_province.items() if code not in {"QC", "ON"})


def test_crm_probability_is_normal_around_the_middle_of_its_stage(tmp_path: Path) -> None:
    rows = _crm_rows(tmp_path, 20000)
    for stage, (mean, sigma) in {"Discovery": (17, 4), "Proposal": (40, 5), "Negotiation": (72, 6)}.items():
        values = [int(row["opportunity_probability"]) for row in rows
                  if row["opportunity_stage"] == stage and row["opportunity_probability"]]
        assert abs(statistics.mean(values) - mean) < 1
        assert statistics.pstdev(values) < sigma
        middle = Counter(values).most_common(1)[0][0]
        assert abs(middle - mean) <= 3


def test_crm_industry_depends_on_the_city_and_sets_the_company_size(tmp_path: Path) -> None:
    accounts = {row["company_id"]: row for row in _crm_rows(tmp_path, 4000)}.values()
    metros = [row["industry"] for row in accounts if row["city"] in {"Montréal", "Toronto", "Vancouver"}]
    elsewhere = [row["industry"] for row in accounts
                 if row["city"] not in {"Montréal", "Toronto", "Vancouver", "Québec", "Ottawa",
                                        "Victoria", "Halifax"}]
    assert metros.count("Software") / len(metros) > 2 * elsewhere.count("Software") / len(elsewhere)
    assert Counter(elsewhere).most_common(1)[0][0] == "Manufacturing"
    sizes = {"1-10": 0, "11-50": 1, "51-200": 2, "201-1000": 3, "1001+": 4}

    def size(industry: str) -> float:
        return statistics.mean(sizes[row["company_size"]] for row in accounts if row["industry"] == industry)

    assert size("Hospitality") < size("Manufacturing")
    assert size("Professional Services") < size("Education")


def test_crm_person_language_follows_the_province_and_sets_the_names(tmp_path: Path) -> None:
    from tabalyst.generate_references import CommonReferences

    rows = _crm_rows(tmp_path, 20000)

    def french(keep: object) -> float:
        group = [row for row in rows if keep(row)]  # type: ignore[operator]
        return sum(row["person_language"] == "fr" for row in group) / len(group)

    assert 0.62 <= french(lambda row: row["province_code"] == "QC") <= 0.68
    assert 0.17 <= french(lambda row: row["province_code"] == "ON") <= 0.24
    assert 0.005 <= french(lambda row: row["province_code"] not in {"QC", "ON"}) <= 0.06
    tables = CommonReferences().tables
    english = {row["first_name"] for row in tables["people/first_names_en_ca.csv"]}
    french_names = {row["first_name"] for row in tables["people/first_names_fr_qc.csv"]}
    for row in rows:
        assert row["first_name"] in (french_names if row["person_language"] == "fr" else english)


def test_crm_lead_source_depends_on_the_company_size(tmp_path: Path) -> None:
    rows = _crm_rows(tmp_path, 20000)

    def share(source: str, sizes: set[str]) -> float:
        group = [row for row in rows if row["company_size"] in sizes]
        return sum(row["lead_source"] == source for row in group) / len(group)

    assert len({row["lead_source"] for row in rows}) == 10
    assert share("Outbound", {"1001+"}) > 3 * share("Outbound", {"1-10"})
    assert share("Website", {"1-10"}) > 2 * share("Website", {"1001+"})


def test_crm_columns_follow_their_cross_column_rules(tmp_path: Path) -> None:
    """The clean file holds no exception to the rules a cross-column analysis may look for."""
    generate_datasets(build_generate_plan(example="crm", rows=3000, output_dir=tmp_path))
    with (produced(tmp_path, "crm-contacts.csv")).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    probability = {"Discovery": (10, 25), "Proposal": (30, 50), "Negotiation": (60, 85),
                   "Closed Won": (100, 100), "Closed Lost": (0, 0)}
    lifecycle = {"None": {"Lead", "Qualified", "Customer"}, "Discovery": {"Opportunity"},
                 "Proposal": {"Opportunity"}, "Negotiation": {"Opportunity"},
                 "Closed Won": {"Customer"}, "Closed Lost": {"Lead", "Qualified"}}
    for row in rows:
        stage, closed = row["opportunity_stage"], row["opportunity_close_date"]
        assert row["lifecycle_stage"] in lifecycle[stage]
        if row["last_activity_at"]:
            assert row["last_activity_at"] >= row["created_at"]
            assert date.fromisoformat(row["last_activity_at"]).weekday() < 5
        if row["opportunity_probability"]:
            low, high = probability[stage]
            assert low <= int(row["opportunity_probability"]) <= high
        if closed:
            assert closed >= row["created_at"]
            assert (closed <= "2026-09-30") == stage.startswith("Closed")
        if row["owner"]:
            assert row["owner"] in OWNERS[_territory(row)]
    years = Counter(row["created_at"][:4] for row in rows)
    assert years["2025"] > 2 * years["2020"]
    assert 0.26 <= sum(row["marketing_opt_in"] == "true" for row in rows) / len(rows) <= 0.34

    def median(size: str) -> float:
        return statistics.median(float(row["opportunity_amount"]) for row in rows
                                 if row["company_size"] == size and row["opportunity_amount"])

    assert median("1-10") < median("51-200") < median("1001+")


def test_crm_rule_breaks_logs_each_broken_rule_with_its_class(tmp_path: Path) -> None:
    """Each class of rule_breaks changes some rows, and its log says which cells."""
    generate_datasets(build_generate_plan(
        example="crm", rows=5000, anomaly_profile="rule_breaks", output_dir=tmp_path,
    ))
    with (produced(tmp_path, "crm-contacts.rule_breaks.changes.csv")).open(encoding="utf-8", newline="") as stream:
        changes = list(csv.DictReader(stream))
    classes = Counter(change["class"] for change in changes)
    assert set(classes) == {
        "probability_vs_stage", "lifecycle_vs_stage", "status_vs_lifecycle", "closed_in_future",
        "activity_before_creation", "owner_vs_territory", "company_name_variant",
    }
    assert all(count > 0 for count in classes.values())
    with (produced(tmp_path, "crm-contacts.rule_breaks.csv")).open(encoding="utf-8", newline="") as stream:
        dirty = list(csv.DictReader(stream))
    # row_number counts the header as line 1.
    broken = {int(change["row_number"]) - 2 for change in changes if change["class"] == "closed_in_future"}
    assert all(dirty[index]["opportunity_close_date"] == "2027-03-15"
               and dirty[index]["opportunity_stage"] == "Closed Won" for index in broken)


def test_crm_missing_values_depend_on_other_columns(tmp_path: Path) -> None:
    generate_datasets(build_generate_plan(example="crm", rows=6000, output_dir=tmp_path))
    with (produced(tmp_path, "crm-contacts.csv")).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))

    def empty(column: str, keep: object) -> float:
        group = [row for row in rows if keep(row)]  # type: ignore[operator]
        return sum(not row[column] for row in group) / len(group)

    assert empty("phone", lambda row: not row["email"]) > 0.4
    assert empty("phone", lambda row: row["email"]) < 0.06
    assert empty("last_activity_at", lambda row: row["lifecycle_stage"] == "Lead") > 0.15
    assert empty("last_activity_at", lambda row: row["lifecycle_stage"] == "Customer") < 0.05
    assert empty("opportunity_amount", lambda row: row["opportunity_stage"] == "Closed Won") == 0
