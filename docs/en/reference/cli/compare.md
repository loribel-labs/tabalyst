---
title: "CLI: tabalyst compare"
description: "Every option of tabalyst compare, the files it writes, its exit codes and examples by row order, by key column, with several files, with a starting file and for large files."
---

```console
tabalyst compare REFERENCE COMPARED... [OPTIONS]
```

The simplest use:

```console
tabalyst compare products.csv products-new.csv
```

Counts the rows deleted, modified and added between two CSV files with the same
columns in the same order. Prints a summary and writes, beside the compared
file, `<stem>.compare.json` and the web page `<stem>.compare.html`. See
[Tabalyst Compare](../../compare/index.md) for the meaning of the counts and of the
nature of each difference.

Several files can be compared with the same reference and shown
[side by side](../../compare/index.md#several-files-against-one-reference).

The options of this command may change in the next releases.

## Options

| Option | Description |
| --- | --- |
| `REFERENCE` | The reference CSV file, the original (required) |
| `COMPARED` | The CSV file to compare with the reference (required), or several files, at most 20, which need `--key` |
| `-o`, `--output PATH` | Path of the JSON document. The web page goes beside it, with the extension `.html`. Default: `<stem>.compare.json` beside the compared file; with several files, `<reference stem>.compare.json` beside the reference |
| `--columns` | [Compare the columns](../../compare/index.md#compare-the-columns-of-several-files) instead of the rows: 2 to 20 files, each compared with the previous one. Writes `<first stem>.columns.json` and its web page beside the first file. An error with `--key`, `--start`, `--date-order`, `--date-order-by`, `--ignore`, `--tolerance`, `--max-examples`, `--method`, `--memory-budget-mb`, `--window` or `--yes` |
| `-k`, `--key COLUMN` | Match the rows by this column instead of their order. When a file repeats a value, only its first row is compared and a warning counts the others. Another warning counts the rows whose [key was probably changed](../../compare/index.md#keys-that-were-probably-changed) |
| `-s`, `--start PATH` | The [starting file](../../compare/index.md#what-became-of-a-starting-file) the compared files were made from, to count what is repaired, not touched, changed but still different, new, or only reformatted. Needs `--key` |
| `-l`, `--label TEXT` | Name of a compared file in the results. Give it once for each compared file, in the same order; with `--columns`, the first file has one too. Default: the file name |
| `--date-order dmy\|mdy\|auto`, `--date-order VALUE=dmy\|mdy` | How to read the [dates that read in two ways](../../compare/index.md#dates-that-read-in-two-ways), such as `03/04/2026`, in every file: `dmy` for the day first, `mdy` for the month first. Default: they stay ambiguous. Leave it out when a column or the files mix both orders: a warning says so. With `--date-order-by`, `VALUE=dmy` or `VALUE=mdy` is the order of the rows with this value; repeat it for each value. The order without a value is then for the other rows. `auto`, alone, [searches for the order](../../compare/index.md#let-compare-search-for-the-order) in the reference and the starting file, and for the column it depends on |
| `--date-order-by COLUMN` | The column whose value in the reference gives the [order of the dates of the row](../../compare/index.md#an-order-for-each-value-of-a-column), in every file. Needs at least one `--date-order VALUE=dmy` or `VALUE=mdy`, or `--date-order auto` to search for the order of each value. The results count what each order settled, and a warning says when it does not fit |
| `--ignore COLUMN` | A column [not to compare](../../compare/index.md#ignore-a-column), in any file. Repeat it for each column. The results name it, and the files must still have it. Not the key column |
| `--tolerance NUMBER`, `--tolerance COLUMN=NUMBER` | The [largest gap between two numbers](../../compare/index.md#accept-a-gap-between-two-numbers) that is not a difference, that number included, for every column or for one, which wins. Repeat it for each column. A plain number from 0 with a decimal point; no percentage. The values within it are counted apart |
| `--max-examples N` | Rows kept as examples for each kind of difference, in each compared file (default 100, at least 0). The modified rows are chosen so that every nature has some and, with `--start`, every status |
| `--method auto\|memory\|stream` | `memory` reads the files whole, `stream` reads them row by row. `auto`, the default, chooses from the memory budget |
| `--memory-budget-mb N` | Memory in MiB that chooses the method and sizes `stream` (default 1024, at least 1) |
| `--window N` | Reference rows that `stream` keeps ahead when it matches by order (at least 1). Default: sized from the memory budget. An error with `--key` or `--method memory` |
| `-y`, `--yes` | Start without asking when `--method memory` exceeds the budget |
| `--details`, `--no-details` | Also write the [detail pages](../../compare/index.md#charts-and-detail-pages) in the folder `<stem>.compare/`, with charts, one page for each modified column (at most 100) and the rows. With `--columns`, the [distributions](../../compare/index.md#distributions-of-the-columns) of each column, in `<first stem>.columns/`. Off by default. An error with `--no-html` |
| `--language TEXT` | [Language of the pages](../../compare/index.md#language-of-the-pages), `en` (default) or `fr`. The JSON document, the file names, the summary and the messages do not change |
| `--no-html` | Write the JSON document only |
| `--delimiter TEXT` | One-character CSV delimiter, for every file (default `,`) |
| `--encoding TEXT` | CSV text encoding, for every file. Default: detected for each file |
| `--force` | Replace a file at an output path that Compare did not write. Never one of the files to compare |
| `--help` | Show the options and exit |

An earlier result of Compare at the same path is replaced without `--force`. Any
other file is refused:

```text
Error: products-new.compare.json exists and is not a Compare document. Use --force to replace it.
```

Compare never replaces the reference, the starting file or a compared file, even with
`--force`. The JSON document and the web page are both checked before the
comparison starts, also when the path is written in another way or goes through a
link:

```text
Error: products.csv is one of the files to compare: Compare never replaces them, even with --force. Choose another path with --output.
```

With `--details`, the folder of the pages has the path of the JSON document without its
extension: `-o changes.json` gives `changes/`. The same rules protect its files, and they
are checked before the comparison starts.

The command takes file names, not patterns. It has no `-d` or `--config`
option.

## Examples

Rows in another order, matched by a column that identifies them:

```console
tabalyst compare products.csv products-new.csv --key id
```

Several files against the same reference, each with a name:

```console
tabalyst compare products.csv products-new.csv products-shop.csv --key id --label Site --label Shop
```

What a cleaning repaired in a starting file:

```console
tabalyst compare products.csv products-fixed.csv --start products-import.csv --key id
```

Without the update date, and with one cent accepted on every number:

```console
tabalyst compare a.csv b.csv --key id --ignore updated_at --tolerance 0.01
```

Another delimiter, and a name for the result:

```console
tabalyst compare a.csv b.csv --delimiter ";" -o changes.json
```

The columns of yearly exports, each year compared with the previous one:

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns
```

The same, with the distributions of each column:

```console
tabalyst compare 2023.csv 2024.csv --columns --details
```

The charts and a page for each modified column:

```console
tabalyst compare a.csv b.csv --key id --details
```

The pages in French:

```console
tabalyst compare a.csv b.csv --details --language fr
```

The JSON document only, with more examples:

```console
tabalyst compare a.csv b.csv --no-html --max-examples 1000
```

Large files, with a larger memory budget:

```console
tabalyst compare a.csv b.csv --key id --memory-budget-mb 4096
```

## Exit codes

| Code | When |
| --- | --- |
| `0` | The comparison is done, whether the files differ or not |
| `1` | An output cannot be written, or the temporary storage on disk failed |
| `2` | Invalid option, such as a delimiter of two characters, `--details` with `--no-html`, an option about rows with `--columns`, an unknown `--language`, a `--tolerance` that is not a plain number or is given twice for a column, or a number of `--label` other than the number of compared files |
| `3` | `--method memory` needs more than the memory budget and was not confirmed: nothing was started |
| `4` | Input error: a missing or invalid file, different columns, a missing key column, an unknown column in `--ignore` or `--tolerance`, a column with both, every column ignored, `--window` with `--key`, several files or `--start` without `--key`, more than 20 files or a file given twice, an output to replace without `--force`, or an output path that leads to the reference, the starting file or a compared file |

```text
Error: The two files do not have the same structure (missing from the compared file: stock).
```

```text
Error: --ignore: column 'updated' is not in the header.
```

```text
Reading the files in memory needs about 49 MiB, beyond the memory budget of 1 MiB.
Nothing was started. Outside a terminal this needs --yes to run.
```
