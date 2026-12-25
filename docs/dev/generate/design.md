# Tabalyst Generate design

This is the historical implementation contract for Generate definition version
1, shipped in Tabalyst 0.6.2. The development checkout now uses the versioned
package contract in [`computer.md`](computer.md) for Computer, CRM and Insurance.
The v1 reader is removed there; this record remains for parity review.

## Historical v1 command and service boundary

```text
tabalyst generate DEFINITION.yaml (-o FILE.csv | -d DIR) [options]
tabalyst generate --example {crm|insurance} (-o FILE.csv | -d DIR) [options]
```

The two definition sources are exclusive; exactly one destination is required.
Options are `--rows N`, `--seed INTEGER`, `--as-of-date YYYY-MM-DD`,
`--anomaly-profile NAME`, and `--force`. Explicit options override `defaults`
without editing the YAML. `-o` is valid only for one clean CSV. Multiple CSVs
or any selected anomaly profile require `-d`; the Computer package is the
exception (see `computer.md`: `-o` writes one locale, with one anomaly profile). Nothing writes beside the YAML
or into the current directory by default. `--example` reads YAML packaged in
the installed wheel.

`build_generate_plan(...)` loads and validates the definition, resolves
overrides, determines every artifact, and checks all output paths before work.
`generate_datasets(plan)` stages, verifies, and publishes the artifacts. The
Typer adapter only presents these service operations and their errors. The
result reports published paths, row counts, and anomaly counts. A service
accepts a local path or packaged example name, never an unvalidated YAML
object.

## Definition version 1

The root mapping requires `definition_version: 1`, a safe `id`, and a nonempty
`datasets` list. Allowed root keys are `definition_version`, `id`, `defaults`,
`csv`, `schemas`, `entities`, `cohorts`, `datasets`, and `anomaly_profiles`.
Unknown or repeated keys, custom YAML tags, recursive aliases, multiple
documents, and oversized input are errors with a file and location where
available. All mappings and scalar types are checked strictly. Resource paths
cannot refer to arbitrary local files, and Python expressions are forbidden.
The loader bounds file bytes, collection sizes, column counts, and row counts.

Each dataset has a unique filename-safe `id` and exactly one mode: direct
`columns`, a reference to `schemas.<id>.columns`, or `combine`. A generated
dataset has a positive integer `rows`. Schemas contain ordered columns with
unique names. Each column specifies its physical `type`, a `generate.kind`
with validated parameters, optional dependencies, and natural missingness.
Column dependencies must form an acyclic graph. Execution may use topological
order; CSV order stays as declared. Supported kinds are introduced by lot:
elementary generators in lot 2, entity references and conditional/relative
values in lot 3. Cohorts and anomaly operations arrive in lot 4. A lot 1
definition may be validated and planned without being executable yet.

`combine.inputs` is a nonempty ordered list of generated dataset identifiers.
Unknown, repeated, or cyclic references fail. Inputs must have compatible
headers. Combining preserves the textual source values and may add a declared
provenance column. Anomaly profiles have unique safe identifiers and reference
declared datasets. Merely declaring a profile changes no generated value;
selection with `--anomaly-profile` starts a separate, logged mutation pass.
Normal source variants and cohorts belong to the clean data.

`--rows N` changes a single generated dataset to N rows. For one terminal
combine, it changes the combined total and apportions N to generated inputs
using their declared row counts as weights. Largest remainders win; tied
remainders use stable dataset-id order. If an input would receive zero, move
one row from the largest allocation above one, breaking ties by id. N smaller
than the number of inputs fails. The Insurance weights 200000, 25000, 50000
give 2182, 273, 545 at N=3000. With multiple independent outputs and no
single terminal combine, `--rows` is ambiguous and fails. Nonpositive rows,
invalid dates, and unknown profiles fail before any write.

## Artifacts and publication

Without a selected profile, every dataset has one clean `<dataset-id>.csv`.
For each target of a selected profile, add
`<dataset-id>.<profile-id>.csv`,
`<dataset-id>.<profile-id>.changes.csv`, and
`<dataset-id>.<profile-id>.summary.json`.
Names never include row counts. Insurance therefore plans four clean CSVs and,
when its combined dataset is targeted, three more artifacts.

### Layout (0.8.4)

`generate_layout.py` places every planned file; no generator decides a folder.
A generator plans `Draft`s (dataset, kind, file name, role, set) and
`OutputSet`s; `arrange()` turns them into paths. Roles: `main`, `original`,
`supplementary`, `changes`, `summary`, `truth`, `manifest`, `metadata`.

- A `main` file goes to the destination (`-d`) or is the `-o` path. Every other
  role goes to the set's folder: the main file's name without its final
  `.csv`, or a name the generator gives (`insurance-relational[-<locale>]`).
  A folder exists only with a file in it.
- Roles come from the definition, never from file names: a dataset targeted by a
  profile gives one set per profile, whose main file is the altered one and
  whose `original` is the clean file; the inputs of a `combine` are
  `supplementary` files of each set of the combine; any other dataset is its
  own set with its clean file as main. Relational tables are all main files of
  one set per locale.
- The clean file of a dataset and locale is generated once; every other set
  that needs it gets a byte copy (`clean` kind, copied by the writer).
- Metadata is tri-state (`None` automatic, `True`, `False`). Automatic means
  written when the set has any non-main file. The host is the set's manifest,
  else its summary (member `metadata`, without the members the host states
  under its own name), else a `<stem>.meta.json` (`computers.meta.json` for
  Computer, format `tabalyst.generate.computer.metadata`; others
  `tabalyst.generate.metadata`). Summary members that existed before 0.8.4
  (`definition_id`, `tabalyst_version`, `as_of_date`, `format`,
  `package_version`) are structural and stay with `--no-metadata`.
- Planning refuses a folder path held by a file. With `force`, the plan lists
  in `obsolete` the set's metadata file when this run does not write it and it
  is a JSON document of a metadata format with this `package_id`; publication
  deletes it only after every file is in place, then removes its folder if
  empty (`rmdir`, never recursive). Top-level files of the flat layout are
  never touched.
- A failed run removes the folders it created when they are empty, after its
  scratch files.
- Manifest revision 2: `files[].path` is relative to the manifest
  (`../<main>.csv`), and the optional `metadata` member hosts the metadata.

Planning detects collisions among all artifacts, existing outputs without
`--force`, collisions with the definition or resources, invalid destinations,
and a directory used as a file. `--force` only permits replacement after all
checks pass. Writers prepare every artifact in temporary files on the target
volume and verify them before the first final publication. A generation failure
leaves no new final file. Each publication uses atomic per-file replacement;
with `--force`, preserve old targets in backups first. If publication fails,
restore the previous state as far as possible and report final and backup
paths requiring inspection. Whole-batch atomicity under publication failure
is not promised.

CSV is UTF-8 with LF endings, stable column and row order, locale-independent
formats, and correct CSV escaping. With identical definition, resources, seed,
Tabalyst version, and Python minor version, CSV bytes must match on supported
systems. Summary paths and timestamps do not have this guarantee. Independent
random streams derive from a root seed and canonical identifiers per dataset,
entity, column, and operation; Python `hash()` and shared global RNG state are
not used.

## Delivery lots

Lot 1 implements strict loading, structural and semantic validation, planning,
safe staging/publication, service, and CLI. It must fail clearly if execution
requires a generator or profile operation not yet implemented. Lot 2 supplies
elementary values and CSV reproducibility; lot 3 adds entities, dependencies,
conditions, and combine; lot 4 adds cohorts and measured anomalies; lot 5
proves the CRM example; lot 6 completes Insurance and both packaged examples.
Examples and user documentation must describe only implemented behavior at
each stage. The prototype's YAML loader, CSV writer, and tests are migration
references, not the public format or safety contract.

## Lot 3 implementation state

An entity declares `id`, `count` (at most 100,000, with at most one million
generated cells), `generator` (`company` or
`person`), and ordered `columns` using the same column grammar as datasets.
`generator` identifies the entity role; values come from its declared columns.
Entity columns may depend on one another but cannot reference another pool.
Pools are generated once per execution from entity-specific random streams and
shared by all datasets. No external reference table is bundled at this stage.

`reference` names an entity and one of its fields with the same physical type.
All reference columns to one entity in a dataset row select the same member.
Selection uses a seeded shuffled cycle per dataset and entity. In each complete
cycle every member occurs once; for N rows and P members, each occurs either
`floor(N/P)` or `ceil(N/P)` times. If N is less than P, only N members appear.
This guarantee concerns the selected member; column `missing` can suppress an
individual output value. Datasets select independently, while a member's
fields remain identical wherever it is selected.

`depends_on` names declared columns and must be acyclic. Evaluation uses
dependency order; CSV headers retain definition order. A `conditional`
generator declares `from`, `cases` (source text to scalar output), and a scalar
`default`; its source must appear in `depends_on`. `relative_date` declares
`from` and an integer day `offset`, with optional `format`; it also requires a
declared dependency of date or datetime type. A missing source yields a missing
relative date. Source dates use canonical ISO values. Neither generator
evaluates expressions.

A `decimal` generator draws uniformly by default (`distribution: uniform`).
`distribution: lognormal` requires `min` above 0, a `median` from `min` to
`max` and a `sigma` above 0 and at most 5 (the standard deviation of the
logarithm); `median` and `sigma` are refused with `uniform`. The draw is the
inverse normal CDF of one uniform number taken between the CDFs of `min` and
`max`, so it is truncated without rejection and uses one random number per
value. CRM draws `opportunity_amount` with median 18,000 and sigma 1.

A `decimal` generator may declare `by_month: {from, factors}`. `from` names a
date or datetime column without `format`, declared in `depends_on`; `factors`
maps English month names (`january` to `december`) to a number above 0 and at
most 10. The drawn value is multiplied by the factor of the source date's month
and rounded half to even at the generator's scale, so it may pass `max`; the
scaled bound must stay within one trillion. An empty source, or a month without
a factor, keeps the drawn value. The draw itself is unchanged, so only the rows
of the named months differ from the same declaration without `by_month`. CRM
uses it to give `opportunity_amount` a seasonality on `opportunity_close_date`.

A `decimal` generator may also declare `by_value: {from, factors}`: the same
factor as `by_month`, keyed by the text of another column (CRM: `company_size`).
It applies after `by_month`; a value without a factor keeps the amount.

A `decimal` generator may declare `round_to: {step, share}`, applied last,
after `by_month` and `by_value`, so a rounded value stays a multiple of `step`. `step` is
above 0 and a multiple of the scale unit; `share` is above 0 and at most 1. A
`share` of the values, chosen by a stream of their own (operation `round`),
is rounded half to even to `step`; the others keep their scale. One random
number is drawn per value whether it is rounded or not, and adding the option
never shifts the draw. A value under half a step becomes zero, and a rounded
value may pass `min` or `max` by half a step. CRM rounds 60% of its amounts to
100, so the column mixes typed and computed figures.

Further options tie a value to its row (all declared in `depends_on`):

- **`by_case: {from, cases}`** on `choice`, `integer`, `decimal`, `date` and
  `datetime`. Each case, keyed by the text of `from`, replaces `weights`
  (choice) or `min` and `max` (the others); a value without a case uses the
  declared generator. Every case is validated as a column of its own, without
  the options that read another column, so the rules of a kind exist once.
- **`by_condition: [{when, ...}]`** on the same kinds: an ordered list of
  rules (at most 64), each with a `when` of 1 to 8 columns and the same
  parameters as a `by_case` entry. A condition is a text (equal), a list of
  texts (one of them) or `{min, max}` (a number within, either bound
  optional); an empty value meets none. On an ISO `date` or `datetime` column
  the bounds are days measured from the reference date, both included:
  `@as_of`, `@as_of+<n>d` or `@as_of-<n>d` (the notation of
  [period.md](period.md) 8.1, with the base `as_of` only). E-commerce uses it
  for the orders in transit. The first rule whose conditions all
  hold wins over `by_case`; without one, `by_case` then the declared generator
  apply. Each rule is validated as a column of its own, like a case.
- **`after: <column>`** on `date` and `datetime` raises `min` to the value of
  that column (same type, ISO, no `format`); an empty source changes nothing.
  When the source passes `max`, the value is the source date, so the order
  holds. It applies after `by_case`.
- **`growth: <rate>`** on `date` and `datetime` (above 0, at most 10) draws a
  density that grows by `rate` a year, by the inverse CDF of an exponential:
  one random number per value, as without it.
- **`weekdays: true`** on `date` and `datetime` moves a Saturday to Friday and
  a Sunday to Monday, or the other way when that step leaves the bounds.
- **`weekend: {saturday, sunday}`** on `date` and `datetime` (each share from 0
  to 1/7, not with `weekdays`) keeps that share of the dates on the day: a date
  drawn on it stays with probability 7 times the share, else moves as with
  `weekdays`. A day left out keeps all its dates. The draw comes from a stream
  of its own (operation `weekend`), one number per value.
- **`distribution: normal`** on `integer`, with `mean` (from `min` to `max`)
  and `sigma` (above 0): a normal draw truncated to [`min` - 0.5, `max` + 0.5]
  by the inverse CDF, then rounded, so every integer of the bounds keeps its
  mass and one random number is drawn per value. `by_case` and `by_condition`
  may replace `mean` and `sigma` with the bounds.
- **`allocation: proportional`** on the `common.address` provider (on every
  column of the group) replaces the random draw of the province and the city
  by the position `(u + i × 0.618...) mod 1` in their joint weights, the
  province weight times the city weight within it, with `u` drawn once per
  group (operation `allocation`). The golden-ratio sequence spreads evenly, so
  each city receives its share of the rows within about one row, in a random
  looking order and without memory. The rest of the address keeps its draw.
- **`true_share: <share>`** on `boolean` (from 0 to 1) sets the share of `true`.
- **`missing_by: {from, cases, empty}`** on a column (beside `missing`) sets the
  missing rate by the text of `from`, or by `empty` when `from` is empty; any
  other value keeps `missing`. The missing stream still draws one number per
  row, so only the rate changes. `from` reads the final value of its column,
  its own missingness included, which makes a chain of missing values possible.

None of them changes a declaration that does not use it. CRM also ships a
`rule_breaks` profile: `replace` and `format` operations with a `when` and a
`class` that break those rules on purpose, so a cross-column analysis has known
exceptions to find. CRM uses them for the probability and
the lifecycle stage by opportunity stage, the close date by stage and after
the creation, the last activity after the creation on weekdays, close dates
rarely on a weekend, a normal probability within each stage, contacts that
grow by 25% a year, the owner by amount, city then province (`by_condition`),
the companies spread over the cities by weight (`allocation: proportional`),
the industry by city, the company size by industry, the language of the
person by province (the `common.person` provider reads it with `language:
<column>`, which replaces `profile`), the lead source by company size and a 30%
opt-in. Scan and Report
still do not evaluate these rules (see Lot 5).

`combine` reads its generated inputs in declared order and preserves their
values and row order. An optional `source_column` is appended last and takes
each input's `source` value or dataset id. Input headers and physical types
must match. It is staged with the other outputs before any publication.

The packaged `crm` and `insurance` YAML files remain development fixtures;
the complete CRM and Insurance examples arrive in lots 5 and 6.

## Lot 4: clean cohorts and measured anomalies

`cohorts` is an optional list of weighted `{id, weight}` objects. For each
generated row, a dedicated seeded stream selects one cohort; a generated
dataset may instead set `cohort` to a declared id to use it for every row.
Entity pools also select cohorts independently. A cohort's optional `values`
maps string column names to replacement text. Its optional `formats` maps
string column names to maps of exact source text to replacement text. These
declared replacements occur in the clean generation pass, before the column's
natural `missing` probability. A column-level `cohort` makes that column
present only in rows of the named cohort. Cohorts are selected separately from
all column value streams, so adding an unrelated column does not change the
cohort sequence. A fixed dataset cohort does not change entity pool cohorts.

Selecting `--anomaly-profile` adds a separate pass over each targeted staged
clean CSV. Operations run in YAML order. Each operation names a `column` and a
`rate` from 0 to 1 (or an absolute `count`, see lot G1). The engine selects exactly `round(rows * rate)` source
rows with its own seeded stream. Optional `when: {column: text}` limits the
mutation to rows whose current value matches; ineligible or unchanged requests
are counted as skipped. Selection is independent per operation, so one row
may receive several changes. The supported operations are:

| `kind` | Parameters and behavior |
| --- | --- |
| `set_missing` | Clear a nonempty cell. |
| `replace` | Set `value` to a literal string if different. |
| `duplicate` | Copy a different, nonempty clean value from one of the first 1,000 preceding rows of the same column. |
| `format` | Apply `value`: `upper`, `lower`, `strip`, `date_slash`, or `phone_spaces`. |
| `swap` | Exchange `column` and the second column named by `value` when they differ. |

Each targeted dataset gets its untouched clean CSV, altered CSV, changes CSV,
and summary JSON. The changes CSV has one record per changed cell with the
one-based CSV record number (header is record 1), operation index,
before/after text and cause. The
summary gives definition id/version, effective seed and date, Tabalyst version,
row count, requested/applied/skipped counts per operation, affected rows,
events, and changed cells. Natural missing values and no-op mutation requests
are never reported as introduced defects. All four outputs are staged before
publication. The clean CSV has identical bytes whether or not the profile is
selected.

## Lot G1: absolute counts, classes and more operations

The engine in `generate_anomalies.py` also serves the Computer package, whose
operations are validated by `generate_service._computer_anomaly_profile`; the
definition validator is `generate_definition.validate_generate_mapping`. Both
call `operation_option_error` and share `OPERATION_KINDS`, `FORMAT_VALUES` and
`OPERATION_KEYS`, so a rule exists once. `generate_anomalies` imports
`generate_values` lazily, since that module reaches `generate_definition`.

- **`count`.** An operation has exactly one of `rate` and `count`. `count` is a
  positive integer, the number of rows to change, whatever the file size (the
  decision of 2026-10-14 is that defects are absolute numbers, not proportions).
  A `count` above the dataset's row count fails at planning (`PACKAGE_ANOMALY`),
  only for the selected profile. Lot G1c: `_choose_rows` reads the clean CSV once,
  marks for each count operation the rows it can change (`when` holds and the
  mutation, run on the clean row, gives a different cell; `duplicate_row` needs a
  row above the first), then picks exactly `count` of them per operation, in
  profile order, among rows no earlier count operation took. One row therefore
  carries one count class, and `applied_rows` equals `count` unless a `rate`
  operation of the same profile changed the cell first. Fewer rows left than
  `count` is a `ValueError` from the engine (`ReportError` in the service) before
  the result is published. Operations with `rate` keep the streaming selection,
  skips included, so shipped profiles are unchanged. The pre-pass costs one extra
  read of the staged file and one byte per row and count operation.
- **`class`.** Optional lower-case identifier (at most 64 characters), shared
  freely by several operations. When at least one operation of the profile has
  a class, `changes.csv` gains a last `class` column (empty for operations
  without one); otherwise the journal is byte for byte the previous one. The
  summary operation entry carries `class` and, with `count`, `count` instead
  of `rate`; `column` is absent for a row operation. The other summary keys
  and their order are unchanged. `tests/test_generate_anomalies_regression.py`
  pins the SHA-256 of every file of the shipped profiles (CRM, Insurance and
  the four Computer profiles) to prove it.
- **`format` values added.** `insert_space`, `double_space`, `drop_char`,
  `double_hyphen`, `suffix_x`, `strip_accents`, `negate`, `leading_apostrophe`.
  Each is a function of the cell and of the operation's own random stream, so
  adding one never shifts another. `insert_space` and `drop_char` need at
  least two characters; `negate` accepts an unsigned non-zero decimal only.
- **`format` values added in lot G1b.** Typos: `double_char`, `swap_first_two`, `transpose`,
  `replace_char` (an ASCII letter of the same case, so it stays a typo and not an encoding
  fault). `phone_double_space` rewrites a leading `+N-` to `+N` and two spaces. `date_dmy` and
  `date_iso` convert between `YYYY-MM-DD` and `DD-MM-YYYY` and leave any other text. The four
  currency values take a plain signed decimal (`[+-]?digits[.digits]`) and refuse text that is
  already formatted: `currency_suffix` (`1234.18 $`), `currency_prefix` (`$1234.18`, `-$12.5`),
  `currency_fr` (space as thousands separator, decimal comma, `1 234,18 $`) and `currency_code`
  (`1234.18 CAD`, the code is `CURRENCY_CODE`). An ineligible cell is skipped, as for G1 values.
- **Values added in lot G1c.** `drop_digit` removes one digit (cell of two characters or
  more), `insert_double_space` inserts two spaces inside a word, `trailing_space` appends one.
  `swap` now needs both cells filled and different: exchanging with an empty cell was an
  erasure, which `set_missing` already does. No shipped profile used `swap`.
- **Values added in lot G3b.** `leading_space` and `leading_tab` put a space or a tab in front
  of a value that does not start with whitespace. `insert_zero_width` (U+200B) and
  `insert_replacement_char` (U+FFFD) insert the character once, inside a value of two
  characters or more that does not hold it yet. They exist for the test cases
  (`test-cases.md`) and are as usable by a profile as any other value.
- **`duplicate_row`.** Replaces the selected row with an exact copy of a row
  already written, drawn from the last 1,000 output rows (altered rows count
  as written). The file keeps its row count. The journal lists the cells that
  differ, kind `duplicate_row`, and the cause ends with ` copy_of_row=N`, the
  CSV record number copied. The first row has nothing to copy and is skipped.
  Row operations run after the cell operations of the same row, whatever their place
  in the profile. The copy replaces the whole row, so the changes the row had received
  are dropped from the journal, `changed_cells` and `events`, and their operations move
  that row from `applied_rows` to `skipped_rows`: the journal always describes the
  altered file. A copy identical to the clean row is skipped and keeps the earlier changes.

## Lot G2: the Insurance `dirty_stress` profile

`generate_examples/insurance/dataset.yaml` declares `dirty_stress`, targeting
`insurance-combined`: 102 operations in 45 classes, all with an absolute `count`,
adding up to 845 rows (events), each row in one class. The numbers come from
`examples/datasets/insurance-customers.csv` (measured in
`docs/dev/generate/insurance-stress-cases.md`, section 1) plus the new cases of
that document, and `tests/test_generate_insurance_stress.py` holds the table
`CLASSES` that the profile must meet at 3,000 and at 100,000 rows. Differences from
the 3,000-row file, all caused by the clean version: `Quebec` without accent and the
English province names are natural (80 rows of `Quebec`), so `province_nom_lower` has 12
rows (`Québec`, `Ontario`, `British Columbia` in lower case) instead of 23; the space
typos are in `name_space_inside` and `name_double_space`, not counted twice in the typo
classes (47, 79, 62, 79 cells, 267 against about 280). `date_other_branch_format` uses the
layout of each branch: ISO for principal, `MM-DD-YYYY` for ontario (`date_mdy_iso`) and
`DD-MM-YYYY` for quebec. The clean version already holds 3 contracts that end before they
start and 15 modification dates before creation; `date_start_after_end` adds 27.
The profile needs at least about 1,000 rows (the narrowest condition sets the floor:
each class draws among rows with its `when`, and classes never share a row); a smaller
file stops with the `ValueError` of lot G1c, wrapped in a `ReportError`. At 100,000 rows
generation with the profile takes about 45 s.

## Lot 2 implementation state

Direct datasets and schema-backed datasets can now stream elementary columns:
`constant`, `sequence`, `choice`, `integer`, `decimal`, `boolean`, `date`,
`datetime`, and `text`. `choice.weights` are positive relative weights;
`missing` is an independent per-column probability. `date` and `datetime`
default to a range from 1970-01-01 through `as_of_date` (the end of that day
for datetime). Decimal values use a bounded scale, defaulting to 2. Numeric
bounds and individual choice weights are limited to one trillion. The
elementary random streams are SHA-256-derived from seed, dataset id, column
name, and operation. Rows are streamed into the staged CSV file.

The packaged `crm` planning fixture is executable as one simple clean CSV.
The packaged `insurance` fixture now exercises `combine`. Neither fixture is
the final public demo definition.

## Lot 3R: packaged common references

The `common` generator is an additive version-1 kind. It has no user-supplied
resource path. Its parameters are `provider`, `group`, and `field`. `group` is a
safe id shared by columns that must read the same per-row result. Columns in a
group must use identical provider parameters except `field`; all fields are
strings. One SHA-256-derived random stream per dataset/entity and group keeps
groups independent of column order. Entity pools can use the same kind and
remain shared across datasets.

Providers and their optional parameters:

| Provider | Fields | Parameters |
| --- | --- | --- |
| `person` | `first_name`, `family_name`, `sex`, `salutation`, `language` | `profile: fr`, `en`, or `mixed` (default) |
| `address` | `street_number`, `street_type`, `street_type_position`, `street_name`, `street_direction`, `street_direction_position`, `street`, `unit_type`, `unit_number`, `unit`, `city_id`, `city`, `province_code`, `province_name`, `postal_prefix`, `postal_code`, `country_code`, `language` | `profile: fr`, `en`, or `mixed` (default); optional `province` code; `unit_probability` and `direction_probability` in `[0,1]` |
| `contact` | `email`, `phone` | Required `first`, `last`, `province`, plus optional `language`: names of declared string columns, each also in `depends_on` |

The packaged, UTF-8 CSV tables are in `generate_resources/{people,geography,addresses,contact}`.
All 13 fixed schemas, positive weights, profiles, safe domains and geographic
links are checked when execution first needs them. The tables are loaded once
per execution. The manifest `generate_resources/SOURCES.md` records provenance,
licensing and replacement of two uncertain prototype tables. The city and
postal prefix are selected together within a province. Prefixes are synthetic
and only match Canadian syntax; addresses are not asserted deliverable. Phone
area codes are synthetic and linked to provinces, with reserved `555-01xx`
line numbers. Email provider language profiles are respected when a `language` source is provided. Email addresses always use `.example` domains and are unique
within each generated dataset or entity pool. Missingness on a column can
suppress one of a group's outputs; dependent contact values then use the
visible input fields. The representative definition is
`examples/generate/input/common-references.yaml`; it is a development fixture,
not the final CRM or Insurance example.

The runtime keeps only the current row's group results and the set of issued
emails; entity pools remain bounded by the lot 3 contract. Identical
definition, seed, resources, Python minor version and Tabalyst version yield
identical CSV bytes.

## Lot 5: CRM development demo

In the released v1 format, the packaged and visible `crm.yaml` definitions
were identical. They generated a
single `crm-contacts` CSV with 26 columns and 400 shared synthetic accounts.
Contact names and account locations use the packaged common references;
contact email and phone depend on the selected account province. The account
names are generic sequence labels, rather than real businesses. The clean data
has natural missingness; selecting `dirty_realistic` injects separate, logged
changes for reachability, company-name case, country, industry, lead source and
selected pipeline fields. On 2026-10-05, the maintainer approved the configured
20,000 rows, the CRM audit narrative and the generic account labels for the
public example. This is approval of the example design, not a release.

The CRM demo is evidence for what the current Scan and Report actually show:
column missingness, value frequencies, category fragmentation and normalization
variants. The mutation summary measures applied operations and skipped requests.
Scan and Report do not currently evaluate cross-column CRM business rules,
including stage/probability or chronological consistency. Such relationships
may be illustrated as data examples but must not be described as detected
issues in the Report.

## Lot 6: Insurance example

The visible and packaged `insurance.yaml` files are identical. Three branch
datasets use one 33-column schema and are combined in Principal, Ontario,
Quebec order. The combined `filiale` column is appended last by the generic
`combine` contract. `--rows 3000` produces 2,182, 273 and 545 branch rows.
The default 275,000 combined rows follow the declared 200,000/25,000/50,000
weights. The `dirty_realistic` profile targets only the combined CSV, so it
produces seven artifacts in total, four of them clean.

The `insurance` generator kind is limited to the 33 named fields and a shared
`group`. It requires a dataset `source` of `principal`, `ontario` or `quebec`.
One group result is generated per row, with stable dataset/group random state.
The provider uses the packaged common person, address and contact references
and seven Insurance tables. Table headers, weights, product coverage, amounts,
status policies and agency/city links are validated on use. The Insurance
tables are synthetic project data, with provenance in
`generate_resources/insurance/SOURCES.md`.

Branch-specific client identifiers and dates retain the prototype's formats.
Amounts have two decimal places; claims are optional and tied to product
probabilities. The new dataset is not a byte-for-byte reproduction of either
the prototype or `examples/datasets/insurance-customers.csv`. The existing public
3,000-row CSV has the same 34 column names but places `filiale` first, uses
different values and remains unchanged. This provider models a pedagogical
export, not actuarial rates or comprehensive insurance validation.

The provider also ties its columns to each other, with no exception in the
clean files: a `voyage` contract is one trip of 3 to 90 days started in the last
three years, `expiré` once ended and `actif` before (`TRIP_DAYS`); the claim
status follows the claim's age (`SETTLED_CLAIM_DAYS`, `FRESH_CLAIM_DAYS`) and
the claim amount is a truncated log-normal around the geometric mean of the
product's range (`generate_draws.truncated_lognormal`, shared with the
`decimal` generator); `date_modification` follows the claim; a monthly payment
is a direct debit or a card (`MONTHLY_METHODS`); the agency is the one of the
customer's city, else of the province, else of the branch; the premium is
priced by age (`_premium_factor`) and the email is missing more often with age
(`_email_missing`). The `rule_breaks` profile breaks those rules on purpose;
it replaces dates in the principal branch only, whose dates are ISO, so a broken
rule never comes with a format defect.
