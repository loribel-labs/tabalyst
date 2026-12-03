# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract tests of the Generate period, enabled lot by lot.

The contract is ``docs/dev/generate/period.md`` (the section of each test is in
its docstring); the ADR is ``2026-12-03-generate-period-contract``. Lot 0
enables the non-regression guards of rule 1 and the checks that the contract
document and these tests agree. Later lots carry ``@contract("<lot>")`` and are
strict expected failures until the lot is listed in ``ENABLED_LOTS``: they run,
they must fail, and when the lot delivers the behavior they pass unexpectedly
and fail the suite, so the lot has to add its number here.
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import TypeVar, cast

import pytest
import yaml
from generate_package_fixture import write_columns_package
from typer.testing import CliRunner

from tabalyst.cli.app import app
from tabalyst.generate_insurance import BRANCHES
from tabalyst.generate_service import build_generate_plan, generate_datasets

ENABLED_LOTS: set[str] = {"0"}

CONTRACT = Path(__file__).resolve().parents[1] / "docs" / "dev" / "generate" / "period.md"

# Contract 4: the one column per package that a period constrains. A package
# declares it even when it takes no period, so a later --date-field can attach.
MAIN_DATES = {
    "ecommerce": "order_date",
    "crm": "created_at",
    "insurance": "date_debut",
    "computer": "release_date",
}

# Contract 3 rule 1: the bytes of the shipped packages without any period
# option. These digests are the non-regression guard, so a lot that changes one
# of them has changed output it was not supposed to touch.
BASELINE_DIGESTS = {
    ("ecommerce", "ecommerce-orders.csv"):
        "35f576cf8af0600c4b8c0ba0b49b8c3a179639132fa8d63deb81fd0371c45d0e",
    ("crm", "crm-contacts.csv"):
        "2d309c295d17fa7e58e8360f5c4eb308f8f3d5ceebfcd47741b633ccf29d4757",
}
BASELINE_ROWS = 200

# Insurance writes one CSV per branch plus a combined one; the cohort of contract
# 6.1 is a property of the whole population, so the tests name the combined file
# instead of taking whichever the filesystem lists first.
INSURANCE_ALL_BRANCHES = "insurance-combined.csv"

# Contract 2.1: a package whose own defaults carry the period. Its native window
# is far wider than the requested one, so a date inside the request proves the
# defaults were read and not ignored.
PERIOD_DEFAULTS_PACKAGE = """
id: period-defaults
defaults: {{rows: 300, seed: 3, start_date: '{start}', end_date: '{end}'}}
datasets:
  - id: events
    rows: 300
    columns:
      - name: event_id
        type: string
        generate: {{kind: sequence, prefix: 'E-', width: 5}}
      - name: event_date
        type: date
        period_role: anchor
        generate: {{kind: date, min: '2019-01-01', max: '2024-12-31'}}
"""

F = TypeVar("F", bound=Callable[..., object])


def contract(lot: str) -> Callable[[F], F]:
    """Mark a test as the contract of a lot; strict xfail until the lot is enabled."""
    def decorate(test: F) -> F:
        marked = pytest.mark.period_lot(lot)(test)
        if lot in ENABLED_LOTS:
            return cast(F, marked)
        return cast(F, pytest.mark.xfail(
            strict=True,
            reason=f"Generate period lot {lot} is not implemented yet")(marked))
    return decorate


def _generate(example: str, tmp_path: Path, *args: str) -> Path:
    """Run the CLI for one packaged example into its own directory; fail on a nonzero exit."""
    out = tmp_path / example
    result = CliRunner().invoke(
        app, ["generate", "--example", example, "-d", str(out), *args])
    assert result.exit_code == 0, result.output
    return out


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _years(rows: list[dict[str, str]], column: str) -> set[int]:
    """The years of an ISO date column, skipping the rows where it is empty."""
    return {date.fromisoformat(row[column]).year for row in rows if row[column]}


def _insurance_start(row: dict[str, str]) -> date:
    """Read ``date_debut`` in the date convention of the row's branch (contract 6.1)."""
    return datetime.strptime(row["date_debut"], BRANCHES[row["filiale"]][2]).date()  # noqa: DTZ007


def _period_package(destination: Path, *, start: str, end: str) -> Path:
    """A minimal package that declares a period in its ``defaults`` (contract 2.1).

    The fixture builder does not know the ``period`` root key, so the block is
    added to the written manifest here; lot 2 teaches the builder about it.
    """
    source = write_columns_package(destination, PERIOD_DEFAULTS_PACKAGE.format(
        start=start, end=end))
    manifest_path = source / "dataset.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["period"] = {
        "dataset": "events", "anchor": "event_date",
        "native": {"start": "2019-01-01", "end": "2024-12-31"},
    }
    manifest_path.write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return source


# --- Lot 0: the contract and these tests agree (enabled) -------------------------------


@contract("0")
def test_contract_document_declares_a_main_date_for_every_package() -> None:
    """Contract 4: the main date of each package is written down, not implied."""
    text = CONTRACT.read_text(encoding="utf-8")
    for package, column in MAIN_DATES.items():
        assert f"`{package}` | `{column}`" in text, (
            f"{package} must be listed with main date {column} in {CONTRACT.name}")


@contract("0")
def test_contract_document_states_the_three_options_and_the_error_codes() -> None:
    """Contract 2 and 3: the option names and error codes are fixed by the document."""
    text = CONTRACT.read_text(encoding="utf-8")
    for token in ("--year", "--start-date", "--end-date", "--as-of-date"):
        assert token in text
    for code in ("GENERATION_PERIOD", "PACKAGE_PERIOD"):
        assert code in text


# --- Lot 0: rule 1, no period means no change (enabled) --------------------------------


@contract("0")
@pytest.mark.parametrize(("example", "name"), sorted(BASELINE_DIGESTS))
def test_output_is_unchanged_without_a_period_option(
    example: str, name: str, tmp_path: Path,
) -> None:
    """Contract 3 rule 1: the same command keeps producing the same bytes."""
    out = tmp_path / example
    generate_datasets(build_generate_plan(
        example=example, rows=BASELINE_ROWS, output_dir=out))
    digest = hashlib.sha256((out / name).read_bytes()).hexdigest()
    assert digest == BASELINE_DIGESTS[(example, name)], (
        f"{example}/{name} changed without a period option; "
        "rule 1 of the period contract forbids that")


@contract("0")
def test_reference_date_still_comes_from_the_package_without_a_period() -> None:
    """Contract 1: as_of_date keeps its own job and its packaged default."""
    plan = build_generate_plan(example="ecommerce", rows=10, output_dir=None,
                               output=None, validate_only=True)
    assert plan.as_of_date == "2026-09-30"


# --- Lot 1: the options exist and are validated ----------------------------------------


@contract("1")
def test_year_is_a_shorthand_for_the_whole_calendar_year(tmp_path: Path) -> None:
    """Contract 2: --year YYYY means 1 January to 31 December of that year."""
    out = _generate("ecommerce", tmp_path, "--rows", "200", "--year", "2024")
    assert _years(_rows(out / "ecommerce-orders.csv"), "order_date") == {2024}


@contract("1")
def test_year_cannot_be_combined_with_explicit_bounds(tmp_path: Path) -> None:
    """Contract 3 rule 2: no merge rule and no precedence between the two forms."""
    result = CliRunner().invoke(app, [
        "generate", "--example", "ecommerce", "--rows", "10",
        "-d", str(tmp_path / "out"),
        "--year", "2024", "--start-date", "2024-01-01"])
    assert result.exit_code != 0
    assert "GENERATION_PERIOD" in result.output


@contract("1")
@pytest.mark.parametrize("bound", ["--start-date", "--end-date"])
def test_the_explicit_form_requires_both_bounds(bound: str, tmp_path: Path) -> None:
    """Contract 3 rule 3: one bound alone is an error, not an open interval."""
    result = CliRunner().invoke(app, [
        "generate", "--example", "ecommerce", "--rows", "10",
        "-d", str(tmp_path / "out"), bound, "2024-06-01"])
    assert result.exit_code != 0
    assert "GENERATION_PERIOD" in result.output


@contract("1")
def test_the_end_of_the_period_cannot_precede_its_start(tmp_path: Path) -> None:
    """Contract 3 rule 4: end_date >= start_date."""
    result = CliRunner().invoke(app, [
        "generate", "--example", "ecommerce", "--rows", "10",
        "-d", str(tmp_path / "out"),
        "--start-date", "2024-06-30", "--end-date", "2024-06-01"])
    assert result.exit_code != 0
    assert "GENERATION_PERIOD" in result.output


@contract("1")
def test_a_single_day_is_a_valid_period(tmp_path: Path) -> None:
    """Contract 3 rule 4: the bounds are inclusive, so start == end is one day."""
    out = _generate("ecommerce", tmp_path, "--rows", "50",
                    "--start-date", "2024-06-10", "--end-date", "2024-06-10")
    dates = {row["order_date"] for row in _rows(out / "ecommerce-orders.csv")}
    assert dates == {"2024-06-10"}


@contract("1")
def test_the_reference_date_defaults_to_the_end_of_the_period() -> None:
    """Contract 3 rule 5: a period moves as_of_date unless it is given explicitly."""
    plan = build_generate_plan(example="ecommerce", rows=10, validate_only=True,
                               year=2024)
    assert plan.as_of_date == "2024-12-31"


@contract("1")
def test_an_explicit_reference_date_wins_over_the_period() -> None:
    """Contract 3 rule 5: asking what the data looked like mid-period is legitimate."""
    plan = build_generate_plan(example="ecommerce", rows=10, validate_only=True,
                               year=2024, as_of_date="2024-07-01")
    assert plan.as_of_date == "2024-07-01"


@contract("1")
def test_the_period_is_reproducible_from_the_seed(tmp_path: Path) -> None:
    """Contract 3 rule 7: same options and seed, same file."""
    digests = []
    for run in ("first", "second"):
        out = tmp_path / run
        generate_datasets(build_generate_plan(
            example="ecommerce", rows=200, output_dir=out, seed=7, year=2024))
        digests.append(hashlib.sha256((out / "ecommerce-orders.csv").read_bytes()).hexdigest())
    assert digests[0] == digests[1]


@contract("2")
def test_a_package_can_declare_a_period_in_its_defaults(tmp_path: Path) -> None:
    """Contract 2.1: the package defaults are one of the three surfaces.

    Asserted on the generated dates rather than on an attribute of the plan, so
    that the test cannot pass merely because a ``period`` field exists.
    """
    source = _period_package(tmp_path, start="2021-02-01", end="2021-04-30")
    out = tmp_path / "out"
    generate_datasets(build_generate_plan(source, output_dir=out))
    dates = [date.fromisoformat(row["event_date"])
             for row in _rows(out / "events.csv")]
    assert dates
    for value in dates:
        assert date(2021, 2, 1) <= value <= date(2021, 4, 30)


# --- Lot 2: the declarative engine honors the guarantee --------------------------------


@contract("2")
@pytest.mark.parametrize(("example", "dataset"), [
    ("ecommerce", "ecommerce-orders"),
    ("crm", "crm-contacts"),
])
def test_every_clean_main_date_is_inside_the_period(
    example: str, dataset: str, tmp_path: Path,
) -> None:
    """Contract 4: the period guarantee, on the two declarative packages."""
    out = _generate(example, tmp_path, "--rows", "2000",
                    "--start-date", "2023-04-01", "--end-date", "2023-09-30")
    rows = _rows(out / f"{dataset}.csv")
    assert len(rows) == 2000
    column = MAIN_DATES[example]
    for row in rows:
        assert date(2023, 4, 1) <= date.fromisoformat(row[column]) <= date(2023, 9, 30)


@contract("2")
def test_dependent_dates_may_leave_the_period(tmp_path: Path) -> None:
    """Contract 4: a delivery after the period is business logic, not a defect."""
    out = _generate("ecommerce", tmp_path, "--rows", "2000",
                    "--start-date", "2023-01-01", "--end-date", "2023-12-31")
    rows = _rows(out / "ecommerce-orders.csv")
    delivered = [row for row in rows if row["delivery_date"]]
    assert delivered, "the period must still produce delivered orders"
    assert any(date.fromisoformat(row["delivery_date"]).year == 2024
               for row in delivered), (
        "an order late in December must be able to arrive in January")


@contract("2")
def test_the_row_count_is_respected_on_a_short_period(tmp_path: Path) -> None:
    """Contract 3 rule 6: a period never silently shortens the file."""
    out = _generate("ecommerce", tmp_path, "--rows", "5000",
                    "--start-date", "2024-11-01", "--end-date", "2024-11-30")
    assert len(_rows(out / "ecommerce-orders.csv")) == 5000


@contract("2")
def test_monthly_seasonality_survives_a_period(tmp_path: Path) -> None:
    """Contract 7: by_month is indexed by month, so it still applies in any year."""
    out = _generate("ecommerce", tmp_path, "--rows", "20000", "--year", "2023")
    rows = _rows(out / "ecommerce-orders.csv")
    amounts: dict[int, list[float]] = {}
    for row in rows:
        month = date.fromisoformat(row["order_date"]).month
        if row["order_amount"]:
            amounts.setdefault(month, []).append(float(row["order_amount"]))
    assert amounts.keys() >= {2, 12}, "20000 rows over a year must cover every month"
    december = sum(amounts[12]) / len(amounts[12])
    february = sum(amounts[2]) / len(amounts[2])
    assert december > february, "the December factor of 1.35 must still lift the amounts"


# --- Lot 3: anomalies stay anomalies ---------------------------------------------------


@contract("3")
def test_a_delivery_before_order_break_still_violates_its_rule(tmp_path: Path) -> None:
    """Contract 8: the class must violate its rule on a period away from the native one."""
    out = _generate("ecommerce", tmp_path, "--rows", "5000", "--year", "2019",
                    "--anomaly-profile", "rule_breaks")
    rows = _rows(out / "ecommerce-orders.csv")
    broken = [row for row in rows
              if row["delivery_date"] and row["order_date"]
              and date.fromisoformat(row["delivery_date"])
              < date.fromisoformat(row["order_date"])]
    assert broken, "delivery_before_order produced no violation on a 2019 period"


# --- Lot 4: Insurance, cohort semantics ------------------------------------------------


@contract("4")
def test_insurance_generates_only_contracts_underwritten_in_the_period(
    tmp_path: Path,
) -> None:
    """Contract 6.1: the cohort reading of the period, on date_debut."""
    out = _generate("insurance", tmp_path, "--rows", "2000", "--year", "2022")
    rows = _rows(out / INSURANCE_ALL_BRANCHES)
    assert rows
    for row in rows:
        assert _insurance_start(row).year == 2022


@contract("4")
def test_insurance_birth_dates_stay_outside_the_period(tmp_path: Path) -> None:
    """Contract 6.1: a birth date is a fixed date, never pulled into the period."""
    out = _generate("insurance", tmp_path, "--rows", "2000", "--year", "2022")
    rows = _rows(out / INSURANCE_ALL_BRANCHES)
    births = {row["date_naissance"] for row in rows if row["date_naissance"]}
    assert births, "the package must still write birth dates"
    assert any("2022" not in value for value in births)


# --- Lot 5: Computer refuses the period ------------------------------------------------


@contract("5")
@pytest.mark.parametrize("option", [
    ["--year", "2024"],
    ["--start-date", "2024-01-01", "--end-date", "2024-12-31"],
])
def test_computer_refuses_a_period_with_its_reason(
    option: list[str], tmp_path: Path,
) -> None:
    """Contract 6.2: an explicit refusal that names the catalog, not a silent fallback."""
    result = CliRunner().invoke(app, [
        "generate", "--example", "computer", "--rows", "10",
        "-d", str(tmp_path / "out"), *option])
    assert result.exit_code != 0
    assert "GENERATION_PERIOD" in result.output
    assert "does not support a generation period" in result.output
