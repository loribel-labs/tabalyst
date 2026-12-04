# Generate puts main files at the top and the rest in a folder named after them

Date: 2026-12-04 (release 0.8.4)

## Context

A Generate run wrote every file at the same level: clean and altered CSVs, change logs, summaries, metadata, ground
truth and branch files. A user could not tell the data to use from the technical files, and a simple Computer run wrote
a metadata file nobody asked for. Each generator planned its own paths, so the rules differed between Computer, the
declarative packages and the relational mode, and `-o` dropped files that `-d` kept.

## Decision

- One module, `generate_layout.py`, places every planned file. A generator plans files by name, role and set; the
  module puts the main files at the top and the others in the set's folder, named after the main file without its
  final `.csv`, or `insurance-relational[-<locale>]` for the relational tables. Roles come from the definition (profile
  targets, `combine` inputs), never from file names.
- An anomaly profile makes the altered file the main file; the clean file is its `original`. Several profiles or
  locales are independent sets, each with an identical copy of the clean file, generated once.
- The metadata is tri-state (`--metadata`, `--no-metadata`, automatic). Automatic writes it only when the set has a
  folder anyway. It lives in the manifest, else the summary, else a `.meta.json` file: never twice.
- `-o` follows the same layout; it opens one anomaly profile to every package with one dataset. Insurance, relational
  and several profiles still need `-d`.
- The manifest goes to revision 2: `files[].path` relative to the manifest, optional `metadata`.
- `--force` deletes only a stale metadata file proven ours (format and `package_id`), then an emptied folder. No
  migration of the flat layout, no `--legacy` option.

## Consequences

- Breaking change for scripts that read a supplementary file at the top of the destination. Names and CSV bytes are
  unchanged.
- With several profiles, each set holds a copy of the clean original: more disk, but every set moves on its own.
- Several manifests of one relational run each carry the same metadata: each manifest stays self-sufficient.
- Fixed in passing: the ground truth of a multi-locale Insurance run was keyed by dataset and profile only and could be
  reused across locales; it is now keyed by locale too.
