---
title: JSON profile changelog
description: Current format version and revisions of the JSON profile written by tabalyst report.
---

The JSON profile written by `tabalyst report` identifies its experimental
contract with two fields:

```json
{
  "format": "tabalyst.report",
  "format_version": "0.2.0",
  "format_revision": 13
}
```

`format` identifies the document kind: a report is a
[scan document](../scan/format.md) with a `report` block. `format_version` names the compatibility family. `format_revision` increases
for a meaningful structural or semantic change within that family. Styling,
documentation, performance improvements and corrections that preserve the
JSON contract do not change it. Beta revisions may be incompatible; automatic
migration is not provided.

## Version 0.2.0, revision 1 (2026-10-06)

This is the starting point for the current [JSON profile](json-profile.md).
It describes the existing Report profile, including CSV, JSON, JSONL and Excel
sources, effective settings, dataset summaries, column analysis, normalization,
detectors, issues, record previews, limits and JSON structure.

## Version 0.2.0, revision 2 (2026-10-10)

The profile becomes a superset of the Scan document: it has `format:
"tabalyst.report"` and holds the scan base at the same paths (`engine`,
`status`, `run`, `source`, `config`, `config_sha256`, `scope`, `datasets`,
`diagnostics`), plus a `report` block.

- The report's own data moves under `report`: `generated_at`,
  `processing_seconds`, the presentation settings (`report.config`, with only
  `string_analysis` and `value_examples`, the `report` object of the
  configuration files; the root `config` is the scan configuration), `base_scan` (identity of the base) and the projections
  (`report.datasets`, with the summary, columns and structure of each dataset). The root `datasets` are the scan datasets.
- `source` is the scan's: `filename` becomes `name`, `delimiter` is
  `source.csv.delimiter` (`null` `csv` for other sources).
- The column copies of scan facts are removed: `scan_details`, `numeric`,
  `string_profile` and `date_profile`. They are read from the fields of the
  base.
- The samples of the base are reduced and declare `kept` and `of`. How many
  values the report keeps per column is a presentation setting,
  `report.config.value_examples.kept_per_column` (1 to 1,000, 100 by default).
- A report carries the optional `derived` member of its scan, the
  [inferred patterns](../scan/format.md#inferred-patterns), as it is: the
  reduced samples cannot compute them again.
- A report carries the optional `observations` member of its scan, the
  [observations and limits](../scan/format.md#observations-and-limits), as it
  is.
- The report reads its findings from the base instead of storing its own:
  `report.datasets[].issues`, `preview` and `limits`, `columns[].with_issues`
  and `summary.with_issues_column_count` are removed. A column has quality
  issues when an observation about its field is a confirmed issue or a
  candidate anomaly; a remark such as missing values is not an issue (see
  [Findings](json-profile.md#findings)).
- The rows the report shows are the `records.sample` of the base, reduced:
  the first, the interior rows of smallest priority and the last rows, as the
  new presentation setting `report.config.row_sample` (`start`, `middle`, `end`,
  10 each by default) asks. `kept` and `of` say what was kept.
- A report carries an optional `analyses` member, [what its second
  pass did](json-profile.md#analyses): who decided it, the outcome, and the second
  pass document with its plan and its results. The HTML report adds the Second pass
  section, the validated occurrences of each pattern, the dates per period, and the
  exact distinct count and median that a scan limit had stopped. The second pass
  document inside `analyses` also holds the correlation of pairs of numeric columns
  (`partner` on an analysis, the result `pearson`, `relations` and `exploration` in
  the plan) and the tables of a category against a feature (the result `crosstab`,
  `relations.tables`, the domain `mixed`). The HTML report shows both in a
  Relationships section before the Second pass section.
- The HTML report adds the Observations and Patterns sections, qualifies every
  count as exact, estimated, sample, at least or not computed, and writes
  integers with all their digits (see
  [Large integers](json-profile.md#large-integers)).

## Version 0.2.0, revision 3

The report follows the scan base at revision 3 (see the
[Scan format changelog](../scan/format-changelog.md)): `numeric.coverage`, the
refusal of `numeric` for codes, the `minority_length` observation and the
ambiguous numbers read in the convention their column proves, which the
numeric statistics of the report now include. The report adds no member of its
own. The second pass document inside `analyses`
is at [revision 2](../scan/deep-format.md#changelog): it may hold the numbers of
amounts, percentages and quantities with a unit (the result `measures`), which
the Second pass section summarizes in one line, the values that patterns and
detectors leave out (`residual_values`) and the repeated values of identifiers
and keys (`duplicates`, `duplicates_limited`), the line and the rank correlation of a
pair (`slope`, `intercept`, `rank`), and the tables of a category against the values
of another column with the rules you gave (`provided_rules`), and the numbers of a column
described by category (`category_stats`: count, extremes, mean, spread and histogram of each
category, and the share of the variance the categories explain), the shape of the numbers
(`numeric_shape`: asymmetry, kurtosis, outliers of Tukey, decimals) and the parts of the dates
(`datetime_parts`: year-month, weekday, hour, ambiguous dates under each reading), the drift of a column along the
file (`position_drift`: the records, values and missing values of each tenth of the file) and the columns that
miss a value together (`missing_matrix`), the lengths of the arrays and the sets of keys of a JSON file
(`array_profile`, `structure_variants`), the words, lines and digits of long texts and their 128-bit
fingerprints (`text_profile`, `fingerprint_distinct`) and the masks and classes of a masked column
(`sensitive_forms`), which holds no value of it, and the distinct count of a masked or hidden column.

## Version 0.2.0, revision 4 (Tabalyst 0.7.0)

The four length bounds that named the String analysis classes (`very_short_max_length`,
`short_max_length`, `medium_max_length`, `long_max_length`) are no longer in
`report.string_analysis`: they are the scan settings `scan.classification`, and the
report reads the bounds recorded in the scan it presents. The scan base carries a
`classification` for each field (see the Scan changelog). Each column of the report carries its
`classification`, the one of the scan field refined by the second pass: an `identifier/id` whose
distinct count the scan could not complete becomes `identifier/unique_id` when `exact_distinct`
proves it, and a second pass that is absent, stale or incomplete changes nothing. It replaces
`columns[].semantic_type`. `summary.semantic_type_counts` and `summary.semantic_type_percents` are
replaced by `summary.type_family_counts`, `summary.type_family_percents`, `summary.type_counts` and
`summary.type_percents`, keyed by `family` and `family/type`. `inferred_type` and its counts stay.
The Columns table and the Column types card of the HTML report show the classification instead of
the primary interpretation. `length_distribution_max_length` cannot exceed `scan.classification.medium_max_length`.

Each column of the report carries a `summary` and each dataset a `table`: the findings (Missing,
Errors and Issues with their evaluation states), the facts of the Overview, the Details, the evidence behind the Issues
(`finding_details`: the spelling variants, the formats of the ambiguous dates, the minority patterns, the minority lengths, the whitespace and the mixed types; the examples of the lengths and of the whitespace come from the cases of the scan, with `examples_from` `cases`, a `complete` flag per length and the exact cells per kind of whitespace in `whitespace.kinds`), the signals and the quality counts, built once with the document and already through the
exposure. They hold codes and numbers; the HTML writes the words from them when it renders, and
computes none of them. The values of a column are in `summary.values` (`selection`,
`sampled_distinct_count`, `examples`, `values` and `cut`), through the exposure: a column
exposed as `mask` or `hide` has no raw value in its projection. `columns[].examples` and
`columns[].value_profile` are no longer written. The `overview` of a column holds its `kind`, `type`,
`facts` and `notes` (`partial_scope`, `ambiguous_left_out`), not the sentence.

The plan of `analyses.deep` lists, for each candidate, only `id`, `analyzer`, `dataset`, `field`,
`display`, `partner`, `applicability` and `selection`. The `method`, `parameters`, `outputs`,
`utility`, `costs`, `execution`, `exploration` and `analyzer_version` of a candidate stay in the
second pass document written beside the scan, which keeps the whole plan.

The report carries the new result `date_order` of the second pass under `analyses` (the records where the
first date of a pair of columns is after the second).
The report follows the scan base at revision 4 (see the
[Scan format changelog](../scan/format-changelog.md)): the eligibility of each
field for the inferred patterns and the character profile of its strings
(`string_characteristics`). A column page says why a column has no pattern with
the reason of its eligibility, and lists the characters of the profile. The
inferred patterns are the families and patterns of grammar 2 (see the Scan
changelog); the page lists the patterns of a column. The patterns carry nodes of content (the
first or last characters of a token, a whole token) with their gain, and tables of
content, as the Scan changelog says. The `pattern_counts` result of the second pass that the report carries
under `analyses` follows the hierarchy too (revision 3 of the [second pass format](../scan/deep-format.md)):
families, patterns and nodes with their occurrences, distinct values and tables. The report adds no member of its own, but it carries the character map (`derived.characters`) and the `character_profile` result of the second pass, and the column page draws them. The HTML page of a column presents the hierarchy (families, patterns, indented nodes and tables, readable without JavaScript) and the table of the dataset names the family of each pattern; nothing of the JSON changes.
The report carries the `keys` of the `email`, `phone` and `postal_code` detectors (see the Scan changelog) inside the detector `details`; the column page does not draw them yet.

The signals and the quality counts of a dataset `table` gain what the overview of the HTML report reads. A signal
carries `population`: what its sum is out of, the values every column the check covered offered it, and `null`
when a column with the finding has no population (groups of spelling variants). A finding of a quality column
(`table.quality`) carries its `cls` (`error` or `issue`) and its `percent` (the share of its population, `null` without one), so that the figures of each class are counted
without guessing it from the code. The report shows up to eight signals instead of six.

## Version 0.2.0, revision 5

Each column of an identifier role (`identifier/id` or `identifier/unique_id`, not under a JSON array)
gets `summary.identifier_uniqueness`, built with the summary and `null` for any other column. It
separates the repetitions of the ID that exact copies of whole rows explain from those that remain
between distinct records. It holds codes and exact integers only, never a sentence or an ID value:

- `rule_version`, `status` (`complete`, `limited`, `not_assessed`, `failed`), `interpretation`
  (`raw_unique`, `unique_after_row_deduplication`, `unique_among_present_ids`,
  `repeated_between_distinct_records`, `not_assessed`) and `reason`, a stable code that says why a conclusion is missing or refused;
- `scope`: the dataset, the records (`source_records`), the distinct records, the ID values and missing
  positions, the domain of the values, the `row_identity` (`full_decoded_csv_row_v1` for a CSV,
  `scan_record_v1` for other sources) and whether the scope is `complete`;
- `raw`, `after_row_deduplication`: `unique`, `id_distinct` and `id_redundant`, with `null` for what
  is not known;
- `explanation`: `duplicate_row_extra_copies`, `id_repetitions_explained` and
  `id_repetitions_residual`, and, for a column that lacks a value whose copies were counted,
  `duplicate_row_extra_copies_without_id` (the member is absent otherwise);
- `evidence`: where the distinct count and the extra copies come from (the Scan, the second pass, whose
  `duplicate_rows_count` counts the copies with the engine of Dedup and appears as the source
  `deep.duplicate_rows_count`, or a
  Dedup report, with its file name, revision and origin; the distinct IDs come from the Scan, from
  the second pass counting the original values (`deep.exact_distinct`) or from the second pass
  counting them after `nfc`, `trim` and `collapse_whitespace` (`deep.analytical_distinct`)), the
  SHA-256 of the source, the proofs that were read and refused (`rejected`) and, when two exact
  sources disagree, the `conflict` (of the `duplicate_rows` or of the `id_cardinality`). A column that
  lacks a value also has `missing_id_copies` (`source` `deep.missing_id_copies`, `accuracy`,
  `identity`), absent otherwise.

With missing IDs (`reason` `missing_ids`) the object stays `limited` and no `unique` is ever `true`:
a record without an ID stays among the distinct rows. When the second pass counted the copies of the
rows without an ID (`missing_id_copies`) and the total of the copies is exact, the figures are
given: `id_repetitions_explained` is `E - E_missing` (the copies of rows that have an ID),
`id_repetitions_residual` is `P - (E - E_missing) - D`, `raw` holds `D` and `P - D`, and the
interpretation is `repeated_between_distinct_records` (then `after_row_deduplication.unique` is
`false`) or `unique_among_present_ids`; with fewer than two distinct rows that have an ID it stays
`not_assessed`. Without that count nothing is subtracted and every figure stays `null`.

- `near_unique`, `null` unless the interpretation is `repeated_between_distinct_records` and no ID is missing: a non-binding
  reading of the residual repetitions, never a guarantee and never a role. It holds `model_version`,
  `signal` (`near_unique`, `not_near_unique`, or `population_too_small` below 100 distinct rows),
  `residual_repetitions` (`R_residual`), `distinct_records` (`U`), `tolerance` and `limiting_bound`
  (`relative`, `root` or `cap`, the term of the model that sets the tolerance). The tolerance is
  `min(U // 100, isqrt(U), 1000)`: repetitions up to it are `near_unique`. The constants are
  provisional and a change of one raises `model_version`.

`identifier.repetition` is unchanged: it keeps counting the raw repetitions. The extra copies come from
the Scan's count of duplicate records, or from a valid [Dedup](../dedup/index.md) report given with
`--dedup-report` (the setting `report.dedup_report`) or found beside a CSV source as
`<name>.dedup.json`, or from the second pass, which counts them by itself for a small CSV table with an identifier column (or when it
was forced with `--deep`) and the Scan could only bound them. A valid Dedup report spares that count.
The report never runs Dedup and reads the source again only through that second pass.

## Version 0.2.0, revision 6

The report carries the new result `missing_patterns` of the second pass under `analyses`
(revision 5 of the [second pass format](../scan/deep-format.md)): for a dataset, under the field
`$`, the records by the exact set of columns they lack a value in, with the records that have
every value, the combinations listed and the records left out. The second pass settings in
`analyses.deep.settings.missing` gain `max_patterns` and `max_patterns_listed`.

## Version 0.2.0, revision 7

The report carries the new result `date_stats` of the second pass under `analyses`
(revision 6 of the [second pass format](../scan/deep-format.md)): for a date column and a
numeric column, the count, extremes, sum, mean, spread and signs of the numbers by year-month
(or year), day of the week and hour, with the rows left out. The second pass settings in
`analyses.deep.settings` gain `date_stats` (`max_candidates`, `max_months`,
`automatic_pairs`) and `stats.list_unassociated`, and the plan gains `relations.date_stats`.
A `category_stats` result of a numeric category has a group for each of its values, up to
`deep.stats.max_distinct`, instead of its 30 most frequent values and `other`.

## Version 0.2.0, revision 8

Each dataset projection in `report.datasets[]` gains `relations` (`DatasetRelations`), holding
the deterministic mathematical deductions built from `analyses.deep` (`category_crosstab` and
`pearson_correlation`) and column exposure settings (`mask`/`hide`) when `build_profile` /
`attach_summaries` runs:

- `status` (`complete`, `empty`, `unavailable`), `available` (`bool`), and `summary` counters
  (`equivalence_class_count`, `categorical_count`, `primary_count`, `secondary_count`,
  `correlation_count`, `primary_correlation_count`, `withheld_count`);
- `equivalence_classes`: connected components of exact `1-1` value bijections (`0` exceptions,
  `purity_forward == 1.0`, `purity_reverse == 1.0`, non-empty axes >= 2, empty `other` axes),
  with deterministic `canonical_column_id`, ordered `member_column_ids`, `cardinality`, and
  `relation_ids`;
- `categorical`: pre-structured contingency tables (`classes`, `rows` with cell `share`,
  `dominant`, `exception`, `exceptions`, `rules`, `provided_rules`), exact metrics (`baseline`,
  `purity_forward`, `purity_reverse`, `lift = purity_forward - baseline`, `cramers_v`,
  `corrected_cramers_v`, `stable`, `low_share`, `strength_code`, `low_signal`), relation kind
  (`equivalence`, `functional_dependency`, `near_functional`, `association`), graph redundancy
  links (`redundant_feature_of`, `mirror_of`, `equivalent_via`, `transitive_via`), and `tier`
  (`primary` | `secondary`) with closed `tier_reasons` codes (`redundant_feature`,
  `redundant_mirror`, `equivalent_member`, `transitive_relation`, `low_lift`,
  `unstable_no_rule`, `undefined_score`) and no free-text sentences;
- `correlations`: completed `pearson_correlation` pairs with `strength_code`, `low_signal`, and
  `tier` (`primary` | `secondary`);
- `exploration`: structured planner exploration counts (`tables`, `pairs`) for the dataset.

Any analysis involving a column with `exposure` set to `mask` or `hide` is omitted from
`equivalence_classes`, `categorical`, and `correlations` and counted in `summary.withheld_count`.
The HTML **Relationships** section reads `report.datasets[].relations` directly without
recomputing scores or groupings, and omits the section when rendering profiles from revision `7`
or earlier.

## Version 0.2.0, revision 9

Each dataset projection in `report.datasets[]` gains `insights_summary` (`DatasetInsightsSummary`),
holding deterministic salience scores, global ranking, and featured card selection built from
`analyses.deep` and column exposure settings (`mask`/`hide`) when `build_profile` /
`attach_summaries` runs:

- `status` (`complete`, `empty`, `unavailable`), `available` (`bool`), `max_featured` (`5`),
  `max_featured_per_family` (`2`), and `summary` counters (`total_cards`, `dataset_cards`,
  `column_cards`, `featured_cards`, `families_count`, `columns_covered`, `withheld_count`,
  `by_family` with `family`, `count`, `featured_count`, and `max_salience`);
- `dataset_items`: dataset-scoped insight items (`missing`, root `structure`) ordered by
  `FAMILY_ORDER` and `card_id` (`rank = 0`, `featured = true`);
- `column_items`: column-scoped (`scope = "both"`) insight items sorted deterministically by
  `(-salience, family_order, min_column_position, card_id)` with `rank = 1..N` and `featured`
  capped at `max_featured` (`5`) globally and `max_featured_per_family` (`2`) per family;
- closed machine-readable `metric_code` (`missing_record_share`, `variant_share`,
  `epsilon_squared`, `eta_squared`, `undefined`, `cramers_v`, `outlier_share`, `residual_share`,
  `redundant_share`, `unparsed_or_mixed_share`, `invalid_or_ambiguous_share`,
  `multiline_or_digit_share`, `mask_diversity`, `array_variation`), `metric_value`, normalized
  `salience` in `[0.0, 1.0]`, `accuracy`, `count`, `secondary_count`, and `withheld_exposure`,
  with zero natural-language sentences.

Exposure rules (`mask`/`hide`) match `dataset_insights`: withheld columns set
`withheld_exposure = true` (counted in `summary.withheld_count`), raw values and digests are
never emitted, `forms` (`sensitive_forms`) is omitted and counted in `withheld_count` when
`exposure == "hide"` or validated when `exposure == "mask"`, and `missing` items
omit withheld `missing_patterns` / `missing_matrix` members. The HTML **Insights** section
reads `report.datasets[].insights_summary` directly without recomputing salience or ranking,
and omits the section when rendering profiles from revision `8` or earlier.

## Version 0.2.0, revision 10

The report carries two new second-pass results under `analyses` (revision 7 of the
[second pass format](../scan/deep-format.md)):

- `date_delta`: elapsed duration (`second - first`) distribution between two date columns of the
  same temporal kind (`days` for calendar dates, `seconds` for datetimes), with sign counts
  (`negative`, `zero`, `positive`), `numeric` stats, `quantiles` and a `dense_counts` or `bins`
  histogram.
- `grouped_periods` (`grouped_temporal_distribution`): exact counts of a date column by `day`,
  `month` or `year` and by category class (`categories`, `periods`, `series`), with Cramér's V
  `association` over periods and named categories.

The second-pass settings under `analyses.deep.settings` gain `date_delta` (`max_columns`,
`max_work`, `max_candidates`, `automatic_pairs`, `explore_min_pairs`, `min_share`, `max_values`,
`bins`) and `grouped_temporal` (`max_categories`, `max_distinct`, `max_columns`, `max_work`,
`max_candidates`, `automatic_pairs`, `explore_min_rows`, `list_unassociated`), and the plan gains
`relations.deltas` and `relations.grouped_temporal`. Both analyzers have `automatic_pairs: 0` by
default, so `tabalyst report` without `--deep` keeps its existing plan.

### After Tabalyst 0.8.4 (revision 10)

- The scan settings of the report hold `csv.encoding: "auto"` by default: the
  encoding of a CSV file is detected from its first 4 MiB (`utf-8-sig`,
  `utf-16` after its byte order mark, else `cp1252`), and `source.encoding` names the codec used.

### After Tabalyst 0.8.5 (revision 10)

- `columns[].classification` reads the exact count of the analytical values of the
  second pass (`analytical_distinct`) before the count of the original values: an
  `identifier/id` whose analytical values it proves all different, with no missing
  position and not under a JSON array, becomes `identifier/unique_id`, with the
  evidence `analytical_distinct.distinct`. A value with a leading space no longer
  keeps such a column an ID.
- The classification carries the trait `fixed_length` of the
  [Scan](../scan/format-changelog.md) (`rule_version` 5002).

## Version 0.2.0, revision 11

Each dataset gets an `understand` member: what the first group of the report,
Understand your data, prints (see [`understand`](json-profile.md#understand)).

- `overview`: records, columns, cells, present and missing cells, completeness,
  file size when the dataset is the whole file, exact duplicate records and
  empty records.
- `composition`: the columns by classification family, each with its types and
  columns, and by technical type, the largest first, with their shares, the
  classification types of its columns and whether they add anything (`declined`).
- `highlights`: the Data highlights, at most sixteen facts (the page shows
  eight first), one of each code in a fixed order, then further ones in turn, each with its columns, figures, accuracy and the place that shows it,
  and the candidates left out (`withheld`).
- `distributions`: the Key distributions, at most twelve charts (the page shows six
  first): categories, the main measure and the main date column, then other
  categories, numeric and date columns in turn, each with its classification
  `family`, their bars grouped in the profile, and the candidates not drawn (`skipped`).
  A histogram says whether its ranges are equal (`equal_ranges`); a highlight whose
  figures are estimated has the accuracy `approximate`.
- Every share of the member has six decimals and is never rounded to `0` or `1`
  when it is neither, so the page never prints `100.00%` for a dataset with a
  missing cell.
- `preview`: the records the Data preview shows first.
- Shares written in the profile's sentences (`summary.overview`) use two fixed
  decimals (`50.00%`, `more than 99.99%`), like every percentage of the report.

The report reads these figures from the profile instead of computing them when
it renders the page. A profile from revision 10 or earlier has no
`understand` member.

## Version 0.2.0, revision 12

Each dataset gets a `guide` member: the plain reading of the data, for a reader
who is not a specialist (see [`guide`](json-profile.md#guide)).

- `brief`: the facts of the summary that opens the Dataset overview.
- `columns`: the role of each column (what it can be used for) and notes on its
  blanks and its values.
- `priorities`: the findings and the exact duplicate records in the order to look
  at them, each with a level (`fix`, `decide`, `clean` or `check`).
- `clues`: unusual facts that no check calls an Error or an Issue, such as a date
  in the year 9999. They change no count of Errors or Issues.
- `sections`: one conclusion for each detailed section.

No other member changes. A profile from revision 11 or earlier has no `guide`
member.

## Version 0.2.0, revision 13

The [`guide`](json-profile.md#guide) member of each dataset groups what it already
holds in two new ways. No figure of another member changes.

- `themes`: the findings by theme (`completeness`, `uniqueness`, `validity`,
  `consistency`, `rare_values`), each with a state that tells "nothing found" from
  "not checked".
- `columns[].use` and `uses`: the role of each column in five groups (`identify`,
  `group`, `measure`, `time`, `describe`).
- `rule_version` is 2: in `sections`, the conclusion of the Column overview counts the
  columns by use, so a place now counts among the columns that can group the records.

A profile from revision 12 or earlier has none of these members.
