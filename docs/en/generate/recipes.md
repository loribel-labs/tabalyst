---
title: Generate recipes
description: Copy-and-paste tabalyst generate commands for common tasks (first files, size, period, errors, languages, columns, packages), each with its options explained.
---

Each recipe is one command you can copy and run as it is, followed by what
every part of it does. Run it in any folder: the files are written there.
Install Tabalyst 0.8.4 or later to use every recipe on this page; most of them
already work with 0.7.3. For the complete list of options,
see [CLI: tabalyst generate](../reference/cli/generate.md).

Two options choose where the files go, and the recipes use both:

- `-o FILE.csv` writes one main CSV with the name you give it.
- `-d DIR` writes into a folder and lets Tabalyst name the files.

Several recipes use the same names. Tabalyst never replaces a file by itself: to
run them one after the other in the same folder, change the name or add
[`--force`](#rerun-and-control-the-extra-files).

## Create your first file

One CSV of 20,000 sales contacts:

```console
tabalyst generate --example crm -o contacts.csv
```

- `--example crm` uses the packaged CRM example. The others are `ecommerce`,
  `insurance` and `computer`.
- `-o contacts.csv` writes the CSV under that name.

One CSV of e-commerce orders:

```console
tabalyst generate --example ecommerce -o orders.csv
```

Computer offers, in English and in French, in a folder:

```console
tabalyst generate --example computer -d computers
```

- `-d computers` writes `computers-en.csv` and `computers-fr.csv` in the
  `computers` folder. Computer writes both languages with `-d` by default.

Insurance customers, in a folder:

```console
tabalyst generate --example insurance -d insurance
```

- Insurance needs `-d`: it writes a combined CSV and puts the three branch
  files in a folder beside it.

## Choose the size and repeat a result

A smaller file:

```console
tabalyst generate --example crm --rows 1000 -o contacts.csv
```

- `--rows 1000` replaces the number of rows of the example. For insurance, it
  is the total shared between the branches.

The same data every time:

```console
tabalyst generate --example crm --rows 1000 --seed 42 -o contacts.csv
```

- `--seed 42` replaces the random seed of the example. The same options and the
  same seed give the same CSV, so you can regenerate a file for a test.

Another seed gives other rows:

```console
tabalyst generate --example crm --rows 1000 --seed 43 -o contacts-b.csv
```

## Place the data in a period

Needs Tabalyst 0.8.4. All the dates of a calendar year:

```console
tabalyst generate --example ecommerce --year 2024 -o orders-2024.csv
```

- `--year 2024` puts the main date of every row between 1 January and 31
  December 2024.

An exact period, both days included:

```console
tabalyst generate --example crm --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

- `--start-date` is the first day and `--end-date` the last. Give both, and not
  `--year` as well.

A period and the day the data is observed:

```console
tabalyst generate --example ecommerce --year 2024 --as-of-date 2024-06-30 -o orders.csv
```

- `--as-of-date` is the reference date of the data, the "today" of statuses and
  ages. With a period, it is the end of the period unless you set it.

Computer refuses `--year`, `--start-date` and `--end-date`: its release dates
come from the catalog. Set the reference date instead:

```console
tabalyst generate --example computer --as-of-date 2025-06-30 -o pcs.csv
```

See [Choose the period of the data](index.md#choose-the-period-of-the-data)
for what a short period changes.

## Add errors to the data

A dirty copy for cleaning exercises:

```console
tabalyst generate --example crm --anomaly-profile dirty_realistic -o dirty.csv
```

- `--anomaly-profile dirty_realistic` injects errors such as typos, blanks and
  inconsistent formats into the CSV.
- The main file `dirty.csv` holds the errors. The folder `dirty/` beside it
  holds the clean original, the list of every changed cell and a summary:

```text
.
├── dirty.csv
└── dirty/
    ├── crm-contacts.csv
    ├── dirty.changes.csv
    └── dirty.summary.json
```

The same, in a folder:

```console
tabalyst generate --example ecommerce --anomaly-profile dirty_realistic -d out
```

- With `-d`, Tabalyst names the files after the example and the profile, for
  example `ecommerce-orders.dirty_realistic.csv`.

Break the business rules instead of the formats:

```console
tabalyst generate --example ecommerce --anomaly-profile rule_breaks -d out
```

- `rule_breaks` is available for every example. It produces values that are
  well formed but impossible, such as a shipping date before the order date.

See which profiles an example offers:

```console
tabalyst generate --example insurance --list-profiles
```

- `--list-profiles` writes nothing. Without `--example`, it lists the profiles
  of all the packaged examples. With an unknown profile name, the command lists
  the valid ones.

Several variants in one run:

```console
tabalyst generate --example computer --anomaly-profile dirty_realistic,dirty_stress -d out
```

- Separate the names with a comma and no space. Each profile gives its own
  altered CSV and its own folder. The rows are generated once, so every folder
  holds the same clean original. Several profiles need `-d`.

A profile built for a benchmark:

```console
tabalyst generate --example insurance --rows 10000 --anomaly-profile format_vs_business -d out
```

- Insurance scenario profiles also write their ground truth (`truth.csv`,
  `rules.json`, `metrics.json`, `manifest.json`) in the folder.
- Some profiles need a minimum number of rows: `rare_events` 100,000, the
  other scenario profiles 10,000. Below it, the command stops and names the
  profile, the minimum and the rows you asked for. See
  [Insurance ground truth files](insurance-ground-truth.md) and
  [Insurance rare events](insurance-rare-events.md).

## Choose the language, market and columns of Computer

Only French, in one file:

```console
tabalyst generate --example computer --locales fr -o pcs-fr.csv
```

- `--locales fr` generates French. With `-o`, Computer writes English unless
  you ask for French. Both languages together (`en,fr`) need `-d`.

The US market, in US dollars:

```console
tabalyst generate --example computer --market us -d computers
```

- `--market us` sets the market of the offers. The default is `ca`, in
  Canadian dollars.

More columns:

```console
tabalyst generate --example computer --output-profile extended -d computers
```

- `--output-profile` chooses the columns: `compact` (40, the default),
  `standard` (70) or `extended` (111). Each profile contains the one before.

Gaming offers only:

```console
tabalyst generate --example computer --generation-profile gaming -o pcs.csv
```

- `--generation-profile` biases which products the catalog selects. The values
  are `balanced` (the default), `consumer`, `business`, `gaming`, `creator`,
  `workstation`, `enterprise`, `mixed` and `portable_only`.

Values with their units, such as `32 GB`:

```console
tabalyst generate --example computer --unit-style localized -o pcs.csv
```

- `--unit-style localized` writes the measurements with their units. The
  default, `numeric`, writes plain numbers.

Units on two columns only:

```console
tabalyst generate --example computer --unit-columns memory_gb,display_size_in -o pcs.csv
```

- `--unit-columns` lists the measured columns to write with units, separated by
  commas. It implies `localized`, and the columns must be in the chosen output
  profile.

A large file, using several processes:

```console
tabalyst generate --example computer --rows 200000 --workers 4 -d computers
```

- `--workers 4` generates the rows in 4 processes. By default, 5,000 rows or
  more use one process per spare processor, at most 6. `--workers 1` uses one.
  The files are the same whatever the number, so a seed still gives the same
  data.

Everything in a request file:

```console
tabalyst generate --example computer --request request.json -d computers
```

- `--request` reads the options from a JSON object. An option on the command
  line wins over the file.

```json
{
  "rows": 5000,
  "seed": 7,
  "generation_profile": "gaming",
  "output_profile": "standard",
  "locales": ["fr"]
}
```

The members that the file accepts are `rows`, `seed`, `as_of_date`,
`generation_profile`, `output_profile`, `market`, `locales`, `unit_style`,
`unit_columns`, `anomaly_profile` and `metadata`. See
[Generate computer offers](computer.md).

## Choose the language and tables of Insurance

French headers and values:

```console
tabalyst generate --example insurance --locales fr -d insurance
```

- Insurance writes English by default. `--locales fr` writes French headers,
  values and demographics. `--english` is an older alias for `--locales en`.

English and French side by side:

```console
tabalyst generate --example insurance --locales en,fr -d insurance
```

- Each language is a set of its own: `insurance-combined-en.csv` and
  `insurance-combined-fr.csv`, each with its folder.

More columns:

```console
tabalyst generate --example insurance --output-profile extended -d insurance
```

- `--output-profile` is `default` (33 columns on the branches), `extended` (43)
  or `complete` (50). The `flattened`, `flattened-extended` and
  `flattened-complete` profiles flatten the combined file in the same way.

Four linked tables instead of one flat file:

```console
tabalyst generate --example insurance --relational -d insurance
```

- `--relational` writes `customers.csv`, `contracts.csv`, `claims.csv` and
  `payments.csv` (`clients`, `contrats`, `reclamations` and `paiements` in
  French). Their ground truth goes to the folder `insurance-relational/`.

Contracts sorted by date:

```console
tabalyst generate --example insurance --row-order chronological -d insurance
```

- `--row-order` is `default`, `branch`, `chronological`, `agency` or
  `shuffled`. Use `shuffled` to test a tool that must not rely on the order.

## Use your own package

Check a package without writing anything:

```console
tabalyst generate my-package/ --validate-only
```

- `--validate-only` checks the package and writes nothing. The command prints
  `Valid Generate package.` or the error. It also works with `--example`.

Generate from it:

```console
tabalyst generate my-package/ --rows 500 -d out
```

- The first argument is the package folder or its `dataset.yaml`. Use it in
  place of `--example`; one or the other, not both. The options of the other
  recipes work with it, except those marked Computer or Insurance.

## Rerun, and control the extra files

Replace files that already exist:

```console
tabalyst generate --example crm -o contacts.csv --force
```

- Without `--force`, an existing file stops the command before anything is
  written: `Generate output already exists. Use --force to replace it`.
- `-f` is the short form.

Write the generation metadata of a simple run:

```console
tabalyst generate --example crm -o contacts.csv --metadata
```

- `--metadata` records the package, the options, the seed and the versions in
  a file of the folder `contacts/`. A simple run writes only the CSV otherwise.

Never write the metadata:

```console
tabalyst generate --example crm --anomaly-profile dirty_realistic -d out --no-metadata
```

- `--no-metadata` removes only the metadata. The change log, the summary and
  the clean original stay. It cannot be combined with `--metadata`. See
  [Generation metadata](outputs.md#generation-metadata).

Quiet output for a script or a log:

```console
tabalyst generate --example computer --rows 100000 -o pcs.csv --no-progress
```

- `--no-progress` hides the progress line. It is hidden outside a terminal
  anyway. The closing line with the rows, the time and the changed cells is
  still printed.

## Where the files go

Every recipe follows the same layout: the main CSV at the top, and everything
else in a folder named after it. See
[Generate output files and folders](outputs.md) for the layout of each example.
