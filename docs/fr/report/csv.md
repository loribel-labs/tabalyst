---
title: "Rapports de fichiers CSV"
description: "Créez des rapports HTML et des profils JSON à partir d’un ou de plusieurs fichiers CSV avec tabalyst report, choisissez les noms de sortie, utilisez les pages de colonne et comprenez les protections des lots."
---

`tabalyst report` analyse un fichier CSV et écrit un rapport HTML et un profil JSON. La commande
la plus simple garde le nom de la source :

```console
tabalyst report customers.csv
```

```text
customers.csv
customers.html
customers.json
executions.json
```

Utilisez `-o` pour choisir un autre nom de fichier HTML pour une source. Le profil prend le même
nom avec `.json` :

```console
tabalyst report customers.csv -o customer-analysis.html
```

## Plusieurs fichiers

```console
tabalyst report *.csv
```

Chaque rapport est créé à côté de sa source et garde son nom : `customers.csv` donne
`customers.html`, `orders.csv` donne `orders.html`.

Utilisez `-d` pour placer tous les rapports dans un seul dossier :

```console
tabalyst report *.csv -d reports/
```

```text
reports/
├── customers.html
├── customers.json
├── orders.html
├── orders.json
└── executions.json
```

`-o` nomme un fichier de sortie et n’accepte qu’une entrée. `-d` nomme un dossier de sortie et
accepte une ou plusieurs entrées. `tabalyst report *.csv -o report.html` est refusé avant le
traitement du premier fichier. Les guillemets ne sont nécessaires que si un chemin contient des
espaces. Sous Windows, Tabalyst développe lui-même les caractères génériques.

## Une page par colonne

```console
tabalyst report customers.csv --details
```

Le tableau **Colonnes** du rapport mène alors à une page HTML autonome par colonne, avec ses
valeurs, ses nombres et ses formats détectés. Les pages sont dans un sous-dossier nommé d’après
le fichier HTML sans `.html` (`customers/`, ou `report/` pour `-o report.html`), sous un nom qui
commence par `col-01-` suivi du nom de la colonne abrégé, dans l’ordre de la source. Les pages
de détail sont désactivées par défaut. Avec `--force`, `--no-details` retire les pages de
colonne et de graphiques générées auparavant et garde les autres fichiers du dossier.

`--details` lance aussi la [seconde lecture](../scan/deep.md), comme `--deep`, et écrit les
[pages de graphiques](charts.md) dans le même dossier : `charts-missing.html` dessine les
combinaisons de colonnes sans valeur dans les enregistrements, et `charts-relationships.html`
montre toutes les relations déduites, les tableaux croisés complets, les exceptions, les règles
et les corrélations entre nombres. Les pages de graphiques chargent Apache ECharts depuis un
CDN ; le rapport et les pages de colonne n’en chargent pas.

## Les protections des lots

Avant de commencer, Tabalyst détermine toutes les entrées et toutes les sorties HTML et JSON
prévues. Il arrête tout le lot quand deux sorties se confondent ou quand une sortie existe déjà.
Avec `--details`, chaque page de colonne est vérifiée après la construction de son profil et
avant l’écriture des fichiers de ce rapport. Ne remplacez des rapports existants que
volontairement :

```console
tabalyst report *.csv -d reports/ --force
```

Si un fichier CSV est mal formé, Tabalyst signale l’erreur, continue avec les autres fichiers et
renvoie à la fin un code de sortie différent de zéro.

Un terminal interactif montre la progression par fichier et par phase sur la sortie d’erreur :

```text
[2/8] orders.csv - Analyzing
```

La progression est désactivée hors d’un terminal, et par `--no-progress` ou `--quiet`.

## Encodage du texte

Tabalyst détecte l’encodage de chaque fichier CSV d’après ses 4 premiers Mio :

- UTF-8, avec ou sans indicateur d’ordre des octets (BOM) ;
- UTF-16 quand le fichier commence par son indicateur d’ordre des octets (`utf-16`), comme dans
  l’export « Texte Unicode » d’Excel ;
- sinon Windows-1252 (`cp1252`), l’encodage habituel des fichiers exportés sous Windows dans les
  langues d’Europe de l’Ouest.

Le rapport et le document de scan nomment l’encodage utilisé dans `source.encoding`.

Un fichier UTF-8 avec quelques octets d’un autre encodage n’est jamais lu en Windows-1252, ce
qui changerait chaque accent en caractères incorrects : l’analyse s’arrête au premier octet qui
n’est pas de l’UTF-8. Elle s’arrête aussi quand un fichier est dans un autre encodage, ou quand
son premier caractère non ASCII vient après les 4 premiers Mio, avec un message qui nomme
l’encodage essayé. Donnez l’encodage avec `--encoding` :

```console
tabalyst report data.csv --encoding latin-1
```

## Options utiles

```console
tabalyst report data.csv --delimiter ";"
tabalyst report data.csv --encoding cp1252
tabalyst report data.csv --config tabalyst.json
tabalyst report data.csv --verbose
tabalyst report data.csv --workers 4
```

Les fichiers de 16 Mio ou plus sont analysés par plusieurs processus, avec le même résultat ;
`--workers 1` n’en garde qu’un. Toutes les options sont dans la
[référence de la ligne de commande](../reference/cli/report.md), et les réglages d’analyse dans
la [référence de la configuration](../reference/configuration.md).

## Réutiliser un scan

`tabalyst report` réutilise le scan conservé d’une source quand son contenu et les réglages de
scan demandés sont à jour, et le crée ou le remplace sinon. Pour construire un rapport à partir
d’un document de scan sans relire la source :

```console
tabalyst report --scan customers.scan.json
```

Tabalyst refuse un scan dont la source a changé depuis son écriture. Voir
[Scanner des fichiers CSV et JSON](../scan/files.md).
