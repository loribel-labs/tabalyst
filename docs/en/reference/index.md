---
title: Reference
description: Reference pages of Tabalyst - command line, Python API, configuration file, execution history and glossary, with the JSON format references of each tool.
---

Reference pages describe exactly what Tabalyst accepts and produces.

- [Command line (CLI)](cli/index.md): the shared conventions and one page per
  command ([report](cli/report.md), [insights](cli/insights.md), [scan](cli/scan.md),
  [inspect](cli/inspect.md), [sample](cli/sample.md), [dedup](cli/dedup.md),
  [compare](cli/compare.md),
  [generate](cli/generate.md), [cache](cli/cache.md))
  with every option, examples and exit codes.
- [Python API](python-api/index.md): the public functions and their
  arguments.
- [Configuration](configuration.md): the JSON configuration file, the
  [`dedup` settings](configuration.md#dedup-settings) and every `scan` setting.
- [Types and patterns](types-and-patterns/index.md): native and inferred
  types, detector interpretations and the classification
  ([types](types-and-patterns/types.md)), plus built-in detectors, custom
  pattern detectors and discovered [patterns](types-and-patterns/patterns.md).
- [Execution history](history.md): the `executions.json` file written next to each report.
- [Glossary](glossary.md): the terms used in the documentation and the report.

## Formats of the generated files

- [JSON profile](../report/json-profile.md) and its
  [changelog](../report/profile-changelog.md), for `tabalyst report`.
- [Scan format](../scan/format.md) and its
  [changelog](../scan/format-changelog.md), for `tabalyst scan`.
- [Inspect format](../inspect/format.md) and its
  [changelog](../inspect/format-changelog.md), for `tabalyst inspect`.
- [Dedup reports](../dedup/format.md) and their
  [changelog](../dedup/format-changelog.md), for `tabalyst dedup`.
- [Compare document](../compare/index.md#the-json-document), for `tabalyst compare`.
