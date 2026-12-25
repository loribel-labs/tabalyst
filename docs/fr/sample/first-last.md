---
title: "Premières et dernières lignes"
description: "Gardez les premières ou les dernières lignes d’un fichier CSV avec tabalyst sample --sample-method first ou last, pour regarder rapidement le début ou la fin."
---

`first` et `last` gardent les premiers ou les derniers enregistrements du fichier, dans l’ordre
du fichier.

```console
tabalyst sample customers.csv --sample-method first --rows 1000
tabalyst sample customers.csv --sample-method last --rows 1000
```

## L’essentiel

- **À utiliser quand** vous n’avez besoin que du début ou de la fin du fichier.
- **Taille :** `--rows` ou `--percent`, l’un des deux exactement.
- **Coût :** une lecture du fichier.
- **Graine :** aucune. Les lignes restent dans l’ordre du fichier, donc `--seed` est une erreur
  avec ces méthodes (code de sortie 2).
- **Sortie :** `customers.sample.csv` à côté de la source.

## Limites

- Les lignes ne sont pas choisies pour représenter le fichier. Pour les proportions, utilisez un
  échantillon [aléatoire](random.md) ou [stratifié](stratified.md) ; pour les cas rares, un
  [échantillon intelligent](smart.md).
- `--seed`, `--field`, `--max-strata`, `--yes` et `--no-html` sont des erreurs avec ces méthodes
  (code de sortie 2).

Voir [Tabalyst Sample](index.md) pour les tailles, l’emplacement des sorties et les formats de CSV.
