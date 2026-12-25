---
title: "Référence"
description: "Pages de référence de Tabalyst : ligne de commande, API Python, configuration, historique des exécutions, glossaire et formats JSON."
---

Les pages de référence décrivent exactement ce que Tabalyst accepte et produit.

- [Ligne de commande (CLI)](cli/index.md) : les conventions communes et une page par commande
  ([report](cli/report.md), [insights](cli/insights.md), [scan](cli/scan.md), [inspect](cli/inspect.md),
  [sample](cli/sample.md), [dedup](cli/dedup.md), [compare](cli/compare.md),
  [generate](cli/generate.md), [cache](cli/cache.md)) avec toutes les
  options, des exemples et les codes de sortie.
- [API Python](python-api/index.md) : les fonctions publiques et leurs arguments.
- [Configuration](configuration.md) : le fichier de configuration JSON, les
  [réglages `dedup`](configuration.md#réglages-de-dedup) et tous les réglages `scan`.
- [Types et formes](types-and-patterns/index.md) : types natifs et déduits, interprétations des
  détecteurs et classification ([types](types-and-patterns/types.md)), ainsi que les détecteurs
  intégrés, les détecteurs personnalisés et les [formes](types-and-patterns/patterns.md)
  découvertes.
- [Historique des exécutions](history.md) : le fichier `executions.json` écrit à côté de chaque
  rapport.
- [Glossaire](glossary.md) : les termes utilisés dans la documentation et dans le rapport.

## Formats des fichiers générés

- [Profil JSON](../report/json-profile.md) et son
  [journal des modifications](../report/profile-changelog.md), pour `tabalyst report`.
- [Format du scan](../scan/format.md) et son
  [journal des modifications](../scan/format-changelog.md), pour `tabalyst scan`.
- [Format d’Inspect](../inspect/format.md) et son
  [journal des modifications](../inspect/format-changelog.md), pour `tabalyst inspect`.
- [Comptes rendus de Dedup](../dedup/format.md) et leur
  [journal des modifications](../dedup/format-changelog.md), pour `tabalyst dedup`.
- [Document de Compare](../compare/index.md#le-document-json), pour `tabalyst compare`.
