---
title: "CLI : tabalyst sample"
description: "Toutes les options de tabalyst sample et des exemples d’échantillons CSV first, last, random, stratified, stratified-balanced et smart, avec tailles fixes, pourcentages et graines."
---

```console
tabalyst sample INPUT... (--sample-method METHOD | --smart) [OPTIONS]
```

L’usage recommandé :

```console
tabalyst sample customers.csv --smart --rows 1000
```

Crée `<stem>.sample.csv` à côté de chaque source CSV (et, pour `smart`, `<stem>.sample.json`,
son [compte rendu](../../sample/format.md), et `<stem>.sample.html`, une page qui le montre), ou
dans le dossier de `-d`, sans modifier la source. Choisissez exactement une taille : `--rows` ou
`--percent`. Voir [Tabalyst Sample](../../sample/index.md).

## Options

| Option | Description |
| --- | --- |
| `INPUT...` | Un ou plusieurs fichiers CSV ou motifs non récursifs (obligatoire) |
| `--smart` | Recommandé. Raccourci de `--sample-method smart` : garde toutes les valeurs des colonnes qui en ont peu, au prix d’un scan (réutilisé quand il est à jour) et d’une seconde lecture. Pas avec un autre `--sample-method` |
| `--sample-method METHOD` | `first`, `last`, `random`, `mixed`, `stratified`, `stratified-balanced` ou `smart`. L’un de `--sample-method` et `--smart` est obligatoire |
| `--rows N` | Nombre de lignes de données à sélectionner. Une erreur avec `stratified-balanced`. Avec `stratified`, au moins le nombre de strates |
| `--percent X` | Pourcentage de lignes de données à sélectionner, arrondi à la ligne entière supérieure. Exclut `--rows`. Une erreur avec `stratified-balanced` |
| `--first-rows N`, `--random-rows N`, `--last-rows N` | Seulement avec `mixed`, au moins un supérieur à 0 : lignes gardées au début, tirées au hasard parmi les autres, et gardées à la fin. Aucune ligne n’est gardée deux fois ; un fichier plus court que les trois ensemble est gardé en entier. Ces options remplacent `--rows` et `--percent`. Une erreur avec toute autre méthode |
| `--per-value N` | Seulement avec `stratified-balanced`, où l’option est obligatoire : le plus grand nombre de lignes gardées de chaque strate (toutes celles d’une plus petite). La taille de l’échantillon est la somme des `min(N, lignes de la strate)`. Une erreur avec toute autre méthode |
| `--field TEXT` | Champ qui définit les strates, obligatoire pour `stratified` et `stratified-balanced`. Répétez l’option pour stratifier selon les combinaisons de plusieurs champs. Une erreur avec toute autre méthode |
| `--max-strata N` | Le plus grand nombre de strates que peut contenir un échantillon stratifié (100 000 par défaut). Un fichier qui en a plus s’arrête avec une erreur, et rien n’est écrit. Donnée explicitement, l’option permet aussi une exécution dont un scan conservé montre qu’elle peut faire trop de strates. Seulement avec `stratified` et `stratified-balanced` |
| `--seed N` | Graine qui rend reproductible une sélection random, stratified, stratified-balanced ou smart. Avec `smart`, la valeur par défaut est la graine du scan. Une erreur avec `first` et `last`, qui gardent l’ordre du fichier |
| `-o`, `--output PATH` | Nom du fichier CSV de sortie, pour une seule entrée. Pas avec `-d` |
| `-d`, `--output-dir PATH` | Dossier des échantillons nommés `<stem>.sample.csv` |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md) JSON |
| `--delimiter TEXT` | Séparateur CSV d’un caractère |
| `--encoding TEXT` | Encodage du texte CSV |
| `-f`, `--force` | Remplacer un fichier d’échantillon qui existe déjà ; une source n’est jamais remplacée |
| `-y`, `--yes` | Seulement avec `smart` (une erreur sinon) : lancer une sélection coûteuse sans demander. Hors d’un terminal, une sélection coûteuse a besoin de cette option |
| `--no-html` | Seulement avec `smart` (une erreur sinon) : écrire le compte rendu JSON mais pas sa page web |
| `--help` | Afficher les options et quitter |

## Exemples

L’échantillon recommandé, qui garde toutes les valeurs des colonnes qui en ont peu :

```console
tabalyst sample customers.csv --smart --rows 1000
tabalyst sample customers.csv --smart --percent 1 --seed 7
```

Les autres méthodes :

```console
tabalyst sample customers.csv --sample-method first --rows 1000
tabalyst sample customers.csv --sample-method last --rows 1000
tabalyst sample customers.csv --sample-method random --percent 5 --seed 42
tabalyst sample customers.csv --sample-method mixed --first-rows 100 --random-rows 800 --last-rows 100 --seed 42
tabalyst sample customers.csv --sample-method stratified --field province --rows 1000 --seed 42
tabalyst sample customers.csv --sample-method stratified --field province --field language --rows 1000
tabalyst sample customers.csv --sample-method stratified-balanced --field province --per-value 100 --seed 42
```

Emplacement de sortie et format CSV :

```console
tabalyst sample customers.csv --sample-method first --rows 100 -o test.csv
tabalyst sample *.csv --sample-method random --percent 5 -d samples/
tabalyst sample data.csv --sample-method random --rows 100 --delimiter ";" --encoding cp1252
```

Sample n’accepte que les fichiers CSV ; il n’y a pas d’échantillon Excel ni JSON.

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Tous les échantillons ont été écrits |
| `1` | Un échantillon n’a pas pu être écrit |
| `2` | Options invalides, y compris une option que la méthode choisie ne lit pas |
| `3` | Une sélection smart coûteuse demandait une confirmation qui n’a pas pu être demandée ou qui a été refusée ; rien n’a commencé |
| `4` | Une source est absente, illisible ou invalide |
