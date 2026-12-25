---
title: "CLI : tabalyst dedup"
description: "Toutes les options de tabalyst dedup, le résumé qu’il affiche, les fichiers qu’il écrit, ses codes de sortie et des exemples pour un fichier, un lot, un dossier de sortie, une exécution forcée et une vérification du contenu."
---

```console
tabalyst dedup INPUT... [OPTIONS]
```

L’usage le plus simple :

```console
tabalyst dedup customers.csv
```

Trouve les lignes présentes plusieurs fois dans chaque source CSV et écrit, à côté d’elle ou
dans le dossier de `-d`, jusqu’à trois fichiers CSV et un compte rendu JSON :
`<stem>.unique.csv`, `<stem>.duplicates.csv`, `<stem>.duplicates_all.csv` et
`<stem>.dedup.json`. Un motif ou plusieurs entrées écrivent aussi `dedup.summary.json`. La
source n’est jamais modifiée. Voir [Tabalyst Dedup](../../dedup/index.md).

## Options

| Option | Description |
| --- | --- |
| `INPUT...` | Un ou plusieurs fichiers CSV ou motifs non récursifs (obligatoire). Mettez un motif entre guillemets pour que Tabalyst le développe |
| `-d`, `--output-dir PATH` | Dossier des sorties et du compte rendu de lot, créé au besoin. Par défaut : à côté de chaque source |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md#réglages-de-dedup) JSON |
| `--max-rows N` | Le plus grand nombre d’enregistrements de données que peut contenir une source ; au-delà, cette source échoue avec `row_limit_exceeded` (10 000 000 par défaut, au moins 1) |
| `--delimiter TEXT` | Séparateur CSV d’un caractère |
| `--encoding TEXT` | Encodage du texte CSV |
| `--memory-budget-mb N` | Mémoire en Mio que peuvent prendre les lignes avant que l’exécution continue sur disque (512 par défaut, au moins 1) |
| `--temp-dir PATH` | Dossier du stockage temporaire utilisé quand le budget est atteint. Par défaut : le dossier temporaire du système |
| `-f`, `--force` | Traiter de nouveau les sources déjà traitées, et remplacer les fichiers de sortie que Dedup n’a pas écrits. Une source n’est jamais remplacée |
| `--verify-content` | Décider qu’une source est déjà traitée d’après le SHA-256 de la source et de ses sorties, et non d’après la taille et la date de modification. Une erreur avec `--force` |
| `--quiet` | N’afficher que le statut final et les erreurs. Cache la progression. Une erreur avec `--verbose` et avec `--no-progress` |
| `--verbose` | Ajouter le mode de stockage, les lectures, les durées et le pic de mémoire, et lister les fichiers exclus. Mesurer le pic de mémoire rend la première lecture deux à quatre fois plus lente |
| `--no-progress` | Cacher la ligne de progression. Elle est aussi cachée hors d’un terminal |
| `--help` | Afficher les options et quitter |

Il n’y a ni option `-o` (une source a jusqu’à quatre sorties) ni `--yes` : Dedup ne pose jamais
de question, dans un terminal ou ailleurs. `--delimiter` et `--encoding` s’appliquent aussi aux
fichiers CSV écrits.

## Ce qu’affiche la commande

Le résultat va sur la sortie standard, la progression et les erreurs sur la sortie d’erreur. Un
seul fichier nommé explicitement affiche un bloc :

```text
Tabalyst Dedup
---------------------------------------------------------------
File:         customers.csv
Source rows:  6
Distinct:     3
Groups:       2
Extra copies: 3

Duplicate records found.
CSV files generated:
  customers.unique.csv
  customers.duplicates.csv
  customers.duplicates_all.csv
Report: customers.dedup.json
Status: COMPLETE
```

Un motif ou plusieurs entrées affichent un tableau, même pour une seule source :

```text
Tabalyst Dedup
---------------------------------------------------------------
File              Status    Rows       Extra copies  Outputs
---------------------------------------------------------------
customers.csv     DONE            6    3             3
orders.csv        DONE            4    1             2
products.csv      DONE            3    0             0
---------------------------------------------------------------
Eligible files:       3
Processed:            3
Already processed:    0
Failed:               0
New CSV files:        5
JSON reports:         3 available (3 updated)
Batch report:         dedup.summary.json
Result:               COMPLETE
```

| Statut | Signification |
| --- | --- |
| `DONE` | La source a été traitée pendant cette exécution |
| `SKIPPED` | La source était déjà traitée et n’a pas changé ; rien n’a été écrit. `0 new` dans le tableau veut dire qu’aucun CSV n’a été créé par cette exécution |
| `FAILED` | La source a échoué ; `-` remplace ses nombres. La raison est sur la sortie d’erreur |
| `EXCLUDED` | Un fichier dérivé trouvé par un motif ; listé par `--verbose`, compté sur la ligne `Excluded:` |

Le résultat du lot est `COMPLETE`, `PARTIAL` quand une partie des sources a échoué, ou `FAILED`
quand toutes ont échoué. Une source qui échoue affiche une ligne sur la sortie d’erreur avant le
tableau : `Error [bad.csv]: message (reason)`. Le message est une phrase fixe sans aucune
cellule. Un refus avant tout travail affiche `Error: message`.

`--quiet` n’affiche que la dernière ligne (`Status: COMPLETE` pour un fichier,
`Result: COMPLETE` pour un lot). `--verbose` ajoute un bloc de mesures (`Storage:`, `Passes:`,
`First pass:`, `Second pass:`, `Memory peak:` et `Duration:`) ou, pour un lot, une liste
`Details`.

## Exemples

Un fichier, et un lot :

```console
tabalyst dedup customers.csv
tabalyst dedup "*.csv"
tabalyst dedup customers.csv orders.csv
```

Choisir le dossier de sortie, ce qui garde le dossier des sources propre :

```console
tabalyst dedup "data/*.csv" -d deduped
```

Une source déjà traitée est sautée, et le résumé le dit :

```text
Tabalyst Dedup
---------------------------------------------------------------
File:         products.csv
Source rows:  3
Distinct:     3
Groups:       0
Extra copies: 0

Already processed, verified by metadata.
No CSV files generated.
Report: products.dedup.json
Status: COMPLETE
```

Traiter de nouveau, ou vérifier le contenu des fichiers au lieu de leur taille et de leur date :

```console
tabalyst dedup customers.csv --force
tabalyst dedup "*.csv" --verify-content
```

Un gros fichier avec un budget de mémoire plus grand et un dossier temporaire qui a de la place :

```console
tabalyst dedup big.csv --memory-budget-mb 2048 --temp-dir D:/tmp
```

Un CSV avec un autre séparateur ou un autre encodage, ou un fichier de configuration :

```console
tabalyst dedup data.csv --delimiter ";" --encoding cp1252
tabalyst dedup "*.csv" -c tabalyst.json
```

Dedup n’accepte que les fichiers CSV.

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Rien n’a échoué. Un fichier sauté ou exclu n’est pas un échec |
| `1` | Au moins un échec qui n’est pas une erreur d’entrée (stockage, sortie qui ne peut pas être écrite, sortie à remplacer sans `--force`, anomalie du programme), ou un compte rendu de lot qui ne peut pas être écrit |
| `2` | Option ou configuration invalide, comme `--quiet` avec `--verbose`, `--force` avec `--verify-content` ou une valeur inférieure à 1 |
| `4` | Une source est absente, ou tous les échecs sont des erreurs d’entrée : CSV invalide, erreur de décodage, limite de lignes, source qui a changé pendant la lecture, sortie qui est une source ou un dossier |

Le code `3` n’est pas utilisé : Dedup ne demande aucune confirmation. Quand un lot a les deux
sortes d’échecs, `1` l’emporte sur `4`. Une source qui échoue n’arrête pas les autres.

```text
Error: --force and --verify-content cannot be used together: a forced run reprocesses every source, so there is nothing to verify.
```
