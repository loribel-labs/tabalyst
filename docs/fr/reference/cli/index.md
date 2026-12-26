---
title: "Ligne de commande (CLI)"
description: "Les commandes tabalyst (report, insights, scan, inspect, sample, dedup, compare, generate, cache) et leurs conventions communes."
---

`python -m tabalyst` accepte les mêmes sous-commandes que `tabalyst`. Chacune a
sa page, avec toutes ses options et des exemples.

| Commande | Rôle | Options et exemples |
| --- | --- | --- |
| `tabalyst report` | Rapport HTML et profil JSON de fichiers CSV, JSON, JSONL ou Excel | [tabalyst report](report.md) |
| `tabalyst insights` | Une page avec toutes les colonnes et une page par colonne | [tabalyst insights](insights.md) |
| `tabalyst scan` | Description JSON complète de chaque champ | [tabalyst scan](scan.md) |
| `tabalyst inspect` | Trouver comment lire un fichier JSON, JSONL ou Excel | [tabalyst inspect](inspect.md) |
| `tabalyst sample` | Un fichier CSV plus petit tiré d’un plus grand | [tabalyst sample](sample.md) |
| `tabalyst dedup` | Les lignes exactement identiques de fichiers CSV, dans de nouveaux fichiers CSV | [tabalyst dedup](dedup.md) |
| `tabalyst compare` | Lignes et valeurs qui diffèrent entre deux fichiers CSV (première version) | [tabalyst compare](compare.md) |
| `tabalyst cache` | Examiner et nettoyer les caches de requêtes jetables | [tabalyst cache](cache.md) |
| `tabalyst generate` | Jeux de données CSV synthétiques à partir de YAML | [tabalyst generate](generate.md) |

```console
tabalyst --version
tabalyst --help
tabalyst report --help
```

Les options, les messages et l’aide de la commande sont en anglais.

## Conventions

- **Entrées.** `report`, `insights`, `scan`, `inspect`, `sample` et `dedup` acceptent un ou
  plusieurs fichiers ou motifs non récursifs, comme `*.csv`. Tabalyst développe lui-même les
  caractères génériques, donc ils se comportent de la même façon dans PowerShell, `cmd` et les
  shells POSIX. Il ne cherche pas dans les sous-dossiers.
- **Entrées de Compare.** `compare` prend une référence et un fichier CSV, ou plusieurs après
  la version 0.8.7, sans motif. La commande n’a
  ni `-d`, ni `--config`, ni `--quiet`, et jusqu’à la version 0.8.7 son `--force` ne protège pas
  les deux sources ; voir sa [référence](compare.md).
- **Entrées de Generate.** `generate` accepte une définition YAML ou `--example`. La commande
  demande `-o` ou `-d` ; voir sa [référence](generate.md).
- **Sorties.** `-o` nomme un seul fichier de sortie et accepte une seule entrée. `-d` nomme un
  dossier de sortie et accepte une ou plusieurs entrées. Les deux s’excluent.
- **Sécurité.** Le lot entier est vérifié avant tout travail : des sorties en collision, une
  sortie qui écrase une source et des sorties qui existent déjà arrêtent le lot. `--force`
  permet de remplacer des sorties, jamais des sources. Les fichiers sont écrits de façon
  atomique.
- **Options selon le format.** `--delimiter` et `--encoding` servent à lire les fichiers CSV ;
  `--collection` et `--all-collections` choisissent parmi les collections d’un fichier JSON ou
  les tableaux d’un classeur. Sur un fichier qui ne peut pas utiliser une option, celle-ci est
  ignorée et un avertissement le dit, comme
  `--delimiter is ignored: sales.xlsx is not a CSV file.` Chaque page de commande a un tableau
  des options selon le format.
- **Échecs.** Un fichier en échec n’arrête pas les autres ; la commande renvoie à la fin un code
  de sortie différent de zéro.
- **Progression.** La progression et les diagnostics utilisent la sortie d’erreur. Ils sont
  désactivés hors d’un terminal, et avec `--no-progress` ou `--quiet`.
- **Configuration.** Aucun fichier de configuration n’est lu sans `--config`. Les options
  explicites l’emportent sur le fichier de configuration, qui l’emporte sur les valeurs par
  défaut. Voir [Configuration](../configuration.md).

## Choisir une collection ou un tableau

Un fichier JSON peut contenir plusieurs tableaux, et un classeur Excel plusieurs feuilles et
tableaux. Tabalyst en choisit un quand le choix est clair, et sinon s’arrête avec le code de
sortie `2` et liste ce que vous pouvez choisir, sous la forme d’une commande par choix, prête à
copier et à lancer :

```text
Choose the table to analyze:
  tabalyst report shop.xlsx --collection Costs
  tabalyst report shop.xlsx --collection '$["Sales Q1"]'
Or report every table: tabalyst report shop.xlsx --all-collections
```

`scan`, `report`, `insights` et `inspect` les affichent tous. `tabalyst report` et
`tabalyst insights` acceptent aussi `--all-collections` pour couvrir tous les tableaux en une
commande. L’option `--collection` prend la forme courte quand le nom est simple, et le chemin
absolu sinon :

| Source | Valeur | Signification |
| --- | --- | --- |
| JSON | `orders` | Le tableau `$.orders[]` |
| JSON | `data.items` | Le tableau `$.data.items[]` |
| JSON | `.` | Le tableau à la racine, `$[]` |
| JSON | `'$.data.items[]'` | Le même tableau, en chemin absolu |
| Excel | `Costs` | La feuille `Costs` |
| Excel | `Sales.Orders` | Le tableau nommé `Orders` de la feuille `Sales` |
| Excel | `'$["Sales Q1"]'` | Une feuille dont le nom n’est pas un identifiant simple (espace, point, accent) |

Mettez un chemin absolu entre guillemets simples, pour que le shell laisse `$` et `"` intacts
dans PowerShell et dans les shells POSIX. Un fichier JSON accepte plusieurs options
`--collection`, un classeur une seule. [Inspecter des fichiers JSON](../../inspect/json.md) et
[Inspecter des classeurs Excel](../../inspect/excel.md) expliquent comment le choix est fait et
comment le garder dans un fichier Inspect.

## Codes de sortie

| Code | Signification |
| --- | --- |
| `0` | Réussite |
| `1` | Échec de l’analyse ou de l’écriture |
| `2` | Configuration ou commande invalide, ou source JSON ou Excel dont la collection ou le tableau doit être choisi (voir [Inspect](../../inspect/json.md) et [Inspecter des classeurs Excel](../../inspect/excel.md)) |
| `3` | Une confirmation était nécessaire et n’a pas été donnée, donc rien n’a commencé (`tabalyst scan --deep`, `tabalyst insights`, `tabalyst compare --method memory`). `tabalyst dedup` ne demande jamais rien et ne renvoie jamais ce code |
| `4` | Erreur d’entrée : source absente, illisible ou invalide |

Quand un lot a plusieurs sortes d’échecs, `1` l’emporte sur `2`, qui l’emporte sur `4`. Le code
`3` arrête une commande avant qu’elle ne commence quoi que ce soit.

## Environnement

| Variable | Effet |
| --- | --- |
| `TABALYST_HOME` | Racine du stockage local de Tabalyst pour les scans conservés et les projets |
