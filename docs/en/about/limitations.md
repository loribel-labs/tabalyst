---
title: Known limitations
description: What Tabalyst does not do yet during its beta, including JSON report limits, the duplicate detection budget and experimental JSON formats.
---

Tabalyst is in beta. This page lists what it does not do yet, so you can decide
whether it fits your data. Limitations are removed from this page when a
published release lifts them.

## Input

- **CSV, JSON, JSONL and Excel only.** `tabalyst report` and `tabalyst scan`
  read CSV, JSON, JSONL (`.jsonl`, `.ndjson`) and Excel (`.xlsx`, `.xlsm`) files;
  `tabalyst inspect` reads JSON, JSONL and Excel files; `tabalyst sample` reads
  CSV files only. The older `.xls`, `.xlsb` and `.ods` spreadsheets, XML,
  GeoJSON, compressed JSON, Parquet and databases are not supported; export
  them to CSV, or save a spreadsheet as `.xlsx`, first.
- **One table per Excel workbook.** Tabalyst analyzes the one sheet or named
  table that [Inspect](../inspect/excel.md) selects. When several are equally
  plausible, `scan` and `report` stop until you choose one with `--collection` or
  in the Inspect file. Blocks of a sheet separated by blank rows are not split
  into several tables, and total or note rows under the data count as records.
  The header is found in the first 50 rows of a sheet, by a rule measured on
  synthetic workbooks only; set `excel.header_row` when it picks the wrong row.
- **Excel cells.** Excel has one number type, so a whole number is read as an
  integer, even in a column of decimals. Dates are read as ISO text that the
  date detector recognizes, and a formula as its last calculated value. A real
  error cell (`#DIV/0!`) and a formula that was never calculated read as empty
  cells and cannot be counted. Merged cells keep their value in the top-left
  cell only, and a header on two levels is read as its last row. A workbook is
  read sheet by sheet into memory, about 0.9 byte per byte of sheet XML: a
  sheet above 1 GiB of XML is refused, and a million rows of eight columns takes
  about 4 seconds and 360 MB to read. Password-protected workbooks are refused.
- **One collection per JSON source by default.** Tabalyst analyzes the one
  collection of records that [Inspect](../inspect/json.md) selects.
  When several arrays are equally plausible, `scan` and `report` stop until you
  choose one with `--collection` or in the Inspect file. A JSON file that is a
  single object, a scalar or an array of plain values has no collection and is
  not turned into a one-row dataset. Inspect looks for arrays only through
  object keys, at most `scan.json.discovery_max_depth` (3) deep, and when it
  finds more than 100 it selects none. The relations between collections are not
  analyzed.
- **Inspect selects by size, not by name.** A collection is selected on its own
  when it is the only array of objects, or has at least 10 times more elements
  than the next one. A large table next to a much larger one, as in a relational
  export, can be selected without being the one you want: check the `selection`
  in the Inspect file.
- **Inspect observes the first records.** Its fields, depths and nesting come
  from the first 1,000 records of each collection; a field that appears later is
  found by the scan, not listed in the Inspect file. Inspect reads the whole
  source, so its time grows with the file size; on synthetic benchmarks, roughly
a tenth of the time of a scan.
- **No array explosion, no JSONPath.** Arrays never add records
  (`arrays.mode` is `preserve`), and collection paths use a limited syntax: keys
  from the root, ending with `[]`.
- **Inspect is for JSON, JSONL and Excel.** `tabalyst inspect` refuses CSV files.
- **JSON reports analyze scalar fields.** The columns of a JSON report are the
  fields holding strings, numbers, booleans or nulls. Objects and arrays appear
  only in its [JSON structure](../report/json.md#structure) section. A field
  absent from an object counts as missing, like a null or an empty value; when
  the object itself is absent, its fields are not counted as missing.
- **JSON integers.** Integers of more than 4,300 digits, the Python limit, make
  a JSON file invalid.
- **Invalid JSON stops everything.** A syntax error anywhere in a `.json` file,
  even after the records Inspect observed, fails the inspection and the scan:
  Tabalyst does not recover a damaged document. In a JSONL file, only the
  affected lines are excluded.
- **JSONL lines.** A line is read as UTF-8 and parsed as a whole, up to
  `scan.limits.max_line_bytes` (16 MiB, at most 256 MiB); parsing a line needs
  about 7 to 13 times its size in memory. A file of compressed or non-UTF-8
  text is not read.
- **One header row.** The first record is always the header.
- **Strict structure.** A record with too few or too many fields, or a blank
  line inside the data, stops the analysis of that file with an error.
  `tabalyst scan` and `tabalyst report` can exclude such records instead with
  the `tolerant` error policy (`scan.errors.policy`); the report then lists
  them in its `excluded_records` issue.
- **No recursive search.** `tabalyst report *.csv` reads the matching files of
  one folder; it does not search subfolders. The same applies to `sample` and
  `scan`.

## Size and performance

- **Duplicate rows have a budget.** Reports and scans read the file once as a
  stream, with memory bounded by the scan limits. Duplicate row detection
  stores about 80 bytes per distinct row, up to
  `scan.limits.max_tracked_records` (2,000,000 rows by default). Beyond it,
  later rows are compared only with the stored ones, so the report shows a
  lower bound such as `≥ 12`. Raise the limit for an exact count, or set
  `scan.records.duplicates` to `false` to skip the detection. The count is
  exact below the limit; to get the exact number of duplicate rows of a larger
  file, or the rows themselves, use [`tabalyst dedup`](../dedup/index.md).
- **Dedup compares whole rows, exactly.** [`tabalyst dedup`](../dedup/index.md)
  reads CSV files only and finds rows whose every cell is identical: it does
  not look for near duplicates, for duplicates on some columns only, or after a
  normalization, and it does not remove lines from the source. A source holds
  10,000,000 records by default. Past the memory budget (512 MiB by default) it
  continues on disk, which takes about twice as long. It does not check the
  space for its outputs before it starts, and it does not lock them: do not
  run two commands on the same outputs at once.
- **Compare has a limited scope.** [`tabalyst compare`](../compare/index.md) reads
  CSV files that have the same columns in the same order (up to 20 files
  against one reference, with an optional starting file), matches the rows by
  their order or by one key column, of which it compares the first row of each value,
  and compares the values as text, columns given to `--ignore` left out and numbers within an absolute
  `--tolerance` counted apart. It names the nature of each difference, value by
  value, without the rest of the column: some numbers stay ambiguous, and so do some dates unless `--date-order`
  gives their order, one for all the files or, with `--date-order-by`, one for each value of a column, or `--date-order auto` finds enough
  proofs of it. With `--columns`,
  it compares the measures of each column instead, with charts of the distributions when `--details` is given;
  numbers with more than 100,000 distinct values then need a second reading of the file. Its summary and its messages are in
  English only, and it has no Python function yet.
- **Derived files in patterns.** `tabalyst dedup` skips the files it wrote when
  a pattern finds them, but `report`, `scan` and `sample` do not yet: a pattern
  such as `*.csv` also reads `customers.unique.csv`. Name the sources, or write
  the Dedup outputs to another folder with `-d`.
- **No row-level progress.** Report and scan progress show the share of the
  file read, not a number of rows.
- **One reader per file.** Files of 16 MiB or more are analyzed by worker
  processes, but each file is read by a single process, which bounds the
  speed on very large files. Several files are processed one after another,
  not in parallel.

## Analysis

- **Types are hints.** Detected types describe the values; Tabalyst never
  converts or validates data against business rules.
- **Detector evidence not in reports.** The report shows what each detector
  recognized, with its formats, and the normalization variant groups of each
  column. The evidence examples and details of each detector are only in
  `tabalyst scan` documents.
- **Ambiguous dates stay ambiguous in a scan.** It never resolves values such as
  `02/03/2025` from other values of the column; set
  `scan.detectors.date.ambiguous_order` to read them one way. The second pass
  reads them in the order that the other dates of the column prove, when they all
  agree ([`deep.datetime.infer_order`](../reference/configuration.md)).
- **Syntax only.** Detectors check the form of values, never whether an
  address, number or code exists.
- **Rare late values on large columns.** On a column with more than
  `scan.detection.warmup_values` distinct values (10,000 by default), a
  detector that recognized none of the first ones, or only a few early ones
  (`scan.detection.rare_share`), stops testing the others, except about one
  value in 100. A rare email address, phone number or code that appears only
  later can go unnoticed, and a sensitive one is then not masked. Set
  `scan.detection.warmup_values` to `0` to test every value.
- **Missing values.** By default only empty and whitespace-only cells are
  missing. `NA`, `NULL` or `NaN` stay text unless you declare them in
  `scan.values.null_markers` in a [configuration file](../reference/configuration.md).

## Output and interfaces

- **Experimental JSON formats.** The [JSON profile](../report/json-profile.md), the
  [scan format](../scan/format.md) and the [Inspect format](../inspect/format.md) may
  change incompatibly between releases. No migration tool is provided: an
  Inspect file of another version is refused, and `tabalyst inspect --force`
  writes a new one. Check `format_version` and `format_revision` before reading
  a profile, a scan or an Inspect file.
- **Inspect files are yours to keep.** `tabalyst scan` and `tabalyst report`
  never write or change the Inspect file beside a source; only
  `tabalyst inspect` does. A source whose own name ends in `-inspect.json`
  cannot be used until renamed.
- **Changing commands.** Commands and options may change incompatibly while
  Tabalyst is in beta. Update often with `pip install --upgrade tabalyst`: this
  documentation describes the latest release.
- **Languages of the pages.** The HTML report and the Insights pages exist in
  English and in French (`--language fr`), and so do the Compare pages.
  The Scan and Sample pages exist in English only.
- **Raw data in outputs.** The report, the JSON profile and scan documents
  contain values from the source file, including a sample of rows in reports. Sensitive columns, such as email addresses and phone numbers,
  are not handled yet: every value is listed by default, and
  `scan.exposure.sensitive_values` can mask or hide those of the columns where a
  sensitive detector matches. Share the outputs as you would share the data.
- **Patterns are trusted.** Regular expressions of scan patterns run without a
  timeout.
