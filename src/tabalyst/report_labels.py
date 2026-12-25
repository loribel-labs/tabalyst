# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Words of the report: what each observation rule says, how a count is
qualified (exact, estimated, sample, limited) and the plain names of limits.

The Scan documents carry codes, never sentences. The report is the only place
that turns them into words, so a reader of the JSON alone gets the same labels
(design 18.14).
"""

from collections.abc import Mapping
from dataclasses import dataclass

from markupsafe import Markup, escape

from tabalyst.i18n import N_, NP_, gettext, ngettext, num, num_text
from tabalyst.report_understand_models import Highlight
from tabalyst.scanner.models import Observation
from tabalyst.summary_models import Finding, FindingRef

# How a number is qualified. The five kinds of HTML-03: an exact result, an
# estimate, a result over a sample, a limited result (a proven lower bound) and
# a measure that was not computed. A rule that is only a candidate is a status.
EXACT = "exact"
ESTIMATED = "estimated"
SAMPLE = "sample"
AT_LEAST = "at_least"
NOT_COMPUTED = "not_computed"
# A count of the distinct values told apart by a 128-bit fingerprint.
FINGERPRINT = "fingerprint"

ACCURACY_WORDS = {
    EXACT: N_("exact"),
    ESTIMATED: N_("estimated"),
    SAMPLE: N_("sample"),
    AT_LEAST: N_("at least"),
    NOT_COMPUTED: N_("not computed"),
    FINGERPRINT: N_("fingerprint"),
}
ACCURACY_TITLES = {
    EXACT: N_("Counted on every value of the file"),
    ESTIMATED: N_("Estimated from a sample of the values, with a known error"),
    SAMPLE: N_("Counted on a sample of the distinct values, not on the whole file"),
    AT_LEAST: N_("A scan limit stopped the count: the real figure is at least this"),
    NOT_COMPUTED: N_("Not computed by this scan"),
    FINGERPRINT: N_("Counted on every value of the file; two different values are taken for one only if their 128-bit fingerprints collide, which is as unlikely as 2^-128 for a pair"),
}
# Accuracy of an observation (``Observation.accuracy``) as a report kind.
OBSERVATION_ACCURACY = {"exact": EXACT, "lower_bound": AT_LEAST, "sample": SAMPLE}

STATUS_WORDS = {
    "confirmed_issue": N_("Confirmed issue"),
    "candidate_anomaly": N_("Candidate anomaly"),
    "informational": N_("Remark"),
}
STATUS_TITLES = {
    "confirmed_issue": N_("A defect of the source by its structure"),
    "candidate_anomaly": N_("Worth a look: a rule cannot confirm it is an error"),
    "informational": N_("A finding that may be perfectly valid"),
}
# CSS class of the status marker (shape and text carry it too, never the color
# alone).
STATUS_CLASSES = {
    "confirmed_issue": "warn",
    "candidate_anomaly": "cand",
    "informational": "info",
}

# What ``Observation.count`` counts, in the plural.
POPULATION_NOUNS = {
    "value_slots": N_("values"),
    "content_strings": N_("text values"),
    "occurrences": N_("values"),
    "records": N_("records"),
    "distinct_values": N_("distinct values"),
    "groups": N_("groups"),
    "columns": N_("columns"),
}


@dataclass(frozen=True)
class RuleLabel:
    """How the report words one observation rule."""

    title: str
    # Section of the report where the finding is shown in detail.
    anchor: str
    # ``count`` adds the counts of the items; ``fields`` counts the fields.
    headline: str = "count"


RULES: dict[str, RuleLabel] = {
    "excluded_records": RuleLabel(
        N_("Records excluded by the tolerant error policy, not analyzed"), "limits"
    ),
    "ambiguous_header": RuleLabel(N_("Blank or repeated column names"), "columns"),
    "duplicate_rows": RuleLabel(
        N_("Duplicate rows beyond their first occurrence"), "overview"
    ),
    "mixed_types": RuleLabel(N_("Values outside the closest type of a mixed column"), "columns"),
    "type_outliers": RuleLabel(N_("Values outside the type of their column"), "columns"),
    "ambiguous_dates": RuleLabel(
        N_("Date values matching more than one day-month order"), "dates"
    ),
    "variant_groups": RuleLabel(
        N_("Values written in several ways that normalization compares as equal"),
        "transformations",
    ),
    "minority_pattern": RuleLabel(
        N_("Rare patterns among otherwise uniform values"), "patterns"
    ),
    "minority_length": RuleLabel(
        N_("Rare lengths among otherwise uniform values"), "patterns"
    ),
    "missing_values": RuleLabel(N_("Missing values"), "columns"),
    "empty_column": RuleLabel(
        N_("Columns without any present values"), "columns", headline="fields"
    ),
    "constant_column": RuleLabel(
        N_("Columns with one distinct value"), "columns", headline="fields"
    ),
    "trimmed_cells": RuleLabel(
        N_("Cells changed by trimming surrounding whitespace"), "transformations"
    ),
    "collapsed_whitespace": RuleLabel(
        N_("Cells changed by collapsing repeated internal whitespace"), "transformations"
    ),
}


def rule_label(rule: str) -> RuleLabel:
    """The label of a rule; a rule of a later version of the rules is shown by
    its name rather than hidden."""
    known = RULES.get(rule)
    if known is not None:
        return RuleLabel(gettext(known.title), known.anchor, known.headline)
    return RuleLabel(rule.replace("_", " ").capitalize(), "observations")


def observation_kind(observation: Observation) -> str:
    """The report's accuracy kind of one observation."""
    return OBSERVATION_ACCURACY[observation.accuracy]


# Plain names of the scan measures a limit can stop (design 8 and 11).
MEASURE_LABELS = {
    "structure.paths": N_("Paths"),
    "records.duplicates.count": N_("Duplicate records"),
    "records.sample": N_("Row sample"),
    "values.cardinality": N_("Distinct values"),
    "values.frequencies": N_("Value frequencies"),
    "values.samples": N_("Sample of values"),
    "values.samples.long_texts": N_("Sample of long texts"),
    "values.samples.by_length": N_("Samples by length"),
    "numeric.median": N_("Median"),
    "normalization.variant_groups": N_("Variant groups"),
    "normalization.stages.raw.cardinality": N_("Distinct raw values"),
    "normalization.stages.nfc.cardinality": N_("Distinct after Unicode composition"),
    "normalization.stages.trim.cardinality": N_("Distinct after trimming"),
    "normalization.stages.collapse_whitespace.cardinality": (
        N_("Distinct after whitespace collapsing")
    ),
    "normalization.stages.casefold.cardinality": N_("Distinct after case folding"),
    "normalization.stages.strip_accents.cardinality": N_("Distinct after accent removal"),
    "derived.patterns": N_("Inferred patterns"),
    "records.sample.fields": N_("Fields of the row sample"),
    "structure.depth_truncated_observations": N_("Observations deeper than the limit"),
}
# Settings behind each limit reason.
REASON_SETTINGS = {
    "distinct_limit": "scan.limits.max_distinct_per_field",
    "global_budget": "scan.limits.max_tracked_values",
    "value_too_long": "scan.limits.max_stored_value_length",
    "record_budget": "scan.limits.max_tracked_records",
    "field_limit": "scan.limits.max_fields",
    "memory_budget": "scan.limits.max_sample_memory",
    "max_patterns": "scan.pattern_inference.max_patterns",
    "max_values": "scan.pattern_inference.max_values",
    "max_families": "scan.pattern_inference.max_families",
    "max_patterns_per_family": "scan.pattern_inference.max_patterns_per_family",
    "max_fields": "scan.limits.max_fields",
    "max_depth": "scan.limits.max_depth",
    "max_length_strata": "scan.limits.max_length_strata",
    "inference_error": "scan.pattern_inference.enabled",
}
# The settings of a reason whose name another measure shares: `max_depth` limits the
# structure of the JSON at `structure.depth_truncated_observations` and the tree of
# the patterns at `derived.patterns`.
MEASURE_REASON_SETTINGS = {
    ("derived.patterns", "max_depth"): "scan.pattern_inference.max_depth",
}
# Reasons that are not a setting to raise.
REASON_NOTES = {
    "exposure": N_("Values withheld by the exposure setting of a sensitive column"),
}

# Why the inference of patterns gave a field none (``FieldPatterns.reason``, the
# deciding reason of its eligibility).
PATTERN_REASONS = {
    "exposure": N_("The values of this column are masked or hidden"),
    "booleans_only": N_("The values are booleans"),
    "structures_only": N_("The values are objects or arrays"),
    "samples_withheld": N_("The sample of values was withheld"),
    "long_texts_only": N_("The values are long texts, kept as a preview only"),
    "no_values": N_("The column has no usable value"),
    "too_few_distinct": N_("Too few distinct values to infer a pattern"),
    "many_fixed_lengths": N_("The values take too many forms of fixed length for patterns"),
    "small_integers": N_("Small whole numbers read as counts or measures, not codes"),
    "decimal_numbers": N_("Decimal numbers are described by their statistics, not patterns"),
    "no_structural_marks": N_("Plain words without digits or separators"),
    "few_distinct": N_("Too few distinct values for patterns to say more than the values"),
    "semantic_detector": N_("A detector already says what the values are"),
    "inference_error": N_("The inference failed for this column"),
}

# Where a cell of the row sample comes from (``SampleRow.origins``).
ORIGIN_WORDS = {
    "start": N_("Start"),
    "middle": N_("Sampled"),
    "end": N_("End"),
}

# The analyses of the second pass (design 20), in words.
ANALYSIS_LABELS = {
    "numeric_histogram": N_("Histogram and exact quantiles"),
    "length_distribution": N_("Length distribution"),
    "exact_frequencies": N_("Exact frequencies"),
    "exact_distinct": N_("Exact distinct count"),
    "analytical_distinct": N_("Exact distinct count after normalization"),
    "pattern_validation": N_("Pattern validation"),
    "temporal_distribution": N_("Distribution over time"),
    "measure_extraction": N_("Numbers of the values with a unit"),
    "residual_values": N_("Values left out by patterns and detectors"),
    "duplicates_report": N_("Repeated values"),
    "pearson_correlation": N_("Correlation between two columns"),
    "category_crosstab": N_("Category against a feature of a column"),
    "category_stats": N_("Numbers of a column by category"),
    "date_stats": N_("Numbers of a column by part of a date"),
    "grouped_temporal_distribution": N_("Dates over time by category"),
    "numeric_shape": N_("Shape of the numbers"),
    "datetime_parts": N_("Parts of the dates"),
    "position_drift": N_("A column along the file"),
    "missing_matrix": N_("Columns missing together"),
    "missing_patterns": N_("Combinations of missing values"),
    "date_order": N_("Order of two dates"),
    "date_delta": N_("Elapsed duration between two dates"),
    "array_profile": N_("Lengths of the arrays"),
    "structure_variants": N_("Sets of keys of the objects"),
    "text_profile": N_("Words, lines and digits of the texts"),
    "character_profile": N_("Characters of the values"),
    "fingerprint_distinct": N_("Distinct long texts by fingerprint"),
    "sensitive_forms": N_("Masks and classes of a sensitive column"),
    "duplicate_rows_count": N_("Extra copies of whole rows"),
    "missing_id_copies": N_("Extra copies of the rows without an ID"),
}
# The names of the days of the week, by the value of a part.
WEEKDAYS = (N_("Monday"), N_("Tuesday"), N_("Wednesday"), N_("Thursday"), N_("Friday"), N_("Saturday"), N_("Sunday"))
# The features of a column that a table reads (design 20.13), as a noun phrase.
FEATURE_WORDS = {
    "pattern": N_("pattern"),
    "length": N_("length"),
    "prefix": N_("prefix"),
    "value": N_("value"),
}
# The word for a bias-corrected Cramér's V below each limit; above the last, "strong".
STRENGTH_LIMITS = ((0.10, N_("negligible")), (0.30, N_("weak")), (0.50, N_("moderate")))
# Closed labels for DatasetRelations codes (contract docs/dev/report/relationships.md).
RELATION_KIND_LABELS = {
    "equivalence": N_("1-1 equivalence"),
    "functional_dependency": N_("Functional dependency"),
    "near_functional": N_("Near-functional"),
    "association": N_("Association"),
}
RELATION_TIER_LABELS = {
    "primary": N_("Primary"),
    "secondary": N_("Secondary"),
}
TIER_REASON_LABELS = {
    "redundant_feature": N_("Redundant feature"),
    "redundant_mirror": N_("Mirror direction"),
    "equivalent_member": N_("Equivalent column"),
    "transitive_relation": N_("Transitive via intermediate"),
    "low_lift": N_("Low lift (< 2 pp)"),
    "unstable_no_rule": N_("Unstable (no rule)"),
    "undefined_score": N_("Undefined score"),
}
RELATION_STRENGTH_LABELS = {
    "negligible": N_("Negligible"),
    "weak": N_("Weak"),
    "moderate": N_("Moderate"),
    "strong": N_("Strong"),
    "unstable": N_("Unstable"),
}
EXPLORATION_SCOPE_LABELS = {
    "interior_rows": N_("the sampled rows of the interior"),
    "all_rows": N_("every row"),
}
PROVIDED_RULE_STATUS_LABELS = {
    "holds": N_("Holds"),
    "violated": N_("Violated"),
    "no_rows": N_("No matching rows"),
    "unknown_category": N_("Unknown category"),
    "unknown_class": N_("Unknown class"),
}
# Why an association has no score (``TableAssociation.reason``), in words.
# The period a count of dates is made by (``PeriodCounts.granularity``), as the noun that follows "per".
GRANULARITY_WORDS = {"day": N_("day"), "month": N_("month"), "year": N_("year")}
TABLE_REASONS = {
    "too_few_rows": N_("too few rows are classified in both columns"),
    "single_category": N_("only one category has rows"),
    "single_class": N_("only one class has rows"),
}
# Why the skewness of the numbers is undefined (``ShapeMoments.reason``), in words.
SHAPE_REASONS = {
    "no_variance": N_("all the numbers are equal"),
    "too_few_values": N_("fewer than 3 numbers"),
    "not_representable": N_("a number is beyond float64"),
}
# Why the categories explain no share of a number (``StatsAssociation.reason``), in words.
STATS_REASONS = {
    "too_few_rows": N_("too few rows have a category and a number"),
    "single_category": N_("only one category has rows"),
    "no_variance": N_("the number does not vary"),
}
# Why a correlation has no coefficient (``PearsonResult.reason``), in words.
PEARSON_REASONS = {
    "insufficient_pairs": N_("too few rows have a number in both columns"),
    "zero_variance_first": N_("the first column does not vary over the common rows"),
    "zero_variance_second": N_("the second column does not vary over the common rows"),
}
# How a second pass ended for a Report (``analyses.outcome``), and who decided it.
OUTCOME_WORDS = {
    "ran": N_("The second pass computed analyses."),
    "reused": N_("The stored results of an earlier second pass were enough."),
    "nothing_selected": N_("The planner found nothing worth adding."),
    "disabled": N_("The second pass is turned off (deep.mode is off)."),
    "unavailable": N_("Some analyses could not be computed because the source was not read."),
    "failed": N_("The second pass failed, so the report goes without it."),
}
MODE_WORDS = {
    "auto": N_("Automatic: the planner chose what is useful and cheap."),
    "forced": N_("Forced: every applicable analysis the budget holds."),
    "off": N_("Off."),
}
# Why an analysis of the second pass is not complete (``AnalysisResult.reason``).
DEEP_REASONS = {
    "source_not_read": N_("this report was built from a scan document, which reads no source"),
    "source_unavailable": N_("the source of the scan document was not found beside it"),
    "memory_budget": N_("the exact set did not fit in the memory the plan gave it"),
    "scan_mismatch": N_("the second pass found other counts than the scan, so it kept no result"),
    "analysis_error": N_("the analysis failed"),
    "unrepresentable": N_("a value could not be represented"),
    "not_available": N_("no executor in this version"),
}


# The general categories of Unicode, as the character map names them.
# The scripts of the letters, by the first word of the Unicode name of a character; the others print
# in title case as they are.
SCRIPT_NAMES = {
    "LATIN": N_("Latin"),
    "GREEK": N_("Greek"),
    "CYRILLIC": N_("Cyrillic"),
    "ARABIC": N_("Arabic"),
    "HEBREW": N_("Hebrew"),
    "ARMENIAN": N_("Armenian"),
    "GEORGIAN": N_("Georgian"),
    "DEVANAGARI": N_("Devanagari"),
    "BENGALI": N_("Bengali"),
    "TAMIL": N_("Tamil"),
    "THAI": N_("Thai"),
    "HANGUL": N_("Hangul"),
    "HIRAGANA": N_("Hiragana"),
    "KATAKANA": N_("Katakana"),
    "CJK": N_("Cjk"),
    "ETHIOPIC": N_("Ethiopic"),
    "KHMER": N_("Khmer"),
    "LAO": N_("Lao"),
    "TIBETAN": N_("Tibetan"),
    "MONGOLIAN": N_("Mongolian"),
    "COPTIC": N_("Coptic"),
    "RUNIC": N_("Runic"),
}

CHARACTER_CATEGORIES = {
    "Lu": N_("Uppercase letters"),
    "Ll": N_("Lowercase letters"),
    "Lt": N_("Titlecase letters"),
    "Lm": N_("Modifier letters"),
    "Lo": N_("Other letters"),
    "Mn": N_("Nonspacing marks"),
    "Mc": N_("Spacing marks"),
    "Me": N_("Enclosing marks"),
    "Nd": N_("Decimal digits"),
    "Nl": N_("Letter numbers"),
    "No": N_("Other numbers"),
    "Pc": N_("Connector punctuation"),
    "Pd": N_("Dashes"),
    "Ps": N_("Opening brackets"),
    "Pe": N_("Closing brackets"),
    "Pi": N_("Opening quotes"),
    "Pf": N_("Closing quotes"),
    "Po": N_("Other punctuation"),
    "Sm": N_("Math symbols"),
    "Sc": N_("Currency symbols"),
    "Sk": N_("Modifier symbols"),
    "So": N_("Other symbols"),
    "Zs": N_("Spaces"),
    "Zl": N_("Line separators"),
    "Zp": N_("Paragraph separators"),
    "Cc": N_("Control characters"),
    "Cf": N_("Format characters"),
    "Cs": N_("Surrogates"),
    "Co": N_("Private use"),
    "Cn": N_("Unassigned"),
}
# Why a column has no character map.
CHARACTER_REASONS = {
    "disabled": N_("Its values are masked or hidden, so their characters are not listed."),
    "samples_withheld": N_("The scan withheld some of its values, so it cannot map their characters."),
    "no_values": N_("The column has no text value."),
    "failed": N_("The scan could not map its characters."),
}


# The words of the classification (contract docs/dev/report/summary-table.md 3.3):
# the Scan carries the codes, the Report the words.
FAMILY_LABELS = {
    "identifier": N_("Identifier"),
    "categorical": N_("Categorical"),
    "numeric": N_("Numeric"),
    "temporal": N_("Temporal"),
    "contact": N_("Contact"),
    "geographic": N_("Geographic"),
    "web_network": N_("Web / Network"),
    "text": N_("Text"),
    "other": N_("Other"),
}
# By ``family/type``. The five lengths of a Text read as their own words under
# the family Text; ``text/text`` is a Text whose length is not determined.
TYPE_LABELS = {
    "identifier/id": N_("ID"),
    "identifier/unique_id": N_("Unique ID"),
    "categorical/enum": N_("Enum"),
    "categorical/boolean": N_("Boolean"),
    "categorical/constant": N_("Constant"),
    "numeric/integer": N_("Integer"),
    "numeric/number": N_("Number"),
    "numeric/currency": N_("Currency"),
    "numeric/percentage": N_("Percentage"),
    "numeric/quantity": N_("Quantity"),
    "temporal/date": N_("Date"),
    "temporal/datetime": N_("Datetime"),
    "temporal/time": N_("Time"),
    "contact/email": N_("Email"),
    "contact/phone": N_("Phone"),
    "geographic/postal_code": N_("Postal code"),
    "web_network/url": N_("URL"),
    "web_network/ip_address": N_("IP address"),
    "web_network/uuid": N_("UUID"),
    "text/text_very_short": N_("Very short string"),
    "text/text_short": N_("Short string"),
    "text/text_medium": N_("Medium string"),
    "text/text_long": N_("Long string"),
    "text/text_very_long": N_("Very long string"),
    "text/text": N_("Text"),
    "other/mixed": N_("Mixed"),
    "other/empty": N_("Empty"),
    "other/unknown": N_("Unknown"),
}
# The technical type a column is read as (``ColumnSummary.type``), before its family.
TECHNICAL_TYPE_WORDS = {
    "text": N_("Text"),
    "mixed": N_("Mixed"),
    "integer": N_("Integer"),
    "number": N_("Number"),
    "boolean": N_("Boolean"),
    "date": N_("Date"),
    "empty": N_("Empty"),
    "complex": N_("Complex"),
}
# What the table of dates and the table of strings say of a column (``status`` of its profile).
PROFILE_STATUS_WORDS = {
    "valid": N_("valid"),
    "multiple_formats": N_("multiple formats"),
    "ambiguous": N_("ambiguous"),
    "invalid": N_("invalid"),
    "mixed": N_("mixed"),
    "very_short": N_("very short"),
    "short": N_("short"),
    "medium": N_("medium"),
    "long": N_("long"),
    "very_long": N_("very long"),
}
# The states of a classification, as a reader reads them.
STATE_LABELS = {
    "established": N_("Established"),
    "candidate": N_("Candidate"),
    "undetermined": N_("Undetermined"),
}


def type_label(family: str, type_: str) -> str:
    """The name of a type alone: ``Unique ID``, ``Short``, ``Mixed``."""
    return gettext(TYPE_LABELS[f"{family}/{type_}"])


def family_type_label(family: str, type_: str) -> str:
    """The name of a type with its family where the type alone is not enough:
    ``Unique ID``, ``Text / Short``, ``Other / Mixed``."""
    name = type_label(family, type_)
    family_name = gettext(FAMILY_LABELS[family])
    if family in ("text", "other") and name != family_name:
        return f"{family_name} / {name}"
    return name


# The words of the findings (contract summary-table.md 6): the Scan and the catalogue
# carry codes, the Report the words. The five states of an evaluation are the
# wording of decision 6; ``detected`` has no label of its own, the count with the
# finding's name says it. The dash is not used in Errors and Issues.
ASSESSMENT_LABELS = {
    "none_detected": N_("None detected"),
    "not_assessed": N_("Not assessed"),
    "partial": N_("Partially assessed"),
    "not_applicable": N_("Not applicable"),
    "failed": N_("Assessment failed"),
}
ASSESSMENT_TITLES = {
    "none_detected": N_("The check ran on every eligible value and found nothing"),
    "not_assessed": N_("The check was turned off or has not run"),
    "partial": N_("The check covered only part of the eligible values"),
    "not_applicable": N_("The check has no meaning for this column"),
    "failed": N_("The check raised a diagnostic, so nothing is known"),
}

# What a finding counts, singular and plural.
UNIT_NOUNS = {
    "occurrences": NP_("occurrence", "occurrences"),
    "distinct_values": NP_("distinct value", "distinct values"),
    "categories": NP_("category", "categories"),
    "patterns": NP_("pattern", "patterns"),
    "groups": NP_("group", "groups"),
    "positions": NP_("position", "positions"),
    "records": NP_("record", "records"),
    "formats": NP_("format", "formats"),
}
# What each denominator is, to read a share ("of 100 positions").
POPULATION_PHRASES = {
    "positions": NP_("position", "positions"),
    "present_values": NP_("present value", "present values"),
    "content_strings": NP_("text value", "text values"),
    "occurrences": NP_("occurrence", "occurrences"),
    "distinct_values": NP_("distinct value", "distinct values"),
    "groups": NP_("group", "groups"),
    "records": NP_("record", "records"),
    "eligible_values": NP_("eligible value", "eligible values"),
}
# The name of a finding by the unit its count is in: the label follows the metric
# the Scan really has (``N - D`` repetitions are not duplicated groups, CA-15).
FINDING_NOUNS: dict[str, dict[str, tuple[str, str]]] = {
    "temporal.invalid_calendar": {
        "occurrences": NP_("invalid date", "invalid dates"),
    },
    "semantic.invalid": {"occurrences": NP_("invalid value", "invalid values")},
    "type.outside_family": {
        "occurrences": NP_(
            "value outside the type of the column",
            "values outside the type of the column",
        ),
    },
    "temporal.ambiguous_date": {
        "occurrences": NP_("ambiguous date", "ambiguous dates"),
    },
    "number.ambiguous": {"occurrences": NP_("ambiguous number", "ambiguous numbers")},
    "categorical.case_variants": {
        "groups": NP_("spelling-variant group", "spelling-variant groups"),
    },
    "pattern.minority": {
        "distinct_values": NP_(
            "distinct value in a minority pattern",
            "distinct values in minority patterns",
        ),
        "patterns": NP_("minority pattern", "minority patterns"),
    },
    "length.minority": {
        "occurrences": NP_("value of a minority length", "values of a minority length"),
    },
    "type.mixed": {
        "occurrences": NP_(
            "value outside the closest type",
            "values outside the closest type",
        ),
    },
    "identifier.repetition": {
        "occurrences": NP_(
            "repetition beyond the first",
            "repetitions beyond the first",
        ),
        "groups": NP_("repeated identifier", "repeated identifiers"),
    },
    "text.surrounding_whitespace": {
        "occurrences": NP_(
            "value with surrounding whitespace",
            "values with surrounding whitespace",
        ),
    },
    "text.repeated_whitespace": {
        "occurrences": NP_(
            "value with repeated whitespace",
            "values with repeated whitespace",
        ),
    },
    "presence.empty_column": {"positions": NP_("empty position", "empty positions")},
    "values.constant_column": {
        "positions": NP_("position with the one value", "positions with the one value"),
    },
}


def plural(count: int, one: str, many: str) -> str:
    """``count`` with the noun that agrees with its real quantity: ``1 group``,
    ``0 groups``, ``1,200 groups``. Integers are never rounded."""
    return f"{num(count)} {ngettext(one, many, count)}"


def finding_label(code: str, count: int, unit: str) -> str:
    """A count with the name of its finding: ``3 spelling-variant groups``. A code or
    a unit without a name of its own is worded by its unit alone, never hidden."""
    one, many = FINDING_NOUNS.get(code, {}).get(unit) or UNIT_NOUNS[unit]
    return plural(count, one, many)


def population_phrase(kind: str, size: int) -> str:
    """What a share is out of: ``100 positions``."""
    one, many = POPULATION_PHRASES[kind]
    return plural(size, one, many)


# Overview (contract 7.1): the nouns of a profile. Facts only: a detector type is
# "shaped" like its kind, never said to be one.
OVERVIEW_NUMERIC = {
    "integer": N_("Whole numbers"),
    "number": N_("Numbers"),
    "currency": N_("Amounts with a currency marker"),
    "percentage": N_("Percentages"),
    "quantity": N_("Quantities with a unit"),
}
OVERVIEW_TEMPORAL = {
    "date": N_("Dates"),
    "datetime": N_("Date-times"),
    "time": N_("Times"),
}
OVERVIEW_KINDS = {
    "date": N_("Dates"),
    "datetime_naive": N_("Date-times without a time zone"),
    "datetime_aware": N_("Date-times with a time zone"),
    "time": N_("Times"),
}
OVERVIEW_SHAPED = {
    "email": N_("Email-shaped values"),
    "phone": N_("Phone-shaped values"),
    "postal_code": N_("Postal-code-shaped values"),
    "url": N_("URL-shaped values"),
    "ip_address": N_("IP-address-shaped values"),
    "uuid": N_("UUID-shaped values"),
}
# The nouns of the Text types are their labels in the Type column (E-035): "long text"
# names a value beyond the stored-value limit, never a length type.
OVERVIEW_TEXT = {
    code: TYPE_LABELS[f"text/{code}"]
    for code in (
        "text_very_short",
        "text_short",
        "text_medium",
        "text_long",
        "text_very_long",
    )
}
# The kinds of value that a mixed column holds, as one word each.
OVERVIEW_COMPOSITION = {
    "integer": N_("numeric"),
    "number": N_("numeric"),
    "boolean": N_("boolean"),
    "date": N_("date"),
    "text": N_("text"),
}


def format_number(number: float) -> str:
    """Keep ordinary values readable and compact only genuinely large magnitudes.
    An integer is always written with all its digits (F06); only a float, which
    already is an approximation, is shortened."""
    if isinstance(number, int):
        return num(number)
    if abs(number) > 10**10:
        return num(number, ".4e")
    return num_text(f"{number:,.4f}".rstrip("0").rstrip("."))


# Details (contract 7.2): the names of the complementary measures and the notes on
# the examples. A measure that lists a format, a key or a representation is named
# by that text.
DETAILS_MEASURES = {
    "mean": N_("Mean"),
    "minimum_length": N_("Shortest value, in characters"),
    "maximum_length": N_("Longest value, in characters"),
    "mean_length": N_("Mean length, in characters"),
    "fixed_length": N_("Fixed length, in characters"),
    "matched_percent": N_("Share recognized by the detector"),
    "resolved_order": N_("Day and month order"),
}
DETAILS_NOTES = {
    "hidden": N_("The values are withheld by the exposure setting of the column."),
    "masked": (
        N_("The values are masked by the exposure setting of the column; equal masks "
        "are merged and are not distinct original values.")
    ),
    "none": N_("No value is listed."),
    "sample": N_("A sample of the values; the list is not exhaustive."),
}


# The Columns table (contract summary-table.md 7.3). ``detected`` has no label in the
# cells (the findings are written out); the filter of a list needs a word for it.
LIST_STATE_LABELS = {"detected": N_("Detected"), **ASSESSMENT_LABELS}
LIST_STATE_TITLES = {
    "detected": N_("The checks found something"),
    **ASSESSMENT_TITLES,
}
# The checks of a list that found something but did not look everywhere: "2 checks
# partially assessed". Keyed by the evaluation state of the check.
CAVEAT_STATES = {
    "partial": NP_("{count} check partially assessed", "{count} checks partially assessed"),
    "not_assessed": NP_("{count} check not assessed", "{count} checks not assessed"),
    "failed": NP_("{count} check failed", "{count} checks failed"),
}
# The details of the Findings table (contract summary-table.md 22): titles, orders and
# notes by code. The formats listed come from the data; the words are these.
DATES_TITLE = N_("Ambiguous dates")
DATES_CANDIDATES = N_("Formats that fit the same values")
DATES_READINGS = N_("Other values, by day-month order")
DATES_FORMATS = N_("Formats read without doubt")
DATES_ORDERS = {"DMY": N_("Day first (DD/MM)"), "MDY": N_("Month first (MM/DD)")}
DATES_UNRESOLVED = N_("No order was chosen: these values stay ambiguous.")
PATTERNS_TITLE = N_("Minority patterns")
PATTERNS_DOMINANT = N_("Dominant pattern")
PATTERNS_MINORITY = N_("Patterns that few distinct values share")
PATTERNS_SAMPLE_POPULATION = N_("The patterns were inferred on a sample of the distinct values.")
PATTERNS_SAMPLE_EXAMPLES = N_("Examples are values of a sample, not every value of a pattern.")
PATTERNS_NO_EXAMPLES = N_("The scan kept no example of these patterns.")
LENGTHS_TITLE = N_("Minority lengths")
LENGTHS_DOMINANT = N_("Dominant length")
LENGTHS_MINORITY = N_("Lengths that few texts have")
LENGTHS_UNIT = NP_("character", "characters")
LENGTHS_ANALYTICAL = N_("Lengths count the characters of the text after normalization.")
LENGTHS_NO_EXAMPLES = N_("The scan kept no text of these lengths.")
# The cases the scan keeps for a rule (scan design 18.15): all of their distinct texts, or a
# bounded selection of them.
CASES_COMPLETE = N_("The scan kept every distinct text of these cases.")
CASES_SAMPLE = N_("Examples are texts of these cases chosen by the scan; there may be others.")
EXAMPLES_MASKED = N_("Masked values: equal masks are merged.")
EXAMPLES_HIDDEN = N_("Values hidden by the exposure setting of the column.")
# Whitespace is made visible in an example (contract summary-table.md 22.6): the stored value
# is the raw one, these marks are written when the page is rendered.
WHITESPACE_MARKS = {" ": "\u00b7", "\t": "\u2192", "\n": "\u21b5", "\r": "\u21b5"}
WHITESPACE_OTHER_MARK = "\u2423"
WHITESPACE_TITLES = {
    "trimmed_cells": N_("Surrounding whitespace"),
    "collapsed_whitespace": N_("Repeated whitespace"),
}
WHITESPACE_KIND_TITLES = {
    "leading": N_("Whitespace before the text"),
    "trailing": N_("Whitespace after the text"),
    "repeated": N_("Whitespace repeated inside the text"),
}
WHITESPACE_NOTE = N_("Marks show the whitespace: \u00b7 a space, \u2192 a tab, \u21b5 a line break.")
WHITESPACE_NO_EXAMPLES = N_("The scan kept no text of these cases.")
TYPES_TITLE = N_("Mixed types")
TYPES_COMPOSITION = N_("Values by technical type")
TYPES_CLOSEST = N_("Closest type")
TYPES_WORDS = {
    "integer": N_("Integers"),
    "number": N_("Numbers"),
    "date": N_("Dates"),
    "boolean": N_("Booleans"),
    "text": N_("Text"),
}
TYPES_NOTE = N_("Each value is read as the types it can be; a value of another type may be legitimate.")
TYPES_OUTSIDE = NP_(
    "{count} value is outside the closest type.",
    "{count} values are outside the closest type.",
)
TABLE_MORE = N_("more")
TABLE_AT_LEAST = N_("at least")
# By the state of the Details of a column (``shown`` writes no chip).
DETAILS_STATES = {"masked": N_("masked"), "hidden": N_("hidden")}
DETAILS_TITLES = {"shown": N_("Values"), "masked": N_("Masked values"), "hidden": N_("Hidden values")}

# The preview of a finding (lot R9b, contract summary-table.md 18): what the finding is,
# in a sentence that states a fact and never a verdict, and what its reading does not
# say. A code without an entry has no sentence and prints none.
FINDING_NATURES = {
    "temporal.invalid_calendar": (
        N_("Values the date detector reads as a date and rejects: an impossible day or "
        "month, an impossible time or offset, mixed separators or a component of the "
        "wrong width.")
    ),
    "semantic.invalid": (
        N_("Values that do not have the shape or the syntax of the type of the column.")
    ),
    "type.outside_family": (
        N_("Values that are not numbers in a column whose type is a number: a word, a "
        "symbol or a currency code.")
    ),
    "temporal.ambiguous_date": (
        N_("Dates that two configured day and month orders both read as valid.")
    ),
    "number.ambiguous": (
        N_("Numbers whose separators allow more than one reading, such as 1,234.")
    ),
    "categorical.case_variants": (
        N_("Groups of values that differ only by case, accents or spacing.")
    ),
    "pattern.minority": N_("Distinct values written in a pattern that few values share."),
    "length.minority": (
        N_("Values whose length differs from the one that nearly all the values share.")
    ),
    "type.mixed": N_("Values that do not have the closest technical type of the column."),
    "identifier.repetition": (
        N_("Occurrences of an identifier beyond the first one: the values present minus "
        "the distinct values.")
    ),
    "text.surrounding_whitespace": N_("Values with whitespace before or after the text."),
    "text.repeated_whitespace": N_("Values with whitespace repeated inside the text."),
}
FINDING_LIMITS = {
    "temporal.invalid_calendar": (
        N_("The Scan counts the invalid values without splitting them by reason. A date "
        "that passes can still be wrong.")
    ),
    "semantic.invalid": (
        N_("Checks the syntax of the type only. A value of valid syntax can still be "
        "wrong.")
    ),
    "type.outside_family": (
        N_("Says which values are not numbers, not what they should have been.")
    ),
    "temporal.ambiguous_date": (
        N_("An ambiguous date is not wrong. Tabalyst does not guess the order.")
    ),
    "number.ambiguous": N_("An ambiguous number is not wrong. Tabalyst does not guess."),
    "categorical.case_variants": (
        N_("Variants are groups of spellings of one text; they do not prove that the "
        "spellings mean the same thing.")
    ),
    "pattern.minority": N_("A rare pattern is a deviation to inspect, not a constraint."),
    "length.minority": N_("A minority length may be legitimate."),
    "type.mixed": N_("A value of another type may be legitimate."),
    "identifier.repetition": (
        N_("Counts repetitions beyond the first, not the duplicated occurrences nor the "
        "number of identifiers that repeat.")
    ),
    "text.surrounding_whitespace": (
        N_("Whitespace is often invisible and says nothing about what the value means.")
    ),
    "text.repeated_whitespace": (
        N_("Whitespace is often invisible and says nothing about what the value means.")
    ),
}
PREVIEW_DOWNGRADED = (
    N_("Counted as an Issue, not as an Error: the type of the column is not established.")
)
PREVIEW_ACCURACY = {
    "exact": (N_("Exact"), N_("every value the Scan read was counted")),
    "lower_bound": (N_("At least"), N_("a limit or a partial check stopped the count")),
    "sample": (N_("Sample"), N_("counted on a sample of the values")),
    "estimated": (N_("Estimate"), N_("the figure is an estimate")),
    "unavailable": (N_("Unavailable"), N_("no figure can be told")),
}
PREVIEW_EXAMPLES_NOTES = {
    "masked": N_("Masked by the exposure setting of the column; equal masks are merged."),
    "hidden": N_("Withheld by the exposure setting of the column."),
}
PREVIEW_CHECKS_TITLE = N_("Checks that did not look everywhere")
# Why a check did not run or did not cover everything, in words
# (``Assessment.reason``). A reason the table does not know is shown spelled out.
ASSESSMENT_REASONS = {
    "no_check": N_("no check is registered for this finding"),
    "disabled": N_("the check or the detector behind it is turned off"),
    "detector_missing": N_("the detector was not run on this column"),
    "not_temporal": N_("the column is not a date or a time"),
    "not_semantic_type": N_("the column has no type whose syntax can be checked"),
    "not_numeric_type": N_("the column is not a whole number or a number"),
    "not_identifier": N_("the column is not an identifier"),
    "cardinality_not_exact": N_("the count of distinct values is not exact"),
    "observations_unavailable": N_("the scan has no observations"),
    "observations_truncated": N_("the list of observations was cut"),
    "observation_not_listed": N_("the observation is not in the list"),
    "patterns_unavailable": N_("the patterns were not inferred"),
    "patterns_sample": N_("the patterns were inferred on a sample"),
    "too_few_values": N_("there are too few values"),
    "no_dominant_length": N_("no length is shared by nearly all the values"),
    "no_values": N_("the column has no value"),
    "no_text": N_("the column has no text"),
    "stage_disabled": N_("the analytic step behind it is turned off"),
}


def finding_name(code: str, unit: str) -> str:
    """The plural name of a finding without a count (``invalid dates``), for a
    finding whose count is not defined."""
    one, many = FINDING_NOUNS.get(code, {}).get(unit) or UNIT_NOUNS[unit]
    return ngettext(one, many, 2)


def finding_noun(code: str, unit: str, count: int) -> str:
    """The name of a finding that agrees with ``count``, without the number
    (``ambiguous dates``), for a tile that prints the figure apart."""
    one, many = FINDING_NOUNS.get(code, {}).get(unit) or UNIT_NOUNS[unit]
    return ngettext(one, many, count)


def finding_text(item: Finding | FindingRef) -> str:
    """A finding in words with its count: ``3 spelling-variant groups``; a lower
    bound is never worded exact."""
    if item.count is None:
        text = finding_name(item.code, item.unit)
    else:
        text = finding_label(item.code, item.count, item.unit)
    return f"{gettext(TABLE_AT_LEAST)} {text}" if item.accuracy == "lower_bound" else text


# The overview tiles (contract 7.5). A note is a fact about the reading of a signal; the
# target is the section that explains it better than Findings does.
SIGNAL_NOTES = {
    "temporal.invalid_calendar": N_("Dates that do not exist, such as 30 February or 25:00."),
    "semantic.invalid": N_("Values that break the shape or the syntax of the type of the column (email, phone, postal code...)."),
    "type.outside_family": N_("Values that are not numbers in a column of numbers."),
    "temporal.ambiguous_date": (
        N_("Dates that fit two day-month orders, such as 03/04/2024. "
        "Tabalyst does not guess the order.")
    ),
    "number.ambiguous": N_("Numbers whose separators allow more than one reading, such as 1,234."),
    "categorical.case_variants": N_("Groups of values that differ only by case, accents or spacing."),
    "pattern.minority": N_("Distinct values written in a pattern that few values share."),
    "length.minority": N_("Values whose length differs from the one nearly all values share."),
    "type.mixed": N_("Values outside the closest technical type of a mixed column."),
    "identifier.repetition": N_("Repetitions of an identifier beyond its first occurrence."),
    "text.surrounding_whitespace": N_("Values with whitespace before or after the text."),
    "text.repeated_whitespace": N_("Values with whitespace repeated inside the text."),
}
SIGNAL_TARGETS = {
    "temporal.ambiguous_date": "dates",
    "categorical.case_variants": "transformations",
    "text.surrounding_whitespace": "transformations",
    "text.repeated_whitespace": "transformations",
}

# The title and the line under the figure of a signal tile, by finding code.
SIGNAL_TITLES = {
    "temporal.invalid_calendar": (N_("Invalid dates"), N_("Dates that do not exist in the calendar")),
    "semantic.invalid": (N_("Invalid values"), N_("Values failing a validation check")),
    "type.outside_family": (N_("Type mismatches"), N_("Values outside the inferred column type")),
    "temporal.ambiguous_date": (N_("Ambiguous dates"), N_("Values matching multiple date orders")),
    "number.ambiguous": (N_("Ambiguous numbers"), N_("Values that read in more than one way")),
    "categorical.case_variants": (N_("Spelling variants"), N_("Groups of different spellings")),
    "pattern.minority": (N_("Minority patterns"), N_("Distinct values in less-common patterns")),
    "length.minority": (N_("Minority lengths"), N_("Values with less-common lengths")),
    "type.mixed": (N_("Mixed types"), N_("Values outside the closest type")),
    "identifier.repetition": (N_("ID repetitions"), N_("Repetitions beyond the first occurrence")),
    "text.surrounding_whitespace": (
        N_("Surrounding whitespace"),
        N_("Values with leading or trailing whitespace"),
    ),
    "text.repeated_whitespace": (N_("Repeated whitespace"), N_("Values with repeated whitespace")),
}
# The class of a signal tile, written before its title so that the colour is never the only cue.
SIGNAL_CLASS_WORDS = {"error": N_("Error"), "issue": N_("Issue"), "information": N_("Info")}


def visible_whitespace(text: str) -> str:
    """``text`` with its whitespace characters written as visible marks."""
    return "".join(
        WHITESPACE_MARKS.get(char, WHITESPACE_OTHER_MARK if char.isspace() else char)
        for char in text
    )


def spoken_whitespace(kind: str, text: str) -> str:
    """What a screen reader says for an example of whitespace, in words."""
    if kind == "leading":
        return plural(
            len(text) - len(text.lstrip()),
            *NP_("leading whitespace character", "leading whitespace characters"),
        )
    if kind == "trailing":
        return plural(
            len(text) - len(text.rstrip()),
            *NP_("trailing whitespace character", "trailing whitespace characters"),
        )
    return gettext("whitespace repeated inside the text")


# The column page (contract column-page.md). Words by code, like the rest of the file.
PAGE_DATE_ORDERS = {"YMD": N_("Year, month, day"), "DMY": N_("Day, month, year"), "MDY": N_("Month, day, year")}
PAGE_NO_EXAMPLE = N_("The Scan keeps no value for this finding.")
# Title and lead of the Shape block, by the technical type of the column; the side bar uses the
# first word group of the key.
PAGE_SHAPE = {
    "number": (
        N_("Numbers"),
        N_("Shape of the numbers"),
        N_("The range and the shape of the values, from the Scan and from the second pass."),
    ),
    "date": (
        N_("Dates"),
        N_("Dates"),
        (
            N_("How the dates are written and spread over time. An ambiguous date is not wrong; "
            "Tabalyst does not guess its order.")
        ),
    ),
    "text": (
        N_("Text"),
        N_("Text"),
        N_("Lengths and characters of the values, from the Scan and from the second pass."),
    ),
    "other": (
        N_("Distribution"),
        N_("Distribution"),
        N_("What the second pass found in the values of this column."),
    ),
}
# The technical types that share a Shape block.
PAGE_SHAPE_KIND = {"integer": "number", "number": "number", "date": "date", "text": "text"}


# The lead of the list of values by how the Scan chose them and whether the count of the
# distinct values is known: a whole sentence each, since the words around a figure belong
# to the sentence.
VALUES_LEADS = {
    ("diverse_sample", True): N_(
        "{shown} of the {stored} distinct values the Scan stored (a diverse sample out of "
        "{total}). Each count is the exact frequency of that value in the column."
    ),
    ("diverse_sample", False): N_(
        "{shown} of the {stored} distinct values the Scan stored (a diverse sample out of "
        "a limited number of). Each count is the exact frequency of that value in the column."
    ),
    ("random_sample", True): N_(
        "{shown} of the {stored} distinct values the Scan stored (a random sample out of "
        "{total}). Each count is the exact frequency of that value in the column."
    ),
    ("random_sample", False): N_(
        "{shown} of the {stored} distinct values the Scan stored (a random sample out of "
        "a limited number of). Each count is the exact frequency of that value in the column."
    ),
}


def values_lead(shown: int, stored: int, selection: str, distinct: int | None) -> str:
    """What the list of the Values block is: every distinct value, or the part of a sample
    the page lists. Every count is exact whatever the list."""
    if selection == "complete":
        return gettext(
            "Every distinct value of the column, most frequent first, each with its exact count."
        )
    # A selection that a later version of the Scan names is spelled out, never hidden.
    lead = VALUES_LEADS.get((selection, distinct is not None))
    sentence = (
        gettext(lead)
        if lead is not None
        else gettext(
            "{shown} of the {stored} distinct values the Scan stored (a {kind} out of {total}). "
            "Each count is the exact frequency of that value in the column."
        )
    )
    return sentence.format(
        shown=num(shown),
        stored=num(stored),
        kind=selection.replace("_", " "),
        total=gettext("a limited number of") if distinct is None else num(distinct),
    )


# Identifier uniqueness (contract identifier-uniqueness.md 8): the JSON holds codes, these are
# the words. The five cases of the specification 11.2 are keyed ``identifier_uniqueness.*``.
UNIQUENESS_CASES = {
    "A": "identifier_uniqueness.raw_unique",
    "B": "identifier_uniqueness.unique_after_row_deduplication",
    "C": "identifier_uniqueness.repeated_between_distinct_records",
    "D": "identifier_uniqueness.not_assessed",
    "E": "identifier_uniqueness.missing_ids",
}
UNIQUENESS_TITLES = {
    "identifier_uniqueness.raw_unique": N_("Unique ID"),
    "identifier_uniqueness.unique_after_row_deduplication": N_("Unique after row deduplication"),
    "identifier_uniqueness.repeated_between_distinct_records": N_("ID repetitions"),
    "identifier_uniqueness.not_assessed": N_("Uniqueness not fully assessed"),
    "identifier_uniqueness.missing_ids": N_("Missing IDs"),
}
UNIQUENESS_STATUS_WORDS = {
    "complete": N_("Complete"),
    "limited": N_("Limited"),
    "not_assessed": N_("Not assessed"),
    "failed": N_("Contradictory"),
}
UNIQUENESS_REASONS = {
    "missing_ids": N_("Some records have no ID, so the repetitions among distinct rows cannot be counted."),
    "missing_ids_counted": N_("Records without an ID remain among the distinct rows, so no ID is strictly unique."),
    "too_few_records": N_("The dataset has fewer than two records."),
    "too_few_distinct_records": N_("Fewer than two distinct rows: a conclusion needs at least two."),
    "scope_partial": N_("The Scan did not cover every record, so the figures are not a conclusion."),
    "distinct_estimated": N_("The distinct IDs are only estimated or limited."),
    "distinct_not_exact": N_("The exact distinct count is of the original values, and a normalization changed some of them."),
    "distinct_unavailable": N_("The number of distinct IDs was not computed."),
    "duplicates_limited": N_("The duplicate rows were counted only up to a limit, and no complete Dedup report proves the rest."),
    "duplicates_disabled": N_("Duplicate row comparison is disabled, and no complete Dedup report proves the copies."),
    "inconsistent_measures": N_("The measures contradict each other; no figure is drawn from them."),
    "evidence_conflict": N_("Two exact sources disagree; no figure is drawn from them."),
    "computation_error": N_("The rule could not run on this column."),
}
UNIQUENESS_PROOF_SOURCES = {
    "scan.records.duplicates": N_("the Scan's comparison of whole records"),
    "dedup.report": N_("a Dedup report"),
    "deep.duplicate_rows_count": N_("the second pass, which counted the copies with the engine of Dedup"),
}
UNIQUENESS_MISSING_SOURCES = {
    "deep.missing_id_copies": N_("the second pass, which counted the copies of the rows without an ID"),
}
UNIQUENESS_CARDINALITY_SOURCES = {
    "scan.values.cardinality": N_("the Scan"),
    "deep.exact_distinct": N_("the second pass"),
    "deep.analytical_distinct": N_("the second pass, which counted the values after NFC, trim and whitespace"),
}
UNIQUENESS_ORIGINS = {"colocated": N_("found beside the source"), "explicit": N_("given with --dedup-report")}
UNIQUENESS_REJECTIONS = {
    "dedup_unreadable": N_("not readable as a Dedup report of a supported format"),
    "dedup_not_complete": N_("the Dedup run is not complete"),
    "dedup_source_mismatch": N_("it describes another file (different SHA-256)"),
    "dedup_not_csv": N_("the source is not a single CSV dataset"),
    "dedup_dialect_mismatch": N_("its delimiter or encoding differs from the Scan's"),
    "dedup_identity_unsupported": N_("its row identity is not supported"),
    "dedup_total_mismatch": N_("its record total differs from the dataset's"),
    "dedup_invariants_broken": N_("its own counts do not add up"),
}
# Near-uniqueness (contract 14): a non-binding reading, always told apart from a unique ID.
UNIQUENESS_NEAR_TITLES = {
    "near_unique": N_("Near-unique"),
    "not_near_unique": N_("Not near-unique"),
    "population_too_small": N_("Too few distinct records to tell"),
}
# Formatted with the constants of the model (``identifier_uniqueness/near_unique.py``).
UNIQUENESS_NEAR_BOUNDS = {
    "relative": N_("one in {divisor} of the distinct records"),
    "root": N_("the square root of the distinct records"),
    "cap": N_("the cap of {cap}"),
}
UNIQUENESS_NEAR_TOO_SMALL = N_("fewer than {minimum}, too few to tell whether they are few.")
UNIQUENESS_NEAR_CAVEAT = (
    N_("This is a statistical reading, not a guarantee: the repetitions stay listed "
    "and the column is not a unique ID.")
)
UNIQUENESS_IDENTITIES = {
    "full_decoded_csv_row_v1": N_("whole decoded CSV rows"),
    "scan_record_v1": N_("whole records (path, native type and raw value)"),
}
UNIQUENESS_ACCURACY = {
    "exact": N_("exact"),
    "lower_bound": N_("at least"),
    "disabled": N_("not computed"),
    "estimated": N_("estimated"),
    "limited": N_("limited"),
}

# Closed labels for DatasetInsightsSummary codes (contract docs/dev/report/insights-section.md).
INSIGHT_FAMILY_LABELS = {
    "measures": N_("Values with a unit"),
    "shape": N_("Shape of the numbers"),
    "parts": N_("Parts of the dates"),
    "residuals": N_("Values left out"),
    "duplicates": N_("Repeated values"),
    "categories": N_("Numbers by category"),
    "drift": N_("Drift along the file"),
    "missing": N_("Missing together"),
    "structure": N_("Structure of the JSON"),
    "texts": N_("Long texts"),
    "forms": N_("Sensitive columns without a value"),
}
INSIGHT_METRIC_LABELS = {
    "missing_record_share": N_("Records with missing values"),
    "variant_share": N_("Non-dominant structure share"),
    "epsilon_squared": N_("Variance explained (ε²)"),
    "eta_squared": N_("Variance explained (η²)"),
    "undefined": N_("Association undefined"),
    "cramers_v": N_("Drift association (Cramér's V)"),
    "outlier_share": N_("Tukey outliers (1.5× IQR)"),
    "residual_share": N_("Largest residual share"),
    "redundant_share": N_("Redundant value share"),
    "unparsed_or_mixed_share": N_("Ambiguous / unparsed share"),
    "invalid_or_ambiguous_share": N_("Invalid / ambiguous dates"),
    "multiline_or_digit_share": N_("Multiline / digit share"),
    "mask_diversity": N_("Non-dominant mask share"),
    "array_variation": N_("Array length / empty variation"),
}


def format_insight_metric(
    metric_code: str,
    metric_value: float,
    count: int,
    secondary_count: int | None,
) -> tuple[str, str]:
    """Format a closed insight summary metric code into ``(value_text, detail_text)``."""
    if metric_code == "undefined":
        value_text = "–"
    elif metric_code == "cramers_v":
        value_text = num(metric_value, ".3f")
    else:
        value_text = num_text(f"{metric_value * 100:.2f}%")

    if secondary_count is None:
        detail_text = num(count)
    else:
        figures = {"secondary": num(secondary_count), "count": num(count)}
        if metric_code in ("epsilon_squared", "eta_squared", "undefined"):
            detail_text = gettext("{secondary} groups · {count} rows").format(**figures)
        elif metric_code == "cramers_v":
            detail_text = (
                gettext("{secondary} missing of {count}")
                if secondary_count > 0
                else gettext("{count} records")
            ).format(**figures)
        elif metric_code == "variant_share":
            detail_text = gettext("{secondary} variants · {count} objects").format(**figures)
        elif metric_code == "mask_diversity":
            detail_text = gettext("{secondary} forms · {count} values").format(**figures)
        elif metric_code == "array_variation":
            detail_text = gettext("{secondary} empty of {count}").format(**figures)
        else:
            detail_text = gettext("{secondary} of {count}").format(**figures)
    return value_text, detail_text


# Data highlights (contract docs/dev/report/understand.md 5): the title of each code
# and its sentence, written from the codes, column ids and parameters of the item.
HIGHLIGHT_TITLES = {
    "record_identifier": N_("Record identifier"),
    "temporal_coverage": N_("Time span"),
    "category_concentration": N_("Dominant values"),
    "equivalent_columns": N_("Equivalent columns"),
    "determined_by": N_("Determined by another column"),
    "main_measure": N_("Main measure"),
    "measure": N_("Measure"),
    "complete_columns": N_("Complete columns"),
    "constant_columns": N_("Constant columns"),
    "empty_columns": N_("Empty columns"),
}
# The mark of a highlight whose figures are not all exact: the kind of its ``acc``
# pill, its word and its title. An estimated median is no lower bound (review U7b).
_HIGHLIGHT_ACCURACY = {
    "lower_bound": {
        "kind": AT_LEAST,
        "word": N_("at least"),
        "title": ACCURACY_TITLES[AT_LEAST],
    },
    "approximate": {
        "kind": ESTIMATED,
        "word": N_("est."),
        "title": N_("Estimated: a figure of this card is not counted one value at a time"),
    },
}
# How a record identifier is told, by the reading of its uniqueness: a whole sentence each.
HIGHLIGHT_KEYS = {
    "raw_unique": N_("{column} identifies each record."),
    "unique_after_row_deduplication": N_(
        "{column} identifies each record once exact duplicate records are set aside."
    ),
    "unique_among_present_ids": N_(
        "{column} identifies each record among the records that have one."
    ),
}
# What a column determines, by the feature of the other column it determines.
HIGHLIGHT_DETERMINES = {
    "value": N_("{column} determines {target} in each of the {count} records examined."),
    "pattern": N_(
        "{column} determines the pattern of {target} in each of the {count} records examined."
    ),
    "length": N_(
        "{column} determines the length of {target} in each of the {count} records examined."
    ),
    "prefix": N_(
        "{column} determines the prefix of {target} in each of the {count} records examined."
    ),
}
# The columns a highlight names before "and N more".
HIGHLIGHT_NAMES = 3


def highlight_accuracy() -> dict[str, dict[str, str]]:
    """The marks of a highlight whose figures are not all exact, in the active language."""
    return {
        code: {**mark, "word": gettext(mark["word"]), "title": gettext(mark["title"])}
        for code, mark in _HIGHLIGHT_ACCURACY.items()
    }


def _code(name: str) -> Markup:
    return Markup("<code>{}</code>").format(name)


def _names(ids: list[str], names: Mapping[str, str]) -> Markup:
    """The columns a highlight names: the first ones as code, then ``N more``, joined by
    commas and a last ``and``."""
    shown = [_code(names.get(column_id, column_id)) for column_id in ids[:HIGHLIGHT_NAMES]]
    more = len(ids) - len(shown)
    if more:
        shown.append(escape(gettext("{count} more").format(count=num(more))))
    return _joined(shown)


def _joined(items: list[Markup]) -> Markup:
    """``a``, ``a and b``, ``a, b and c``."""
    if len(items) == 1:
        return items[0]
    return Markup(gettext("{head} and {last}")).format(
        head=Markup(", ").join(items[:-1]), last=items[-1]
    )


def _share_words(share: float) -> str:
    """A share as ``share_text`` writes it, never 0% or 100% when it is neither."""
    percent = 100 * share
    if 0 < percent < 0.01:
        return num_text("<0.01%")
    if 99.99 < percent < 100:
        return num_text(">99.99%")
    return num_text(f"{percent:.2f}%")


def _value(value: object) -> str:
    return format_number(value) if isinstance(value, int | float) else str(value)


def highlight_text(item: Highlight, names: Mapping[str, str]) -> Markup:
    """The sentence of a highlight; ``names`` gives the name of each column id."""
    p = item.params
    ids = item.column_ids
    first = _code(names.get(ids[0], ids[0])) if ids else Markup("")
    if item.code == "record_identifier":
        sentence = HIGHLIGHT_KEYS.get(
            str(p.get("interpretation")), HIGHLIGHT_KEYS["raw_unique"]
        )
        return Markup(gettext(sentence)).format(column=first)
    if item.code == "temporal_coverage":
        years, days = p.get("years"), p.get("days")
        bounds = {"column": first, "minimum": p["minimum"], "maximum": p["maximum"]}
        if isinstance(years, int) and years >= 1:
            return Markup(
                ngettext(
                    "{column} runs from {minimum} to {maximum}, spanning {count} full year.",
                    "{column} runs from {minimum} to {maximum}, spanning {count} full years.",
                    years,
                )
            ).format(count=num(years), **bounds)
        if isinstance(days, int):
            return Markup(
                ngettext(
                    "{column} runs from {minimum} to {maximum}, spanning {count} day.",
                    "{column} runs from {minimum} to {maximum}, spanning {count} days.",
                    days,
                )
            ).format(count=num(days), **bounds)
        return Markup(gettext("{column} runs from {minimum} to {maximum}.")).format(
            **bounds
        )
    if item.code == "category_concentration":
        values = p.get("values")
        shown = values if isinstance(values, list) else []
        share = p.get("share")
        percent = _share_words(float(share)) if isinstance(share, int | float) else ""
        pair = _joined([Markup("<b>{}</b>").format(value) for value in shown])
        return Markup(gettext("{values} make up {share} of the values of {column}.")).format(
            values=pair, share=percent, column=first
        )
    if item.code == "equivalent_columns":
        return Markup(
            gettext(
                "{columns} hold the same information: each of their {count} values "
                "matches one value of the other."
            )
        ).format(columns=_names(ids, names), count=_value(p.get("cardinality", 0)))
    if item.code == "determined_by":
        feature = str(p.get("feature", "value"))
        target = _code(names.get(ids[1], ids[1])) if len(ids) > 1 else Markup("")
        examined = _value(p.get("rows_examined", 0))
        template = HIGHLIGHT_DETERMINES.get(feature)
        if template is None:
            # A feature that a later version of the Scan names is spelled out, never hidden.
            return Markup(
                gettext(
                    "{column} determines the {feature} of {target} in each of the {count} "
                    "records examined."
                )
            ).format(column=first, feature=feature, target=target, count=examined)
        return Markup(gettext(template)).format(column=first, target=target, count=examined)
    if item.code in ("main_measure", "measure"):
        return Markup(
            gettext("{column} ranges from {minimum} to {maximum}, with a median of {median}.")
        ).format(
            column=first,
            minimum=_value(p["minimum"]),
            maximum=_value(p["maximum"]),
            median=_value(p["median"]),
        )
    count = int(p.get("count", 0))  # type: ignore[arg-type]
    of = p.get("of")
    if item.code == "complete_columns":
        if isinstance(of, int):
            return Markup(
                gettext("{count} of {columns} have a value in every record.")
            ).format(
                count=_value(count),
                columns=plural(of, *NP_("column", "columns")),
            )
        return Markup(
            gettext("{count} of the columns have a value in every record.")
        ).format(count=_value(count))
    if item.code == "constant_columns":
        return Markup(
            ngettext(
                "{columns} holds a single value.",
                "{columns} each hold a single value.",
                count,
            )
        ).format(columns=_names(ids, names))
    return Markup(
        ngettext("{columns} has no value.", "{columns} have no value.", count)
    ).format(columns=_names(ids, names))
