---
title: "API Python"
description: "Les fonctions Python publiques de Tabalyst pour les rapports, Insights, les scans, Inspect, l’échantillonnage et la déduplication, avec leurs conventions communes - résultats de lot, erreurs, fichiers de configuration et fonctions de progression."
---

Tout ce que fait la ligne de commande est disponible depuis Python. Importez `tabalyst` et
appelez les fonctions décrites dans les pages ci-dessous. Les noms qui ne sont pas documentés
ici sont internes et peuvent changer sans préavis pendant la bêta.

```python
import tabalyst

batch = tabalyst.generate_reports(["*.csv"], output_dir="reports")
```

## Fonctions selon la tâche

| Pour faire ceci | Utilisez | Page |
| --- | --- | --- |
| Écrire le rapport et le profil d’un fichier CSV | `tabalyst.analyze()` | [API Python : rapports](report.md) |
| Écrire les rapports de fichiers CSV, JSON, JSONL ou Excel | `tabalyst.generate_reports()` | [API Python : rapports](report.md) |
| Écrire les pages de Tabalyst Insights | `tabalyst.generate_insights()` | [API Python : Insights](insights.md) |
| Obtenir un profil ou son HTML sans écrire de fichier | `tabalyst.analyze_csv()`, `tabalyst.analyze_scan()`, `tabalyst.render_report()` | [API Python : rapports](report.md) |
| Scanner une source en mémoire | `tabalyst.scan()` | [API Python : scans](scan.md) |
| Écrire des documents de scan | `tabalyst.generate_scans()` | [API Python : scans](scan.md) |
| Trouver comment lire un fichier JSON, JSONL ou Excel | `tabalyst.inspect()`, `tabalyst.generate_inspections()` | [API Python : Inspect](inspect.md) |
| Écrire un fichier CSV plus petit | `tabalyst.sample_csv()`, `tabalyst.generate_samples()` | [API Python : échantillonnage](sample.md) |
| Retirer les lignes exactement identiques de fichiers CSV | `tabalyst.dedup_csv()`, `tabalyst.generate_dedups()` | [API Python : Dedup](dedup.md) |
| Générer des jeux de données synthétiques et des bancs d’essai de référence | `tabalyst.build_generate_plan()`, `tabalyst.generate_datasets()`, `tabalyst.list_available_anomaly_profiles()` | [API Python : Generate](generate.md) |

## Conventions

### Fonctions de lot

Les fonctions `generate_*` prennent `input_specs`, une liste de fichiers et de motifs non
récursifs, comme la ligne de commande, et traitent tout le lot. Elles renvoient un résultat de
lot avec les quatre mêmes membres :

- `plan` : les tâches prévues, et `plan.warnings`, un tuple de paires `(source, phrase)` sur ce
  que la planification a laissé de côté, comme une option qu’une source ne peut pas utiliser.
- `successes` : une entrée par source traitée, avec son `job` et son `result`.
- `failures` : une entrée par source en échec, avec son `job` et son `error`. Une source en
  échec n’arrête pas les autres.
- `succeeded` : `True` quand il n’y a aucun échec.

Le lot entier est refusé avant tout travail quand une sortie n’est pas sûre, comme deux sources
qui donnent le même fichier ou une sortie qui remplacerait une source.

```python
batch = tabalyst.generate_reports(["data/*.csv"], output_dir="reports")
for failure in batch.failures:
    print(failure.job.source, failure.error)
```

### Erreurs

Les échecs prévus dérivent de `tabalyst.TabalystError` : `ConfigurationError` (options ou
configuration invalides, ou collection à choisir), `InputError` (source absente, illisible ou
invalide) et `ReportError` (fichier qui ne peut pas être construit ou écrit). Une source dont la
collection doit être choisie lève une `ConfigurationError`, comme le code de sortie `2` en ligne
de commande. Les fonctions pour une seule source lèvent l’erreur ; les fonctions de lot la
listent parmi les échecs.

### Fichiers existants

Les sorties qui existent déjà ne sont jamais remplacées en silence. Passez `force=True` quand le
remplacement est voulu. Une source n’est jamais remplacée.

### Fichiers de configuration

`config_path` est un [fichier de configuration](../configuration.md) JSON ou une suite de
fichiers fusionnés dans l’ordre. Les arguments explicites l’emportent sur les fichiers, qui
l’emportent sur les valeurs par défaut.

### Progression

`on_progress` est une fonction qui reçoit un événement de progression pour chaque phase de
chaque source. Elle est facultative, et c’est ce que la ligne de commande utilise pour afficher
sa ligne de progression.

## Pages liées

- [Ligne de commande (CLI)](../cli/index.md), pour les mêmes opérations sous forme de commandes.
- [Configuration](../configuration.md), pour les fichiers que lit `config_path` et les réglages
  de `ScanConfig`.
- [Scanner des fichiers CSV et JSON](../../scan/files.md) et
  [Inspecter des fichiers JSON et JSONL](../../inspect/json.md).
