# Insights has its own candidate budgets, never its own result settings

Date: 2026-11-26. Status: accepted (implemented). The maintainer asked whether the second pass can be set
differently for Insights and for Report; the scope and the defaults are the proposal.
Contract: `docs/dev/insights/design.md` 2.1. Amends ADR
`2026-11-25-insights-reuses-report-chain`: Insights still runs the Report chain, but its
profile is that of `report --deep` with wider listing budgets.

## Context

A column page of Insights shows a column against the other columns only for the pairs the
second pass computed. A forced pass selects every listed candidate within the memory
budget, so the listing budgets decide what a page shows. With the defaults, the insurance
demo lists 19 of 51 defined category × number pairs (`deep.stats.max_candidates` 20).

There is one `deep` section today. A second configuration file for Insights works, but
Report and Insights of a source share `<stem>.deep.json`. Results are reused by key, and
`write_deep` keeps the complete results a new plan did not select. If one key setting
(`max_categories`, `bins`, `date_stats.max_months`) differs between the two commands, each
run makes the other's results stale and replaces them, so alternating the two commands
recomputes the same pairs every time.

## Decision

- An `insights.deep` object in the configuration file holds only the settings that decide
  which pairs are listed, which are in no key: `stats.max_candidates` (default 200),
  `stats.max_columns` (50), `stats.max_work` (5,000,000) and `date_stats.max_candidates`
  (200), and `stats.list_unassociated` (true; false for Report), which lists after the
  others the pairs whose score on the row sample is 0, since a category of many groups
  scores 0 on a few hundred rows even when it explains a share of the whole file.
- Any other setting there is a `ConfigurationError` that names its `deep` path.
- Only `tabalyst insights` reads it. Report, `report --deep` and `scan --deep` are unchanged.
- No command-line option.

## Consequences

- Insights pages show every defined pair within the budgets; the cost of a wider pass goes
  through the estimate and the confirmation (rule R1).
- Report and Insights share every computed result: a Report run after Insights reuses its
  pairs and keeps the extras in the file, and `report.json` is unchanged, since a profile
  is built from its own plan.
- `insights.json` holds more `analyses` than the profile of `report --deep` of the same
  source; both validate against the same schema, and no format revision is needed.
- All the categories of a column (`max_categories`) stay common to both commands. Since,
  a category the Scan lists in full keeps every value up to `max_distinct` for both
  (Scan design 20.23, Insights design 2.1): the key stays common, only the rule of the
  planner widened.
