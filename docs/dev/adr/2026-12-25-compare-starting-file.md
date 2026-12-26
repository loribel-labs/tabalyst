# Compare reads what became of a starting file

Date: 2026-12-25

## Context

A file with known differences is often cleaned in several ways, and the right version exists. Comparing
each result with the reference tells what is still different, not what was repaired nor what the cleaning
broke. Decision D3 (2026-11-16) kept every rate out of the public commands. The maintainer revised it on
2026-12-25 for Compare only: neutral counts and shares, no score, no ranking.

## Decision

1. **A third file, `--start`.** It is not called "before": in Compare, "before" is already the value of the
   reference.
2. **Four statuses, read on three values**: `repaired`, `untouched`, `still_different`, `new`. Values are
   compared as text, as everywhere in Compare.
3. **Rows and values apart.** A value has a status only in the rows, by key, that the three files have. A
   missing row is a row, never a row of altered values: that would drown the real changes and distort every
   share. Rows have their own cases (lost, restored, still missing, added).
4. **Every share comes with its counts**, and the document says how they add up to those of the plain
   comparisons, the rows left apart included.
5. **A nature on each side.** A repair is counted under the nature of the difference at the start, a new
   difference under its own.
6. **A key is required**, and the starting file cannot be another input.
7. **The starting file is compared first**, as any file, and its rows stay in the key index: only those
   that differ from the reference are stored again. The memory budget covers them.

## Consequences

- The shares of two files may not cover the same rows, when one lost more of them. The counts are beside
  each share and the lost rows in the same section.
- Rows that only the starting and the compared files have are counted, but their values have no status: no
  reference says which is right.
- A column repaired everywhere has no difference left, but keeps its detail page.
- The scores and the experiments on several seeds stay in `tabalyst-lab/benchmarks/`.
