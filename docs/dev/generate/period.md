# Generate period contract

How `tabalyst generate` places the main business event of a dataset inside a
chosen period. This is the implementation contract: the engines follow it, and
`tests/test_generate_period.py` is its executable form.

Generate has three date engines, not one, so this contract is written once and
honored three times. Changing a rule here requires changing the tests in the
same lot.

| Engine | `row_source` | Examples | Where dates come from |
| --- | --- | --- | --- |
| Declarative | `columns` | `ecommerce`, `crm` | `min` and `max` in the column schemas, read by `generate_values.py` |
| Population | n/a | `insurance` | Windows computed from `as_of` in `generate_population.py` |
| Catalog | `catalog_steps` | `computer` | `release_date` derived from the catalog `model_year` |

## 1. Vocabulary

**Period.** A closed interval of calendar dates, `[start_date, end_date]`, both
bounds included. It says when the business happened.

**Main date.** The one column per dataset that the period constrains. It is the
business event that makes the row belong to the period: the order is placed,
the contact is created, the contract starts. Each package declares it.

**Dependent date.** Any other date of the row. It follows business logic from
the main date and may fall outside the period. A delivery in January for an
order placed on 30 December is correct, not a defect.

**Reference date** (`as_of_date`). When the dataset is observed. It decides
statuses, ages and derived values. It is not the period and it is not replaced
by one. A portfolio of 2025 contracts can be observed in 2027.

The period and the reference date answer different questions: *when did it
happen* against *when are we looking*. Both are needed, which is why
`--as-of-date` is kept unchanged.

## 2. Options

| CLI | JSON request and package `defaults` | Meaning |
| --- | --- | --- |
| `--year YYYY` | `year` | Shorthand for 1 January to 31 December of that year |
| `--start-date YYYY-MM-DD` | `start_date` | First day of the period, included |
| `--end-date YYYY-MM-DD` | `end_date` | Last day of the period, included |
| `--as-of-date YYYY-MM-DD` | `as_of_date` | Existing, unchanged reference date |

`--year` is resolved to a pair of bounds before any other validation, so every
later rule and every error message speaks about `start_date` and `end_date`
only.

### 2.1 Which input surfaces carry the period

Three surfaces carry it: the command line, the Python API
(`build_generate_plan`) and the `defaults` of a package.

A `--request` JSON file does not, and this is a limitation of the current code
rather than a choice. `--request` is a Computer-only option today: for every
other package `build_generate_plan` rejects it with
`Package request and profile options require a package path`, even when a
package path was given, because only `_computer_plan` reads the file. Since
Computer does not support a period (6.2), the request file and the period have
no package in common.

Carrying the period in a request file therefore means first extending
`--request` to the declarative path, which is a separate piece of work with
its own key allowlist and its own error cases. Until then, the period lives on
the other three surfaces, and the Computer refusal of 6.2 still covers the
request file, so a `year` key there cannot pass unnoticed.

The message of that rejection is also wrong as it stands: it blames a missing
package path for an option that is in fact Computer-only. Worth fixing, but
not as part of the period work.

## 3. Validation rules

These are numbered because the tests refer to them.

1. **No period, no change.** Without any period option the output is identical,
   byte for byte, to what the same command produced before this feature. This
   is a non-regression guarantee, not an intention.
2. **`year` excludes the explicit bounds.** `--year` with `--start-date` or
   `--end-date` is an error. There is no merge rule and no precedence.
3. **Both bounds or none.** In the explicit form, `start_date` without
   `end_date`, or the reverse, is an error.
4. **Bounds are inclusive**, and `end_date >= start_date`. A single day is a
   valid period.
5. **The reference date defaults to the end of the period.** With a period and
   no explicit `as_of_date`, `as_of_date` takes `end_date`. An explicit
   `--as-of-date` always wins, including a value before `start_date`, which is
   a legitimate question: what did the data look like mid-period.
6. **The row count is respected.** A period never silently reduces the number
   of rows. If the period makes the requested count impossible, that is an
   error, not a short file.
7. **Same seed, same output.** A period is part of the reproducibility
   contract: identical options and seed give an identical file.
8. **Incompatibility is explicit.** A period that no catalog entry or business
   rule can satisfy fails with a code and a reason, never with a silent
   fallback to the native period.

Option errors use the code `GENERATION_PERIOD`. Errors in a package's own
period declaration use `PACKAGE_PERIOD`, next to the existing
`PACKAGE_SCHEMA`.

## 4. Period guarantee

For clean rows, the main date of every row is inside `[start_date, end_date]`.

Dependent dates are free to leave the period. Anomaly profiles may break the
guarantee, but only deliberately and documented as such.

| Package | Main date | Dates free to leave the period |
| --- | --- | --- |
| `ecommerce` | `order_date` | `ship_date`, `delivery_date` |
| `crm` | `created_at` | `last_activity_at`, `opportunity_close_date` |
| `insurance` | `date_debut` | birth, `date_fin`, claim, payment |
| `computer` | `release_date` | not applicable, see 6.2 |

A package declares its main date even when it does not support a period, so
that a later `--date-field` option has something to attach to.

## 5. Declarative engine

A package declares its native period and the temporal role of each date
column. The engine never guesses: a column with no declared role does not
move, which keeps every existing package valid.

In `dataset.yaml`:

```yaml
period:
  dataset: ecommerce-orders
  anchor: order_date
  native:
    start: '2022-01-01'
    end: '2026-09-24'
```

In a column schema, `period_role` takes one of three values:

- **`anchor`** for the main date. Its `min` and `max` are replaced by the
  requested period. A `by_case` on that column is expressed as an offset from
  `end_date` rather than as absolute dates.
- **`follow`** for a date whose window is meaningful relative to the anchor.
  Its bounds are translated by the same shift as the anchor, keeping their
  relative distance.
- **`fixed`** for a date with no relative meaning, such as a birth date.
  Untouched.

An absent `period_role` means `fixed`.

`relative_date` needs no role. It is a fixed integer offset from another
column, so it follows its source on its own. `growth`, `by_month`, `weekdays`
and `weekend` also need no role: `growth` is already relative to the length of
the window, and the other three are indexed by month or weekday, not by year.

### 5.1 Why absolute dates in schemas are a problem

The shipped schemas carry absolute bounds, and one of them hides a relative
intent. In `ecommerce/schemas/orders.yaml`, `order_date` has a `by_case` on
`order_status = Shipped` fixed to `2026-09-25` through `2026-09-29`. That is
"the last five days before `as_of_date`" written as literal dates: an order
still in transit has to be recent. Translating those bounds blindly would keep
the dates and lose the intent, so the anchor rule restates them as an offset
from `end_date`.

## 6. Population and catalog engines

### 6.1 Insurance: cohort semantics

The period applies to `date_debut`: only contracts underwritten inside the
period are generated. This is the same definition as the other packages, and
it was chosen over the alternative on purpose.

Consequences, accepted and documented rather than worked around:

- No contract predates the period, so observable seniority is bounded by the
  length of the period.
- Renewals stay chained, but the chain starts inside the period, so a contract
  cannot have more renewals than the period allows.
- `date_fin`, claims, payments and birth dates leave the period freely.
- The hard-coded windows `as_of - 3650 days` and `TRIP_WINDOW_DAYS` become
  windows derived from the period when a period is given, and are kept as they
  are otherwise.

The other reading, a portfolio of every contract active during the period
whatever its start date, is a different feature. It is not this one, and it is
left for later.

### 6.2 Computer: not supported

Computer keeps `--as-of-date` alone and refuses the period options with an
explicit error:

```text
GENERATION_PERIOD: the computer package does not support a generation period
```

The message names the reason. `release_date` is derived from the catalog
`model_year`, so a period could not invent a release date; it could only
restrict which models exist. That is catalog filtering, a different feature
with a different contract.

The refusal applies to all three input surfaces: the command line, a
`--request` file and the package `defaults`. The option is therefore not
uniform across the four packages in this iteration. That is a deliberate
limit, and the public documentation says so, so that the error does not read
as a bug.

## 7. Temporal realism preserved

| Behavior | Treatment |
| --- | --- |
| `growth` | Kept as is: already relative to the window length |
| `by_month` seasonality | Kept: indexed by month, not by year |
| `weekdays`, `weekend` | Kept |
| `relative_date` delays | Kept, offsets unchanged |
| Statuses | Computed against `as_of_date` |
| Ages | Computed at the date the business cares about |
| Anomalies with absolute dates | Made relative, see 8 |

## 8. Anomalies

An anomaly that stops being an anomaly is a silent defect. Two operations of
the `rule_breaks` profile of `ecommerce` replace `delivery_date` with a
literal date: `2021-01-15` for the class `delivery_before_order`, and
`2026-06-15` for `delivered_when_cancelled`. They only violate their rule
because the native period is 2022 to 2026. Generated over 2019,
`2021-01-15` would fall after the order and the violation would disappear
without any error.

Absolute dates in anomaly operations therefore become offsets, from the main
date of the row or from the bounds of the period. The expectations of
`tests/test_generate_anomalies_regression.py` are updated accordingly.

## 9. Out of scope

- `--date-field`, choosing which business event belongs to the period
  (a claim in 2025 on a contract from 2023). The main date of each package is
  declared here so the option has an attachment point, but nothing implements
  it.
- Computer catalog filtering by period, see 6.2.
- An Insurance portfolio active at a given date, see 6.1.
- Temporal simulation: configurable seasonality, distribution drift, breaks
  and historical snapshots.
