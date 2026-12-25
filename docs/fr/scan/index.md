---
title: "Tabalyst Scan"
description: "Vue d’ensemble de Tabalyst Scan, le moteur d’analyse qui décrit chaque champ d’un fichier CSV, JSON, JSONL ou Excel dans un seul document JSON, avec ses commandes et ses pages."
---

**Tabalyst Scan** est le moteur d’analyse de Tabalyst. Il lit une fois un fichier CSV, JSON,
JSONL ou Excel et décrit chaque champ dans un seul document JSON : présence, types natifs,
valeurs manquantes, fréquences, statistiques exactes, variantes de normalisation, type technique
et résultat de chaque détecteur.

```console
tabalyst scan customers.csv
tabalyst scan orders.json --collection "$.customers[]"
tabalyst scan events.jsonl
tabalyst scan sales.xlsx
```

Sans `-o` ni `-d`, le scan est conservé dans le stockage local de Tabalyst pour être réutilisé.
`-o` ou `-d` écrit plutôt un document autonome `<stem>.scan.json`.
[Tabalyst Report](../report/index.md) repose sur lui, et réutilise un scan conservé quand la
source n’a pas changé.

## Ce qu’il détecte

Les nombres à virgule décimale, les dates, les booléens, les listes de valeurs, les adresses
courriel, les URL, les numéros de téléphone, les codes postaux, les montants, les pourcentages,
les quantités, les UUID et les adresses IP. Les valeurs des champs sensibles sont affichées par
défaut et peuvent être masquées ou cachées. La mémoire dépend de limites configurables, pas du
nombre d’enregistrements. Les résultats sont écrits de façon atomique : un scan interrompu ne
laisse jamais de fichier partiel.

## Pages

- [Types et formes](../reference/types-and-patterns/index.md) : types natifs et déduits,
  interprétations des détecteurs, classification et toutes les formes reconnues.
- [Scanner des fichiers CSV et JSON](files.md) : commandes, sources JSON, JSONL et Excel,
  réutilisation, réglages et API Python.
- [Format du scan](format.md) : la structure du document de scan, et son
  [journal des modifications](format-changelog.md).
- [Lire les résultats exacts, estimés et limités](reading-results.md) : comment chaque chiffre
  est qualifié, et en quoi l’échantillon de valeurs distinctes, l’échantillon de lignes et
  l’échantillon intelligent diffèrent.
- [Planifier les analyses](plan.md) : `tabalyst scan --plan`, les analyses qu’un scan pourrait
  encore recevoir et ce qu’elles coûteraient.
- [Ajouter des histogrammes et des médianes exactes](deep.md) : `tabalyst scan --deep`, une
  seconde lecture du fichier, et le [format de son document](deep-format.md).
- [Gérer les caches de requêtes](cache.md) : `tabalyst cache info` et `tabalyst cache clean`.
- [Configuration](../reference/configuration.md) : les réglages `scan`.
- [Tabalyst Inspect](../inspect/json.md) : comment les sources JSON sont lues avant un scan, et
  [les classeurs](../inspect/excel.md).
