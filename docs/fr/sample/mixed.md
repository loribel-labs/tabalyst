---
title: "Premières lignes, lignes aléatoires et dernières lignes ensemble"
description: "Gardez les premières lignes, quelques lignes aléatoires et les dernières lignes d’un fichier CSV dans un seul échantillon avec tabalyst sample --sample-method mixed, sans garder deux fois une même ligne."
---

`mixed` garde le début du fichier, sa fin et un tirage aléatoire des lignes entre les deux, dans
un seul échantillon et dans l’ordre du fichier.

```console
tabalyst sample customers.csv --sample-method mixed --first-rows 100 --random-rows 800 --last-rows 100 --seed 42
```

## L’essentiel

- **À utiliser quand** vous voulez voir comment un fichier commence et finit, et ce qu’il y a au
  milieu.
- **Taille :** `--first-rows`, `--random-rows` et `--last-rows`, chacun à 0 ou plus, dont au
  moins un au-dessus de 0. `--rows` et `--percent` sont des erreurs (code de sortie 2).
- **Aucune ligne répétée :** les lignes aléatoires sont tirées parmi celles que le début et la
  fin n’ont pas gardées.
- **Fichier plus court que la demande :** le début est servi d’abord, la fin garde ce que le
  début a laissé, et le tirage aléatoire prend ce qui reste des deux. Avec 100 lignes, 75
  premières et 75 dernières donnent les 100 lignes du fichier, une fois chacune.
- **Coût :** deux lectures du fichier.
- **Graine :** `--seed` rend les lignes aléatoires reproductibles. C’est une erreur quand
  `--random-rows` vaut 0 ou est absent.
- **Sortie :** `customers.sample.csv` à côté de la source. Le résumé montre les lignes gardées
  dans chaque partie (`Parts: 100 first, 800 random, 100 last`).

## Limites

- Les lignes aléatoires ne sont pas stratifiées. Pour les proportions d’une colonne, utilisez un
  échantillon [stratifié](stratified.md) ; pour les cas rares, un
  [échantillon intelligent](smart.md).
- `--first-rows`, `--random-rows` et `--last-rows` sont des erreurs avec toute autre méthode
  (code de sortie 2).

Voir [Tabalyst Sample](index.md) pour l’emplacement des sorties et les formats de CSV.
