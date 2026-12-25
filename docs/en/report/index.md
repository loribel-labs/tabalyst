---
title: Tabalyst Report
description: Overview of Tabalyst Report, the tool that turns a CSV, JSON, JSONL or Excel file into an interactive HTML report and a JSON profile, with commands, outputs and options.
---

**Tabalyst Report** analyzes a CSV, JSON, JSONL or Excel file and produces an
interactive, self-contained HTML report and a JSON profile of the same
analysis. It reads the file once, as a stream, on your computer.

```console
tabalyst report customers.csv
```

This creates `customers.html` (the report), `customers.json` (the profile) and
`executions.json` (the run history) beside the source. Your data is never
modified or sent anywhere.

## Commands at a glance

| Use case | Command | Destination |
| --- | --- | --- |
| One file, automatic name | `tabalyst report data.csv` | `data.html` beside the source |
| One file, custom name | `tabalyst report data.csv -o report.html` | The file `report.html` |
| Several files, automatic names | `tabalyst report *.csv` | Beside each source |
| Several files, one directory | `tabalyst report *.csv -d reports/` | The directory `reports/` |
| One JSON file | `tabalyst report data.json` | `data.report.html` beside the source |
| One JSONL file | `tabalyst report events.jsonl` | `events.report.html` beside the source |
| One Excel workbook | `tabalyst report sales.xlsx` | `sales.report.html` beside the source |
| One page per column, and the charts | `tabalyst report data.csv --details` | The folder `data/` beside the report |
| From a scan document | `tabalyst report --scan data.scan.json` | `data.html` beside the scan |

## What the report shows

- Dataset dimensions, missing cells, duplicates and quality observations.
- A family and a type for each column (identifier, text, date, boolean...),
  with the evidence behind them, and the technical type with its error rates.
- A summary table with one row per column: its type, a sentence about its
  values, the missing share, its Errors and Issues with a preview of each, and
  its details; above it, the Findings and Errors and Issues cards.
- Numeric, date and string-length analysis, normalization and value
  distributions.
- Distinct values, representative examples, date formats and detected meanings
  such as enumerations, email addresses, phone numbers and postal codes.
- CSV record widths, quoting, encoding and delimiter configuration.
- Findings classified as issues or remarks, with every count labelled exact,
  at least, estimated or sample.
- Structural patterns of text columns.
- A bounded sample of raw rows (start, sampled and end), while every record is
  analyzed.

The report is built on [Tabalyst Scan](../scan/files.md). Values of
sensitive fields, such as email addresses, are shown by default; the
[exposure settings](../reference/configuration.md#sensitive-values-and-sampling)
mask or hide them. Ambiguous
dates stay ambiguous: the report shows the evidence without applying it. The
HTML works without a network connection or a CDN; only the [chart pages](charts.md)
of `--details` load a charting library from one.

## Language of the pages

The pages are written in English by default. `--language fr` writes the report, its
`--details` pages and the [Insights](../insights/index.md) pages in French:

```console
tabalyst report customers.csv --language fr
```

Only the words of the pages change. Values, column names, codes and the JSON profile
stay as they are, so the same file gives the same profile in every language. The
setting `report.language` (see [Report settings](../reference/configuration.md#report-settings))
sets it for every run, and the option wins over it. See
[`tabalyst report`](../reference/cli/report.md#options-for-every-format).

## Pages

- [Read the report](read-report.md): interpret every HTML section, its
  tables, indicators and limits.
- [Chart pages](charts.md): the interactive charts `--details` writes beside
  the report (`charts-missing.html` and `charts-relationships.html`).
- [Findings catalog](findings.md): every Error, Issue and Information
  finding, with its code, what it counts, its detail and its limits.
- [Types and patterns](../reference/types-and-patterns/index.md): shared
  types and detectors, with a dedicated [pattern catalog](../reference/types-and-patterns/patterns.md).
- [Create your first report](../get-started/first-report.md): a five-minute
  tutorial on a small CSV file.
- [Report CSV files](csv.md): names, batches, safe behavior and
  options.
- [Report JSON and JSONL files](json.md): JSON and JSONL sources, one
  collection of records per report.
- [Report Excel workbooks](excel.md): `.xlsx` and `.xlsm` sources, one table
  per report.
- [JSON profile](json-profile.md): the structure of the generated `.json` file,
  and its [changelog](profile-changelog.md).
- [Execution history](../reference/history.md): the `executions.json`
  file.
- [Configuration](../reference/configuration.md): adapt the analysis and the
  presentation.
