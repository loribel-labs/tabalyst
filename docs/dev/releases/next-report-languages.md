# Report languages (release notes, not yet attached to a version)

Notes of the French translation of the report. The multilingual report is not part of a
version number yet: when it is decided, rename this file to `<version>.md` (or merge it into
the notes of the version that carries it), set the version in `pyproject.toml` and follow
`docs/dev/packaging-and-release.md`. Nothing here has been tagged, published or deployed.

Tabalyst can write the pages of a report in French: `tabalyst report data.csv --language fr`.
The main page, the pages of `--details` (columns and charts) and the pages of
`tabalyst insights` are translated. English stays the default and the source language.

## Highlights

- **Option and setting.** `--language en|fr` on `tabalyst report` and `tabalyst insights`, the
  setting `report.language` and the parameter `language=` of `analyze()`, `generate_reports()`,
  `generate_insights()` and `render_report()`. The option wins over the setting. An unknown
  language is a `ConfigurationError` raised before any file is read.
- **The pages only.** `report.json`, `executions.json`, file names, the messages of the command
  line, values, column names, codes and JSON keys do not depend on the language. The language is
  not stored in the profile.
- **gettext catalogues.** The English text is the key; translations are in
  `src/tabalyst/locales/<language>/LC_MESSAGES/` (shipped in the package). One more language is
  one more catalogue. `scripts/i18n_catalog.py` extracts, updates, compiles and checks them.
- **Numbers and scripts.** Figures follow the language (decimal comma and no-break space before
  `%` in French); `report.js`, `charts.js` and `insights.js` write no sentence and read their
  texts from the page.
- **Checks.** Tests render the same source in English and French and compare the pages: same
  profile, same structure, same scripts and styles, no English left in the French pages.

## Compatibility

- **Formats.** No change: the profile revisions of Report, Scan and Dedup do not move.
- **Pages in English.** Identical to the previous version, byte for byte (checked on the demos).
- **Python API and CLI.** New optional `--language` and `language=`; nothing removed.
- **Packaging.** The wheel and the sdist ship `src/tabalyst/locales/` (compiled `.mo` files).
  Babel is a development dependency only (extra `dev`).

## Documentation

- `docs/en/reference/cli/report.md` and `insights.md`, `configuration.md` (`report.language`),
  `python-api/report.md` and `insights.md`, `report/index.md` and `insights/index.md`.
- Maintainer contract: `docs/dev/report/i18n.md`, the lexicon `docs/dev/report/i18n-lexicon-fr.md`
  and ADR `2026-12-23-report-languages-gettext`.
- Demo: `examples/showcase/insurance-customers-fr/`, the French report of the insurance sample.
- The documentation stays in English during the beta; `docs/fr/` is still the one page.

## Follow-up in `tabalyst-studio` (not edited here)

- Copy the new demo `examples/showcase/insurance-customers-fr/` when it is published
  (`demo.json` says `publish.site: false` for now).
- Regenerate every demo with `python examples/tools/regenerate.py --fresh` once the fixes of
  Generate are merged, then copy the demos that `publish.site` marks.
- Redo the screenshots of the reports in French from a published version.
- Add `--language` to the CLI pages of the documentation site if it keeps its own copy of the
  options, and to the website only after the feature is in a release (`README.md` rule).
- If the site wants a French version of the report page, point it at the French demo.
