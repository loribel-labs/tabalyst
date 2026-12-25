---
title: "CLI : tabalyst insights"
description: "Toutes les options de tabalyst insights, les fichiers qu’il écrit pour les fichiers CSV, JSON, JSONL et Excel, et comment il lance la seconde lecture."
---

```console
tabalyst insights INPUT... [OPTIONS]
```

Analyse des fichiers CSV, JSON, JSONL ou Excel (`.xlsx`, `.xlsm`) et écrit, pour chacun, les
pages de [Tabalyst Insights](../../insights/index.md) : une page principale avec le tableau de
toutes les colonnes, une page par colonne et le profil JSON, plus un historique
`executions.json` dans le même dossier. Les sources ne sont jamais modifiées.

Insights lance toujours la [seconde lecture](../../scan/deep.md), comme
`tabalyst report --deep` : il demande d’abord quand elle est coûteuse. Voir
[Seconde lecture](#seconde-lecture).

## Fichiers de sortie

| Source | Page principale | Profil | Pages des colonnes |
| --- | --- | --- | --- |
| `data.csv`, `data.json`, `data.xlsx` | `data.insights.html` | `data.insights.json` | `data.insights/col-01-<column>.html` |
| Avec `--all-collections` : `shop.xlsx` | `shop.<collection>.insights.html` | `shop.<collection>.insights.json` | `shop.<collection>.insights/` |
| Avec `-o out.html` | `out.html` | `out.json` | `out/` |

Les fichiers vont à côté de la source, ou dans le dossier de `-d`. Ils ne remplacent jamais ceux
de [`tabalyst report`](report.md), donc les deux commandes peuvent écrire à côté de la même
source. Avec `--force`, les pages des colonnes que la source n’a plus sont retirées.

## Options

`INPUT...` est obligatoire : un ou plusieurs fichiers, des documents de scan avec `--scan`, ou
des motifs non récursifs.

| Option | Description |
| --- | --- |
| `-o`, `--output PATH` | Nom du fichier HTML de la page principale, terminé par `.html`, pour une seule entrée. Le profil prend le même nom avec `.json`. Pas avec `-d` ni `--all-collections` |
| `-d`, `--output-dir PATH` | Dossier des pages, nommées d’après leurs sources. Obligatoire pour `--all-collections` avec plusieurs entrées |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md) JSON. Un `deep.mode` réglé à `off` est une erreur |
| `-f`, `--force` | Remplacer les fichiers Insights qui existent déjà |
| `-q`, `--quiet` | Ne pas afficher les messages de réussite ; les avertissements et les erreurs restent |
| `-v`, `--verbose` | Afficher aussi les chemins du profil et de l’historique, et l’encodage et le séparateur d’un fichier CSV |
| `--no-progress` | Désactiver la ligne de progression |
| `--workers N` | Processus qui analysent les valeurs : `1` pour un seul. Les fichiers de 16 Mio ou plus en utilisent par défaut un par processeur libre. Pas avec `--scan` |
| `-y`, `--yes` | Lancer une seconde lecture coûteuse sans demander. Hors d’un terminal, une seconde lecture coûteuse a besoin de cette option |
| `--dedup-report PATH` | Un compte rendu de [Dedup](../../dedup/index.md), ou le dossier qui contient celui de chaque source, qui prouve les copies de lignes derrière l’unicité des colonnes d’identifiants. Sources CSV seulement. Comme pour [`tabalyst report`](report.md) |
| `--language TEXT` | Langue des pages : `en` (par défaut) ou `fr`. Remplace le [réglage](../configuration.md#réglages-du-rapport) `report.language`. Le profil JSON, les noms de fichiers et les messages de la commande ne changent pas. Comme pour [`tabalyst report`](report.md) |
| `--delimiter TEXT` | CSV : séparateur d’un caractère, à la place de celui qui est détecté |
| `--encoding TEXT` | CSV : encodage du texte, à la place de celui qui est détecté |
| `--collection TEXT` | JSON ou Excel : la partie du fichier à analyser. Voir [Choisir une collection ou un tableau](index.md#choisir-une-collection-ou-un-tableau). Pas avec `--scan` ni `--all-collections` |
| `--all-collections` | JSON ou Excel : les pages de chaque collection visible de chaque fichier, sous le nom `<name>.<collection>.insights.html`. Pas avec `-o`, `--collection` ni `--scan` |
| `--scan` | Les entrées sont des documents de scan écrits par `tabalyst scan`. La seconde lecture relit quand même chaque source. Pas avec `--delimiter`, `--encoding`, `--collection`, `--all-collections` ni `--workers` |
| `--help` | Afficher les options et quitter |

Une option qu’une sorte de fichier ne peut pas utiliser est ignorée, avec un avertissement,
comme pour [`tabalyst report`](report.md#options-selon-le-format).

## Seconde lecture

La seconde lecture relit chaque source pour les analyses exactes qui manquent au scan : nombres
de valeurs distinctes, fréquences, médianes, formes comptées sur toutes les valeurs et plus.
Insights la lance toujours, donc son profil est celui qu’écrit `tabalyst report --deep`. Quand
son estimation dépasse les seuils (plusieurs minutes, ou plus de mémoire que le budget),
Insights montre l’estimation et demande une seule fois pour tout le lot :

- dans un terminal, répondez à la question, ou donnez `--yes` pour la sauter ;
- hors d’un terminal (un script, un tube, l’intégration continue), une lecture coûteuse s’arrête
  avec le code de sortie `3` et rien ne commence, sauf si `--yes` est donné.

La ligne après le chemin dit ce qu’a fait la seconde lecture :

```text
Second pass (forced): 160 analyses, 160 computed, 0 reused.
```

Une seconde lecture conservée à côté du scan est réutilisée tant que la source ne change pas.

## Exemples

```console
tabalyst insights customers.csv
tabalyst insights data/*.csv -d insights
tabalyst insights customers.csv -o out/customers.html --force
tabalyst insights orders.json
tabalyst insights shop.xlsx --all-collections -d insights
tabalyst insights big.csv --yes
```

## Codes de sortie

Les codes de la [ligne de commande](index.md#codes-de-sortie) : `0` réussite, `1` échec de l’analyse
ou de l’écriture, `2` configuration invalide ou collection à choisir, `3` seconde lecture
coûteuse non confirmée, `4` erreur d’entrée.
