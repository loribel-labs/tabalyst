---
title: "Tabalyst Inspect"
description: "Vue d’ensemble de Tabalyst Inspect, l’outil qui trouve quel tableau d’un fichier JSON, JSONL ou NDJSON, ou quelle feuille ou quel tableau d’un classeur Excel, contient les enregistrements, et qui écrit un fichier Inspect modifiable."
---

Un fichier JSON peut contenir plusieurs tableaux, et un classeur Excel plusieurs feuilles.
**Tabalyst Inspect** lit une fois un fichier JSON, JSONL, NDJSON ou Excel (`.xlsx`, `.xlsm`),
trouve quel tableau ou quelle feuille contient les enregistrements et écrit sa réponse dans
`<source>-inspect.json`, à côté de la source :

```console
tabalyst inspect orders.json
tabalyst inspect sales.xlsx
```

```text
Inspect: orders.json-inspect.json
Selection: $.customers[] (the only eligible collection)
```

La section `config` de ce fichier contient les règles que `tabalyst scan` et `tabalyst report`
appliquent à la source : la collection, l’aplatissement des objets imbriqués, le mode des
tableaux et la politique d’erreurs. Modifiez-la, puis lancez le scan ou le rapport comme
d’habitude. Inspect est facultatif : `scan` et `report` inspectent eux-mêmes un fichier JSON qui
n’a pas de fichier Inspect, et s’arrêtent avec le code de sortie `2` quand plusieurs tableaux
sont également plausibles. Inspect lit les fichiers JSON, JSONL et Excel ; les fichiers CSV sont
refusés.

## Pages

- [Inspecter des fichiers JSON et JSONL](json.md) : détection, règle de sélection, modification
  de `config`, fichiers JSONL et messages.
- [Inspecter des classeurs Excel](excel.md) : feuilles et tableaux nommés, ligne d’en-tête,
  sélection, modification de `config` et messages.
- [Format d’Inspect](format.md) : la structure du fichier Inspect, et son
  [journal des modifications](format-changelog.md).
- [Rapports de fichiers JSON et JSONL](../report/json.md) et
  [Scanner des fichiers CSV et JSON](../scan/files.md) : les outils qui appliquent le fichier
  Inspect.
