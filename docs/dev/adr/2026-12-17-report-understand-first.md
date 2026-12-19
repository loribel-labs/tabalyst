# Report reads understand first, and the `understand` block holds its choices

Date: 2026-12-17 (lot U0 of the Report Understand plan)

## Context

In Tabalyst 0.8.5 `report.html` opens on the Finding types and the list of
Errors and Issues, and its Summary table mixes what a column is with what is
wrong with it. A report on a clean dataset says little, a report on a messy one
says first what is wrong. The maintainer wants the report to make the data
understood first, then qualified.

The page already prints, since lot R10b, members built with the document
(`columns[].summary`, `table`, `relations`, `insights_summary`); the maintainer
confirmed on 2026-12-17 that every new computation goes the same way.

## Decision

1. `report.html` is organised in four groups: Understand your data, Data quality,
   Detailed analysis, Technical reference. Existing sections move; their content
   and rules do not change. Existing anchors keep naming the same content.
2. The Summary table is split into Column overview (what a column is) and Column
   quality (Missing, Errors, Issues), on the same rows.
3. A new member, `report.datasets[].understand`, built by
   `report_understand.py` in `attach_summaries`, holds the neutral overview, the
   composition by family, the highlights, the key distributions and the rows of
   the preview: codes, numbers, ids and exposed values, no sentence.
4. Highlights are a closed, ordered list of codes with fixed thresholds, not a
   salience score; distributions are chosen by a fixed rule and their bars are
   grouped in the document. A `mask` or `hide` column is never drawn.
5. A computation may live at render while a lot is validated visually; the lot
   ends when it is in the document.

## Consequences

- One Report revision bump (10 to 11) for the release that ships the member.
- The page stays one self-contained file with no script from outside; the bars
  are inline SVG or CSS.
- The rules of the highlights are easy to audit and to test, at the cost of
  being less adaptive than a score; a score can replace them later behind
  `rule_version`.
- Column pages, Insights pages and chart pages are aligned in a later lot.
- Contract: `docs/dev/report/understand.md`.
