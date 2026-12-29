# Compare searches for the order of the dates on request, from the dates with one reading

Date: 2026-12-28

Completes `2026-12-27-compare-date-order-by-column`, whose point 3 left the search for later.

## Context

`--date-order-by` needs the column and the order of each of its values. On an unknown file, finding them by hand
means reading the dates source by source. The dates with one reading (`25/12/2026`) already prove the order that
their row was written in, and the maintainer's files have a column that explains every one of them.

## Decision

1. **`--date-order auto`, only on request.** Without it nothing is searched for and no count changes: the rule of
   the earlier decisions, never to guess an order, stays the default. The messages about ambiguous dates name the
   option.
2. **The reference and the starting file prove, the compared files do not.** A cleaning that swapped the day and
   the month would make its mistake the rule. The starting file is needed: a source that the reference writes in
   ISO has no proof there.
3. **Rows are counted, not dates.** The dates of a row come from one source. An order needs 10 rows of one file
   (`MIN_PROOF_ROWS`), not added over the two files, since the starting file repeats the rows of the reference.
   The Scan asks for 3 values, but it does not choose among columns: with many of them, 3 fit by chance.
4. **No contrary date in the column.** One rules the column out. When the user names the column
   (`--date-order-by COLUMN --date-order auto`), it only leaves out its value: the column is known to be right.
5. **One order when all the proofs agree**, without a column.
6. **Among several columns**, the one that settles the most dates, then reads the most proofs, then has the fewest
   values, then comes first. The others are named. The key, the columns of the reference with such a date (they
   explain themselves) and those with more than 1,000 values (`MAX_ORDER_VALUES`) are never candidates.
7. **A reading of its own, before the comparison**, whatever the method. Matching by order pairs the rows as it
   reads them, so the order must be known first; one code for every method is worth about 20 seconds for a million
   rows of 50 columns.
8. **The result becomes the rule.** `search_date_order` gives the `date_order` or the `DateOrderBy` that the options
   would have given, and the rest of Compare does not know where it comes from. The document keeps the proofs in
   `date_order_search`, with the options that do without the search. Revision 6 of `tabalyst.compare`.

## Consequences

- One wrong date in the reference or in the starting file is enough for no column to be found. The warning then
  advises naming the column.
- An order that changes from one column of dates to another, or that depends on two columns, is not found.
- A row without a proof of its own is read in the order of its value: a source that mixes both orders without a
  single contrary date with one reading would be read wrong, and nothing would show it.
