---
title: "Échantillon stratifié équilibré"
description: "Créez un échantillon CSV avec jusqu’à N lignes aléatoires de chaque valeur d’un ou de plusieurs champs avec tabalyst sample --sample-method stratified-balanced --per-value, pour garder toutes les valeurs rares."
---

`stratified-balanced` garde des lignes aléatoires de chaque valeur d’un champ, jusqu’à un quota.
Le quota est par valeur, pas pour tout le fichier : la taille de l’échantillon découle des
données.

```console
tabalyst sample customers.csv --sample-method stratified-balanced --field plan --per-value 100 --seed 42
```

## L’essentiel

- **Quota :** `--per-value N`, un entier d’au moins 1, est obligatoire. Une valeur de `N` lignes
  ou moins est gardée en entier ; une valeur qui en a plus donne `N` lignes tirées au hasard,
  sans remise.
- **Taille :** la somme sur les valeurs de `min(N, rows of the value)`, c’est-à-dire le plus
  petit de `N` et du nombre de lignes de la valeur. Elle n’est pas demandée à l’avance et peut
  dépasser `N`. `--rows` et `--percent` sont des erreurs avec cette méthode.
- **Pas de redistribution :** les places qu’une petite valeur laisse libres ne vont jamais à une
  plus grande.
- **Champs :** `--field` est obligatoire. Répétez-le pour appliquer le quota à chaque
  combinaison de valeurs qui existe dans le fichier, pas à chaque colonne.
- **Valeurs vides :** une cellule vide est une valeur à part entière, comme dans
  [`stratified`](stratified.md).
- **Coût :** une lecture du fichier, sans scan préalable. La mémoire contient jusqu’à `N` lignes
  par valeur.
- **Sortie :** les lignes sont écrites dans l’ordre du fichier. `--seed` répète le tirage.

## Exemple

Avec `--per-value 100` sur un fichier de 100 015 lignes :

| Valeur | Lignes dans le fichier | Lignes dans l’échantillon |
| --- | ---: | ---: |
| Standard | 70 000 | 100 |
| Premium | 20 000 | 100 |
| VIP | 10 000 | 100 |
| Rare A | 12 | 12 |
| Rare B | 3 | 3 |
| **Total** | **100 015** | **315** |

La commande affiche le quota, combien de valeurs ont fait l’objet d’un tirage (plus de lignes
que le quota) et combien ont été gardées en entier.

## Quelle méthode stratifiée

| Vous voulez | Utilisez |
| --- | --- |
| Un échantillon d’une taille donnée qui garde les proportions du fichier | [`stratified`](stratified.md) |
| Le même nombre de lignes de chaque valeur, valeurs rares comprises | `stratified-balanced` |

Aucune des deux méthodes ne cherche les erreurs : pour les cas étranges d’un fichier, utilisez
un [échantillon intelligent](smart.md).

## Limite du nombre de strates

L’échantillon garde un réservoir d’au plus `N` lignes par valeur pendant la lecture du fichier.
Il s’arrête avec une erreur au-delà de 100 000 valeurs, et n’écrit rien ; `--max-strata` change
la limite. Avec un scan conservé et à jour qui montre trop de valeurs, il s’arrête avant de lire
le fichier, comme [`stratified`](stratified.md#limite-du-nombre-de-strates).

Sur une colonne dont les valeurs sont presque toutes différentes, l’échantillon contient presque
tout le fichier. Cela découle de la règle, et la commande le dit quand l’échantillon contient la
moitié du fichier ou plus.

## Limites

- La méthode ne garde pas les proportions du fichier : n’estimez jamais la population à partir
  de cet échantillon.
- `--rows`, `--percent`, `--yes` et `--no-html` sont des erreurs avec cette méthode (code de
  sortie 2).

Voir [Tabalyst Sample](index.md) pour l’emplacement des sorties et les formats de CSV.
