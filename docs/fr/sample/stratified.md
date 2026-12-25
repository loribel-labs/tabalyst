---
title: "Échantillon stratifié"
description: "Créez un échantillon CSV d’une taille donnée qui garde les proportions d’un ou de plusieurs champs, avec au moins une ligne de chaque valeur, avec tabalyst sample --sample-method stratified, et gérez la limite du nombre de strates."
---

`stratified` conserve à peu près la distribution d’un champ par un échantillonnage
proportionnel, pour une taille totale que vous choisissez, et garde au moins une ligne de chaque
valeur. Les valeurs vides du champ forment leur propre strate. Pour garder plutôt un nombre fixe
de lignes par valeur, utilisez [`stratified-balanced`](stratified-balanced.md).

```console
tabalyst sample customers.csv --sample-method stratified --field province --rows 1000 --seed 42
```

## L’essentiel

- **Champ :** `--field` est obligatoire. Répétez-le pour stratifier par les combinaisons de
  plusieurs champs ; une ligne appartient à la strate de ses valeurs prises ensemble.
- **Part :** chaque strate reçoit des lignes en proportion de sa taille, avec un arrondi tel que
  le total soit exactement la taille demandée.
- **Strates rares :** chaque strate reçoit au moins une ligne, et jamais plus qu’elle n’en a.
  Les lignes que prend ce minimum sont retirées aux autres strates en proportion, donc les parts
  ne sont pas exactement proportionnelles sur un champ très déséquilibré. L’arrondi est
  déterministe : le plus grand reste, et le texte de la valeur en cas d’égalité.
- **Taille inférieure au nombre de strates :** la commande s’arrête avec une erreur qui donne le
  plus petit `--rows` contenant une ligne de chaque valeur. Elle n’abandonne jamais une valeur
  en silence, et aucun fichier n’est écrit.
- **Sortie :** la commande affiche combien de strates a le fichier, combien ont reçu des lignes
  et combien n’en ont pas reçu (aucune, puisque toutes les strates sont gardées).
- **Graine :** `--seed` répète le choix.

```console
tabalyst sample customers.csv --sample-method stratified --field province --field language --rows 1000
```

## Limite du nombre de strates

L’échantillon garde un compteur et un réservoir par strate pendant la lecture du fichier. Il
s’arrête avec une erreur au-delà de 100 000 strates ; `--max-strata` change la limite.

- **Avec un scan conservé et à jour :** si les colonnes font déjà plus de strates que la limite,
  la commande s’arrête avant de lire le fichier, avec le conseil. Elle ne fait jamais un scan
  pour cela.
- **Pour la lancer quand même :** passez vous-même `--max-strata`. Un produit de cardinalités
  est une borne, et les combinaisons qui existent peuvent être bien moins nombreuses.
- **Avant de la lancer :** les combinaisons de colonnes se multiplient vite.
  [`tabalyst scan --plan --stratify-by`](../scan/plan.md#conseils-de-stratification) dit quelles
  colonnes font de bonnes strates et combien de strates une combinaison peut donner.

## Mémoire

Bornée : les lignes demandées, plus un compteur par strate, jusqu’à `--max-strata`.

## Limites

- Avant 0.7.4, une strate rare pouvait n’avoir aucune ligne. Les échantillons faits avec une
  version antérieure peuvent différer.
- La méthode conserve les proportions des champs que vous nommez, pas les valeurs rares des
  autres colonnes. Utilisez pour cela un [échantillon intelligent](smart.md).
- `--yes` et `--no-html` sont des erreurs avec cette méthode (code de sortie 2).

Voir [Tabalyst Sample](index.md) pour les tailles, l’emplacement des sorties et les formats de CSV.
