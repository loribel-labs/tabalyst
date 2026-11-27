# Generate rules on several columns and cities spread by weight

Date: 2026-11-26. Status: accepted by the maintainer, who asked for a CRM
whose opportunities, owners, probabilities and industries look like a real
sales file.

## Context

The CRM example drew its owner from the province alone (`by_case` reads one
column), its probabilities uniformly within a stage, its close dates on any
day of the week and its industry independently of anything. Its 400
companies took their city by a random draw, so a city of a given weight could
hold far more or fewer companies than its share (Gatineau as many as Laval).

## Decision

- **Four declarative options in the column model**, usable by any package and
  validated once (`generate_definition.py`, `generate_values.py`), in the
  spirit of ADR `2026-11-11-generate-cross-column-rules`:
  - `by_condition`, an ordered list of rules over 1 to 8 columns (a text, a
    list of texts or a numeric `{min, max}`). The first match wins over
    `by_case`, which keeps its meaning when no rule matches. Each rule is
    validated as a column of its own.
  - `weekend: {saturday, sunday}` on dates, the share of the dates kept on
    each day, the rest moved as with `weekdays`, from a stream of its own.
  - `distribution: normal` on `integer` (`mean`, `sigma`), a truncated normal
    by the inverse CDF, one random number per value.
  - `allocation: proportional` on the `common.address` provider: a
    golden-ratio low-discrepancy sequence over the joint weights of the
    province and the city, so each city receives its share of the rows within
    about one row, with no memory of the rows drawn.
- **CRM uses them**: owners by amount (key accounts from 75,000), then city
  (Montréal, Toronto), then province (ten in Quebec, three in Ontario, one
  elsewhere); close dates about 3% on Saturdays and 1% on Sundays; a normal
  probability within each stage; companies spread by city weight; the
  industry by city and the company size by industry.

## Consequences

- The clean CRM file changes for a given seed; the pinned digests of
  `tests/test_generate_anomalies_regression.py` and
  `tests/test_generate_crm_package.py` are recomputed. A declaration that does
  not use the new options keeps its bytes.
- The `owner_vs_territory` break of `rule_breaks` still sets `Sam Patel` in
  Quebec, now the representative of the other provinces only.
- A rule on several columns is still not a computed rule: the options cannot
  express a formula or an order between columns beyond `after`.
- Contracts: `docs/dev/generate/design.md`; public page
  `docs/en/generate/crm.md`.
