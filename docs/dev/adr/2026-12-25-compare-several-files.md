# Compare sets several files side by side against one reference

Date: 2026-12-25

## Context

The same file is often corrected in several ways. Comparing each one with the original gave as many
documents and pages, to be read against each other by hand. Revision 2 of `tabalyst.compare`, not
published yet, already had a list of compared files.

## Decision

1. **Independent comparisons.** Each file is compared with the reference alone, and its result is
   the one it has in a comparison of its own. No file is compared with another one.
2. **A key is required** beyond one compared file. An alignment by order may differ from one file to
   the next for the same reference row.
3. **The reference is read once.** The key index keeps the reference row and, when it differs, the
   first compared row of the key. An entry holds the number of the last file that took it, so nothing
   is rewritten between two files; only the keys the previous file added are removed.
4. **One method for all**, chosen from the reference and the largest compared file, since one compared
   file is held at a time.
5. **One document and one page**, named after the reference and beside it. `compared[]` keeps the order
   of the command. `across_files` adds the natures and the columns up; it gives no score and no rank.
6. **Labels.** The document names files without their folder, so files of the same name are told apart
   by their position, or by `--label`. The folders are never written.
7. **Detail pages by subject, not by file.** The overview, the rows and each column have one page for
   all the files, so the limit of 100 column pages holds whatever the number of files. The charts of a
   kind share one scale.
8. **At most 20 files**, since each one adds its examples to the document and the pages.

## Consequences

- Each file has its own matched rows: the shares of two files may not cover the same rows. The page
  says so. Rates on the rows present in every file are left to the file to repair (next step).
- The examples of each file are chosen on their own: they do not show one key across the files.
- A pattern of the shell that also matches the reference is refused, with a message.
