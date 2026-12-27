# Compare leaves out the columns it is told to and counts apart the gaps it accepts

Date: 2026-12-26

## Context

An update date or a rounding in an export made every row of `compare` a modified one, and the real
changes were lost among them. Without a key, a column that changes on every row could even keep the rows
from being matched. Compare had no option for either: values are compared as text.

The risk of such options is silence: a report that shows no difference because it did not look.

## Decision

1. **`--ignore COLUMN`, for every file.** An ignored column has no count at all. It is left out of every list
   of facts about columns, instead of being given with 0 difference, and named in `settings.ignored_columns`,
   in the summary and at the top of every page. Its values stay in the deleted and added rows. The files must
   still have the same columns: the option does not relax the structure.
2. **An ignored column plays no part in the matching.** By order, the rows are matched on their other
   values. Two rows of one key that differ only by it are exact copies.
3. **`--tolerance NUMBER` or `COLUMN=NUMBER`, an absolute gap, bound included.** The gap is an exact
   subtraction of decimals: in binary, `0.3 - 0.1` is more than `0.2`. A percentage would need a rule around
   zero, and a choice of the value it is a part of.
4. **Only two numbers have a gap**, read as the natures read them. An ambiguous number has two values, and
   a tolerance must not choose one of them. Dates and texts are not concerned.
5. **A tolerated value is a third kind, neither different nor identical.** Each column has the count of these
   values and their largest gap; the unchanged rows that hold some have their own count. `3.50` and `3.5` have
   a gap of 0 and are counted there too, not among the identical values.
6. **The tolerance applies after the matching.** By order, rows are still matched on their texts: a match by
   nearness would depend on the order in which the rows are tried, and would cost a comparison of numbers for
   each pair. For the same reason, two rows of one key are copies only when their texts are equal.
7. **Since the start, a tolerated value is correct**, at the start and now. A value brought back within the
   tolerance has its own status, `repaired_within_tolerance`: `repaired` keeps meaning the exact text of
   the reference, and the shares of the exact repairs do not change of meaning with the option.
8. **What cannot apply is refused before any reading**: an unknown column, the key ignored or given a
   tolerance, a column both ignored and tolerated, every column ignored. A tolerance for every column
   does not concern the key.
9. **The tolerances and the gaps are texts in the JSON document**, since a JSON number is read as a binary
   one by most tools.
10. **Revision 4 of `tabalyst.compare`.** Revision 3 is no longer read.

## Consequences

- One object, `Rules`, is resolved once against the header and passed to the three methods: what counts as a
  difference has a single definition.
- With ignored columns, the window of `stream` by order holds a second tuple for each row; its size takes it
  into account.
- The position of a column in the facts is no longer its position in the files. The name of a detail page
  keeps the latter, so that a page keeps its name whatever is ignored.
- A nature cannot be ignored. An option for it would hide changes by their kind over every column, which is
  another decision.
