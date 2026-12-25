# Compare (release notes, not yet attached to a version)

Notes of the changes to `tabalyst compare` made on top of the published 0.8.7. When the version
that carries them is decided, merge this file into its notes `<version>.md` and add the matching
entry to `docs/en/about/releases.md` and `docs/fr/about/releases.md`. Nothing here has been
tagged, published or deployed.

## Fixed

- **`--force` never replaces a compared file.** Up to 0.8.7, `tabalyst compare a.csv b.csv -o a.csv
  --force` replaced the reference with the JSON document. Compare now refuses, before it reads
  anything, an output that leads to one of its two input files, with or without `--force` (exit
  code `4`). Both outputs are checked, the JSON document and the web page, at their default paths
  too. A relative path, another case where the file system ignores it, a symbolic link and a hard
  link are recognized.

## Documentation to simplify at the release

The public pages describe both behaviors, because the site can be rebuilt from `main` while 0.8.7
is the published version. Once the fix is published, keep only the new behavior in
`reference/cli/compare.md` (option `--force`, the two paragraphs after the options, exit code `4`)
and `reference/cli/index.md` ("Compare inputs"), in English and in French.
