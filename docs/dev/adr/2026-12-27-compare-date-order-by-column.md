# Compare reads the dates of a row in the order given for the value of a column

Date: 2026-12-27

Completes `2026-12-26-compare-date-order-and-duplicates`, which left this case for later.

## Context

A file put together from several sources writes its dates in both orders, one per source. No single
`--date-order` reads it: `dmy` alone and `mdy` alone each turn correct dates into other dates, and without
the option every date with two readings is ambiguous. Yet a column of the file often names the source, and
within a source the order never changes.

## Decision

1. **`--date-order-by COLUMN`, with `--date-order VALUE=dmy|mdy` for each value.** The form is the one of
   `--tolerance COLUMN=NUMBER`, split on the last `=`. `--date-order` without a value stays the order of the
   other rows, and works as before when it is alone. One column, exact values: no pattern.
2. **The value is the one of the reference row**, for the row of every file matched with it. The reference is
   the only file assumed to be right, and the same pair must be read alike in the starting file and in the
   compared ones, or a repair would change with the reading.
3. **Nothing is inferred.** A row whose value is not listed keeps its dates ambiguous, and they are counted.
   Proposing the column from the data is left for later.
4. **The rule is checked, not trusted.** `date_order_groups` counts, for each value and file, the dates settled,
   still ambiguous, and readable only in the other order. The last ones give a warning, as does a value that no
   reference row has. `mixed_dates` then lists only the columns with such a contradiction: two orders in a
   column are what the rule is for.
5. **A repeated change is counted by (column, before, after, nature).** The same two texts may be one date in a
   row and two in another. The nature is enough: without the option it follows from the two texts, so the counts
   do not change.
6. **The order of a deleted row is kept for the search of the changed keys** only when its key is a date and its
   order is not the default one, since nothing else there depends on it.
7. **Revision 5 of `tabalyst.compare`.** Revision 4 is no longer read.

## Consequences

- `Rules.order_of(reference_row)` is the only place that decides an order. The code that reads a date takes the
  order as a parameter, never from the settings of the comparison.
- A cleaning that writes the dates of a source in the opposite order is misread; only its dates with one
  reading reveal it. An order for each file would be another option.
- `--columns` matches no row: it refuses the option.
