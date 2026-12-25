---
title: "CLI: tabalyst compare"
description: "Every option of tabalyst compare, the files it writes, its exit codes and examples by row order, by key column and for large files."
---

```console
tabalyst compare REFERENCE COMPARED [OPTIONS]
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

This command is a first version: its options may change in the next releases.

## Options

| Option | Description |
| --- | --- |
| `REFERENCE` | The reference CSV file, the original (required) |
| `COMPARED` | The CSV file to compare with the reference (required) |
| `-o`, `--output PATH` | Path of the JSON document. The web page goes beside it, with the extension `.html`. Default: `<stem>.compare.json` beside the compared file |
| `-k`, `--key COLUMN` | Match the rows by this column instead of their order. When a file repeats a value, only its first row is compared and a warning counts the others. Up to version 0.8.7, a repeated value is an error |
| `--max-examples N` | Rows kept as examples for each kind of difference (default 100, at least 0). The modified rows are chosen so that every nature has some |
| `--method auto\|memory\|stream` | `memory` reads both files whole, `stream` reads them row by row. `auto`, the default, chooses from the memory budget |
| `--memory-budget-mb N` | Memory in MiB that chooses the method and sizes `stream` (default 1024, at least 1) |
| `--window N` | Reference rows that `stream` keeps ahead when it matches by order (at least 1). Default: sized from the memory budget. An error with `--key` or `--method memory` |
| `-y`, `--yes` | Start without asking when `--method memory` exceeds the budget |
| `--details`, `--no-details` | After version 0.8.7: also write the [detail pages](../../compare/index.md#charts-and-detail-pages) in the folder `<stem>.compare/`, with charts, one page for each modified column (at most 100) and the rows. Off by default. An error with `--no-html` |
| `--no-html` | Write the JSON document only |
| `--delimiter TEXT` | One-character CSV delimiter, for both files (default `,`) |
| `--encoding TEXT` | CSV text encoding, for both files. Default: detected for each file |
| `--force` | Replace a file at an output path that Compare did not write. After version 0.8.7, never one of the two CSV files |
| `--help` | Show the options and exit |

An earlier result of Compare at the same path is replaced without `--force`. Any
other file is refused:

```text
Error: products-new.compare.json exists and is not a Compare document. Use --force to replace it.
```

**Up to version 0.8.7**, `--force` does not protect the two CSV files: an output
path that leads to one of them replaces it. With these versions, never give the
path of a source to `-o`. `tabalyst --version` shows yours.

**After version 0.8.7**, Compare never replaces one of the two CSV files, even with
`--force`. The JSON document and the web page are both checked before the
comparison starts, also when the path is written in another way or goes through a
link:

```text
Error: products.csv is one of the two compared files: Compare never replaces them, even with --force. Choose another path with --output.
```

With `--details`, the folder of the pages has the path of the JSON document without its
extension: `-o changes.json` gives `changes/`. The same rules protect its files, and they
are checked before the comparison starts.

The command takes two file names, not patterns. It has no `-d`, `--config` or
`--language` option.

## Examples

Rows in another order, matched by a column that identifies them:

```console
tabalyst compare products.csv products-new.csv --key id
```

Another delimiter, and a name for the result:

```console
tabalyst compare a.csv b.csv --delimiter ";" -o changes.json
```

The charts and a page for each modified column:

```console
tabalyst compare a.csv b.csv --key id --details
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
| `2` | Invalid option, such as a delimiter of two characters, or `--details` with `--no-html` |
| `3` | `--method memory` needs more than the memory budget and was not confirmed: nothing was started |
| `4` | Input error: a missing or invalid file, different columns, a missing key column (up to version 0.8.7, also one that repeats a value), `--window` with `--key`, an output to replace without `--force`, or, after version 0.8.7, an output path that leads to one of the two CSV files |

```text
Error: The two files do not have the same structure (missing from the compared file: stock).
```

```text
Reading both files in memory needs about 49 MiB, beyond the memory budget of 1 MiB.
Nothing was started. Outside a terminal this needs --yes to run.
```
