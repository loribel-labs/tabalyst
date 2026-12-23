# The report carries a plain reading of the data in a `guide` block

Date: 2026-12-23

## Context

The report of 0.8.6 is complete, and written for someone who knows the words of
data analysis. Nothing says what a column is for, which finding to look at first or
what to do about it, and a detailed section opens on a table without a conclusion.
The maintainer wants to keep every detail and make the report readable by a
non-expert, interpreting and preprocessing wherever the data allows it.

`docs/dev/report/understand.md` left recommended actions and the analytical role of
the columns out of its scope. This decision opens them.

## Decision

1. A new member, `report.datasets[].guide`, built by `report_guide.py` at the end of
   `attach_summaries`, holds the summary, the role of each column with its notes, the
   order of the findings, the clues and one conclusion per section: codes, figures,
   ids and exposed values, no sentence.
2. The sentences are in `report_guide_labels.py`, one place to review the tone. A
   sentence says what was counted, then what it may mean.
3. A clue is not a finding. It never changes a count of Errors or Issues and it ends
   with a question to someone who knows the source.
4. Rules are deterministic, with fixed thresholds in the module and a `rule_version`.
   They read the document only: no new analyzer, no second reading of the source.
5. Nothing is removed from the page. The plain words are added above or under the
   technical ones, and a static glossary closes the report.

## Consequences

- One Report revision bump, 11 to 12.
- The Understand group stays neutral: its sentences use no attention colour and the
  Column overview still has no Error nor Issue.
- The page is about 15% longer; the further priorities and clues are folded.
- A new finding code needs its advice in `ADVICE`; a test fails without it.
- Contract: `docs/dev/report/guide.md`.
