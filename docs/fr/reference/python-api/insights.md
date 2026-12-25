---
title: "API Python : Insights"
description: "La fonction Python generate_insights, qui écrit les pages de Tabalyst Insights pour des fichiers CSV, JSON, JSONL ou Excel, avec ses paramètres, la confirmation de la seconde lecture et un exemple."
---

`tabalyst.generate_insights()` écrit les pages de [Tabalyst Insights](../../insights/index.md)
pour n’importe quel nombre de fichiers CSV, JSON, JSONL ou Excel. La commande est
[`tabalyst insights`](../cli/insights.md).

```python
import tabalyst

batch = tabalyst.generate_insights(["customers.csv"])
batch = tabalyst.generate_insights(["data/*.csv"], output_dir="insights")
```

## tabalyst.generate_insights()

Planifie et écrit, pour chaque source, la page principale `<name>.insights.html`, son profil
`<name>.insights.json` et une page par colonne dans `<name>.insights/`, avec un historique
`executions.json` dans le même dossier.

```python
tabalyst.generate_insights(
    input_specs,
    *,
    output=None,
    output_dir=None,
    separator=None,
    encoding=None,
    collections=None,
    config_path=None,
    force=False,
    on_progress=None,
    from_scan=False,
    workers=None,
    all_collections=False,
    confirmed=False,
    confirm=None,
    dedup_report=None,
    language=None,
)
```

Les paramètres ont le même sens que pour
[`generate_reports()`](report.md#tabalystgenerate_reports). Renvoie le même
[résultat de lot](index.md#fonctions-de-lot) : chaque réussite contient le profil sous forme de
dictionnaire dans `result`, celui qu’écrit `generate_reports(deep=True)`.

`language` est la langue des pages, `"en"` ou `"fr"` ; `None` lit le
[réglage](../configuration.md#réglages-du-rapport) `report.language`. Le profil est le même dans
toutes les langues.

La seconde lecture est toujours lancée. Quand elle est coûteuse, rien ne commence avant sa
confirmation, une seule fois pour tout le lot : `confirmed=True` la donne, sinon `confirm` est
appelée avec l’estimation et dit s’il faut continuer, et sans l’un ni l’autre la fonction lève
`ConfirmationRequired` une fois les sources scannées. La fonction ne pose jamais de question.

Une configuration qui règle `deep.mode` à `off` lève `ConfigurationError`.

```python
import tabalyst

batch = tabalyst.generate_insights(["big.csv"], confirmed=True)
for success in batch.successes:
    print(success.job.output)
```
