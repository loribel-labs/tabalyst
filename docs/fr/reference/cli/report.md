---
title: "CLI : tabalyst report"
description: "Toutes les options de tabalyst report et des exemples pour les fichiers CSV, JSON et Excel, y compris la seconde lecture qu’il ajoute de lui-même, --deep et --yes, le choix d’un tableau avec --collection et le rapport de tous les tableaux avec --all-collections."
---

```console
tabalyst report INPUT... [OPTIONS]
```

Analyse des fichiers CSV, JSON, JSONL ou Excel (`.xlsx`, `.xlsm`) et écrit, pour chacun, un
rapport HTML interactif et un profil JSON, plus un historique `executions.json` dans le même
dossier. Avec `--scan`, les entrées sont des documents de scan. Les sources ne sont jamais
modifiées. Voir [Tabalyst Report](../../report/index.md) pour le contenu du rapport.

Le rapport ajoute aussi, de lui-même, les
[analyses exactes d’une seconde lecture](../../scan/deep.md) qui sont utiles et peu coûteuses :
formes comptées sur toutes les valeurs, dates par période, nombres exacts de valeurs distinctes
et médianes exactes. Il le dit après le chemin du rapport. Voir [Seconde lecture](#seconde-lecture).

## Fichiers de sortie

| Source | Rapport | Profil |
| --- | --- | --- |
| CSV : `data.csv` | `data.html` | `data.json` |
| JSON, JSONL, NDJSON ou Excel : `data.json`, `data.xlsx` | `data.report.html` | `data.report.json` |
| Avec `--all-collections` : `shop.xlsx` | `shop.<collection>.html` | `shop.<collection>.json` |
| Avec `-o report.html` | `report.html` | `report.json` |

Les fichiers vont à côté de la source, ou dans le dossier de `-d`. `.report` évite que le profil
d’un fichier JSON ou Excel remplace une source du même nom. Avec `--details`, les pages des
colonnes et les [pages de graphiques](../../report/charts.md) sont écrites dans un dossier qui
porte le nom du rapport, par exemple `data/`.

## Options

`INPUT...` est obligatoire : un ou plusieurs fichiers, des documents de scan avec `--scan`, ou
des motifs non récursifs. Le tableau à la fin de cette section montre quelles options utilise
chaque sorte de fichier.

### Options pour tous les formats

| Option | Description |
| --- | --- |
| `-o`, `--output PATH` | Nom du fichier HTML, terminé par `.html`, pour une seule entrée. Le profil prend le même nom avec `.json`. Pas avec `-d` ni `--all-collections` |
| `-d`, `--output-dir PATH` | Dossier des rapports, nommés d’après leurs sources. Obligatoire pour `--all-collections` avec plusieurs entrées |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md) JSON |
| `-f`, `--force` | Remplacer les fichiers de rapport qui existent déjà |
| `--details`, `--no-details` | Une page HTML par colonne et les [pages de graphiques](../../report/charts.md) (`charts-missing.html` et `charts-relationships.html` quand il y a des données ; désactivé par défaut). Force la seconde lecture, comme `--deep` : demande d’abord quand elle est coûteuse. Une erreur quand la configuration règle `deep.mode` à `off` |
| `-q`, `--quiet` | Ne pas afficher les messages de réussite ; les avertissements et les erreurs restent |
| `-v`, `--verbose` | Afficher aussi les chemins du profil et de l’historique, et l’encodage et le séparateur d’un fichier CSV |
| `--no-progress` | Désactiver la ligne de progression |
| `--workers N` | Processus qui analysent les valeurs : `1` pour un seul. Les fichiers de 16 Mio ou plus en utilisent par défaut un par processeur libre. Pas avec `--scan` |
| `--deep` | Forcer la [seconde lecture](#seconde-lecture) : toutes les analyses exactes applicables, quoi que le planificateur pense de leur coût. Demande d’abord quand elle est coûteuse |
| `-y`, `--yes` | Lancer une seconde lecture forcée et coûteuse sans demander. Hors d’un terminal, une telle lecture a besoin de cette option |
| `--language TEXT` | Langue des pages du rapport et de celles de `--details` : `en` (par défaut) ou `fr`. Remplace le [réglage](../configuration.md#réglages-du-rapport) `report.language`. Le profil JSON, les noms de fichiers et les messages de la commande ne changent pas. Une langue inconnue est une erreur, signalée avant la lecture du premier fichier. Voir [Langue des pages](../../report/index.md#langue-des-pages) |
| `--dedup-report PATH` | Un compte rendu de [Dedup](../../dedup/index.md) (`<name>.dedup.json`), ou le dossier qui contient celui de chaque source. Quand il correspond au scan, il prouve combien de lignes sont des copies exactes, pour que le rapport distingue les répétitions d’un identifiant expliquées par des copies des autres (`identifier_uniqueness` dans le [profil JSON](../../report/profile-changelog.md)). Sources CSV seulement ; un fichier sert à une seule source. Sans cette option, le compte rendu à côté de chaque source (ou à côté du document de scan avec `--scan`) est essayé. Un chemin qui n’existe pas, ou une source qui n’est pas un fichier CSV, est une erreur |
| `--help` | Afficher les options et quitter |

### Options pour les fichiers CSV

| Option | Description |
| --- | --- |
| `--delimiter TEXT` | Séparateur d’un caractère, à la place de celui qui est détecté |
| `--encoding TEXT` | Encodage du texte, à la place de celui qui est détecté |

### Options pour les fichiers JSON et Excel

| Option | Description |
| --- | --- |
| `--collection TEXT` | La partie du fichier à analyser. JSON : un tableau, comme `data.items` ou `'$.data.items[]'` ; `.` est le tableau à la racine ; répétable. Excel : une feuille ou un tableau, comme `Sales`, `Sales.Orders` ou `'$["Q1 2026"]'` ; une fois. Voir [Choisir une collection ou un tableau](index.md#choisir-une-collection-ou-un-tableau). Pas avec `--scan` ni `--all-collections` |
| `--all-collections` | Créer le rapport de chaque collection visible de chaque fichier, sous les noms `<name>.<collection>.html` et `.json`. Pas avec `-o`, `--collection` ni `--scan` |

Un fichier JSONL a un seul jeu de données, ses lignes, donc aucune collection à choisir.

### Option pour les documents de scan

| Option | Description |
| --- | --- |
| `--scan` | Construire les rapports à partir de documents de scan écrits par `tabalyst scan`, sans relire les sources, pas même pour la seconde lecture sauf si `--deep` est donné. Pas avec `--delimiter`, `--encoding`, `--collection`, `--all-collections` ni `--workers` |

### Options selon le format

| Option | CSV | JSON | JSONL | Excel |
| --- | :---: | :---: | :---: | :---: |
| `-o`, `-d`, `-c`, `-f`, `--details`, `-q`, `-v`, `--no-progress`, `--workers`, `--deep`, `--yes` | oui | oui | oui | oui |
| `--delimiter`, `--encoding` | oui | - | - | - |
| `--collection` | - | oui, répétable | - | oui, une fois |
| `--all-collections` | - | oui | - | oui |
| `--scan` (les entrées sont des documents de scan) | oui | oui | oui | oui |

Une option qu’une sorte de fichier ne peut pas utiliser est ignorée, avec un avertissement, et
le rapport est quand même écrit : `report sales.xlsx --delimiter ";"` affiche
`Warning [sales.xlsx]: --delimiter is ignored: sales.xlsx is not a CSV file.`

## Exemples

### Fichiers CSV

```console
tabalyst report customers.csv
tabalyst report data/*.csv -d reports
tabalyst report customers.csv -o out/customers-2026.html --details --force
tabalyst report semicolon.csv --delimiter ";" --encoding cp1252
```

### Classeur Excel avec un seul tableau

```console
tabalyst report sales.xlsx
```

Quand Tabalyst peut dire quel tableau analyser, un classeur ne demande rien d’autre : un seul
tableau est éligible, ou le plus grand a au moins 10 fois les lignes du suivant. Cette commande
écrit `sales.report.html`, `sales.report.json` et `executions.json`.

### Classeur Excel avec plusieurs tableaux

Quand plusieurs tableaux sont aussi plausibles les uns que les autres, `report` n’analyse rien,
se termine avec le code `2` et propose les choix :

```console
tabalyst report shop.xlsx
```

```text
Error [shop.xlsx]: 2 tables of shop.xlsx are equally plausible. Nothing was analyzed.
Candidates:
  $.Costs (40 rows)
  $["Sales Q1"] (50 rows)
  $.Notes (0 rows), empty
Pass --collection with a sheet or table path such as '$.Sheet', or run `tabalyst inspect shop.xlsx` and set config.structure.dataset_path in the file it writes.
Choose the table to analyze:
  tabalyst report shop.xlsx --collection Costs
  tabalyst report shop.xlsx --collection '$["Sales Q1"]'
Or report every table: tabalyst report shop.xlsx --all-collections
```

Copiez la ligne que vous voulez et lancez-la :

```console
tabalyst report shop.xlsx --collection Costs
tabalyst report shop.xlsx --collection '$["Sales Q1"]'
tabalyst report shop.xlsx --collection Costs -d reports
```

La première écrit `shop.report.html` et `shop.report.json`. Un tableau nommé d’une feuille se
choisit avec `--collection Sales.Orders`.

### Tous les tableaux d’un classeur

```console
tabalyst report shop.xlsx --all-collections
```

```text
Report: shop.xlsx -> D:\work\shop.costs.html
Report: shop.xlsx -> D:\work\shop.sales-q1.html
2 succeeded, 0 failed
```

Chaque tableau éligible reçoit sa propre paire de fichiers, nommés `<file>.<collection-slug>` :
`shop.costs.html`, `shop.costs.json`, `shop.sales-q1.html` et `shop.sales-q1.json`. Le suffixe
est le nom de la feuille (et du tableau) en minuscules, sans accents, où tout autre caractère
est remplacé par un trait d’union ; un nombre est ajouté quand deux noms donnent le même
suffixe. Seules les feuilles visibles qu’[Inspect](inspect.md) trouve éligibles ont un rapport :
les feuilles vides et sans en-tête sont laissées de côté, et une feuille masquée est laissée de
côté avec un avertissement (choisissez-la avec `--collection`).

Un seul fichier peut aller dans un dossier, et `-d` est obligatoire pour plusieurs fichiers :

```console
tabalyst report shop.xlsx --all-collections -d reports
tabalyst report shop.xlsx orders.xlsx --all-collections -d reports
tabalyst report "exports/*.xlsx" --all-collections -d reports --force
```

Une source avec un seul jeu de données, comme un fichier CSV, garde son nom habituel dans la
même commande. Un classeur dont rien ne peut être analysé échoue seul, avec le code de sortie
`2`, et n’arrête pas les autres.

### Fichiers JSON

```console
tabalyst report orders.json
tabalyst report shop.json --collection orders
tabalyst report shop.json --all-collections -d reports
```

Pour un fichier JSON avec un tableau `customers` et un tableau `orders`, la dernière commande
écrit `shop.customers.html` et `shop.orders.html` avec leurs profils `.json`.

### Réutiliser des scans

```console
tabalyst scan data/*.csv -d scans
tabalyst report scans/*.scan.json --scan -d reports
```

### Configuration

```console
tabalyst report customers.csv --config settings.json
```

## Seconde lecture

Le scan compte et échantillonne tout en une seule lecture. Une seconde lecture relit le fichier
pour ce qu’un échantillon ne peut pas donner : le nombre d’occurrences que chaque forme déduite
reconnaît dans tout le fichier, les dates comptées par jour, mois ou année, le nombre exact de
valeurs distinctes et la médiane exacte d’une colonne que le scan a cessé de compter.
`tabalyst report` décide de lui-même :

```console
tabalyst report customers.csv
```

```text
Analyzed 3,000 rows and 34 columns.
Report: D:\work\customers.html
Second pass (automatic): 36 analyses, 36 computed, 0 reused.
```

Le planificateur ne choisit une analyse que si elle est utile et peu coûteuse, sous des budgets
de mémoire et de cellules qui ne dépendent pas de votre machine, donc le même fichier donne
partout le même rapport. Il ne pose jamais de question. Le rapport dit ce qui a été ajouté, ce
que le scan donnait déjà et ce qui a été laissé de côté, dans sa section **Seconde lecture**.

| Ce que vous écrivez | Ce qui se passe |
| --- | --- |
| `tabalyst report data.csv` | Le planificateur décide |
| `tabalyst report data.csv --deep` | Toutes les analyses applicables qui tiennent dans le budget de mémoire. Demande d’abord quand l’estimation peut atteindre deux minutes ou dépasse ce que le planificateur choisit de lui-même ; `--yes` saute la question ; hors d’un terminal, la commande s’arrête avec le code de sortie `3` sans `--yes`. Avec plusieurs fichiers, elle demande une seule fois, avec le total |
| `tabalyst report data.csv -c off.json`, avec `{"deep": {"mode": "off"}}` | Pas de seconde lecture : pour un script qui ne doit lire chaque fichier qu’une fois. Le rapport dit que la seconde lecture est désactivée |
| `{"deep": {"mode": "force"}}` | Comme `--deep` à chaque exécution |
| `tabalyst report scans/data.scan.json --scan` | La source n’est pas lue. Les analyses auxquelles répondent le scan et le `data.deep.json` conservé sont dans le rapport ; les autres sont listées comme sautées, avec la raison |
| `tabalyst report scans/data.scan.json --scan --deep` | La source à côté du document de scan est lue. Si elle n’y est pas, la commande échoue (code de sortie `4`) et n’écrit rien |
| `tabalyst report data.csv --details` | Comme `--deep`, et les pages de graphiques (`charts-missing.html`, `charts-relationships.html` quand il y a des données) sont écrites. Avec `{"deep": {"mode": "off"}}`, c’est une erreur : les graphiques ont besoin de la seconde lecture |

Les résultats sont conservés à côté du scan, dans `deep.json`, pour qu’un second rapport du même
fichier, ou un rapport qui ne change que la présentation, ne relise rien. Si le fichier change
pendant une seconde lecture automatique, le rapport est quand même écrit sans elle, avec un
avertissement ; une seconde lecture forcée échoue. Voir [Ajouter des histogrammes et des
médianes exactes avec une seconde lecture](../../scan/deep.md).

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Tous les rapports ont été écrits |
| `1` | Un rapport n’a pas pu être analysé, construit ou écrit |
| `2` | Options invalides, ou source JSON ou Excel dont la collection ou le tableau doit être choisi |
| `3` | Une seconde lecture forcée et coûteuse (`--deep` ou `--details`) demandait une confirmation qui n’a pas été donnée : pas de terminal ni de `--yes`, ou la réponse était non. Rien n’a commencé |
| `4` | Une source est absente, illisible ou invalide, ou a changé pendant une seconde lecture forcée |

Voir aussi [Rapports de classeurs Excel](../../report/excel.md),
[Rapports de fichiers JSON](../../report/json.md) et [Inspect](inspect.md).
