---
title: "Échantillon aléatoire"
description: "Créez un échantillon CSV tiré uniformément de tout le fichier avec tabalyst sample --sample-method random, et refaites-le à l’identique avec une graine."
---

`random` choisit des lignes uniformément dans tout le fichier. L’échantillon garde à peu près
les proportions du fichier.

```console
tabalyst sample customers.csv --sample-method random --percent 5 --seed 42
```

## L’essentiel

- **Graine :** ajoutez `--seed` quand une autre exécution doit choisir les mêmes lignes.
- **Taille :** `--rows` ou `--percent`, l’un des deux exactement.
- **Coût :** une lecture du fichier, et seules les lignes demandées sont gardées en mémoire.
- **Sortie :** `customers.sample.csv` à côté de la source, dans l’ordre du fichier.

## Limites

- Une valeur rare peut être manquée : une valeur présente une fois sur un million de lignes a
  peu de chances d’être tirée. Utilisez un [échantillon intelligent](smart.md) pour garder
  toutes les valeurs des petites colonnes et les cas étranges.
- Pour garder les proportions d’un champ, ou de quelques-uns, utilisez un
  [échantillon stratifié](stratified.md).
- `--field`, `--max-strata`, `--yes` et `--no-html` sont des erreurs avec cette méthode (code de
  sortie 2).

Voir [Tabalyst Sample](index.md) pour les tailles, l’emplacement des sorties et les formats de CSV.
