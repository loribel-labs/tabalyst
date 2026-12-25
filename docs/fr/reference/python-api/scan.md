---
title: "API Python : scans"
description: "Les fonctions Python qui scannent une source CSV, JSON, JSONL ou Excel - scan et generate_scans - avec leurs paramètres, leurs valeurs de retour et des exemples."
---

`tabalyst.scan()` scanne une source en mémoire et n’écrit rien. `tabalyst.generate_scans()`
scanne plusieurs sources et écrit leurs documents de scan. `tabalyst.plan_analyses()`,
`tabalyst.plan_document()` et `tabalyst.plan_second_pass()` planifient les analyses qu’un scan
pourrait encore recevoir, avec leur durée estimée et si leur lancement demanderait une
confirmation (voir [Planifier les analyses](../../scan/plan.md)). `tabalyst.generate_deep()`,
`tabalyst.prepare_deep()`, `tabalyst.execute_deep()` et `tabalyst.run_second_pass()` lancent la
seconde lecture d’un scan et ne posent jamais de question (voir
[Ajouter des histogrammes et des médianes exactes](../../scan/deep.md#api-python)). La commande
est [`tabalyst scan`](../cli/scan.md) ; le résultat est décrit dans le
[format du scan](../../scan/format.md).

```python
import tabalyst

scan = tabalyst.scan("orders.json")
scans = tabalyst.generate_scans(["data/*.json"], output_dir="scans")
sheet = tabalyst.scan(
    "sales.xlsx",
    config=tabalyst.ScanConfig(excel={"dataset_path": "$.Orders"}),
)
```

## tabalyst.scan()

Lit une source en entier et renvoie le résultat de son scan. La fonction ne lit pas de fichier
Inspect : choisissez la collection ou le tableau avec `config`.

```python
tabalyst.scan(
    source,
    *,
    config=None,
    registry=None,
    on_progress=None,
    on_record=None,
    workers=None,
    counters=False,
)
```

Renvoie un `tabalyst.ScanResult`.

- `source` : le fichier à scanner. Un fichier terminé par `.json` est lu comme JSON, `.jsonl` ou
  `.ndjson` comme JSONL, `.xlsx` ou `.xlsm` comme un classeur Excel, et tout autre comme CSV.
- `config` : un `tabalyst.ScanConfig` qui change les réglages, comme
  `ScanConfig(excel={"dataset_path": "$.Orders"})` pour un tableau ou
  `ScanConfig(json={"collections": ["$.customers[]"]})` pour des collections JSON. Voir
  [Configuration](../configuration.md).
- `workers` : nombre de processus qui analysent les valeurs ; `1` scanne dans ce processus. Par
  défaut, les grosses sources en utilisent un par processeur libre. Le résultat n’en dépend pas.
- `counters` : `True` ajoute `run.counters`, le travail des échantillonneurs (voir
  [Format du scan](../../scan/format.md#compteurs-dune-exécution)).
- `on_progress` : voir les [conventions](index.md#conventions).
- `registry`, `on_record` : usage avancé. `registry` remplace les détecteurs (et scanne dans ce
  processus) ; `on_record` reçoit chaque enregistrement analysé, dans l’ordre de lecture, et ne
  doit pas le modifier.

## tabalyst.generate_scans()

Scanne plusieurs sources et écrit un document de scan pour chacune. La fonction applique Inspect
aux sources JSON, JSONL et Excel, comme la commande.

```python
tabalyst.generate_scans(
    input_specs,
    *,
    output=None,
    output_dir=None,
    config_path=None,
    delimiter=None,
    encoding=None,
    collections=None,
    force=False,
    on_progress=None,
    workers=None,
    counters=False,
    project_storage=False,
    refresh=True,
    html=False,
)
```

Renvoie un [résultat de lot](index.md#fonctions-de-lot) dont les réussites contiennent le
`ScanResult` dans `result`. Une tâche réussie a aussi des `warnings`.

- `input_specs` : fichiers ou motifs non récursifs.
- `output` : nom du fichier de scan, terminé par `.json`, pour une seule source.
- `output_dir` : dossier de scans autonomes nommés `<stem>.scan.json`.
- `delimiter`, `encoding` : séparateur CSV et encodage du texte.
- `collections` : collections JSON en chemins absolus comme `["$.customers[]"]`, ou le seul
  tableau Excel comme `["$.Sales"]`.
- `project_storage` : `True` conserve les scans dans le stockage réutilisable de la commande,
  comme `tabalyst scan` sans `-o` ni `-d`, au lieu d’écrire des documents autonomes.
- `html` : écrire aussi la [page web de chaque scan](../../scan/files.md#la-page-web-dun-scan)
  à côté de son document, ou à côté de la source pour un scan du stockage. Une page qui ne peut
  pas être écrite est un avertissement dans `warnings`. Désactivé par défaut : seule la commande
  le demande.
- `refresh` : avec `project_storage`, `False` réutilise le scan conservé quand il est à jour
  pour la source, les réglages et la version, au lieu de scanner de nouveau. Une tâche réussie a
  alors `reused`.
- `config_path`, `force`, `on_progress` : voir les [conventions](index.md#conventions).
- `workers`, `counters` : comme pour `scan()`.

Une source dont la collection ou le tableau ne peut pas être décidé échoue seule avec une
`ConfigurationError` ; une option qu’une source ne peut pas utiliser est listée dans
`batch.plan.warnings`.
