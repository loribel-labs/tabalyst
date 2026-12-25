---
title: "Rapports de classeurs Excel"
description: "Transformez un classeur Excel (.xlsx, .xlsm) en rapport HTML interactif et en profil JSON avec tabalyst report, un tableau par rapport, choisi automatiquement ou avec --collection."
---

`tabalyst report` lit les classeurs Excel aussi bien que les fichiers CSV et JSON :

```console
tabalyst report sales.xlsx
```

Cette commande crée `sales.report.html` (le rapport), `sales.report.json` (le profil) et
`executions.json` à côté de `sales.xlsx`. La partie `.report` évite que le profil remplace une
source du même nom. `-o` et `-d` fonctionnent comme pour les fichiers CSV, et les fichiers
`.xlsx` et `.xlsm` sont acceptés. Le classeur n’est jamais modifié.

## Quel tableau est analysé

Un rapport analyse **un seul tableau** : une feuille, ou un tableau Excel nommé dans une
feuille. Quand le classeur a une seule feuille avec un seul tableau, la commande n’a besoin de
rien d’autre. Tabalyst trouve l’en-tête de la feuille, même sous un titre ou des lignes vides,
et analyse les lignes qui le suivent.

Quand plusieurs tableaux sont plausibles, la commande s’arrête avec le code de sortie `2` avant
toute analyse et les liste, comme pour les fichiers JSON. Choisissez-en un avec `--collection`,
une fois, ou réglez-le dans le fichier Inspect :

```console
tabalyst report shop.xlsx --collection Costs
tabalyst report shop.xlsx --collection '$.Sales.Orders'
```

`Costs` est une feuille, `$.Sales.Orders` le tableau nommé `Orders` de la feuille `Sales`. Un
nom de feuille qui n’est pas un identifiant simple se met entre guillemets : `'$["Q1 2026"]'`.
La commande qui s’arrête liste une commande prête à lancer par tableau : il suffit de copier
celle que vous voulez et de la lancer :

```text
Choose the table to analyze:
  tabalyst report shop.xlsx --collection Costs
  tabalyst report shop.xlsx --collection '$["Sales Q1"]'
Or report every table: tabalyst report shop.xlsx --all-collections
```

`tabalyst inspect shop.xlsx` affiche les mêmes lignes.
[Inspecter des classeurs Excel](../inspect/excel.md) explique comment le tableau est choisi et
comment régler la ligne d’en-tête quand la détection se trompe.

## Tous les tableaux d’un classeur

Pour créer le rapport de tous les tableaux en une commande, ajoutez `--all-collections` :

```console
tabalyst report shop.xlsx --all-collections
tabalyst report shop.xlsx --all-collections -d reports
```

Chaque tableau reçoit sa propre paire de fichiers, nommés `<file>.<collection-slug>` :
`shop.costs.html` et `shop.costs.json` pour la feuille `Costs`, et `shop.sales-q1.html` et
`shop.sales-q1.json` pour `Sales Q1` (en minuscules, sans accents, tout autre caractère devenant
un trait d’union). Un tableau nommé d’une feuille donne `shop.sales-orders.html`. Les feuilles
vides, les feuilles sans en-tête et les feuilles masquées sont laissées de côté, les dernières
avec un avertissement : demandez-en le rapport avec `--collection`.

`-d` choisit le dossier et reste facultatif pour un seul classeur, dont les fichiers vont à côté
de la source ; il est obligatoire avec plusieurs fichiers. `--all-collections` ne se combine pas
avec `-o`, `--collection` ou `--scan`, et des fichiers existants arrêtent la commande sauf si
vous passez `--force`. Voir [tabalyst report](../reference/cli/report.md) pour toutes les
options.

## Colonnes

Les colonnes du rapport sont celles de l’en-tête, nommées par leur cellule d’en-tête. Un en-tête
répété ou vide reçoit un nom distinct (`id#1`, `id#2`) et un point `ambiguous_headers`. Chaque
ligne remplie sous l’en-tête est une ligne du rapport ; les lignes vides sont sautées, et une
cellule vide est une valeur manquante.

Les cellules gardent leur type Excel. Les nombres sont des entiers ou des décimaux, les booléens
des booléens, et les dates sont lues comme des dates, donc le rapport montre leurs formats et
leurs étendues. Excel n’a qu’un type de nombre : un nombre entier est un entier, même dans une
colonne de montants décimaux. Une formule est lue comme sa dernière valeur calculée. Les
cellules fusionnées n’ont leur valeur que dans la cellule en haut à gauche.

Le rapport repose sur [Tabalyst Scan](../scan/files.md), donc les détecteurs, le masquage des
valeurs sensibles et toutes les autres analyses fonctionnent comme pour les fichiers CSV. Le
rapport d’un classeur n’a ni encodage ni séparateur, et `source.format` vaut `excel` dans son
profil.

## Limites

Un tableau par rapport, aucune reconnaissance des blocs séparés par des lignes vides ni des
lignes de total sous les données, et des cellules d’erreur lues comme vides. Les
[limites connues](../about/limitations.md) les listent avec les limites de taille.
