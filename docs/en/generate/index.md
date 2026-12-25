---
title: Tabalyst Generate
description: How to create synthetic CSV datasets from the packaged CRM, e-commerce, insurance and computer examples or from a Generate package.
---

Tabalyst Generate creates synthetic CSV datasets for tests, demonstrations and
teaching. Install Tabalyst 0.7.0 or later to use the packages described here.
Writing one Computer CSV with `-o`, one language with `--locales en` or `fr`,
several anomaly profiles, `--workers`, the progress line and the timing report
need Tabalyst 0.7.3 or later.

```console
tabalyst generate --example crm -o crm-contacts.csv
tabalyst generate --example insurance --rows 3000 -d insurance-output/
tabalyst generate --example computer --rows 10000 -d computer-output/
```

For commands to copy for each task, with their options explained, see
[Generate recipes](recipes.md).

Each packaged example has its own page with its columns, its rules and its
defects:

| Example | What it creates | Page |
| --- | --- | --- |
| `crm` | One CSV of 20,000 sales contacts with companies, lifecycle stages and opportunities. | [Generate CRM contacts](crm.md) |
| `ecommerce` | One CSV of 20,000 US and Canada e-commerce orders with shipping dates, categories and amounts. | [Generate e-commerce orders](ecommerce.md) |
| `insurance` | Three branch CSVs and one combined CSV of insurance customers, with contracts and claims, in English by default (`--locales fr` for French). | [Generate insurance customers](insurance.md) |
| `computer` | Offers of computers in English and in French, with parts, prices and stock, from 40 to 111 columns. | [Generate computer offers](computer.md) |

These are synthetic records; the current public insurance report uses a
separate dataset and remains unchanged. Any example can also be the model of
your own package (see below).

## Use a package

An example is a Generate package: a directory with a `dataset.yaml` and a
`catalog.yaml`, plus the schemas and CSV tables they reference. Pass a package
directory, or its `dataset.yaml`, instead of `--example`:

```console
tabalyst generate my-package/ -d out/ --rows 500
tabalyst generate my-package/ --validate-only
```

`--validate-only` checks the package without writing anything. The package
format is experimental during beta. The older `definition_version: 1` YAML
files, which Tabalyst 0.6.2 accepted, are no longer read: the command stops
with the error `PACKAGE_FORMAT` and there is no automatic conversion. Install
Tabalyst 0.6.2 to keep using such a file.

## Choose the period of the data

Tabalyst 0.8.4 or later can place the data in a period of your choice instead
of the window the example was written for. `--year` is the short form, and
`--start-date` with `--end-date` gives the exact days:

```console
tabalyst generate --example ecommerce --year 2024 -o 2024.csv
tabalyst generate --example crm --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

The period is a closed interval: both days are included, and a single day is a
valid period. It says when the business happened. It works with `ecommerce`,
`crm` and `insurance`, and with the packages you write yourself (see below).
`computer` refuses it.

The period constrains the **main date** of each row, the event that makes the
row belong to the period. Every other date follows from it and may leave the
period, as a delivery in January for an order placed on 30 December does when
the data is observed later, with `--as-of-date`.

| Example | Main date, always inside the period | Dates free to leave it |
| --- | --- | --- |
| `ecommerce` | `order_date` | `ship_date`, `delivery_date` |
| `crm` | `created_at` | `last_activity_at`, `opportunity_close_date` |
| `insurance` | contract start (`start_date`, `date_debut` in French) | birth date, end date, claim and payment dates |

The rules are the same everywhere:

- `--year` cannot be combined with `--start-date` or `--end-date`.
- `--start-date` and `--end-date` come together: one without the other is an
  error, and the end cannot be before the start.
- The row count is kept. A period never silently gives a shorter file.
- The same seed and the same period give the same file.
- Without a period option, the data is what it was before. The one exception
  is a fix to the Insurance profiles `missing_mechanisms`, `ml_leakage_test`
  and `ml_multitask`, which no longer touch Quebec rows from before 2024.
- Anomaly profiles keep breaking their rule on any period: the dates they write
  are measured from the row or from the period, not fixed in the past.

A problem with the period stops the command with the code
`GENERATION_PERIOD` (or `PACKAGE_PERIOD` when a package declares a wrong
period):

```text
Error: GENERATION_PERIOD: year cannot be combined with start_date or end_date.
Error: GENERATION_PERIOD: a period needs both start_date and end_date; end_date is missing.
```

### The reference date follows the period

`--as-of-date` is the day the data is observed. It decides the statuses (an
order still in transit, a contact's last activity) and is not the same
question as the period: contracts signed in 2025 can be observed in 2027.
With a period and no `--as-of-date`, the reference date is the last day of the
period, so a 2024 file is observed on 31 December 2024. An explicit
`--as-of-date` always wins, even before the start of the period:

```console
tabalyst generate --example ecommerce --year 2024 --as-of-date 2024-06-30 -o orders.csv
```

### What a short period changes

The shape of the data survives a short period: the monthly seasonality of
`ecommerce` amounts, its yearly growth, and the weekdays on which `crm` records
activity. Details that are tied to the observation day keep their distance from
it: the orders in transit are those of the last five days, the reference date
included. A shorter period holds no delivered order, since a delivery takes
five days: over one day, every order is in transit or cancelled.

### Insurance: a cohort, not a portfolio

For `insurance` the period selects the contracts **signed** in it. Nothing is
generated that started before the start date, so:

- the seniority of a customer is at most the length of the period: a one-year
  period holds no contract older than a year;
- renewals stay chained but start inside the period, so a contract cannot have
  more renewals than the period allows;
- the contract start is never after the reference date: with `--as-of-date`
  inside the period, the cohort stops that day.

The dated regimes of the insurer (the migration of the Ontario branch, schema
v2.0, the launch of a travel product, the modern tariff, schema v2.1) are
spread over the period in the same proportions as over the native ten years,
so the files that depend on them, such as the `schema_drift` profile, still
find every regime on a one-year period. They last proportionally less. A
period of a few days can leave one regime empty, and a scenario that needs it
then fails with its count instead of passing silently. A period that ends
before 1958, or a reference date before the start date, is refused.

The other reading, every contract active during the period whatever its start,
is a different feature and is not available.

### Computer does not take a period

`computer` refuses `--year`, `--start-date` and `--end-date` on purpose:

```text
Error: GENERATION_PERIOD: the computer package does not support a generation period: its release_date comes from the catalog model_year, so a period could only filter which models exist rather than move their dates. Use --as-of-date to set the date the data is observed.
```

The release date of an offer comes from the model year of a real catalog entry,
so a period could not move a date, only remove the models that fall outside
it. That is a filter on the catalog, a different feature, and it is not
implemented. The limit is the catalog, not an oversight. `--as-of-date` still
works for Computer.

### Periods in your own package

A package can declare a period in its `defaults`, next to `seed` and
`as_of_date`. The command line wins over the package:

```yaml
defaults:
  rows: 20000
  start_date: '2024-01-01'
  end_date: '2024-12-31'
```

To let a period move a package's dates, the package names one main date and
the role of each other date. The period applies to a column that carries
`period_role: anchor`; a date that must keep its distance from the observation
carries `period_role: follow`; any other date is left alone. The package also
declares the window the anchor covers without a period:

```yaml
period:
  dataset: ecommerce-orders
  anchor: order_date
  native:
    start: '2022-01-01'
    end: '2026-09-30'
```

`native` must match the `min` and `max` of the anchor column in its schema.
Asking a period of a package with no anchor fails with `GENERATION_PERIOD`
rather than writing the native window. `--validate-only` still validates such
a package. A period declared in a `--request` file is not supported: that file
is read by Computer only, which refuses the period.

An anomaly operation that writes a date can name it relative to the row or to
the period, so that the defect stays a defect on any period. A date written
`@order_date-365d` is 365 days before `order_date` of the same row;
`@as_of+166d` is 166 days after the reference date; `@period.start` and
`@period.end` are the bounds of the period (the native window when no period
is asked, once the package declares one). The same forms work in a `when`
condition, after a comparison sign: `'>=@as_of-90d'`. A value of a `replace`
operation can therefore no longer begin with a literal `@`.

## Create an anomaly variant

An anomaly profile writes an altered CSV as the main file, with the untouched
clean CSV, a cell change log and a JSON summary in a folder named after it. The
insurance profile changes only the combined dataset:

```console
tabalyst generate --example insurance --rows 3000 --anomaly-profile dirty_realistic -d insurance-dirty/
```

Insurance offers `dirty_realistic` and `dirty_stress`, which gives each of 45
kinds of defect a fixed number of rows ([insurance page](insurance.md)). CRM
and e-commerce offer `dirty_realistic` ([CRM page](crm.md),
[e-commerce page](ecommerce.md)), and Computer offers four more profiles
([Computer page](computer.md)). Each example also offers `rule_breaks`, which leaves the formats alone and breaks the rules between
columns on purpose, each change named by a `class` in the change log.
An insurance profile whose operations declare scenarios also writes the
ground truth of the run: see
[Insurance ground truth files](insurance-ground-truth.md).

To get several levels of errors at once, name several profiles with `-d`. The
rows are generated once and each profile makes its own variant, so the clean
file and every variant describe the same rows:

```console
tabalyst generate --example computer --rows 30000 -d out/ --locales en --anomaly-profile dirty_realistic,dirty_stress
```

This writes `computers-en.dirty_realistic.csv` and
`computers-en.dirty_stress.csv`, each with a folder of the same name that holds
the clean `computers-en.csv`, its `.changes.csv` log and its `.summary.json`.
With `-o`, only one profile is allowed. See
[Generate output files and folders](outputs.md).

An unknown profile name stops the command with the list of available names.

## Write an anomaly profile

A package declares its profiles under `anomaly_profiles`. Each operation names
a `kind`, usually a `column`, and how many rows it touches: exactly one of
`rate` (a share of the rows, from 0 to 1) or `count` (an absolute number of
rows). Giving both, or neither, is an error.

```yaml
anomaly_profiles:
  stress:
    targets: [customers]
    operations:
      - kind: format
        column: id
        value: double_hyphen
        count: 3
        class: id_hyphen
      - kind: replace
        column: country
        value: quebec
        count: 1
      - kind: duplicate_row
        count: 2
        class: copies
```

Use `count` when a defect must stay as rare in a large file as in a small one:
`count: 1` changes one row at 3,000 rows and at 100,000 rows, while `rate`
grows with the file. An operation with `count` picks its rows among those it
can change (the `when` condition holds and the cell accepts the change), and
two `count` operations never pick the same row, so each defective row belongs
to one class. A `count` larger than the number of rows, or than the rows left for the
operation, stops the command; a result file is never half written. An optional `class` (a lower-case
identifier) names the defect; it is copied to a `class` column of the
`*.changes.csv` file and to the summary. A profile with no `class` writes the
same files as before.

| `kind` | What it does |
| --- | --- |
| `set_missing` | Empties a cell. |
| `replace` | Sets the cell to the literal `value`. |
| `duplicate` | Copies a value from an earlier row of the same column. |
| `swap` | Exchanges the cell with the column named by `value`, when both are filled and differ. |
| `format` | Rewrites the cell as `value` says (below). |
| `duplicate_row` | Replaces the row with an exact copy of an earlier output row. It takes no `column` and no `value`, and runs after the other operations of the row: a row it replaces loses their changes, which the summary then counts as skipped. |

The `format` values are `upper`, `lower`, `strip`, `date_slash`,
`phone_spaces`, `insert_space` (a space inside a word), `double_space` (the
first space doubled), `drop_char` (one character removed), `double_hyphen`
(the first hyphen doubled), `suffix_x` (appends `_X`), `strip_accents`,
`negate` (a minus sign before a non-zero number), `leading_apostrophe`, `drop_digit`, `insert_double_space`,
`trailing_space`, `double_char` (one letter written twice), `swap_first_two`, `transpose` (two
adjacent letters exchanged), `replace_char` (one letter replaced by another of
the same case), `phone_double_space` (`+1-514-...` becomes `+1  514-...`),
`date_dmy` (`2024-03-31` to `31-03-2024`), `date_iso` (the reverse) and, for a
plain decimal number, `currency_suffix` (`1234.18 $`), `currency_prefix`
(`$1234.18`), `currency_fr` (`1 234,18 $`) and `currency_code` (`1234.18 CAD`).
An optional `when: {column: text}` limits an operation to rows whose cell
equals the text. With `rate`, a request that cannot apply, such as
`double_hyphen` on a cell without a hyphen, is not counted as a defect. The
summary reports the rows requested, applied and skipped for every operation.

Choose `-o` to name the main CSV yourself: with an anomaly profile, the CSV
holds the errors and the folder of the same name the other files. `-o` takes one
profile and a package with one dataset (Computer, CRM, e-commerce); insurance
needs `-d`. Use `-d` for several CSVs. Existing output files require `--force`.
Nothing is written beside the package or into the current directory by default.

## Output files and folders

From Tabalyst 0.8.4, the main CSV files sit at the top of the destination and
every other file (clean original, change log, summary, ground truth, branch
files, metadata) goes to a folder named after its main file. A simple run writes
one CSV and nothing else; `--metadata` adds the generation metadata and
`--no-metadata` leaves it out. See
[Generate output files and folders](outputs.md).

Use `--seed` and `--as-of-date YYYY-MM-DD` to override the package defaults.
Generation is reproducible with the same package, options and environment.
The [CLI reference](../reference/cli/generate.md) lists all options.
