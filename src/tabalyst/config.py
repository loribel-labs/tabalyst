# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Experimental configuration. Later files override earlier settings.

A configuration file has one object per tool: ``scan`` (what Scan measures
and keeps), ``report`` (what the report presents) and, at the top level, the
``csv`` settings of ``tabalyst sample`` and ``tabalyst dedup``, the ``output``
settings, the ``deep`` settings of the second pass and the ``dedup`` settings
(``SettingsFile``). The report is built
on Tabalyst Scan, so its analysis settings live in ``scan``, never in
``report`` (``tabalyst.report_config``).
"""

import codecs
import hashlib
import json
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from tabalyst.errors import ConfigurationError
from tabalyst.i18n import DEFAULT_LANGUAGE, Language

KEPT_PER_COLUMN_MAX = 1000
ROW_SAMPLE_GROUP_MAX = 1000


AUTO_ENCODING = "auto"
"""The CSV encoding that asks the reader to detect it per file (``detect_encoding``)."""


class CsvConfig(BaseModel):
    """How a CSV file is read: its text encoding and its delimiter.

    ``encoding`` is a Python codec name, or ``auto`` (the default) to detect it
    from the start of each file (``tabalyst.scanner.readers.encoding``).
    """

    model_config = ConfigDict(extra="forbid")

    encoding: str = AUTO_ENCODING
    delimiter: str = ","

    @field_validator("encoding")
    @classmethod
    def known_encoding(cls, value: str) -> str:
        if value == AUTO_ENCODING:
            return value
        try:
            codecs.lookup(value)
        except LookupError as exc:
            raise ValueError(f"Unknown encoding: {value}") from exc
        return value

    @field_validator("delimiter")
    @classmethod
    def single_separator(cls, value: str) -> str:
        if len(value) != 1 or value in '\r\n"\0':
            raise ValueError(
                "Delimiter must be one character, excluding quotes/NUL/newlines"
            )
        return value


class ValueExamplesSettings(BaseModel):
    """How the report represents the values of a column. The candidates of its
    examples are the ``kept_per_column`` smallest priorities of the scan sample
    (``scan.limits.max_samples``), or a draw seeded by ``scan.random_seed`` when
    the sample has no priorities."""

    model_config = ConfigDict(extra="forbid")

    # Sample values kept per column in the report document. Presentation: it
    # never changes the scan, so a scan is not run again when it changes. The
    # upper bound keeps the report fast: choosing diverse examples compares
    # the candidates pairwise (1,000 candidates took about 28 s on 34 columns).
    kept_per_column: int = Field(default=100, ge=1, le=KEPT_PER_COLUMN_MAX)
    full_distribution_max_distinct: int = Field(default=50, ge=1)
    short_text_max_length: int = Field(default=20, ge=1)
    short_text_percentile: float = Field(default=0.95, gt=0, le=1)
    short_text_result_size: int = Field(default=20, ge=1)
    long_text_result_size: int = Field(default=20, ge=1)
    long_text_truncate_at: int = Field(default=30, ge=1)
    truncation_suffix: str = "..."
    inline_display_size: int = Field(default=3, ge=1)


class StringAnalysisConfig(BaseModel):
    """Presentation of the String analysis section. The four length bounds that
    name its classes live in ``scan.classification``, because the Text type they
    also decide is persisted in the Scan (``ReportConfig`` checks the two)."""

    model_config = ConfigDict(extra="forbid")

    length_distribution_max_length: int = Field(default=50, ge=1)
    examples_per_length: int = Field(default=10, ge=1)


class RowSampleSettings(BaseModel):
    """Rows of the scan's row sample that the report keeps and shows: the first
    ``start`` rows, the ``middle`` rows of the interior with the smallest
    priorities (an exact subset of the scan's) and the last ``end`` rows. At
    most what the scan kept; presentation, so it never changes the scan."""

    model_config = ConfigDict(extra="forbid")

    start: int = Field(default=10, ge=0, le=ROW_SAMPLE_GROUP_MAX)
    middle: int = Field(default=10, ge=0, le=ROW_SAMPLE_GROUP_MAX)
    end: int = Field(default=10, ge=0, le=ROW_SAMPLE_GROUP_MAX)


class PresentationSettings(BaseModel):
    """Report presentation settings: the ``report`` object of configuration
    files."""

    # This docstring is in the published schema of the report. ``ReportSection`` adds what
    # the object accepts in a file and the document never stores.

    model_config = ConfigDict(extra="forbid")

    string_analysis: StringAnalysisConfig = Field(default_factory=StringAnalysisConfig)
    value_examples: ValueExamplesSettings = Field(
        default_factory=ValueExamplesSettings
    )
    row_sample: RowSampleSettings = Field(default_factory=RowSampleSettings)
    # A Dedup report (file) or the folder holding ``<source stem>.dedup.json``: the proof of
    # the copies of rows behind ``identifier_uniqueness``. A CSV source only; the path is not
    # stored in the Report, which names the file only.
    dedup_report: str | None = None


class ReportSection(PresentationSettings):
    """The ``report`` object of configuration files: the presentation settings the
    report stores, and ``language``, the language of its pages, which it never stores
    (contract ``docs/dev/report/i18n.md``)."""

    language: Language = DEFAULT_LANGUAGE


class OutputSettings(BaseModel):
    """How Tabalyst writes its documents: the ``output`` object of configuration
    files."""

    model_config = ConfigDict(extra="forbid")

    # Indent the scan and report documents (and write each sample entry on one
    # line) to read them; the default compact form is about 60% smaller.
    json_indent: bool = False


BinStrategy = Literal["linear", "sample_quantile"]
BINS_MIN = 2
# Fewest bins per column that a grid of ranks can use.
RANK_BINS_MIN = 4
BINS_MAX = 1_000


class PearsonSettings(BaseModel):
    """How pairs of numeric columns are explored and which are kept (design
    20.12, REL-04 to REL-06).

    The exploration reads the row sample, never the source. ``max_columns``
    and ``max_work`` (pairs times rows compared) bound its cost: the columns
    beyond them are left out, and the plan says so. ``max_candidates`` pairs at
    most are written in the plan, the best first; ``automatic_pairs`` of them
    at most are chosen without being asked. ``explore_min_pairs`` is the
    smallest number of rows a pair needs in the sample to be scored and
    ``min_pairs`` the smallest number a coefficient over every row needs to be
    defined. ``rank_bins`` is the number of bins per column of the grid the
    Spearman coefficient is read from (0 turns it off, and the exploration stops
    rating pairs by rank too); ``min_pairs`` and ``rank_bins`` are part of the
    key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=20, ge=0, le=1_000)
    automatic_pairs: int = Field(default=8, ge=0, le=1_000)
    explore_min_pairs: int = Field(default=30, ge=4)
    min_pairs: int = Field(default=10, ge=3)
    rank_bins: int = Field(default=64, ge=0, le=1_024)

    @field_validator("rank_bins")
    @classmethod
    def _rank_bins_usable(cls, value: int) -> int:
        if 0 < value < RANK_BINS_MIN:
            raise ValueError(f"rank_bins is 0 (off) or at least {RANK_BINS_MIN}")
        return value


class CrosstabSettings(BaseModel):
    """How tables of a category against a feature of another column are explored
    and computed (design 20.13, REL-01 to REL-03, REL-11 to REL-16).

    A table has at most ``max_categories`` category rows (the most frequent
    values, the rest is ``other``) and at most ``max_classes`` class columns,
    ``other`` included for the lengths, the prefixes and the values; a column with more than
    ``max_distinct`` distinct values is not a category. ``prefix_length`` is the
    number of characters of a prefix. ``examples`` exceptions are kept per cell
    and ``max_exception_cells`` cells at most are listed as exceptions (the
    result says whether that was all of them).
    A category whose dominant class takes ``rule_purity`` percent of at least
    ``rule_support`` classified rows gives a candidate rule. The exploration
    reads the row sample, never the source: ``max_columns`` and ``max_work``
    (tables times rows coded) bound its cost, ``max_candidates`` tables at most
    are written in the plan and ``automatic_tables`` of them at most are chosen
    without being asked. ``explore_min_rows`` is the smallest number of rows a
    table needs in the sample to be scored.

    Everything that changes a result is part of the key of that result; the
    budgets of the exploration are not.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_categories: int = Field(default=30, ge=2, le=200)
    max_classes: int = Field(default=12, ge=3, le=50)
    max_distinct: int = Field(default=100, ge=2, le=1_000)
    prefix_length: int = Field(default=2, ge=1, le=8)
    examples: int = Field(default=3, ge=0, le=10)
    max_exception_cells: int = Field(default=20, ge=1, le=1_000)
    rule_purity: int = Field(default=90, ge=50, le=100)
    rule_support: int = Field(default=30, ge=1)
    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=20, ge=0, le=1_000)
    automatic_tables: int = Field(default=8, ge=0, le=1_000)
    explore_min_rows: int = Field(default=30, ge=4)


class StatsSettings(BaseModel):
    """How the numbers of a column are described by category (design 20.23).

    A table has at most ``max_categories`` category rows (the most frequent
    values, the rest is ``other``) and a column with more than ``max_distinct``
    distinct values is not a category. Every category gets the same ``bins``
    bins, placed as ``deep.bin_strategy`` says. The exploration reads the row
    sample, never the source: ``max_columns`` and ``max_work`` (analyses times
    rows compared) bound its cost, ``max_candidates`` analyses at most are
    written in the plan and ``automatic_stats`` of them at most are chosen
    without being asked. ``explore_min_rows`` is the smallest number of rows an
    analysis needs in the sample to be scored. A pair whose score on the sample is
    0 is not listed, unless ``list_unassociated`` is true: it is then listed after
    the others, for Insights, which describes every pair.

    ``max_categories`` and ``bins`` are part of the key of a result; the
    budgets of the exploration and ``list_unassociated`` are not.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_categories: int = Field(default=30, ge=2, le=200)
    max_distinct: int = Field(default=100, ge=2, le=1_000)
    bins: int = Field(default=50, ge=BINS_MIN, le=BINS_MAX)
    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=20, ge=0, le=1_000)
    automatic_stats: int = Field(default=2, ge=0, le=1_000)
    explore_min_rows: int = Field(default=30, ge=4)
    list_unassociated: bool = False


class MeasureSettings(BaseModel):
    """How the values with a unit, a currency marker or a percent sign are
    extracted (design 20.19).

    ``max_groups`` markers or units at most get metrics of their own, the most
    frequent first; the others are summed up in ``other``. ``max_values``
    distinct pairs of a marker and a number are counted exactly; beyond, every
    group goes on in bins whose width is a power of two, with exact counts and
    moments and estimated quantiles. Both are part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_groups: int = Field(default=20, ge=1, le=1_000)
    max_values: int = Field(default=100_000, ge=1, le=10_000_000)


class ShapeSettings(BaseModel):
    """How the shape of the numbers of a column is described (design 20.24).

    ``max_values`` distinct numbers are counted exactly in a table, which gives
    exact quantiles and exact counts of outliers; beyond, the numbers go on in
    bins whose width is a power of two, with estimated quantiles and counts of
    outliers that have certain bounds. It is part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_values: int = Field(default=100_000, ge=1, le=10_000_000)


class DatetimeSettings(BaseModel):
    """How the parts of the dates of a column are counted (design 20.25).

    ``as_of`` is a calendar date (``YYYY-MM-DD``) after which the dates are
    counted; it is never the date of the day, so that a result does not change
    with the clock, and without it nothing is counted. ``infer_order`` (on by
    default) reads the ambiguous dates, such as ``03/04/2020``, in the order that
    the unambiguous dates of the column give when they all give the same one
    (day-month, or month-day), and counts them with the others; off, or with both
    orders present, they stay ambiguous and are not placed. ``min_evidence`` is
    the fewest unambiguous dates that must prove the order (3 by default; below
    it the dates stay ambiguous). An order given by
    ``detectors.date.ambiguous_order`` always wins. They are part of the key of a
    result, and ``infer_order`` and ``min_evidence`` also of the distribution
    over time.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    as_of: str | None = None
    infer_order: bool = True
    min_evidence: int = Field(default=3, ge=1)

    @field_validator("as_of")
    @classmethod
    def _calendar_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError as exc:
            raise ValueError("as_of must be a calendar date, YYYY-MM-DD") from exc


class ResidualSettings(BaseModel):
    """What the values that a pattern or a detector leaves out are kept as
    (design 20.20).

    ``max_listed`` values are listed per source and state, the most frequent
    first; ``max_tracked`` distinct values at most are counted per source and
    state (beyond, the occurrences of new values are only counted); a value of
    more than ``max_value_length`` characters is counted and never listed;
    ``max_detectors`` detectors at most are replayed per field. ``records``
    asks for the first record of each value even when the Scan already holds
    every distinct value, which makes the second pass read the source. All are
    part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_listed: int = Field(default=20, ge=1, le=1_000)
    max_tracked: int = Field(default=10_000, ge=1, le=1_000_000)
    max_value_length: int = Field(default=100, ge=1, le=10_000)
    max_detectors: int = Field(default=3, ge=1, le=20)
    records: bool = False


class DuplicateSettings(BaseModel):
    """How the repeated values of an identifier or of a key are reported
    (design 20.21).

    ``max_listed`` repeated values are listed, the most repeated first;
    ``max_tracked`` distinct repeated values at most are counted (beyond, the
    occurrences of new ones are only counted). ``records`` asks for the first
    record of each value even when the Scan already holds every distinct value,
    which makes the second pass read the source. All are part of the key of a
    result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_listed: int = Field(default=20, ge=1, le=1_000)
    max_tracked: int = Field(default=10_000, ge=1, le=1_000_000)
    records: bool = False


class CopySettings(BaseModel):
    """The ceilings of the count of the extra copies of rows (design 20.40).

    ``memory_mb`` is the accounted size of the table of distinct rows, ``disk_mb``
    the estimated size of the temporary database that takes over when the table
    passes it (``0`` forbids the disk), ``max_rows`` the records read. A count that
    meets a ceiling stops and is ``limited``: its copies are a lower bound. All are
    part of the key of a result, and none depends on a clock or a machine.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    memory_mb: int = Field(default=256, ge=1, le=1_048_576)
    disk_mb: int = Field(default=2_048, ge=0, le=16_777_216)
    max_rows: int = Field(default=10_000_000, ge=1)


class PatternCountSettings(BaseModel):
    """How the validation of the patterns is bounded in memory (design 20.9).

    ``table_bytes`` is the capacity of the tables of one field that count the
    values of a facet (the cells the discovery listed and the values it never
    saw); when a table is full the most frequent values are kept and the result
    says it is limited. ``distinct_bytes`` is what the set of the distinct values
    of one field may hold; beyond it the distinct values of a pattern are a lower
    bound (``at_least``). Both are deterministic budgets and part of the key of a
    result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    table_bytes: int = Field(default=65_536, ge=1_024, le=64 * 1024 * 1024)
    distinct_bytes: int = Field(default=1_048_576, ge=1_024, le=512 * 1024 * 1024)


class DateOrderSettings(BaseModel):
    """How the order of two dates of the same row is explored and counted (design
    20.38).

    The exploration reads the row sample and keeps the pairs of date columns where
    the first is on or before the second in at least ``min_share`` of the rows
    that have both, and not the other way round too. ``max_columns`` and
    ``max_work`` (pairs times rows compared) bound it; ``max_candidates`` pairs at
    most are written in the plan, ``automatic_pairs`` of them chosen without being
    asked, and a pair needs ``explore_min_pairs`` rows in the sample. The result
    lists ``max_listed`` rows that break the order. ``max_listed`` is part of the key
    of a result; ``min_share`` only changes the pairs the plan lists.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=20, ge=0, le=1_000)
    automatic_pairs: int = Field(default=20, ge=0, le=1_000)
    explore_min_pairs: int = Field(default=30, ge=4)
    min_share: float = Field(default=0.99, ge=0.5, le=1)
    max_listed: int = Field(default=10, ge=1, le=1_000)


class DateDeltaSettings(BaseModel):
    """How the elapsed duration between two dates of the same row is explored
    and profiled (design 20.46).

    The exploration reads the row sample and keeps the pairs of date columns
    where one is on or before the other in at least ``min_share`` of the rows
    that have both, and not the other way round too. ``max_columns`` and
    ``max_work`` (pairs times rows compared) bound it; ``max_candidates`` pairs
    at most are written in the plan, ``automatic_pairs`` of them chosen without
    being asked, and a pair needs ``explore_min_pairs`` rows in the sample.
    ``max_values`` distinct deltas at most are counted in an exact table before
    switching to a power-of-two grid; ``max_values`` and ``deep.bins`` are part
    of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=20, ge=0, le=1_000)
    automatic_pairs: int = Field(default=0, ge=0, le=1_000)
    explore_min_pairs: int = Field(default=30, ge=4)
    min_share: float = Field(default=0.99, ge=0.5, le=1)
    max_values: int = Field(default=100_000, ge=1, le=10_000_000)


class DateStatsSettings(BaseModel):
    """How the numbers of a column are described by part of a date (design 20.45).

    Every pair of an eligible date column and an eligible numeric column of a
    dataset is a candidate, in document order, ``max_candidates`` of them at most;
    ``automatic_pairs`` of them are chosen without being asked (none by default:
    a forced or requested second pass runs them). A pair groups its numbers by
    year-month, or by year when the span of the Scan holds more than
    ``max_months`` months. ``max_months`` is part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_candidates: int = Field(default=40, ge=0, le=1_000)
    max_months: int = Field(default=600, ge=12, le=12_000)
    automatic_pairs: int = Field(default=0, ge=0, le=1_000)


class GroupedTemporalSettings(BaseModel):
    """How the distribution of a date column by category is explored and counted
    (design 20.47).

    A table has at most ``max_categories`` category series (or every distinct
    value up to ``max_distinct`` when the Scan holds them in full; the rest is
    ``other``). The exploration reads the row sample, never the source:
    ``max_columns`` and ``max_work`` (pairs times rows compared) bound its cost,
    ``max_candidates`` pairs at most are written in the plan and
    ``automatic_pairs`` of them at most are chosen without being asked.
    ``explore_min_rows`` is the smallest number of rows a pair needs in the
    sample to be scored. A pair whose score on the sample is 0 is not listed,
    unless ``list_unassociated`` is true: it is then listed after the others, for
    Insights, which describes every pair.

    ``max_categories`` is part of the key of a result; the exploration budgets
    and ``list_unassociated`` are not.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_categories: int = Field(default=30, ge=2, le=200)
    max_distinct: int = Field(default=100, ge=2, le=1_000)
    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=1_000_000, ge=1)
    max_candidates: int = Field(default=40, ge=0, le=1_000)
    automatic_pairs: int = Field(default=0, ge=0, le=1_000)
    explore_min_rows: int = Field(default=30, ge=4)
    list_unassociated: bool = False


class DriftSettings(BaseModel):
    """How a column is followed by position in the file (design 20.30).

    The records are cut in ten slices of the same size, in file order.
    ``max_tracked`` is the most distinct values a column may have for its values
    to be followed (their shares and the slice where each first appears); beyond,
    only the missing values are. ``max_listed`` values are listed with their
    counts per slice, the most frequent first, and the others are summed up. Both
    are part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_tracked: int = Field(default=1_000, ge=2, le=10_000)
    max_listed: int = Field(default=12, ge=1, le=100)


class MissingSettings(BaseModel):
    """How the values missing together are counted (design 20.31 and 20.44).

    A dataset of more than ``max_columns`` columns is left out (the pairs grow with
    the square of the columns); ``max_listed`` partners at most are listed for a
    column, the ones missing most often with it. The combinations of a dataset
    (``missing_patterns``) are tracked up to ``max_patterns``, each counted exactly
    from its first record, and ``max_patterns_listed`` are listed, the most frequent
    first. Each is part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_columns: int = Field(default=100, ge=2, le=1_000)
    max_listed: int = Field(default=10, ge=1, le=1_000)
    max_patterns: int = Field(default=1_000, ge=1, le=100_000)
    max_patterns_listed: int = Field(default=200, ge=1, le=10_000)


class ArraySettings(BaseModel):
    """How the lengths of the arrays of a field are counted (design 20.33).

    Every length is counted exactly while the Scan's range of lengths holds at
    most ``max_lengths`` of them; an array field spread over a wider range is left
    out. Part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_lengths: int = Field(default=10_000, ge=2, le=100_000)


class StructureSettings(BaseModel):
    """How the sets of keys of an object are counted (design 20.33).

    ``max_variants`` distinct sets of keys are tracked, each counted exactly from
    its first occurrence; the objects with another set are summed up. At most
    ``max_listed`` are listed, the most frequent first, and a list of keys is cut
    at ``max_keys``. All three are part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_variants: int = Field(default=1_000, ge=2, le=10_000)
    max_listed: int = Field(default=10, ge=1, le=100)
    max_keys: int = Field(default=30, ge=1, le=200)


class TextSettings(BaseModel):
    """How the long texts of a field are profiled and told apart (design 20.34).

    A field whose longest value has at least ``min_length`` characters is a
    field of texts. ``max_listed`` repeated texts are listed with their digest and
    count, the most repeated first. Both are part of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    min_length: int = Field(default=80, ge=1, le=100_000)
    max_listed: int = Field(default=10, ge=1, le=100)


class SensitiveSettings(BaseModel):
    """What the second pass counts of a sensitive field without listing a value
    (design 20.35, decision O61).

    ``enabled`` (``false`` by default) lets the second pass count a field whose
    exposure is ``mask`` or ``hide``: its distinct values, and for ``mask`` its masks
    and classes. Off, such a field is left out of every analysis, as before.

    A form (a mask) or a class that fewer than ``min_count`` values take is summed
    up with the others, so no figure singles a few values out; at most
    ``max_listed`` forms are listed, and ``max_tracked`` distinct forms are
    tracked, each counted exactly from its first occurrence. These three are part
    of the key of a result.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool = False

    min_count: int = Field(default=5, ge=2, le=1_000)
    max_listed: int = Field(default=20, ge=1, le=1_000)
    max_tracked: int = Field(default=10_000, ge=10, le=100_000)


class DeepSettings(BaseModel):
    """What the second pass computes beyond the plan: the number of bins of a
    histogram and where their bounds come from, how pairs of numeric columns,
    tables of categories and numbers by category are chosen, how values with a
    unit are extracted, how residual and repeated values are kept, how a column
    is followed by position and by the values missing together, and how the
    arrays, objects, long texts and sensitive fields are counted.

    ``linear`` splits the exact range of the Scan into bins of equal width;
    ``sample_quantile`` places the inner bounds at quantiles of the row sample
    (the shape of the occurrences) or, without enough rows, of the bottom-k
    sample (the distinct values), for a very skewed distribution. The outer
    bounds are always the exact minimum and maximum, and the counts per bin
    are exact in both.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    bins: int = Field(default=100, ge=BINS_MIN, le=BINS_MAX)
    bin_strategy: BinStrategy = "linear"
    pearson: PearsonSettings = Field(default_factory=PearsonSettings)
    crosstab: CrosstabSettings = Field(default_factory=CrosstabSettings)
    stats: StatsSettings = Field(default_factory=StatsSettings)
    measures: MeasureSettings = Field(default_factory=MeasureSettings)
    shape: ShapeSettings = Field(default_factory=ShapeSettings)
    datetime: DatetimeSettings = Field(default_factory=DatetimeSettings)
    patterns: PatternCountSettings = Field(default_factory=PatternCountSettings)
    residuals: ResidualSettings = Field(default_factory=ResidualSettings)
    duplicates: DuplicateSettings = Field(default_factory=DuplicateSettings)
    copies: CopySettings = Field(default_factory=CopySettings)
    drift: DriftSettings = Field(default_factory=DriftSettings)
    date_order: DateOrderSettings = Field(default_factory=DateOrderSettings)
    date_delta: DateDeltaSettings = Field(default_factory=DateDeltaSettings)
    date_stats: DateStatsSettings = Field(default_factory=DateStatsSettings)
    grouped_temporal: GroupedTemporalSettings = Field(default_factory=GroupedTemporalSettings)
    missing: MissingSettings = Field(default_factory=MissingSettings)
    arrays: ArraySettings = Field(default_factory=ArraySettings)
    structure: StructureSettings = Field(default_factory=StructureSettings)
    texts: TextSettings = Field(default_factory=TextSettings)
    sensitive: SensitiveSettings = Field(default_factory=SensitiveSettings)

    def sha256(self) -> str:
        """Digest of the settings, for the document that used them."""
        canonical = json.dumps(
            self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


DeepMode = Literal["auto", "off", "force"]


class DeepSection(DeepSettings):
    """The ``deep`` object of configuration files: the settings of the second
    pass, and ``mode``, which tells ``tabalyst report`` what to do about it.

    ``auto`` (the default) lets the planner decide whether a second pass has a
    benefit and a low cost; ``off`` never runs one, for a script or a CI that must
    read each source once; ``force`` behaves as ``--deep``, with its confirmation.
    The mode only decides whether to plan, so it is not part of the settings a
    second-pass document records (``settings()``) and changing it never makes a
    stored result stale. ``tabalyst scan --deep`` is an explicit request and
    runs whatever the mode.
    """

    mode: DeepMode = "auto"

    def settings(self) -> DeepSettings:
        """What the second pass computes with: the section without its mode."""
        return DeepSettings.model_validate(self.model_dump(exclude={"mode"}))


def _refuse_shared_settings(
    value: object, budgets: type[BaseModel], shared: type[BaseModel], path: str
) -> object:
    """Name the ``deep`` path of a setting that changes a result: Report and
    Insights share their results, so such a setting has one value for both."""
    if isinstance(value, dict):
        for key in value:
            if key not in budgets.model_fields and key in shared.model_fields:
                raise ValueError(
                    f"{key} changes the results, which Report and Insights share: "
                    f"set deep.{path}.{key} instead"
                )
    return value


class InsightsStatsBudgets(BaseModel):
    """The budgets that decide how many ``category_stats`` pairs a run of
    Insights lists (design of Insights 2.1). None is part of a result key."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_candidates: int = Field(default=200, ge=0, le=1_000)
    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=5_000_000, ge=1)
    # On a sample of a few hundred rows, a category of many groups gets a score of 0
    # even when it explains a share of the numbers over the whole file: a page lists it.
    list_unassociated: bool = True

    @model_validator(mode="before")
    @classmethod
    def _budgets_only(cls, value: object) -> object:
        return _refuse_shared_settings(value, cls, StatsSettings, "stats")


class InsightsDateStatsBudgets(BaseModel):
    """The budget that decides how many ``date_stats`` pairs a run of Insights
    lists (design of Insights 2.1)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_candidates: int = Field(default=200, ge=0, le=1_000)

    @model_validator(mode="before")
    @classmethod
    def _budgets_only(cls, value: object) -> object:
        return _refuse_shared_settings(value, cls, DateStatsSettings, "date_stats")


class InsightsGroupedTemporalBudgets(BaseModel):
    """The budgets that decide how many ``grouped_temporal_distribution`` pairs
    a run of Insights lists (design 20.47)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_candidates: int = Field(default=200, ge=0, le=1_000)
    max_columns: int = Field(default=50, ge=2, le=200)
    max_work: int = Field(default=5_000_000, ge=1)
    list_unassociated: bool = True

    @model_validator(mode="before")
    @classmethod
    def _budgets_only(cls, value: object) -> object:
        return _refuse_shared_settings(
            value, cls, GroupedTemporalSettings, "grouped_temporal"
        )


class InsightsDeep(BaseModel):
    """The second-pass budgets that ``tabalyst insights`` reads instead of those of
    ``deep``. Only listing budgets are here: the settings that change a result stay
    in ``deep``, so Report and Insights reuse each other's results in the shared
    second-pass document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stats: InsightsStatsBudgets = Field(default_factory=InsightsStatsBudgets)
    date_stats: InsightsDateStatsBudgets = Field(default_factory=InsightsDateStatsBudgets)
    grouped_temporal: InsightsGroupedTemporalBudgets = Field(
        default_factory=InsightsGroupedTemporalBudgets
    )

    @model_validator(mode="before")
    @classmethod
    def _budgets_only(cls, value: object) -> object:
        if isinstance(value, dict):
            for key in value:
                if key not in cls.model_fields and key in DeepSection.model_fields:
                    raise ValueError(
                        f"{key} is not a budget of Insights: Report and Insights "
                        f"share it, set deep.{key} instead"
                    )
        return value

    def apply(self, section: DeepSection) -> DeepSection:
        """``section`` with these budgets in place of its own."""
        return section.model_copy(
            update={
                "stats": section.stats.model_copy(update=self.stats.model_dump()),
                "date_stats": section.date_stats.model_copy(
                    update=self.date_stats.model_dump()
                ),
                "grouped_temporal": section.grouped_temporal.model_copy(
                    update=self.grouped_temporal.model_dump()
                ),
            }
        )


class InsightsCharts(BaseModel):
    """How the charts of the Insights pages draw the categories. A category column of
    ``max_colored_categories`` values or fewer gives each value a color, the same on
    the bars and the distribution; a column of more values draws its bars in one color
    and the distribution of its ``max_colored_categories`` largest values. It changes
    the pages only, never the second pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # Beyond 20, colors stop being told apart at a glance.
    max_colored_categories: int = Field(default=20, ge=1, le=20)


class InsightsSettings(BaseModel):
    """The ``insights`` object of configuration files, read by ``tabalyst insights``
    alone."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    deep: InsightsDeep = Field(default_factory=InsightsDeep)
    charts: InsightsCharts = Field(default_factory=InsightsCharts)


class SmartBaseWeights(BaseModel):
    """The base weight of each kind of target (design 20.15). A weight grows
    with its base and with the rarity of what the target stands for, up to
    ``SmartWeights.cap``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    confirmed_issue: float = Field(default=10.0, ge=0)
    candidate_anomaly: float = Field(default=6.0, ge=0)
    value: float = Field(default=5.0, ge=0)
    relation_exception: float = Field(default=5.0, ge=0)
    pattern: float = Field(default=4.0, ge=0)
    extreme: float = Field(default=4.0, ge=0)
    signal: float = Field(default=3.0, ge=0)
    bin: float = Field(default=2.0, ge=0)
    missing: float = Field(default=6.0, ge=0)
    remark: float = Field(default=5.0, ge=0)
    character: float = Field(default=5.0, ge=0)
    exact_value: float = Field(default=2.0, ge=0)
    near_value: float = Field(default=4.0, ge=0)


class SmartWeights(BaseModel):
    """The weight of a target: ``min(cap, base * (1 + gain * rarity))``, where
    ``rarity`` goes from 0 (the target covers every row) to 1 (it covers a share
    of ``floor`` rows or less) and is ``unknown_rarity`` when the frequency of
    the target is not known. Monotone in the share and in the base."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    base: SmartBaseWeights = Field(default_factory=SmartBaseWeights)
    gain: float = Field(default=1.0, ge=0)
    floor: float = Field(default=1e-6, gt=0, lt=1)
    cap: float = Field(default=20.0, gt=0)
    unknown_rarity: float = Field(default=0.5, ge=0, le=1)


class SmartSettings(BaseModel):
    """How the plan of a smart sample defines its targets (design 20.15).

    A column of at most ``max_enum_values`` distinct values gets one target per
    value, up to ``max_exact_values`` when the second pass counted every value
    exactly; a numeric column is cut into ``numeric_bins`` bins of equal width
    between its minimum and maximum. The plan keeps ``candidates_per_target`` rows
    per target in memory at most, in ``max_candidate_bytes`` bytes, and
    ``reserve_share`` of the rows asked for are a reserve of ordinary rows, and the
    ``worst_rows`` rows that cover the most weight of targets at once are kept in
    memory too, whatever their rank for each target (0 turns that off). At most
    ``max_targets`` targets are kept, the heaviest first. A text column whose values
    the Scan or the second pass counted exactly (at most ``max_exact_values`` of
    them) gets one target per frequent value that has rare values one edit away
    (the typos of a category), ``near_groups_per_column`` per column and
    ``near_groups`` per dataset at most, and at most ``near_share`` of the rows asked
    for (one row each at best), shared between the columns in turn, the heaviest
    groups of each first (0 for any of the three turns them off).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_enum_values: int = Field(default=100, ge=1, le=10_000)
    max_exact_values: int = Field(default=500, ge=1, le=10_000)
    numeric_bins: int = Field(default=10, ge=2, le=100)
    candidates_per_target: int = Field(default=2, ge=1, le=3)
    reserve_share: float = Field(default=0.2, ge=0, le=0.9)
    worst_rows: int = Field(default=3, ge=0, le=100)
    near_groups_per_column: int = Field(default=10, ge=0, le=1_000)
    near_groups: int = Field(default=100, ge=0, le=100_000)
    near_share: float = Field(default=0.08, ge=0, le=1)
    max_targets: int = Field(default=10_000, ge=1, le=1_000_000)
    max_candidate_bytes: int = Field(default=64 * 1024 * 1024, ge=1)
    weights: SmartWeights = Field(default_factory=SmartWeights)

    def sha256(self) -> str:
        """Digest of the settings, for the plan that used them."""
        canonical = json.dumps(
            self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


DEDUP_DEFAULT_MAX_ROWS = 10_000_000
DEDUP_DEFAULT_MEMORY_BUDGET_MB = 512


class DedupFileSettings(BaseModel):
    """The ``dedup`` object of a configuration file (``tabalyst dedup``,
    design dedup 10).

    ``max_rows`` bounds the data records of one file, ``memory_budget_mb`` the
    accounted memory of the exact row store before it moves to disk and
    ``verify_content_on_skip`` asks for the digest check of a reused source.
    The command line options override all three.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_rows: int = Field(default=DEDUP_DEFAULT_MAX_ROWS, ge=1)
    memory_budget_mb: int = Field(default=DEDUP_DEFAULT_MEMORY_BUDGET_MB, ge=1)
    verify_content_on_skip: bool = False


class SettingsFile(BaseModel):
    """Settings of a configuration file besides its ``scan`` object: ``csv``
    for ``tabalyst sample`` and ``tabalyst dedup``, the ``report`` presentation
    settings, the ``output`` settings, the ``deep`` settings of the second pass,
    the budgets of that pass for ``tabalyst insights`` (``insights``), the
    ``smart`` settings of the plan of a smart sample and the ``dedup`` settings."""

    model_config = ConfigDict(extra="forbid")

    csv: CsvConfig = Field(default_factory=CsvConfig)
    report: ReportSection = Field(default_factory=ReportSection)
    output: OutputSettings = Field(default_factory=OutputSettings)
    deep: DeepSection = Field(default_factory=DeepSection)
    insights: InsightsSettings = Field(default_factory=InsightsSettings)
    smart: SmartSettings = Field(default_factory=SmartSettings)
    dedup: DedupFileSettings = Field(default_factory=DedupFileSettings)


# Settings that moved, with their new location. The analysis settings moved to
# the ``scan`` object when the report moved onto Tabalyst Scan (profile revision
# 3; ``preview_rows`` in revision 5, when the preview became part of the scan,
# then lot 5 of the Scan and JSON work, when the first records became the start
# of the row sample);
# the presentation settings moved to the ``report`` object (revision 2 of the
# report document); the four length bounds of ``report.string_analysis`` moved to
# ``scan.classification`` (Report overview lot R1a), since the Text type they
# decide is persisted in the Scan. Specific paths come first: the first match
# is reported.
CLASSIFICATION_BOUNDS = (
    "very_short_max_length",
    "short_max_length",
    "medium_max_length",
    "long_max_length",
)
MOVED_SETTINGS: dict[tuple[str, ...], str] = {
    ("missing_values",): "scan.values.null_markers and scan.values.missing",
    ("normalization",): "scan.normalization",
    ("date_detection",): "scan.detectors.date",
    ("type_inference",): "scan.types",
    ("enum_detection",): "scan.detectors.enumeration",
    ("value_examples", "candidate_sample_size"): "scan.limits.max_samples",
    ("value_examples", "random_seed"): "scan.random_seed",
    ("preview_rows",): "scan.records.sample.edge and report.row_sample",
    **{
        (*prefix, "string_analysis", key): f"scan.classification.{key}"
        for prefix in ((), ("report",))
        for key in CLASSIFICATION_BOUNDS
    },
    ("string_analysis",): "report.string_analysis",
    ("value_examples",): "report.value_examples",
}


def _moved_setting(document: dict) -> str | None:
    for path, target in MOVED_SETTINGS.items():
        node = document
        for key in path:
            if not isinstance(node, dict) or key not in node:
                break
            node = node[key]
        else:
            reason = (
                "the length bounds of the Text types are written in the scan, "
                "so they are scan settings"
                if target.startswith("scan.classification.")
                else "the report is built on Tabalyst Scan and reads its analysis "
                "settings from the scan object"
                if target.startswith("scan.")
                else "the presentation settings of the report are in the "
                "report object"
            )
            return f"{'.'.join(path)} moved to {target}: {reason}"
    return None


def validation_message(exc: ValidationError, section: str | None = None) -> str:
    """First validation error, located by its dotted path in the file."""
    first = exc.errors(include_url=False)[0]
    location = ".".join(
        str(part) for part in ((section,) if section else ()) + tuple(first["loc"])
    )
    message = first["msg"]
    return f"{location}: {message}" if location else message


def merge_settings(base: dict, override: dict) -> dict:
    """Merge configuration layers: objects merge recursively, any other value,
    lists included, replaces the previous one."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_settings(result[key], value)
        else:
            result[key] = value
    return result


def _read_config_file(path: Path) -> dict:
    try:
        content = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ConfigurationError(f"Cannot read configuration file {path}: {exc}") from exc
    try:
        document = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ConfigurationError(
            f"Invalid configuration in {path}: invalid JSON: {exc}"
        ) from exc
    if not isinstance(document, dict):
        raise ConfigurationError(
            f"Invalid configuration in {path}: the file must hold a JSON object"
        )
    return document


def load_config_layers(paths: Iterable[Path]) -> tuple[dict, dict]:
    """Validate each file, then merge the files in order.

    Returns the explicitly set report settings and ``scan`` section. Each file
    is validated completely, whichever command reads it, so a mistake in the
    section of another command is never silently ignored.
    """
    # Imported here: the scan configuration builds on this module.
    from tabalyst.scanner.config import ScanConfig

    report: dict = {}
    scan: dict = {}
    for path in paths:
        document = _read_config_file(path)
        has_scan = "scan" in document
        section = document.pop("scan", None)
        moved = _moved_setting(document)
        if moved:
            raise ConfigurationError(f"Invalid configuration in {path}: {moved}")
        try:
            current = SettingsFile.model_validate(document).model_dump(
                exclude_unset=True
            )
        except ValidationError as exc:
            raise ConfigurationError(
                f"Invalid configuration in {path}: {validation_message(exc)}"
            ) from exc
        report = merge_settings(report, current)
        if not has_scan:
            continue
        try:
            current = ScanConfig.model_validate(section).model_dump(
                exclude_unset=True, by_alias=True
            )
        except ValidationError as exc:
            raise ConfigurationError(
                f"Invalid configuration in {path}: {validation_message(exc, 'scan')}"
            ) from exc
        scan = merge_settings(scan, current)
    return report, scan


def load_config(paths: Iterable[Path]) -> SettingsFile:
    """Load and recursively merge the top-level settings of strict JSON
    configuration files."""
    merged, _ = load_config_layers(paths)
    return settings_from_layer(merged)


def settings_from_layer(merged: dict) -> SettingsFile:
    """The top-level settings of merged configuration layers."""
    try:
        return SettingsFile.model_validate(merged)
    except ValidationError as exc:
        raise ConfigurationError(
            f"Invalid merged configuration: {validation_message(exc)}"
        ) from exc


def deep_settings(paths: Iterable[Path]) -> DeepSettings:
    """The ``deep`` settings of the configuration files (second pass)."""
    top_level, _ = load_config_layers(paths)
    return settings_from_layer(top_level).deep.settings()


def smart_settings(paths: Iterable[Path]) -> SmartSettings:
    """The ``smart`` settings of the configuration files (plan of a smart sample)."""
    top_level, _ = load_config_layers(paths)
    return settings_from_layer(top_level).smart


def deep_mode(paths: Iterable[Path]) -> DeepMode:
    """The ``deep.mode`` of the configuration files (``auto`` by default)."""
    top_level, _ = load_config_layers(paths)
    return settings_from_layer(top_level).deep.mode


def json_indent(paths: Iterable[Path]) -> bool:
    """Whether the configuration files ask for indented scan and report
    documents (``output.json_indent``)."""
    top_level, _ = load_config_layers(paths)
    return settings_from_layer(top_level).output.json_indent


def resolve_config(
    paths: Iterable[Path] = (),
    *,
    separator: str | None = None,
    encoding: str | None = None,
) -> SettingsFile:
    """Resolve defaults, files and explicit CSV options of the top-level
    settings (``tabalyst sample``)."""
    settings = load_config(paths).model_dump()
    if separator is not None:
        settings["csv"]["delimiter"] = separator
    if encoding is not None:
        settings["csv"]["encoding"] = encoding
    try:
        return SettingsFile.model_validate(settings)
    except ValidationError as exc:
        raise ConfigurationError(
            f"Invalid configuration: {validation_message(exc)}"
        ) from exc
