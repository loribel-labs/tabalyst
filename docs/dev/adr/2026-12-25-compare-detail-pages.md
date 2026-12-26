# Compare writes detail pages with ECharts on `--details`, from its document alone

Date: 2026-12-25

## Context

The page of a comparison lists the differences but does not show where they are in the files, nor
which columns share a nature. Report already loads Apache ECharts from a CDN in its detail pages only
(ADR `2026-11-11-report-chart-pages-echarts-cdn`).

## Decision

1. **Same split as Report.** `<stem>.compare.html` loads nothing from outside. `--details` writes
   `<stem>.compare/` with `charts-overview.html`, `rows.html` and one page per modified column. The pages
   with charts load the library of Report (`ECHARTS`, one constant), and every chart has its table.
2. **Figures in the document, always.** `positions` and `modified_rows_by_changes` do not depend on
   `--details`. They join revision 2, not published yet. The pages compute nothing and read no CSV.
3. **Bounded positions.** At most 200 slices for each file. Their size, a power of 2, comes from the
   number of rows, which `stream` only knows at the end: the counts merge two by two as the file grows,
   so the result does not depend on the order of the rows. Slices without a change are not listed.
4. **At most 100 column pages**, the columns with the most differences: a page inlines the theme and
   its fonts, about 300 KB.
5. **Ownership.** A detail page is recognized by its `generator`. The names are checked before the
   comparison, from the header. A later run deletes the pages of Compare it does not write, and nothing
   else.
6. **A sidebar as in Report** (added on 2026-12-26). `compare_parts.html` has one `sidebar` for every
   page; `details.py` gives its sections, which a test holds equal to the panels of the page.
   `compare_nav.js` is apart from `report.js`, whose tables, menus and popups these pages do not have.
   The main page has it too, with its sections alone without `--details`, and still loads nothing.

## Consequences

- The viewer's browser contacts the CDN when a page with charts opens; no data is sent.
- `rows.html` holds the examples of the document (`--max-examples`), not every row.
- Histograms of the gaps between numbers and between dates are left for later: they need scales and
  units.
- Several compared files will need one folder or one section per file: the pages read `compared[0]`.
