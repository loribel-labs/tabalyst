# Compare points at the keys that probably changed and measures the gaps

Date: 2026-12-26

## Context

With `--key`, a row whose key was rewritten, such as `00123` saved as `123` by a spreadsheet, is a deleted
row and an added one, and nothing said that they are the same. For the differences between two numbers or
two dates, the report counted them and showed examples, but not how far the values had moved: a price list
raised by 100 and one with random errors read the same.

The risk of the first is a guess given as a fact. The risk of the second is a chart whose shape comes from
its intervals.

## Decision

1. **The search never changes a count.** `probable_key_changes` points at rows that stay deleted and added.
   Their values are not compared: a wrong pair would put false differences in every column.
2. **It is automatic with `--key`**, since it reads the deleted and the added rows only, and does nothing
   when either is missing. By order, there is no key to change.
3. **Two clues, counted apart**: every other compared value is the same, or the key is the same without its
   spaces, its case and its leading zeros. There is no degree of likeness, which would need a threshold and
   a comparison of every deleted row with every added one.
4. **A pair needs to be alone on both sides.** When several rows fit, or when the clues give two different
   partners, the rows are counted as undecided. A row that one clue cannot settle and the other can is a pair.
5. **The same content needs two filled values besides the key.** With fewer, rows are alike by chance.
6. **The rules of the comparison apply**: `Rules.differs` decides whether two values are the same. Nearness is
   not transitive, so the numbers with a tolerance are not in the digest of the row. The rows with the same
   digest are read in the order of the sum of their numbers, which bounds the candidates of each, and the
   values are then checked. More than 50 rows held as candidates are undecided, so that the cost stays bounded.
7. **The gaps are measured for `other_number` and `other_date` only**, from the reference to the compared
   file. A value that reads in two ways has no gap, and is counted.
8. **The intervals are fixed**, the same for every column and every file: 1, 2, 5, 10... for the numbers, days
   for the dates. Intervals drawn from the data would need a second reading, and two files could not be read
   on one scale. They are not of equal width: the page says that a bar is a count.
9. **The bars are horizontal**, one for each interval, so that the bounds read in full on a phone. The zero
   counts between two bars are drawn: a hole is a fact.
10. **The frequent gaps are exact.** They are counted by the counter of the repeated changes, in the same
    budget and the same temporary database, and 20 are listed for each column.
11. **With a key, the Summary no longer gives the rule of half the equal values**, which decides nothing there.
12. **Revision 4 of `tabalyst.compare`**, not published yet, holds both. Durations are ISO 8601 texts in days,
    hours, minutes and seconds: a month has no fixed length.

## Consequences

- `KeyChangeFinder` holds the rows by 128-bit digests, in 5% of the budget, then on disk. A first set of
  marks leaves out the deleted rows that no added row can match: a file with deleted rows only costs nothing.
- The added rows are fed before the deleted ones; the result does not depend on the order within each.
- A row whose key was replaced and whose content changed is not found, and the page says so.
- The rows left out because their key is repeated are not searched.
