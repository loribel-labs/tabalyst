---
title: "API Python : Dedup"
description: "Les fonctions Python qui trouvent les lignes exactement identiques de fichiers CSV - dedup_csv et generate_dedups - avec leurs paramètres, les résultats qu’elles renvoient, les erreurs qu’elles lèvent et des exemples."
---

`tabalyst.dedup_csv()` déduplique un fichier CSV et `tabalyst.generate_dedups()` plusieurs.
Dedup ne lit que les fichiers CSV, ne modifie jamais une source et ne pose jamais de question.
La commande est [`tabalyst dedup`](../cli/dedup.md) ; les règles sont dans
[Tabalyst Dedup](../../dedup/index.md).

```python
import tabalyst

result = tabalyst.dedup_csv("customers.csv")
print(result.status, [path.name for path in result.files])
print(result.report.records.extra_copies)

batch = tabalyst.generate_dedups(["*.csv"], output_dir="deduped")
for item in batch.results:
    print(item.source.name, item.status)
```

## tabalyst.dedup_csv()

```python
tabalyst.dedup_csv(
    source,
    *,
    output_dir=None,
    max_rows=None,
    delimiter=None,
    encoding=None,
    config_path=None,
    memory_budget_mb=None,
    temp_dir=None,
    force=False,
    verify_content=False,
    on_progress=None,
)
```

Déduplique un fichier et renvoie un `tabalyst.DedupResult`. `source` est un chemin, jamais un
motif : un nom avec des crochets est un fichier, et un nom dérivé comme `customers.unique.csv`
donné ici est traité. La fonction n’écrit jamais de compte rendu de lot.

- `output_dir` : le dossier des sorties ; par défaut celui de la source.
- `max_rows` : le plus grand nombre d’enregistrements de données, 10 000 000 par défaut.
- `delimiter`, `encoding` : comment le fichier CSV est lu et écrit. Par défaut, la
  [configuration](../configuration.md#réglages-de-dedup) décide, puis une virgule et `auto` :
  UTF-8, UTF-16 après son indicateur d’ordre des octets, ou sinon `cp1252`, détecté d’après les
  4 premiers Mio de chaque fichier. Le compte rendu nomme l’encodage utilisé.
- `config_path` : un fichier de configuration JSON ou une suite de fichiers.
- `memory_budget_mb` : le budget de mémoire en Mio avant que les lignes passent sur disque, 512
  par défaut.
- `temp_dir` : le dossier du stockage temporaire du passage sur disque.
- `force` : traiter le fichier même s’il l’est déjà, et remplacer les fichiers de sortie que
  Dedup n’a pas écrits. Une source n’est jamais remplacée.
- `verify_content` : décider d’après le SHA-256 de la source et des sorties. Lève
  `tabalyst.ConfigurationError` avec `force=True`.
- `on_progress` : une fonction qui reçoit un événement de progression pour chaque phase.

Les arguments explicites l’emportent sur les fichiers de configuration, qui l’emportent sur les
valeurs par défaut. Tous les paramètres sauf `source` se donnent par leur nom.

### DedupResult

| Membre | Contenu |
| --- | --- |
| `source` | Le chemin de la source |
| `status` | `"DONE"`, `"SKIPPED"` ou `"FAILED"` |
| `reason` | `"already_processed"` pour `SKIPPED` ; la raison de l’échec pour `FAILED` ; sinon `None` |
| `files` | Un tuple des fichiers CSV créés par cet appel, vide pour `SKIPPED` et pour une source sans doublon |
| `report` | Le compte rendu qui vient d’être écrit, ou celui qui existait déjà pour `SKIPPED` : un modèle de compte rendu complet ou d’échec, ou `None` |
| `report_path` | Le chemin de `<stem>.dedup.json`, ou `None` quand aucun n’a été écrit ni lu |
| `verification` | `"metadata"` ou `"digest"` pour `SKIPPED`, sinon `None` |
| `error` | La `TabalystError` d’une source `FAILED`, sinon `None` |
| `duration_seconds` | Le temps passé sur la source |

Les modèles de comptes rendus ont les membres du [compte rendu JSON](../../dedup/format.md) :
`result.report.records.total`, `result.report.outputs.csv_files_created` et ainsi de suite.

`dedup_csv()` lève l’erreur d’une source en échec après avoir écrit son compte rendu d’échec
quand c’était possible. Elle lève `tabalyst.ConfigurationError` pour une option invalide,
`tabalyst.InputError` pour un problème de source (absente, CSV invalide, limite de lignes,
source qui a changé) et `tabalyst.ReportError` pour un problème de stockage ou de sortie, y
compris un fichier qui porte un nom de sortie et que Dedup n’a pas écrit.

```python
try:
    result = tabalyst.dedup_csv("customers.csv", max_rows=1000)
except tabalyst.InputError as error:
    print(error)
```

## tabalyst.generate_dedups()

```python
tabalyst.generate_dedups(
    input_specs,
    *,
    output_dir=None,
    max_rows=None,
    delimiter=None,
    encoding=None,
    config_path=None,
    memory_budget_mb=None,
    temp_dir=None,
    force=False,
    verify_content=False,
    on_progress=None,
)
```

Planifie et lance un lot et renvoie un `tabalyst.BatchDedupResult`. `input_specs` est une liste
de fichiers et de motifs non récursifs, comme pour la ligne de commande. Les autres paramètres
sont ceux de `dedup_csv()`. Les fichiers dérivés trouvés par un motif sont sautés, une source
inchangée et déjà traitée n’est pas relue, et une source qui échoue n’arrête pas les autres :
elle est dans `failures`.

`dedup.summary.json` est écrit sauf quand la seule entrée est un fichier sans caractère
générique. Un lot refusé en entier (une option invalide, une sortie en collision avec une source
ou avec une autre sortie, un fichier qui porte un nom de sortie et que Dedup n’a pas écrit) lève
une erreur avant tout travail.

### BatchDedupResult

| Membre | Contenu |
| --- | --- |
| `plan` | Le plan ; `plan.eligible` liste les sources et `plan.excluded` les fichiers sautés |
| `results` | Un `DedupResult` par source éligible, dans l’ordre, `DONE`, `SKIPPED` ou `FAILED` |
| `failures` | Les résultats `FAILED`, chacun avec son `error` |
| `batch_report` | Le chemin de `dedup.summary.json`, ou `None` quand aucun n’a été écrit |
| `batch_report_error` | La `ReportError` quand le compte rendu de lot n’a pas pu être écrit |
| `excluded` | Les fichiers trouvés et sautés, chacun sous la forme d’une paire `(path, reason)`, avec une raison comme `derived_csv` |
| `succeeded` | `True` quand aucune source n’a échoué et que le compte rendu de lot, s’il y en a un, a été écrit |
| `duration_seconds` | La durée du lot |

Les fichiers sautés ne sont pas des entrées de `results` : ils n’ont pas de résultat propre. Si
le compte rendu de lot ne peut pas être écrit, les résultats sont quand même renvoyés.

```python
batch = tabalyst.generate_dedups(["data/*.csv"], output_dir="deduped")
for failure in batch.failures:
    print(failure.source, failure.reason, failure.error)
for path, reason in batch.excluded:
    print(path.name, reason)
```

Il y a ici une petite différence avec les autres fonctions `generate_*` : le résultat d’un lot
de Dedup a `results` au lieu de `successes`, puisqu’une source sautée n’est ni une réussite ni
un échec.

## Progression

`on_progress` reçoit des événements dont `stage` vaut `"Dedup"`, avec la phase, la position de
la source dans le lot et les octets lus. Les événements ne contiennent ni cellule ni chemin.

```python
def show(event):
    print(event.stage, event.phase, event.detail)

tabalyst.dedup_csv("customers.csv", on_progress=show)
```

## Pages liées

- [API Python](index.md), pour les conventions communes à toutes les fonctions.
- [Format des comptes rendus de Dedup](../../dedup/format.md).
- [Configuration](../configuration.md#réglages-de-dedup).
