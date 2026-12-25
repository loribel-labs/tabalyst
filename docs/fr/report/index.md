---
title: "Tabalyst Report"
description: "Vue d’ensemble de Tabalyst Report, l’outil qui transforme un fichier CSV, JSON, JSONL ou Excel en rapport HTML interactif et en profil JSON, avec ses commandes, ses sorties et ses options."
---

**Tabalyst Report** analyse un fichier CSV, JSON, JSONL ou Excel et produit un rapport HTML
interactif et autonome, avec un profil JSON de la même analyse. Il lit le fichier une fois, en
flux, sur votre ordinateur.

```console
tabalyst report customers.csv
```

Cette commande crée `customers.html` (le rapport), `customers.json` (le profil) et
`executions.json` (l’historique des exécutions) à côté de la source. Vos données ne sont jamais
modifiées ni envoyées ailleurs.

## Les commandes en un coup d’œil

| Cas d’usage | Commande | Destination |
| --- | --- | --- |
| Un fichier, nom automatique | `tabalyst report data.csv` | `data.html` à côté de la source |
| Un fichier, nom choisi | `tabalyst report data.csv -o report.html` | Le fichier `report.html` |
| Plusieurs fichiers, noms automatiques | `tabalyst report *.csv` | À côté de chaque source |
| Plusieurs fichiers, un seul dossier | `tabalyst report *.csv -d reports/` | Le dossier `reports/` |
| Un fichier JSON | `tabalyst report data.json` | `data.report.html` à côté de la source |
| Un fichier JSONL | `tabalyst report events.jsonl` | `events.report.html` à côté de la source |
| Un classeur Excel | `tabalyst report sales.xlsx` | `sales.report.html` à côté de la source |
| Une page par colonne, et les graphiques | `tabalyst report data.csv --details` | Le dossier `data/` à côté du rapport |
| À partir d’un document de scan | `tabalyst report --scan data.scan.json` | `data.html` à côté du scan |

## Ce que montre le rapport

- Les dimensions du jeu de données, les cellules manquantes, les doublons et les observations
  sur la qualité.
- Une famille et un type pour chaque colonne (identifiant, texte, date, booléen...), avec les
  preuves qui les appuient, et le type technique avec ses taux d’erreur.
- Un tableau de synthèse avec une ligne par colonne : son type, une phrase sur ses valeurs, la
  part de valeurs manquantes, ses erreurs et ses points à vérifier avec un aperçu de chacun, et
  ses détails ; au-dessus, les cartes des constats et des erreurs et points à vérifier.
- L’analyse des nombres, des dates et des longueurs de texte, la normalisation et la
  distribution des valeurs.
- Les valeurs distinctes, des exemples représentatifs, les formats de date et les sens détectés,
  comme les listes de valeurs, les adresses courriel, les numéros de téléphone et les codes
  postaux.
- La largeur des enregistrements CSV, les guillemets, l’encodage et le séparateur.
- Les constats classés en points à vérifier ou en remarques, avec chaque nombre indiqué comme
  exact, au moins, estimé ou échantillon.
- Les formes structurelles des colonnes de texte.
- Un échantillon borné de lignes brutes (début, lignes tirées et fin), alors que tous les
  enregistrements sont analysés.

Le rapport repose sur [Tabalyst Scan](../scan/files.md). Les valeurs des champs sensibles, comme
les adresses courriel, sont affichées par défaut ; les
[réglages d’exposition](../reference/configuration.md#valeurs-sensibles-et-échantillonnage) les
masquent ou les cachent. Les dates ambiguës restent ambiguës : le rapport montre les indices
sans les appliquer. Le HTML fonctionne sans connexion réseau ni CDN ; seules les
[pages de graphiques](charts.md) de `--details` chargent une bibliothèque de graphiques depuis
un CDN.

## Langue des pages

Les pages sont écrites en anglais par défaut. `--language fr` écrit en français le rapport, ses
pages `--details` et les pages [Insights](../insights/index.md) :

```console
tabalyst report customers.csv --language fr
```

Seuls les mots des pages changent. Les valeurs, les noms de colonnes, les codes et le profil
JSON restent tels quels, donc un même fichier donne le même profil dans toutes les langues. Le
réglage `report.language` (voir
[Réglages du rapport](../reference/configuration.md#réglages-du-rapport)) fixe la langue pour toutes
les exécutions, et l’option l’emporte sur lui. Voir
[`tabalyst report`](../reference/cli/report.md#options-pour-tous-les-formats).

## Pages

- [Lire le rapport](read-report.md) : interpréter chaque section du HTML, ses tableaux, ses
  indicateurs et ses limites.
- [Pages de graphiques](charts.md) : les graphiques interactifs que `--details` écrit à côté du
  rapport (`charts-missing.html` et `charts-relationships.html`).
- [Catalogue des constats](findings.md) : chaque constat (erreur, point à vérifier ou
  information), avec son code, ce qu’il compte, son détail et ses limites.
- [Types et formes](../reference/types-and-patterns/index.md) : les types et les détecteurs
  communs, avec un [catalogue des formes](../reference/types-and-patterns/patterns.md).
- [Créer votre premier rapport](../get-started/first-report.md) : un tutoriel de cinq minutes
  sur un petit fichier CSV.
- [Rapports de fichiers CSV](csv.md) : noms, lots, protections et options.
- [Rapports de fichiers JSON et JSONL](json.md) : sources JSON et JSONL, une collection
  d’enregistrements par rapport.
- [Rapports de classeurs Excel](excel.md) : sources `.xlsx` et `.xlsm`, un tableau par rapport.
- [Profil JSON](json-profile.md) : la structure du fichier `.json` généré, et son
  [journal des modifications](profile-changelog.md).
- [Historique des exécutions](../reference/history.md) : le fichier `executions.json`.
- [Configuration](../reference/configuration.md) : adapter l’analyse et la présentation.
