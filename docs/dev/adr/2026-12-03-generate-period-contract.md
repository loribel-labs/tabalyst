# Generate period: one contract, three engines, Computer excluded

Date: 2026-12-03

## Context

Generate can produce realistic data but not data of a chosen time. The request
was to add `--year`, `--start-date` and `--end-date` so that the main business
event of a dataset falls inside a period, while `--as-of-date` keeps its own
job as the reference date.

The original proposal assumed Generate has one temporal engine and that the
feature could be made "native to the engine". An audit of the code found three
engines with nothing temporal in common:

- the declarative path (`row_source: columns`, examples `ecommerce` and `crm`),
  whose dates come from `min` and `max` written in the column schemas;
- the population path (example `insurance`), whose windows are computed from
  `as_of` inside `generate_population.py`;
- the catalog path (`row_source: catalog_steps`, example `computer`), whose
  `release_date` is derived from the catalog `model_year`.

The audit also found that the shipped schemas carry absolute dates, that one
`by_case` encodes "the last five days before `as_of_date`" as literal dates,
and that two anomaly operations are only violations because of the native
period.

## Decision

**One written contract, honored three times.** The period contract is
`docs/dev/generate/period.md`, with `tests/test_generate_period.py` as its
executable form. There is no shared temporal engine to build; trying to build
one would mean rewriting three working generators at once.

**Each package declares its main date.** `order_date`, `created_at`,
`date_debut`, `release_date`. A package declares it even when it does not
support a period, so that a later `--date-field` has an attachment point.

**The declarative engine uses a declared role per column**, not a global
translation: `anchor`, `follow`, `fixed`, with an absent role meaning `fixed`.
A global translation was rejected because it would move dates that must not
move, such as a birth date, and because it cannot handle a requested period
shorter than the native one.

**What moves, moves with the reference date.** Added by the lot that built the
declarative engine, and the one point where the contract had to be corrected:
the bounds a period translates are translated by the shift of the reference
date, `as_of_date` of the run minus the `as_of_date` the package declares, and
not by the shift of the anchor's window. The dependent windows of the shipped
packages are written relative to the day the data is observed, not relative to
the edge of the anchor's window: the `by_case` of `order_date` starts after
that edge and stops the day before `as_of_date`, and the three dependent
windows of `crm` stop or start at `as_of_date`. Measuring from the native end of
the anchor instead would push a *last* activity past the day the data is looked
at. Since rule 5 gives `as_of_date = end_date`, the two shifts agree whenever
the period alone is given. The nested bounds of the anchor are then held inside
the period, which keeps the guarantee on a period shorter than the window a case
asks for, where refusing the run would reject a one-day period that rule 4
calls valid.

**Insurance uses cohort semantics**: only contracts whose `date_debut` falls in
the period. The alternative, a portfolio of every contract active during the
period, is more realistic but is a different question and would give the option
a different meaning for one package out of four.

**The dated regimes of Insurance are projected onto the period, not shifted.**
Added by the lot that placed them (4b), and a reversal of the first choice,
which was to move them with the reference date like the dependent dates of the
declarative engine. Its schema versions, Ontario migration, product launch,
tariff schedule and ML partitions sit 442 to 1,203 days before the reference
date, so a shifted one-year period held only the latest of each: the
`schema_drift` scenarios found no row to break and failed, and the temporal
partitions put every row in `test` without an error. One function now maps the
native window of `date_debut` onto the window of the run, for the generator,
`rules.yaml` (hence `rules.json`) and the partitions alike; without a period it
is the identity. A regime is a phase of the history of the contracts, not a
distance to the day the data is observed, which is what separates it from a
dependent date. The conditions that named one of them by its date name it by
its name instead, `@regime.schema_v2`.

**Computer does not support a period.** It refuses the options with
`GENERATION_PERIOD` and a reason. `release_date` comes from the catalog
`model_year`, so a period could only restrict which models exist, which is
catalog filtering: a different feature with a different contract.

**Absolute dates in anomaly operations become relative.** An anomaly that
stops violating its rule when the period moves is a silent defect.

**One marked form for a relative date, read in the value and in the
condition.** Added by the lot that converted the anomalies: a date written
`@<base>`, `@<base>+<n>d` or `@<base>-<n>d`, where the base is a column of the
row or one of `period.start`, `period.end` and `as_of`. The marker keeps the
value a string, so no operation key and no key allowlist changes, and the same
expression reads behind the comparison prefix of a `when` condition. Covering
the condition is not an extra: five conditions of `insurance` compare
`date_creation` to a literal `2024-01-01`, and over an earlier period they
retain no row, so the operation applies nowhere with no error and no count,
which is the same silent defect one step earlier.

## Consequences

- The option is not uniform across the four packages in this iteration. The
  public documentation has to say that Computer takes `--as-of-date` only, and
  the error message has to carry its reason, or it reads as a bug.
- An Insurance dataset generated for a single year has no contract seniority
  and few renewals. This is a property of the cohort choice, documented rather
  than worked around.
- The expectations of `tests/test_generate_anomalies_regression.py` and the
  public demos change when the anomaly dates become relative. Of the shipped
  profiles, only `crm-rule_breaks` moved: `activity_before_creation` writes one
  date per row instead of a literal, and no demo uses a profile whose dates
  changed.
- A relative date resolves in ISO only, so a base read from the row is for a
  package that writes its dates that way. `insurance` writes a format per
  branch, which is why its three scenario dates and its five conditions are
  converted by the lot that gives that package its period.
- A package that carries a `follow` column, or an anchor whose `by_case` has
  bounds, must declare `defaults.as_of_date`: the shift has no origin without
  it. The population engine cannot declare its anchor as the declarative one
  does, since its dates come from provider columns with no bounds; a period
  asked of it is refused with `GENERATION_PERIOD` until the lot that teaches it
  the period decides how it declares its main date.
- Three input surfaces gain the options and must validate them the same way:
  the command line, a `--request` file and the package `defaults`. The key
  allowlists at `generate_service.py` (the `allowed` set of `_computer_plan`),
  `generate_package.py` and `generate_definition.py` each have to be extended.
- On a short period each Insurance regime lasts proportionally less: schema
  v2.0, a year and a half natively, holds about two months of a one-year
  period. Only a period of a few days can still leave a regime empty, and a
  scenario that needs it then fails with its count rather than in silence.
- `--date-field`, Computer catalog filtering and an active Insurance portfolio
  are named as out of scope rather than left implicit, so a later lot does not
  have to rediscover why they were not done.
