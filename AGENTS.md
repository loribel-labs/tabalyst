# Tabalyst project instructions

## Project scope

Tabalyst is a beta toolkit for understanding unfamiliar structured data. Its
current Report workflow is:

```text
CSV/JSON -> Scan -> global JSON profile -> interactive HTML report
```

Tabalyst is presented as beta until its first stable 1.0 release. The JSON
format remains experimental during beta. The Report profile starts a new
`0.2.0` format family at revision 1; Scan and Inspect also start at `0.2.0`
revision 1.
Breaking changes are allowed and migration
support is not yet required. Record format changes in the relevant changelogs.

## Source of truth

- This repository is the public source of truth for Tabalyst code and public documentation.
- Keep private strategy, personal notes, confidential data and unpublished research in `tabalyst-gb`, not here.
- The sibling `../tabalyst-gb` is the private starting point for the maintainer's
  AI requests. For work originating there, read `../tabalyst-gb/AGENTS.md` and
  `DOCS/README.md` (the five repositories) and its relevant `DOCS/` pages for
  intent and decisions. Verify product behavior
  against this public repository before changing code or public documentation.
- Do not commit secrets, credentials or real sensitive datasets.
- The sibling repository `tabalyst-studio` holds the documentation site
  (`docs.tabalyst.com`), public website (`tabalyst.com`), brand guidelines and
  DNS references. It consumes this repository: the documentation site imports
  `docs/en/` and `docs/fr/`, and the website copies
  `examples/showcase/insurance-customers/` and the demos whose `demo.json` says
  `publish.site: true`. The website
  only advertises features documented in this `README.md`. When a change affects
  the CLI, the public API, the report or the demos, mention the follow-up needed
  in `tabalyst-studio` (see its `AGENTS.md`), but do not edit it unless asked.

## Tabalyst ecosystem

- All Tabalyst Git repositories live in the parent folder `D:\GIT` (also an
  Obsidian vault). Overview: `../tabalyst-gb/DOCS/README.md` (private, in French).
- `tabalyst-gb`: starting point for managing the whole ecosystem; private, in
  French, holding personal notes and reflections, sometimes untidy.
- `tabalyst`: the only public repository today, English first, source of truth
  for the product.
- `tabalyst-studio`, `tabalyst-lab`, `tabalyst-apps`: private, in French, each
  for a specific need.
- Point to the repositories' `README.md` files rather than copying their content.

## Language

- Use English for source code, public documentation, report labels and user-facing project content.
- English is the source of the pages of a report; its translations (French first) live in
  `src/tabalyst/locales/`, never in the code or the templates. A text of a page goes through the
  catalogue (`docs/dev/report/i18n.md`); run `python scripts/i18n_catalog.py all` after adding one.
- Conversation language may follow the user's preference.
- Keep technical names and JSON field names stable once documented.

## Architecture

- `src/tabalyst/report_profile.py`: report profile built from a Scan result,
  without file or presentation concerns.
- `src/tabalyst/models.py`: Pydantic models serialized to the experimental JSON profile.
- `src/tabalyst/report_views.py`, `report_sections.py`, `report_labels.py`: what the
  report pages read from the document (observations, limits, patterns, row sample,
  qualified counts), computed at render time, and the words they print. See
  `docs/dev/scan/design.md` 18.14. `report_relations.py` builds the Relationships
  section (tables of a category against a feature, correlations) from `analyses`.
- `src/tabalyst/report_insights.py`: the insight cards of the report (values with a unit, shape of
  the numbers, parts of the dates, values left out, repeated values, numbers by category, and the
  measures derived from the Scan), each figure with its accuracy, computed at render time from
  `analyses` alone; `templates/insights.html` is their macro, shared by the report and the column
  pages.
- `src/tabalyst/identifier_uniqueness/`: the uniqueness of an identifier column after row deduplication (`docs/dev/report/identifier-uniqueness.md` is the contract; ADR `2026-10-23-identifier-uniqueness-derived-in-report`). `models.py` holds the models and `RULE_VERSION`, `rule.py` the pure rule, `proof.py` the reading and validation of a Dedup report, `facts.py` the facts built from the Scan, the second pass and the proof, `near_unique.py` the non-binding near-unique reading of the residual repetitions (ADR `2026-10-24-near-unique-reading`). The result is `ColumnSummary.identifier_uniqueness`; `report_uniqueness.py` prints it (card, Summary line, Analysis settings).
- `src/tabalyst/report_charts.py`: the chart pages that `--details` writes beside the report (`charts-missing.html`, one
  section per dataset, from `missing_patterns`), the library they load (`ECHARTS`, a pinned CDN URL with its SRI hash) and the
  datasets they leave out; `templates/charts.html` prints them and `static/charts.js` draws them. The contract is
  `docs/dev/report/chart-pages.md` (ADR `2026-11-11-report-chart-pages-echarts-cdn`); `report.html` never loads a script from outside.
- `src/tabalyst/report_column_page.py`: the blocks of a column page that the stored summary does not
  hold as they are (findings with their details, remarks, formats, shape block, neighbour links); the
  contract is `docs/dev/report/column-page.md`. `templates/column.html` prints them and computes nothing.
- `src/tabalyst/report_guide.py`: the plain reading of a dataset for a reader who is not a specialist
  (`DatasetProfile.guide`: summary, role of each column, order of the findings, clues, one conclusion per
  section), built last by `report_summary.py`; `report_guide_models.py` holds its codes and
  `report_themes.py` the findings by theme and the columns by use,
  `report_guide_labels.py` its sentences, the advice per finding code and the glossary. The contract is
  `docs/dev/report/guide.md` (ADR `2026-12-23-report-guide-plain-reading`).
- `src/tabalyst/scan_reuse.py`: scan documents reused by the report, with the
  staleness rule.
- `src/tabalyst/scanner/pearson.py`: the arithmetic of the Pearson correlation
  (stable co-moments, Chan merge, Fisher interval), shared by the exploration of
  the row sample and the second pass (`docs/dev/scan/design.md` 20.12).
- `src/tabalyst/scanner/convention_rule.py`: the rule that reads ambiguous
  numbers by the evidence of their column, decided once by the first pass and
  read back by every later reading (`CellReader.for_field`); `order_of` of the
  dates shares its purity rule (`docs/dev/scan/design.md` 20.27). The values with
  a unit take their convention from the plan (`MeasureFacts.convention`,
  parameter `number_convention`; 20.28).
- `src/tabalyst/scanner/planner/`: registry of analyzers and planner of the
  second pass (`docs/dev/scan/design.md` 20.5); `src/tabalyst/plan_service.py`
  is its boundary for the CLI and the API.
  `costmodel.py` holds the calibrated sizes, budgets and CPU classes (20.2),
  `secondpass.py` the time estimate and the confirmation (20.3). `relations.py` explores the pairs of numeric columns
  on the row sample and bounds that work (20.12); `crosstabs.py` does the same for the tables of a
  category against a feature (20.13). `PairAnalyzer` (`analyzer.py`) is what both pair analyzers
  implement; `samplerows.py` and `identifiers.py` hold what the two explorations share.
  `stratification.py` and `stratmodels.py` are the advice on stratified sampling the plan can carry
  (20.14); it is not an analyzer.
- `src/tabalyst/scanner/features.py`: the classes of a category and of the features of a column
  (`pattern`, `length`, `prefix`) and the pattern classifier shared with the validation;
  `scanner/crosstab.py` the arithmetic of a table of counts (purity, Cramér's V), shared by the
  exploration and the second pass (20.13).
- `src/tabalyst/scanner/stratify.py`: the arithmetic of stratification shared by `sampling.py` and the
  advice (classic allocation, saturating product of cardinalities; 20.14).
- `src/tabalyst/scanner/smart/`: the targets and the plan of a smart sample (`SamplingPlan`: targets by
  family, monotone capped weights, sizes, reserve, candidate budget, readings of the source; 20.15). It
  reads a Scan and a current second-pass document, never the source. The selection of the rows (lot 10b,
  20.16) is in the same package: `evaluate.py` (tests on a row), `select.py` (bounded pool, greedy cover),
  `execute.py` (the guarded reading), `estimate.py` (time, confirmation), `result.py` (the report
  `tabalyst.sample`); `src/tabalyst/smart_service.py` is its boundary for the CLI and the API.
- `src/tabalyst/sample_page.py`: the web page of a smart sample, rendered from its report `tabalyst.sample`
  alone (`templates/sample.html`; `--no-html`).
- `src/tabalyst/scan_page.py`: the web page of an explicit `tabalyst scan` (the report rendered from the Scan
  alone; 16.8). Scans another command makes by itself write none.
- `src/tabalyst/source_guard.py`: checks before and after a second reading of
  a source (plan against Scan, readable source, digest at the end; 20.6).
- `src/tabalyst/scanner/secondpass/`: executor of the second pass (one reading,
  replay of the first pass's reading of a cell, exact histograms and
  quantiles, the exact distinct count of the original values and the exact
  frequencies, the patterns counted on every occurrence and the dates per
  period) and its document `<stem>.deep.json` (`docs/dev/scan/design.md`
  20.4 and 20.7 to 20.10); `src/tabalyst/deep_service.py` is its boundary for the CLI
  and the API. `secondpass/parallel.py` runs the routes of the fields of a CSV file
  in worker processes (20.18). `secondpass/drift.py` follows a field by slice of records and
  `secondpass/matrix.py` counts the records that lack a value in several columns at once and their exact combinations (20.30, 20.31, 20.44).
  `secondpass/structure.py` counts the lengths of the arrays (`ArrayAccumulator`) and the sets of keys of the
  objects and of the records (`KeySets`, swept by `StructureAccumulator`, which the `Router` feeds record by record)
  of a JSON source (20.33); `secondpass/texts.py` the words, lines and digits of long texts and their 128-bit
  fingerprints (20.34); `secondpass/forms.py` the masks and classes of a masked sensitive field without a value, with
  a floor (decision O61, 20.35); `secondpass/copies.py` and `planner/analyzers/copies.py` the analyzer
  `duplicate_rows_count`, the extra copies of whole rows of a CSV file counted with the Dedup engine in a reading of its
  own (`Analyzer.rows`, `facts.rows_facts`; 20.40); `secondpass/analytical.py` and `planner/analyzers/analytical.py` the analyzer
  `analytical_distinct`, the exact count of the distinct values after NFC, trim and whitespace for a field the Scan stopped
  counting (`AnalyticalSet`, a separate analyzer from `exact_distinct`, which counts the original values; 20.41). The planner
  chooses both by itself for an identifier candidate (`FieldFacts.uniqueness_candidate`, the copies only beside a known distinct
  count and within the automatic memory; a valid Dedup report spares the copies, `plan_analyses(proved_copies=)`; 20.42, ADR
  `2026-10-24-unique-id-planner-criteria`). `secondpass/missing_copies.py` and `planner/analyzers/missing_copies.py` the analyzer
  `missing_id_copies`, the copies of the rows that lack an ID per identifier column, counted with the light mode of the Dedup
  engine (a table of those rows only, `E_present = E - E_missing`; 20.43, ADR `2026-10-25-missing-id-copies`).
  `planner/facts.root_facts` gives the root of the records, the field `$`, to the
  analyzers that set `roots`. `exact_distinct` and `analytical_distinct` are the analyses that also read a masked or hidden field.
- `src/tabalyst/report_chain.py`: the second pass inside Report (who decides,
  plan, confirmation, run, the `analyses` member; design 20.11);
  `src/tabalyst/deep_store.py` writes the second-pass document beside its Scan
  and holds `ConfirmationRequired`. `report_deep.py` is what the HTML reads of it.
- `src/tabalyst/compare/`: Tabalyst Compare. `engine.py` chooses the method, `memory.py`, `stream.py` and
  `keystream.py` pair the rows and feed the `Tally` of `result.py`, whose result does not depend on the order it
  is fed in; `natures.py` names the nature of a difference, `rules.py` says
  what counts as one (`--ignore`, `--tolerance`: `Rules`, resolved once against the header and passed to every method; ADR
  `2026-12-26-compare-ignored-columns-and-tolerance`), `transformations.py` counts the repeated changes and
  the repeated gaps, `keyindex.py` indexes the reference by key and `keychanges.py` pairs the deleted and the added rows
  whose key was probably changed, all three moving to `tempdb.py` beyond their budget; `gaps.py` measures how far the
  numbers and the dates moved (ADR `2026-12-26-compare-key-changes-and-gaps`). `document.py` holds
  every figure of `tabalyst.compare`; `page.py` and `templates/compare.html` print it (ADR
  `2026-12-25-compare-natures-and-repeated-keys`). `details.py` and `templates/compare_details.html` are the pages of
  `--details`, drawn by `static/compare_charts.js`, with the sidebar of `static/compare_nav.js`; `compare_parts.html` has the macros all the pages share (ADR
  `2026-12-25-compare-detail-pages`). Several files compared with one reference (`engine.compare_files`) have the templates
  `compare_files.html` and `compare_files_details.html` (ADR `2026-12-25-compare-several-files`). `repair.py` reads the
  reference, the starting file (`--start`) and a compared file together (ADR `2026-12-25-compare-starting-file`,
  then `2026-12-26-compare-date-order-and-duplicates`). `Rules.order_of` gives the order of the dates of a row,
  from the value of a column of its reference row with `--date-order-by` (ADR `2026-12-27-compare-date-order-by-column`);
  `dateorders.py` finds these orders before the comparison with `--date-order auto` (ADR `2026-12-28-compare-date-order-search`).
  `columns.py` is `--columns`: each file is scanned with `scanner.api.scan` and set against the previous one, without any
  measure of its own but the distributions of `--details` (`distributions.py`: common intervals, shift, second reading of the
  numbers Scan does not count one by one; ADR `2026-12-26-compare-columns-distributions`); `columns_document.py` holds its document `tabalyst.compare.columns`, `columns_page.py` and
  `templates/compare_columns.html` print it (ADR `2026-12-26-compare-columns`), `templates/compare_columns_details.html` its
  pages of distributions.
  `labels.py` holds the words of the natures and statuses and the texts of the scripts; the pages follow `--language`, the
  summary of `text_report.py` stays in English (`docs/dev/report/i18n.md`).
- `src/tabalyst/config.py`: validated configuration and defaults.
- `src/tabalyst/service.py`: reusable analysis boundary for the CLI and future API adapters.
- `src/tabalyst/batch.py`: glob resolution, output planning, collision
  protection and atomic writes shared by the commands.
- `src/tabalyst/report_service.py`, `sampling_service.py`, `scan_service.py`:
  batch planning and execution of each command.
- `src/tabalyst/insights_service.py`: Tabalyst Insights (`tabalyst insights`), the profile of
  `report --deep` written with a main page (`templates/insights_index.html`) and a page per
  column (`templates/insights_column.html`). It runs `report_service.run_report_batch` with the
  `insights` layout; the blocks it shares with the report are the macros of
  `templates/report_parts.html` and `templates/column_parts.html`. The contract is
  `docs/dev/insights/design.md` (ADR `2026-11-25-insights-reuses-report-chain`).
- `src/tabalyst/progress.py`: presentation-neutral engine progress events.
- `src/tabalyst/reporting.py`: JSON-to-HTML rendering without CSV access.
- `src/tabalyst/i18n.py`: the language of a page (`use_language`, open only while a page is rendered) with its
  texts (`gettext`, `ngettext`; English is the source and the key) and its figures (`num`, `num_text`). Every
  displayed figure of the Report goes through them, never a bare `f"{n:,}"`; the profile has no language. A text
  written in Python is a whole sentence through `gettext`/`ngettext` (or `N_`/`NP_` in a table of words, read with
  `translated`/`word`), never a piece. The catalogue is `src/tabalyst/locales/` (`tabalyst.pot`, `fr/.../tabalyst.po`
  and `.mo`), made by `python scripts/i18n_catalog.py all`: run it after any change of a text, a test fails when it
  is out of date. The contract is `docs/dev/report/i18n.md` (ADR `2026-12-23-report-languages-gettext`).
- `src/tabalyst/report_script.py`: the texts of `static/report.js` and of the chart scripts (`charts.js`,
  `charts_relationships.js`) and of `static/insights.js` in the language of the page (`window.TABALYST_TEXT`, `window.TABALYST_CHART_TEXT`, `window.TABALYST_INSIGHTS_TEXT`,
  set before the script in the same element); the scripts write no sentence of their own.
- `src/tabalyst/report_codes.py`: `code_text`, the words of the codes a column page prints as they are stored
  (detectors, stages of the cleaning, kinds of characters), read in the language of the page.
- `src/tabalyst/inspector/`: Tabalyst Inspect, built in lots (JSON kind first,
  then Excel): document models, the JSON event pass and the selection rule.
  `excel_inspect/` is the Excel kind (sheets and named tables as candidates);
  its contract is `docs/dev/inspect/excel.md`. Its contract is
  `docs/dev/inspect/design.md`; its tests in `tests/inspect/` are enabled lot by
  lot. `choices.py` holds what the command line says about collections: the
  `--collection` short forms, the commands to copy when a source is ambiguous
  and the file slugs of `report --all-collections`.
- `src/tabalyst/scanner/readers/excel_*.py`: the Excel reader, the workbook
  helpers (`excel_common.py`) and the header rule shared by Inspect and the reader
  (`excel_table.py`).
- `src/tabalyst/csv_records.py`: the CSV reading (`open_records`, the digest and byte hooks) and writing
  (`open_writer`, `output_encoding`) conventions shared by `sample` and Dedup.
  `src/tabalyst/scanner/readers/encoding.py` resolves the default `csv.encoding`
  `auto` per file (UTF-8, UTF-16 after its BOM, else `cp1252`, from the first 4 MiB);
  the replays of a Scan read with its `source.encoding` (`readers/factory.replay_config`).
- `src/tabalyst/dedup/`: Tabalyst Dedup, the exact deduplication of CSV rows (`docs/dev/dedup/design.md` is
  the contract; the format changelog is `docs/dev/dedup/format-changelog.md`). `identity.py` is the canonical
  key of a row; `store.py`, `diskstore.py` and `tiered.py` the exact row store (memory, SQLite, automatic
  migration at the memory budget; ADR `2026-10-22-dedup-exact-store-and-disk-fallback`); `groups.py` the
  counters, the marks of the records and the invariants; `analysis.py` the first pass and `writer.py` the
  second one (temporary CSV, checks between the passes); `publish.py` the publication, the recovery report and
  the deletion of obsolete outputs, and `cache.py` the ownership of the outputs and the `SKIPPED` decision (ADR
  `2026-10-22-dedup-output-ownership-and-recovery`); `discovery.py` the sources, the exclusions of derived
  files and the planned outputs; `settings.py` the validated options; `report.py` and `batch_report.py` the
  models, schemas and writing of `<stem>.dedup.json` and `dedup.summary.json`; `failures.py` the stable
  `reason` codes; `pipeline.py` one source from decision to report; `count_only.py` the count-only mode
  (`count_extra_copies`: the same exact count with ceilings of its own, `limited` at a ceiling, no output of any
  kind; `count_missing_id_copies`: the light mode that follows the rows lacking a value in identifier columns only;
  ADR `2026-10-24-dedup-count-only-for-deep`, `2026-10-25-missing-id-copies`). Nothing there prints or reads the
  terminal. `src/tabalyst/dedup_service.py` is its boundary for the CLI and the API (`dedup_csv`,
  `generate_dedups`, `DedupResult`, `BatchDedupResult`); the schemas are
  `src/tabalyst/schemas/tabalyst.dedup.schema.json` and `tabalyst.dedup.batch.schema.json`; the tests are in
  `tests/dedup/` (contract tests T01 to T30, `dedup_heavy` run with `-m dedup_heavy` and the external artifact
  root). The public pages are `docs/en/dedup/`, `docs/en/reference/cli/dedup.md` and
  `docs/en/reference/python-api/dedup.md`.
- `src/tabalyst/cli/`: thin command adapters, error presentation and terminal
  output management.
- `src/tabalyst/templates/` and `src/tabalyst/static/`: report presentation.

Read `README.md`, `docs/dev/architecture.md` and the relevant configuration or
format changelog (`docs/en/report/`, `docs/en/scan/` or `docs/en/inspect/`) before changing shared behavior.

Tabalyst Scan, the future core analysis engine (`src/tabalyst/scanner/`), is
built in lots. Before working on it, read `docs/dev/scan/design.md` (the contract).
The lot plan, status and sessions live in the private `tabalyst-gb` repository
(`IN-PROGRESS/tabalyst-scan-plan.md`). Its
contract tests in `tests/scan/` are enabled lot by lot.

## Development workflow

Use the existing patterns and keep changes focused. Preserve user changes already
present in the working tree. Use `apply_patch` for manual edits and avoid unrelated
refactors.

Every source file (`.py`, `.js`, `.cjs`, `.css` under `src/`, `tests/`,
`scripts/`) starts with the MPL-2.0 header. The benchmarks live in the private
`tabalyst-lab` (`benchmarks/`). Run
`python scripts/license_headers.py` after adding files; `tests/test_license_headers.py`
fails when a header is missing.

Never create test, benchmark or screenshot output inside the checkout (an
`artifacts/` or `pytest-*` folder there breaks Obsidian). Always use the external root
`D:\GIT.test\tabalyst\artifacts` (see `docs/dev/architecture.md`).

After Python changes:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

After report JavaScript or CSS changes, regenerate a report and run the browser
regression check described in `docs/dev/architecture.md` at desktop and mobile sizes.
After every project modification, regenerate the public demos with
`.\.venv\Scripts\python.exe examples\tools\regenerate.py --fresh` (the steps of each
demo are in its `examples/showcase/<id>/demo.json`; see `examples/README.md`). Use the
`insurance-customers` demo for browser checks.

The lists of demos and dataset users in the `examples/` READMEs are generated from the manifests
(`examples/tools/make_index.py`, run by `regenerate.py`; `--check` fails when one is stale): never edit
them by hand, add a `demo.json` or a `case.json` instead.

Progress logs and work-in-progress requests are kept in the private
`tabalyst-gb` repository (`IN-PROGRESS/`), not here; record meaningful work
there. Update
`docs/en/report/profile-changelog.md` only when the JSON structure or
semantics change. Update release notes in `docs/dev/releases/` for release
milestones.

For release preparation, also update the private release status and feature
summaries in `../tabalyst-gb/DOCS/` and note the work in its progress log.
Check the documentation and website changes in `../tabalyst-studio` against
the public README and released tag. Keep prepared, committed, tagged and
published states distinct in all three repositories.

## Code documentation

These rules apply to code written or modified from now on. Do not mass-fix
existing code to comply; fix what a change touches.

**Types**

- Every function, method and class attribute has complete type annotations
  (parameters and return).
- No `Any` unless a comment justifies it.
- The code must pass `mypy` (or `pyright`) with no new error.

**Docstrings**

- Required for modules, classes and public functions (no `_` prefix). Optional
  for private functions unless their behavior is not obvious.
- Format: a one-line summary, then only what the signature does not tell:
  side effects, raised exceptions, assumptions about the data, edge cases.
- Do not repeat types or describe parameters whose name and type are enough.
- Every module starts with a docstring of one to three lines describing its
  responsibility (after the license header).

**Comments**

- A comment explains why, never what: a business constraint, a workaround, a
  performance decision, a trap not to "fix".
- No comment that paraphrases the code.
- Never delete a "why" comment without understanding its reason; when in doubt,
  ask.

**Synchronization**

- Any change of signature or behavior updates the related docstring and
  comments in the same change.
- A docstring or comment that became wrong is fixed or removed, never left in
  place.

**Tests as documentation**

- Every new public behavior comes with at least one test.
- Test names describe the expected behavior, in English (for example
  `test_returns_mixed_when_no_majority_type`).
- Before considering a task done: run the tests, the lint and the type check.

**Architecture decisions**

- Structuring decisions are recorded in `docs/dev/adr/` (one short file per
  decision: context, decision, consequences). It is maintainer documentation,
  never published.
- Read the existing ADRs before proposing an architecture change; do not
  reverse a recorded decision without saying so explicitly.

## Documentation

`docs/` holds the sources of the public documentation site (docs.tabalyst.com,
built by `tabalyst-studio` from the latest release tag) and the maintainer
documentation. See `docs/README.md`.

- `docs/en/`: user documentation, published, organized by tool:
  `get-started/`, `report/`, `inspect/`, `scan/`, `sample/`, `reference/` and
  `about/`. Every section has an `index.md`: the menu opens it when its title is
  clicked. URLs follow the pattern `/tool/subject/` with short, stable slugs;
  titles can be long. The sidebar order is set in `tabalyst-studio`
  (`src/navigation.ts`); add a new page there too.
- `docs/fr/`: the French translation of `docs/en/`, published under `/fr/`, with
  the same files, the same headings in the same order and the same code blocks.
  English is the source: write a page there first, then translate it.
- `docs/dev/`: maintainer documentation, never published.

Writing rules for `docs/en/` and `docs/fr/`:

1. Every page exists in English and in French. A change to a page of `docs/en/`
   comes with the same change to its page of `docs/fr/`.
2. Never translate commands, CLI options, JSON keys, module names, file paths or
   product names.
3. "Tabalyst" is always one word with a capital T only. "Tabalyst" is the
   toolkit; "Tabalyst Report" is a tool included in it; users always install
   Tabalyst, never "Tabalyst Report".
4. Every page is self-contained: an AI may retrieve a single page or section.
5. Put the essentials first on each page (what it does, command, result), then
   details.
6. No essential content in images or JavaScript-only components. Prefer plain
   `.md` over `.mdx`.
7. Only document what is available in the latest release published on PyPI.
   Document a feature in the same change that implements it, so the docs ship
   with the release.
8. Slugs are in English. Link pages with relative `.md` paths.
9. Use the terms of `docs/en/reference/glossary.md`. The French terms are those of
   `docs/dev/report/i18n-lexicon-fr.md`, and a French page quotes the labels of a
   report made with `--language fr`. In French, use « vous », the typographic
   apostrophe (’) and no-break spaces before `:`, `;`, `?`, `!` and `%`.
10. Pages start with a `title` and `description` frontmatter and have no `# H1`.
    The `description` is one sentence that says what the page answers: it feeds
    `llms.txt` and search results.
11. Code blocks never need a sideways scroll when it can be avoided, and the
    care depends on what the block is:
    - **Output** (what a command prints, an error, a diagram): tag it `text`.
      The documentation site wraps `text` blocks, so a long line is fine; show the
      output as it is, verbatim, and do not wrap it by hand. A diagram must fit in
      80 characters, since wrapping would break it.
    - **Code to copy** (`console`, `python`, `json`): it is copied as written, so
      never break a command with a line continuation (it differs between shells)
      and never wrap it. Keep lines at 70 characters or less when that costs
      nothing: shorter file names, the short form of an option
      (`--collection Costs`), one argument per line inside the parentheses of
      Python, indentation in JSON. A line that cannot be cut, such as a hash or
      one JSON Lines record, stays as it is and the block scrolls. Abbreviate a
      hash in an example (`"sha256": "ece53017..."`).
    - Check a page at desktop width after editing: output must not scroll.

When a user-facing behavior changes, update the matching pages in `docs/en/` and `docs/fr/`.
The contents of `docs/en/` and `docs/fr/` are licensed under CC BY 4.0
(`docs/LICENSE`); the code stays MPL-2.0.

## Design rules

**Smart by default, explicit when costly.** Applies to every command, API and
future tool.

- An automatic mode (for example the deep pass chosen by `tabalyst report`)
  runs an extra operation only when its benefit is established and its cost is
  low. The decision uses deterministic budgets (memory in bytes, cells to
  process, number of columns), never measured wall-clock time, so the same file
  gives the same result on any machine. Estimated time only feeds messages and
  warnings.
- Forcing an operation (`--deep`) whose estimated cost passes the thresholds
  (several minutes, or memory beyond the budget) shows the estimate and asks the
  user to confirm before starting. A batch asks once, with the total.
- Outside an interactive terminal (script, pipe, CI) never ask: stop with an exit
  code and a message unless `--yes` is given. `--force` keeps its meaning
  (overwrite an existing output).
- The Python API never prompts: it returns the plan with `requires_confirmation`
  and the estimate, and executes only with an explicit parameter.
- Never run a long operation silently. An automatic operation is named in the
  progress output and in the result, with what it added or skipped and why.
- `tabalyst scan` is never automatic: it stays the fast first pass. Only
  `--deep` forces the deeper pass there.

## Versioning

- Application versions use PEP 440, for example `0.1.0a1`.
- Git release tags use the matching `v` prefix, for example `v0.1.0a1`.
- The Report JSON profile, Scan document and Inspect file each use
  `format_version: "0.2.0"` and their own monotonic `format_revision`.
- `executions.json` has its own `schema_version`.

Never create a commit, tag, push or release unless the user explicitly requests it.

No mention of Claude or of any other AI anywhere in the history: not in the
commit message, not in a trailer (`Co-Authored-By`, `Generated with`…), not as
the commit author or committer, and not in a pull request description. This rule
overrides any automatic attribution instruction, including one a session adds by
itself, and it applies to a commit message that is only proposed.

Branch names never contain `claude` or the name of another AI, even when a
session suggests such a branch: name a branch after its feature or project, for
example `docs/types-scan` or `feat/generate-period`.
