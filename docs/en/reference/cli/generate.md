---
title: "CLI: tabalyst generate"
description: The inputs, outputs and options of the tabalyst generate command.
---

`tabalyst generate` validates a Generate package and writes synthetic CSV data.
The command exists since Tabalyst 0.6.2; packages, `--example computer` and the
options marked Computer need 0.7.0 or later. `-o` and `--locales en` or `fr` for
Computer, several names in `--anomaly-profile`, `--workers`, `--no-progress` and
the progress and timing output need 0.7.3 or later. The layout of the outputs
(main files at the top, the others in a folder beside each), `--metadata` and
`--no-metadata` need 0.8.4 or later. See
[Tabalyst Generate](../../generate/index.md) for a walkthrough and
[Generate output files and folders](../../generate/outputs.md) for the layout,
and [Generate recipes](../../generate/recipes.md) for commands to copy.

Generate from a package:

```console
tabalyst generate PACKAGE (-o FILE.csv | -d DIR) [options]
```

Generate from a packaged example:

```console
tabalyst generate --example NAME (-o FILE.csv | -d DIR) [options]
```

Validate without writing anything:

```console
tabalyst generate (PACKAGE | --example NAME) --validate-only
```

List the anomaly profiles:

```console
tabalyst generate [PACKAGE | --example NAME] --list-profiles
```

Provide exactly one source: a package directory or its `dataset.yaml`, or
`--example crm`, `--example ecommerce`, `--example insurance` or `--example computer`. Exactly one
destination is required, except with `--validate-only` and `--list-profiles`. A
`definition_version: 1` YAML file stops the command with `PACKAGE_FORMAT`.

| Option | Meaning |
| --- | --- |
| `--example NAME` | Use the packaged `crm`, `ecommerce`, `insurance` or `computer` example. |
| `-o`, `--output FILE` | Write the main CSV to `FILE`; the other files go to the folder `FILE` without `.csv`. One locale (Computer: English unless `--locales fr`), one anomaly profile, a package with one dataset (Computer, CRM, e-commerce). With `--anomaly-profile`, the CSV holds the errors and the folder holds the clean original, `FILE.changes.csv` and `FILE.summary.json`. |
| `-d`, `--output-dir DIR` | Write the main CSV files to a directory, and the other files of each to a folder named after it. |
| `--rows N` | Override the generated row count; for insurance, allocate the combined total across its branches. |
| `--seed INTEGER` | Override the root random seed. |
| `--year YYYY` | Place the main date of every row in that calendar year, 1 January to 31 December. Not for Computer, which refuses it. Needs 0.8.4 or later. |
| `--start-date YYYY-MM-DD` | First day of the period, included. Comes with `--end-date`. Not for Computer. |
| `--end-date YYYY-MM-DD` | Last day of the period, included, not before `--start-date`. Comes with `--start-date`. Not for Computer. |
| `--as-of-date YYYY-MM-DD` | Override the reference date. With a period, it defaults to the end of the period. |
| `--anomaly-profile NAME` | Produce the selected anomaly variant, cell change log and summary (with `-d`). Available across packages (Computer, CRM, Insurance). Give several names separated by commas (`--anomaly-profile a,b`) to get one variant of each (with `-d`). An unknown name lists the available ones. |
| `--list-profiles` | List available anomaly profiles for the package, or for all built-in examples when used without a package. |
| `--request FILE` | Computer: read `rows`, `seed`, `as_of_date`, `generation_profile`, `output_profile`, `market`, `locales`, `unit_style`, `unit_columns`, `anomaly_profile` and `metadata` (`true`, `false` or `null`) from a JSON object. Explicit options win. |
| `--generation-profile NAME` | Computer: bias the catalog selection. |
| `--output-profile NAME` | Choose the columns written. Computer: `compact`, `standard`, `extended`. Insurance: `default` (33 columns on branches, 34 combined), `extended` (43 columns on branches, 44 combined), `complete` (50 columns on branches, 51 combined), or flattened profiles (`flattened`, `flattened-extended`, `flattened-complete`). |
| `--relational` | Insurance: generate 4 relational tables (`customers.csv`, `contracts.csv`, `claims.csv`, `payments.csv` in English; `clients.csv`, `contrats.csv`, `reclamations.csv`, `paiements.csv` in French) alongside their full ground truth. |
| `--row-order NAME` | Insurance: choose contract ordering (`default`, `branch`, `chronological`, `agency`, `shuffled`). |
| `--english` | Insurance: backward-compatible alias for `--locales en`. |
| `--market ca\|us` | Computer: the offer market. |
| `--locales en\|fr\|en,fr` | Locales to generate. Insurance: defaults to `en` (`insurance-main.csv`), with `fr` (`insurance-main.csv` with French headers and values) or `en,fr` (`insurance-main-en.csv`, `insurance-main-fr.csv`). Computer: defaults to `en,fr` with `-d`, `en` with `-o`. |
| `--unit-style numeric\|localized` | Computer: plain numbers or values with units. |
| `--unit-columns A,B` | Computer: the measurement columns to write with units; implies `localized`. |
| `--validate-only` | Validate the package and write nothing. |
| `-f`, `--force` | Replace existing generated artifacts, and delete a metadata file of an earlier run of the same package that this run no longer writes. |
| `--metadata` | Write the generation metadata even when the dataset would otherwise be one CSV alone. |
| `--no-metadata` | Do not write the optional generation metadata. Cannot be combined with `--metadata`. Without either, the metadata is written only when the dataset has a folder of other files anyway. |
| `--no-progress` | Hide the progress line. It is also hidden outside a terminal. |
| `--workers N` | Computer: processes that generate the rows; 1 uses one process. By default, 5,000 rows or more use one per spare processor, at most 6. |

In a terminal, the command shows its progress on one line that is rewritten
as the work advances, with the time spent and an estimate of the time left:

```text
Generating rows 8,000/20,000 (40%) - 4.4s, about 6.6s left
Injecting errors (en) 20,000/20,000 (100%) - 0.6s
```

When it ends, it prints the files it created and a closing line with the
number of rows, the total time, the rate, the number of changed cells and where
the time went. This line is printed outside a terminal too, so a log keeps it:

```text
Created: pcs.csv
Other files: pcs/ (3 files)
20,000 rows in 9.2s (2,170 rows/s), 5,672 cells changed: generating rows 8.7s, injecting errors 0.5s
```

`Created` names each main file and `Other files` each folder of supplementary
files with the number of files written there. A `Removed` line names a stale
metadata file that `--force` deleted.

With several processes, the line gives their number, for example
`(5,495 rows/s, 3 processes)`. The files are the same whatever the number of
processes, so a seed still gives the same data.

`--year` cannot be combined with `--start-date` or `--end-date`. A period is
read from the command line, the Python API or the `defaults` of a package, and
the command line wins; a `--request` file does not carry it. A wrong period
stops the command with `GENERATION_PERIOD`, and a wrong period declared by a
package with `PACKAGE_PERIOD`. Computer refuses the three options because its
release dates come from the catalog; use `--as-of-date` instead. See
[Choose the period of the data](../../generate/index.md#choose-the-period-of-the-data).

Explicit options override package defaults. Paths are checked before generation;
the package and packaged resources cannot be overwritten. A selected
anomaly profile makes the altered CSV the main file and keeps the clean CSV in
its folder.

An insurance scenario profile (its operations declare `scenario_id`) also
writes `<dataset>.<profile>.truth.csv`, `.rules.json`, `.metrics.json` and
`.manifest.json` in the folder of the altered file, published with the other
files and protected the same way:
an existing one needs `--force`. See
[Insurance ground truth files](../../generate/insurance-ground-truth.md).
A profile can set a minimum number of rows: `rare_events` stops below
100,000 rows, while other V2 scenario profiles (`format_vs_business`,
`anomaly_diversity`, `clustered_errors`, `missing_mechanisms`, `schema_drift`,
`ml_fraud_imbalanced`, `ml_leakage_test`, `ml_multitask`, `technical_stress`) stop
below 10,000 rows, naming the profile, the floor and the rows requested.
Insurance generates English by default (`insurance-main.csv`, English headers,
Anglo-Saxon demographics, and relational tables `customers`, `contracts`, `claims`, `payments`).
Use `--locales fr` for French (`insurance-main.csv`, French headers and demographics, `clients`, etc.)
or `--locales en,fr` for both (`insurance-main-en.csv`, `insurance-main-fr.csv`, etc.). The `--english` option is retained as an alias for `--locales en`.
See [Insurance rare events](../../generate/insurance-rare-events.md) and
[Generate insurance customers](../../generate/insurance.md).
