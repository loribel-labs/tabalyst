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
import json
import shutil
from collections.abc import Callable
from datetime import date, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from typing import TypeVar, cast

import pytest
import yaml
from generate_outputs import produced
from generate_package_fixture import write_columns_package
from typer.testing import CliRunner

from tabalyst.cli.app import app
from tabalyst.errors import ConfigurationError
from tabalyst.generate_insurance import (
    BRANCHES,
    MODERN_TARIFF,
    SCHEMA_V2,
    RegimeCalendar,
)
from tabalyst.generate_rules import (
    Constant,
    RuleContext,
    parse_catalogue,
    place_catalogue,
)
from tabalyst.generate_service import (
    ComputerPlan,
    build_generate_plan,
    generate_datasets,
    validate_generate_package,
)

ENABLED_LOTS: set[str] = {"0", "1", "2", "3", "4", "5"}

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
# of them has changed output it was not supposed to touch. The Insurance digest was
# measured with the code of dc39398, before lot 4 gave that package its period, and the
# Computer one with the code of 6d04655, before lot 5 gave that package its refusal. The
# e-commerce digest was measured again for 0.8.7, which changed that package on purpose:
# the status of an order follows its date (contract 5.1).
BASELINE_DIGESTS = {
    ("ecommerce", "ecommerce-orders.csv"):
        "4a02fd743306759193d23a085bbf0956eae83c56849e5fb211a03bef3a7fd8b1",
    ("crm", "crm-contacts.csv"):
        "2d309c295d17fa7e58e8360f5c4eb308f8f3d5ceebfcd47741b633ccf29d4757",
    ("insurance", "insurance-combined.csv"):
        "6b4434b1ca041fbd14c8fb7847ad120c5b0dc73d68a8dff6c4e8443116593673",
    ("computer", "computers-en.csv"):
        "f7cee853f174455d5653ea492095553ad5337ce672748d6d949c557170720fd7",
}
BASELINE_ROWS = 200

# Insurance writes one CSV per branch plus a combined one; the cohort of contract
# 6.1 is a property of the whole population, so the tests name the combined file
# instead of taking whichever the filesystem lists first.
INSURANCE_ALL_BRANCHES = "insurance-combined.csv"
# Insurance writes English headers by default, and each branch its own date convention;
# the combined file names the branch of each row in English.
INSURANCE_FORMATS = {"main": BRANCHES["principal"][2], "ontario": BRANCHES["ontario"][2],
                     "quebec": BRANCHES["quebec"][2]}
# Contract 6.1: one period long before the native window of Insurance (2016-09-18 to
# 2026-09-15), one inside it and one long after it.
INSURANCE_PERIODS = [("2012-01-01", "2012-12-31"),
                     ("2022-04-01", "2022-06-30"),
                     ("2031-01-01", "2031-12-31")]
# Contract 6.1: the engines of Insurance. The default output profile writes its rows through
# the provider of the declarative engine; a flattened profile and --relational go through the
# population model, which also chains renewals.
INSURANCE_ENGINES = {"provider": [], "flattened": ["--output-profile", "flattened"],
                     "relational": ["--relational"]}

# Contract 2.1: a package whose own defaults carry the period. Its native window
# is far wider than the requested one, so a date inside the request proves the
# defaults were read and not ignored.
PERIOD_DEFAULTS_PACKAGE = """
id: period-defaults
defaults: {{rows: 300, seed: 3, start_date: '{start}', end_date: '{end}'}}
period:
  dataset: events
  anchor: event_date
  native: {{start: '2019-01-01', end: '2024-12-31'}}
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

# Contract 5: the declarations of the declarative engine, on their own. The native
# window must be the declared window of the anchor, so a package cannot say one
# thing in its manifest and another in its schema.
PERIOD_DECLARATION_PACKAGE = """
id: period-declared
defaults: {{rows: 20, seed: 3, as_of_date: '2024-12-31'}}
period:
  dataset: events
  anchor: event_date
  native: {{start: '2019-01-01', end: '{native_end}'}}
datasets:
  - id: events
    rows: 20
    columns:
      - name: event_date
        type: date
        period_role: anchor
        generate: {{kind: date, min: '2019-01-01', max: '2024-12-31'}}
"""

# Contract 5.3: a case of the anchor dated in the last days before the reference date.
PERIOD_ANCHOR_CASE_PACKAGE = """
id: period-case
defaults: {rows: 200, seed: 3, as_of_date: '2024-12-31'}
period:
  dataset: events
  anchor: event_date
  native: {start: '2019-01-01', end: '2024-12-25'}
datasets:
  - id: events
    rows: 200
    columns:
      - {name: state, type: string, generate: {kind: choice, weights: {closed: 3, open: 1}}}
      - name: event_date
        type: date
        period_role: anchor
        depends_on: [state]
        generate:
          kind: date
          min: '2019-01-01'
          max: '2024-12-25'
          by_case: {from: state, cases: {open: {min: '2024-12-26', max: '2024-12-30'}}}
"""

# Contract 5: an entity that declares the anchor. The pool of an entity is periodized
# with the rest, so it may follow a period, but the main date belongs to a dataset.
PERIOD_ENTITY_ANCHOR_PACKAGE = """
id: period-entity
defaults: {rows: 20, seed: 3, as_of_date: '2024-12-31'}
entities:
  - id: people
    count: 5
    generator: person
    columns:
      - name: signed_at
        type: date
        period_role: anchor
        generate: {kind: date, min: '2019-01-01', max: '2024-12-31'}
datasets:
  - id: events
    rows: 20
    columns:
      - name: signed_at
        type: string
        generate: {kind: reference, entity: people, field: signed_at}
"""

# Contract 5: the same columns without the manifest block. A role that moves nothing
# is the silent fallback rule 8 forbids, so the package is refused.
PERIOD_ROLE_WITHOUT_BLOCK_PACKAGE = """
id: period-roleless
defaults: {rows: 20, seed: 3, as_of_date: '2024-12-31'}
datasets:
  - id: events
    rows: 20
    columns:
      - name: event_date
        type: date
        period_role: anchor
        generate: {kind: date, min: '2019-01-01', max: '2024-12-31'}
"""

# Contract 2.1: the same surface as PERIOD_DEFAULTS_PACKAGE without the declarative
# declarations of contract 5, which belong to lot 2. It proves that the period of a
# package's defaults crosses every key filter and reaches the resolved plan.
PERIOD_DEFAULTS_ONLY_PACKAGE = """
id: period-surface
defaults: {{rows: 20, seed: 3, start_date: '{start}', end_date: '{end}'}}
datasets:
  - id: events
    rows: 20
    columns:
      - name: event_id
        type: string
        generate: {{kind: sequence, prefix: 'E-', width: 5}}
"""

# Contract 8: a package whose anomaly profile is written with relative dates, both in the
# value of a replace and in the condition that selects the rows. The condition keeps the
# shape of the five Insurance ones the audit found, a lower bound on a date, which selects
# nothing at all once the period moves away from the literal it was written with.
PERIOD_ANOMALY_PACKAGE = """
id: period-anomaly
defaults: {rows: 400, seed: 5, as_of_date: '2024-12-31'}
period:
  dataset: events
  anchor: event_date
  native: {start: '2019-01-01', end: '2024-12-31'}
datasets:
  - id: events
    rows: 400
    columns:
      - name: event_date
        type: date
        period_role: anchor
        generate: {kind: date, min: '2019-01-01', max: '2024-12-31'}
      - name: closed_at
        type: date
        depends_on: [event_date]
        generate: {kind: relative_date, from: event_date, offset: 10}
anomaly_profiles:
  - id: recent_only
    targets: [events]
    operations:
      - kind: replace
        column: closed_at
        value: '@event_date-30d'
        rate: 1.0
        when: {event_date: '>=@as_of-90d'}
        class: closed_before_event
"""

# Contract 8: three periods for the anomaly classes, one long before and one long after the
# native window of the declarative packages (2019 to 2026), plus one inside it.
ANOMALY_PERIODS = [("2019-01-01", "2019-12-31"),
                   ("2024-04-01", "2024-06-30"),
                   ("2031-01-01", "2031-12-31")]

# Contract 8: every class the rule_breaks profile of a declarative package declares. A class
# that applies to no row at all is the silent defect of the lot, one step earlier than a
# date that stopped being wrong, so the journal is asked for all of them on every period.
RULE_BREAK_CLASSES = {
    "ecommerce": {"delivery_before_order", "delivered_when_cancelled", "currency_vs_country",
                  "state_vs_country", "apple_pay_on_web", "negative_amount"},
    "crm": {"probability_vs_stage", "lifecycle_vs_stage", "status_vs_lifecycle",
            "closed_in_future", "activity_before_creation", "owner_vs_territory",
            "company_name_variant"},
}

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


def _classes(journal: Path) -> set[str]:
    """The classes an anomaly journal carries, so that none of them applied nowhere."""
    return {row["class"] for row in _rows(journal) if row["class"]}


def _insurance_date(row: dict[str, str], column: str) -> date:
    """Read an Insurance date of the combined file in the convention of its row's branch."""
    return datetime.strptime(row[column], INSURANCE_FORMATS[row["branch"]]).date()


def _insurance_starts(out: Path, engine: str) -> list[date]:
    """The start dates of every contract an Insurance engine wrote (contract 6.1).

    The relational tables are written in ISO; the other engines write the combined file,
    with each branch in its own convention.
    """
    if engine == "relational":
        return [date.fromisoformat(row["start_date"]) for row in _rows(produced(out, "contracts.csv"))]
    return [_insurance_date(row, "start_date") for row in _rows(produced(out, INSURANCE_ALL_BRANCHES))]


def _adult_on(birth: date, day: date) -> bool:
    """Whether someone born on ``birth`` is at least 18 years old on ``day``."""
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day)) >= 18


def _period_package(destination: Path, *, start: str, end: str) -> Path:
    """A minimal package that declares a period in its ``defaults`` (contract 2.1)."""
    return write_columns_package(destination, PERIOD_DEFAULTS_PACKAGE.format(
        start=start, end=end))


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
    digest = hashlib.sha256(produced(out, name).read_bytes()).hexdigest()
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
def test_year_resolves_to_the_bounds_of_the_calendar_year() -> None:
    """Contract 2: --year YYYY is a shorthand for 1 January to 31 December.

    Asserted on the resolved plan, which is where lot 1 acts; the dates written in
    the file are the period guarantee of contract 4, checked by lot 2.
    """
    plan = build_generate_plan(example="ecommerce", rows=10, validate_only=True,
                               year=2024)
    assert plan.period is not None
    assert (plan.period.start_date, plan.period.end_date) == ("2024-01-01", "2024-12-31")


@contract("1")
def test_a_period_from_the_package_defaults_reaches_the_plan(tmp_path: Path) -> None:
    """Contract 2.1: the defaults of a package are the third input surface.

    The reference date is asserted too: it is derived from the period by rule 5, so
    the period cannot have been dropped by one of the key filters on the way.
    """
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-02-01", end="2021-04-30"))
    plan = build_generate_plan(source, validate_only=True)
    assert plan.period is not None
    assert (plan.period.start_date, plan.period.end_date) == ("2021-02-01", "2021-04-30")
    assert plan.as_of_date == "2021-04-30"


@contract("1")
def test_the_command_line_period_wins_over_the_package_defaults(tmp_path: Path) -> None:
    """Contract 2.1: a package states the period of the data it ships, not an order."""
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-02-01", end="2021-04-30"))
    plan = build_generate_plan(source, validate_only=True, year=2023)
    assert plan.period is not None
    assert (plan.period.start_date, plan.period.end_date) == ("2023-01-01", "2023-12-31")


@contract("1")
@pytest.mark.parametrize("override", [{}, {"year": 2024}])
def test_a_broken_period_in_the_package_defaults_names_the_package(
    override: dict[str, int], tmp_path: Path,
) -> None:
    """Contract 3: a package's own period declaration fails with PACKAGE_PERIOD.

    Checked with and without a command-line period: a malformed declaration in a
    shipped package must not go unnoticed because an option happened to override it.
    """
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-04-30", end="2021-02-01"))
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True, **override)


@contract("1")
def test_a_package_bound_with_a_time_part_is_refused(tmp_path: Path) -> None:
    """Contract 2: a bound is a calendar day, so a YAML timestamp is not one.

    An unquoted date in YAML arrives as ``date`` and is accepted; the same line with
    a time arrives as ``datetime``, a subclass of it, and must still be refused.
    """
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-02-01", end="2021-04-30"))
    manifest_path = source / "dataset.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["defaults"]["start_date"] = datetime(2021, 2, 1, 10, 0)
    manifest_path.write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("1")
def test_an_unquoted_package_bound_is_read_as_a_day(tmp_path: Path) -> None:
    """Contract 2.1: YAML turns an unquoted bound into a date, which is still a day."""
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-02-01", end="2021-04-30"))
    manifest_path = source / "dataset.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["defaults"]["start_date"] = date(2021, 2, 1)
    manifest_path.write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    plan = build_generate_plan(source, validate_only=True)
    assert plan.period is not None
    assert plan.period.start_date == "2021-02-01"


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
def test_a_single_day_is_accepted_as_a_period() -> None:
    """Contract 3 rule 4: the bounds are inclusive, so start == end is one day."""
    plan = build_generate_plan(example="ecommerce", rows=10, validate_only=True,
                               start_date="2024-06-10", end_date="2024-06-10")
    assert plan.period is not None
    assert plan.period.start_date == plan.period.end_date == "2024-06-10"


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
        digests.append(hashlib.sha256((produced(out, "ecommerce-orders.csv")).read_bytes()).hexdigest())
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
             for row in _rows(produced(out, "events.csv"))]
    assert dates
    for value in dates:
        assert date(2021, 2, 1) <= value <= date(2021, 4, 30)


# --- Lot 2: the declarative engine honors the guarantee --------------------------------


@contract("2")
def test_year_is_a_shorthand_for_the_whole_calendar_year(tmp_path: Path) -> None:
    """Contract 2 and 4: --year YYYY means 1 January to 31 December of that year."""
    out = _generate("ecommerce", tmp_path, "--rows", "200", "--year", "2024")
    assert _years(_rows(produced(out, "ecommerce-orders.csv")), "order_date") == {2024}


@contract("2")
def test_a_single_day_period_writes_a_single_day(tmp_path: Path) -> None:
    """Contract 3 rule 4 and 4: one day of bounds gives one day of main dates."""
    out = _generate("ecommerce", tmp_path, "--rows", "50",
                    "--start-date", "2024-06-10", "--end-date", "2024-06-10")
    dates = {row["order_date"] for row in _rows(produced(out, "ecommerce-orders.csv"))}
    assert dates == {"2024-06-10"}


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
    rows = _rows(produced(out, f"{dataset}.csv"))
    assert len(rows) == 2000
    column = MAIN_DATES[example]
    for row in rows:
        assert date(2023, 4, 1) <= date.fromisoformat(row[column]) <= date(2023, 9, 30)


@contract("2")
def test_dependent_dates_may_leave_the_period(tmp_path: Path) -> None:
    """Contract 4: a delivery after the period is business logic, not a defect.

    The data is observed a month after the period: observed on its last day, the orders of
    late December would still be in transit.
    """
    out = _generate("ecommerce", tmp_path, "--rows", "2000", "--start-date", "2023-01-01",
                    "--end-date", "2023-12-31", "--as-of-date", "2024-01-31")
    rows = _rows(produced(out, "ecommerce-orders.csv"))
    # The guarantee first: without it the rest of this test would pass on the native
    # window, where 2024 deliveries exist whether the period was honored or not.
    for row in rows:
        assert date.fromisoformat(row["order_date"]).year == 2023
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
    rows = _rows(produced(out, "ecommerce-orders.csv"))
    assert len(rows) == 5000
    # The count alone would hold on the native window, so the period is checked too:
    # the point of the rule is a full file *inside* a period too short for it.
    for row in rows:
        assert date(2024, 11, 1) <= date.fromisoformat(row["order_date"]) <= date(2024, 11, 30)


@contract("2")
def test_monthly_seasonality_survives_a_period(tmp_path: Path) -> None:
    """Contract 7: by_month is indexed by month, so it still applies in any year."""
    out = _generate("ecommerce", tmp_path, "--rows", "20000", "--year", "2023")
    rows = _rows(produced(out, "ecommerce-orders.csv"))
    amounts: dict[int, list[float]] = {}
    for row in rows:
        # The seasonality must hold *in the requested year*: without this the native
        # window would satisfy the December-over-February check on its own.
        assert date.fromisoformat(row["order_date"]).year == 2023
        month = date.fromisoformat(row["order_date"]).month
        if row["order_amount"]:
            amounts.setdefault(month, []).append(float(row["order_amount"]))
    assert amounts.keys() >= {2, 12}, "20000 rows over a year must cover every month"
    december = sum(amounts[12]) / len(amounts[12])
    february = sum(amounts[2]) / len(amounts[2])
    assert december > february, "the December factor of 1.35 must still lift the amounts"


@contract("2")
def test_follow_dates_keep_their_distance_to_the_reference_date(tmp_path: Path) -> None:
    """Contract 5: a follow window is translated, so it keeps its distance to the reference.

    The windows of ``crm`` are written relative to the day the data is observed: the last
    activity stops there, a forecast closing runs up to a year past it. Both must still
    hold once the period moved the reference date with it.
    """
    out = _generate("crm", tmp_path, "--rows", "3000",
                    "--start-date", "2023-04-01", "--end-date", "2023-06-30")
    rows = _rows(produced(out, "crm-contacts.csv"))
    reference = date(2023, 6, 30)
    # The guarantee first: the rest of this test would hold on the native window too.
    for row in rows:
        assert date(2023, 4, 1) <= date.fromisoformat(row["created_at"]) <= reference
    activity = [date.fromisoformat(row["last_activity_at"])
                for row in rows if row["last_activity_at"]]
    assert activity, "the period must still produce activity dates"
    assert max(activity) <= reference, (
        "a last activity after the reference date would be an activity in the future")
    closing = [date.fromisoformat(row["opportunity_close_date"])
               for row in rows if row["opportunity_close_date"]]
    assert any(value > reference for value in closing), (
        "an opportunity still open must keep a closing date in the future")


@contract("2")
def test_the_anchor_by_case_is_held_inside_a_short_period(tmp_path: Path) -> None:
    """Contract 5.3: the five last days before the reference fit inside a shorter period.

    The ``open`` case of ``event_date`` asks for a five-day window, which a period of
    three days cannot hold. Holding its bounds inside the period keeps the guarantee,
    where refusing the run would reject a period the contract calls valid (rule 4).
    """
    source = write_columns_package(tmp_path, PERIOD_ANCHOR_CASE_PACKAGE)
    out = tmp_path / "out"
    generate_datasets(build_generate_plan(source, output_dir=out, start_date="2024-06-10",
                                          end_date="2024-06-12"))
    rows = _rows(produced(out, "events.csv"))
    for row in rows:
        assert date(2024, 6, 10) <= date.fromisoformat(row["event_date"]) <= date(2024, 6, 12)
    assert any(row["state"] == "open" for row in rows)


@contract("2")
@pytest.mark.parametrize(("start", "end", "in_transit"), [
    ("2024-01-01", "2024-12-31", "2024-12-27"),
    ("2024-06-10", "2024-06-12", "2024-06-10"),
])
def test_ecommerce_orders_in_transit_are_those_of_the_last_five_days(
    start: str, end: str, in_transit: str, tmp_path: Path,
) -> None:
    """Contract 5.1: the status follows the date, whatever the length of the period."""
    out = _generate("ecommerce", tmp_path, "--rows", "4000", "--start-date", start, "--end-date", end)
    rows = _rows(produced(out, "ecommerce-orders.csv"))
    recent = {row["order_status"] for row in rows if row["order_date"] >= in_transit}
    older = {row["order_status"] for row in rows if row["order_date"] < in_transit}
    assert "Shipped" in recent and recent <= {"Shipped", "Cancelled"}
    assert older == ({"Delivered", "Returned", "Cancelled"} if start < in_transit else set())


@contract("2")
def test_a_package_without_a_period_anchor_refuses_a_period(tmp_path: Path) -> None:
    """Contract 3 rule 8: a period that would move nothing fails instead of being ignored."""
    source = write_columns_package(tmp_path, PERIOD_DEFAULTS_ONLY_PACKAGE.format(
        start="2021-02-01", end="2021-04-30"))
    with pytest.raises(ConfigurationError, match="GENERATION_PERIOD"):
        generate_datasets(build_generate_plan(source, output_dir=tmp_path / "out"))


@contract("2")
def test_a_native_window_that_contradicts_the_anchor_is_refused(tmp_path: Path) -> None:
    """Contract 5: period.native is the declared window of the anchor, or an error."""
    source = write_columns_package(tmp_path, PERIOD_DECLARATION_PACKAGE.format(
        native_end="2024-06-30"))
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("2")
def test_a_period_role_without_the_period_block_is_refused(tmp_path: Path) -> None:
    """Contract 5: a role the package never anchors would move nothing, silently."""
    source = write_columns_package(tmp_path, PERIOD_ROLE_WITHOUT_BLOCK_PACKAGE)
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("2")
def test_an_entity_column_cannot_be_the_period_anchor(tmp_path: Path) -> None:
    """Contract 5: the main date belongs to the rows of a dataset, not to a pool."""
    source = write_columns_package(tmp_path, PERIOD_ENTITY_ANCHOR_PACKAGE)
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("2")
def test_a_malformed_native_bound_is_a_period_error(tmp_path: Path) -> None:
    """Contract 3: an error in a package's own period declaration is PACKAGE_PERIOD."""
    source = write_columns_package(tmp_path, PERIOD_DECLARATION_PACKAGE.format(
        native_end="yesterday"))
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


# --- Lot 3: anomalies stay anomalies ---------------------------------------------------


@contract("3")
def test_a_delivery_before_order_break_still_violates_its_rule(tmp_path: Path) -> None:
    """Contract 8: the class must violate its rule on a period away from the native one.

    The violation is read in the altered file: the clean one is the file the profile was
    applied to, so no anomaly of any period could ever show there.
    """
    out = _generate("ecommerce", tmp_path, "--rows", "5000", "--year", "2019",
                    "--anomaly-profile", "rule_breaks")
    rows = _rows(produced(out, "ecommerce-orders.rule_breaks.csv"))
    for row in rows:
        assert date.fromisoformat(row["order_date"]).year == 2019
    broken = [row for row in rows
              if row["delivery_date"] and row["order_date"]
              and date.fromisoformat(row["delivery_date"])
              < date.fromisoformat(row["order_date"])]
    assert broken, "delivery_before_order produced no violation on a 2019 period"


@contract("3")
@pytest.mark.parametrize(("start", "end"), ANOMALY_PERIODS)
def test_the_ecommerce_rule_breaks_still_violate_their_rules(
    start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 8: both delivery classes of ``ecommerce`` break their rule on any period."""
    out = _generate("ecommerce", tmp_path, "--rows", "5000",
                    "--start-date", start, "--end-date", end,
                    "--anomaly-profile", "rule_breaks")
    rows = _rows(produced(out, "ecommerce-orders.rule_breaks.csv"))
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    # The period first: on the native window both classes would hold whatever the dates
    # of the profile are, which is exactly the defect this lot is about.
    for row in rows:
        assert lower <= date.fromisoformat(row["order_date"]) <= upper
    assert _classes(produced(out, "ecommerce-orders.rule_breaks.changes.csv"))         == RULE_BREAK_CLASSES["ecommerce"]
    before_order = [row for row in rows
                    if row["delivery_date"]
                    and date.fromisoformat(row["delivery_date"])
                    < date.fromisoformat(row["order_date"])]
    assert before_order, "delivery_before_order produced no violation"
    cancelled = [row for row in rows
                 if row["order_status"] == "Cancelled" and row["delivery_date"]]
    assert cancelled, "delivered_when_cancelled produced no violation"
    for row in cancelled:
        # A plausible delivery, so the row is a defect by its rule and not by a date that
        # sits outside the period for everyone to see.
        delay = (date.fromisoformat(row["delivery_date"])
                 - date.fromisoformat(row["order_date"])).days
        assert 0 <= delay <= 30


@contract("3")
@pytest.mark.parametrize(("start", "end"), ANOMALY_PERIODS)
def test_the_crm_rule_breaks_still_violate_their_rules(
    start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 8: the two date classes of ``crm`` break their rule on any period."""
    out = _generate("crm", tmp_path, "--rows", "5000",
                    "--start-date", start, "--end-date", end,
                    "--anomaly-profile", "rule_breaks")
    rows = _rows(produced(out, "crm-contacts.rule_breaks.csv"))
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    # The period first: the reference date follows it by rule 5, and a closing date in the
    # future is only in the future with respect to that date.
    for row in rows:
        assert lower <= date.fromisoformat(row["created_at"]) <= upper
    assert _classes(produced(out, "crm-contacts.rule_breaks.changes.csv")) == RULE_BREAK_CLASSES["crm"]
    future = [row for row in rows
              if row["opportunity_stage"] == "Closed Won" and row["opportunity_close_date"]
              and date.fromisoformat(row["opportunity_close_date"]) > upper]
    assert future, "closed_in_future produced no violation"
    early = [row for row in rows
             if row["last_activity_at"]
             and date.fromisoformat(row["last_activity_at"])
             < date.fromisoformat(row["created_at"])]
    assert early, "activity_before_creation produced no violation"


@contract("3")
def test_a_relative_anomaly_date_follows_the_reference_date_alone(tmp_path: Path) -> None:
    """Contract 8.1: ``as_of`` follows the run even when no period is asked for.

    No assertion on the period here, since there is none: the closing dates being past
    2030 is itself the proof that the reference date carried them, as the literal
    ``2027-03-15`` the class used to write would sit years in the past of this run.
    """
    out = _generate("crm", tmp_path, "--rows", "5000", "--as-of-date", "2030-01-01",
                    "--anomaly-profile", "rule_breaks")
    rows = _rows(produced(out, "crm-contacts.rule_breaks.csv"))
    future = [row for row in rows
              if row["opportunity_stage"] == "Closed Won" and row["opportunity_close_date"]
              and date.fromisoformat(row["opportunity_close_date"]) > date(2030, 1, 1)]
    assert future, "closed_in_future stopped violating its rule under --as-of-date alone"


@contract("3")
def test_a_relative_when_condition_still_selects_rows_on_a_shifted_period(
    tmp_path: Path,
) -> None:
    """Contract 8: a date in a condition is relative too, or the operation selects nothing.

    The five ``when: {date_creation: ">=2024-01-01"}`` of Insurance are of this shape: on a
    period before the literal they carry, they retain no row at all, so the operation
    applies nowhere, without an error and without a count.
    """
    source = write_columns_package(tmp_path, PERIOD_ANOMALY_PACKAGE)
    out = tmp_path / "out"
    generate_datasets(build_generate_plan(
        source, output_dir=out, anomaly_profile="recent_only",
        start_date="2015-02-01", end_date="2015-12-31"))
    rows = _rows(produced(out, "events.recent_only.csv"))
    assert rows
    # The period first: the condition is written relative to the reference date, which rule
    # 5 puts at the end of the period, so the window it selects moved with it.
    for row in rows:
        assert date(2015, 2, 1) <= date.fromisoformat(row["event_date"]) <= date(2015, 12, 31)
    recent = date(2015, 12, 31) - timedelta(days=90)
    broken = [row for row in rows
              if date.fromisoformat(row["closed_at"])
              < date.fromisoformat(row["event_date"])]
    assert broken, "the relative condition retained no row on a period before 2024"
    assert all(date.fromisoformat(row["event_date"]) >= recent for row in broken), (
        "the condition must still select the last 90 days only, not every row")
    assert any(date.fromisoformat(row["event_date"]) < recent for row in rows), (
        "the period must still hold rows the condition leaves alone")


@contract("3")
def test_a_period_base_writes_the_bound_of_the_requested_period(tmp_path: Path) -> None:
    """Contract 8.1: ``period.start`` and ``period.end`` are the bounds of the run."""
    source = write_columns_package(
        tmp_path, PERIOD_ANOMALY_PACKAGE.replace("'@event_date-30d'", "'@period.start-1d'"))
    out = tmp_path / "out"
    generate_datasets(build_generate_plan(
        source, output_dir=out, anomaly_profile="recent_only",
        start_date="2015-02-01", end_date="2015-12-31"))
    rows = _rows(produced(out, "events.recent_only.csv"))
    # The period first: the bound written is the one of this run, not the native 2019.
    for row in rows:
        assert date(2015, 2, 1) <= date.fromisoformat(row["event_date"]) <= date(2015, 12, 31)
    written = {row["closed_at"] for row in rows
               if date.fromisoformat(row["closed_at"])
               < date.fromisoformat(row["event_date"])}
    assert written == {"2015-01-31"}, "the day before the start of the requested period"


@contract("3")
def test_a_period_base_needs_a_package_that_declares_its_period(tmp_path: Path) -> None:
    """Contract 8.1: without a period block there is no window to fall back on."""
    dropped = {"period:", "  dataset: events", "  anchor: event_date",
               "  native: {start: '2019-01-01', end: '2024-12-31'}",
               "        period_role: anchor"}
    text = "\n".join(line for line in PERIOD_ANOMALY_PACKAGE.splitlines()
                     if line not in dropped)
    source = write_columns_package(
        tmp_path, text.replace("'@event_date-30d'", "'@period.end-30d'"))
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("3")
@pytest.mark.parametrize("value", ["@event_date-30", "@period.middle", "@event_date+30days"])
def test_a_malformed_relative_date_in_an_anomaly_is_a_period_error(
    value: str, tmp_path: Path,
) -> None:
    """Contract 3: an error in a package's own period declaration is PACKAGE_PERIOD."""
    source = write_columns_package(
        tmp_path, PERIOD_ANOMALY_PACKAGE.replace("'@event_date-30d'", f"'{value}'"))
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD"):
        build_generate_plan(source, validate_only=True)


@contract("3")
def test_a_relative_date_base_must_be_a_column_of_the_target(tmp_path: Path) -> None:
    """Contract 8: a base that names no column of the dataset is refused, not read as empty."""
    source = write_columns_package(
        tmp_path, PERIOD_ANOMALY_PACKAGE.replace("'@event_date-30d'", "'@opened_at-30d'"))
    with pytest.raises(ConfigurationError, match="unknown column"):
        build_generate_plan(source, validate_only=True)


# --- Lot 4: Insurance, cohort semantics ------------------------------------------------


@contract("4")
def test_insurance_generates_only_contracts_underwritten_in_the_period(
    tmp_path: Path,
) -> None:
    """Contract 6.1: the cohort reading of the period, on date_debut."""
    out = _generate("insurance", tmp_path, "--rows", "2000", "--year", "2022")
    rows = _rows(produced(out, INSURANCE_ALL_BRANCHES))
    assert len(rows) == 2000
    for row in rows:
        assert _insurance_date(row, "start_date").year == 2022


@contract("4")
def test_insurance_birth_dates_stay_outside_the_period(tmp_path: Path) -> None:
    """Contract 6.1: a birth date is a fixed date, never pulled into the period.

    Every customer still signs as an adult, which is what bounds a birth on a period: the
    window of the births ends 18 years before the last day a contract can start.
    """
    out = _generate("insurance", tmp_path, "--rows", "2000", "--year", "2022")
    rows = _rows(produced(out, INSURANCE_ALL_BRANCHES))
    starts = [_insurance_date(row, "start_date") for row in rows]
    assert {start.year for start in starts} == {2022}
    births = [_insurance_date(row, "birth_date") for row in rows]
    assert all(birth.year < 2022 for birth in births)
    assert all(_adult_on(birth, start) for birth, start in zip(births, starts, strict=True))


@contract("4")
@pytest.mark.parametrize(("start", "end"), INSURANCE_PERIODS)
@pytest.mark.parametrize("engine", sorted(INSURANCE_ENGINES))
def test_every_insurance_engine_keeps_its_contracts_inside_the_period(
    engine: str, start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 4 and 6.1: the period guarantee, on each engine and far from the native window.

    The count is checked too: a cohort that cannot be filled is an error (rule 6), never a
    shorter file.
    """
    out = _generate("insurance", tmp_path, "--rows", "300", "--start-date", start,
                    "--end-date", end, *INSURANCE_ENGINES[engine])
    starts = _insurance_starts(out, engine)
    assert len(starts) == 300
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    assert all(lower <= day <= upper for day in starts)
    # A cohort spread over the period, not piled on one edge of it.
    assert min(starts) < lower + (upper - lower) / 4 and max(starts) > upper - (upper - lower) / 4


@contract("4")
def test_insurance_renewals_start_inside_the_period(tmp_path: Path) -> None:
    """Contract 6.1: renewals stay chained, and the chain stays in the cohort."""
    out = _generate("insurance", tmp_path, "--rows", "2000", "--year", "2022", "--relational")
    contracts = {row["contract_id"]: row for row in _rows(produced(out, "contracts.csv"))}
    renewals = [row for row in contracts.values() if row["previous_contract_id"]]
    assert renewals, "the population model chained no renewal over a year"
    for row in renewals:
        start = date.fromisoformat(row["start_date"])
        assert start.year == 2022
        previous = contracts[row["previous_contract_id"]]
        assert start == date.fromisoformat(previous["end_date"])
        assert date.fromisoformat(previous["start_date"]).year == 2022


@contract("4")
def test_the_insurance_relational_tables_follow_the_cohort(tmp_path: Path) -> None:
    """Contract 6.1: the four tables and their truth describe the cohort, not the native one.

    Claims, payments and customers hang from the contracts that were written, so the
    population model never leaves a reference to a contract outside the period.
    """
    out = _generate("insurance", tmp_path, "--rows", "500", "--year", "2022", "--relational")
    contracts = {row["contract_id"]: row for row in _rows(produced(out, "contracts.csv"))}
    assert {date.fromisoformat(row["start_date"]).year for row in contracts.values()} == {2022}
    customers = {row["customer_id"]: row for row in _rows(produced(out, "customers.csv"))}
    assert {row["customer_id"] for row in contracts.values()} == set(customers)
    claims = _rows(produced(out, "claims.csv"))
    assert claims
    for claim in claims:
        contract = contracts[claim["contract_id"]]
        assert date.fromisoformat(claim["loss_date"]) >= date.fromisoformat(contract["start_date"])
    claim_ids = {claim["claim_id"] for claim in claims}
    assert all(payment["claim_id"] in claim_ids for payment in _rows(produced(out, "payments.csv")))
    truth = _rows(produced(out, "customers.truth.csv"))
    assert truth
    assert all(2 <= int(line["row_number"]) <= len(customers) + 1 for line in truth)


@contract("4")
def test_an_insurance_reference_date_inside_the_period_truncates_the_cohort(
    tmp_path: Path,
) -> None:
    """Contract 3 rule 5 and 6.1: a contract signed after the day of observation cannot exist.

    An explicit reference date mid-period is a legitimate question, so the cohort stops on
    that day instead of the run being refused.
    """
    out = _generate("insurance", tmp_path, "--rows", "500", "--year", "2022",
                    "--as-of-date", "2022-06-30")
    starts = _insurance_starts(out, "provider")
    assert all(date(2022, 1, 1) <= day <= date(2022, 6, 30) for day in starts)


@contract("4")
@pytest.mark.parametrize("engine", ["provider", "relational"])
def test_a_single_day_period_writes_insurance_contracts_on_that_day(
    engine: str, tmp_path: Path,
) -> None:
    """Contract 3 rule 4: one day is a period, so the reference date of rule 5 is a valid start."""
    out = _generate("insurance", tmp_path, "--rows", "200", "--start-date", "2023-05-01",
                    "--end-date", "2023-05-01", *INSURANCE_ENGINES[engine])
    assert set(_insurance_starts(out, engine)) == {date(2023, 5, 1)}


@contract("4")
@pytest.mark.parametrize(("options", "message"), [
    (["--year", "2022", "--as-of-date", "2021-06-01"], "cannot precede start_date 2022-01-01"),
    (["--year", "1950"], "must reach 1958-01-01"),
])
def test_an_insurance_period_no_customer_could_sign_in_is_refused(
    options: list[str], message: str, tmp_path: Path,
) -> None:
    """Contract 3 rule 8: a period the cohort cannot fill fails with a code and its reason."""
    result = CliRunner().invoke(app, [
        "generate", "--example", "insurance", "--rows", "10",
        "-d", str(tmp_path / "out"), *options])
    assert result.exit_code != 0
    assert "GENERATION_PERIOD" in result.output
    assert message in result.output


@contract("4")
def test_the_insurance_native_window_must_be_the_engine_window(tmp_path: Path) -> None:
    """Contract 5: period.native repeats the window the engine starts its contracts in."""
    source = tmp_path / "insurance"
    shutil.copytree(Path(str(files("tabalyst") / "generate_examples" / "insurance")), source)
    manifest = source / "dataset.yaml"
    text = manifest.read_text(encoding="utf-8")
    assert "    end: '2026-09-15'\n" in text
    manifest.write_text(text.replace("    end: '2026-09-15'\n", "    end: '2026-06-30'\n"),
                        encoding="utf-8")
    with pytest.raises(ConfigurationError, match="PACKAGE_PERIOD.*2016-09-18 to 2026-09-15"):
        build_generate_plan(source, validate_only=True)


@contract("4")
@pytest.mark.parametrize(("start", "end"), INSURANCE_PERIODS)
def test_the_insurance_rule_breaks_still_violate_their_rules(
    start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 8: the two date classes of the Insurance rule_breaks break their rule anywhere.

    The cases are read through the journal, so a class that applied nowhere fails here
    rather than passing on rows the profile never touched.
    """
    out = _generate("insurance", tmp_path, "--rows", "3000", "--start-date", start,
                    "--end-date", end, "--anomaly-profile", "rule_breaks")
    rows = _rows(produced(out, "insurance-combined.rule_breaks.csv"))
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    # The period first: on the native window both literals were violations anyway.
    assert all(lower <= _insurance_date(row, "start_date") <= upper for row in rows)
    changes = _rows(produced(out, "insurance-combined.rule_breaks.changes.csv"))
    cases = {cls: [rows[int(change["row_number"]) - 2] for change in changes
                   if change["class"] == cls]
             for cls in ("end_before_start", "customer_under_18")}
    assert all(cases.values()), cases.keys()
    for row in cases["end_before_start"]:
        assert _insurance_date(row, "end_date") < _insurance_date(row, "start_date")
    for row in cases["customer_under_18"]:
        # The rule compares the birth with the reference date, the end of the period here.
        assert not _adult_on(_insurance_date(row, "birth_date"), upper)


# --- Lot 4b: the dated regimes of Insurance --------------------------------------------

# Contract 6.1: the native window of date_debut, which the regimes are written in.
INSURANCE_NATIVE = ("2016-09-18", "2026-09-15")
# The min_rows of the scenario and ML profiles of Insurance.
INSURANCE_SCENARIO_ROWS = 10000
INSURANCE_PACKAGE = Path(str(files("tabalyst") / "generate_examples" / "insurance"))


def _insurance_regimes(rows: list[dict[str, str]]) -> dict[str, tuple[date, date]]:
    """The first and last creation day of each schema version of the combined file."""
    days: dict[str, list[date]] = {}
    for row in rows:
        days.setdefault(row["source_version"], []).append(_insurance_date(row, "creation_date"))
    return {version: (min(found), max(found)) for version, found in days.items()}


def _assert_insurance_period(rows: list[dict[str, str]], start: str, end: str) -> None:
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    assert rows
    assert all(lower <= _insurance_date(row, "start_date") <= upper for row in rows)


def _insurance_date_fr(row: dict[str, str], column: str) -> date:
    """Read a date of the French combined file in the convention of its row's branch."""
    return datetime.strptime(row[column], BRANCHES[row["filiale"]][2]).date()


def _insurance_fr(out: Path, start: str, end: str) -> list[dict[str, str]]:
    """The rows of a French combined file, once their contracts are checked to be in the period.

    The rules of the package name the French columns, so only a French file is checked
    against them and only there do the truth and the temporal partitions read the dates.
    """
    rows = _rows(produced(out, INSURANCE_ALL_BRANCHES))
    lower, upper = date.fromisoformat(start), date.fromisoformat(end)
    assert rows
    assert all(lower <= _insurance_date_fr(row, "date_debut") <= upper for row in rows)
    return rows


@contract("4")
@pytest.mark.parametrize("profile", ["complete", "flattened-complete"])
@pytest.mark.parametrize(("start", "end"), [INSURANCE_PERIODS[0], INSURANCE_PERIODS[2]])
def test_every_insurance_regime_is_present_on_a_period(
    profile: str, start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 6.1: the regimes are projected onto the period, so a short one keeps them all.

    Moved by the shift of the reference date instead, a one-year period would only hold the
    latest schema version, the Ontario core system and no product launch.
    """
    out = _generate("insurance", tmp_path, "--rows", "2000", "--start-date", start,
                    "--end-date", end, "--output-profile", profile)
    rows = _rows(produced(out, INSURANCE_ALL_BRANCHES))
    # The period first: on the native window every regime is present anyway.
    _assert_insurance_period(rows, start, end)
    spans = _insurance_regimes(rows)
    assert set(spans) == {"v1.0", "v2.0", "v2.1"}
    assert spans["v1.0"][1] < spans["v2.0"][0] <= spans["v2.0"][1] < spans["v2.1"][0]
    assert {row["source_system"] for row in rows if row["branch"] == "ontario"} == {
        "SYS_ON_LEGACY", "SYS_ON_CORE"}
    if profile == "flattened-complete":
        # The population engine launches VOY_MULTI with schema v2.0 (scenario E18).
        launches = [_insurance_date(row, "creation_date") for row in rows
                    if row["product_code"] == "VOY_MULTI"]
        assert launches
        assert min(launches) >= spans["v2.0"][0]


@contract("4")
@pytest.mark.parametrize(("start", "end"), [INSURANCE_PERIODS[0], INSURANCE_PERIODS[2]])
def test_the_insurance_schema_drift_breaks_its_rules_on_a_period(
    start: str, end: str, tmp_path: Path,
) -> None:
    """Contract 6.1: rules.json and the generator place the regimes on the same days.

    Each scenario of schema_drift takes rows of one regime, and the truth checks the clean
    file against the rules, so a rule left on its native day would either fail the run
    (a clean row breaking it) or find no row to break.
    """
    out = _generate("insurance", tmp_path, "--rows", str(INSURANCE_SCENARIO_ROWS),
                    "--start-date", start, "--end-date", end, "--output-profile", "complete",
                    "--anomaly-profile", "schema_drift", "--locales", "fr")
    rows = _insurance_fr(out, start, end)
    rules = json.loads((produced(out, "insurance-combined.schema_drift.rules.json")).read_text(
        encoding="utf-8"))
    periods = rules["conventions"]["periods"]
    schema_v2 = date.fromisoformat(periods["schema_v2"]["start"])
    assert date.fromisoformat(start) < schema_v2 <= date.fromisoformat(end)
    assert date.fromisoformat(periods["legacy_tariff"]["end"]) == schema_v2 - timedelta(days=1)
    for row in rows:
        created = _insurance_date_fr(row, "date_creation")
        assert (row["version_source"] == "v1.0") == (created < schema_v2)
    by_id = {rule["id"]: rule for rule in rules["rules"]}
    assert by_id["M26"]["valid_from"] == periods["schema_v2"]["start"]
    assert by_id["M29"]["valid_until"] == periods["legacy_tariff"]["end"]
    broken = {line["rule_id"] for line in _rows(produced(out, "insurance-combined.schema_drift.truth.csv"))
              if line["kind"] == "rule_violation"}
    assert {"M26", "M27", "M28", "M29", "M30"} <= broken


@contract("4")
def test_the_insurance_ml_partitions_and_drift_follow_the_period(tmp_path: Path) -> None:
    """Contracts 6.1 and 8: the temporal partitions and the post-v2 drift move with the regimes.

    ML13 is written ``>=@regime.schema_v2`` and compares each creation date in the
    convention of its branch, so it takes rows of every branch, all from schema v2.0 on.
    """
    start, end = INSURANCE_PERIODS[0]
    out = _generate("insurance", tmp_path, "--rows", str(INSURANCE_SCENARIO_ROWS),
                    "--year", start[:4], "--output-profile", "complete",
                    "--anomaly-profile", "ml_leakage_test", "--locales", "fr")
    rows = _insurance_fr(out, start, end)
    calendar = RegimeCalendar.for_run(INSURANCE_NATIVE, (start, end), date.fromisoformat(end))
    validation, test = calendar.day(SCHEMA_V2), calendar.day(MODERN_TARIFF)
    metrics = json.loads((produced(out, "insurance-combined.ml_leakage_test.metrics.json")).read_text(
        encoding="utf-8"))
    splits = metrics["splits"]
    assert set(splits["temporal_mode_counts"]) == {"train", "validation", "test"}
    assert splits["temporal_cutoffs"]["val_start"] == validation.isoformat()
    assert splits["temporal_cutoffs"]["test_start"] == test.isoformat()
    # Each principal row sits in the partition of its start date (ISO in that branch).
    for line in _rows(produced(out, "insurance-combined.ml_leakage_test.splits.csv")):
        row = rows[int(line["row_number"]) - 2]
        if row["filiale"] == "principal":
            day = _insurance_date_fr(row, "date_debut")
            expected = "train" if day < validation else "validation" if day < test else "test"
            assert line["split_temporal"] == expected
    truth = _rows(produced(out, "insurance-combined.ml_leakage_test.truth.csv"))
    drift = {int(line["row_number"]) for line in truth
             if line["kind"] == "injected" and line["scenario_id"] == "ML13_DRIFT"}
    assert drift
    touched = [rows[number - 2] for number in drift]
    assert all(_insurance_date_fr(row, "date_creation") >= validation for row in touched)
    assert {row["filiale"] for row in touched} == {"principal", "ontario", "quebec"}


@contract("4")
def test_the_regime_calendar_projects_the_native_window_onto_the_period() -> None:
    """Contract 6.1: the identity without a period, bounds onto bounds with one."""
    regime = date(2023, 12, 31)
    identity = RegimeCalendar.for_run(INSURANCE_NATIVE, None, date(2026, 9, 16))
    assert identity.day(SCHEMA_V2) == SCHEMA_V2
    assert identity.last_day(regime) == regime
    year = RegimeCalendar.for_run(INSURANCE_NATIVE, ("2019-01-01", "2019-12-31"),
                                  date(2019, 12, 31))
    assert year.day(date(2016, 9, 18)) == date(2019, 1, 1)
    assert year.day(date(2026, 9, 15)) == date(2019, 12, 31)
    # A regime that ends is the eve of the next one, even where two native days meet.
    assert year.last_day(regime) == year.day(SCHEMA_V2) - timedelta(days=1)
    # The reference date before the end of the period truncates the window (rule 5).
    truncated = RegimeCalendar.for_run(INSURANCE_NATIVE, ("2019-01-01", "2019-12-31"),
                                       date(2019, 6, 30))
    assert truncated.day(date(2026, 9, 15)) == date(2019, 6, 30)
    one_day = RegimeCalendar.for_run(INSURANCE_NATIVE, ("2019-05-01", "2019-05-01"),
                                     date(2019, 5, 1))
    assert one_day.day(SCHEMA_V2) == date(2019, 5, 1)


@contract("4")
def test_the_insurance_age_rule_follows_the_reference_date() -> None:
    """Contract 8: M05 is written @as_of-6574d, the day it always named for the defaults."""
    catalogue = parse_catalogue(yaml.safe_load(
        (INSURANCE_PACKAGE / "rules.yaml").read_text(encoding="utf-8")))

    def threshold(as_of: str) -> str:
        placed = place_catalogue(catalogue, RegimeCalendar(), as_of)
        m05 = next(rule for rule in placed.rules if rule.id == "M05")
        return cast(str, m05.model_dump(by_alias=True)["assert"]["then"]["right"]["value"])

    assert threshold("2026-09-16") == "2008-09-16"
    assert threshold("2035-01-01") == (date(2035, 1, 1) - timedelta(days=6574)).isoformat()
    # Without a period nothing else moves.
    placed = place_catalogue(catalogue, RegimeCalendar(), "2026-09-16")
    assert placed.conventions == catalogue.conventions
    assert [rule for rule in placed.rules if rule.id != "M05"] == [
        rule for rule in catalogue.rules if rule.id != "M05"]


@contract("4")
def test_a_relative_rule_constant_is_measured_from_the_reference_date() -> None:
    """Contract 8: the one relative form a rule constant takes is @as_of±<n>d."""
    document = yaml.safe_load((INSURANCE_PACKAGE / "rules.yaml").read_text(encoding="utf-8"))
    m05 = next(rule for rule in document["rules"] if rule["id"] == "M05")
    m05["assert"]["then"]["right"]["value"] = "@date_debut-6574d"
    with pytest.raises(ValueError, match="measured from the reference date"):
        parse_catalogue(document)


@contract("4")
def test_a_constant_starting_with_at_stays_text_outside_a_date_comparison() -> None:
    """Contract 8: only a comparison read as a date reads its constant as relative."""
    document = yaml.safe_load((INSURANCE_PACKAGE / "rules.yaml").read_text(encoding="utf-8"))
    m05 = next(rule for rule in document["rules"] if rule["id"] == "M05")
    m05["assert"]["then"] = {"op": "eq", "left": "statut_contrat",
                             "right": {"value": "@as_of"}, "as": "text"}
    m05["columns"] = ["statut_contrat", "type_contrat"]
    placed = place_catalogue(parse_catalogue(document), RegimeCalendar(), "2026-09-16")
    m05_placed = next(rule for rule in placed.model_dump(by_alias=True)["rules"]
                      if rule["id"] == "M05")
    assert m05_placed["assert"]["then"]["right"] == {"value": "@as_of"}
    context = RuleContext(placed.conventions, "2026-09-16")
    assert context.read(Constant(value="@none"), {}, "text") == "@none"
    assert context.read(Constant(value="@as_of-1d"), {}, "date") == date(2026, 9, 15)


@contract("4")
def test_a_regime_an_anomaly_names_must_be_declared(tmp_path: Path) -> None:
    """Contract 8: @regime.<name> is the start of a period of the rules conventions."""
    source = tmp_path / "insurance"
    shutil.copytree(INSURANCE_PACKAGE, source)
    manifest = source / "dataset.yaml"
    text = manifest.read_text(encoding="utf-8")
    assert ">=@regime.schema_v2" in text
    manifest.write_text(text.replace(">=@regime.schema_v2", ">=@regime.schema_v3", 1),
                        encoding="utf-8")
    with pytest.raises(ConfigurationError,
                       match=r"PACKAGE_PERIOD.*@regime\.schema_v3 names no regime"):
        build_generate_plan(source, validate_only=True)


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


# Contract 6.2: what every refusal says, whatever surface the period came from. The reason
# is the catalog, and the option that remains is named, so the error does not read as a bug.
COMPUTER_REFUSAL = ("does not support a generation period", "model_year", "--as-of-date")


def _computer_package(tmp_path: Path, edit: Callable[[dict[str, object]], None]) -> Path:
    """A copy of the shipped Computer package whose manifest ``edit`` has changed."""
    root = tmp_path / "computer"
    shutil.copytree(Path(str(files("tabalyst") / "generate_examples" / "computer")), root)
    manifest_path = root / "dataset.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    edit(manifest)
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return root


def _assert_computer_refusal(message: str, code: str, *named: str) -> None:
    assert f"{code}:" in message
    for part in (*COMPUTER_REFUSAL, *named):
        assert part in message, (part, message)


@contract("5")
def test_computer_refuses_a_period_from_the_python_api(tmp_path: Path) -> None:
    """Contract 6.2: the API is the command line's surface, so it is refused the same way."""
    with pytest.raises(ConfigurationError) as caught:
        build_generate_plan(example="computer", rows=10, year=2024,
                            output_dir=tmp_path / "out")
    _assert_computer_refusal(str(caught.value), "GENERATION_PERIOD")
    assert not (tmp_path / "out").exists()


@contract("5")
@pytest.mark.parametrize(("request_body", "named"), [
    ({"year": 2024}, "year in request.json"),
    ({"start_date": "2024-01-01", "end_date": "2024-12-31"},
     "start_date, end_date in request.json"),
    # Refused by name even when incomplete: a request file cannot carry a period at all.
    ({"end_date": "2024-12-31"}, "end_date in request.json"),
])
def test_computer_refuses_a_period_from_a_request_file(
    request_body: dict[str, object], named: str, tmp_path: Path,
) -> None:
    """Contract 6.2: the request file is refused by name, not as an unknown field."""
    request = tmp_path / "request.json"
    request.write_text(json.dumps(request_body), encoding="utf-8")
    result = CliRunner().invoke(app, [
        "generate", "--example", "computer", "--rows", "10",
        "-d", str(tmp_path / "out"), "--request", str(request)])
    assert result.exit_code != 0
    _assert_computer_refusal(" ".join(result.output.split()), "GENERATION_PERIOD", named)


@contract("5")
@pytest.mark.parametrize(("defaults", "named"), [
    ({"year": 2024}, "year in its defaults"),
    ({"start_date": "2024-01-01", "end_date": "2024-12-31"},
     "start_date, end_date in its defaults"),
])
def test_computer_refuses_a_period_from_its_defaults(
    defaults: dict[str, object], named: str, tmp_path: Path,
) -> None:
    """Contract 6.2: a package declaration is refused when the package is validated."""
    root = _computer_package(tmp_path, lambda manifest: cast(
        dict[str, object], manifest["defaults"]).update(defaults))
    with pytest.raises(ConfigurationError) as caught:
        validate_generate_package(root)
    _assert_computer_refusal(str(caught.value), "PACKAGE_PERIOD", named)
    result = CliRunner().invoke(app, ["generate", str(root), "--validate-only"])
    assert result.exit_code != 0
    _assert_computer_refusal(" ".join(result.output.split()), "PACKAGE_PERIOD", named)


@contract("5")
def test_computer_refuses_a_period_block(tmp_path: Path) -> None:
    """Contract 6.2: a period block would name an anchor no Computer column can be."""
    root = _computer_package(tmp_path, lambda manifest: manifest.update({"period": {
        "dataset": "computers", "anchor": "release_date",
        "native": {"start": "2020-01-01", "end": "2026-09-30"}}}))
    with pytest.raises(ConfigurationError) as caught:
        validate_generate_package(root)
    _assert_computer_refusal(str(caught.value), "PACKAGE_PERIOD", "its period block")


@contract("5")
def test_computer_refuses_a_period_role(tmp_path: Path) -> None:
    """Contract 6.2: a period role in a Computer schema would be read by nobody."""
    root = _computer_package(tmp_path, lambda manifest: None)
    schema_path = root / "schemas" / "computers.yaml"
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    schema["columns"][0]["period_role"] = "anchor"
    schema_path.write_text(yaml.safe_dump(schema, sort_keys=False), encoding="utf-8")
    with pytest.raises(ConfigurationError) as caught:
        validate_generate_package(root)
    _assert_computer_refusal(str(caught.value), "PACKAGE_PERIOD",
                             f"period_role on {schema['columns'][0]['name']}")


def _with_operation(operation: dict[str, object]) -> Callable[[dict[str, object]], None]:
    def edit(manifest: dict[str, object]) -> None:
        profiles = cast(dict[str, dict[str, object]], manifest["anomaly_profiles"])
        profiles["period_probe"] = {"targets": ["computers"], "operations": [operation]}
    return edit


@contract("5")
@pytest.mark.parametrize(("operation", "named"), [
    ({"kind": "replace", "column": "release_date", "value": "@period.start-1d",
      "rate": 0.01}, "does not support a generation period (@period.start-1d)"),
    ({"kind": "replace", "column": "stock_status", "value": "sold_out", "rate": 0.01,
      "when": {"release_date": "<@period.end"}},
     "does not support a generation period (@period.end)"),
    ({"kind": "replace", "column": "stock_status", "value": "sold_out", "rate": 0.01,
      "when": {"release_date": ">=@regime.schema_v2"}},
     "measured from a dated regime, and the computer package declares none"),
    ({"kind": "replace", "column": "release_date", "value": "@launch_day+1d",
      "rate": 0.01}, "launch_day, which is not a computers column"),
    ({"kind": "replace", "column": "release_date", "value": "@as_of+1w",
      "rate": 0.01}, "is not a relative date"),
    ({"kind": "format", "column": "release_date", "value": "@as_of", "rate": 0.01},
     "value of a replace operation, not of format"),
])
def test_computer_relative_dates_are_checked_when_the_package_is(
    operation: dict[str, object], named: str, tmp_path: Path,
) -> None:
    """Contracts 6.2 and 8: a Computer relative date fails validation, not generation."""
    root = _computer_package(tmp_path, _with_operation(operation))
    with pytest.raises(ConfigurationError) as caught:
        validate_generate_package(root)
    assert "PACKAGE_PERIOD:" in str(caught.value)
    assert named in str(caught.value)


@contract("5")
def test_computer_still_takes_a_relative_date_from_its_reference_date(tmp_path: Path) -> None:
    """Contract 8: as_of and a column of the row remain bases for Computer."""
    root = _computer_package(tmp_path, _with_operation(
        {"kind": "replace", "column": "release_date", "value": "@as_of+30d", "rate": 0.2,
         "when": {"release_date": "<=@as_of"}}))
    validate_generate_package(root)
    out = tmp_path / "out"
    generate_datasets(build_generate_plan(
        root, rows=40, as_of_date="2025-01-15", anomaly_profile="period_probe",
        output_dir=out, locales="en"))
    changes = _rows(produced(out, "computers-en.period_probe.changes.csv"))
    assert changes
    # The reference date of the run, not the packaged one: 2025-01-15 plus 30 days.
    assert {change["after"] for change in changes} == {"2025-02-14"}
    assert all(change["before"] <= "2025-01-15" for change in changes)


@contract("5")
def test_computer_keeps_its_reference_date_and_carries_no_period(tmp_path: Path) -> None:
    """Contract 6.2: --as-of-date stays the one temporal option of Computer."""
    plan = build_generate_plan(example="computer", rows=10, as_of_date="2025-01-15",
                               output_dir=tmp_path / "out")
    assert isinstance(plan, ComputerPlan)
    assert plan.as_of_date == "2025-01-15"
    assert not hasattr(plan, "period")


@contract("5")
def test_computer_release_after_as_of_follows_the_reference_date(tmp_path: Path) -> None:
    """Contracts 6.2 and 8.3: --as-of-date is the one date Computer moves, so the defect
    written against it moves with it instead of staying at a literal 2027-06-15."""
    as_of = "2028-01-15"
    out = _generate("computer", tmp_path, "--rows", "2000", "--as-of-date", as_of,
                    "--anomaly-profile", "rule_breaks", "--locales", "en")
    breaks = [change for change in _rows(produced(out, "computers-en.rule_breaks.changes.csv"))
              if change["class"] == "release_after_as_of"]
    assert breaks
    # 258 days after the reference date of the run, so still after it.
    assert {change["after"] for change in breaks} == {"2028-09-29"}
    assert all(change["after"] > as_of for change in breaks)


def test_the_period_type_of_a_plan_is_public() -> None:
    """A caller of the public API can name the type of ``plan.period``."""
    import tabalyst

    assert "GenerationPeriod" in tabalyst.__all__
    plan = tabalyst.build_generate_plan(
        example="ecommerce", year=2024, validate_only=True
    )
    assert isinstance(plan.period, tabalyst.GenerationPeriod)
    assert (plan.period.start_date, plan.period.end_date) == ("2024-01-01", "2024-12-31")
