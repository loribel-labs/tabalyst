---
title: JSON profile
description: "Structure of the JSON profile written by tabalyst report: a scan document with a report block, its columns, its findings and format versions."
---

Each `tabalyst report` run writes a JSON profile next to the HTML report, with
the same name: `orders.html` comes with `orders.json`. For a JSON source, the
default names are `orders.report.html` and `orders.report.json`, so the profile
never replaces the source. The profile holds the
complete analysis result; the HTML report is rendered from it. Use it to read
Tabalyst results from scripts or other tools.

The profile is written without indentation unless `output.json_indent` is `true`
in the [configuration](../reference/configuration.md#output-settings).

The profile is a [scan document](../scan/format.md) with an added `report`
block. Everything the scan measured stays where the scan puts it, at the same
paths (`datasets[].fields[]`, `source`, `config`, `scope`, `diagnostics`), and
the `report` block adds what the report presents: its settings, the summary
of each dataset and the projections of its columns. A tool that reads scan
documents reads the profile too: see [Reading the base](#reading-the-base).

The format is **experimental**: it can change incompatibly between releases.
Always check `format_version` and `format_revision` first. This page describes
format `0.2.0`, revision `12`.

## Example

A shortened profile for a five-row `orders.csv`:

```json
{
  "format": "tabalyst.report",
  "format_version": "0.2.0",
  "format_revision": 13,
  "engine": { "...": "versions of the engine and the detectors" },
  "status": "complete",
  "run": { "...": "start, duration and timings of the scan" },
  "source": {
    "format": "csv",
    "name": "orders.csv",
    "size_bytes": 274,
    "sha256": "7d426449...",
    "encoding": "utf-8-sig",
    "csv": { "delimiter": ",", "...": "header, quote, BOM, line ending" }
  },
  "config": { "...": "the effective scan settings" },
  "config_sha256": "e3b0c442...",
  "scope": { "records_read": 5, "records_analyzed": 5 },
  "datasets": [
    {
      "id": "rows",
      "kind": "table",
      "record_count": 5,
      "fields": [ { "id": "column_3", "display": "amount", "...": "facts" } ]
    }
  ],
  "diagnostics": [],
  "report": {
    "generated_at": "2026-10-06T12:00:00Z",
    "generator": { "name": "tabalyst", "version": "0.7.0" },
    "processing_seconds": 0.0098,
    "config": { "string_analysis": {}, "value_examples": {} },
    "base_scan": {
      "format": "tabalyst.scan",
      "format_version": "0.2.0",
      "format_revision": 4,
      "engine_version": "0.7.0",
      "source_sha256": "7d426449...",
      "config_sha256": "e3b0c442...",
      "facts_sha256": "91ab0c55..."
    },
    "datasets": [
      {
        "id": "rows",
        "kind": "table",
        "summary": {
          "row_count": 5,
          "column_count": 6,
          "missing_count": 2,
          "duplicate_row_count": 1
        },
        "date_summary": { "...": "present when a column contains dates" },
        "columns": [
          {
            "id": "column_3",
            "name": "amount",
            "path": "amount",
            "position": 3,
            "inferred_type": "mixed",
            "type_counts": { "number": 3, "text": 1 },
            "type_confidence": 0.75,
            "missing_count": 1,
            "missing_percent": 20.0,
            "distinct_count": 3,
            "examples": ["25.00", "12.50", "not available"],
            "classification": {
              "family": "other",
              "type": "mixed",
              "basis": "fallback",
              "state": "established",
              "traits": [],
              "evidence": [
                {
                  "source": "technical_type",
                  "id": "mixed",
                  "role": "supports",
                  "scope": {
                    "population": "present_values",
                    "of": 4,
                    "partial": false,
                    "accuracy": "exact"
                  }
                }
              ],
              "alternatives": [],
              "rule_version": 5002
            },
            "detectors": []
          }
        ],
        "structure": null,
        "relations": { "...": "deduced relationships" },
        "insights_summary": { "...": "ranked insights summary" },
        "understand": { "...": "figures of the Understand your data group" },
        "guide": { "...": "plain reading of the data" }
      }
    ]
  }
}
```

## Top-level fields

| Field | Type | Content |
| --- | --- | --- |
| `format` | string | `"tabalyst.report"`; a scan document has `"tabalyst.scan"` |
| `format_version` | string | Experimental format family, `"0.2.0"` |
| `format_revision` | integer | Revision of the report within the family, increased for each structural or semantic change |
| `engine`, `status`, `run`, `source`, `config`, `config_sha256`, `scope`, `diagnostics` | | The scan base, as in a [scan document](../scan/format.md). `config` is the effective scan configuration, the one recorded in the scan document for a report built with `--scan`. `source` is the file the scan read |
| `datasets` | array | The scan datasets, with their records and fields: the measured facts. The samples of the fields are reduced (see [Reduced samples](#reduced-samples)) |
| `derived` | object | Optional: the [inferred patterns](../scan/format.md#inferred-patterns) of the scan, carried as they are because the reduced samples cannot compute them again |
| `observations` | object | Optional: the [observations and limits](../scan/format.md#observations-and-limits) of the scan, carried as they are. The report reads its quality findings and its limits from them (see [Findings](#findings)) |
| `analyses` | object | Optional: what the [second pass](../scan/deep.md) did for this report (see [`analyses`](#analyses)) |
| `report` | object | What the report adds (see below) |

## `analyses`

The report runs a second pass by itself when the planner finds an analysis useful
and cheap, and `--deep` forces it. This member says what happened and holds the
[second pass document](../scan/deep-format.md) of the run, whole:

| Field | Content |
| --- | --- |
| `mode` | Who decided: `auto` (the planner), `forced` (`--deep`, or `deep.mode` set to `force`) or `off` (`deep.mode` set to `off`) |
| `outcome` | `ran` (analyses were computed), `reused` (the stored results of an earlier run were enough), `nothing_selected`, `disabled`, `unavailable` (analyses that need the source could not read it) or `failed` (an automatic second pass met an error and the report goes without it) |
| `reason` | Why, for `disabled`, `unavailable` and `failed`; a sentence |
| `deep` | The second pass document: its `plan` lists every candidate analysis with the decision on it and its reason (kept, already answered by the scan, or left out), and `analyses` holds the results, each with its `status` and `reason`. A candidate of the plan holds `id`, `analyzer`, `dataset`, `field`, `display`, `partner` (for a pair of columns), `applicability` and `selection`; its costs, execution and parameters are in the second pass document written beside the scan. `plan_id` is the identity of that whole plan |

The results include the correlation of the pairs of numeric columns that the plan kept
(`pearson_correlation`, see [Correlation between two columns](../scan/deep.md#correlation-between-two-columns)):
an entry of `analyses` names both fields (`field` and `partner`) and the plan has a
`relations` member that says which columns were explored. The tables of a category against
a feature (`category_crosstab`, see [A category against a feature](../scan/deep.md#a-category-against-a-feature-of-another-column))
are there too, with `partner` the column of the feature and `relations.tables` in the plan, and so are the
numbers of a column by category (`category_stats`, see [The numbers of a column by
category](../scan/deep.md#the-numbers-of-a-column-by-category)), with `partner` the numeric column and
`relations.stats` in the plan. The shape of the numbers (`numeric_shape`, see [The shape of the
numbers](../scan/deep.md#the-shape-of-the-numbers)) and the parts of the dates (`datetime_parts`, see [The
parts of the dates](../scan/deep.md#the-parts-of-the-dates)) are entries of `analyses` too, and so are the
drift of a column along the file (`position_drift`, see [A column along the file](../scan/deep.md#a-column-along-the-file))
and the columns that miss a value together (`missing_matrix`, see [Columns that miss a value
together](../scan/deep.md#columns-that-miss-a-value-together)), with the combinations of missing values of a
dataset under the field `$` (`missing_patterns`, see [Combinations of missing
values](../scan/deep.md#combinations-of-missing-values)), as are the lengths of the arrays and the sets of
keys of the objects of a JSON file (`array_profile` and `structure_variants`, see [Arrays and sets of keys in
JSON](../scan/deep.md#arrays-and-sets-of-keys-in-json)), the words and lines of long texts and their fingerprints
(`text_profile` and `fingerprint_distinct`, see [Long texts](../scan/deep.md#long-texts)) and the masks and classes of
a masked column (`sensitive_forms`, see [Sensitive columns without a
value](../scan/deep.md#sensitive-columns-without-a-value)), which never holds a value of that column.

A report built with `--scan` reads no source: the analyses that need it are
`skipped` with the reason `source_not_read`. A report written before the second
pass existed has no `analyses`, and its HTML has no Insights or Second pass
section. Each dataset's `insights_summary` block pre-computes salience scores,
ranking, and summary counters from `analyses`, while the full Insight cards
rendered in HTML are derived from `analyses` at render time and are not stored.

## `report`

| Field | Content |
| --- | --- |
| `generated_at` | UTC date and time of the report (ISO 8601) |
| `generator` | `name` (`tabalyst`) and `version` of the Tabalyst that wrote the report |
| `processing_seconds` | Scan and profile time, in seconds; when the scan was made by an earlier command (a scan document given with `--scan`, or a current scan reused), the scan duration recorded in the document plus the time to read it and build the profile |
| `config` | The presentation settings: `string_analysis` (`length_distribution_max_length` and `examples_per_length`; the length bounds are in the root `config.classification`), `value_examples` and `row_sample`. The analysis settings are the root `config`. See the [configuration](../reference/configuration.md) |
| `base_scan` | The identity of the scan base the report holds (see below) |
| `datasets` | One projection per dataset shown, identified by the dataset `id` (see below) |

A change of the presentation settings changes `report.config` and nothing
else: it never starts a new scan.

## `base_scan`

| Field | Content |
| --- | --- |
| `format`, `format_version`, `format_revision` | The format of the scan base, `tabalyst.scan` at its own revision: the root `format_revision` is the report's |
| `engine_version` | Version of the engine that scanned |
| `source_sha256`, `config_sha256` | SHA-256 of the source file and of the scan configuration |
| `facts_sha256` | SHA-256 of the facts of the base: the document without `run` and without the contents of the samples, of their strata by length and of the row samples. A report and the scan it comes from have the same value, whatever their presentation settings or sample sizes |

## Reading the base

`tabalyst.scan_document.load_base(path)` reads a scan document or a report and
returns the same `ScanResult` model: for a report it ignores `report`, and it
refuses a document whose base is not at the current revision or does not match
its `base_scan`. `load_document(path)` also says whether the file is a scan or
a report and what it can still be used for. A report can be sent alone: it is
read and rendered without the scan or the source.

## Reduced samples

The report keeps fewer sample values than the scan: at most
`report.config.value_examples.kept_per_column` distinct values per field (100 by
default), the ones of smallest hash priority: a subset of the scan's with the
same exact counts, and the same whatever the size of the scan sample. Each
`values.samples` block says how many it lists, `kept`, out of how many the scan
sampled, `of`. A scan has `kept` equal to `of`. The
[samples by length](../scan/format.md#samples-by-length) of a field keep their
lengths, counts and accuracy, and no values: each stratum has `kept` 0.
The [cases of the observed rules](../scan/format.md#cases-of-the-observed-rules)
keep their counts and no texts: each class has `kept` 0 and an empty `listed`.

The [row sample](../scan/format.md#row-sample) of a dataset (`records.sample`)
keeps its header and the rows `report.config.row_sample` asks for: the first
`start` rows, the last `end` rows and the `middle` rows of the interior with the
smallest priorities, 10 of each by default, an exact subset of the scan's rows.
`kept` says how many it lists and `of` how many the scan sampled.

A report with `kept` below `of` renders and is read like any scan base, but it
cannot be the input of a computation that reads samples: use the scan
document of the source for it.

## `report.datasets`

The projections of the scan datasets, in the order the report shows them. They
are summaries and choices of presentation computed from the facts of
`datasets[].fields[]`: a column here has the `id` of the scan field it
presents. A CSV file has one dataset, `rows`, whose records are the rows of the file;
so has an Excel workbook, whose rows are those of the table analyzed. A
JSON file has one dataset per collection analyzed, such as `$.customers[]`,
usually one: the collection selected by [Inspect](../inspect/json.md)
or named with `--collection`. A JSONL file has one dataset, `$[]`. Reports
built by the commands have no `$` dataset for the rest of the document. See the
[scan format](../scan/format.md) for the datasets of a scan.

| Field | Type | Content |
| --- | --- | --- |
| `id` | string | Dataset identifier: `rows`, `$` or a collection path such as `$.customers[]` |
| `kind` | string | `table` (CSV), `document` or `collection` (JSON) |
| `summary` | object | Dataset-level counts (see below) |
| `date_summary` | object or `null` | Dataset-level date counts, when at least one column contains date values |
| `columns` | array | One profile per column, in file order for CSV and in order of discovery for JSON |
| `structure` | object or `null` | Paths of a JSON dataset, containers included (see below); `null` for CSV files |
| `table` | object | What the Column overview and Column quality tables and the quality overview cards print for the dataset: `error_count`, `issue_count`, `observation_count` (columns by flag), `signals` (one entry per finding code and unit, with the columns behind its total) and `quality` (columns with Errors, with Issues only and with no finding) |
| `relations` | object or `null` | Pre-computed mathematical deductions and contingency tables built from `analyses.deep` and column exposure settings (see [`relations`](#relations)); `null` only in profiles from revision `7` or earlier |
| `insights_summary` | object or `null` | Pre-computed salience scores, ranking, and featured card selection built from `analyses.deep` and column exposure settings (see [`insights_summary`](#insights_summary)); `null` only in profiles from revision `8` or earlier |
| `understand` | object or `null` | What the Understand your data group prints: the dataset overview figures, the columns by family and type, the rows of the data preview (see [`understand`](#understand)); `null` only in profiles from revision `10` or earlier |
| `guide` | object or `null` | The plain reading of the data: summary, role of each column, order of the findings, clues and one conclusion per section (see [`guide`](#guide)); `null` only in profiles from revision `11` or earlier |

In a JSON dataset, a column is a field that holds strings, numbers, booleans
or nulls, named by its path: `email`, `address.city`, `orders[].total`.
Objects and arrays themselves are not columns, except the ones kept whole at
the `scan.json.flatten.max_depth` limit, which are columns of type `complex`.
A row is a record of the dataset.

## `summary`

Counts over the whole dataset:

- size: `row_count` (records), `column_count`, `cell_count` (the places a
  value could be: one per row and column for CSV; for JSON, the occurrences
  of each field plus the objects where it is absent);
- missing values: `missing_count`, `missing_percent`;
- normalization: `trim_count`, `collapse_internal_whitespace_count`;
- structure: `duplicate_row_count`, `empty_row_count`, `empty_column_count`,
  `constant_column_count`;
- `duplicate_row_status`: `complete`; `limited` when more distinct rows than
  `scan.limits.max_tracked_records` were read, `duplicate_row_count` then
  being a lower bound; or `disabled` when `scan.records.duplicates` is
  `false`, `duplicate_row_count` then being `null`;
- column families: `numeric_column_count`, `date_column_count`,
  `string_column_count`;
- type distributions: `inferred_type_counts`, `inferred_type_percents`,
  and, by classification, `type_family_counts`, `type_family_percents`,
  `type_counts` and `type_percents`: columns by family (key `identifier`)
  and by type (key `identifier/unique_id`).

Percentages are numbers from 0 to 100.

## `columns`

Each column profile always contains:

| Field | Content |
| --- | --- |
| `id` | Stable identifier from the position, such as `column_3`. Use it rather than `name`, which can be blank or repeated |
| `name` | Header text for CSV; the field path for JSON |
| `path` | Field path as displayed by the scan: the header text for CSV, a path such as `orders[].total` for JSON |
| `position` | Position in the file for CSV, in order of discovery for JSON, starting at 1 |
| `inferred_type` | `empty`, `complex`, `boolean`, `integer`, `number`, `date`, `text` or `mixed`. A column of dates is `date` even with several formats or ambiguous values. `complex` is a JSON column whose present values are all objects or arrays kept whole at the flatten limit; `type_counts` then counts `object` and `array` |
| `type_counts` | Number of present values of each type |
| `type_confidence` | Share of present values accepted by the inferred type, from 0 to 1. For `mixed` columns, the share of the largest type family; `null` for `empty` columns |
| `type_error_count`, `type_error_percent` | Values outside the inferred type; `null` for `mixed` columns. The percentage is over the analyzable (non-missing) values of the column |
| `missing_count`, `missing_percent` | Missing cells; for JSON, also the objects where the field is absent. The percentage is over the cells of the column (the rows of a CSV; for JSON, the occurrences of the field plus the objects where it is absent) |
| `normalization` | Values changed by each normalization stage and the variant groups (see below); missing cells are not counted |
| `distinct_count` | Number of distinct values after normalization, even for a masked column; `null` when a scan limit stopped the count |
| `classification` | The family and type of the column, with `basis`, `state`, `traits`, `evidence`, `alternatives` and `rule_version`. It is the `classification` of the scan field (see [Classification](../scan/format.md#classification)), refined by the second pass when it supplies a fact the scan lacked: an `identifier/id` whose distinct count the scan could not complete becomes `identifier/unique_id` when an exact distinct count of the second pass proves it, the count after normalization first (see [Exact distinct count](../scan/deep.md#exact-distinct-count)). A report without a usable second pass carries the classification of the scan |
| `summary` | What the Column overview and Column quality tables and the previews say about the column, built with the report and holding codes and numbers, never a sentence: `findings` (`missing`, `errors` and `issues`, each finding with its code, class, count, unit, population, share, accuracy and examples already through the exposure, and each list with its evaluation state and the checks behind it), `overview` (the profile and the facts of its sentence), `details` (representative values and measures), `values` (the inline examples and the value occurrences, complete or sampled, see `selection`), `finding_details` (the evidence behind the Issues of the Findings table: `variants`, the groups of spelling variants, `dates`, the pairs of formats that fit the same ambiguous values with the unambiguous values per day-month order and the formats read without doubt, and `patterns`, the dominant pattern and the minority ones with examples taken from a sample (absent for a masked or hidden column, which has no pattern), `lengths`, the dominant length and the other lengths of the column with their counts and example texts of each length, read from the scan's cases (the texts are masked or withheld by the exposure; the lengths and counts are not; `complete` says the examples are every distinct text of the length), `whitespace`, the cells each whitespace stage changed, the exact cells of each kind (`kinds`: `leading`, `trailing`, `repeated`, with `occurrences` and `complete`) and example texts of each kind from the scan's cases (the value keeps its whitespace), and `types`, the composition of a mixed column by technical type with the type it comes closest to (codes and counts, no value); a member is absent when the column has no observation of its rule), `flags` and, for an identifier column only, `identifier_uniqueness` (`null` for any other column): whether the ID is unique across all rows and after row deduplication, with the repetitions that exact copies of whole rows explain and those that remain between distinct records (among the rows that have an ID when some records lack one), a non-binding `near_unique` reading of the remaining ones (never a guarantee), the evidence behind each figure and the proofs refused. It holds codes and exact integers, never a sentence or an ID value, and does not change the classification or `identifier.repetition` (see [revision 5](profile-changelog.md#version-020-revision-5)). The words are written when the report is rendered |
| `exposure` | `mask`, `hide` or `show` for a sensitive column, the way its values appear in `summary` and the rows of the data sample; `null` otherwise |
| `detectors` | The detectors that recognized values of the column, in scan order (see below); empty when none did |

`summary.values.selection` is `complete` when all available frequencies are
listed. A primary `enumeration` keeps this complete list even above
`report.config.value_examples.full_distribution_max_distinct`, if the Scan frequency measure
is complete. Otherwise the profile uses a bounded diverse or random sample.

The statistics of a column are not repeated here: a column page and the HTML
report read them where the scan keeps them, in the field of `datasets` with the
same `id`.

| Statistics | Where |
| --- | --- |
| Numbers: `minimum`, `maximum`, `mean`, `median` (limited when a scan limit stopped it) | `numeric` of the field |
| Dates: valid, ambiguous and invalid counts, formats and ambiguity evidence | the `date` entry of `detectors` of the field, and `temporal` |
| Text: length statistics and distribution | `string_lengths` of the field |
| Presence, native types, missing breakdown, first and last values | `presence`, `native_types`, `missing` and `values` of the field |

The report shows ambiguous dates as the scan found them: the evidence per
day-month order (`DMY`, `MDY`) is shown and never applied, and the order is
resolved only by `scan.detectors.date.ambiguous_order`. The second pass reads them by the evidence of the
column in its own results (`datetime_parts`, `temporal_distribution`), which the Insights section says; the counts of the
scan do not change.

## `normalization`

What the scan's normalization did to the present values of the column. Raw
values are never changed.

| Field | Content |
| --- | --- |
| `trim_count`, `trim_percent` | Values changed by trimming surrounding whitespace. The percentage is over all the cells of the column, missing ones included, so it is lower than the share among text values |
| `collapse_internal_whitespace_count`, `collapse_internal_whitespace_percent` | Values changed by collapsing repeated internal whitespace, counted after trimming; same denominator as `trim_percent` |
| `stages` | One item per stage, in order: `raw`, `nfc`, `trim`, `collapse_whitespace`, `casefold`, `strip_accents` (see below) |
| `variant_group_count` | Normalized values written in at least two raw ways; `null` unless `variant_group_status` is `complete` |
| `variant_group_status` | `complete`, `limited` when a scan limit stopped the count and some stage changed a string, or `not_applicable` without text values |
| `variant_groups` | The largest groups (`scan.limits.max_variant_groups`), each with its comparison `key`, its occurrence `count`, `distinct_count` (raw spellings), `variants` (`value` and `count`, at most `scan.limits.max_variants_per_group`) and `truncated`; masked for a sensitive column, empty when hidden |
| `variant_groups_truncated` | `true` when more groups exist than are listed |

Each item of `stages` has:

| Field | Content |
| --- | --- |
| `stage` | Stage name; `raw` describes the values as read |
| `enabled` | `false` when the stage is turned off in `scan.normalization` |
| `changed_count`, `changed_percent` | Values the stage changed, given the previous enabled stage; `null` for `raw` and disabled stages |
| `distinct_count` | Distinct values after the stage; `null` unless `distinct_status` is `complete`. A stage that changed nothing has the count of the previous one, also when the scan limited it (see [Normalization stages](../scan/format.md#normalization-stages)) |
| `distinct_status` | `complete`, `limited`, `not_applicable` (no values) or `disabled` |

A variant group is an analytical equivalence, such as `Montréal`,
`montreal` and `MONTREAL`, not proof that the values mean the same thing.

## `detectors`

Each item describes what one scan detector recognized in the column. The
detectors that matched values or found ambiguous or invalid ones are listed,
as well as failed ones.

| Field | Content |
| --- | --- |
| `id` | Detector id, such as `email`, `date` or `pattern:order_id` |
| `status` | `complete`, or `failed` when the detector stopped with an error |
| `primary` | `true` for the scan's primary interpretation, the only detector that reached `scan.detection.minimum_share` |
| `eligible_count` | Values the detector could examine |
| `matched_count`, `matched_percent` | Values recognized, and their share of the eligible values |
| `ambiguous_count` | Values with more than one reading, such as `01/02/2026` |
| `invalid_count` | Values with the right shape but an impossible content, such as `2026-02-30` |
| `formats` | Formats found, each with `format`, `count` and `percent` of the eligible values |
| `coverage` | Complete Scan coverage, including tested, not tested and not matched counts; `null` for a failed detector |
| `evidence` | Bounded exposed examples for matched, ambiguous, invalid and not matched values; `null` for a failed detector |
| `details` | Detector-specific, exposure-controlled Scan metadata |
| `adaptive` | Adaptive detection skip and probe metadata, when applicable |

## Findings

The projections hold no list of problems: the report reads the findings of the
scan, which the document carries as it is. They are the same ones in the
`observations` block and in the pages of the HTML report.

- **Quality issues and remarks.** `observations.items` lists what the scan found,
  each with a `rule`, a `status` (`confirmed_issue`, `candidate_anomaly` or
  `informational`), the `field` and `dataset` it concerns, a `count` out of `of`
  and its `accuracy` (`exact`, `lower_bound` or `sample`). A column has quality
  issues when an item about its `field` is a confirmed issue or a candidate
  anomaly; a remark, such as missing values, is not an issue. See
  [observations and limits](../scan/format.md#observations-and-limits).
- **Limits.** `observations.limits` lists what the scan could not establish:
  `measure` (its place in the scan result, such as `values.cardinality`,
  `numeric.median` or `structure.paths`), `reason` (such as `distinct_limit`,
  `global_budget`, `value_too_long`, `field_limit`, `record_budget` or
  `memory_budget`), `limit` and `lower_bound`, a proven minimum when there is
  one. A limited measure is never presented as exact.
- **Diagnostics.** `diagnostics`, at the root, are the technical events of the
  scan, such as excluded records: `code`, `level`, `message`, `count`, `dataset`
  (`null` for the whole scan), `field` and up to `scan.errors.max_locations`
  `locations`.
- **Structure counts.** `datasets[].structure.untracked_observations` counts the
  values under paths beyond `scan.limits.max_fields` and
  `depth_truncated_observations` the values deeper than `scan.limits.max_depth`,
  counted but not analyzed.
- **Rows.** `datasets[].records.sample.rows` lists the rows the report shows, each
  with its logical `record` number, its `origins` (`start`, `middle`, `end`) and
  its `values` by field id.

Without an `observations` block (`scan.observations.enabled` is `false`) the
report says that the findings are not computed; it does not rebuild them.

## `structure`

The shape of a JSON dataset; `null` for CSV files.

| Field | Content |
| --- | --- |
| `record_types` | Number of records of each native type, such as `{"object": 60}` |
| `path_count` | Number of paths; `null` when `path_status` is `limited` |
| `path_status` | `complete`, or `limited` when the dataset has more paths than `scan.limits.max_fields` |
| `max_depth_seen` | Depth of the deepest analyzed value |
| `fields` | One item per path, in order of discovery, containers included (see below) |

Each item of `fields` has:

| Field | Content |
| --- | --- |
| `id` | Scan field id |
| `path` | Path from the record, such as `orders[].total` |
| `depth` | Number of path segments: `orders[].total` has depth 3 |
| `parent` | Path of the parent field, `null` at the record root |
| `native_types` | Occurrences of each JSON type: `object`, `array`, `string`, `integer`, `number`, `boolean`, `null` |
| `occurrences` | Values found at the path |
| `parent_type` | `record`, `object`, or `array` for array items |
| `parent_count`, `present_count`, `absent_count` | Parents that could hold the field, those that do and those that do not; `absent_count` is `null` for array items |
| `present_percent` | Share of the parents holding the field; `null` for array items, which count elements |
| `collection` | For an array analyzed as its own dataset, the id of that dataset |
| `arrays` | For arrays: `count`, `empty_count`, `minimum_length`, `maximum_length`, `mean_length` and `item_count`; `null` otherwise |
| `column` | `true` when the field is also listed in `columns` |

## `relations`

Deterministic mathematical deductions built for each dataset from
`analyses.deep` (`category_crosstab` and `pearson_correlation`) and column
exposure settings (`mask`/`hide`). It holds codes, column identifiers, counts,
ratios and pre-structured contingency matrices, never natural-language prose or
causal claims. The HTML **Relationships** section reads this block directly
without recomputing scores or groupings.

```json
{
  "status": "complete",
  "available": true,
  "summary": {
    "equivalence_class_count": 1,
    "categorical_count": 3,
    "primary_count": 1,
    "secondary_count": 2,
    "correlation_count": 1,
    "primary_correlation_count": 1,
    "withheld_count": 0
  },
  "equivalence_classes": [
    {
      "id": "eq:01",
      "canonical_column_id": "column_1",
      "member_column_ids": ["column_1", "column_2"],
      "cardinality": 3,
      "relation_ids": [
        "category_crosstab:rows:column_1>column_2:value"
      ]
    }
  ],
  "categorical": [ { "id": "...", "tier": "primary" } ],
  "correlations": [ { "id": "...", "tier": "primary" } ],
  "exploration": { "tables": [], "pairs": [] }
}
```

| Field | Content |
| --- | --- |
| `status` | `complete` when deductions are present, `empty` when no usable relation was found, or `unavailable` when `analyses.deep` did not run |
| `available` | `true` when `categorical` or `correlations` has at least one entry |
| `summary` | Aggregate counts: `equivalence_class_count`, `categorical_count`, `primary_count`, `secondary_count`, `correlation_count`, `primary_correlation_count`, and `withheld_count` (analyses omitted because a column is `mask` or `hide`) |
| `equivalence_classes` | Connected components of exact `1-1` value bijections (`feature` `"value"`, zero exceptions, `purity_forward == 1.0`, `purity_reverse == 1.0`, at least two non-empty classes, empty `other` axes), each with its deterministic `canonical_column_id`, ordered `member_column_ids`, `cardinality`, and `relation_ids` |
| `categorical` | Pre-structured `category_crosstab` items (`primary` first, then `secondary`) with `relation_kind` (`equivalence`, `functional_dependency`, `near_functional`, `association`), `tier`, `tier_reasons`, `strength_code`, `low_signal`, graph redundancy links (`mirror_of`, `equivalent_via`, `transitive_via`, `redundant_feature_of`), exact metrics (`baseline`, `purity_forward`, `purity_reverse`, `lift = purity_forward - baseline`, `cramers_v`, `corrected_cramers_v`, `stable`, `low_share`), normalized `classes` and `rows` (each cell with `count`, `share`, `dominant`, `exception`), `exceptions`, `rules`, and `provided_rules` |
| `correlations` | Completed `pearson_correlation` pairs with `strength_code` (`negligible`, `weak`, `moderate`, `strong`), `low_signal`, and `tier` (`primary` or `secondary`) |
| `exploration` | Structured planner exploration counts (`tables`, `pairs`) for the dataset |

A `categorical` relation gets `low_signal: true` when `lift < 0.02`, when
`stable` is `false` with no candidate `rules`, or when `corrected_cramers_v` is
`null`. Its `tier` is `secondary` whenever `tier_reasons` is non-empty
(`redundant_feature`, `redundant_mirror`, `equivalent_member`,
`transitive_relation`, `low_lift`, `unstable_no_rule`, `undefined_score`), and
`primary` otherwise.

Any `category_crosstab` or `pearson_correlation` involving a column whose
`exposure` is `mask` or `hide` is omitted from `equivalence_classes`,
`categorical`, and `correlations` and counted in `summary.withheld_count`.

## `insights_summary`

Deterministic salience scores, global ranking, and featured card selection built
for each dataset from `analyses.deep` and column exposure settings
(`mask`/`hide`). It holds closed codes, identifiers, counts, and normalized
salience scores in `[0.0, 1.0]`, never natural-language prose. The HTML
**Insights** section reads this block directly without recomputing salience
or re-ranking cards.

```json
{
  "status": "complete",
  "available": true,
  "max_featured": 5,
  "max_featured_per_family": 2,
  "summary": {
    "total_cards": 12,
    "dataset_cards": 1,
    "column_cards": 11,
    "featured_cards": 5,
    "families_count": 4,
    "columns_covered": 8,
    "withheld_count": 0,
    "by_family": [
      {
        "family": "drift",
        "count": 4,
        "featured_count": 2,
        "max_salience": 0.771751
      }
    ]
  },
  "dataset_items": [ { "card_id": "...", "rank": 0 } ],
  "column_items": [
    {
      "card_id": "...",
      "family": "drift",
      "scope": "both",
      "column_ids": ["column_1"],
      "salience": 0.771751,
      "featured": true,
      "rank": 1,
      "metric_code": "cramers_v",
      "metric_value": 0.771751,
      "accuracy": "exact",
      "count": 100000,
      "secondary_count": 1240,
      "withheld_exposure": false
    }
  ]
}
```

| Field | Content |
| --- | --- |
| `status` | `complete` when items are present, `empty` when no report-eligible insight was produced, or `unavailable` when `analyses.deep` did not run |
| `available` | `true` when `summary.total_cards > 0` |
| `max_featured`, `max_featured_per_family` | Selection caps applied to `column_items` (`5` globally, `2` per family) |
| `summary` | Dataset counters: `total_cards`, `dataset_cards`, `column_cards`, `featured_cards`, `families_count`, `columns_covered`, `withheld_count`, and `by_family` (`family`, `count`, `featured_count`, `max_salience`) |
| `dataset_items` | Dataset-scoped insight items (`missing`, root `structure`) ordered by family order and `card_id`, with `rank: 0` and `featured: true` |
| `column_items` | Column-scoped (`scope: "both"`) items sorted deterministically by `(-salience, family_order, min_column_position, card_id)` with `rank` `1..N` |

Each item in `dataset_items` and `column_items` carries `card_id` (matching
the rendered insight card ID), `analysis_id`, `family`, `scope`, `column_ids`,
`analyzer`, `salience`, `featured`, `rank`, closed `metric_code`,
`metric_value`, `accuracy`, `count`, `secondary_count`, and `withheld_exposure`.

Exposure rules match the rendered cards: withheld columns (`mask` or `hide`)
never emit raw values or digests and set `withheld_exposure: true` (counted in
`summary.withheld_count`); `sensitive_forms` (`forms`) is omitted and counted
in `withheld_count` when `exposure` is `hide`, and `missing` items omit
withheld members.

## `understand`

The figures of the first group of the report, Understand your data, computed
once for each dataset. It holds codes, counts, shares and column ids, never a
sentence: the page prints it as it is.

```json
{
  "rule_version": 2,
  "overview": {
    "records": 100000,
    "columns": 34,
    "cells": 3400000,
    "present_cells": 2977831,
    "missing_cells": 422169,
    "completeness": 0.8758,
    "size_bytes": 26315510,
    "duplicate_records": { "status": "complete", "count": 8 },
    "empty_records": 0
  },
  "composition": {
    "families": [
      {
        "family": "numeric",
        "count": 4,
        "share": 0.1176,
        "types": [
          {
            "type": "integer",
            "count": 2,
            "column_ids": ["column_3", "column_8"]
          }
        ],
        "column_ids": ["column_3", "column_8"]
      }
    ],
    "technical": [
      { "type": "text", "count": 24, "share": 0.7059, "declined": true }
    ]
  },
  "highlights": {
    "max_items": 16,
    "shown_items": 8,
    "glance_items": 6,
    "items": [
      {
        "code": "record_identifier",
        "column_ids": ["column_1"],
        "params": {
          "interpretation": "unique_after_row_deduplication"
        },
        "accuracy": "exact",
        "target": { "section": null, "column_id": "column_1" }
      }
    ],
    "withheld": []
  },
  "distributions": {
    "max_items": 12,
    "shown_items": 6,
    "items": [
      {
        "column_id": "column_22",
        "family": "temporal",
        "kind": "periods",
        "total": 90138,
        "accuracy": "exact",
        "source": "scan",
        "period": "1y",
        "bars": [
          {
            "label": "2016",
            "start": 2016,
            "end": 2016,
            "count": 1923,
            "share": 0.021334,
            "relative": 0.1403
          }
        ],
        "other": null
      }
    ],
    "skipped": []
  },
  "preview": { "row_count": 5, "records": [1, 2, 3, 4, 5] }
}
```

| Field | Content |
| --- | --- |
| `rule_version` | Version of the rules that build this block |
| `overview.records`, `overview.columns` | Records and columns of the dataset |
| `overview.cells` | Every cell position analyzed: records times columns for a table; for JSON, field occurrences plus absent positions under parent objects |
| `overview.present_cells`, `overview.missing_cells` | Cells with a value and cells without one |
| `overview.completeness` | Share of present cells, in `[0, 1]` with six decimals, never rounded to `1` while a cell is missing nor to `0` while one is present; `null` when the dataset has no cell |
| `overview.size_bytes` | Size of the source file when the dataset is the whole file (CSV, JSON Lines); `null` for a collection of a JSON file or a sheet of a workbook |
| `overview.duplicate_records` | Exact duplicate records beyond the first occurrence: `status` is `complete`, `limited` (`count` is a lower bound) or `disabled` (`count` is `null`) |
| `overview.empty_records` | Records with no value in any column |
| `composition.families` | One entry per classification family, the largest first: `count` and `share` of the columns, its `types` (each with its count and columns) and its `column_ids` in file order |
| `composition.technical` | One entry per technical type (`inferred_type`), the largest first, with its count and share of the columns, and its `types`: the classification types of its columns (`family`, `type`, `count`, `column_ids`), the largest first, and `declined`: false when its only type has the same code as the technical type (Integer of type `integer`), so that the page prints no line of types under it |
| `highlights.items` | The Data highlights, at most `max_items`, of which the page shows the first `shown_items` (and the Dataset overview the first `glance_items` as Key facts): one of each code first, in the order of the codes (below), then the further candidates of each code in turn (`measure` for a numeric column of a measure type other than the main one): `column_ids` the columns it names, `params` its figures and values, `accuracy` (`exact`, `lower_bound`, or `approximate` when a figure is estimated, such as a median read from classes), `target` the column (`column_id`) or the section (`section`) that shows it in full |
| `highlights.withheld` | Candidates left out, with `reason`: `exposure` (a masked or hidden column) or `cap` (past `max_items`) |
| `distributions.items` | The Key distributions, at most `max_items`, of which the page shows the first `shown_items`: up to two `categories` (the five most frequent values and `other`), one `histogram` of the main measure (at most 12 ranges, from the second pass; `equal_ranges` is `false` when the last range is narrower than the others) and one `periods` of the main date column (by year, or by five years beyond 30 years, the last period ending at the last year observed), then the other categories, numeric columns of a measure type (never a plain integer, often a code) and date columns in turn. `family` is the classification family of the column. Each bar has its `count`, its `share` of `total` (6 decimals, never rounded to `0` or `1` when it is neither) and its height `relative` to the largest bar |
| `distributions.skipped` | Candidates not drawn, with `reason`: `no_histogram`, `unequal_bins`, `no_years` or `single_year` |
| `preview.row_count` | Rows the Data preview shows first |
| `preview.records` | Record numbers of those rows |

Shares are rounded to six decimals, and `relative` to four. A family or a type
with no column is left out.

The codes of `highlights`, in their order: `record_identifier` (a column that
identifies each record), `temporal_coverage` (the span of the main date column:
`minimum`, `maximum`, `years`, `days`), `category_concentration` (two values that
make up at least half of a category: `values`, `share`), `equivalent_columns`
(`cardinality`), `determined_by` (a column that fixes another one, or its
`feature`, on every record: `rows_examined`), `main_measure` (`minimum`, `median`,
`maximum`), `complete_columns`, `constant_columns` and `empty_columns` (`count`,
`of`). A column whose exposure is `hide` never gives a value.

## `guide`

The plain reading of the dataset, computed once from the other members. It holds
codes, figures, column ids and values the exposure allows, never a sentence: the
report writes the sentences from them.

```json
{
  "rule_version": 2,
  "brief": [
    {
      "code": "contents",
      "column_ids": [],
      "params": { "records": 100000, "columns": 34 }
    }
  ],
  "columns": [
    {
      "column_id": "column_32",
      "role": "measure",
      "use": "measure",
      "params": {},
      "notes": [
        { "code": "mostly_empty", "params": { "missing": 0.87187 } }
      ]
    }
  ],
  "uses": [
    { "use": "measure", "column_ids": ["column_32"] }
  ],
  "themes": [
    {
      "theme": "validity",
      "state": "detected",
      "findings": [
        {
          "code": "semantic.invalid",
          "cls": "error",
          "total": 28,
          "unit": "occurrences",
          "lower_bound": false,
          "columns": 2
        }
      ],
      "column_ids": ["column_16", "column_18"],
      "incomplete_columns": 0
    }
  ],
  "priorities": [
    {
      "code": "semantic.invalid",
      "cls": "error",
      "level": "fix",
      "total": 28,
      "unit": "occurrences",
      "lower_bound": false,
      "share": 0.000147,
      "column_ids": ["column_16", "column_18"],
      "params": {}
    }
  ],
  "shown_priorities": 4,
  "clues": [
    {
      "code": "placeholder_date",
      "column_ids": ["column_23"],
      "params": {
        "end": "last",
        "year": 9999,
        "count": 2,
        "next_year": 2027
      }
    }
  ],
  "shown_clues": 6,
  "more_clues": 0,
  "sections": [
    {
      "section": "limits",
      "code": "limits_effect",
      "column_ids": [],
      "params": { "count": 7, "columns": 7 }
    }
  ]
}
```

| Field | Content |
| --- | --- |
| `rule_version` | Version of the rules that build this block |
| `brief[]` | Facts of the summary, in reading order: `contents`, `record_key`, `families`, `time_span`, `complete` or `completeness_concentrated` or `completeness_spread`, `duplicates`, `repeated_information`, `quality`, `start_with`. A fact that does not apply is absent |
| `columns[].role` | What the column can be used for: `key`, `reference`, `category`, `yes_no`, `constant`, `measure`, `whole_number`, `date`, `time`, `contact`, `place`, `web`, `text`, `repeated_text`, `mixed`, `empty` or `unknown`. It follows from the [classification](../scan/format.md#classification) and never replaces it |
| `columns[].notes[]` | `mostly_empty` (at least half of the cells without a value), `partly_empty` (at least 5%), `dominant_value` (one value holds at least 90%), `even_values`, `average_above` or `average_below` (the average is at least 1.25 times the median, or the reverse), `average_close`, `placeholder_date`, `withheld` (masked or hidden column) |
| `columns[].use` | The role in five groups: `identify` (`key`, `reference`), `group` (`category`, `yes_no`, `repeated_text`, `place`), `measure` (`measure`, `whole_number`), `time` (`date`, `time`) or `describe` (`contact`, `web`, `text`); `null` for `constant`, `mixed`, `empty` and `unknown` |
| `uses[]` | The columns of each use that has at least one |
| `themes[]` | Always five, in this order: `completeness`, `uniqueness`, `validity`, `consistency`, `rare_values` |
| `themes[].state` | `detected`, `none_detected` (every check that applies ran to its end), `partial` (nothing found, but some values were not checked), `not_assessed` or `not_applicable` |
| `themes[].findings[]` | One entry per finding code, class and unit, never added together. `completeness` counts `missing.values` and `presence.empty_column` with the class `information`: a missing value is no Error nor Issue. `uniqueness` adds `records.duplicates`, whose `columns` is 0 |
| `themes[].incomplete_columns` | Columns that a check of the theme did not completely look at |
| `priorities[]` | One entry per finding code and unit of `table.signals`, plus `records.duplicates`; ordered by level, then by share, then by count |
| `priorities[].level` | `fix` (an Error), `decide` (needs an answer about the source), `clean` (a simple rule is enough) or `check` (unusual, possibly right) |
| `priorities[].share` | Share of the values checked; `null` for a finding counted in groups |
| `clues[]` | `placeholder_date`, `rare_negative` (at most 1% of the numbers), `extreme_high` (a maximum at least 100 times the median), `near_miss_values` (a value at least 100 times rarer than the one it looks like), `empty_together` (several columns with the same number of cells without a value), `mostly_empty` |
| `shown_priorities`, `shown_clues` | How many the report shows before the others are opened |
| `more_clues` | Clues beyond the 24 the profile keeps |
| `sections[]` | One conclusion per section of the report: `section` is its anchor |

A masked or hidden column gives no value to this block: it has a role, its share
of blanks and the note `withheld`.

## Large integers

Counters and numeric statistics are JSON integers written with all their digits,
even beyond 2^53 (9,007,199,254,740,992). The HTML report writes them exactly
and compares them exactly. A tool that reads the file with `JSON.parse` in
JavaScript rounds integers beyond 2^53: use a parser that keeps large integers
(for example by reading them as `BigInt`), or read the file in a language with
arbitrary-size integers.

## Versioning

- `format_version` names the experimental format family. The current value is
  `"0.2.0"`.
- `format_revision` increases for each structural or semantic change. It does
  not change for report styling or performance improvements.
- Revisions can be incompatible, and no migration is provided. See the
  [JSON profile changelog](profile-changelog.md).

The profile contains values from the source file, in `examples` of the report,
and in the samples and the row sample of the base; only sensitive columns can be
masked (`scan.exposure.sensitive_values`). Share it as you would share the data.
