# Compare settles dates on request and counts apart what a cleaning only rewrote

Date: 2026-12-26

## Context

On real files, `compare --start` showed more than a million "new differences" for cleanings that had only
written the dates in another format, and hundreds of thousands of dates that read in two ways. The real
damage was lost among them. The duplicates that a cleaning removed appeared only as a difference between two
counts of repeated keys, and the values it emptied only as one nature among others.

## Decision

1. **A fifth status, `reformatted`.** A value correct at the start that is now the same date in another format
   (nature `same_date`) is no longer `new`. Only dates: a number written in another way stays a new
   difference. A value that already differed at the start stays `still_different`: it is not the text of the
   reference.
2. **`--date-order dmy|mdy`, never guessed.** By default a date that reads in two ways stays ambiguous, and a
   notice counts these dates and names the option. The order holds for every file and settles only the dates
   with two readings. Compare does not infer it from the column: a wrong guess would turn a real change into
   a reformatted date without a trace.
   Real files mix both orders in one column, and one order then turns thousands of correct dates into new
   differences. So Compare warns, with or without the option, when a column has dates that read only with the
   day first and others only with the month first, in one file or between files (`mixed_dates`). It reads for
   that only the dates of the differences, already read for their nature: the whole columns would cost a second
   reading of every value, and a date that no file changed cannot be misread.
3. **`ambiguous` becomes `ambiguous_number` and `ambiguous_date`**, because the option settles only the
   second one.
4. **A duplicate is a row that repeats a key more often than the reference does**, counted by key. Which row
   was removed does not matter, and a key that the reference repeats is not a duplicate. The key index keeps
   three counts for each key. `start_repeated` and `compared_repeated` do not change.
5. **Emptied values are a part of `new` and of `still_different`**, shown apart, not a sixth status: the
   statuses keep adding up.
6. **The denominators do not change.** Values are a share of those in the rows that the three files have; the
   rows missing at the start are still counted apart.
7. **Revision 3 of `tabalyst.compare`.** Revision 2 is no longer read: the format is experimental and the
   comparison can be run again.

## Consequences

- The examples of the modified rows are chosen for each nature and each status, so that the filters by status
  find some whenever the counts have some and the limit allows it.
- Files that do not write their dates in the same order cannot be settled in one command. An order that
  depends on another column is left for later.
- The most frequent values, distinct values, empty values and types stay in `report` and `compare --columns`.
