# Compare names what differs, continues on a repeated key and prepares several files

Date: 2026-12-25

## Context

`tabalyst compare` counted the values that differ without saying what they are, and stopped at the
first repeated key. Its document (`tabalyst.compare` 0.2.0 revision 1) held one compared file at its
root and refused any other member, while several compared files are planned.

## Decision

1. **Repeated keys.** Compare warns and continues. The first row of each key is compared, in each
   file. A later row is an exact copy of the first row of its key in the same file, or a conflict.
   It is counted neither as deleted, nor as added, nor as modified. Rows are compared whole, never
   by a digest, so the key index keeps the first compared row once a key is taken.
2. **Nature of a difference.** One code for each different value, the first that fits in a fixed
   order, from the two values alone: no cause, no evidence from the column. Numbers and dates are
   read by the detectors of Scan and tried before punctuation, or `3.50` changed to `350` would pass
   for a detail. When a value reads in two ways and the answer depends on it, it is `ambiguous`.
3. **Repeated changes** are counted exactly, in memory and then in a temporary SQLite database, not
   by an approximate counter: `memory` and `stream` then agree whatever the order of the rows.
4. **Examples** do not depend on the order either: the lowest reference records of each nature.
5. **Revision 2** makes `compared` a list, with one entry for now, and puts every share, order and
   notice in the document. The page computes nothing.

## Consequences

- Revision 1 is no longer read.
- A file whose every value changed writes about as much temporary text as its changed values.
- The budget past what is set aside is shared: 85% for the reference rows held, 5% for the changes.
- `ambiguous` may be frequent in a column of dates; reading the column first would lower it, at the
  cost of another reading.
