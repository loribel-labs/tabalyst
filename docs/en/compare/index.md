---
title: Tabalyst Compare
description: "Compare two CSV files with the same columns: count the deleted, modified and added rows, and see each changed value before and after."
---

Use `tabalyst compare` to find what changed between two versions of a CSV
file. It counts the rows deleted, modified and added, counts the values that
differ in each column, and shows them before and after. The two files are only
read.

**This is a first version.** It compares two CSV files that have the same columns
in the same order. The options, the page and the JSON document may change in the
next releases. The page, the summary and the messages are in English only: there
is no `--language` option.

```console
tabalyst compare products.csv products-new.csv
```

The first file is the reference (the original), the second one is compared with
it. For this `products.csv`:

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,12
102,Office chair,Furniture,149.00,4
103,Notebook A5,Paper,3.50,260
104,Monitor stand,Furniture,45.00,18
105,USB hub,Electronics,24.90,31
106,Whiteboard,Furniture,89.00,7
```

and this `products-new.csv`:

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,12
102,Office chair,Furniture,159.00,4
103,Notebook A5,Paper,3.5,260
105,USB hub,Electronics,24.90,0
106,Whiteboard,Furniture,89.00,7
```

the command prints:

```text
Tabalyst Compare
---------------------------------------------------------------
Reference    products.csv
Compared     products-new.csv
Columns      5 (same structure)
Matching     by row order
Method       memory

Rows
  Reference rows                         6
  Compared rows                          5
  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            2  (40.00% of 5)
    Modified                             3  (60.00% of 5)
  Added rows                             0

Values
  Reference values                      30
  Compared values                       25
  Different values                       3  (12.00% of 25)

Different values by column
  price                                  2
  stock                                  1
```

It writes two files beside the compared file:

| File | Content |
| --- | --- |
| `products-new.compare.html` | A web page with the counts, the columns that changed, the modified rows with each value before and after, and the deleted and added rows. It works offline. `--no-html` skips it |
| `products-new.compare.json` | The same result as a JSON document, for a script |

Both files contain values of your data: share them accordingly.

## What counts as a difference

Values are compared as text, with no conversion: `3.50` and `3.5` are different,
as are `Paris` and `Paris ` (a trailing space). The quotes around a cell and the
line endings of the file do not matter.

| Count | Meaning | Example |
| --- | --- | --- |
| Deleted rows | Rows of the reference that match no compared row | 1 |
| Matched rows | Rows found in both files, unchanged or modified | 5 |
| Modified | Matched rows with at least one different value | 3 |
| Added rows | Rows of the compared file that match no reference row | 0 |
| Compared values | Every column of every matched row | 25 |
| Different values | Compared values that differ | 3 |

The counts always add up: reference rows equal deleted rows plus matched rows,
and compared rows equal added rows plus matched rows.

## Match rows by order or by key

By default, rows are matched **by their order**. This suits a file that was
edited in place: rows removed, values changed. Two rows that differ are taken as
one modified row when at least half of their values are equal. Below that, the
reference row counts as deleted and the compared row as added.

If the order of the rows changed, for example after a sort, use `--key` with a
column that identifies each row:

```console
tabalyst compare products.csv products-sorted.csv --key id
```

Two rows with the same key are always matched, however different they are. Here
`products-sorted.csv` holds the rows of `products-new.csv` in reverse order, plus
a new product. By key, Compare finds what really changed:

```text
Matching     by key column 'id'

  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            2  (40.00% of 5)
    Modified                             3  (60.00% of 5)
  Added rows                             1
```

By order, the same two files give 5 deleted rows and 5 added rows. Many deleted
and added rows at once are often the sign that a key is needed.

The key is one column, present in both files, and each file must hold every key
value only once. Otherwise the command stops and names the first repetition:

```text
Error: Key column 'category' repeats a value in products.csv (data record 4): rows cannot be matched by key.
```

## Large files

Compare chooses how to read the files from their size and a memory budget, 1,024
MiB by default (`--memory-budget-mb`). The `Method` line says what was used.

| Method | When | How |
| --- | --- | --- |
| `memory` | Ten times the size of the two files fits in the budget: about 100 MiB of CSV in all by default | Reads both files whole |
| `stream`, with `--key` | Beyond the budget | Indexes the reference rows by key, in memory and then in a temporary database on disk, deleted at the end. The counts are the same as with `memory` |
| `stream`, by order | Beyond the budget | Reads both files row by row and keeps a window of reference rows ahead |

By order, `stream` does not recognize a block of deleted rows longer than its
window: these rows and those after them then count as deleted and added. A note in
the summary says when the counts may be an estimate. Use `--key` when the file
has one, or a larger budget or `--window`. With `memory`, a very long stretch of
changed rows is also matched approximately; the page and `settings.alignment` of
the JSON document say so.

`--method memory` or `--method stream` forces the choice. When `memory` needs more
than the budget, the command asks before it starts; outside a terminal, it needs
`--yes`.

## The JSON document

`<name>.compare.json` has `format` `tabalyst.compare`, `format_version` `0.2.0`
and `format_revision` 1. The format is experimental. It holds:

| Member | Content |
| --- | --- |
| `reference`, `compared` | Name, size, SHA-256, encoding and rows of each file |
| `settings` | Method, memory budget, matching, key and `alignment`: `exact`, or `approximate` when the counts may be an estimate |
| `columns` | The columns, in order |
| `rows` | `reference`, `compared`, `deleted`, `matched`, `unchanged`, `modified` and `added` |
| `values` | `reference`, `compared` and `different` |
| `by_column` | The number of different values of every column, `0` included |
| `examples` | The first `deleted`, `modified` and `added` rows, with the `total` of each |

For example, one of the modified rows above:

```json
{
  "reference_record": 2,
  "compared_record": 2,
  "key": null,
  "changes": [
    {
      "column": "price",
      "before": "149.00",
      "after": "159.00"
    }
  ]
}
```

Records are numbered from 1, the first row after the header. The document and the
page keep the first 100 rows of each kind; `--max-examples` changes this number.
The counts always cover the whole files.

## Limits of this first version

- CSV files only, two at a time: no Excel, JSON, folder or pattern.
- The same columns in the same order. A column added, removed, renamed or moved
  stops the command with an error.
- One key column, without repeated values.
- No tolerance: no rounding, no date conversion, no option to ignore the case,
  the spaces or a column.
- A difference is not a failure: the exit code is `0` whether the files differ or
  not. A script reads the counts in the JSON document.
- No public Python function yet, and no `compare` settings in the configuration
  file.

Every option and exit code is in the
[`tabalyst compare` command reference](../reference/cli/compare.md). To find rows
repeated inside one file, use [Tabalyst Dedup](../dedup/index.md).
