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
| Population | `columns`, through the `insurance` provider | `insurance` | Windows computed from `as_of` in `generate_insurance.py` and `generate_population.py` |
| Catalog | `catalog_steps` | `computer` | `release_date` derived from the catalog `model_year` |

## 1. Vocabulary

**Period.** A closed interval of calendar dates, `[start_date, end_date]`, both
bounds included. It says when the business happened.

**Main date.** The one column per dataset that the period constrains. It is the
business event that makes the row belong to the period: the order is placed,
the contact is created, the contract starts. Each package declares it.

**Dependent date.** Any other date of the row. It follows business logic from
the main date and may fall outside the period. A delivery in January for an
order placed on 30 December is correct, not a defect, when the data is observed
in January.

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
request file: `year`, `start_date` and `end_date` are known keys of a Computer
request, so that they are refused by name rather than as unknown fields.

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
that a later `--date-field` option has something to attach to. `ecommerce`, `crm`
and `insurance` declare it with their `period` block (5); `computer` refuses a
period (6.2).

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
    end: '2026-09-30'
```

`native` is the declared window of the anchor column: its `start` and `end`
must be the `min` and `max` the anchor declares in its schema, so a package
cannot say one thing in its manifest and generate another. The anchor
therefore has to declare both bounds.

In a column schema, `period_role` takes one of three values:

- **`anchor`** for the main date. Its `min` and `max` are replaced by the
  requested period. The bounds of a `by_case` or a `by_condition` on that
  column are translated by the shift of the reference date (5.2) and then held
  inside `[start_date, end_date]`.
- **`follow`** for a date whose window is meaningful relative to the anchor.
  Its bounds, nested ones included, are translated by the shift of the
  reference date, keeping their relative distance. They are not held inside the
  period: a dependent date is free to leave it.
- **`fixed`** for a date with no relative meaning, such as a birth date.
  Untouched.

An absent `period_role` means `fixed`. A role is declared on a `date` or
`datetime` column only, with one exception: the main date of an engine that
writes its own dates, `date_debut` of the `insurance` provider, takes
`period_role: anchor` and no other role (6.1). A package that declares one must declare its
`period` block: a role that no block anchors would move nothing, which rule 8
forbids. For the same reason, a period asked of a package that declares no
anchor fails with `GENERATION_PERIOD` rather than generating its native
window.

`relative_date` needs no role. It is a fixed integer offset from another
column, so it follows its source on its own. `growth`, `by_month`, `weekdays`
and `weekend` also need no role: `growth` is already relative to the length of
the window, and the other three are indexed by month or weekday, not by year.

### 5.1 Why absolute dates in schemas are a problem

The shipped schemas carry absolute bounds, and one of them hid a relative
intent until 0.8.7. In `ecommerce/schemas/orders.yaml`, `order_date` had a `by_case` on
`order_status = Shipped` fixed to `2026-09-25` through `2026-09-29`. That is
"the last five days before `as_of_date`" written as literal dates: an order
still in transit has to be recent. Translating those bounds blindly would keep
the dates and lose the intent.

Note where those two days are: `2026-09-25` is *after* the `max` of
`order_date`, `2026-09-24`, and `2026-09-29` is the day before
`as_of_date`, `2026-09-30`. The case is not written relative to the window of
the anchor at all. It is written relative to the day the data is observed,
which is what 5.2 translates.

That case is gone since 0.8.7, because it put the rule the wrong way round:
the status was drawn first, 5% of the orders were in transit whatever the
length of the window, and all of them were dated in four days. September 2026
held almost three times the orders of August. The date is now drawn first,
from the window alone, and the status follows it: `order_status` has a
`by_condition` on `order_date` between `@as_of-4d` and `@as_of`, where an
order is `Shipped` or `Cancelled`. The window of the anchor runs to the
reference date, `2026-09-30`. The share of `Shipped` orders therefore depends
on the length of the window, and no order can be delivered after the day the
data is observed, unless an explicit `--as-of-date` falls before the end of the
period. The engine still accepts dated cases on an anchor, and 5.2 and 5.3
still say what a period does to them.

### 5.2 The shift is the shift of the reference date

A bound that moves is translated by `as_of_date` of the run minus the
`as_of_date` the package declares in its `defaults`. The reference date
follows the period by rule 5, so in the common case this is the shift of the
period itself; with an explicit `--as-of-date` it is the shift of the question
being asked.

The reason is that every dependent window of the shipped packages is written
relative to the observation, not to the edge of the anchor's window. In
`crm/schemas/contacts.yaml`, `last_activity_at` stops at `2026-09-30`, which is
`as_of_date`; `opportunity_close_date` runs a year past it, a forecast; its
`by_case` on `Closed Won` stops at `as_of_date` again. Measuring the shift from
`native.end` instead, `2026-06-30` for `crm`, would push all three 92 days
further, so a *last* activity would fall after the day the data is looked at.
That is a realism defect, not a translation.

A package with a `follow` column, or with an anchor whose `by_case` carries
bounds, must therefore declare `defaults.as_of_date`: without it the shift has
no origin. The error is `PACKAGE_PERIOD`.

The shift is applied only when a period is asked for. `--as-of-date` alone
keeps the behavior it has today, which rule 1 does not require but which is
cheaper than a change nobody asked for.

### 5.3 A period shorter than a case needs

Holding the nested bounds of the anchor inside the period is what keeps the
guarantee when the period is shorter than the window a case asks for. Over a
period of one day, a case asking for the five last days before the reference
date collapses onto that day: its rows are dated the only day there is, instead
of falling five days before the period. Refusing the run would be the other
option, and it is worse, since rule 4 declares a one-day period valid.

## 6. Population and catalog engines

### 6.1 Insurance: cohort semantics

The period applies to `date_debut`: only contracts underwritten inside the
period are generated. This is the same definition as the other packages, and
it was chosen over the alternative on purpose.

Insurance writes its rows through two engines that share one window
(`UnderwritingWindow` in `generate_insurance.py`): the `insurance` provider of
the declarative engine, for the default, `extended` and `complete` output
profiles, and the population model of `generate_population.py`, for the
`flattened` profiles and `--relational`. Both honor the period the same way.

**Declaration.** The dates of Insurance come from its engine, not from bounds
in a schema, so its anchor carries no `min` and `max`. `date_debut` declares
`period_role: anchor` in `schemas/customers.yaml`, and the `period` block of
`dataset.yaml` repeats the window the engine starts its contracts in without a
period: the ten years before the reference date, `2016-09-18` to `2026-09-15`
for the `as_of_date` of its `defaults`. The validator checks that window
against the engine (`native_window`) the way it checks a declarative anchor
against its `min` and `max`, so the package must declare
`defaults.as_of_date`. Several datasets reading one annotated schema are one
anchor, the three branches of Insurance included.

**The window.** Under a period, every contract starts in
`[start_date, min(end_date, as_of_date)]`, travel contracts included. The
reference date stays in the window: rule 5 makes it the end of the period by
default, and a one-day period has no other day. An explicit `--as-of-date`
inside the period truncates the cohort on that day, since a contract
underwritten after the day the data is observed cannot be in it. A terminal
contract that starts on the reference date ends that same day, the only past
day it has. Two periods no customer could sign in fail with
`GENERATION_PERIOD` (rule 8): a reference date before `start_date`, and a
period that ends before `1958-01-01`, the first day a customer born on the
1 January 1940 floor of the engine is an adult. Without a period the windows
stay where they were, and the same rows are drawn: rule 1 holds byte for byte
on the four output paths.

**Customers.** A customer is born early enough to be an adult on the last day a
contract can start, so every customer signs as an adult. The 1940 floor of
the births does not move.

Consequences, accepted and documented rather than worked around:

- No contract predates the period, so observable seniority is bounded by the
  length of the period.
- Renewals stay chained, but the chain starts inside the period, so a contract
  cannot have more renewals than the period allows.
- `date_fin`, claims, payments and birth dates leave the period freely.
- The hard-coded windows `as_of - 3650 days` and `TRIP_WINDOW_DAYS` become
  windows derived from the period when a period is given, and are kept as they
  are otherwise.

**The calendar of the regimes.** Insurance also carries dated regimes, written
as days of its native window: the Ontario migration to the core system
(`2023-06-01`, `source_system`), schema v2.0 and the launch of `VOY_MULTI`
(`2024-01-01`), the modern tariff schedule (`2025-01-01`) and schema v2.1
(`2025-07-01`). `rules.yaml` names them in `conventions.periods`, its rules
M26, M27, M29 and M30 apply from or until them, and the temporal partitions of
`generate_ml.py` cut at schema v2.0 (validation) and the modern tariff (test).

Under a period they move together, through one function (`RegimeCalendar` in
`generate_insurance.py`): the native window of `date_debut` is projected onto
the window of the run, `[start_date, min(end_date, as_of_date)]`, and each
regime keeps its place in the history of the contracts. A regime that starts on
day `d` starts on `first + round((d - native_first) * run_span / native_span)`;
one that ends on day `d` (inclusive) ends on the eve of the day `d + 1` starts
on, so two regimes never overlap and never leave a gap, even where the
rounding lands two native days on the same one. Without a period the calendar
is the identity: nothing moves, and rule 1 holds byte for byte.

The projection replaced the first decision, a translation by the shift of the
reference date of 5.2, once lot 4b measured it: the regimes sit 442 to 1,203
days before the reference date, so a translated one-year period holds only
schema v2.1, the core system and the modern tariff. The `schema_drift` profile
then fails on every period shorter than about three years (its scenarios look
for v1.0 and v2.0 rows that do not exist), and the temporal partitions put
every row in `test` without an error. Projected, every regime is present on any
period, each lasting proportionally less on a short one; only a period of a
few days, where several regimes land on the same day, can still leave one
empty, and a scenario that needs it then fails with its count, not in silence.

The generator, `rules.yaml` and the partitions read the same calendar, so the
clean file still satisfies every rule: a run writes its `rules.json` with the
periods and the `valid_from` and `valid_until` it was generated with, and a
reader checks the files against those days. Rule M05, the age of a customer, is
not a regime: it is written `@as_of-6574d` (8.1) and follows the reference
date. The inflation of the premiums (+2.5 % a year from `2018-01-01`, D11) is
economic time, not a regime of the company, and does not move.

The other reading, a portfolio of every contract active during the period
whatever its start date, is a different feature. It is not this one, and it is
left for later.

### 6.2 Computer: not supported

Computer keeps `--as-of-date` alone and refuses the period options with an
explicit error:

```text
GENERATION_PERIOD: the computer package does not support a generation period:
its release_date comes from the catalog model_year, so a period could only
filter which models exist rather than move their dates. Use --as-of-date to set
the date the data is observed.
```

The message names the reason. `release_date` is derived from the catalog
`model_year`, so a period could not invent a release date; it could only
restrict which models exist. That is catalog filtering, a different feature
with a different contract.

The refusal applies to all three input surfaces, and to the declarations a
Computer package could otherwise carry without anything reading them. Each one
fails with the same sentence, plus where the period came from:

| Source | Code | When |
| --- | --- | --- |
| `--year`, `--start-date`, `--end-date`, or the same arguments of `build_generate_plan` | `GENERATION_PERIOD` | planning, `--validate-only` included |
| `year`, `start_date` or `end_date` in a `--request` file, even a single bound | `GENERATION_PERIOD` | once the request file is read |
| `year`, `start_date` or `end_date` in the package `defaults` | `PACKAGE_PERIOD` | loading the package, so `validate_generate_package` too |
| a `period` block in the manifest | `PACKAGE_PERIOD` | loading the package |
| `period_role` on a column of a Computer output schema | `PACKAGE_PERIOD` | loading the package |
| a relative date based on `period.start` or `period.end` in an anomaly profile | `PACKAGE_PERIOD` | validating the profile |

The last three would be inert rather than wrong: nothing in Computer reads a
period block or a period role, and a period bound has nothing to resolve
against. Refusing them keeps rule 8 true for declarations as well as options.
A relative date based on `as_of` or on a Computer column remains valid (8.1),
and is held to the checks of the declarative path when the profile is
validated, instead of failing once rows are written.

The option is therefore not uniform across the four packages in this
iteration. That is a deliberate limit, and the public documentation says so, so
that the error does not read as a bug. `ComputerPlan` has no `period` field:
a Computer plan never carries one.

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

Absolute dates in anomaly operations therefore become offsets, from a date of
the row or from a date of the run.

### 8.1 A date written as an offset

An operation writes a relative date where it would write a literal one, marked
by `@`:

```text
@<base>            @<base>+<n>d            @<base>-<n>d
```

The marker cannot begin a literal date, a `format` name or a category, so the
two forms never collide. The price of the marker is that a replacement value
can no longer begin with a literal `@`, a social handle for instance: such a
value is read as a malformed relative date and refused. No shipped package has
one, and the alternative, an operation key of its own, would need a second form
for a condition as well. `<n>` is a whole number of days. `<base>` is either a
column of the row, which may be the main date or any other date it carries, or
one of three dates of the run:

| Base | Value |
| --- | --- |
| `period.start` | `start_date` of the requested period |
| `period.end` | `end_date` of the requested period |
| `as_of` | `as_of_date` of the run, the reference date of rule 5 |
| `regime.<name>` | start of the named period of the rules conventions, where the run places it (6.1) |

A `regime.<name>` base needs a package whose rules conventions declare that
period with a `start`; any other name is refused when the package is validated
(`PACKAGE_PERIOD`), and Computer, which has no rules catalogue, refuses the
base altogether.

Without a period option, `period.start` and `period.end` take the `native`
window the package declares (5), so an offset keeps in the shipped files the
meaning it has under a period. A package that declares no `period` block has
neither bound, and an expression that needs one fails the run rather than
resolving to an invented window.

`as_of` is always the reference date of the run, period or no period. This is
deliberately unlike the window shift of 5.2, which is applied only when a
period is asked for: an anomaly measured from the day the data is observed has
to follow that day, since `--as-of-date 2030-01-01` alone would otherwise leave
`closed_in_future` with a closing date in the past, which is the silent defect
this section exists for. Rule 1 is untouched, since it pins the output of a
command with no period option and no reference date of its own.

The resolved value is a calendar day in ISO form. A base read from the row is
read in ISO too, which is what the declarative packages write. `insurance`
writes each branch in its own convention, so its operations use a column as a
base only on the rows of the `principal` branch, which is written in ISO, and
every such operation says so in its `when`.

A row that cannot answer, because the base cell is empty or no longer reads as
a date, is not eligible for the operation: it is neither selected nor counted
as applied, so the journal keeps describing the file. A malformed expression,
or a base that names neither a column of the target dataset nor a date of the
run, is a package error: `PACKAGE_PERIOD`, except for an unknown column, which
keeps the message every other operation gets.

A rule constant of `rules.yaml` takes one relative form, `@as_of`,
`@as_of+<n>d` or `@as_of-<n>d`, for a rule measured from the day the data is
observed. Only a comparison read `as: date` reads its constant that way, and
there any other base is refused when the catalogue is read; in a text or
decimal comparison a constant such as `@none` stays the literal it is. A run
writes the day it names in its `rules.json`, so a reader of that file meets
only ISO dates.

### 8.2 The condition is covered too, not only the value

A date in the `when` of an operation is the other half of the problem, and the
one the first audit missed. `insurance` carries five conditions
`when: {date_creation: ">=2024-01-01"}`: over a period before 2024 they retain
no row at all, so the operation applies nowhere, with no error and no count.
A relative date is therefore read in a condition as well, behind a comparison
prefix when there is one:

```yaml
when: {date_creation: '>=@as_of-90d'}
```

A condition whose relative date the row cannot answer is false, so the
operation skips the row instead of comparing a cell against an expression.

A relative date names a day, so the cell it is compared with is read as one: a
package that supplies a canonical reader (Insurance, for its scenario profiles)
reads the cell in the convention of its row's branch before comparing, and a
cell that does not read as a date in that convention makes the condition false.
A literal compared value keeps the comparison as text, which leaves the
profiles that use none byte for byte unchanged.

### 8.3 The dates converted

| Package | Class | Value |
| --- | --- | --- |
| `ecommerce` | `delivery_before_order` | `@order_date-365d` |
| `ecommerce` | `delivered_when_cancelled` | `@order_date+5d` |
| `crm` | `closed_in_future` | `@as_of+166d` |
| `crm` | `activity_before_creation` | `@created_at-214d` |
| `insurance` | `end_before_start` | `@date_debut-365d` |
| `insurance` | `customer_under_18` | `@as_of-4152d` |
| `insurance` | `SD_OBS_ANACH` (M28) | `@date_creation-1461d` |
| `insurance` | `MM_MAR_PERIOD`, `ML13_DRIFT`, `ML14_UNSEEN` (five conditions) | `>=@regime.schema_v2` |
| `insurance` | M05, a rule constant | `@as_of-6574d` |

Each offset carries the rule it breaks. A delivery a year before its order is
before it on any period. `+5d` is the clean delay of the package, `+1` to ship
and `+4` to deliver, so a cancelled order with a delivery date is a defect by
its rule and not by a date that sits outside the period for everyone to see.
`@as_of+166d` reproduces `2027-03-15` exactly under the native reference date,
and a closing date is only in the future with respect to that date.
`@created_at-214d` compares to the creation, which is what the class is about.

The three operations of `insurance` act on rows of the `principal` branch,
written in ISO. A contract that ends a year before it starts breaks M01 on any
period. `@as_of-4152d` reproduces `2015-05-05` exactly under the native
reference date, and a customer is a minor with respect to that date.
`SD_OBS_ANACH` writes an observation four years before the creation of the
contract, which is what M28 forbids. Its condition on `version_source` needs no
change: the version follows the calendar of 6.1. The five conditions
`when: {date_creation: ">=2024-01-01"}` were that calendar too, the start of
schema v2.0, and are now `>=@regime.schema_v2`, which follows the regime
wherever the run places it. They used to compare a cell written in the
convention of its branch with an ISO text, which only held for `principal`:
a Quebec `31-12-2019` was after `2024-01-01` as text, and an Ontario contract
of 2025 never was. Read as dates (8.2), they now take every branch, and only
rows from schema v2.0 on, so `missing_mechanisms`, `ml_leakage_test` and
`ml_multitask` change without a period, which is that fix and nothing else.
M05 was the literal `2008-09-16`, eighteen years before the native reference
date; `@as_of-6574d` names that day under it, and follows `--as-of-date`, which
the literal did not (under a later reference date, an adult customer born after
`2008-09-16` would have broken it; no shipped profile names M05 yet). The
`2027-06-15` of `computer` is `@as_of+258d`: that
package refuses a period (6.2), but it keeps `--as-of-date`, and a literal
release date would stop being after the reference date once `--as-of-date`
passes it. 258 days reproduce `2027-06-15` exactly under the packaged
reference date, `2026-09-30`.

The expectations of `tests/test_generate_anomalies_regression.py` are updated
accordingly: `crm-rule_breaks` writes one date per row for
`activity_before_creation` instead of a literal, and `insurance-rule_breaks`
one per row for `end_before_start`; the counts do not move, and
`customer_under_18` writes the literal it replaced.

## 9. Out of scope

- `--date-field`, choosing which business event belongs to the period
  (a claim in 2025 on a contract from 2023). The main date of each package is
  declared here so the option has an attachment point, but nothing implements
  it.
- Computer catalog filtering by period, see 6.2.
- An Insurance portfolio active at a given date, see 6.1.
- Temporal simulation: configurable seasonality, distribution drift, breaks
  and historical snapshots.
