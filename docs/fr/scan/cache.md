---
title: "Gérer les caches de requêtes"
description: "Examinez et nettoyez les caches de requêtes jetables des projets DuckDB de Tabalyst avec tabalyst cache info et tabalyst cache clean."
---

`tabalyst cache` montre l’espace disque qu’occupent les caches de requêtes jetables de vos
projets Tabalyst, et les retire. Un cache ne contient jamais rien qui ne puisse être
reconstruit.

```console
tabalyst cache info
tabalyst cache clean
```

```text
Cache: 0 directories in 0 projects (0 bytes).
Cleaned 0 cache directories in 0 projects (0 bytes).
```

## Ce qu’est un cache

Un **projet** est l’espace que Tabalyst garde pour un fichier source dans son dossier de
stockage local (`workspaces/local/projects/`, sous `TABALYST_HOME` quand cette variable est
définie). Un projet DuckDB contient un scan et une base de données. Ses **caches de requêtes**
sont des dossiers de résultats intermédiaires qui accélèrent les lectures suivantes de la base.

Dans 0.5.0, les commandes `tabalyst scan` et `tabalyst report` conservent un simple `scan.json`
et ne construisent pas de base DuckDB. Elles ne créent aucun cache de requêtes, donc
`tabalyst cache` annonce 0 dossier, sauf si des projets construits par 0.4.3 existent sur votre
ordinateur. Les autres commandes ne touchent pas à ces projets.

## Afficher la taille des caches

```console
tabalyst cache info
tabalyst cache info customers.csv
```

Sans argument, `info` couvre tous les projets. Avec un fichier CSV, il couvre le projet de cette
source et échoue avec une erreur quand la source n’a pas de projet. Il affiche le nombre de
dossiers de cache gérés, le nombre de projets et leur taille logique, puis des lignes
`Retained:` pour les éléments que Tabalyst ne peut pas gérer et ne retire donc jamais.

## Nettoyer les caches

```console
tabalyst cache clean
tabalyst cache clean customers.csv
```

`clean` ne retire que les dossiers de cache qui appartiennent à Tabalyst. Il ne retire jamais le
scan ni la base de données d’un projet, et il ne modifie pas vos fichiers sources. Un projet en
cours de lecture est sauté, avec un avertissement sur la sortie d’erreur ; relancez la commande
une fois la lecture terminée.

Le résumé va sur la sortie d’erreur, donc `tabalyst cache clean 2>$null` le cache dans PowerShell.

## Codes de sortie

| Code | Signification |
| --- | --- |
| `0` | Réussite, même quand il n’y avait rien à retirer |
| `4` | Le fichier source nommé dans la commande n’a pas de projet Tabalyst |

Voir [Ligne de commande (CLI)](../reference/cli/cache.md) pour toutes les commandes.
