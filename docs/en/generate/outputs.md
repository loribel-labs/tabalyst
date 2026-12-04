---
title: Generate output files and folders
description: Where tabalyst generate puts the main CSV files, the folder of supplementary files beside each one, and the generation metadata that --metadata and --no-metadata control.
---

From Tabalyst 0.8.4, `tabalyst generate` puts the data you use at the top of
the destination and everything else in a folder beside it. A simple run writes
one CSV and nothing more:

```console
tabalyst generate --example computer --rows 100000 --locales fr -d output
```

```text
output/
└── computers-fr.csv
```

A run with an anomaly profile writes the CSV with errors at the top, and the
clean original, the change log and the summary in a folder named after it:

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic -d output
```

```text
output/
├── computers-fr.dirty_realistic.csv
└── computers-fr.dirty_realistic/
    ├── computers-fr.csv
    ├── computers-fr.dirty_realistic.changes.csv
    └── computers-fr.dirty_realistic.summary.json
```

## Main files and supplementary files

Every run follows the same rules, for every example, every profile and your own
packages:

- A **main file** is the data a run is for. It sits directly in the
  destination.
- Every other file is a **supplementary file**: the clean original of an
  altered file, the change log, the summary, the ground truth, the branch files
  of Insurance, the metadata. It goes to the folder of its main file, whose name
  is the main file's name without the final `.csv`: `dataset.profile.csv` has
  the folder `dataset.profile/`.
- The folder exists only when it holds at least one file. No supplementary file
  is ever written at the top of the destination.
- Files keep the names they had before 0.8.4; only their folder changed.

A dataset and its folder form a set that you can move or copy on its own: the
references inside the folder are relative.

When an anomaly profile alters a dataset, the altered CSV becomes the main file
and the clean CSV becomes a supplementary file of it. With several profiles,
each profile is a set of its own, and each folder holds an identical copy of
the clean original. The rows are still generated once:

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic,dirty_stress -d output
```

```text
output/
├── computers-fr.dirty_realistic.csv
├── computers-fr.dirty_realistic/
│   ├── computers-fr.csv
│   ├── computers-fr.dirty_realistic.changes.csv
│   └── computers-fr.dirty_realistic.summary.json
├── computers-fr.dirty_stress.csv
└── computers-fr.dirty_stress/
    ├── computers-fr.csv
    ├── computers-fr.dirty_stress.changes.csv
    └── computers-fr.dirty_stress.summary.json
```

Each language is a set of its own too: `--locales en,fr` gives
`computers-en.*` and `computers-fr.*` sets side by side.

## Insurance

The combined CSV is the main file; the three branch files are supplementary
files of it:

```text
output/
├── insurance-combined.csv
└── insurance-combined/
    ├── insurance-main.csv
    ├── insurance-ontario.csv
    ├── insurance-quebec.csv
    └── insurance-combined.meta.json
```

With an anomaly profile, the altered combined file is the main file, and its
folder holds the clean combined file, the branch files, the change log, the
summary and, for a scenario profile, every ground truth file (`truth.csv`,
`rules.json`, `metrics.json`, `manifest.json` and, for a machine learning
profile, `ml_labels.csv`, `splits.csv` and `latent.csv`):

```text
output/
├── insurance-combined.dirty_realistic.csv
└── insurance-combined.dirty_realistic/
    ├── insurance-combined.csv
    ├── insurance-main.csv
    ├── insurance-ontario.csv
    ├── insurance-quebec.csv
    ├── insurance-combined.dirty_realistic.changes.csv
    └── insurance-combined.dirty_realistic.summary.json
```

With `--relational`, every table is a main file. Their ground truth goes to one
shared folder, `insurance-relational/`, or one folder per language when
several are asked (`insurance-relational-en/`, `insurance-relational-fr/`):

```text
output/
├── customers.csv
├── contracts.csv
├── claims.csv
├── payments.csv
└── insurance-relational/
    ├── customers.truth.csv
    ├── customers.manifest.json
    └── ...
```

## Generation metadata

The metadata of a run records what reproduces it: the package and its version,
the SHA-256 of every file of the package, the effective options (rows, seed,
reference date, period, language, profiles, market and units where they apply)
and the versions of Tabalyst and Python.

| Run | By default | `--metadata` | `--no-metadata` |
| --- | --- | --- | --- |
| Simple, one CSV | not written | written | not written |
| With an anomaly profile | written | written | not written |
| Insurance (branch files) | written | written | not written |
| With ground truth | written | written | not written |
| Relational | written | written | not written |

By default the metadata is written only when the set has a folder anyway, so a
simple run stays one CSV. `--metadata` and `--no-metadata` cannot be combined.

The metadata never has a file of its own when a JSON document of the set can
hold it. It goes, in this order of preference:

1. into the `manifest.json` of the ground truth, as its `metadata` member;
2. otherwise into the anomaly `summary.json`, as its `metadata` member;
3. otherwise into a metadata file in the folder: `computers.meta.json` for
   Computer, `<dataset>.meta.json` for the other packages.

A member the host document already states (the package version, the version of
Tabalyst) is not repeated in its `metadata`. `--no-metadata` removes only that
optional block or file: the summaries, change logs, ground truth, manifest
digests and references stay as they are.

A Computer request file (`--request`) accepts `"metadata": true`, `false` or
`null`; `null`, like a missing member, is the automatic mode. `--metadata` and
`--no-metadata` win over the request.

## `-o` and `-d`

`-d` names the destination folder and Tabalyst names the main files. `-o` names
the main file itself and follows the same rules: its folder is named after it,
and its change log and summary after it too. The clean original and the
metadata file keep their usual names:

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic -o output/pcs.csv
```

```text
output/
├── pcs.csv
└── pcs/
    ├── computers-fr.csv
    ├── pcs.changes.csv
    └── pcs.summary.json
```

`-o` takes one anomaly profile, one language, and a package with one dataset:
Computer, CRM, e-commerce or a package of your own with one dataset. Insurance,
`--relational` and several profiles need `-d`.

## Existing files and `--force`

Every path is planned before anything is written. Without `--force`, an
existing main file or supplementary file, or a file where a folder must go,
stops the command before any write.

With `--force`, the files of the run are replaced. A metadata file that an
earlier run of the same package left in a set's folder, and that this run no
longer writes, is deleted, and the folder with it if it is then empty:

```console
tabalyst generate --example computer --locales fr -d output --metadata
tabalyst generate --example computer --locales fr -d output --no-metadata --force
```

```text
Created: output/computers-fr.csv
Removed: output/computers-fr/computers.meta.json
```

Nothing else is deleted: not a report or an Insights page you wrote into a
folder, not a file of another tool or of another package, not a metadata file
that cannot be read, and never a folder that still holds a file. Files that an
earlier version of Tabalyst wrote at the top of the destination stay where they
are; there is no automatic migration.

A run that fails publishes nothing it could not finish, restores the files it
was replacing, and removes the folders it created if they are empty.

## What the command prints

The command lists the main files, then each folder of supplementary files with
the number of files it wrote there, then the timing line:

```text
Created: output/computers-fr.dirty_realistic.csv
Other files: output/computers-fr.dirty_realistic/ (3 files)
30,000 rows in 8.2s (3,659 rows/s), 6,214 cells changed
```

The Python API returns the same paths: `GenerateResult.paths` lists every file
written, `main_paths` the main files, `folders` each folder with its files, and
`removed` the metadata files `--force` deleted (see the
[Python API reference](../reference/python-api/generate.md)).

## Changes from earlier versions

Before 0.8.4, every file was written at the top of the destination, Computer
always wrote `computers.meta.json`, and `-o` wrote only the CSV and, for
Computer, its change log. Scripts that read a change log, a summary, a clean
original, a branch file or a ground truth file at the top of the destination
must now read it from the folder of its main file. The names of the files did
not change, and the CSV files hold the same bytes for the same options.
