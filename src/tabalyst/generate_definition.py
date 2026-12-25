# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Validate the shared column execution model and provide strict package YAML parsing."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, NoReturn, TypeGuard

import yaml

from tabalyst.errors import ConfigurationError
from tabalyst.generate_anomalies import (
    CONTEXTUAL_VALUES,
    FORMAT_VALUES,
    OPERATION_KEYS,
    OPERATION_KINDS,
    ROW_KINDS,
    SCENARIO_KINDS,
    PeriodContext,
    condition_relative_date,
    is_relative_date,
    operation_option_error,
    relative_date_base,
    relative_date_error,
    relative_date_from_reference,
    relative_date_needs_period,
    relative_date_regime,
    resolve_relative_date,
)
from tabalyst.generate_rules import RuleCatalogue
from tabalyst.generate_scenarios import (
    foreign_scenario_key,
    is_scenario_profile,
    profile_scenario_error,
)

MAX_DATASETS = 64
MAX_COLUMNS = 256
MAX_ROWS = 10_000_000
MAX_PROFILES = 32
SAFE_ID = re.compile(r"[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*\Z")
COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
KINDS = {
    "constant", "sequence", "choice", "integer", "decimal", "boolean",
    "date", "datetime", "text", "reference", "relative_date", "conditional", "common",
    "insurance",
}
TYPES = {"string", "integer", "decimal", "boolean", "date", "datetime"}
MAX_NUMBER = 1_000_000_000_000
# English month names, January first: the keys of `decimal.by_month.factors`.
MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")
MAX_MONTH_FACTOR = 10
DISTRIBUTIONS = {"uniform", "lognormal"}
INTEGER_DISTRIBUTIONS = {"uniform", "normal"}
MAX_SIGMA = 5
MAX_GROWTH = 10
MAX_CASES = 256
MAX_CONDITIONS = 64
# A day of the week holds 1/7 of uniform dates: `weekend` can only keep fewer.
MAX_WEEKEND_SHARE = 1 / 7
ALLOCATIONS = {"random", "proportional"}
# The temporal role of a date column, declared by its package (period contract 5): the
# main date, a date whose window follows it, or a date with no relative meaning. An
# absent role means `fixed`, which keeps every package written before the period valid.
PERIOD_ROLES = {"anchor", "follow", "fixed"}
# What a `by_case` entry may replace, by generator kind.
CASE_KEYS = {
    "choice": {"weights"}, "integer": {"min", "max", "mean", "sigma"}, "decimal": {"min", "max"},
    "date": {"min", "max"}, "datetime": {"min", "max"},
}
# The options that read another column: a `by_case` entry is checked without them.
ROW_OPTIONS = {"by_case", "by_condition", "by_month", "by_value", "after"}
GENERATOR_KEYS = {
    "constant": {"value"},
    "sequence": {"prefix", "width", "start"},
    "choice": {"weights", "by_case", "by_condition"},
    "integer": {"min", "max", "distribution", "mean", "sigma", "by_case", "by_condition"},
    "decimal": {"min", "max", "scale", "by_month", "by_value", "distribution", "median", "sigma",
                "round_to", "by_case", "by_condition"},
    "boolean": {"true_share"},
    "date": {"min", "max", "format", "by_case", "by_condition", "after", "growth", "weekdays",
             "weekend"},
    "datetime": {"min", "max", "format", "by_case", "by_condition", "after", "growth", "weekdays",
                 "weekend"},
    "text": {"length"},
    "reference": {"entity", "field"},
    "relative_date": {"from", "offset", "format"},
    "conditional": {"from", "cases", "default"},
    "common": {"provider", "field", "group", "profile", "province", "first", "last",
               "unit_probability", "direction_probability", "language", "allocation"},
    "insurance": {"field", "group"},
}


class LocatedDict(dict):
    line: int
    column: int


class LocatedList(list):
    line: int
    column: int


class StrictLoader(yaml.SafeLoader):
    """SafeLoader with duplicate-key and alias rejection and source positions."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            event = self.peek_event()
            raise ConfigurationError(
                f"YAML aliases are unsupported at line {event.start_mark.line + 1}"
            )
        return super().compose_node(parent, index)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> LocatedDict:
        result = LocatedDict()
        result.line = node.start_mark.line + 1
        result.column = node.start_mark.column + 1
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ConfigurationError(
                    f"Mapping key must be text at line {key_node.start_mark.line + 1}"
                )
            if key in result:
                raise ConfigurationError(
                    f"Duplicate key {key!r} at line {key_node.start_mark.line + 1}"
                )
            result[key] = self.construct_object(value_node, deep=deep)
        return result

    def construct_sequence(self, node: yaml.SequenceNode, deep: bool = False) -> LocatedList:
        result = LocatedList()
        result.line = node.start_mark.line + 1
        result.column = node.start_mark.column + 1
        result.extend(self.construct_object(child, deep=deep) for child in node.value)
        return result


# YAML timestamps become strings; the definition validates ISO dates itself.
StrictLoader.yaml_implicit_resolvers = {
    key: [(tag, pattern) for tag, pattern in values if tag != "tag:yaml.org,2002:timestamp"]
    for key, values in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
StrictLoader.add_constructor("tag:yaml.org,2002:map", StrictLoader.construct_mapping)
StrictLoader.add_constructor("tag:yaml.org,2002:seq", StrictLoader.construct_sequence)


@dataclass(frozen=True)
class GenerateDefinition:
    source: Path
    id: str
    defaults: dict[str, Any]
    csv: dict[str, Any]
    schemas: dict[str, Any]
    entities: tuple[dict[str, Any], ...]
    cohorts: tuple[dict[str, Any], ...]
    datasets: tuple[dict[str, Any], ...]
    anomaly_profiles: tuple[dict[str, Any], ...]
    # The rules catalogue of the package, read by the scenario profiles (insurance-v2.md 5.3).
    rules: RuleCatalogue | None = None
    # The period block the package declares: its anchor dataset and column, and the native
    # window of that column (period contract 5). None when the package declares no period.
    period: dict[str, Any] | None = None


def _fail(source: Path, value: Any, message: str) -> NoReturn:
    line = getattr(value, "line", 1)
    column = getattr(value, "column", 1)
    raise ConfigurationError(f"{source}:{line}:{column}: {message}")


def _mapping(source: Path, value: Any, where: str, allowed: set[str]) -> dict:
    if not isinstance(value, dict):
        _fail(source, value, f"{where} must be a mapping")
    unknown = set(value) - allowed
    if unknown:
        _fail(source, value, f"{where} has unknown key {min(unknown)!r}")
    return value


def _list(source: Path, value: Any, where: str, maximum: int, nonempty: bool = False) -> list:
    if not isinstance(value, list) or len(value) > maximum or (nonempty and not value):
        _fail(source, value, f"{where} must contain {1 if nonempty else 0} to {maximum} items")
    return value


def _id(source: Path, value: Any, where: str) -> str:
    if not isinstance(value, str) or len(value) > 80 or not SAFE_ID.fullmatch(value):
        _fail(source, value, f"{where} must be a safe lower-case identifier")
    return value


def _positive(source: Path, value: Any, where: str, maximum: int = MAX_ROWS) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        _fail(source, value, f"{where} must be an integer from 1 to {maximum}")
    return value


def _bounded_number(value: object) -> TypeGuard[int | float]:
    return (isinstance(value, (int, float)) and type(value) in (int, float)
            and abs(value) <= MAX_NUMBER and math.isfinite(value))


def _date(source: Path, value: Any, where: str) -> str:
    if not isinstance(value, str):
        _fail(source, value, f"{where} must be an ISO date")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        _fail(source, value, f"{where} must be an ISO date")
    if parsed.isoformat() != value:
        _fail(source, value, f"{where} must be YYYY-MM-DD")
    return value


def _distribution(source: Path, generator: dict, lower: float, upper: float) -> None:
    """Check the draw of a decimal: `median` and `sigma` belong to `lognormal` only."""
    distribution = generator.get("distribution", "uniform")
    if distribution not in DISTRIBUTIONS:
        _fail(source, generator, "decimal.distribution must be uniform or lognormal")
    if distribution == "uniform":
        if "median" in generator or "sigma" in generator:
            _fail(source, generator, "decimal.median and decimal.sigma require distribution lognormal")
        return
    median, sigma = generator.get("median"), generator.get("sigma")
    if lower <= 0:
        _fail(source, generator, "decimal lognormal requires min above 0")
    if not _bounded_number(median) or not lower <= median <= upper:
        _fail(source, generator, "decimal lognormal requires a median from min to max")
    if not _bounded_number(sigma) or not 0 < sigma <= MAX_SIGMA:
        _fail(source, generator, f"decimal lognormal requires a sigma above 0 and at most {MAX_SIGMA}")


def _integer_distribution(source: Path, generator: dict, lower: float, upper: float) -> None:
    """Check the draw of an integer: `mean` and `sigma` belong to `normal` only."""
    distribution = generator.get("distribution", "uniform")
    if distribution not in INTEGER_DISTRIBUTIONS:
        _fail(source, generator, "integer.distribution must be uniform or normal")
    if distribution == "uniform":
        if "mean" in generator or "sigma" in generator:
            _fail(source, generator, "integer.mean and integer.sigma require distribution normal")
        return
    mean, sigma = generator.get("mean"), generator.get("sigma")
    if not _bounded_number(mean) or not lower <= mean <= upper:
        _fail(source, generator, "integer normal requires a mean from min to max")
    if not _bounded_number(sigma) or sigma <= 0:
        _fail(source, generator, "integer normal requires a sigma above 0")


def _weekend(source: Path, generator: dict, kind: str) -> None:
    """Check the shares of the dates kept on a Saturday and on a Sunday."""
    weekend = _mapping(source, generator["weekend"], f"{kind}.weekend", {"saturday", "sunday"})
    if not weekend or any(not _bounded_number(share) or not 0 <= share <= MAX_WEEKEND_SHARE
                          for share in weekend.values()):
        _fail(source, weekend, f"{kind}.weekend requires saturday or sunday shares from 0 to 1/7")
    if "weekdays" in generator:
        _fail(source, generator, f"{kind}.weekend and {kind}.weekdays cannot be combined")


def _condition_value(value: object) -> bool:
    """A condition is a value, a list of values, or a range with `min` or `max`.

    The bounds of a range are numbers, or days measured from the reference date
    (`@as_of`, `@as_of-4d`) when the column read is a date.
    """
    if isinstance(value, str):
        return bool(value)
    if isinstance(value, list):
        return bool(value) and all(isinstance(item, str) and item for item in value)
    if isinstance(value, dict):
        if not value or not set(value) <= {"min", "max"}:
            return False
        if all(isinstance(bound, str) for bound in value.values()):
            days = {key: resolve_relative_date(bound, {}, PeriodContext(as_of="2000-01-01"))
                    for key, bound in value.items() if relative_date_from_reference(bound)}
            # ISO days compare as text; the order of the bounds is the same on any reference date.
            return (len(days) == len(value) and all(days.values())
                    and (days.get("min") or "") <= (days.get("max") or "9999-12-31"))
        return (all(_bounded_number(bound) for bound in value.values())
                and value.get("min", -MAX_NUMBER) <= value.get("max", MAX_NUMBER))
    return False


def _by_condition(source: Path, item: dict, dependencies: list, where: str) -> None:
    """Check `by_condition`: ordered rules whose first match replaces some parameters.

    Each rule is validated as a column of its own, like a `by_case` entry, and every
    column a rule reads must be declared in `depends_on`.
    """
    generator = item["generate"]
    kind = generator["kind"]
    rules = _list(source, generator["by_condition"], f"{kind}.by_condition", MAX_CONDITIONS,
                  nonempty=True)
    base = {key: value for key, value in generator.items() if key not in ROW_OPTIONS}
    for number, rule in enumerate(rules, 1):
        rule = _mapping(source, rule, f"{kind}.by_condition[{number}]", {"when"} | CASE_KEYS[kind])
        when = rule.get("when")
        if (not isinstance(when, dict) or not when or len(when) > 8
                or any(not _condition_value(value) for value in when.values())):
            _fail(source, rule, f"{kind}.by_condition[{number}].when requires 1 to 8 columns, "
                  "each with a value, a list of values or a min/max range of numbers or "
                  "of days written @as_of, @as_of+<n>d or @as_of-<n>d")
        if not set(when) <= set(dependencies):
            _fail(source, when, f"{kind}.by_condition[{number}].when columns must be declared in depends_on")
        override = {key: value for key, value in rule.items() if key != "when"}
        if not override:
            _fail(source, rule, f"{kind}.by_condition[{number}] changes nothing")
        alone = {"name": item["name"], "type": item["type"], "generate": base | override}
        _columns(source, [alone], f"{where}.by_condition[{number}]")


def _probability(value: object) -> bool:
    return _bounded_number(value) and 0 <= value <= 1


def _missing_by(source: Path, item: dict, dependencies: list) -> None:
    """Check `missing_by`: a missing rate by the value of another column, or when it is empty."""
    rule = _mapping(source, item["missing_by"], "missing_by", {"from", "cases", "empty"})
    cases = rule.get("cases", {})
    if (not isinstance(rule.get("from"), str) or not isinstance(cases, dict)
            or not cases and "empty" not in rule or len(cases) > MAX_CASES
            or any(not isinstance(key, str) or not key or not _probability(rate)
                   for key, rate in cases.items())
            or "empty" in rule and not _probability(rule["empty"])):
        _fail(source, rule, "missing_by requires from and rates from 0 to 1 by value or when empty")
    if rule["from"] not in dependencies:
        _fail(source, rule, "missing_by.from must be declared in depends_on")


def _by_case(source: Path, item: dict, dependencies: list, where: str) -> None:
    """Check `by_case`: each case replaces some parameters, and the result must be valid alone.

    A case is validated as a column of its own, so the rules of every kind exist once;
    the options that read another column are checked on the declared generator only.
    """
    generator = item["generate"]
    kind = generator["kind"]
    by_case = _mapping(source, generator["by_case"], f"{kind}.by_case", {"from", "cases"})
    cases = by_case.get("cases")
    if (not isinstance(by_case.get("from"), str) or not isinstance(cases, dict) or not cases
            or len(cases) > MAX_CASES or any(not isinstance(key, str) or not key for key in cases)):
        _fail(source, by_case, f"{kind}.by_case requires from and 1 to {MAX_CASES} named cases")
    if by_case["from"] not in dependencies:
        _fail(source, by_case, f"{kind}.by_case.from must be declared in depends_on")
    base = {key: value for key, value in generator.items() if key not in ROW_OPTIONS}
    for case, override in cases.items():
        override = _mapping(source, override, f"{kind}.by_case.cases.{case}", CASE_KEYS[kind])
        if not override:
            _fail(source, by_case, f"{kind}.by_case.cases.{case} changes nothing")
        alone = {"name": item["name"], "type": item["type"], "generate": base | override}
        _columns(source, [alone], f"{where}.by_case.{case}")


def period_overrides(generator: dict[str, Any]) -> list[dict[str, Any]]:
    """The nested mappings of a generator that may carry bounds of their own.

    A ``by_case`` case and a ``by_condition`` rule both replace parameters of the
    declared generator, so a date column holds its bounds in up to three places and the
    period has to reach all of them.
    """
    nested = list(generator.get("by_case", {}).get("cases", {}).values())
    nested.extend(generator.get("by_condition", []))
    return nested


def _engine_anchor(column: dict[str, Any]) -> bool:
    """Whether a column is the main date the Insurance engine places in a period.

    Its dates come from the engine rather than from bounds in the schema, so the column can
    carry the anchor role and nothing else: the engine has no window a follow role could move
    (period contract 6.1).
    """
    from tabalyst.generate_insurance import PERIOD_ANCHOR

    generator = column.get("generate")
    return (column.get("period_role") == "anchor" and isinstance(generator, dict)
            and generator.get("kind") == "insurance" and generator.get("field") == PERIOD_ANCHOR)


def period_shift_required(columns: list[dict[str, Any]]) -> bool:
    """Whether applying a period to these columns needs the native reference date.

    A ``follow`` window and the nested bounds of an anchor are written relative to the
    day the shipped data is observed, so both are translated by the shift of the
    reference date and neither can be resolved without the date they were written for
    (period contract 5). An anchor without nested bounds needs nothing but the period.
    """
    for column in columns:
        role = column.get("period_role", "fixed")
        if role == "follow":
            return True
        if role == "anchor" and any(bound in override
                                    for override in period_overrides(column["generate"])
                                    for bound in ("min", "max")):
            return True
    return False


def _period(source: Path, root: dict, known: dict[str, dict], schemas: dict[str, Any],
            entities: list[dict], defaults: dict[str, Any]) -> dict[str, Any] | None:
    """Check the ``period`` block of a package against its columns (period contract 5).

    The block names the dataset the period constrains, its anchor column and the native
    window of that column. The window is checked against the declared bounds of the
    anchor, so a package cannot say one thing and generate another. Roles without a
    block, or a block without an anchor, are refused rather than ignored: a period that
    moves nothing is the silent fallback rule 8 forbids.

    An entity may declare a ``follow`` date, since its pool is periodized with the rest,
    but never the anchor: the main date belongs to the rows of a dataset. The main date
    of the Insurance engine has no bounds of its own, so its window is checked against
    the one the engine uses instead (contract 6.1).
    """
    def columns_of(item: dict) -> list[dict]:
        return item.get("columns") or schemas[item["schema"]]["columns"]

    generated = {name: item for name, item in known.items() if "combine" not in item}
    # Keyed by what the declaration says, not by the dataset that reads it: one schema
    # annotated once stays one anchor even when several datasets share it. A package
    # resolves each dataset's schema into columns of its own, so the place a declaration
    # was written is lost by then, and the Insurance branches all read one schema.
    anchors: dict[str, tuple[str, str]] = {}
    for name, item in sorted(generated.items()):
        for declared in columns_of(item):
            if declared.get("period_role") == "anchor":
                place = f"schema {item['schema']}" if "schema" in item else f"dataset {name}"
                anchors.setdefault(json.dumps(declared, sort_keys=True, default=str),
                                   (place, declared["name"]))
    entity_columns = [column for entity in entities for column in entity["columns"]]
    stray = next((column for column in entity_columns
                  if column.get("period_role") == "anchor"), None)
    if stray is not None:
        _fail(source, stray, "PACKAGE_PERIOD: an entity column cannot be the period anchor; "
                             "the anchor is a column of the dataset the period constrains")
    roles = any(column.get("period_role") in {"anchor", "follow"}
                for columns in (*(columns_of(item) for item in generated.values()),
                                entity_columns)
                for column in columns)
    block = root.get("period")
    if block is None:
        if roles:
            _fail(source, root, "PACKAGE_PERIOD: a column declares a period_role, so the "
                                "package must declare its period block")
        return None
    block = _mapping(source, block, "period", {"dataset", "anchor", "native"})
    if set(block) != {"dataset", "anchor", "native"}:
        _fail(source, block, "PACKAGE_PERIOD: period needs dataset, anchor and native")
    native = _mapping(source, block["native"], "period.native", {"start", "end"})
    if set(native) != {"start", "end"}:
        _fail(source, block, "PACKAGE_PERIOD: period.native needs start and end")
    for bound in ("start", "end"):
        _date(source, native[bound], f"PACKAGE_PERIOD: period.native.{bound}")
    dataset, anchor = block["dataset"], block["anchor"]
    if dataset not in generated:
        _fail(source, block, f"PACKAGE_PERIOD: period.dataset {dataset!r} is not a "
                             "generated dataset of the package")
    column = next((item for item in columns_of(generated[dataset])
                   if item["name"] == anchor), None)
    if column is None or column.get("period_role") != "anchor":
        _fail(source, block, f"PACKAGE_PERIOD: period.anchor {anchor!r} must be a column of "
                             f"{dataset} declaring period_role: anchor")
    assert column is not None
    if _engine_anchor(column):
        _engine_native(source, block, native, defaults)
    elif {"min", "max"} - set(column["generate"]):
        _fail(source, block, f"PACKAGE_PERIOD: the anchor {anchor!r} must declare its native "
                             "min and max, which period.native repeats")
    elif (column["generate"]["min"], column["generate"]["max"]) != (native["start"], native["end"]):
        _fail(source, block, f"PACKAGE_PERIOD: period.native must be the declared window of "
                             f"{anchor!r}, {column['generate']['min']} to "
                             f"{column['generate']['max']}")
    if len(anchors) > 1:
        where, other = sorted(anchors.values())[:2]
        _fail(source, block, "PACKAGE_PERIOD: a package declares one period anchor, and "
                             f"{where[0]} declares {where[1]!r} while {other[0]} declares "
                             f"{other[1]!r}")
    if "as_of_date" not in defaults and any(
            period_shift_required(columns_of(item)) for item in generated.values()):
        _fail(source, block, "PACKAGE_PERIOD: a follow column, or an anchor with by_case "
                             "bounds, is written relative to the reference date, so the "
                             "package must declare defaults.as_of_date")
    return block


def _engine_native(source: Path, block: dict, native: dict, defaults: dict[str, Any]) -> None:
    """Check the native window of an engine anchor against the window the engine uses.

    The Insurance engine starts its contracts in the ten years before the reference date, so
    the window the block repeats is that of ``defaults.as_of_date``, which the package must
    therefore declare (period contract 5, 6.1).
    """
    from tabalyst.generate_insurance import native_window

    as_of = defaults.get("as_of_date")
    if not isinstance(as_of, str):
        _fail(source, block, "PACKAGE_PERIOD: the insurance engine measures its native window "
                             "from the reference date, so the package must declare "
                             "defaults.as_of_date")
    first, last = (day.isoformat() for day in native_window(date.fromisoformat(as_of)))
    if (native["start"], native["end"]) != (first, last):
        _fail(source, block, "PACKAGE_PERIOD: period.native must be the window of the "
                             f"insurance engine for as_of_date {as_of}, {first} to {last}")


def _by_value(source: Path, generator: dict, lower: float, upper: float) -> None:
    """Check the factors of a decimal by the value of another column."""
    by_value = _mapping(source, generator["by_value"], "decimal.by_value", {"from", "factors"})
    factors = by_value.get("factors")
    if (not isinstance(by_value.get("from"), str) or not isinstance(factors, dict) or not factors
            or len(factors) > MAX_CASES or any(not isinstance(key, str) or not key for key in factors)
            or any(not _bounded_number(factor) or not 0 < factor <= MAX_MONTH_FACTOR
                   for factor in factors.values())):
        _fail(source, by_value, "decimal.by_value requires from and factors keyed by value, "
              f"each above 0 and at most {MAX_MONTH_FACTOR}")
    largest = max(factors.values()) * max(generator.get("by_month", {}).get("factors", {"": 1}).values())
    if max(abs(lower), abs(upper)) * largest > MAX_NUMBER:
        _fail(source, by_value, "decimal.by_value scales an amount beyond one trillion")


def _round_to(source: Path, generator: dict, scale: int) -> None:
    """Check the mixed rounding of a decimal: a step at the scale and a share of the rows."""
    round_to = _mapping(source, generator["round_to"], "decimal.round_to", {"step", "share"})
    step, share = round_to.get("step"), round_to.get("share")
    if (not _bounded_number(step) or step <= 0
            or (Decimal(str(step)) * 10 ** scale) % 1 != 0):
        _fail(source, round_to, "decimal.round_to.step must be above 0 and a multiple of the scale")
    if not _bounded_number(share) or not 0 < share <= 1:
        _fail(source, round_to, "decimal.round_to.share must be above 0 and at most 1")


def _by_month(source: Path, generator: dict, lower: float, upper: float) -> None:
    """Check the monthly factors of a decimal; a scaled amount must stay within MAX_NUMBER."""
    by_month = _mapping(source, generator["by_month"], "decimal.by_month", {"from", "factors"})
    factors = by_month.get("factors")
    if (not isinstance(by_month.get("from"), str) or not isinstance(factors, dict) or not factors
            or not set(factors) <= set(MONTHS)
            or any(not _bounded_number(factor) or not 0 < factor <= MAX_MONTH_FACTOR
                   for factor in factors.values())):
        _fail(source, by_month, "decimal.by_month requires from and factors keyed by English month "
              f"name, each above 0 and at most {MAX_MONTH_FACTOR}")
    if max(abs(lower), abs(upper)) * max(factors.values()) > MAX_NUMBER:
        _fail(source, by_month, "decimal.by_month scales an amount beyond one trillion")


def _columns(source: Path, value: Any, where: str) -> None:
    columns = _list(source, value, where, MAX_COLUMNS, nonempty=True)
    names: set[str] = set()
    for column in columns:
        item = _mapping(source, column, f"{where} column", {
            "name", "type", "generate", "depends_on", "missing", "cohort", "missing_by",
            "period_role",
        })
        name = item.get("name")
        if not isinstance(name, str) or not COLUMN_NAME.fullmatch(name):
            _fail(source, item, f"{where} column name is invalid")
        if name in names:
            _fail(source, item, f"{where} repeats column {name!r}")
        names.add(name)
        if not isinstance(item.get("type"), str) or item["type"] not in TYPES:
            _fail(source, item, f"{where}.{name} has invalid physical type")
        generator = _mapping(source, item.get("generate"), f"{where}.{name}.generate", {
            "kind", "value", "prefix", "width", "start", "weights", "min", "max",
            "scale", "entity", "field", "from", "offset", "format", "length",
            "cases", "default", "provider", "group", "profile", "province",
            "first", "last", "language", "unit_probability", "direction_probability",
            "by_month", "distribution", "median", "sigma", "round_to",
            "by_case", "by_value", "after", "growth", "weekdays", "true_share",
            "mean", "weekend", "by_condition", "allocation",
        })
        kind = generator.get("kind")
        if not isinstance(kind, str) or kind not in KINDS:
            _fail(source, generator, f"{where}.{name} has unknown generator kind")
        extra = set(generator) - GENERATOR_KEYS[kind] - {"kind"}
        if extra:
            _fail(source, generator, f"{where}.{name}.{kind} has invalid parameter {min(extra)!r}")
        if "period_role" in item and (item["period_role"] not in PERIOD_ROLES
                                      or (kind not in {"date", "datetime"}
                                          and not _engine_anchor(item))):
            # relative_date needs no role: it is a fixed offset from another column, so it
            # follows its source on its own (period contract 5).
            _fail(source, item, f"PACKAGE_PERIOD: {where}.{name}.period_role must be "
                                "anchor, follow or fixed on a date or datetime column, "
                                "or anchor on the main date of the insurance engine")
        if kind == "common":
            from tabalyst.generate_references import FIELDS

            provider = generator.get("provider")
            if not isinstance(provider, str) or provider not in FIELDS or generator.get("field") not in FIELDS[provider]:
                _fail(source, generator, "common needs a supported provider and field")
            _id(source, generator.get("group"), "common.group")
            if item["type"] != "string":
                _fail(source, generator, "common fields require string type")
            permitted = {"person": {"profile", "language"}, "address": {"profile", "province", "unit_probability", "direction_probability", "language", "allocation"},
                         "contact": {"first", "last", "province", "language"}}[provider]
            if set(generator) - {"kind", "provider", "field", "group"} - permitted:
                _fail(source, generator, "common provider has invalid parameters")
            if "profile" in generator and generator["profile"] not in {"fr", "en", "mixed"}:
                _fail(source, generator, "common.profile must be fr, en or mixed")
            if "province" in generator and provider == "address" and (
                not isinstance(generator["province"], str) or
                generator["province"] not in {"QC", "ON", "BC", "AB", "NB", "NS", "MB", "SK", "NL", "PE", "YT", "NT", "NU"}
            ):
                _fail(source, generator, "common address province is unknown")
            if "allocation" in generator and generator["allocation"] not in ALLOCATIONS:
                _fail(source, generator, "common.allocation must be random or proportional")
            for probability in ("unit_probability", "direction_probability"):
                if probability in generator and (type(generator[probability]) not in (int, float)
                    or not math.isfinite(generator[probability]) or not 0 <= generator[probability] <= 1):
                    _fail(source, generator, f"common.{probability} must be from 0 to 1")
            if provider == "person" and "language" in generator and (
                    not isinstance(generator["language"], str) or "profile" in generator):
                _fail(source, generator, "common person language must name a column, without profile")
            if provider == "contact" and (any(not isinstance(generator.get(key), str) for key in ("first", "last", "province"))):
                _fail(source, generator, "common contact needs first, last and province columns")
        if kind == "insurance":
            from tabalyst.generate_insurance import FIELDS as INSURANCE_FIELDS

            if generator.get("field") not in INSURANCE_FIELDS or generator.get("field") != name:
                _fail(source, generator, "insurance.field must match a supported column name")
            _id(source, generator.get("group"), "insurance.group")
            if item["type"] != "string":
                _fail(source, generator, "insurance fields require string type")
        if kind == "constant" and "value" not in generator:
            _fail(source, generator, "constant.value is required")
        if kind == "constant" and (type(generator["value"]) not in (str, int, float, bool)
                                   or (type(generator["value"]) is float and not math.isfinite(generator["value"]))):
            _fail(source, generator, "constant.value must be a scalar")
        if kind == "choice":
            weights = generator.get("weights")
            if not isinstance(weights, dict) or not weights or len(weights) > 256:
                _fail(source, generator, "choice.weights must be a nonempty mapping")
            if any(not isinstance(k, str) or not k or not _bounded_number(v) or v <= 0
                   for k, v in weights.items()):
                _fail(source, weights, "choice weights must be positive numbers")
        if kind == "sequence":
            if "prefix" in generator and not isinstance(generator["prefix"], str):
                _fail(source, generator, "sequence.prefix must be text")
            if "width" in generator:
                _positive(source, generator["width"], "sequence.width", 100)
            if "start" in generator:
                _positive(source, generator["start"], "sequence.start")
        if kind in {"integer", "decimal"}:
            lower, upper = generator.get("min"), generator.get("max")
            if not _bounded_number(lower) or not _bounded_number(upper) or lower > upper:
                _fail(source, generator, f"{kind} requires min <= max")
            if kind == "integer" and (type(lower) is not int or type(upper) is not int):
                _fail(source, generator, "integer bounds must be integers")
            if kind == "integer":
                _integer_distribution(source, generator, lower, upper)
            if kind == "decimal":
                scale = generator.get("scale", 2)
                if type(scale) is not int or not 0 <= scale <= 9:
                    _fail(source, generator, "decimal.scale must be from 0 to 9")
                factor = 10 ** scale
                left = (Decimal(str(lower)) * factor).to_integral_value(rounding="ROUND_CEILING")
                right = (Decimal(str(upper)) * factor).to_integral_value(rounding="ROUND_FLOOR")
                if left > right:
                    _fail(source, generator, "decimal bounds contain no value at the selected scale")
                _distribution(source, generator, lower, upper)
                if "by_month" in generator:
                    _by_month(source, generator, lower, upper)
                if "by_value" in generator:
                    _by_value(source, generator, lower, upper)
                if "round_to" in generator:
                    _round_to(source, generator, scale)
        if kind in {"date", "datetime"}:
            parser = date.fromisoformat if kind == "date" else datetime.fromisoformat
            for bound in ("min", "max"):
                if bound in generator:
                    try:
                        parsed = parser(generator[bound])
                    except (TypeError, ValueError):
                        _fail(source, generator, f"{kind}.{bound} must be ISO")
                    if parsed.isoformat() != generator[bound] or (isinstance(parsed, datetime) and parsed.tzinfo is not None):
                        _fail(source, generator, f"{kind}.{bound} must be canonical local ISO")
            if "min" in generator and "max" in generator and generator["min"] > generator["max"]:
                _fail(source, generator, f"{kind} requires min <= max")
            if "format" in generator:
                fmt = generator["format"]
                if (not isinstance(fmt, str) or not 1 <= len(fmt) <= 80
                        or re.search(r"%(?![%YymdHMS])", fmt)):
                    _fail(source, generator, f"{kind}.format has an unsupported directive")
            if "growth" in generator and (not _bounded_number(generator["growth"])
                                          or not 0 < generator["growth"] <= MAX_GROWTH):
                _fail(source, generator, f"{kind}.growth must be above 0 and at most {MAX_GROWTH}")
            if "weekdays" in generator and generator["weekdays"] is not True:
                _fail(source, generator, f"{kind}.weekdays must be true when present")
            if "weekend" in generator:
                _weekend(source, generator, kind)
            if "after" in generator and not isinstance(generator["after"], str):
                _fail(source, generator, f"{kind}.after must name a column")
        if kind == "boolean" and "true_share" in generator and (
                not _bounded_number(generator["true_share"]) or not 0 <= generator["true_share"] <= 1):
            _fail(source, generator, "boolean.true_share must be from 0 to 1")
        if kind == "sequence" and item["type"] != "string":
            _fail(source, generator, "sequence requires string type")
        if kind == "text" and item["type"] != "string":
            _fail(source, generator, "text requires string type")
        if kind == "integer" and item["type"] != "integer":
            _fail(source, generator, "integer generator requires integer type")
        if kind == "decimal" and item["type"] != "decimal":
            _fail(source, generator, "decimal generator requires decimal type")
        if kind == "boolean" and item["type"] != "boolean":
            _fail(source, generator, "boolean generator requires boolean type")
        if kind in {"date", "datetime"} and item["type"] != kind:
            _fail(source, generator, f"{kind} generator requires {kind} type")
        if kind == "reference" and (not isinstance(generator.get("entity"), str) or not isinstance(generator.get("field"), str)):
            _fail(source, generator, "reference requires entity and field")
        if kind == "text" and "length" in generator:
            _positive(source, generator["length"], "text.length", 10000)
        if kind == "relative_date" and (
            not isinstance(generator.get("from"), str)
            or type(generator.get("offset")) is not int
            or not -3_650_000 <= generator["offset"] <= 3_650_000
        ):
            _fail(source, generator, "relative_date requires from and integer offset")
        if kind == "relative_date" and item["type"] not in {"date", "datetime"}:
            _fail(source, generator, "relative_date requires date or datetime type")
        if kind == "relative_date" and "format" in generator:
            fmt = generator["format"]
            if (not isinstance(fmt, str) or not 1 <= len(fmt) <= 80
                    or re.search(r"%(?![%YymdHMS])", fmt)):
                _fail(source, generator, "relative_date.format has an unsupported directive")
        if kind == "conditional":
            cases = generator.get("cases")
            if (not isinstance(generator.get("from"), str) or not isinstance(cases, dict)
                    or not cases or len(cases) > 256 or "default" not in generator
                    or any(not isinstance(key, str) or type(val) not in (str, int, float, bool)
                           or (type(val) is float and not math.isfinite(val))
                           for key, val in cases.items())
                    or type(generator["default"]) not in (str, int, float, bool)
                    or (type(generator["default"]) is float
                        and not math.isfinite(generator["default"]))):
                _fail(source, generator, "conditional requires from, scalar cases and default")
        dependencies = _list(source, item.get("depends_on", []), "depends_on", MAX_COLUMNS)
        if any(not isinstance(dep, str) for dep in dependencies) or len(set(dependencies)) != len(dependencies):
            _fail(source, item, "depends_on contains invalid or repeated names")
        if kind == "common" and generator["provider"] == "contact" and (
            not {generator[key] for key in ("first", "last", "province", "language") if key in generator}.issubset(dependencies)
        ):
            _fail(source, generator, "common contact inputs must be declared in depends_on")
        if kind == "common" and generator["provider"] == "person" and "language" in generator and (
                generator["language"] not in dependencies):
            _fail(source, generator, "common person language must be declared in depends_on")
        if kind in {"relative_date", "conditional"} and generator["from"] not in dependencies:
            _fail(source, generator, f"{kind}.from must be declared in depends_on")
        if kind == "decimal" and "by_month" in generator and generator["by_month"]["from"] not in dependencies:
            _fail(source, generator, "decimal.by_month.from must be declared in depends_on")
        if kind == "decimal" and "by_value" in generator and generator["by_value"]["from"] not in dependencies:
            _fail(source, generator, "decimal.by_value.from must be declared in depends_on")
        if "after" in generator and generator["after"] not in dependencies:
            _fail(source, generator, f"{kind}.after must be declared in depends_on")
        if "by_case" in generator:
            _by_case(source, item, dependencies, f"{where}.{name}")
        if "by_condition" in generator:
            _by_condition(source, item, dependencies, f"{where}.{name}")
        missing = item.get("missing")
        if missing is not None and (type(missing) not in (float, int)
                                    or not math.isfinite(missing) or not 0 <= missing <= 1):
            _fail(source, item, "missing must be a probability from 0 to 1")
        if "cohort" in item:
            _id(source, item["cohort"], "column cohort")
        if "missing_by" in item:
            _missing_by(source, item, dependencies)
    graph = {item["name"]: item.get("depends_on", []) for item in columns}
    done: set[str] = set()
    active: set[str] = set()

    def visit(name: str) -> None:
        if name in active:
            _fail(source, value, f"{where} has a column dependency cycle")
        if name in done:
            return
        active.add(name)
        for dep in graph[name]:
            if dep not in graph:
                _fail(source, value, f"{where} references unknown column {dep!r}")
            visit(dep)
        active.remove(name)
        done.add(name)

    for name in graph:
        visit(name)
    by_name = {item["name"]: item for item in columns}
    groups: dict[str, tuple] = {}
    for item in columns:
        generator = item["generate"]
        if generator["kind"] != "common":
            continue
        signature = tuple(sorted((key, value) for key, value in generator.items() if key != "field"))
        group = generator["group"]
        if group in groups and groups[group] != signature:
            _fail(source, generator, "common group has inconsistent provider parameters")
        groups[group] = signature
        if generator["provider"] == "contact":
            for key in ("first", "last", "province", "language"):
                if key not in generator:
                    continue
                if generator[key] not in by_name or by_name[generator[key]]["type"] != "string":
                    _fail(source, generator, "common contact needs declared string input columns")
        if generator["provider"] == "person" and "language" in generator and (
                generator["language"] not in by_name or by_name[generator["language"]]["type"] != "string"):
            _fail(source, generator, "common person language needs a declared string column")

    for item in columns:
        generator = item["generate"]
        if generator["kind"] == "relative_date":
            parent = by_name[generator["from"]]
            if parent["type"] != item["type"]:
                _fail(source, generator, "relative_date source must match date or datetime type")
            if "format" in parent["generate"]:
                _fail(source, generator, "relative_date source must use ISO format")
        if "after" in generator:
            parent = by_name[generator["after"]]
            if parent["type"] != item["type"] or "format" in parent["generate"]:
                _fail(source, generator, f"{generator['kind']}.after must name an ISO column of the same type")
        for rule in generator.get("by_condition", ()):
            for name, condition in rule["when"].items():
                if not isinstance(condition, dict) or not any(
                        isinstance(bound, str) for bound in condition.values()):
                    continue
                parent = by_name[name]
                if parent["type"] not in {"date", "datetime"} or "format" in parent["generate"]:
                    _fail(source, rule, f"{generator['kind']}.by_condition days must read an ISO "
                          "date or datetime column")
        if generator["kind"] == "decimal" and "by_month" in generator:
            parent = by_name[generator["by_month"]["from"]]
            if parent["type"] not in {"date", "datetime"} or "format" in parent["generate"]:
                _fail(source, generator, "decimal.by_month.from must be an ISO date or datetime column")


def _dataset_column_names(dataset: dict, known: dict[str, dict], schemas: dict,
                          output_profiles: dict[str, Any] | None = None) -> set[str]:
    """Return the column names a dataset writes, the source column of a combine included."""
    if "combine" in dataset:
        first = known[dataset["combine"]["inputs"][0]]
        names = {c["name"] for c in (first.get("columns") or schemas[first["schema"]]["columns"])}
        if dataset["combine"].get("source_column"):
            names.add(dataset["combine"]["source_column"])
    else:
        names = {c["name"] for c in (dataset.get("columns") or schemas[dataset["schema"]]["columns"])}
    if output_profiles and isinstance(output_profiles, dict):
        for profile_cols in output_profiles.values():
            if isinstance(profile_cols, list):
                names.update(col for col in profile_cols if isinstance(col, str))
    return names


def validate_generate_mapping(root: Any, source: Path, *, scenarios: bool = False,
                              rules: RuleCatalogue | None = None) -> GenerateDefinition:
    """Validate the normalized column model assembled from a package.

    ``scenarios`` allows the scenario keys of Insurance V2 on profile operations (contract
    insurance-v2.md 4.1): only the Insurance package asks for it, so any other package that
    carries one is refused, never ignored. A scenario profile needs ``rules``, the catalogue
    of its package (5.3): every ``rule_id`` it names must be there, and each target must have
    the branch column of the catalogue and the columns of the rules the profile names.
    """
    root = _mapping(source, root, "definition", {
        "id", "defaults", "csv", "schemas", "entities",
        "cohorts", "datasets", "anomaly_profiles", "output_profiles", "period",
    })
    output_profiles = root.get("output_profiles")
    identifier = _id(source, root.get("id"), "definition id")
    defaults = _mapping(source, root.get("defaults", {}), "defaults", {"seed", "as_of_date"})
    if "seed" in defaults and type(defaults["seed"]) is not int:
        _fail(source, defaults, "defaults.seed must be an integer")
    if "as_of_date" in defaults:
        _date(source, defaults["as_of_date"], "defaults.as_of_date")
    csv_settings = _mapping(source, root.get("csv", {}), "csv", {"delimiter"})
    if "delimiter" in csv_settings and (not isinstance(csv_settings["delimiter"], str) or len(csv_settings["delimiter"]) != 1 or csv_settings["delimiter"] in "\r\n\x00"):
        _fail(source, csv_settings, "csv.delimiter must be one safe character")
    raw_schemas = root.get("schemas", {})
    schemas = _mapping(source, raw_schemas, "schemas", set(raw_schemas) if isinstance(raw_schemas, dict) else set())
    if len(schemas) > MAX_DATASETS:
        _fail(source, schemas, "too many schemas")
    for name, schema in schemas.items():
        _id(source, name, "schema id")
        _mapping(source, schema, f"schema {name}", {"columns"})
        _columns(source, schema.get("columns"), f"schemas.{name}.columns")
    entities = _list(source, root.get("entities", []), "entities", MAX_DATASETS)
    cohorts = _list(source, root.get("cohorts", []), "cohorts", MAX_DATASETS)
    for collection, label, allowed in (
        (entities, "entity", {"id", "count", "generator", "columns"}),
        (cohorts, "cohort", {"id", "weight", "values", "formats"}),
    ):
        seen: set[str] = set()
        for item in collection:
            _mapping(source, item, label, allowed)
            name = _id(source, item.get("id"), f"{label} id")
            if name in seen:
                _fail(source, item, f"duplicate {label} id {name!r}")
            seen.add(name)
            if label == "entity":
                _positive(source, item.get("count"), "entity.count", 100_000)
                if not isinstance(item.get("generator"), str) or item["generator"] not in {"company", "person"}:
                    _fail(source, item, "entity.generator must be company or person")
                if "columns" not in item:
                    _fail(source, item, "entity.columns is required")
                _columns(source, item["columns"], f"entities.{name}.columns")
                if item["count"] * len(item["columns"]) > 1_000_000:
                    _fail(source, item, "entity pool exceeds 1000000 cells")
                if any(c["generate"]["kind"] == "reference" for c in item["columns"]):
                    _fail(source, item, "entity columns cannot reference another entity")
                if any(c["generate"]["kind"] == "insurance" for c in item["columns"]):
                    _fail(source, item, "insurance columns require a branch dataset")
            elif not _bounded_number(item.get("weight")) or item["weight"] <= 0:
                _fail(source, item, "cohort.weight must be positive")
            else:
                for key in ("values", "formats"):
                    if key in item and not isinstance(item[key], dict):
                        _fail(source, item, f"cohort.{key} must be a mapping")
                for column, value in item.get("values", {}).items():
                    if not isinstance(column, str) or not COLUMN_NAME.fullmatch(column) or not isinstance(value, str):
                        _fail(source, item, "cohort.values must map column names to text")
                for column, mapping in item.get("formats", {}).items():
                    if (not isinstance(column, str) or not COLUMN_NAME.fullmatch(column)
                            or not isinstance(mapping, dict) or not mapping or len(mapping) > 256
                            or any(not isinstance(a, str) or not isinstance(b, str)
                                   for a, b in mapping.items())):
                        _fail(source, item, "cohort.formats must map columns to text replacements")
    datasets = _list(source, root.get("datasets"), "datasets", MAX_DATASETS, nonempty=True)
    known: dict[str, dict] = {}
    for item in datasets:
        _mapping(source, item, "dataset", {"id", "rows", "columns", "schema", "combine", "source", "cohort"})
        name = _id(source, item.get("id"), "dataset id")
        if name in known:
            _fail(source, item, f"duplicate dataset id {name!r}")
        if "source" in item:
            _id(source, item["source"], "dataset source")
        if "cohort" in item:
            _id(source, item["cohort"], "dataset cohort")
        modes = sum(key in item for key in ("columns", "schema", "combine"))
        if modes != 1:
            _fail(source, item, f"dataset {name} needs exactly one of columns, schema, combine")
        if "combine" in item:
            if "rows" in item:
                _fail(source, item, "combined dataset cannot declare rows")
            combine = _mapping(source, item["combine"], "combine", {"inputs", "source_column"})
            inputs = _list(source, combine.get("inputs"), "combine.inputs", MAX_DATASETS, nonempty=True)
            if any(not isinstance(x, str) for x in inputs) or len(inputs) != len(set(inputs)) or any(x not in known or "combine" in known[x] for x in inputs):
                _fail(source, combine, "combine.inputs must be distinct preceding generated datasets")
            if "source_column" in combine and (not isinstance(combine["source_column"], str) or not COLUMN_NAME.fullmatch(combine["source_column"])):
                _fail(source, combine, "combine.source_column is invalid")
            headers = [tuple((c["name"], c["type"]) for c in (known[x].get("columns") or schemas[known[x]["schema"]]["columns"])) for x in inputs]
            if len(set(headers)) != 1 or combine.get("source_column") in {field for field, _ in headers[0]}:
                _fail(source, combine, "combine inputs have incompatible headers")
        else:
            _positive(source, item.get("rows"), f"dataset {name}.rows")
            if "columns" in item:
                _columns(source, item["columns"], f"datasets.{name}.columns")
            elif not isinstance(item["schema"], str) or item["schema"] not in schemas:
                _fail(source, item, f"dataset {name} references unknown schema")
            columns = item.get("columns") or schemas[item["schema"]]["columns"]
            if any(c["generate"]["kind"] == "insurance" for c in columns) and item.get("source") not in {"principal", "ontario", "quebec"}:
                _fail(source, item, "insurance columns require a supported dataset source")
        known[name] = item
    period = _period(source, root, known, schemas, entities, defaults)
    pools = {entity["id"]: {column["name"]: column for column in entity["columns"]}
             for entity in entities}
    cohort_ids = {cohort["id"] for cohort in cohorts}
    all_columns = [entity["columns"] for entity in entities]
    all_columns.extend(item.get("columns") or schemas[item["schema"]]["columns"]
                       for item in datasets if "combine" not in item)
    string_columns = {column["name"] for columns in all_columns for column in columns
                      if column["type"] == "string"}
    reference_columns = {column["name"] for columns in all_columns for column in columns
                         if column["generate"]["kind"] == "reference"}
    for cohort in cohorts:
        unknown = (set(cohort.get("values", {})) | set(cohort.get("formats", {}))) - string_columns
        if unknown:
            _fail(source, cohort, f"cohort references unknown string column {min(unknown)!r}")
        if (set(cohort.get("values", {})) | set(cohort.get("formats", {}))) & reference_columns:
            _fail(source, cohort, "cohort cannot replace entity reference values")
    for item in (*entities, *datasets):
        if "cohort" in item and item["cohort"] not in cohort_ids:
            _fail(source, item, "dataset cohort is not declared")
    for columns in all_columns:
        for column in columns:
            if "cohort" in column and column["cohort"] not in cohort_ids:
                _fail(source, column, "column cohort is not declared")
    for schema_columns in ([item.get("columns") or schemas[item["schema"]]["columns"]
                            for item in datasets if "combine" not in item]):
        for column in schema_columns:
            generator = column["generate"]
            if generator["kind"] != "reference":
                continue
            pool = pools.get(generator["entity"])
            field = pool.get(generator["field"]) if pool else None
            if field is None or field["type"] != column["type"]:
                _fail(source, generator, "reference needs a declared entity field of matching type")
    profiles = _list(source, root.get("anomaly_profiles", []), "anomaly_profiles", MAX_PROFILES)
    seen_profiles: set[str] = set()
    for item in profiles:
        _mapping(source, item, "anomaly profile", {"id", "targets", "operations", "min_rows"})
        name = _id(source, item.get("id"), "profile id")
        if name in seen_profiles:
            _fail(source, item, f"duplicate profile id {name!r}")
        seen_profiles.add(name)
        targets = _list(source, item.get("targets"), "profile.targets", MAX_DATASETS, nonempty=True)
        if any(not isinstance(target, str) for target in targets) or len(set(targets)) != len(targets) or any(target not in known for target in targets):
            _fail(source, item, "profile.targets must be distinct declared datasets")
        operations = _list(source, item.get("operations", []), "profile.operations", 256)
        for position, operation in enumerate(operations, 1):
            _mapping(source, operation, "profile operation", set(OPERATION_KEYS))
            if not scenarios and (foreign := foreign_scenario_key(operation)) is not None:
                _fail(source, operation,
                      f"profile {name}: operations[{position}]: operation.{foreign} "
                      f"is not supported by the {root.get('id')} package (scenario keys are for Insurance)")
            if not isinstance(operation.get("kind"), str) or operation["kind"] not in (
                    OPERATION_KINDS | (SCENARIO_KINDS if scenarios else frozenset())):
                _fail(source, operation, "unknown anomaly operation kind")
            if operation["kind"] in SCENARIO_KINDS and "scenario_id" not in operation:
                _fail(source, operation, f"profile {name}: operations[{position}]: kind "
                                         f"{operation['kind']} needs operation.scenario_id "
                                         "(it is a scenario profile kind)")
            column = operation.get("column")
            if operation["kind"] not in ROW_KINDS and (
                    not isinstance(column, str) or not COLUMN_NAME.fullmatch(column)):
                _fail(source, operation, "operation.column must name a column")
            problem = operation_option_error(operation)
            if problem is not None:
                _fail(source, operation, f"profile {name}: operations[{position}]: {problem}")
            value = operation.get("value")
            if operation["kind"] in {"replace", "format", "swap", "copy_column"} and not isinstance(
                    value, str):
                _fail(source, operation, "operation.value must be text")
            if operation["kind"] in {"set_missing", "duplicate"} and "value" in operation:
                _fail(source, operation, "operation.value is unused for this kind")
            # A relative date is the period form of an absolute one (period contract 8), so it
            # stands where a literal date stands: the replaced value and a when condition.
            relative = [value] if operation["kind"] == "replace" and is_relative_date(value) else []
            if is_relative_date(value) and operation["kind"] != "replace":
                _fail(source, operation,
                      f"PACKAGE_PERIOD: profile {name}: operations[{position}]: a relative "
                      f"date is the value of a replace operation, not of {operation['kind']}")
            # The shape of `when` is checked below, so only a mapping is read here.
            conditions = operation["when"].values() if isinstance(
                operation.get("when"), dict) else ()
            for condition in conditions:
                if isinstance(condition, str) and (
                        expression := condition_relative_date(condition)) is not None:
                    relative.append(expression)
            for expression in relative:
                problem = relative_date_error(expression)
                if problem is not None:
                    _fail(source, operation,
                          f"PACKAGE_PERIOD: profile {name}: operations[{position}]: {problem}")
                if period is None and relative_date_needs_period(expression):
                    # Without a period block there is no native window to fall back on, so
                    # the expression would only fail at generation time.
                    _fail(source, operation,
                          f"PACKAGE_PERIOD: profile {name}: operations[{position}]: "
                          f"{expression} is measured from the period, so the package must "
                          "declare its period block")
                regime = relative_date_regime(expression)
                declared = {} if rules is None else rules.conventions.periods
                if regime is not None and (regime not in declared
                                           or declared[regime].start is None):
                    # A regime is the start of a named period of the rules conventions,
                    # which the run places (period contract 6.1).
                    _fail(source, operation,
                          f"PACKAGE_PERIOD: profile {name}: operations[{position}]: "
                          f"{expression} names no regime with a start in the rules "
                          f"conventions ({', '.join(sorted(declared)) or 'none declared'})")
            contextual = CONTEXTUAL_VALUES if "scenario_id" in operation else frozenset()
            if operation["kind"] == "format" and value not in {
                    *FORMAT_VALUES, "unit_gb", *contextual}:
                _fail(source, operation, "unknown format mutation")
            if "when" in operation and (not isinstance(operation["when"], dict)
                or len(operation["when"]) < 1 or any(not isinstance(k, str) or not isinstance(v, str)
                                                 for k, v in operation["when"].items())):
                _fail(source, operation, "operation.when must map columns to text")
            for target in targets:
                names = _dataset_column_names(known[target], known, schemas, output_profiles)
                required = {column} if column is not None else set()
                required.update(base for expression in relative
                                if (base := relative_date_base(expression)) is not None)
                if operation["kind"] in {"swap", "copy_column"}:
                    required.add(value)
                    if value == column:
                        _fail(source, operation,
                              f"{operation['kind']} requires two different columns")
                required.update(operation.get("when", {}))
                if not required <= names:
                    _fail(source, operation, f"operation references unknown column in {target}")
        if "min_rows" in item:
            _check_min_rows(source, item, name, operations)
        for target in targets:
            problem = profile_scenario_error(operations, _dataset_column_names(known[target], known, schemas))
            if problem is not None:
                _fail(source, item, f"profile {name}: {problem}")
        if is_scenario_profile(operations):
            _check_profile_rules(source, item, name, operations, rules,
                                 {target: _dataset_column_names(known[target], known, schemas, output_profiles)
                                  for target in targets})
    return GenerateDefinition(
        source, identifier, defaults, csv_settings, schemas, tuple(entities),
        tuple(cohorts), tuple(datasets), tuple(profiles), rules, period,
    )


def _check_min_rows(source: Path, item: dict[str, Any], name: str,
                    operations: list[dict[str, Any]]) -> None:
    """Refuse a floor on the rows that a profile cannot honor (contract insurance-v2.md 6.1).

    Only a scenario profile has one, and it is at least the largest total of its scenarios:
    a lower floor would let a run through that the counts then refuse.
    """
    floor = item["min_rows"]
    if not is_scenario_profile(operations):
        _fail(source, item, f"profile {name}: min_rows is for a scenario profile "
                            "(an operation declares scenario_id)")
    totals: dict[str, int] = {}
    for operation in operations:
        if "count" in operation:
            scenario = operation["scenario_id"]
            totals[scenario] = totals.get(scenario, 0) + operation["count"]
    largest = max(totals.values(), default=1)
    if type(floor) is not int or floor < largest:
        _fail(source, item, f"profile {name}: min_rows must be a whole number of rows of at "
                            f"least the largest total of its scenarios ({largest})")


def _check_profile_rules(source: Path, item: dict[str, Any], name: str,
                         operations: list[dict[str, Any]], rules: RuleCatalogue | None,
                         columns: dict[str, set[str]]) -> None:
    """Refuse a scenario profile whose truth could not be written (contract insurance-v2.md 5)."""
    if rules is None:
        _fail(source, item, f"profile {name}: a scenario profile needs the rules catalogue of "
                            "its package (rules: in dataset.yaml)")
    catalogue = rules.by_id()
    for position, operation in enumerate(operations, 1):
        rule_id = operation.get("rule_id")
        if rule_id is not None and rule_id not in catalogue:
            _fail(source, operation, f"profile {name}: operations[{position}]: rule_id "
                                     f"{rule_id} is not a rule of the package "
                                     f"(known: {', '.join(catalogue)})")
    used = {operation["rule_id"] for operation in operations if "rule_id" in operation}
    branch = rules.conventions.branch_column
    for target, names in columns.items():
        if branch not in names:
            _fail(source, item, f"profile {name}: target {target} has no {branch} column; a "
                                "scenario profile reads every date with the convention of its "
                                "row's branch")
        for rule in rules.rules:
            missing = sorted(set(rule.columns) - names) if rule.id in used else []
            if missing:
                _fail(source, item, f"profile {name}: rule {rule.id} reads {missing[0]!r}, "
                                    f"which {target} does not have")
