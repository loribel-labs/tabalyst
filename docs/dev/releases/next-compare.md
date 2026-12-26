# Compare (release notes, not yet attached to a version)

Notes of the changes to `tabalyst compare` made on top of the published 0.8.7. When the version
that carries them is decided, merge this file into its notes `<version>.md` and add the matching
entry to `docs/en/about/releases.md` and `docs/fr/about/releases.md`. Nothing here has been
tagged, published or deployed.

## Added

- **Repeated keys.** With `--key`, a value repeated in a file no longer stops the command. The first
  row of each key is compared; the others are counted apart, as exact copies or conflicts, in the
  summary, the page and the document, and a warning goes to the standard error. The exit code stays
  `0`.
- **Nature of each difference.** One of 14 codes, read from the two values alone, never a cause:
  `emptied`, `filled`, `whitespace`, `case`, `accents`, `same_number`, `same_date`, `ambiguous`,
  `leading_zeros`, `other_number`, `other_date`, `type_changed`, `punctuation`, `other_text`.
- **Repeated changes.** The same value before and after in a column, with its exact count; the 20
  most frequent of each column are listed.
- **Examples by nature.** Three distinct changes for each nature of a column, and modified rows
  chosen so that every nature has some.
- **Page.** A table of the columns to sort and filter, with the detail of each.

- **`--details`.** Detail pages in the folder `<stem>.compare/`: `charts-overview.html` (natures,
  columns by nature, positions, different values by row), `rows.html` with a filter, and a page for
  each modified column, at most 100. The pages with charts load Apache ECharts from a CDN, pinned and
  checked by its hash; every chart has a table. The main page still loads nothing.
- **Positions and rows by number of changes** in the document, with or without `--details`:
  `positions` (at most 200 slices of each file) and `modified_rows_by_changes`. They are part of
  revision 2, which no version has published yet.

- **Several files.** `tabalyst compare REFERENCE A B C --key id` compares up to 20 files with one
  reference and shows them side by side, in one document and one page named after the reference.
  `--label` names each file. The reference is read once; each result is the one of the file alone.
  With `--details`, the pages are shared by the files: their number does not depend on it.
- **`compared[].label` and `across_files`** in the document, also with one compared file. They are part
  of revision 2.
- **`--start`, a starting file.** With `--key`, `tabalyst compare REFERENCE A B --start S` counts, for each
  compared file, the differences of the starting file that are repaired, not touched or changed but
  still different, and the new ones, with their shares, by nature and by column. Values are counted
  in the rows that the three files have; lost, restored and added rows are counted apart. No score, no
  ranking. The summary, the page, the detail pages and the document show them: `start`,
  `compared[].repair`, `in_start`, and `start` and `status` of a changed value, all part of revision 2.

- **`--language fr`.** The page, the detail pages and the charts of Compare in French, with figures
  written the French way. English stays the default. The document, the file names, the summary and
  the messages do not depend on it. In Python, `render_compare_page` and `render_detail_pages` take
  `language=`.

## Changed

- **`tabalyst.compare` 0.2.0 revision 2** (breaking): `compared` is a list of files, each with its
  results; see "Format revisions" in `docs/en/compare/index.md`. A script that reads `rows`,
  `values`, `by_column` or `examples` at the root must read them in `compared[0]`.
- The window of `stream` by order takes 85% of the memory budget past what is set aside, instead of
  all of it, to leave room for the count of the repeated changes.
- `KeyIndexError` becomes `TemporaryStorageError` (`tabalyst.compare.engine`, not a public API).

- The message of `--method memory` beyond the budget says "Reading the files in memory" instead of
  "Reading both files in memory".

- Compare is no longer presented as a first version, in the README and the documentation.
- With a starting file, the page says "All were read whole into memory" instead of "Both". A count of
  one takes the singular ("1 row", "1 reference row").

## Fixed

- **`--force` never replaces a compared file.** Up to 0.8.7, `tabalyst compare a.csv b.csv -o a.csv
  --force` replaced the reference with the JSON document. Compare now refuses, before it reads
  anything, an output that leads to one of its input files, however many, with or without `--force` (exit
  code `4`). Both outputs are checked, the JSON document and the web page, at their default paths
  too. A relative path, another case where the file system ignores it, a symbolic link and a hard
  link are recognized.

## Documentation to simplify at the release

The public pages describe both behaviors, because the site can be rebuilt from `main` while 0.8.7
is the published version. Once the fix is published, keep only the new behavior in
`reference/cli/compare.md` (option `--force`, the two paragraphs after the options, exit code `4`)
and `reference/cli/index.md` ("Compare inputs"), in English and in French. Do the same in
`compare/index.md` (the paragraph on version 0.8.7, "After 0.8.7" in the format revisions) and in
`reference/cli/compare.md` (options `--key` and `--language`, exit code `4`), and in
`about/limitations.md` (Compare, languages of the pages).
