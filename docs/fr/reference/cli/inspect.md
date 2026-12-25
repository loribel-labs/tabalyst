---
title: "CLI : tabalyst inspect"
description: "Toutes les options de tabalyst inspect et des exemples pour les fichiers JSON, JSONL et Excel, y compris les commandes report prêtes à lancer qu’il affiche quand plusieurs collections ou tableaux sont possibles."
---

```console
tabalyst inspect INPUT... [OPTIONS]
```

Lit une fois des fichiers JSON, JSONL, NDJSON ou Excel (`.xlsx`, `.xlsm`) et écrit un fichier
Inspect, `<source>-inspect.json`, à côté de chaque source. Le fichier liste les collections ou
les tableaux trouvés, dit lequel est sélectionné et pourquoi, et contient la section `config`
que vous pouvez modifier. Les fichiers CSV et les formats de tableur `.xls`, `.xlsb` et `.ods`
sont refusés avec le code de sortie `2`. Voir
[Inspecter des fichiers JSON](../../inspect/json.md) et
[Inspecter des classeurs Excel](../../inspect/excel.md).

## Options

| Option | Description |
| --- | --- |
| `INPUT...` | Un ou plusieurs fichiers JSON, JSONL, NDJSON ou Excel, ou motifs non récursifs (obligatoire) |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md) JSON dont la section `scan` amorce un nouveau fichier Inspect ; répétez l’option pour en fusionner plusieurs, dans l’ordre |
| `--reset-config` | Remplacer le `config` d’un fichier Inspect existant par celui qui est détecté |
| `-f`, `--force` | Remplacer un fichier Inspect existant qui ne peut pas être gardé |
| `-q`, `--quiet` | Ne pas afficher les messages de réussite ; les avertissements et les commandes à choisir restent |
| `-v`, `--verbose` | Lister toutes les collections, feuilles ou tableaux candidats, avec leur taille et la raison pour laquelle ils ne sont pas éligibles |
| `--no-progress` | Désactiver la ligne de progression |
| `--help` | Afficher les options et quitter |

Un fichier Inspect existant garde son `config` quand vous relancez l’inspection. Inspect n’a ni
`-o` ni `-d` : le fichier va toujours à côté de sa source.

## Exemples

### Un classeur avec un tableau évident

```console
tabalyst inspect sales.xlsx -v
```

```text
Inspect: D:\work\sales.xlsx-inspect.json
Selection: $.Orders (much larger than $.Regions)
Format: excel
Candidates: 3
  $.Orders (120 elements)
  $.Regions (5 elements)
  $.Notes (0 elements, no_header)
Warning [sales.xlsx]: $.Notes has no header row that Tabalyst can recognize.
```

`tabalyst report sales.xlsx` ne demande aucun choix.

### Plusieurs tableaux : les commandes à copier

```console
tabalyst inspect shop.xlsx
```

```text
Inspect: D:\work\shop.xlsx-inspect.json
Selection: none (several collections are equally plausible)
Warning [shop.xlsx]: 2 tables are equally plausible: $.Costs (40), $["Sales Q1"] (50). None was selected: set config.structure.dataset_path to the one to analyze.
Choose the table to analyze:
  tabalyst report shop.xlsx --collection Costs
  tabalyst report shop.xlsx --collection '$["Sales Q1"]'
Or report every table: tabalyst report shop.xlsx --all-collections
```

Copiez une ligne pour la lancer. La forme courte (`Costs`) est utilisée chaque fois que le nom
est simple, et le chemin entre guillemets sinon. Un fichier JSON fonctionne de la même façon :

```console
tabalyst inspect shop.json
```

```text
Choose the collection to analyze:
  tabalyst report shop.json --collection customers
  tabalyst report shop.json --collection orders
Or report every collection: tabalyst report shop.json --all-collections
```

### Plusieurs fichiers, autres réglages

```console
tabalyst inspect "exports/*.xlsx" "logs/*.jsonl"
tabalyst inspect shop.json --config settings.json
tabalyst inspect shop.json --reset-config
```

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Tous les fichiers Inspect ont été écrits, même quand aucune collection n’a pu être sélectionnée |
| `2` | Options invalides, source qu’Inspect ne lit pas, ou fichier Inspect invalide |
| `4` | Une source est absente, illisible ou invalide |
