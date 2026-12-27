# Compare draws the distributions of the columns of several files

Date: 2026-12-26

## Context

`tabalyst compare --columns` tells that a range or a list of values changed, not that the values moved
inside the same range. ADR `2026-12-26-compare-columns` left the distributions to a next step, since they
need intervals common to the files.

## Decision

1. **On demand, with `--columns --details`**, refused until now. The main page still loads nothing from
   outside; the pages of `<first stem>.columns/` load the same chart library as the other detail pages.
2. **The counts of Scan first.** Lists of values, dates by year, lengths of texts and numbers up to
   100,000 distinct values need no other reading: `--details` raises the number of values Scan lists for
   that, and the comparison still reads the first 100, so that no other figure depends on the option.
3. **A second reading only for the numbers beyond**, in one pass per file for all its columns, named in
   the progress and in the summary. The digest of the file is checked, and a column whose count of
   numbers is not the one of Scan is `not_counted` rather than wrong.
4. **Common intervals.** At most 30 of equal width between the lowest and the highest number of all the
   files. Between integers they hold as many integers each, otherwise the counts would draw peaks that the
   data does not have; there may then be fewer than 30. When one interval holds 75% of the values or more
   and the quantiles at least halve it, the bounds follow the quantiles. The 75% chooses a scale: it is
   not a judgment on the data. Each file weighs the same in this choice.
5. **The shift is half the sum of the differences of shares**, 0 to 100%, the values in no interval
   counting as one more. It is computed on integers, so equal shares give exactly 0 whatever the number of
   rows. It has no threshold, raises no alert and never marks a column as changed. It depends on the
   intervals: the page says so.
6. **The lengths of texts only for a column with no other distribution**: beside numbers or a list they
   add nothing.
7. **At most 100 pages**, those of the columns that shift the most, as for the other detail pages; the
   document has every distribution. A masked or hidden column gives none.
8. **`tabalyst.compare.columns` becomes revision 2**: `distributions` and `largest_shift` in each column,
   `null` without `--details`, and `settings.distributions`.

## Consequences

- The second reading is done by one process. On numbers beyond 100,000 distinct values it takes about as
  long as the scan.
- `--memory-budget-mb` stays refused with `--columns`: Scan has no such budget.
- Dates of yearly exports shift by nearly 100% every year, which is true and expected.
