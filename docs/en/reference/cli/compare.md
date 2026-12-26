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

After version 0.8.7, several files can be compared with the same reference and shown
[side by side](../../compare/index.md#several-files-against-one-reference).

This command is a first version: its options may change in the next releases.

## Options

| Option | Description |
| --- | --- |
| `REFERENCE` | The reference CSV file, the original (required) |
| `COMPARED` | The CSV file to compare with the reference (required). After version 0.8.7: or several files, at most 20, which need `--key` |
| `-o`, `--output PATH` | Path of the JSON document. The web page goes beside it, with the extension `.html`. Default: `<stem>.compare.json` beside the compared file; with several files, `<reference stem>.compare.json` beside the reference |
| `-k`, `--key COLUMN` | Match the rows by this column instead of their order. When a file repeats a value, only its first row is compared and a warning counts the others. Up to version 0.8.7, a repeated value is an error |
| `-s`, `--start PATH` | After version 0.8.7: the [starting file](../../compare/index.md#what-became-of-a-starting-file) the compared files were made from, to count what is repaired, not touched, changed but still different, and new. Needs `--key` |
| `-l`, `--label TEXT` | After version 0.8.7: name of a compared file in the results. Give it once for each compared file, in the same order. Default: the file name |
| `--max-examples N` | Rows kept as examples for each kind of difference, in each compared file (default 100, at least 0). The modified rows are chosen so that every nature has some |
| `--method auto\|memory\|stream` | `memory` reads the files whole, `stream` reads them row by row. `auto`, the default, chooses from the memory budget |
| `--memory-budget-mb N` | Memory in MiB that chooses the method and sizes `stream` (default 1024, at least 1) |
| `--window N` | Reference rows that `stream` keeps ahead when it matches by order (at least 1). Default: sized from the memory budget. An error with `--key` or `--method memory` |
| `-y`, `--yes` | Start without asking when `--method memory` exceeds the budget |
| `--details`, `--no-details` | After version 0.8.7: also write the [detail pages](../../compare/index.md#charts-and-detail-pages) in the folder `<stem>.compare/`, with charts, one page for each modified column (at most 100) and the rows. Off by default. An error with `--no-html` |
| `--language TEXT` | After version 0.8.7: [language of the pages](../../compare/index.md#language-of-the-pages), `en` (default) or `fr`. The JSON document, the file names, the summary and the messages do not change |
| `--no-html` | Write the JSON document only |
| `--delimiter TEXT` | One-character CSV delimiter, for every file (default `,`) |
| `--encoding TEXT` | CSV text encoding, for every file. Default: detected for each file |
| `--force` | Replace a file at an output path that Compare did not write. After version 0.8.7, never one of the files to compare |
| `--help` | Show the options and exit |

An earlier result of Compare at the same path is replaced without `--force`. Any
other file is refused:

```text
Error: products-new.compare.json exists and is not a Compare document. Use --force to replace it.
```

**Up to version 0.8.7**, `--force` does not protect the two CSV files: an output
path that leads to one of them replaces it. With these versions, never give the
path of a source to `-o`. `tabalyst --version` shows yours.

**After version 0.8.7**, Compare never replaces the reference, the starting file or a compared file, even with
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

Another delimiter, and a name for the result:

```console
tabalyst compare a.csv b.csv --delimiter ";" -o changes.json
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
| `2` | Invalid option, such as a delimiter of two characters, `--details` with `--no-html`, an unknown `--language`, or a number of `--label` other than the number of compared files |
| `3` | `--method memory` needs more than the memory budget and was not confirmed: nothing was started |
| `4` | Input error: a missing or invalid file, different columns, a missing key column (up to version 0.8.7, also one that repeats a value), `--window` with `--key`, several files or `--start` without `--key`, more than 20 files or a file given twice, an output to replace without `--force`, or, after version 0.8.7, an output path that leads to the reference, the starting file or a compared file |

```text
Error: The two files do not have the same structure (missing from the compared file: stock).
```

```text
Reading the files in memory needs about 49 MiB, beyond the memory budget of 1 MiB.
Nothing was started. Outside a terminal this needs --yes to run.
```
