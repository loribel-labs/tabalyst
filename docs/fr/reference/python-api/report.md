---
title: "API Python : rapports"
description: "Les fonctions Python qui écrivent ou construisent les rapports de fichiers CSV, JSON et Excel : paramètres, valeurs de retour et exemples."
---

Les rapports sont écrits par `tabalyst.analyze()` pour un fichier CSV et par
`tabalyst.generate_reports()` pour n’importe quel nombre de fichiers CSV, JSON, JSONL ou Excel.
`analyze_csv()`, `analyze_scan()` et `render_report()` construisent un profil ou son HTML sans
écrire de fichier. La commande est [`tabalyst report`](../cli/report.md).

```python
import tabalyst

result = tabalyst.analyze("customers.csv", "customers.html", separator=";")
batch = tabalyst.generate_reports(["data/*.csv"], output_dir="reports")
batch = tabalyst.generate_reports(["shop.xlsx"], collections=["$.Costs"])
batch = tabalyst.generate_reports(["shop.xlsx"], all_collections=True)
batch = tabalyst.generate_reports(["scans/*.scan.json"], from_scan=True)
```

## tabalyst.generate_reports()

Planifie et écrit les rapports de plusieurs sources : un rapport HTML et un profil JSON pour
chacune, avec un historique `executions.json` dans le même dossier.

```python
tabalyst.generate_reports(
    input_specs,
    *,
    output=None,
    output_dir=None,
    separator=None,
    encoding=None,
    collections=None,
    config_path=None,
    force=False,
    details=False,
    on_progress=None,
    from_scan=False,
    workers=None,
    all_collections=False,
    deep=False,
    confirmed=False,
    confirm=None,
    dedup_report=None,
    language=None,
)
```

Renvoie un [résultat de lot](index.md#fonctions-de-lot) dont les réussites contiennent le profil
sous forme de dictionnaire dans `result`. Une tâche réussie a aussi des `warnings`.

- `input_specs` : fichiers ou motifs non récursifs, ou documents de scan avec `from_scan=True`.
- `output` : nom du fichier HTML pour une seule source ; le profil prend le même nom avec
  `.json`. Pas avec `output_dir` ni `all_collections`.
- `output_dir` : dossier des rapports, nommés d’après leurs sources. Obligatoire avec
  `all_collections` quand il y a plusieurs sources.
- `separator`, `encoding` : séparateur CSV et encodage du texte, à la place de ceux qui sont
  détectés. Pas avec `from_scan`.
- `collections` : ce qu’il faut analyser dans un fichier JSON ou un classeur, en chemins
  absolus : des tableaux comme `["$.customers[]"]` pour JSON, un seul tableau comme
  `["$.Sales"]` ou `["$.Sales.Orders"]` pour Excel. L’emporte sur le fichier Inspect et sur la
  configuration. Pas avec `from_scan` ni `all_collections`.
- `all_collections` : `True` crée un rapport par collection visible de chaque fichier JSON ou
  classeur, sous le nom `<stem>.<collection-slug>.html`. Voir
  [Rapports de classeurs Excel](../../report/excel.md#tous-les-tableaux-dun-classeur).
- `config_path`, `force`, `on_progress` : voir les [conventions](index.md#conventions).
- `details` : écrire aussi une page HTML par colonne et les
  [pages de graphiques](../../report/charts.md). Force la seconde lecture, comme `deep`, et est
  une erreur quand `deep.mode` vaut `off`.
- `from_scan` : les sources sont des documents de scan écrits par `tabalyst scan` ; les rapports
  sont construits sans relire les sources. Pas avec `separator`, `encoding`, `collections`,
  `all_collections` ni `workers`.
- `workers` : nombre de processus d’analyse ; `1` pour un seul. Les fichiers de 16 Mio ou plus
  en utilisent par défaut un par processeur libre.
- `deep` : `True` force la [seconde lecture](../../scan/deep.md). Sinon, le planificateur ajoute
  les analyses utiles et peu coûteuses, et `deep.mode` de la configuration peut la désactiver
  (`off`) ou la forcer (`force`). Le profil contient ce qu’elle a fait sous `analyses`. Avec
  `from_scan`, aucune source n’est lue sauf si `deep` est vrai.
- `dedup_report` : un [compte rendu de Dedup](../../dedup/format.md) pour une seule source CSV,
  ou un dossier qui contient un `<stem>.dedup.json` pour chacune. Quand il correspond au scan, il
  prouve quels identifiants répétés viennent de lignes copiées. Il remplace le réglage
  `report.dedup_report`. Par défaut, un `<stem>.dedup.json` à côté de la source est essayé. Un
  chemin qui n’existe pas est une erreur.
- `language` : langue des pages, `"en"` ou `"fr"` ; `None` lit le
  [réglage](../configuration.md#réglages-du-rapport) `report.language` (`en` par défaut). Le profil
  est le même dans toutes les langues. Une langue inconnue lève `ConfigurationError` avant la
  lecture du premier fichier.
- `confirmed`, `confirm` : une seconde lecture forcée qui peut prendre deux minutes, ou qui
  dépasse ce que le planificateur choisit de lui-même, ne commence pas sans confirmation,
  demandée une seule fois pour tout le lot. `confirmed=True` dit qu’elle a été donnée ;
  `confirm` est une fonction qui reçoit la confirmation (`required`, `reasons`, `estimate`) et
  renvoie `True` pour continuer. Sans l’un ni l’autre, `tabalyst.ConfirmationRequired` est levée
  une fois les sources scannées et avant toute relecture. La fonction ne pose jamais de
  question.

Une option qu’une source ne peut pas utiliser est ignorée et listée dans `batch.plan.warnings` :

```python
batch = tabalyst.generate_reports(["sales.xlsx"], separator=";")
for source, notice in batch.plan.warnings:
    print(source, notice)
# sales.xlsx --delimiter is ignored: sales.xlsx is not a CSV file.
```

## tabalyst.analyze()

Analyse un fichier CSV, écrit son rapport, le profil JSON à côté et l’historique des exécutions,
et renvoie le profil sous forme de dictionnaire.

```python
tabalyst.analyze(
    csv_path,
    report_path,
    separator=None,
    encoding=None,
    config_path=None,
    force=False,
    details=False,
    deep=False,
    confirmed=False,
    dedup_report=None,
    language=None,
)
```

- `csv_path` : le fichier CSV.
- `report_path` : nom du fichier HTML, terminé par `.html` ; le profil est écrit à côté avec
  l’extension `.json`.
- `separator`, `encoding` : remplacent le séparateur et l’encodage du texte.
- `config_path`, `force` : voir les [conventions](index.md#conventions).
- `details` : écrire aussi une page HTML par colonne et les
  [pages de graphiques](../../report/charts.md). Force la seconde lecture, comme `deep`, et est
  une erreur quand `deep.mode` vaut `off`.
- `deep`, `confirmed`, `dedup_report`, `language` : comme pour `generate_reports()`.

Lève l’erreur de l’analyse, comme une sortie qui existe déjà sans `force`, ou
`tabalyst.ConfirmationRequired` pour une seconde lecture forcée et coûteuse que `confirmed` n’a
pas permise.

## tabalyst.analyze_csv()

Scanne un fichier et construit son profil sans rien écrire.

```python
tabalyst.analyze_csv(path, config=None, on_progress=None, workers=None)
```

Renvoie un modèle `ReportProfile` : le [profil JSON](../../report/json-profile.md) sous forme
d’objet Python. La base du scan est à sa racine (`profile.datasets` sont les jeux de données du
scan, `profile.source` la source) et les données propres au rapport sont sous `profile.report` :
`profile.report.datasets` contient le résumé et les colonnes de chaque jeu de données. `config`
est un `tabalyst.ReportConfig` : les réglages de présentation de
l’[objet `report`](../configuration.md#réglages-du-rapport) (`string_analysis`, `value_examples`) et
son réglage `scan`, un `tabalyst.ScanConfig`, par exemple
`ReportConfig(value_examples={"kept_per_column": 50}, scan=...)`.

## tabalyst.analyze_scan()

Construit le profil d’un document de scan écrit par `tabalyst scan`, sans relire sa source.

```python
tabalyst.analyze_scan(scan_path, config_path=None, on_progress=None)
```

Renvoie un `ReportProfile`. Les réglages de présentation viennent de `config_path`. Les réglages
`scan` qui y sont donnés doivent être ceux du document, et une source trouvée à côté du document
ne doit pas avoir changé depuis le scan ; sinon, une `ConfigurationError` est levée dans les
deux cas. Le profil contient les analyses de la seconde lecture auxquelles répondent les
résultats conservés du document et le scan seul (`profile.analyses`) ; les autres sont listées
comme sautées. Aucune source n’est lue.

## tabalyst.render_report()

Construit le HTML d’un rapport.

```python
tabalyst.render_report(
    profile, *, column_links=None, views=None, chart_links=None, language=None
)
```

Renvoie le HTML sous forme de chaîne. `profile` est un `ReportProfile`, comme celui que renvoie
`analyze_csv()`. `column_links` associe `(dataset id, column id)` à l’URL d’une page de
colonne ; `chart_links` associe l’identifiant d’un jeu de données aux pages de graphiques qui
ont une section pour lui, sous la forme `(topic, title, URL)`, liées depuis la navigation et
depuis la carte du sujet. `language` vaut `"en"` ou `"fr"`, l’anglais par défaut. Le HTML ne
charge rien de l’extérieur.

```python
profile = tabalyst.analyze_csv("customers.csv")
html = tabalyst.render_report(profile)
```
