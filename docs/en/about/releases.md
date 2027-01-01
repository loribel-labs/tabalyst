---
title: Release notes
description: A short summary of what changed in each Tabalyst release from 0.1.x to 0.8.13.
---

## 0.8.13

The [Tabalyst Report](../report/index.md) page gets two shortcuts. At the top of the Quality
overview, [By theme](../report/read-report.md#by-theme) sorts the findings into five questions:
completeness, uniqueness, validity, consistency and rare values. A theme without a finding
says whether everything was checked or only a part.

Above the [Column overview](../report/read-report.md#column-overview), buttons keep the
columns of one use: identify, group, measure, place in time or describe.

Both are in English and in French. The findings and their counts do not change.

The JSON profile moves to
[revision 13](../report/profile-changelog.md#version-020-revision-13). This version does not read a
`report.json` written by an earlier one: run `tabalyst report` again.

## 0.8.12

[Tabalyst Compare](../compare/index.md) can now find the order of the day and the month by
itself. [`--date-order auto`](../compare/index.md#let-compare-search-for-the-order) reads the
reference and the starting file before the comparison. It keeps one order when every date
agrees, or finds the column that explains both orders, such as the source of the row. The
results show the rows that prove each order, and the options that give the same result
without a search. Without enough proof, the dates stay ambiguous and a warning says why.

Nothing is searched for unless you ask, and the counts of the other comparisons do not change.

The JSON document of the rows changes:
[revision 6](../compare/index.md#format-revisions) does not read like the one of 0.8.11.
Run earlier comparisons again. The document of `--columns` stays the same.

## 0.8.11

[Tabalyst Compare](../compare/index.md) can now read files that mix day-first and
month-first dates, such as a file put together from several sources. With
[`--date-order-by`](../compare/index.md#an-order-for-each-value-of-a-column), a column
such as the source gives the order of the dates of each row. The results count what each
order settled, and a warning says when it does not fit the dates.

With `--key`, the terminal now shows the progress of the search for
[changed keys](../compare/index.md#keys-that-were-probably-changed), which can take a
while on large files.

The JSON document of the rows changes:
[revision 5](../compare/index.md#format-revisions) does not read like the one of 0.8.10.
Run earlier comparisons again. The document of `--columns` stays the same.

## 0.8.10

[Tabalyst Compare](../compare/index.md) can now leave out what does not matter to
you. [`--ignore`](../compare/index.md#ignore-a-column) skips a column, such as an
update date, and
[`--tolerance`](../compare/index.md#accept-a-gap-between-two-numbers) accepts a gap
between two numbers, such as one cent. The results name the ignored columns and
count the accepted gaps apart.

With `--key`, a deleted row and an added one that are probably the same row under
[another key](../compare/index.md#keys-that-were-probably-changed), such as `00123`
and `123`, are pointed out. The counts of rows stay the same. With `--details`, the
page of a column shows
[how far its numbers or its dates moved](../compare/index.md#gaps-between-numbers-and-between-dates).

`--columns` now accepts `--details`: one page for each column draws
[its distribution in each file](../compare/index.md#distributions-of-the-columns)
and measures how far it shifts from the previous file.

The JSON documents of Compare change:
[revision 4](../compare/index.md#format-revisions) for the rows and
[revision 2](../compare/index.md#the-document-of---columns) for `--columns`. They do not
read like those of 0.8.9. Run earlier comparisons again.

## 0.8.9

[Tabalyst Compare](../compare/index.md) can now
[compare the columns of several files](../compare/index.md#compare-the-columns-of-several-files)
instead of their rows. `--columns` reads files with the same kind of content, such as
yearly exports, and tells what changed from one to the next: columns added or removed,
types, missing values, ranges and values.

What became of a starting file (`--start`) is easier to read. A date only written in
another format is counted apart from the new differences, and
[`--date-order`](../compare/index.md#dates-that-read-in-two-ways) settles the dates that
read in two ways, such as `03/04/2026`. A warning says when a column mixes both orders. The duplicates removed and the values emptied
have their own counts. The table of the columns can be sorted and filtered, the examples
can be filtered by status, and a chart shows the new differences.

The JSON document of Compare moves to
[revision 3](../compare/index.md#format-revisions), which does not read like
revision 2. Run earlier comparisons again.

The column pages of the report and of [Insights](../insights/index.md) have the same
logo as the other pages.

## 0.8.8

[Tabalyst Compare](../compare/index.md) now explains the differences between
CSV files. It names the
[nature of each difference](../compare/index.md#the-nature-of-a-difference)
(spaces, letter case, same number, other date...) and groups the changes that
repeat. It compares
[several files with one reference](../compare/index.md#several-files-against-one-reference),
side by side, and with `--start` it tells
[what became of a starting file](../compare/index.md#what-became-of-a-starting-file):
repaired, not touched, still different or new. `--details` adds
[pages with charts](../compare/index.md#charts-and-detail-pages), and
`--language fr` writes the pages in French. Every page has a sidebar, as in the
report.

Two behaviors change. A key repeated in a file no longer stops the command: the
first row of each key is compared and a warning counts the others. The JSON
document moves to [revision 2](../compare/index.md#format-revisions), which does
not read like revision 1: the results are in the list `compared`. Run earlier
comparisons again.

`--force` never replaces one of the files to compare any more. Up to 0.8.7, an
output path that led to one of them replaced it.

This documentation is now available in French.

## 0.8.7

[Tabalyst Report](../report/index.md) can now be read without knowing the
words of data analysis. A summary opens the report, each column gets a short
reading of what it can be used for, the findings are listed in the order to
look at them, and unusual facts are raised as questions. A glossary closes the
page. Nothing is removed: the technical figures stay. The JSON profile holds
this reading in [`guide`](../report/json-profile.md#guide) (Report revision
12).

The report and the [Insights](../insights/index.md) pages can be written in
French: add `--language fr`, or set `report.language`. English stays the
default, and the JSON profile is the same in both languages.

[Tabalyst Generate](../generate/insurance.md) fixes the Insurance files written
with `--locales en,fr`: the French files were empty or incomplete, and now hold
the same data as with `--locales fr`. The English tables of `--relational` no
longer keep three values in French: they read `completed`, `online` and
`partner`.

The [e-commerce example](../generate/ecommerce.md) no longer piles 5% of its
orders in the last four days: only the orders of the last five days are still
`Shipped`, about 0.4% of the default file. The same seed gives another file than
0.8.6. The duration shown by Report and Insights no longer counts the reading
of the source twice.

## 0.8.6

[Tabalyst Report](../report/index.md) opens on understanding the data. The
report reads in four groups: Understand your data, Data quality, Detailed
analysis and Technical reference. The first group shows the key figures of the
dataset, the composition of its columns by family and by technical type (a
click on a type keeps its columns only), up to sixteen data highlights and
twelve key distributions, then the Column overview and the Data preview. The
former Summary table is split into Column overview and
[Column quality](../report/read-report.md#column-quality). Every percentage has
two fixed decimals. The JSON profile holds these figures in
[`understand`](../report/json-profile.md#understand) (Report revision 11).
The classification settles a unique ID with the exact count of the analytical
values of the second pass and adds the `fixed_length` trait (catalogue 5): a
Scan written before is reused with a warning.

## 0.8.5

Adds a first version of [Tabalyst Compare](../compare/index.md): `tabalyst compare`
counts the rows deleted, modified and added between two CSV files with the same
columns, by the order of the rows or by a key column (`--key`), and writes a web
page and a JSON document.

The encoding of a CSV file is detected by default (`csv.encoding: auto`): each
file is read as UTF-8 (with or without a byte order mark), as UTF-16 after its
byte order mark, else as Windows-1252, from its first 4 MiB. A UTF-8 file with
a few stray bytes is never read as Windows-1252: the reading stops with a
message. An explicit `--encoding` is never replaced. A Scan written with the
former default `utf-8-sig` has another `config_sha256` and may be considered
stale.

## 0.8.4

[Tabalyst Generate](../generate/index.md) adds a generation period:
`--year`, or `--start-date` and `--end-date`, place the main date of every row
of [`crm`](../generate/crm.md), [`ecommerce`](../generate/ecommerce.md) and
[`insurance`](../generate/insurance.md) in a closed period, and the anomaly
profiles follow it. It also changes where the files go: the main CSV files
sit at the top of the destination and every other file (clean original, change
log, summary, ground truth, branch files, metadata) goes to a folder named
after its main file, with `--metadata` and `--no-metadata` to choose the
generation metadata. Scripts that read those files at the top of the
destination need their paths updated: see
[Generate output files and folders](../generate/outputs.md).

## 0.8.3

Adds [Tabalyst Insights](../insights/index.md) (`tabalyst insights`,
`tabalyst.generate_insights()`), writing an index page and a standalone dashboard
page for every column, including text and identifiers.
[Tabalyst Report](../report/index.md) reworks the
Relationships and Insights sections around deterministic JSON summaries
(`relations` and `insights_summary` in Report revision 10), and `--details`
adds the [`charts-relationships.html`](../report/charts.md) page with an
interactive graph and client-side filters. [Tabalyst Scan](../scan/deep.md) adds
`date_stats`, `date_delta`, and `grouped_temporal_distribution` in the second pass
(Deep revision 7).
[Tabalyst Generate](../generate/index.md) adds the
[`ecommerce`](../generate/ecommerce.md) example (US and Canada orders) and
enriches the cross-column rules of [`crm`](../generate/crm.md).

## 0.8.1

[Tabalyst Generate](../generate/index.md) unifies the main generated file name to
`insurance-main.csv` across all locales (retiring `insurance-principal.csv`), with
symmetric naming in multi-locale mode (`insurance-main-en.csv`, `insurance-main-fr.csv`).
Enriches the documentation with a dedicated `Locales and languages` section and a complete
column mapping table between English and French headers. The public showcase demo
`insurance-customers` and its interactive report are updated in English.

## 0.8.0

[Tabalyst Generate](../generate/index.md) delivers the complete **Insurance V2**
benchmark engine, transforming insurance customer generation into an open-source reference
testbed for data quality, sampling strategies and machine learning. Every scenario profile
automatically produces a ground-truth suite (`truth.csv`, `rules.json`, `metrics.json`,
`manifest.json`). Adds exact-count rarity levels (`rare_events`), normalized
relational database generation with 4 tables (`--relational`), operational row-order
biases (`--row-order`), missingness mechanisms (`missing_mechanisms`), temporal drift
and schema evolution (`schema_drift`), supervised fraud detection targets and
leakage-free partitions (`splits.csv`), and technical stress edge cases.
Generation is now in English by default (`--locales en`, `insurance-main.csv`,
English demographics and titles, English showcase demo), with French support (`--locales fr`).
Includes full Python API support and empirical benchmarks in `tabalyst-lab`.

## 0.7.7

[Tabalyst Sample](../sample/index.md) gains the [`mixed`](../sample/mixed.md)
method: `--first-rows`, `--random-rows` and `--last-rows` keep the start of
the file, a random draw of the other rows and the end, without any row kept
twice. [Tabalyst Generate](../generate/index.md) shows a progress by rows for
`insurance` and `crm` as it does for `computer`.

## 0.7.6

[Tabalyst Report](../report/index.md) counts the combinations of missing
values of a dataset (`missing_patterns`, in the second pass), names the blocks
of columns that go missing together in the report, and `--details` writes a
first [chart page](../report/charts.md), `charts-missing.html`, with an UpSet
plot of those combinations. `--details` now runs the second pass, as `--deep`
does, and the chart pages load Apache ECharts from a CDN (pinned by its SRI
hash); `report.html` still loads nothing from outside. The second-pass document
is at revision 5 and the Report profile at revision 6.

## 0.7.5

[Tabalyst Generate](../generate/index.md) ties the columns of its examples
together, so the files can test analyses across columns: CRM deal amounts,
probabilities and stages, dates in order and sales territories; Insurance
travel contracts, claims and premiums by age; Computer reviews that come with
time. The clean files hold no exception to these rules, and every example gets
a `rule_breaks` profile that breaks them on purpose, each change named in the
change log. The same seed gives different files than with 0.7.4. No JSON format
changes.

## 0.7.4

[Tabalyst Sample](../sample/index.md) gets a second stratified method.
`stratified-balanced` keeps up to `--per-value N` random rows of each value of
one or several fields, and all of a smaller value, so that rare values are well
represented; its size follows from the data. `stratified` now keeps at least one
row of each value, and stops with a clear error when the size asked for is under
the number of values (before, a rare value could get no row, so a sample can
differ from one made with 0.7.3). No JSON format changes.

## 0.7.3

[Tabalyst Generate](../generate/index.md) is much faster for Computer (30,000
rows with errors in two languages in about 17 seconds instead of 8 minutes, and
faster again with several processes) and easier to use for one dataset. `-o` writes a single
Computer CSV, with errors when you give an anomaly profile (`--anomaly-profile`);
`--locales en` or `--locales fr` writes one language; `--anomaly-profile` takes
several profiles to get one variant of each; `--workers` sets the number of
processes. The command shows its progress, with the time left, and ends with a
timing report. The same seed still gives the same data, and no JSON format
changes.

## 0.7.2

Report tells the repetitions of an identifier column that exact copies of whole
rows explain from those between distinct records (`identifier_uniqueness`,
`report --dedup-report`), with a non-binding near-unique reading. The second
pass can count the copies of rows and the distinct values after normalization
(`scan --deep`). Report moves to format revision 5 and the second pass to
revision 4, so older documents must be made again.

## 0.7.1

Adds [Tabalyst Dedup](../dedup/index.md): `tabalyst dedup` finds the exact
duplicate rows of CSV files and writes the unique rows, the repeated rows and
a JSON report, with batches, incremental runs and the Python API
(`dedup_csv`, `generate_dedups`).

## 0.7.0

Reworks Scan and the JSON formats: samples with stated accuracy, inferred
patterns, observations, a Scan web page and a second pass (`scan --plan`,
`scan --deep`) that Report chooses automatically when it pays. Adds smart
samples (`sample --sample-method smart`). Scan and Report move to format
revision 4, so older documents must be made again. Generate now reads package
directories instead of `definition_version: 1` files and adds the Computer
example.

## 0.6.2

Adds [Tabalyst Generate](../generate/index.md) for synthetic CSV datasets from
YAML definitions, with packaged CRM and insurance examples and optional logged
anomaly variants.

## 0.6.1

Makes choosing an Excel table or collection easier. Reorganizes the documentation.

## 0.6.0

Adds support for Excel workbooks.

## 0.5.1

Chooses a JSON collection from `report` and from `inspect`'s own output.

## 0.5.0

Adds Tabalyst Inspect and JSON Lines support.

## 0.4.4

Fast default CSV scans.

## 0.4.3

First beta release.

## 0.4.2

Makes scans several times faster on large files.

## 0.4.1

Adds adaptive detection for columns with many distinct values and a report time
that includes the scan.

## 0.4.0

Introduces Tabalyst Scan, a streaming analysis engine for CSV and JSON.

## 0.3.0

Introduces Tabalyst Sample.

## 0.2.0

Introduces a command-oriented toolkit: `tabalyst report INPUT... [OPTIONS]`.

## 0.1.x

First packaged releases.
