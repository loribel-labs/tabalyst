---
title: "API Python : Inspect"
description: "Les fonctions Python qui inspectent un fichier JSON, JSONL ou Excel - inspect et generate_inspections - avec leurs paramètres, leurs valeurs de retour et des exemples."
---

`tabalyst.inspect()` inspecte une source et `tabalyst.generate_inspections()` plusieurs. Chacune
écrit le fichier Inspect visible, `<source>-inspect.json`, à côté de sa source. La commande est
[`tabalyst inspect`](../cli/inspect.md) ; le fichier est décrit dans le
[format d’Inspect](../../inspect/format.md).

```python
import tabalyst

inspection = tabalyst.inspect("orders.json")
inspections = tabalyst.generate_inspections(["data/*.json", "logs/*.jsonl"])
workbook = tabalyst.inspect("sales.xlsx")
print(inspection.document.detection.selection.path)
```

## tabalyst.inspect()

```python
tabalyst.inspect(
    source,
    *,
    config_path=None,
    reset_config=False,
    force=False,
    on_progress=None,
)
```

Renvoie un `InspectResult` avec `source`, `path` (le fichier Inspect écrit) et `document` (son
contenu, y compris `detection`, `warnings` et `config`). Lève l’erreur de l’inspection.

- `source` : un fichier JSON, JSONL, NDJSON ou Excel (`.xlsx`, `.xlsm`).
- `config_path` : la section `scan` de ces fichiers amorce le `config` d’un nouveau fichier
  Inspect. Voir les [conventions](index.md#conventions).
- `reset_config` : remplacer le `config` d’un fichier Inspect existant par celui qui est
  détecté. Sans ce paramètre, un fichier existant garde son `config`.
- `force` : remplacer un fichier Inspect existant qui ne peut pas être gardé.
- `on_progress` : voir les [conventions](index.md#conventions).

## tabalyst.generate_inspections()

```python
tabalyst.generate_inspections(
    input_specs,
    *,
    config_path=None,
    reset_config=False,
    force=False,
    on_progress=None,
)
```

Renvoie un [résultat de lot](index.md#fonctions-de-lot) dont chaque réussite contient un
`InspectResult`. L’erreur d’une source est listée parmi les échecs, alors que `inspect()` la
lève. Les paramètres sont ceux de `inspect()`, avec `input_specs` pour les fichiers ou les
motifs non récursifs.

Une source avec plusieurs collections aussi plausibles les unes que les autres n’est pas un
échec : son `document.detection.selection.path` vaut `None` et son
`document.detection.selection.basis` vaut `"ambiguous"`. Choisissez-en une avec l’argument
`collections` de `generate_reports()` ou de `generate_scans()`.
