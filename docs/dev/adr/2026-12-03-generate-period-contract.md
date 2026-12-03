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

**Insurance uses cohort semantics**: only contracts whose `date_debut` falls in
the period. The alternative, a portfolio of every contract active during the
period, is more realistic but is a different question and would give the option
a different meaning for one package out of four.

**Computer does not support a period.** It refuses the options with
`GENERATION_PERIOD` and a reason. `release_date` comes from the catalog
`model_year`, so a period could only restrict which models exist, which is
catalog filtering: a different feature with a different contract.

**Absolute dates in anomaly operations become relative.** An anomaly that
stops violating its rule when the period moves is a silent defect.

## Consequences

- The option is not uniform across the four packages in this iteration. The
  public documentation has to say that Computer takes `--as-of-date` only, and
  the error message has to carry its reason, or it reads as a bug.
- An Insurance dataset generated for a single year has no contract seniority
  and few renewals. This is a property of the cohort choice, documented rather
  than worked around.
- The expectations of `tests/test_generate_anomalies_regression.py` and the
  public demos change when the anomaly dates become relative.
- Three input surfaces gain the options and must validate them the same way:
  the command line, a `--request` file and the package `defaults`. The key
  allowlists at `generate_service.py` (the `allowed` set of `_computer_plan`),
  `generate_package.py` and `generate_definition.py` each have to be extended.
- `--date-field`, Computer catalog filtering and an active Insurance portfolio
  are named as out of scope rather than left implicit, so a later lot does not
  have to rediscover why they were not done.
