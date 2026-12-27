# Tabalyst

**Open-source Python toolkit for data profiling and data quality analysis.**

*Tools for unfamiliar data.*

Tabalyst helps you understand CSV, Excel, JSON and JSONL datasets with minimal
configuration. Detect missing values, duplicates, mixed types, data formats and
quality issues. Generate interactive HTML reports and structured JSON profiles,
entirely on your computer.

**Simple. Clear. Smart.**

## Quick start

Tabalyst supports Python 3.11, 3.12, 3.13, and 3.14.

```console
pip install --upgrade tabalyst
tabalyst report insurance-customers.csv
```

Save [`insurance-customers.csv`](https://github.com/loribel-labs/tabalyst/blob/main/examples/datasets/insurance-customers.csv),
a synthetic example, in your working folder, or use your own file. Explore the
interactive HTML report or use the generated JSON profile in your own
workflows. The same `pip` command installs Tabalyst or updates it.

Tabalyst is in beta. Commands and interfaces may change between releases.
Update before each new test.

## Tabalyst Websites

- [tabalyst.com](https://tabalyst.com/): the official website, with an interactive demo.
- [docs.tabalyst.com](https://docs.tabalyst.com/): the documentation, for people and for AI assistants.
- [Interactive report](https://tabalyst.com/examples/report.html): a real Tabalyst report you can explore in your browser.

## What can Tabalyst do?

| Tool | Purpose |
| --- | --- |
| [**Tabalyst Report**](https://docs.tabalyst.com/report/) | Generate interactive HTML profiling reports and JSON profiles |
| [**Tabalyst Insights**](https://docs.tabalyst.com/insights/) | Explore every column of a dataset, one HTML page per column |
| [**Tabalyst Scan**](https://docs.tabalyst.com/scan/) | Profile datasets and generate JSON and HTML scan summaries |
| [**Tabalyst Inspect**](https://docs.tabalyst.com/inspect/) | Discover and configure JSON collections and Excel tables |
| [**Tabalyst Sample**](https://docs.tabalyst.com/sample/) | Create random, stratified and smart CSV samples |
| [**Tabalyst Dedup**](https://docs.tabalyst.com/dedup/) | Find the exact duplicate rows of CSV files and write the unique and repeated rows |
| [**Tabalyst Compare**](https://docs.tabalyst.com/compare/) | Count the rows and values that changed between two CSV files |
| [**Tabalyst Generate**](https://docs.tabalyst.com/generate/) | Generate synthetic CSV datasets for testing and demos |

## Tabalyst Report

| Use case | Command | Destination |
| --- | --- | --- |
| One file, automatic name | `tabalyst report data.csv` | `data.html` beside the source |
| One file, custom name | `tabalyst report data.csv -o report.html` | The file `report.html` |
| Several files, automatic names | `tabalyst report *.csv` | Beside each source |
| Several files, one directory | `tabalyst report *.csv -d reports/` | The directory `reports/` |
| One JSON file | `tabalyst report data.json` | `data.report.html` beside the source |
| One JSONL file | `tabalyst report events.jsonl` | `events.report.html` beside the source |
| One Excel workbook | `tabalyst report sales.xlsx` | `sales.report.html` beside the source |
| Every table of a workbook | `tabalyst report shop.xlsx --all-collections` | `shop.costs.html`, `shop.sales.html`, ... beside the source |
| From a scan document | `tabalyst report --scan data.scan.json` | `data.html` beside the scan |

The simplest command keeps the source filename:

```console
tabalyst report customers.csv
```

It creates these files beside the source:

```text
customers.csv
customers.html
customers.json
executions.json
```

Add `--details` to write one HTML page per column and the chart pages, such as
the combinations of missing values and full column relationships (it also runs
the second pass), and `-o` to choose another HTML filename for one source:

```console
tabalyst report customers.csv --details
tabalyst report customers.csv -o customer-analysis.html
```

Existing outputs are never replaced silently: add `--force` when replacement is
intentional. A batch is checked for name collisions before any file is
processed, and a malformed file does not stop the others.

JSON, JSONL and Excel sources work the same way. When a JSON file or a workbook
holds several equally plausible collections, Tabalyst stops and prints one
command per candidate to copy, such as
`tabalyst report shop.xlsx --collection Costs`.

Useful options: `--delimiter`, `--encoding`, `--config`, `--workers`,
`--verbose`, `--quiet` and `--help`. `python -m tabalyst` accepts the same
commands.

Details: [Tabalyst Report](https://docs.tabalyst.com/report/),
[JSON and JSONL](https://docs.tabalyst.com/report/json/),
[Excel](https://docs.tabalyst.com/report/excel/),
[CSV batches and options](https://docs.tabalyst.com/report/csv/) and the
[`report` command reference](https://docs.tabalyst.com/reference/cli/report/).

### What the report analyzes

The report reads in four groups: Understand your data, Data quality,
Detailed analysis and Technical reference.

- An opening dashboard: the key figures of the dataset, the composition of its
  columns by family and by technical type, data highlights and key
  distributions, all computed in the JSON profile.
- A plain reading for people who are not data specialists: a summary of the
  dataset, what each column can be used for, the findings in the order to look
  at them with advice, unusual facts raised as questions, one conclusion per
  section and a glossary. The technical figures all stay.
- The report and the Insights pages in English (default) or French
  (`--language fr`); the JSON profile is the same in both.
- Dataset dimensions, missing cells, duplicates, and quality observations.
- A family and a type for each column (identifier, text, date, boolean...),
  with the evidence behind them, and the technical type with its error rates.
- For an identifier column, whether the ID is unique across all rows and after
  row deduplication: the repetitions that exact copies of whole rows explain
  are told apart from those between distinct records, with the evidence (the
  Scan, the second pass or a [Dedup](https://docs.tabalyst.com/dedup/) report),
  the case of missing IDs, and a non-binding near-unique reading of the few
  repetitions that remain.
- A Column overview with one row per column (its family and type, a sentence
  about its values and a few of them) and a Column quality table (its missing
  share and its Errors and Issues with a preview of each).
- Numeric, date, string-length, normalization, and value distributions.
- Distinct values, representative examples, date formats, and a type for each
  column, such as enumerations, email addresses, phone numbers, and postal codes.
- CSV record widths, quoting, encoding, and delimiter configuration.
- A bounded raw-data preview while every record is analyzed.

The report is built on Tabalyst Scan; values of sensitive columns can be masked
or hidden. Ambiguous dates stay
ambiguous; the report shows the evidence of the column without applying it. The
HTML report is self-contained and works without a CDN or network connection;
only the chart pages of `--details` load Apache ECharts from a CDN to draw.
The JSON profile contains the same canonical analysis result for scripts and
future Tabalyst tools. See
[how to read the report](https://docs.tabalyst.com/report/read-report/).

## Tabalyst Insights

Write a page with the table of every column of a file, and a page for each column:

```console
tabalyst insights customers.csv
```

```text
customers.insights.html
customers.insights.json
customers.insights/col-01-filiale.html
...
```

The main page shows the Columns table of the report; each column links to its
page, which gives its type, its missing and distinct values and its findings.
Insights always runs the second pass, as `tabalyst report --deep`, and asks first
when it is costly; `customers.insights.json` is the same profile. Its file names
never collide with those of `tabalyst report`. It takes the options of
`tabalyst report`, such as `-d`, `--collection` and `--all-collections`.

Details: [Tabalyst Insights](https://docs.tabalyst.com/insights/) and the
[`insights` command reference](https://docs.tabalyst.com/reference/cli/insights/).

## Tabalyst Scan

Describe every field of a CSV, JSON, JSONL or Excel file in one JSON document:

```console
tabalyst scan customers.csv
tabalyst scan orders.json --collection "$.customers[]"
tabalyst scan sales.xlsx --collection Orders
```

Scan reads a text file once as a stream, with bounded memory. An Excel sheet is
loaded into memory. It records for each
field its types, missing values, frequencies, statistics and the result of every
detector (dates, numbers with decimal commas, emails, URLs, phone numbers,
postal codes, currencies, UUIDs, IP addresses and more). It also writes
`customers.scan.html`, a page that shows the scan (`--no-html` skips it).

A second reading can provide exact distinct counts, frequencies, histograms,
medians, patterns, correlations and more, within the limits of your data. `--plan` shows what it would add and
cost without running it, and `--deep` runs it:

```console
tabalyst scan customers.csv --plan
tabalyst scan customers.csv --deep
```

`tabalyst report` decides by itself whether that second reading is worth its
cost, and says what it added. `tabalyst report` also reuses a stored scan
while the source is unchanged.

Details: [Scan CSV and JSON files](https://docs.tabalyst.com/scan/files/),
[the second reading](https://docs.tabalyst.com/scan/deep/),
[reading exact, estimated and limited results](https://docs.tabalyst.com/scan/reading-results/),
[scan storage and cache](https://docs.tabalyst.com/scan/cache/) and the
[scan format](https://docs.tabalyst.com/scan/format/).

## Tabalyst Inspect

A JSON file can hold several arrays, and an Excel workbook several sheets.
**Tabalyst Inspect** finds which array, sheet or table holds the records and
writes its answer in `<source>-inspect.json` beside the source:

```console
tabalyst inspect orders.json
tabalyst inspect sales.xlsx
```

The `config` section of that file holds the rules that `tabalyst scan` and
`tabalyst report` apply (collection, flatten settings, header row). Inspect is
optional: both commands inspect a source themselves, and stop with exit code
`2` and a list of candidates when the choice is ambiguous. Pass
`--collection` to choose.

Details: [Inspect JSON and JSONL files](https://docs.tabalyst.com/inspect/json/),
[Inspect Excel workbooks](https://docs.tabalyst.com/inspect/excel/) and the
[Inspect format](https://docs.tabalyst.com/inspect/format/).

## Tabalyst Sample

Create a smaller CSV without modifying the source:

```console
tabalyst sample customers.csv --sample-method random --rows 1000 --seed 42
tabalyst sample customers.csv --smart --rows 1000
```

Methods are `first`, `last`, `random`, `stratified` and `smart`. A smart sample
keeps the diversity of the file (rare values, extremes, formats, odd cases)
instead of its proportions, and writes a report of what it covers, so never
estimate the population from it. Sampling reads records as a stream.

Details: [Tabalyst Sample](https://docs.tabalyst.com/sample/).

## Tabalyst Dedup

Find the rows that occur more than once in a CSV file, without modifying it:

```console
tabalyst dedup customers.csv
tabalyst dedup "*.csv" -d deduped
```

Two rows are the same only when every cell is identical (case, spaces and
leading zeros count). Dedup writes, beside the source or in `-d`,
`customers.unique.csv` (every distinct row once, at its first place),
`customers.duplicates.csv` (each repeated row once) and, when a row occurs three
times or more, `customers.duplicates_all.csv` (every occurrence of the repeated
rows), plus `customers.dedup.json`, a report whose counts always add up. A file
without duplicate gets its report only. A batch also writes
`dedup.summary.json`; a file that is already processed and unchanged is skipped.

A result is exact or the file fails with a reason: the rows are kept in memory up
to a budget (`--memory-budget-mb`, 512 by default) and then on disk, a file may
hold 10,000,000 records by default (`--max-rows`), and nothing is ever
approximated. Dedup reads CSV files only and asks no question.

Details: [Tabalyst Dedup](https://docs.tabalyst.com/dedup/),
[batches and already processed files](https://docs.tabalyst.com/dedup/batch/),
[exactness, memory and limits](https://docs.tabalyst.com/dedup/limits/) and the
[`dedup` command reference](https://docs.tabalyst.com/reference/cli/dedup/).

## Tabalyst Compare

See what changed between two versions of a CSV file, without modifying them:

```console
tabalyst compare products.csv products-new.csv
tabalyst compare products.csv products-new.csv --key id
tabalyst compare products.csv products-new.csv --ignore stock --tolerance 0.01
tabalyst compare products.csv a.csv b.csv c.csv --key id
tabalyst compare 2023.csv 2024.csv 2025.csv --columns
```

Compare counts the rows deleted, modified and added and the values that differ
in each column, and names the nature of each difference (spaces, case, same number,
other date...). It prints a summary and writes `products-new.compare.html`, a
page with each value before and after, and `products-new.compare.json` beside the
compared file. Rows are matched by their order, or by a key column
with `--key`. `--details` adds pages with charts (they load Apache ECharts from a
CDN), one for each modified column, and the rows. Several files compared with the
same reference are shown side by side, in one page and one document. `--start` adds the
file they were made from, to count what was repaired and what is new. `--language fr`
writes the pages in French. `--ignore` leaves a column out and `--tolerance` accepts a gap
between two numbers; the results name the ignored columns and count the accepted gaps apart.
With `--key`, deleted rows probably found again under another key are pointed out.

`--columns` compares the columns of 2 to 20 files instead of their rows, such as yearly
exports, each file with the previous one: columns added or removed, types, missing values,
ranges of numbers and dates, new and gone values. With `--details`, one page per column draws its
distribution in each file and measures how far it shifts from the previous one.

Without `--columns`, the files must have the same columns in the same order. Only CSV files are
read, values are compared as text unless `--tolerance` is given, and there is no Python function yet.

Details: [Tabalyst Compare](https://docs.tabalyst.com/compare/) and the
[`compare` command reference](https://docs.tabalyst.com/reference/cli/compare/).

## Tabalyst Generate

Generate synthetic CSV data from a packaged example (`crm`, `ecommerce`,
`insurance` or `computer`) or from a Generate package:

```console
tabalyst generate --example crm -o crm-contacts.csv
tabalyst generate --example ecommerce -o ecommerce-orders.csv
tabalyst generate --example insurance --rows 3000 -d insurance-output/
tabalyst generate --example computer --rows 10000 -d computer-output/
tabalyst generate --example insurance --rows 3000 --anomaly-profile dirty_realistic -d insurance-dirty/
tabalyst generate --example computer --rows 30000 -o pcs.csv --anomaly-profile dirty_realistic
```

The main CSV files are written at the top of the destination and every other
file in a folder named after its main file: an anomaly profile writes the
altered CSV, with the untouched clean CSV, a cell change log and a summary in
its folder. A simple run writes one CSV; `--metadata` and `--no-metadata`
choose whether the generation metadata is written. `-o` writes one main file
and its folder, and `--anomaly-profile` accepts several profiles with `-d` to
get one variant of each. `--year`, or `--start-date` and `--end-date`, place
the main date of every row in a period (`crm`, `ecommerce` and `insurance`).
Computer rows are generated by
several processes from 5,000 rows (`--workers` sets the number), and the command
shows its progress and ends with a timing report.

Details: [Tabalyst Generate](https://docs.tabalyst.com/generate/),
[`examples/generate/README.md`](examples/generate/README.md) and the
[Computer package contract](docs/dev/generate/computer.md).

## Python API

The same operations are available without the CLI:

```python
import tabalyst

result = tabalyst.analyze("customers.csv", "customers.html")
batch = tabalyst.generate_reports(["*.csv"], output_dir="reports")
insights = tabalyst.generate_insights(["customers.csv"])
sample = tabalyst.sample_csv("customers.csv", method="random", rows=1000, seed=42)
dedup = tabalyst.dedup_csv("customers.csv")
scan = tabalyst.scan("orders.json")
inspection = tabalyst.inspect("orders.json")
```

Existing artifacts are never replaced silently: pass `force=True` when
replacement is intentional. Expected failures derive from
`tabalyst.TabalystError`. See the
[Python API reference](https://docs.tabalyst.com/reference/python-api/).

## Configuration

Configuration files are strict JSON, loaded only with `--config`:

```json
{
  "scan": {
    "csv": {"delimiter": ";", "encoding": "cp1252"},
    "values": {"null_markers": ["N/A"]}
  }
}
```

Explicit CLI or Python arguments override the configuration file, which
overrides Tabalyst defaults. See the
[configuration reference](https://docs.tabalyst.com/reference/configuration/).

## Local-first behavior and current limits

Tabalyst performs analysis locally and adds no telemetry or remote processing.
Generated JSON and HTML may contain source values and should be shared
accordingly.

Reports, samples, and scans read CSV, JSON and JSONL files as a stream, with
memory bounded by configurable limits; Dedup keeps the rows it has seen in memory
up to a budget, then on disk. An Excel workbook is read by sheet into
memory, and a sheet above 1 GiB of XML is refused. See
[limitations](https://docs.tabalyst.com/about/limitations/).

## Examples and development

The repository includes small and synthetic public examples under `examples/`.
See the [examples README](https://github.com/loribel-labs/tabalyst/blob/main/examples/README.md)
for regeneration commands.

```console
python -m pytest
python -m ruff check .
python -m build
```

Additional documentation:

- [Documentation site](https://docs.tabalyst.com/)
- [Architecture](https://github.com/loribel-labs/tabalyst/blob/main/docs/dev/architecture.md)
- [Release procedure](https://github.com/loribel-labs/tabalyst/blob/main/RELEASING.md)

Please report defects and feature requests through the
[GitHub issue tracker](https://github.com/loribel-labs/tabalyst/issues).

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

The documentation site publishes plain-text versions of its pages:
[llms.txt](https://docs.tabalyst.com/llms.txt) lists every page with a
one-line description, and
[llms-full.txt](https://docs.tabalyst.com/llms-full.txt) holds the whole
documentation in one file. Every page is also available as Markdown by adding
`.md` to its URL, for example
[report.md](https://docs.tabalyst.com/report.md).

## License

Tabalyst is released under the [Mozilla Public License 2.0](LICENSE).

Created by Gregory Borelli. Open source project by Loribel Labs.
