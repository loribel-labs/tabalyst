---
title: Tabalyst documentation
description: Documentation of Tabalyst 0.8.7, the open-source toolkit for reports, Insights, scans, samples, exact deduplication, CSV comparison and synthetic CSV generation.
---

Tabalyst is an open-source, local-first toolkit for understanding unfamiliar
structured data. Install it once and use its tools from the command line or
from Python:

- **[Tabalyst Report](report/index.md)** turns a CSV, JSON, JSONL or Excel file into an interactive
  HTML report and a JSON profile.
- **[Tabalyst Insights](insights/index.md)** writes a page with every column of a file and a page
  for each column.
- **[Tabalyst Scan](scan/index.md)** describes every field of a file in one JSON document.
- **[Tabalyst Inspect](inspect/index.md)** finds how to read a JSON, JSONL or Excel file.
- **[Tabalyst Sample](sample/index.md)** samples CSV files to create smaller datasets.
- **[Tabalyst Dedup](dedup/index.md)** finds the exact duplicate rows of CSV files and writes
  the unique rows, the repeated rows and every copy to new CSV files.
- **[Tabalyst Compare](compare/index.md)** counts what changed between two versions of a CSV
  file (first version).
- **[Tabalyst Generate](generate/index.md)** creates synthetic CSV datasets.

```console
pip install --upgrade tabalyst
tabalyst report customers.csv
```

This creates `customers.html` (the report), `customers.json` (the profile) and
`executions.json` (the run history) beside the CSV file. Everything runs on your
computer; no data is sent anywhere.

Tabalyst is in beta and changes often: run the first command again before each
new test. Commands and the JSON formats may still change between versions. This
documentation describes the latest release published on PyPI.

## What do you want to do?

| Goal | Page |
| --- | --- |
| Install or update Tabalyst | [Install Tabalyst](get-started/install.md) |
| Try it step by step | [Create your first report](get-started/first-report.md) |
| See a finished report | [Examples and demos](get-started/examples.md) |
| Report one or many CSV files | [Report CSV files](report/csv.md) |
| Report a JSON or JSONL file | [Report JSON and JSONL files](report/json.md) |
| Report an Excel workbook | [Report Excel workbooks](report/excel.md) |
| Explore the columns of a file one page at a time | [Tabalyst Insights](insights/index.md) |
| Choose which array of a JSON file is analyzed | [Inspect JSON and JSONL files](inspect/json.md) |
| Choose which sheet or table of a workbook is analyzed | [Inspect Excel workbooks](inspect/excel.md) |
| Describe every field of a file as JSON | [Scan CSV and JSON files](scan/files.md) |
| Cut a large CSV down | [Sample CSV files](sample/index.md) |
| Remove or list the exact duplicate rows of a CSV file | [Tabalyst Dedup](dedup/index.md) |
| See what changed between two versions of a CSV file | [Tabalyst Compare](compare/index.md) |
| Create synthetic CSV data | [Tabalyst Generate](generate/index.md) |
| Change delimiter, encoding or detection | [Configuration](reference/configuration.md) |
| Find a command or an option | [Command line (CLI)](reference/cli/index.md) |
| Use Tabalyst from Python | [Python API](reference/python-api/index.md) |
| Read a generated JSON file in a script | [JSON profile](report/json-profile.md), [scan format](scan/format.md), [Inspect format](inspect/format.md) |
| Know what is not supported yet | [Known limitations](about/limitations.md) |

## Sections

- **Overview**: this page.
- **[Get started](get-started/index.md)**: [install](get-started/install.md),
  [first report](get-started/first-report.md) and
  [examples and demos](get-started/examples.md).
- **Tabalyst Report**: [overview](report/index.md), [CSV](report/csv.md),
  [JSON](report/json.md) and [Excel](report/excel.md) guides, the [JSON profile](report/json-profile.md) and
  its [changelog](report/profile-changelog.md).
- **[Tabalyst Insights](insights/index.md)**: the main page, the column pages and
  [CLI options](reference/cli/insights.md).
- **Tabalyst Inspect**: [overview](inspect/index.md), the
  [JSON](inspect/json.md) and [Excel](inspect/excel.md) guides, the [Inspect format](inspect/format.md) and its
  [changelog](inspect/format-changelog.md).
- **Tabalyst Scan**: [overview](scan/index.md), the
  [guide](scan/files.md), the [scan format](scan/format.md), its
  [changelog](scan/format-changelog.md) and
  [query caches](scan/cache.md).
- **Tabalyst Sample**: [Sample CSV files](sample/index.md).
- **Tabalyst Dedup**: [overview](dedup/index.md), [batches and already processed
  files](dedup/batch.md), [exactness, memory and limits](dedup/limits.md), the
  [report format](dedup/format.md) and its [changelog](dedup/format-changelog.md).
- **Tabalyst Compare**: [overview](compare/index.md) and
  [CLI options](reference/cli/compare.md).
- **Tabalyst Generate**: [overview and examples](generate/index.md) and
  [CLI options](reference/cli/generate.md).
- **[Reference](reference/index.md)**: [command line](reference/cli/index.md),
  [Python API](reference/python-api/index.md),
  [configuration](reference/configuration.md),
  [execution history](reference/history.md) and the
  [glossary](reference/glossary.md).
- **[About Tabalyst](about/index.md)**: [concepts](about/concepts.md),
  [known limitations](about/limitations.md),
  [release notes](about/releases.md) and
  [contributing and issues](about/contributing.md).

## For AI assistants

To get help from an AI assistant, paste this prompt into a chat that can read
web pages:

```text
Read the complete Tabalyst documentation at
https://docs.tabalyst.com/llms-full.txt, then help me use Tabalyst well.
Ask me what my data looks like and what I want to learn from it, then suggest
the right commands and options. Base your answers only on that documentation.
```

If the assistant cannot open links, paste the content of the file instead.

This site publishes plain-text versions of its pages:

- [llms.txt](https://docs.tabalyst.com/llms.txt) lists every page with a
  one-line description.
- [llms-full.txt](https://docs.tabalyst.com/llms-full.txt) holds the whole
  documentation in one file.
- Every page is also available as Markdown by adding `.md` to its URL, for
  example [report.md](https://docs.tabalyst.com/report.md).
