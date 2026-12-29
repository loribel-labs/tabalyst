---
title: "CLI : tabalyst compare"
description: "Toutes les options de tabalyst compare, les fichiers écrits, les codes de sortie et des exemples par ordre, par clé, avec un fichier de départ et pour de grands fichiers."
---

```console
tabalyst compare REFERENCE COMPARED... [OPTIONS]
```

L’usage le plus simple :

```console
tabalyst compare products.csv products-new.csv
```

Compte les lignes supprimées, modifiées et ajoutées entre deux fichiers CSV qui ont les mêmes
colonnes dans le même ordre. Affiche un résumé et écrit, à côté du fichier comparé,
`<stem>.compare.json` et la page web `<stem>.compare.html`. Voir
[Tabalyst Compare](../../compare/index.md) pour le sens des nombres et de
la nature de chaque différence.

Plusieurs fichiers peuvent être comparés à la même référence et montrés
[côte à côte](../../compare/index.md#plusieurs-fichiers-face-à-une-référence).

Les options de cette commande peuvent changer dans les prochaines versions.

## Options

| Option | Description |
| --- | --- |
| `REFERENCE` | Le fichier CSV de référence, l’original (obligatoire) |
| `COMPARED` | Le fichier CSV à comparer à la référence (obligatoire), ou plusieurs fichiers, au plus 20, qui demandent `--key` |
| `-o`, `--output PATH` | Chemin du document JSON. La page web va à côté, avec l’extension `.html`. Par défaut : `<stem>.compare.json` à côté du fichier comparé ; avec plusieurs fichiers, `<reference stem>.compare.json` à côté de la référence |
| `--columns` | [Comparer les colonnes](../../compare/index.md#comparer-les-colonnes-de-plusieurs-fichiers) au lieu des lignes : de 2 à 20 fichiers, chacun comparé au précédent. Écrit `<first stem>.columns.json` et sa page web à côté du premier fichier. Une erreur avec `--key`, `--start`, `--date-order`, `--date-order-by`, `--ignore`, `--tolerance`, `--max-examples`, `--method`, `--memory-budget-mb`, `--window` ou `--yes` |
| `-k`, `--key COLUMN` | Apparier les lignes par cette colonne au lieu de leur ordre. Quand un fichier répète une valeur, seule sa première ligne est comparée et un avertissement compte les autres. Un autre avertissement compte les lignes dont la [clé a probablement été modifiée](../../compare/index.md#clés-probablement-modifiées) |
| `-s`, `--start PATH` | Le [fichier de départ](../../compare/index.md#ce-que-devient-un-fichier-de-départ) dont viennent les fichiers comparés, pour compter ce qui est réparé, non touché, changé mais toujours différent, nouveau ou seulement reformaté. Demande `--key` |
| `-l`, `--label TEXT` | Nom d’un fichier comparé dans les résultats. À donner une fois par fichier comparé, dans le même ordre ; avec `--columns`, le premier fichier en a un aussi. Par défaut : le nom du fichier |
| `--date-order dmy\|mdy\|auto`, `--date-order VALUE=dmy\|mdy` | Comment lire les [dates qui se lisent de deux façons](../../compare/index.md#dates-qui-se-lisent-de-deux-façons), comme `03/04/2026`, dans tous les fichiers : `dmy` pour le jour en premier, `mdy` pour le mois en premier. Par défaut : elles restent ambiguës. À ne pas utiliser quand une colonne ou les fichiers mélangent les deux ordres : un avertissement le dit. Avec `--date-order-by`, `VALUE=dmy` ou `VALUE=mdy` est l’ordre des lignes qui ont cette valeur ; à répéter pour chaque valeur. L’ordre sans valeur est alors celui des autres lignes. `auto`, seul, [cherche l’ordre](../../compare/index.md#laisser-compare-chercher-lordre) dans la référence et le fichier de départ, et la colonne dont il dépend |
| `--date-order-by COLUMN` | La colonne dont la valeur dans la référence donne l’[ordre des dates de la ligne](../../compare/index.md#un-ordre-pour-chaque-valeur-dune-colonne), dans tous les fichiers. Demande au moins un `--date-order VALUE=dmy` ou `VALUE=mdy`, ou `--date-order auto` pour chercher l’ordre de chaque valeur. Les résultats comptent ce que chaque ordre a tranché, et un avertissement dit quand il ne convient pas |
| `--ignore COLUMN` | Une colonne [à ne pas comparer](../../compare/index.md#ignorer-une-colonne), dans aucun fichier. À répéter pour chaque colonne. Les résultats la nomment, et les fichiers doivent toujours l’avoir. Pas la colonne clé |
| `--tolerance NUMBER`, `--tolerance COLUMN=NUMBER` | Le [plus grand écart entre deux nombres](../../compare/index.md#accepter-un-écart-entre-deux-nombres) qui n’est pas une différence, ce nombre compris, pour toutes les colonnes ou pour une seule, qui l’emporte. À répéter pour chaque colonne. Un nombre simple à partir de 0, avec un point décimal ; pas de pourcentage. Les valeurs dans la tolérance sont comptées à part |
| `--max-examples N` | Lignes gardées en exemple pour chaque sorte de différence, dans chaque fichier comparé (100 par défaut, au moins 0). Les lignes modifiées sont choisies pour que chaque nature en ait et, avec `--start`, chaque statut |
| `--method auto\|memory\|stream` | `memory` lit les fichiers en entier, `stream` les lit ligne par ligne. `auto`, la valeur par défaut, choisit d’après le budget de mémoire |
| `--memory-budget-mb N` | Mémoire en Mio qui décide de la méthode et dimensionne `stream` (1024 par défaut, au moins 1) |
| `--window N` | Lignes de la référence que `stream` garde en avance quand il apparie par ordre (au moins 1). Par défaut : d’après le budget de mémoire. Une erreur avec `--key` ou `--method memory` |
| `-y`, `--yes` | Commencer sans poser de question quand `--method memory` dépasse le budget |
| `--details`, `--no-details` | Écrire aussi les [pages de détails](../../compare/index.md#graphiques-et-pages-de-détails) dans le dossier `<stem>.compare/`, avec des graphiques, une page par colonne modifiée (au plus 100) et les lignes. Avec `--columns`, les [distributions](../../compare/index.md#distributions-des-colonnes) de chaque colonne, dans `<first stem>.columns/`. Désactivé par défaut. Une erreur avec `--no-html` |
| `--language TEXT` | [Langue des pages](../../compare/index.md#langue-des-pages), `en` (par défaut) ou `fr`. Le document JSON, les noms de fichiers, le résumé et les messages ne changent pas |
| `--no-html` | N’écrire que le document JSON |
| `--delimiter TEXT` | Séparateur CSV d’un caractère, pour tous les fichiers (`,` par défaut) |
| `--encoding TEXT` | Encodage du texte CSV, pour tous les fichiers. Par défaut : détecté pour chaque fichier |
| `--force` | Remplacer un fichier que Compare n’a pas écrit, au chemin d’une sortie. Jamais l’un des fichiers à comparer |
| `--help` | Afficher les options et quitter |

Un résultat précédent de Compare au même chemin est remplacé sans `--force`. Tout autre fichier
est refusé :

```text
Error: products-new.compare.json exists and is not a Compare document. Use --force to replace it.
```

Compare ne remplace jamais la référence, le fichier de départ ni un fichier comparé, même avec
`--force`. Le document JSON et la page web sont tous deux vérifiés avant le début de la
comparaison, même quand le chemin est écrit autrement ou passe par un lien :

```text
Error: products.csv is one of the files to compare: Compare never replaces them, even with --force. Choose another path with --output.
```

Avec `--details`, le dossier des pages a le chemin du document JSON sans son extension :
`-o changes.json` donne `changes/`. Les mêmes règles protègent ses fichiers, et elles sont vérifiées
avant le début de la comparaison.

La commande prend des noms de fichiers, pas des motifs. Elle n’a pas d’option `-d` ni
`--config`.

## Exemples

Des lignes dans un autre ordre, appariées par une colonne qui les identifie :

```console
tabalyst compare products.csv products-new.csv --key id
```

Plusieurs fichiers face à la même référence, chacun avec un nom :

```console
tabalyst compare products.csv products-new.csv products-shop.csv --key id --label Site --label Shop
```

Ce qu’un nettoyage a réparé dans un fichier de départ :

```console
tabalyst compare products.csv products-fixed.csv --start products-import.csv --key id
```

Sans la date de mise à jour, et avec un centime accepté sur tous les nombres :

```console
tabalyst compare a.csv b.csv --key id --ignore updated_at --tolerance 0.01
```

Un autre séparateur, et un nom pour le résultat :

```console
tabalyst compare a.csv b.csv --delimiter ";" -o changes.json
```

Les colonnes d’exports annuels, chaque année comparée à la précédente :

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns
```

La même commande, avec les distributions de chaque colonne :

```console
tabalyst compare 2023.csv 2024.csv --columns --details
```

Les graphiques et une page par colonne modifiée :

```console
tabalyst compare a.csv b.csv --key id --details
```

Les pages en français :

```console
tabalyst compare a.csv b.csv --details --language fr
```

Le document JSON seulement, avec plus d’exemples :

```console
tabalyst compare a.csv b.csv --no-html --max-examples 1000
```

De grands fichiers, avec un budget de mémoire plus grand :

```console
tabalyst compare a.csv b.csv --key id --memory-budget-mb 4096
```

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | La comparaison est faite, que les fichiers diffèrent ou non |
| `1` | Une sortie ne peut pas être écrite, ou le stockage temporaire sur le disque a échoué |
| `2` | Option invalide, comme un séparateur de deux caractères, `--details` avec `--no-html`, une option propre aux lignes avec `--columns`, une langue inconnue pour `--language`, une `--tolerance` qui n’est pas un nombre simple ou qui est donnée deux fois pour une colonne, ou un nombre de `--label` différent du nombre de fichiers comparés |
| `3` | `--method memory` demande plus que le budget de mémoire et n’a pas été confirmé : rien n’a commencé |
| `4` | Erreur d’entrée : fichier absent ou invalide, colonnes différentes, colonne de clé absente, colonne inconnue dans `--ignore` ou `--tolerance`, colonne qui a les deux, toutes les colonnes ignorées, `--window` avec `--key`, plusieurs fichiers ou `--start` sans `--key`, plus de 20 fichiers ou un fichier donné deux fois, sortie à remplacer sans `--force` ou chemin de sortie qui mène à la référence, au fichier de départ ou à un fichier comparé |

```text
Error: The two files do not have the same structure (missing from the compared file: stock).
```

```text
Error: --ignore: column 'updated' is not in the header.
```

```text
Reading the files in memory needs about 49 MiB, beyond the memory budget of 1 MiB.
Nothing was started. Outside a terminal this needs --yes to run.
```
