---
title: "Documentation de Tabalyst"
description: "Documentation de Tabalyst 0.8.7, la boîte à outils open source pour les rapports, Insights, les scans, les échantillons, Dedup, Compare et les données synthétiques."
---

Tabalyst est une boîte à outils open source, locale d’abord, pour comprendre des données
structurées inconnues. Installez-la une fois et utilisez ses outils en ligne de commande ou
depuis Python :

- **[Tabalyst Report](report/index.md)** transforme un fichier CSV, JSON, JSONL ou Excel en
  rapport HTML interactif et en profil JSON.
- **[Tabalyst Insights](insights/index.md)** écrit une page avec toutes les colonnes d’un
  fichier et une page pour chaque colonne.
- **[Tabalyst Scan](scan/index.md)** décrit chaque champ d’un fichier dans un seul document JSON.
- **[Tabalyst Inspect](inspect/index.md)** trouve comment lire un fichier JSON, JSONL ou Excel.
- **[Tabalyst Sample](sample/index.md)** échantillonne des fichiers CSV pour créer des jeux de
  données plus petits.
- **[Tabalyst Dedup](dedup/index.md)** trouve les lignes en double exactes des fichiers CSV et
  écrit les lignes uniques, les lignes répétées et toutes leurs copies dans de nouveaux fichiers
  CSV.
- **[Tabalyst Compare](compare/index.md)** compte ce qui a changé entre deux versions d’un fichier
  CSV (première version).
- **[Tabalyst Generate](generate/index.md)** crée des jeux de données CSV synthétiques.

```console
pip install --upgrade tabalyst
tabalyst report customers.csv
```

Cette commande crée `customers.html` (le rapport), `customers.json` (le profil) et
`executions.json` (l’historique des exécutions) à côté du fichier CSV. Tout s’exécute sur votre
ordinateur : aucune donnée n’est envoyée ailleurs. Pour un rapport en français, ajoutez
`--language fr`.

Tabalyst est en bêta et change souvent : relancez la première commande avant chaque nouveau
test. Les commandes et les formats JSON peuvent encore changer d’une version à l’autre. Cette
documentation décrit la dernière version publiée sur PyPI.

## Que voulez-vous faire ?

| Objectif | Page |
| --- | --- |
| Installer ou mettre à jour Tabalyst | [Installer Tabalyst](get-started/install.md) |
| Essayer pas à pas | [Créer votre premier rapport](get-started/first-report.md) |
| Voir un rapport terminé | [Exemples et démos](get-started/examples.md) |
| Créer le rapport d’un ou de plusieurs fichiers CSV | [Rapports de fichiers CSV](report/csv.md) |
| Créer le rapport d’un fichier JSON ou JSONL | [Rapports de fichiers JSON et JSONL](report/json.md) |
| Créer le rapport d’un classeur Excel | [Rapports de classeurs Excel](report/excel.md) |
| Explorer les colonnes d’un fichier, une page à la fois | [Tabalyst Insights](insights/index.md) |
| Choisir le tableau d’un fichier JSON à analyser | [Inspecter des fichiers JSON et JSONL](inspect/json.md) |
| Choisir la feuille ou le tableau d’un classeur à analyser | [Inspecter des classeurs Excel](inspect/excel.md) |
| Décrire chaque champ d’un fichier en JSON | [Scanner des fichiers CSV et JSON](scan/files.md) |
| Réduire un grand fichier CSV | [Échantillonner des fichiers CSV](sample/index.md) |
| Retirer ou lister les lignes en double exactes d’un fichier CSV | [Tabalyst Dedup](dedup/index.md) |
| Voir ce qui a changé entre deux versions d’un fichier CSV | [Tabalyst Compare](compare/index.md) |
| Créer des données CSV synthétiques | [Tabalyst Generate](generate/index.md) |
| Changer le séparateur, l’encodage ou la détection | [Configuration](reference/configuration.md) |
| Trouver une commande ou une option | [Ligne de commande (CLI)](reference/cli/index.md) |
| Utiliser Tabalyst depuis Python | [API Python](reference/python-api/index.md) |
| Lire un fichier JSON généré dans un script | [Profil JSON](report/json-profile.md), [format du scan](scan/format.md), [format d’Inspect](inspect/format.md) |
| Savoir ce qui n’est pas encore pris en charge | [Limites connues](about/limitations.md) |

## Sections

- **Vue d’ensemble** : cette page.
- **[Bien commencer](get-started/index.md)** : l’[installation](get-started/install.md), le
  [premier rapport](get-started/first-report.md) et les
  [exemples et démos](get-started/examples.md).
- **Tabalyst Report** : la [vue d’ensemble](report/index.md), les guides [CSV](report/csv.md),
  [JSON](report/json.md) et [Excel](report/excel.md), le [profil JSON](report/json-profile.md)
  et son [journal des modifications](report/profile-changelog.md).
- **[Tabalyst Insights](insights/index.md)** : la page principale, les pages de colonne et les
  [options de la CLI](reference/cli/insights.md).
- **Tabalyst Inspect** : la [vue d’ensemble](inspect/index.md), les guides
  [JSON](inspect/json.md) et [Excel](inspect/excel.md), le [format d’Inspect](inspect/format.md)
  et son [journal des modifications](inspect/format-changelog.md).
- **Tabalyst Scan** : la [vue d’ensemble](scan/index.md), le [guide](scan/files.md), le
  [format du scan](scan/format.md), son [journal des modifications](scan/format-changelog.md) et
  les [caches de requêtes](scan/cache.md).
- **Tabalyst Sample** : [Échantillonner des fichiers CSV](sample/index.md).
- **Tabalyst Dedup** : la [vue d’ensemble](dedup/index.md), les
  [lots et les fichiers déjà traités](dedup/batch.md),
  [l’exactitude, la mémoire et les limites](dedup/limits.md), le
  [format du rapport](dedup/format.md) et son
  [journal des modifications](dedup/format-changelog.md).
- **Tabalyst Compare** : la [vue d’ensemble](compare/index.md) et les
  [options de la CLI](reference/cli/compare.md).
- **Tabalyst Generate** : la [vue d’ensemble et les exemples](generate/index.md) et les
  [options de la CLI](reference/cli/generate.md).
- **[Référence](reference/index.md)** : la [ligne de commande](reference/cli/index.md),
  l’[API Python](reference/python-api/index.md), la [configuration](reference/configuration.md),
  l’[historique des exécutions](reference/history.md) et le [glossaire](reference/glossary.md).
- **[À propos de Tabalyst](about/index.md)** : les [concepts](about/concepts.md), les
  [limites connues](about/limitations.md), les [notes de version](about/releases.md) et
  [contribuer et signaler un problème](about/contributing.md).

## Pour les assistants IA

Pour être aidé par un assistant IA, collez ce prompt dans un chat capable de lire des pages web :

```text
Lis la documentation complète de Tabalyst à l'adresse
https://docs.tabalyst.com/fr/llms-full.txt, puis aide-moi à bien utiliser
Tabalyst. Demande-moi à quoi ressemblent mes données et ce que je veux en
apprendre, puis propose les bonnes commandes et options. Appuie tes réponses
uniquement sur cette documentation.
```

Si l’assistant ne peut pas ouvrir de liens, collez plutôt le contenu du fichier.

Ce site publie une version en texte brut de ses pages :

- [llms.txt](https://docs.tabalyst.com/fr/llms.txt) liste toutes les pages, avec une description
  d’une ligne.
- [llms-full.txt](https://docs.tabalyst.com/fr/llms-full.txt) contient toute la documentation en
  un seul fichier.
- Chaque page existe aussi en Markdown : ajoutez `.md` à son URL, par exemple
  [report.md](https://docs.tabalyst.com/fr/report.md).

Le site tabalyst.com est aussi disponible en français :
[tabalyst.com/fr/](https://tabalyst.com/fr/).
