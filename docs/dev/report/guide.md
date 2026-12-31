# The plain reading: the `guide` block

Technical contract of `report.datasets[].guide` (2026-12-23). Maintainer
documentation, never published. Tests: `tests/report/test_guide.py`. ADR:
`docs/dev/adr/2026-12-23-report-guide-plain-reading.md`. Neighbouring contracts:
`understand.md` (whose scope left actions and roles out), `summary-table.md`,
`column-page.md`.

## 1. Goal

A reader who is not a data specialist understands the data, knows what to do first
and meets no unexplained word. The report stays as complete and detailed as before.

## 2. Modules

| Module | Role |
| --- | --- |
| `report_guide_models.py` | Closed lists of codes and the models of the block |
| `report_guide.py` | The rules; thresholds as constants; `RULE_VERSION` |
| `report_themes.py` | The findings by theme and the columns by use (sections 7 and 8) |
| `report_guide_labels.py` | Every sentence, the advice per finding code, the glossary |

`report_summary.attach_summaries` calls `build_guide` last, since it reads
`columns[].summary`, `table`, `relations`, `insights_summary` and `understand`.
Rendering never calls a `build_*` function of `report_guide`.

## 3. Rules

- `brief`: from what the data is to where to start; a fact that does not apply is
  absent. The columns that carry the blanks are named when at most five of them, and
  at most a third of the columns, hold 90% of the blanks.
- `columns[].role` follows the classification alone, never the name of the column. Two
  refinements: `key` when the identifier uniqueness is complete and proves it, and
  `repeated_text` when the distinct values are exact and at most 5% of the values.
- An average is compared with the median only when both are above zero.
- `priorities` are the entries of `table.signals` plus the duplicate records, by level
  (`fix`, `decide`, `clean`, `check`), share, then count. An Error is always `fix`.
  An identifier with at least 10% of repetitions is `check`: it probably names something
  the records refer to.
- `clues`: the first of each code, then the others in turn; 24 at most, 6 shown.
- A near miss is compared without case; two values with different digits are two codes;
  a difference of case alone is already a spelling variant and is not repeated.
- `empty_together` compares counts, not records: the words say "probably".
- `sections`: at most one per section anchor.

## 4. Exposure

A `mask` or `hide` column gives its role, its share of blanks and the note `withheld`.
No clue on its values, no average, no dominant value, no time span.

## 5. Words

- English, short sentences, present tense, no unexplained term.
- What was counted first, then what it may mean; "may" or "probably" for every
  interpretation; never a decision taken for the reader.
- Rounded shares (`about`), never 0% nor 100% when it is neither; the tables hold the
  exact figures.
- Everything that comes from the file goes through `Markup.format`, which escapes it.

## 6. Page

| Block | Place |
| --- | --- |
| Summary, three cards | Top of `overview` (`#brief`) |
| Reading of a column | Under the sentence of the Column overview; identity block of the column and Insights pages |
| By theme | Top of `quality` (`#themes`) |
| Filter by use | Toolbar of `summary` |
| Where to start | `quality` (`#priorities`) |
| Worth a question | `quality` (`#clues`) |
| In this file | First line of the body of a section |
| Sentence of a relation | First cell of the relation tables, written at render from the stored shares |
| Plain word under a table head | `table_head(hint=...)` |
| Glossary | Last section of Technical reference (`#glossary`) |

The Understand group uses neutral colours only. The level of a priority is written; its
colour only repeats it.

## 7. Themes (revision 13)

- Five, always all, in a fixed order. `THEME_OF` gives the theme of each finding code; a test
  fails for a code without one. Ambiguous dates and numbers are in `consistency` (maintainer,
  2026-12-31).
- A theme adds no check and no Error nor Issue. Its figures come from the findings of every
  column, not from `table.signals`, which is capped. Two kinds are never added.
- `completeness` reads the missing values, class `information`, neutral dot (CA-16).
- `none_detected` needs every applicable check complete; the duplicates count as a check of
  `uniqueness`. A theme never replaces the priorities: one groups, the other orders.
- Left out: structure and relationships, which have no finding code today.

## 8. Uses (revision 13)

- `USE_OF` groups the 17 roles in five uses; `constant`, `mixed`, `empty` and `unknown` have none.
- The sentence of the Column overview and the filter read the same groups.
