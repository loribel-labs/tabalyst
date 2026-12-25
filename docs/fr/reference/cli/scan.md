---
title: "CLI : tabalyst scan"
description: "Toutes les options de tabalyst scan et des exemples pour les fichiers CSV, JSON, JSONL et Excel, y compris le choix d’une collection JSON ou d’un tableau Excel avec --collection."
---

```console
tabalyst scan INPUT... [OPTIONS]
```

Décrit des fichiers CSV, JSON, JSONL ou Excel (`.xlsx`, `.xlsm`) dans un document de scan JSON :
chaque champ, sa présence, ses valeurs, ses statistiques et les significations détectées. Sans
`-o` ni `-d`, le scan est conservé dans le stockage local de Tabalyst, prêt à être réutilisé par
`tabalyst report` ; avec ces options, un `<stem>.scan.json` autonome est écrit. Les sources ne
sont jamais modifiées. Voir [Scanner des fichiers CSV et JSON](../../scan/files.md) pour ce
qu’analyse un scan.

## Options

`INPUT...` est obligatoire : un ou plusieurs fichiers ou motifs non récursifs. Le tableau à la
fin de cette section montre quelles options utilise chaque sorte de fichier.

### Options pour tous les formats

| Option | Description |
| --- | --- |
| `-o`, `--output PATH` | Nom du fichier de scan, terminé par `.json`, pour une seule entrée. Pas avec `-d` |
| `-d`, `--output-dir PATH` | Dossier de scans autonomes nommés `<stem>.scan.json` |
| `-c`, `--config PATH` | [Fichier de configuration](../configuration.md) JSON ; répétez l’option pour en fusionner plusieurs, dans l’ordre |
| `-f`, `--force` | Remplacer les fichiers de scan qui existent déjà |
| `-q`, `--quiet` | Ne pas afficher les messages de réussite ; les avertissements et les erreurs restent |
| `-v`, `--verbose` | Afficher le format, l’encodage, le séparateur ou le tableau, le statut, les diagnostics et la durée |
| `--no-progress` | Désactiver la ligne de progression |
| `--no-html` | Ne pas écrire la [page web du scan](../../scan/files.md#la-page-web-dun-scan), `<stem>.scan.html` à côté du document de scan (à côté de la source quand le scan est dans le stockage local). Refusé avec `--plan` |
| `--workers N` | Processus qui analysent les valeurs : `1` pour un seul. Les fichiers de 16 Mio ou plus en utilisent par défaut un par processeur libre |
| `--counters` | Ajouter les compteurs de travail des échantillonneurs à `run.counters` dans le document de scan (voir [Format du scan](../../scan/format.md#compteurs-dune-exécution)). Le scan est toujours refait |
| `--plan` | Montrer les analyses qu’une seconde lecture pourrait ajouter, ce qu’elles coûteraient et celles auxquelles le scan répond déjà, sans les lancer. Utilise le scan conservé quand il est à jour, sinon le fait. Refuse `-o`, `-d`, `--force` et `--counters`. Voir [Planifier les analyses](../../scan/plan.md) |
| `--stratify` | Avec `--plan`, ajouter les [conseils de stratification](../../scan/plan.md#conseils-de-stratification) : quelles colonnes font de bonnes strates pour `tabalyst sample`, et combien de strates donne chacune |
| `--stratify-by FIELDS` | Avec `--plan`, évaluer les strates de plusieurs colonnes ensemble, sous forme de liste séparée par des virgules. Répétez l’option pour d’autres combinaisons. Implique `--stratify` |
| `--smart` | Avec `--plan`, ajouter le [plan de l’échantillon intelligent](../../scan/plan.md#plan-dun-échantillon-intelligent) : les cibles qu’un échantillon intelligent chercherait à couvrir, leurs poids, et les lectures de la source qu’il demanderait. Avec `--deep`, la seconde lecture en fait partie |
| `--sample-size N` | Avec `--stratify`, `--stratify-by` ou `--smart`, le nombre de lignes que contiendrait l’échantillon |
| `--deep` | Lancer la seconde lecture : relire chaque fichier et ajouter les histogrammes, les nombres exacts de valeurs distinctes et les fréquences exactes à `deep.json`, à côté du scan. Demande d’abord quand elle est coûteuse. Avec `--plan`, montrer la seconde lecture comme si elle était forcée, avec la durée estimée et si une exécution demanderait une confirmation. Voir [Ajouter des histogrammes et des médianes exactes](../../scan/deep.md) |
| `-y`, `--yes` | Avec `--deep`, lancer une seconde lecture coûteuse sans demander. Hors d’un terminal, une seconde lecture coûteuse ne commence pas sans cette option |
| `--help` | Afficher les options et quitter |

### Options pour les fichiers CSV

| Option | Description |
| --- | --- |
| `--delimiter TEXT` | Séparateur d’un caractère, à la place de celui qui est détecté |
| `--encoding TEXT` | Encodage du texte, à la place de celui qui est détecté |

### Option pour les fichiers JSON et Excel

| Option | Description |
| --- | --- |
| `--collection TEXT` | La partie du fichier à analyser. JSON : un tableau, comme `data.items` ou `'$.data.items[]'` ; `.` est le tableau à la racine ; répétable, un jeu de données pour chacun. Excel : une feuille ou un tableau, comme `Costs`, `Sales.Orders` ou `'$["Q1 2026"]'` ; une fois. Voir [Choisir une collection ou un tableau](index.md#choisir-une-collection-ou-un-tableau) |

Un fichier JSONL a un seul jeu de données, ses lignes, donc aucune collection à choisir.

### Options selon le format

| Option | CSV | JSON | JSONL | Excel |
| --- | :---: | :---: | :---: | :---: |
| `-o`, `-d`, `-c`, `-f`, `-q`, `-v`, `--no-progress`, `--no-html`, `--workers`, `--counters`, `--plan`, `--stratify`, `--stratify-by`, `--smart`, `--sample-size`, `--deep` | oui | oui | oui | oui |
| `--delimiter`, `--encoding` | oui | - | - | - |
| `--collection` | - | oui, répétable | - | oui, une fois |

Une option qu’une sorte de fichier ne peut pas utiliser est ignorée, avec un avertissement, et
le scan est quand même fait : `scan sales.xlsx --delimiter ";"` affiche
`Warning [sales.xlsx]: --delimiter is ignored: sales.xlsx is not a CSV file.`

## Exemples

### Fichiers CSV et JSON

```console
tabalyst scan customers.csv
tabalyst scan data/*.csv -d scans
tabalyst scan customers.csv -o scans/customers-2026.scan.json --force
tabalyst scan orders.json
```

### Ajouter des histogrammes avec une seconde lecture

```console
tabalyst scan customers.csv --deep
tabalyst scan data/*.csv --deep --yes
tabalyst scan customers.csv --deep -o scans/customers.scan.json
```

### Planifier les analyses

```console
tabalyst scan customers.csv --plan
tabalyst scan orders.json --collection customers --plan
```

### Choisir une collection

```console
tabalyst scan orders.json --collection customers
tabalyst scan orders.json --collection customers --collection products
```

Quand plusieurs tableaux sont aussi plausibles les uns que les autres, `scan` s’arrête avec le
code de sortie `2` et propose une commande par tableau :

```text
Choose the collection to analyze:
  tabalyst scan shop.json --collection customers
  tabalyst scan shop.json --collection orders
```

### Classeurs Excel

```console
tabalyst scan sales.xlsx
tabalyst scan shop.xlsx --collection Costs
tabalyst scan shop.xlsx --collection '$["Sales Q1"]' -d scans
```

Un scan analyse un seul tableau d’un classeur. Quand plusieurs tableaux sont aussi plausibles
les uns que les autres, `scan` propose les mêmes choix que `report` :

```text
Choose the table to analyze:
  tabalyst scan shop.xlsx --collection Costs
  tabalyst scan shop.xlsx --collection '$["Sales Q1"]'
```

Pour créer le rapport de tous les tableaux d’un classeur, utilisez
[`tabalyst report --all-collections`](report.md).

### Réutiliser dans un rapport

```console
tabalyst scan data/*.csv -d scans
tabalyst report scans/*.scan.json --scan -d reports
```

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Tous les scans ont été écrits |
| `1` | Un scan n’a pas pu être analysé ou écrit |
| `2` | Options invalides, ou source JSON ou Excel dont la collection ou le tableau doit être choisi |
| `3` | Avec `--deep`, une confirmation était nécessaire et n’a pas été donnée : elle n’a pas pu être demandée (pas de terminal, pas de `--yes`) ou la réponse était non. Rien n’a commencé |
| `4` | Une source est absente, illisible ou invalide, ou a changé après son scan, donc une seconde lecture a été abandonnée |
