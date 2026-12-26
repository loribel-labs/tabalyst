# Compare sets the columns of several files side by side

Date: 2026-12-26

## Context

Files of a similar structure and different content, such as yearly exports, have no rows to match.
`tabalyst compare` then reads every row as deleted and added, or pairs unrelated rows when the
identifiers start again. It says nothing of a new status or a wider range.

## Decision

1. **An option, `--columns`**, not another command. The options about rows are refused with it, never
   ignored.
2. **Each file against the previous one**, 2 to 20 files, in the order given.
3. **Columns are matched by exact name**, and by occurrence for a repeated name. No renaming is guessed.
4. **Every measure comes from Scan**, run with the same settings on each file. Compare measures nothing
   and saves no scan. The inference of patterns and the observations are off: no figure reads them.
5. **What a column is compared on is decided over all the files**: numbers when one file classes it as
   numeric, dates as temporal, values as categorical. Scan needs 500 values to call a column
   categorical, so a text column with a complete list of at most 49 values, each twice on average, is
   compared on its values too: a new status in a small export must not be passed over. A column that changes class keeps both readings.
6. **A change is a fact without a threshold**: type, share of missing values, limits of the numbers or
   dates, new or gone values. Distinct values, mean and median almost always move, so they are shown and
   mark nothing. A column without a mark is "without a change found", never "identical".
7. **A value is new or gone only against a complete list.** A truncated, masked or missing list gives
   `not_verifiable`.
8. **A document of its own**, `tabalyst.compare.columns`: `tabalyst.compare` does not change.

## Consequences

- Yearly dates mark their column every time, which is true and expected.
- Distributions need intervals common to the files, so another reading: they are left to a next step.
