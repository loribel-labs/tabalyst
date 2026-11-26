---
title: Tabalyst Insights
description: What tabalyst insights writes for a CSV, JSON, JSONL or Excel file - a page with the table of every column and a page for each column - and how it relates to tabalyst report.
---

Tabalyst Insights writes a set of web pages to explore the columns of a file one by
one: a main page with the table of every column, and a page for each column. It
reads the file twice, always: the scan, then the [second pass](../scan/deep.md) that
counts exactly what the scan could only estimate.

```console
tabalyst insights customers.csv
```

```text
Analyzed 3,000 rows and 34 columns.
Insights: D:\work\customers.insights.html
Second pass (forced): 160 analyses, 160 computed, 0 reused.
```

This writes, beside the source:

```text
customers.insights.html
customers.insights.json
customers.insights/col-01-filiale.html
customers.insights/col-02-id-client.html
...
executions.json
```

Open `customers.insights.html` in a browser. Everything runs on your computer and
the pages work without a network connection.

Tabalyst Insights is new in this release: its first version shows the figures the
report already holds, and the pages of the columns will grow with charts suited to
each type of column.

## The main page

The main page shows the **Columns** table of the [report](../report/index.md), the
same one: for each column, its missing values, distinct values, inferred type, type,
type errors, issues and examples. Filter the columns by name, show only those with
quality issues or with observations, sort and filter each heading. Each column name
links to its page.

A JSON file with several datasets has a dataset selector, as the report does.

## The page of a column

The page of a column starts with its name, its position, its path and its type, read
in one sentence, then the number of errors and issues found. Its **Summary** gives:

- the analyzable values, the missing values and the exact distinct count;
- the median and the range of a numeric column;
- the findings, by kind: errors, issues and remarks;
- the type Tabalyst reads, with its traits and the types it could also be;
- for an identifier, whether each value is unique once the copied rows are set
  apart.

Links lead to the previous column, the next one and back to all the columns.

## The profile

`customers.insights.json` is the [JSON profile](../report/json-profile.md) that
`tabalyst report --deep` writes for the same file: the same format, with the results
of the second pass in `analyses`. The pages read it alone, never the source.

Insights and the report write files with different names, so both can stand beside
the same source: `customers.html` and `customers.json` belong to
`tabalyst report`.

## The second pass

Insights always runs the second pass, as `tabalyst report --deep` does. When it is
costly (several minutes, or more memory than the budget), Insights shows the estimate
and asks first; `--yes` starts it without asking, and outside a terminal a costly
pass stops with exit code `3` unless `--yes` is given. A configuration that sets
`deep.mode` to `off` is an error.

## Other files

```console
tabalyst insights orders.json
tabalyst insights shop.xlsx --collection Costs
tabalyst insights shop.xlsx --all-collections
tabalyst insights data/*.csv -d insights
```

A JSON, JSONL or Excel file writes `<name>.insights.html` too; `--all-collections`
writes `<name>.<collection>.insights.html` for every visible collection. Every option
is in the [command reference](../reference/cli/insights.md), and
`tabalyst.generate_insights()` does the same from [Python](../reference/python-api/insights.md).
