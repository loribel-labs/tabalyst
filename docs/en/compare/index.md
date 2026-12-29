---
title: Tabalyst Compare
description: "Compare two CSV files with the same columns, or several files with one reference: count the deleted, modified and added rows, and see each changed value before and after."
---

Use `tabalyst compare` to find what changed between two versions of a CSV
file. It counts the rows deleted, modified and added, counts the values that
differ in each column, and shows them before and after. The files are only
read.

It compares CSV files that have the same columns in the same order. When the structure or the
rows are not the same, such as yearly exports,
[compare their columns](#compare-the-columns-of-several-files). The options,
the page and the JSON document may change in the next releases.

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

Different values by nature
  Other number                           2  (66.67% of 3)
  Same number                            1  (33.33% of 3)

Different values by column
  price                                  2
  stock                                  1
```

It writes two files beside the compared file:

| File | Content |
| --- | --- |
| `products-new.compare.html` | A web page with the counts, the nature of the differences, a table of the columns that changed to sort and filter, with the repeated changes and examples of each, the modified rows with each value before and after, and the deleted and added rows. It works offline. `--no-html` skips it |
| `products-new.compare.json` | The same result as a JSON document, for a script |

With `--details`, it also writes a folder of [detail pages](#charts-and-detail-pages)
with charts.

These files contain values of your data: share them accordingly.

## What counts as a difference

Values are compared as text, with no conversion: `3.50` and `3.5` are different,
as are `Paris` and `Paris ` (a trailing space). The quotes around a cell and the
line endings of the file do not matter. You can
[leave a column out or accept a small gap between two numbers](#ignore-a-column-or-accept-a-gap).

| Count | Meaning | Example |
| --- | --- | --- |
| Deleted rows | Rows of the reference that match no compared row | 1 |
| Matched rows | Rows found in both files, unchanged or modified | 5 |
| Modified | Matched rows with at least one different value | 3 |
| Added rows | Rows of the compared file that match no reference row | 0 |
| Compared values | Every column of every matched row | 25 |
| Different values | Compared values that differ | 3 |

The counts always add up: reference rows equal deleted rows plus matched rows,
and compared rows equal added rows plus matched rows. With `--key`, the rows left
out because their key is repeated are added to each side.

## The nature of a difference

Each different value has one nature: what its two texts prove, never why they
differ. The natures are tried in this order and the first that fits wins.

| Nature | Label | Example |
| --- | --- | --- |
| `emptied` | Emptied | `12` becomes empty, or only spaces |
| `filled` | Filled | An empty value becomes `12` |
| `whitespace` | Spaces | `New  York` becomes `New York` |
| `case` | Letter case | `PARIS` becomes `Paris` |
| `accents` | Accents | `Montréal` becomes `Montreal` |
| `same_number` | Same number | `3,50` becomes `3.5` |
| `same_date` | Same date | `2026-04-13` becomes `13/04/2026` |
| `ambiguous_number` | Ambiguous number | `1,234` becomes `1234` |
| `ambiguous_date` | Ambiguous date | `03/04/2026` becomes `2026-04-03` |
| `leading_zeros` | Leading zeros | `007` becomes `7` |
| `other_number` | Other number | `149` becomes `159`, or `3.50` becomes `350` |
| `other_date` | Other date | `2026-04-13` becomes `2026-04-14` |
| `type_changed` | Type changed | `12` becomes `N/A`: a number, a date and a text are three types |
| `punctuation` | Punctuation | `Saint-Jean` becomes `Saint Jean` |
| `other_text` | Other text | Everything else |

- `case`, `accents` and `punctuation` also cover the lighter differences:
  `MONTRÉAL` changed to `Montreal` is `accents`.
- `ambiguous_number` and `ambiguous_date` mean that a value reads in two ways and that
  the answer depends on the reading: `03/04/2026` is 3 April or 4 March. Compare reads
  each value alone; it does not use the rest of the column to decide. For the dates, you
  can [give the order](#dates-that-read-in-two-ways).
- A plain decimal is read with its point: `39.900` and `39.9` are the same number.
- Only an empty value, or one made of spaces, is empty: `N/A` and `NULL` are text.

A change found at least twice in a column, with the same value before and the same
after, is a **repeated change**. Their counts are exact; the page and the JSON
document list the 20 most frequent of each column.

### Dates that read in two ways

`--date-order` says how to read a date such as `03/04/2026`: `dmy` for the day first,
`mdy` for the month first. The difference then becomes `same_date` or `other_date`:

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order dmy
```

- **Without it, these dates stay ambiguous.** The command counts them and names the option:

  ```text
  Note: 2 different values are dates that read in two ways, such as 03/04/2026. Use --date-order dmy or --date-order mdy to settle them, or --date-order auto to search for the order.
  ```

- **One order for all the files**, the reference and the starting file included. When the order
  depends on where the row comes from, [give it by the value of a column](#an-order-for-each-value-of-a-column).
  Otherwise, leave the option out when a column mixes both orders, or when a file writes its dates in another order
  than the others: some dates would be read wrong, and count as another date or as a new
  difference that is not one.
- **Compare warns you when it sees both orders.** `25/04/2026` reads only with the day first and
  `04/26/2026` only with the month first. When a column has dates of both kinds, in one file or
  from one file to another, the command prints a warning with their counts, with or without the
  option. The page and the JSON document say it too. Only the dates that differ between two files
  are looked at.

  ```text
  Warning: dates are written in both orders (column 'ordered': 1 day first and 1 month first in orders-mixed.csv). --date-order dmy or mdy would read some of the dates such as 03/04/2026 wrong: leave it out, or search for the column that gives the order with --date-order auto.
  ```

- **It settles only the dates that read in two ways.** `25/04/2026` has one reading and keeps
  it, whatever the order. Numbers do not change.

### An order for each value of a column

Files put together from several sources often mix both orders, but each source keeps its own. When
a column names the source, `--date-order-by` reads the dates of each row in the order of its value:

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order-by source --date-order east=dmy --date-order west=mdy
```

- **One `--date-order VALUE=dmy` or `VALUE=mdy` for each value.** The values are exact texts, letter
  case and spaces included; `=dmy` is for the empty cells.
- **The value is read in the reference**, and gives the order of all the dates of the row, in the
  reference, the starting file and the compared files. A wrong value in another file changes nothing.
- **Nothing is guessed.** The dates of the rows with another value stay ambiguous and are counted.
  Add `--date-order dmy` or `--date-order mdy`, without a value, to give these rows an order.
- **It settles only the dates that read in two ways**, as `--date-order` alone does.

The summary, the page and the JSON document say what each order did. For each value and file, they
count the dates settled, those still ambiguous and those contrary to the order, which read only in
the other one. Only the dates that differ between two files are counted:

```text
Dates by order, among those that differ from the reference
                                      Rows     Settled   Ambiguous    Contrary
  'east' (dmy)                           2
    orders-clean.csv                                 1           0           0
  'west' (mdy)                           2
    orders-clean.csv                                 1           0           0
  other values (no order)                1
    orders-clean.csv                                 0           1           0
```

- **The rule is checked.** Compare warns you when a value is not in the reference, and when dates of
  its rows read only in the other order. The warning about both orders in a column is then left out,
  since the rule explains it.

  ```text
  Warning: some dates read only in the other order than the one of their row: 'east' (mdy), 1 in orders-clean.csv. The dates such as 03/04/2026 of these rows may be read wrong and count as another date: check the orders given.
  ```

- **One order for a row, in every file.** If a cleaning wrote the dates of a source in the opposite
  order, they are read wrong, and only a date with one reading reveals it. A date written as
  `2026-04-03` has no such problem.
- **The command stops before reading the rows** when the column is not in the header, when a value is
  given twice, or when a value is given without `--date-order-by`.

### Let Compare search for the order

When you do not know the orders, `--date-order auto` searches for them in the reference and in the
starting file, before the comparison:

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order auto
```

```text
Date order   by column 'source': dmy for 'east', mdy for 'west'
             found by --date-order auto
             same as --date-order-by source --date-order east=dmy --date-order west=mdy
```

- **Only the dates with one reading prove an order.** `25/04/2026` proves the day first and `04/26/2026` the
  month first. An order needs 10 rows of one file that prove it, and no contrary date.
- **One order when all the proofs agree.** It is then the order of every row, without a column.
- **A column when both orders are there.** Compare keeps a column that explains them without a single
  contrary date. When several columns do, it keeps the one that settles the most dates, then the one
  with the fewest values, and names the others. The key, the columns of dates and those with more than
  1,000 values are left out.
- **The column that you know.** With `--date-order-by source --date-order auto`, only the order of each
  value is searched for. A contrary date then leaves out its value, and not the others.
- **The compared files prove nothing**: a cleaning may have swapped the day and the month. The dates of the
  columns given to `--ignore` prove nothing either.

The orders found are then used as if you had given them. The summary, the page and the JSON document show
the rows that prove each order, and the options that give the same result without a search:

```text
Proofs of the date order: rows with a date that reads in one order only
                                 Day first Month first
  'east' (dmy)
    orders.csv                          16           0
  'west' (mdy)
    orders.csv                           0          16
```

- **Nothing is found without enough proofs.** The dates stay ambiguous and are counted, and a warning says
  why:

  ```text
  Warning: --date-order auto found no order: the dates are written in both orders and no column explains them without a contrary date. The dates such as 03/04/2026 stay ambiguous. If you know the column, name it with --date-order-by COLUMN: the order of each value is then searched for on its own.
  ```

- **The search reads the reference and the starting file once more**, about 20 seconds for a file of a
  million rows and 50 columns. Without `auto`, nothing is searched for.
- **An order that changes from one column of dates to another**, or that depends on two columns together, is
  not found.

## Ignore a column or accept a gap

Two options say what is not a difference for you. Without them, nothing changes. In the first
example, the stock moves every day and a price may be off by one cent:

```console
tabalyst compare products.csv products-new.csv --ignore stock --tolerance price=0.01
```

```text
Matching     by row order
Ignored      stock
Tolerance    0.01 for price
Method       memory

Rows
  Reference rows                         6
  Compared rows                          5
  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            4  (80.00% of 5)
      Within the tolerance               1
    Modified                             1  (20.00% of 5)
  Added rows                             0

Values
  Reference values                      30
  Compared values                       20
  Different values                       1  (5.00% of 20)
  Within the tolerance                   1  (5.00% of 20)

Different values by nature
  Other number                           1  (100.00% of 1)

Different values by column
  price                                  1

Values within the tolerance by column
  price                                  1  (largest gap 0)
```

The product 105, whose stock alone changed, is now unchanged. So is the product 103, whose price is
written `3.5` instead of `3.50`: it is counted apart, as within the tolerance.

### Ignore a column

`--ignore COLUMN` leaves a column out, such as an update date or a technical identifier. Repeat it
for each column.

- **Its values are not compared**, in any file, the starting file included. They have no count, no
  nature and no status, and they do not help to match the rows by order.
- **The results name the ignored columns**, in the summary, at the top of every page and in the
  JSON document. An ignored column is never given with 0 difference: Compare did not look.
- **Its values stay visible** in the deleted and added rows, where the page marks it as ignored.
- **Two rows with the same key** that differ only by an ignored column are exact copies.
- **The files must still have the same columns in the same order**, the ignored ones too.
- **An unknown column is an error**, found before the files are read, as is the key column.

### Accept a gap between two numbers

`--tolerance` gives the largest gap that is not a difference, that number included: `0.01` for every
column, `weight=0.5` for one column. Repeat it to name several columns; the tolerance of a column
wins over the one of every column.

```console
tabalyst compare a.csv b.csv --key id --tolerance 0.01 --tolerance weight=0.5
```

- **The gap is absolute and exact.** It is computed on decimal numbers, without rounding: `0.1` and
  `0.3` have a gap of exactly `0.2`. There is no tolerance in percentage.
- **A tolerance is a plain number** with a decimal point, from 0: `--tolerance 0` accepts the same
  number written in another way.
- **Nothing is merged in silence.** A value within the tolerance is not a different value, and it is
  not an identical one either: each column has the count of these values and their largest gap. A row
  with no other change is unchanged, and the number of these rows is given.
- **Only two numbers have a gap.** A date, a text, an empty value, a number with a unit or a sign such
  as `5%`, and a number that reads in two ways such as `1,234` are compared as before.
- **Rows are matched before the tolerance applies.** Without `--key`, two rows are taken as one
  modified row when half of their texts are equal, whatever the tolerance. Two rows of a file with
  the same key are exact copies only when their texts are the same.
- **With [`--start`](#what-became-of-a-starting-file)**, a value within the tolerance counts as
  correct, at the start and now. A value that was different and is now within the tolerance has its
  own status, `repaired_within_tolerance`: `repaired` keeps meaning exactly the text of the reference.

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

The key is one column, present in every file.

### Repeated keys

When a file holds the same key several times, Compare warns and continues. In each
file, only the **first row** of a key is compared. The later ones are left out, and
counted apart from the deleted, added and modified rows:

- an **exact copy** is identical to the first row of its key in the same file;
- a **conflict** differs from it in at least one value.

Here `products-merged.csv` holds the rows of `products-new.csv`, then product 102
again, unchanged, and product 103 with another price and stock:

```text
  Matched rows                           5
  Added rows                             0

Rows left out: their key came earlier in the file
  Reference rows                         0  (exact copies 0, conflicts 0)
  Compared rows                          2  (exact copies 1, conflicts 1)
```

The command also prints a warning, and its exit code stays `0`:

```text
Warning: key column 'id' repeats values. Only the first row of each key is compared; rows left out: 2 in products-merged.csv (exact copies 1, conflicts 1).
```

The page and the JSON document show these rows and, for a conflict, the values that
differ. Rows without a key share the empty key: the first one is compared, and their
number is given. Many conflicts are often the sign that the column is not a key. To
find the repeated rows of one file, use [Tabalyst Dedup](../dedup/index.md).

### Keys that were probably changed

A row whose key changed is a deleted row and an added one. With `--key`, Compare looks for these
rows among the deleted and the added ones, without any option. Here, `products-keys.csv` is
`products.csv` with two keys rewritten, `0102` and `0105`, one key replaced, `P-104`, and another
price for product 102:

```text
  Deleted rows                           3  (50.00% of 6)
  Matched rows                           3
  Added rows                             3

Probable key changes, counted above as deleted and added
  Same row, other key                    3  (100.00% of 3 deleted rows)
    Same content                         2
    Same key rewritten                   2
    Both                                 1
```

The command also prints a warning:

```text
Warning: the key 'id' of some rows was probably changed: 3 in products-keys.csv. Each of them is still counted as a deleted row and an added one.
```

Two clues are counted apart, and a pair may have both:

- **Same content**: every other compared value is the same. The row needs at least two other values
  that are not empty, since rows with less are often alike by chance.
- **Same key rewritten**: only the spaces, the letter case or the zeros at the start of the key
  differ, such as `102` and `0102`. The other values may have changed.

What to know before reading them:

- **No count changes.** These rows stay among the deleted and the added rows, and their values are
  not compared.
- **A pair is given only when no other row fits.** When several rows fit, or when the two clues
  disagree, the rows are counted as undecided and are in no pair.
- **`--ignore` and `--tolerance` apply**: an ignored column does not count, and a number within the
  tolerance of its column is the same.
- **Some rows cannot be found**: those whose key was replaced and whose content changed too. The rows
  left out because their key is repeated are not searched.

The page has a section with the pairs of each clue, the nature of the key changes, and the keys before
and after.

## Several files against one reference

Give several files after the reference to see them side by side,
for example the same file cleaned in several ways. Here `products-shop.csv` is another
version of `products.csv`:

```console
tabalyst compare products.csv products-new.csv products-shop.csv --key id --label Site --label Shop
```

```text
Tabalyst Compare
---------------------------------------------------------------
Reference    products.csv (6 rows)
Compared     [1] Site
             [2] Shop
Columns      5 (same structure)
Matching     by key column 'id'
Method       memory

                                       [1]         [2]
  Compared rows                          5           7
  Deleted rows                           1           0
  Matched rows                           5           6
    Unchanged                            2           3
    Modified                             3           3
  Added rows                             0           1
  Compared values                       25          30
  Different values                       3           3
    Of the compared values          12.00%      10.00%

Different values by nature
  Emptied                                0           1
  Letter case                            0           2
  Same number                            1           0
  Other number                           2           0
```

- **Each file is compared with the reference alone**, never with the other files. Its
  counts are the same as in a comparison of its own.
- **`--key` is required.** A match by order is not safe enough to set files side by side.
- **The order is yours.** Files are shown in the order you give them. Compare gives counts
  and shares, never a score or a ranking.
- **`--label` names a file** in the results. Give it once for each file, in the same order.
  Without it, a file has its own name, followed by its position when several files have the
  same name: `products.csv (2)`.
- **At most 20 files.** A file given twice, or the reference given again among the files to
  compare, is an error.
- **Different values are counted on the matched rows of each file.** A file that lost many
  rows has fewer values to check: read its deleted rows too.

There is one document and one page for all the files, named after the reference and
written beside it: `products.compare.json` and `products.compare.html`. The page has the
counts, the natures and the columns with one column for each file, then the rows of each
file. With `--details`, the pages are shared as well: `charts-overview.html` compares the
files on the same scales, each modified column has one page for all the files, and
`rows.html` can be filtered by file.

## What became of a starting file

`--start` adds a third file: the one the compared files were made
from. The reference is the right version, the starting file has differences with it, and
each compared file is the starting file after a cleaning. Compare then tells what was
repaired, what was not, and what is new.

Here `products-import.csv` is a damaged copy of `products.csv`:

```text
id,name,category,price,stock
101,DESK LAMP,Lighting,39.90,12
102,Office chair,Furniture,149,4
103,Notebook A5,Paper,,260
104,Monitor stand,furniture,45.00,18
105,USB hub,Electronics,24.90,31
```

and `products-fixed.csv` is this copy after a cleaning:

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,13
102,Office chair,Furniture,149,4
103,Notebook A5,Paper,0,260
104,Monitor stand,Furniture,45.00,18
106,Whiteboard,Furniture,89.00,7
```

```console
tabalyst compare products.csv products-fixed.csv --start products-import.csv --key id
```

The summary ends with:

```text
Since the starting file products-import.csv
Rows
  In the three files                     4
  Lost since the start                   1
  Missing at the start                   1
    Restored                             1
  Added at the start                     0
    Removed                              0
  Duplicates at the start                0
    Duplicates removed                   0
Values of the rows in the three files
  Different at the start                 4
    Repaired                             2
      Share                         50.00%
    Not touched                          1
      Share                         25.00%
    Changed, still different             1
      Share                         25.00%
  Correct at the start                  16
    New difference                       1
      Share                          6.25%
    Reformatted date                     0
      Share                          0.00%
  Emptied since the start                0
```

Each value that differs from the reference, at the start or now, has one status:

| Status | Label | Reference | Start | Compared |
| --- | --- | --- | --- | --- |
| `repaired` | Repaired | `Desk lamp` | `DESK LAMP` | `Desk lamp` |
| `repaired_within_tolerance` | Repaired within tolerance, with [`--tolerance`](#accept-a-gap-between-two-numbers) only | `3.50` | empty | `3.49` |
| `untouched` | Not touched | `149.00` | `149` | `149` |
| `still_different` | Changed, still different | `3.50` | empty | `0` |
| `new` | New difference | `12` | `12` | `13` |
| `reformatted` | Reformatted date | `2026-04-25` | `2026-04-25` | `25/04/2026` |

- **Rows and values are counted apart.** A value has a status only in the rows that the
  three files have. A row missing from a file is counted as a row, never as a row of altered
  values: here, product 105 is lost and product 106 is restored.
- **Each share comes with its counts.** The last two statuses are a share of the values
  that were correct at the start, the others of the values different at the start.
  In the example, 2 of 4 is 50% and 1 of 16 is 6.25%.
- **Read the lost rows too.** A file that lost rows has fewer differences to repair: its
  shares cover only the rows it still has.
- **A value is repaired when it is exactly the one of the reference.** `3.5` instead of
  `3.50` is still a difference, unless `--tolerance` accepts it.
- **A reformatted date is not a new difference.** The value was correct at the start and is
  now the same date written in another way. An ambiguous date stays a new difference until
  [`--date-order`](#dates-that-read-in-two-ways) settles it, for every row or
  [by the value of a column](#an-order-for-each-value-of-a-column).
- **Emptied values are shown apart**: those that had a text at the start and have none now,
  while the reference has one. They are already counted in the statuses, among the new
  differences or the values changed but still different.
- **A duplicate is a row that repeats a key more often than the reference does.** Duplicates
  removed are a share of the duplicates at the start. They are counted by key: which of the
  rows was removed does not matter.
- **`--key` is required**, also with one compared file.
- **With several files**, each one is read against the same starting file, side by side, in
  the order you give them. Compare gives counts and shares, never a score or a ranking.
- **The starting file is only read**, as the others. It cannot be the reference nor one of
  the compared files.

For example, `orders-import.csv` is a copy of `orders.csv` with a customer in lower case, on two
identical rows. The cleaning repaired it, but wrote every date with the day first:

```console
tabalyst compare orders.csv orders-clean.csv --start orders-import.csv --key id --date-order dmy
```

```text
Since the starting file orders-import.csv
Rows
  In the three files                     3
  Lost since the start                   0
  Missing at the start                   0
    Restored                             0
  Added at the start                     0
    Removed                              0
  Duplicates at the start                1
    Duplicates removed                   1
      Share                        100.00%
Values of the rows in the three files
  Different at the start                 1
    Repaired                             1
      Share                        100.00%
    Not touched                          0
      Share                          0.00%
    Changed, still different             0
      Share                          0.00%
  Correct at the start                   8
    New difference                       0
      Share                          0.00%
    Reformatted date                     3
      Share                         37.50%
  Emptied since the start                0
```

Without `--date-order`, two of these three dates count as new differences, because `03/04/2026` and
`06/05/2026` read in two ways.

The page has a section **Since the start**: the values, the rows, the repairs by nature of the
difference at the start, with the duplicates, and by column. The table of the columns can be sorted
by each count and filtered by name, by nature and by status; the filter by status also applies to
its examples of the three values. The tables of rows say whether the starting file has the row, and
the modified rows show its value. With `--details`, `charts-overview.html` draws the statuses, the
repairs by nature and by column, and the new differences beside the reformatted dates, then by
nature; each column that differs at the start or now has a page.

## Charts and detail pages

`--details` also writes pages in a folder beside the web page,
which links to them:

```console
tabalyst compare products.csv products-new.csv --details
```

```text
products-new.compare.html
products-new.compare/charts-overview.html
products-new.compare/rows.html
products-new.compare/col-04-price.html
products-new.compare/col-05-stock.html
```

| Page | Content |
| --- | --- |
| `charts-overview.html` | The differences by nature; a heat map of the modified columns by nature, in share or in number; where the deleted, modified and added rows are in the files; how many values differ in each modified row |
| `rows.html` | The modified, deleted and added rows, the probable key changes and the repeated keys, with a filter by text, by kind and, with `--start`, by status. It has the rows kept as examples, up to `--max-examples` of each kind |
| `col-<position>-<name>.html` | One page for each column with a difference: its natures, its repeated changes, the [gaps](#gaps-between-numbers-and-between-dates) between its numbers or its dates, and examples before and after |

- **A sidebar** on every page lists its sections, the main page, the detail pages and the
  columns that have one. It also changes the theme and prints. On a small screen it becomes
  a bar at the top. Without `--details`, the main page has it too, with its sections only.
- **Every chart has a table** with the same figures.
- **The charts need a network connection.** The pages with charts load Apache ECharts
  from a CDN, pinned to one version and checked by its hash. No data of the page is
  sent. Without a connection, a message replaces each chart and the tables remain.
  The main page and `rows.html` load nothing from outside.
- **At most 100 columns have a page**, those with the most differences, because each
  page weighs about 300 KB. The heat map draws the 50 columns with the most
  differences. The tables of the main page and of the overview have every modified
  column.
- **Positions** are counted in at most 200 slices of consecutive records. Changes that
  are close to each other in the file show as a group of bars.
- **Running the command again** replaces these pages and deletes those no longer
  written, also without `--details`. It never deletes a file that Compare did not
  write. With `--no-html`, no page is written or deleted.

### Gaps between numbers and between dates

The page of a column says how far its values moved: the value after less the value before, for the
differences of the natures `other_number` and `other_date`.

- **The figures**: how many numbers increased and decreased, or how many dates are later and earlier,
  with the smallest and the largest gap.
- **The chart**: the differences by interval, on both sides of 0. The intervals never change, so that
  columns and files read on one scale: 1, 2, 5, 10, 20, 50 and so on for the numbers, from 0.01; less
  than 1 day, 1 day, 2 to 7, 8 to 30, 31 to 365 and over 365 days for the dates. They are not of equal
  width: the length of a bar is a count.
- **The most frequent gaps**: the exact gaps found at least twice, such as `+100` or `+1 day`, at most
  20. Their counts are exact.
- **A value that reads in two ways has no gap.** These differences are counted apart, as are those
  between two times without a date. [`--date-order`](#dates-that-read-in-two-ways) settles the dates.
- **A value within the tolerance has no gap here**: it is not a difference.
- **The gap is always with the reference**, also with `--start`. With several files, each one has its
  own chart, on the same intervals and the same scale.

## Compare the columns of several files

`--columns` compares the columns instead of the rows. Use it for files of a similar structure
and different content, such as yearly exports, where matching rows makes no sense:

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns
```

It takes 2 to 20 files and compares each one with the previous one, in the order you give
them. It prints a summary and writes `2023.columns.json` and the web page
`2023.columns.html` beside the first file:

```text
Tabalyst Compare, columns
---------------------------------------------------------------
Files        [1] 2023.csv
             [2] 2024.csv
             [3] 2025.csv
Columns      9: 3 changed, 2 without a change found, 4 not in every file
Each file is compared with the previous one.

                                       [1]         [2]         [3]
  Rows                               1,000       1,200       1,100
  Columns                                7           8           7
    Added                                -           1           1
    Removed                              -           0           2
    Changed                              -           3           3
      Missing values                     -           1           1
      Range of numbers                   -           1           1
      Range of dates                     -           1           1
      New values                         -           1           1

Columns with a change
  order_date                       present    1 change    1 change
  status                           present    1 change    1 change
  amount                           present   2 changes   2 changes
  country                          present        same     removed
  note                             present        same     removed
  channel                                -       added        same
  country_code                           -           -       added
```

- **Columns are found again by their exact name**, whatever their order. A column that a file
  lacks does not stop the command. A renamed column reads as removed, then added. When a file
  repeats a name, the first column of that name goes with the first one of the other files, the
  second one with the second, and so on.
- **Every figure comes from [Tabalyst Scan](../scan/index.md)**, run on each file with the same
  settings: type, missing values, distinct values, then minimum, maximum, mean and median for a
  column of numbers, first and last date for a column of dates, and the values with their count
  and share for a column with a short list of values. That is a column Scan classifies as
  categorical, or a text of at most 49 values, each found twice on average. No scan is saved.
- **A column is changed** when its type, its share of missing values, its minimum or maximum, its
  first or last date, or its list of values is not the same as in the previous file. Any
  difference counts, there is no threshold. Distinct values, mean and median are shown with their
  difference and do not mark a column. Compare gives no score, and does not say whether a
  change is a problem.
- **A value is new or gone only when the list of the file that lacks it is complete.** Scan
  lists the 100 most frequent values of a column. Beyond that, the page says that it is not
  verifiable. Values are listed as Scan reads them, without the spaces around them.

The page has the counts of each file, then a table with one row for each column and one cell for
each file. Each row unfolds to show the measures and the values. `--label`, given once for each
file with the first one included, names the files. `--output`, `--no-html`, `--language`,
`--delimiter`, `--encoding` and `--force` work as usual. The options about rows, such as `--key`,
are refused.

### Distributions of the columns

With `--details`, `--columns` also counts how the values of each column spread in each file:

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns --details
```

It adds a folder, `2023.columns/`, with one page for each column, and this list to the summary:

```text
Largest distribution shifts since the previous file
  order_date                       100.00%
  status                            23.83%
  amount                            20.06%
  country                            1.72%
  email                              1.05%
  channel                            0.08%
```

- **A page has a chart and a table.** The chart draws one curve for each file, or bars for a list of
  values (a heat map beyond 4 files), as a share of the values present. The table has the exact
  counts. The charts load Apache ECharts from a CDN; the main page loads nothing.
- **The intervals are the same for all the files.** Numbers have at most 30 intervals of equal
  width. When an extreme value would leave nearly all the others in one of them, the bounds follow
  the quantiles, and the page says so. Dates are counted by year, a column with a short list of values by
  value, and any other text by length.
- **The distribution shift goes from 0% to 100%.** It is the share of the values that would have to
  change interval to get the distribution of a file from the one of the previous file. The main page
  has a column to sort by it. It has no threshold and does not mark a column as changed. It depends
  on the intervals, so compare it between files rather than between columns. Dates of yearly
  exports shift by nearly 100% each year, as in this example, and this is expected.
- **A file is read a second time only when it must be**: for the columns of numbers with more than
  100,000 distinct values, or that Scan stopped counting. The progress and the summary say so. This reading takes about as
  long as the scan.

A column whose values are masked has no distribution. At most 100 columns have a page, those that
shift the most; the JSON document has every distribution. The other figures are the same with and
without `--details`.

## Language of the pages

The pages are written in English by default. `--language fr` writes the web
page, the detail pages and their charts in French:

```console
tabalyst compare products.csv products-new.csv --language fr
```

Only the words of the pages change, with the way they write figures (`1 234`, `12,50 %`). Values,
column names, the names given with `--label`, file names and the JSON document stay as they are. The
summary and the messages of the command are in English. A result has one language: run the command
again with the other one to replace the pages, or use `-o` to keep both. Compare reads no
configuration file, so the setting `report.language` does not change its pages.

## Large files

Compare chooses how to read the files from their size and a memory budget, 1,024
MiB by default (`--memory-budget-mb`). The `Method` line says what was used.

| Method | When | How |
| --- | --- | --- |
| `memory` | Ten times the size of the reference, the starting file and the largest compared file fits in the budget: about 100 MiB of CSV in all by default | Reads the files whole |
| `stream`, with `--key` | Beyond the budget | Indexes the reference rows by key, in memory and then in a temporary database on disk, deleted at the end. The counts are the same as with `memory` |
| `stream`, by order | Beyond the budget | Reads both files row by row and keeps a window of reference rows ahead |

By order, `stream` does not recognize a block of deleted rows longer than its
window: these rows and those after them then count as deleted and added. A note in
the summary says when the counts may be an estimate. Use `--key` when the file
has one, or a larger budget or `--window`. With `memory`, a very long stretch of
changed rows is also matched approximately; the page and `reading.alignment` of
the JSON document say so.

With several compared files, the reference is read once and the others one after the
other: the memory does not grow with their number. The largest one chooses the method for
all. A starting file is kept with the reference, in the same budget.

The repeated changes and the repeated gaps are counted exactly with every method. When they
are too many for the memory budget, their count moves to a temporary database on disk,
deleted at the end. The search for the changed keys does the same.

`--method memory` or `--method stream` forces the choice. When `memory` needs more
than the budget, the command asks before it starts; outside a terminal, it needs
`--yes`.

## The JSON document

`<name>.compare.json` has `format` `tabalyst.compare`, `format_version` `0.2.0`
and `format_revision` 6. The format is experimental. It holds:

| Member | Content |
| --- | --- |
| `settings` | Matching, key, `date_order` (`dmy`, `mdy` or `null`), `date_order_by` (its `column` and the `orders` of its values, or `null`), `ignored_columns`, `tolerances`, memory budget and the limits of the examples |
| `columns` | Every column of the files, in order, the ignored ones included |
| `reference` | Name, size, SHA-256, encoding, rows and `keys` of the reference |
| `start` | The starting file compared with the reference, with the members of an entry of `compared`; `null` without `--start` |
| `compared` | A list with one entry for each compared file, in the order they were given |
| `across_files` | The files taken together: the natures and the columns, with the number of `files` that have a difference |
| `mixed_dates` | The columns whose dates are written in both orders of day and month, with the counts `day_first`, `month_first` and `contradicting` (contrary to the order of their row) of each file; empty when there is none. With `date_order_by`, only the columns with a contradicting date |
| `date_order_groups` | For each value of `date_order_by`, then for the other rows (`value` is `null`): its order, its `rows` in the reference and, for each file, the dates `settled`, `ambiguous`, `day_first`, `month_first` and `contradicting`; empty without `--date-order-by` |
| `date_order_search` | What `--date-order auto` found, `null` without it: the `outcome` (`by_column`, `one_order` or `not_found`, with its `problem`), the `column`, the `values` with their order and the rows that prove it in each file, the `other_columns` that explain the orders, and the `options` that give the same orders. The orders found are also in `settings` |

An entry of `compared` holds:

| Member | Content |
| --- | --- |
| `label` | The name of the file in the pages: the one given with `--label`, or its file name |
| `file` | The same facts as `reference`, for the compared file |
| `reading` | Method, memory estimate, window, key index and `alignment`: `exact`, or `approximate` when the counts may be an estimate |
| `notices` | What to know before reading the counts: a `code` and the number of `rows` or of `values` concerned, the other being `null` |
| `rows` | `reference`, `compared`, `deleted`, `matched`, `unchanged`, `unchanged_tolerated`, `modified`, `added`, `reference_repeated` and `compared_repeated`, with shares |
| `values` | `reference`, `compared`, `different` and `tolerated`, the last two with their share |
| `natures` | The `count`, the `share` and the number of `columns` of each nature found |
| `columns` | Every column that is not ignored: its differences, their natures with up to 3 examples of each, its repeated changes (`transformations`), its `tolerance`, and the values within it: `tolerated`, `tolerated_share` and `largest_tolerated_gap`; and the `gaps` between its `numbers` and its `dates` |
| `positions` | Where the changed rows are: `reference` has the `deleted` and `modified` rows by slice, `compared` the `added` rows |
| `modified_rows_by_changes` | How many modified `rows` have 1, 2, 3... `different` values, with their share |
| `examples` | `deleted`, `modified` and `added` rows, with the `total` of each |
| `probable_key_changes` | With `--key`, the deleted rows probably found again among the added ones, under another key; `null` otherwise |
| `repair` | With `--start`, what became of the differences of the starting file; `null` otherwise |

With `--key`, `keys` holds `distinct`, `repeated_keys`, `repeated_rows`,
`exact_copies`, `conflicts`, `empty_rows` and `examples`; it is `null` otherwise. A
share goes from 0 to 1, and is `null` when there is nothing to divide by. The codes
of the notices are `reference_keys_repeated`, `compared_keys_repeated`,
`reference_keys_empty`, `compared_keys_empty`, `alignment_approximate`,
`rows_added`, `keys_probably_changed` and `dates_ambiguous`.

In `settings`, `ignored_columns` lists the columns left out. They are in no other list of facts about
columns, and never have a count of 0; `values.compared` does not count their values. In `tolerances`,
`every` is the tolerance of every column, or `null`, and `columns` has the columns with their own. The
tolerances and the gaps are texts, so that a script reads the exact decimal number. With
`--ignore stock --tolerance price=0.01`:

```json
{
  "ignored_columns": ["stock"],
  "tolerances": {
    "every": null,
    "columns": [
      {
        "column": "price",
        "tolerance": "0.01"
      }
    ]
  }
}
```

`rows.unchanged_tolerated` counts, among the unchanged rows, those with a value within the tolerance.
In a column without a tolerance, `tolerance` is `null` and `tolerated` is 0.

In the [example with changed keys](#keys-that-were-probably-changed), `probable_key_changes` is, without
its `examples`:

```json
{
  "pairs": 3,
  "deleted_share": 1.0,
  "added_share": 1.0,
  "same_content": 2,
  "rewritten_key": 2,
  "both": 1,
  "undecided_deleted": 0,
  "undecided_added": 0,
  "natures": [
    {
      "nature": "leading_zeros",
      "count": 2,
      "share": 0.6666666666666666
    },
    {
      "nature": "type_changed",
      "count": 1,
      "share": 0.3333333333333333
    }
  ]
}
```

`pairs` is `same_content` plus `rewritten_key` less `both`. An example has the `reference_record` and the
`compared_record`, the key `before` and `after`, its `nature`, and the clues `same_content` and
`rewritten_key`.

In `gaps`, `numbers` is `null` in a column without two different numbers, and `dates` without two different
dates. `measured` is `increases` plus `decreases`, and the shares are of `measured`. `intervals` go from the
first with a gap to the last: the bound nearest to 0 is in the interval, the other one is not, and `null` is
no bound. For the dates, the bounds are `lower_days` and `upper_days`, the gaps are ISO 8601 durations such as
`P1D` or `-PT2H`, and `not_measured` counts the times without a date.

In `positions`, a file is cut into `slices` slices of `rows_per_slice` records, at most
200. `listed` has only those with a change, with their `first_record` and
`last_record`. The rows left out because their key is repeated are not counted there.

In `across_files`, `natures` has the `count` of each nature in all the files, and
`columns` the `different` values of every column. A difference found in two files counts
twice. In the example with two files:

```json
{
  "column": "stock",
  "files": 2,
  "different": 2
}
```

With `--start`, `repair` holds `rows`, `values`, `natures`, `new_natures` and `columns`. In the
example with a starting file, `values` is:

```json
{
  "different_at_start": 4,
  "repaired": 2,
  "repaired_within_tolerance": 0,
  "untouched": 1,
  "still_different": 1,
  "repaired_share": 0.5,
  "repaired_within_tolerance_share": 0.0,
  "untouched_share": 0.25,
  "still_different_share": 0.25,
  "new": 1,
  "new_share": 0.0625,
  "reformatted": 0,
  "reformatted_share": 0.0,
  "emptied": 0,
  "new_emptied": 0,
  "still_different_emptied": 0,
  "checked": 20,
  "correct_at_start": 16,
  "different_now": 3,
  "different_in_restored_rows": 0,
  "different_in_lost_rows": 0
}
```

- `different_at_start` is the sum of the first four statuses, and `checked` of
  `different_at_start` and `correct_at_start`.
- `different_now` is `untouched`, `still_different`, `new` and `reformatted` together.
- `emptied` is `new_emptied` plus `still_different_emptied`, the first counted in `new`, the
  second in `still_different`.
- `different_now` plus `different_in_restored_rows` gives `values.different` of the compared
  file; `different_at_start` plus `different_in_lost_rows` gives the one of `start`.
- In `rows`, `matched_at_start` is `in_all` plus `lost`, `missing_at_start` is `restored` plus
  `still_missing`, and `added_at_start` is `added_kept` plus `added_removed`; `added_new` counts
  the added rows that the starting file lacks.
- In `rows` too, `duplicates_at_start` is `duplicates_removed` plus `duplicates_kept`, and
  `duplicates_new` counts those that the starting file lacks. `start_repeated` and
  `compared_repeated` count every row left out, also when the reference repeats the key as often.
- `natures` has the statuses for each nature of the starting file, `new_natures` the natures of
  the new differences, and `columns` the same for every column, with `examples` of the three
  values.
- In `examples` of the compared file, a deleted or added row has `in_start`, and a changed value
  has `start` and `status`; they are `null` without `--start`, or when the starting file lacks
  the row.

In `compared`, the column `price` of the first example is:

```json
{
  "column": "price",
  "different": 2,
  "matched_share": 0.4,
  "difference_share": 0.6666666666666666,
  "main_nature": "same_number",
  "natures": [
    {
      "nature": "same_number",
      "count": 1,
      "share": 0.5,
      "examples": [
        {
          "reference_record": 3,
          "compared_record": 3,
          "key": null,
          "before": "3.50",
          "after": "3.5"
        }
      ]
    },
    {
      "nature": "other_number",
      "count": 1,
      "share": 0.5,
      "examples": [
        {
          "reference_record": 2,
          "compared_record": 2,
          "key": null,
          "before": "149.00",
          "after": "159.00"
        }
      ]
    }
  ],
  "transformations": {
    "distinct": 2,
    "repeated": 0,
    "covered": 0,
    "listed": []
  },
  "tolerance": null,
  "tolerated": 0,
  "tolerated_share": 0.0,
  "largest_tolerated_gap": null,
  "gaps": {
    "numbers": {
      "measured": 1,
      "increases": 1,
      "increases_share": 1.0,
      "decreases": 0,
      "decreases_share": 0.0,
      "ambiguous": 0,
      "distinct": 1,
      "repeated": 0,
      "covered": 0,
      "smallest": "10",
      "largest": "10",
      "listed": [],
      "intervals": [
        {
          "lower": "10",
          "upper": "20",
          "count": 1,
          "share": 1.0
        }
      ]
    },
    "dates": null
  }
}
```

Records are numbered from 1, the first row after the header. The document and the
page keep the first 100 deleted and added rows, exact copies and conflicts, and 100
modified rows chosen so that every nature has some; `--max-examples` changes this
number. The counts always cover the whole files.

### The document of `--columns`

`<name>.columns.json` is another document: `format` `tabalyst.compare.columns`, `format_version`
`0.2.0` and `format_revision` 2. It is experimental too. It holds:

| Member | Content |
| --- | --- |
| `settings` | Delimiter, exposure of the sensitive values and `max_listed_values` |
| `summary` | The columns `changed` and `unchanged` in every file, and those `in_some_files` |
| `files` | Name, label, size, SHA-256, encoding, rows and columns of each file, and `since_previous`: the difference of rows, the columns added, removed and changed |
| `columns` | One entry for each column name, with `by_file` and `values` |

In `by_file`, `facts` holds the measures of the column in a file, and `since_previous` its
`status` (`added`, `removed`, `changed`, `unchanged` or `absent`), the codes of its `changes`
and the differences. The new and gone values have a `status`: `complete`, `partial` when there
may be others, or `not_verifiable`. In `values`, a `count` of `null` is a value that is not listed
in a file whose list is not complete.

With `--details`, `settings.distributions` is `true` and each column has its `distributions` and its
`largest_shift`, both `null` otherwise. A distribution has a `kind` (`numbers`, `years`, `lengths` or
`values`), a `binning` (`each`, one interval for each number or value, `equal` or `quantiles`), its
`intervals` and `by_file`. An interval goes from `lower` to `upper`, which it holds when
`upper_included` is `true`. For `values`, `intervals` is `null` and the counts follow the order of
the `values` of the column. In `by_file`, `null` is a file without the column; `status` is
`counted`, `withheld` for masked values or `not_counted`; `source` is `scan` or `second_reading`;
`counts` and `shares` have one figure for each interval, `others` counts the values in no interval,
and `shift` is the distribution shift since the previous file, from 0 to 1.

| Revision | Version | Change |
| --- | --- | --- |
| 1 | 0.8.9 | First format |
| 2 | From 0.8.10 | `distributions` and `largest_shift` in each column, and `distributions` in `settings` |

### Format revisions

| Revision | Version | Change |
| --- | --- | --- |
| 1 | 0.8.5 to 0.8.7 | First format: one compared file, `by_column` with the count of each column |
| 2 | 0.8.8 | `compared` is a list and holds the results of each file; `across_files`, natures, repeated changes, repeated keys, positions, shares, notices and the starting file (`start`, `repair`) are added; `by_column` becomes `columns`, and the method moves from `settings` to `reading` |
| 3 | 0.8.9 | The nature `ambiguous` becomes `ambiguous_number` and `ambiguous_date`. In `repair`, the status `reformatted` is no longer counted in `new`; the emptied values and the duplicates are added. `settings` has `date_order`, each notice has `values`, and `mixed_dates` is added |
| 4 | 0.8.10 | `settings` has `ignored_columns` and `tolerances`; the ignored columns are left out of every list of columns but the first one. `unchanged_tolerated` in `rows`, `tolerated` in `values`, and `tolerance`, `tolerated` and `largest_tolerated_gap` in each column are added. In `repair`, the status `repaired_within_tolerance` is added. `probable_key_changes`, the notice `keys_probably_changed` and the `gaps` of each column are added |
| 5 | 0.8.11 | `settings` has `date_order_by`, `date_order_groups` is added, and each file of `mixed_dates` has `contradicting` |
| 6 | From 0.8.12 | `date_order_search` is added |

A document of an earlier revision does not follow the schema of revision 6: run the
comparison again.

## Limits

- CSV files only: no Excel, JSON, folder or pattern.
- The same columns in the same order. A column added, removed, renamed or moved
  stops the command with an error, except with `--columns`.
- One column and exact values for `--date-order-by`, given or found by `--date-order auto`: no pattern, and one order for a row in every file.
- One key column. Only the first row of a repeated key is compared.
- A tolerance is an absolute gap between two numbers: none in percentage, none between two dates.
- A changed key is only pointed at: the two rows are not compared with each other.
- No option ignores a nature, such as the letter case.
- A difference is not a failure: the exit code is `0` whether the files differ or
  not. A script reads the counts in the JSON document.
- No public Python function yet, and no `compare` settings in the configuration
  file.

Every option and exit code is in the
[`tabalyst compare` command reference](../reference/cli/compare.md). To find rows
repeated inside one file, use [Tabalyst Dedup](../dedup/index.md).
