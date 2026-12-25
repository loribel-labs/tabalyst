---
title: "Inspecter des classeurs Excel"
description: "Laissez tabalyst inspect trouver quelle feuille ou quel tableau d’un classeur Excel (.xlsx, .xlsm) contient les données, puis modifiez le fichier Inspect pour choisir le tableau et la ligne d’en-tête qu’utilisent scan et report."
---

Un classeur peut contenir plusieurs feuilles et plusieurs tableaux. Utilisez `tabalyst inspect`
pour voir comment Tabalyst comprend un classeur `.xlsx` ou `.xlsm` avant de le scanner, et pour
choisir le tableau quand Tabalyst ne le peut pas. **Tabalyst Inspect** lit le classeur une fois,
liste ses tableaux candidats, en propose un et écrit la réponse dans un petit fichier JSON à
côté de la source :

```console
tabalyst inspect sales.xlsx
```

```text
Inspect: sales.xlsx-inspect.json
Selection: $.Orders (much larger than $.Regions)
```

Le fichier Inspect porte le nom complet de la source suivi de `-inspect.json` :
`sales.xlsx-inspect.json`. Sa dernière section, `config`, contient les règles que
`tabalyst scan` et `tabalyst report` appliquent à ce classeur : le tableau et, au besoin, sa
ligne d’en-tête. Les autres sections décrivent ce qu’Inspect a trouvé ; Tabalyst les remplace à
chaque inspection. La structure du fichier est dans le
[format d’Inspect](format.md#fichiers-inspect-des-classeurs-sorte-excel).

Tabalyst lit les fichiers `.xlsx` et `.xlsm` (les macros sont ignorées). Il ne modifie jamais le
classeur. Les anciens fichiers `.xls` et les fichiers `.xlsb` et `.ods` sont refusés avec le
code de sortie `2` : enregistrez-les d’abord en `.xlsx`.

## Un seul tableau : rien à choisir

Un classeur avec une seule feuille et un seul tableau n’a pas besoin de fichier Inspect.
`tabalyst scan` et `tabalyst report` l’inspectent eux-mêmes, gardent le résultat dans le
stockage local de Tabalyst et lisent le tableau sélectionné :

```console
tabalyst report sales.xlsx
```

Lancez `tabalyst inspect` quand vous voulez voir ou changer les règles, ou quand Inspect ne peut
pas choisir.

## Ce qu’est un tableau candidat

Un candidat est une **feuille**, ou un **tableau nommé** (un tableau Excel, aussi appelé objet
de liste) dans une feuille. Les candidats s’écrivent comme des chemins dont le classeur est la
racine :

| Chemin | Signification |
| --- | --- |
| `$.Sales` | La feuille `Sales`. |
| `$.Sales.Orders` | Le tableau nommé `Orders` de la feuille `Sales`. |
| `$["Q1 2026"]` | Une feuille dont le nom n’est pas un identifiant simple se met entre guillemets. |

Une feuille qui contient des tableaux nommés n’est pas elle-même candidate : ses tableaux le
sont. L’auteur les a déclarés, et un tableau deviné à côté les répéterait ou les contredirait.
Inspect liste une telle feuille comme non éligible (`has_tables`).

Pour une feuille, Inspect cherche la **ligne d’en-tête** dans ses 50 premières lignes : la
première ligne qui remplit au moins la moitié de la largeur de la feuille, ne contient que du
texte, répète peu de noms et est suivie de données. Les lignes de titre et les lignes vides
au-dessus de l’en-tête sont sautées, et le tableau commence à la première et finit à la dernière
colonne remplie de l’en-tête. Les lignes de données sont les lignes remplies en dessous ; les
lignes vides ne sont pas des enregistrements. Un tableau nommé donne exactement sa plage et son
en-tête, sans rien deviner.

| `ineligible_reason` | Un candidat n’est pas éligible quand |
| --- | --- |
| `no_cells` | La feuille est vide, ou c’est une feuille de graphique. |
| `no_header` | Aucune ligne ne ressemble à un en-tête suivi de données : une note, un bloc de nombres, une ligne d’en-tête seule. |
| `no_data_rows` | Un tableau nommé n’a aucune ligne de données. |
| `has_tables` | La feuille contient des tableaux nommés, listés séparément. |

## Quand Inspect ne peut pas choisir

Inspect ne sélectionne un tableau que si le choix est clair, avec la même règle que pour les
[fichiers JSON](json.md#quand-inspect-ne-peut-pas-choisir) : un seul tableau est éligible, ou le plus
grand a au moins 10 fois plus de lignes de données que le suivant. Une feuille masquée n’est
sélectionnée que si aucun tableau visible n’est éligible. Les noms des feuilles ne jouent aucun
rôle. Sinon rien n’est sélectionné, et `scan` et `report` s’arrêtent avec le code de sortie `2`
avant toute analyse :

```text
Error [shop.xlsx]: 2 tables of shop.xlsx are equally plausible. Nothing was analyzed.
Candidates:
  $.Sales (8 rows)
  $.Costs (5 rows)
Pass --collection with a sheet or table path such as '$.Sheet', or run `tabalyst inspect shop.xlsx` and set config.structure.dataset_path in the file it writes.
Choose the table to analyze:
  tabalyst report shop.xlsx --collection Sales
  tabalyst report shop.xlsx --collection Costs
Or report every table: tabalyst report shop.xlsx --all-collections
```

`report` et `scan` affichent une commande prête à lancer par tableau, tout comme
`tabalyst inspect shop.xlsx` : copiez celle que vous voulez et lancez-la. Les commandes
utilisent la forme courte, le nom seul (`--collection Costs`, ou `--collection Sales.Orders`
pour un tableau nommé), chaque fois que le nom est simple. Un nom de feuille qui n’est pas un
identifiant simple demande le chemin entre guillemets (`'$["Q1 2026"]'`), que les commandes
affichent tel qu’il faut le taper. Un classeur se lit un tableau à la fois : passez
`--collection` une fois, ou utilisez `tabalyst report --all-collections` pour créer le rapport
de tous les tableaux, avec une paire de fichiers par tableau (voir
[Rapports de classeurs Excel](../report/excel.md#tous-les-tableaux-dun-classeur)). Pour garder le
choix, ouvrez `shop.xlsx-inspect.json` et réglez-le dans `config` :

```json
"config": {
  "structure": {"dataset_path": "$.Costs", "header_row": null}
}
```

`tabalyst report shop.xlsx` analyse alors `$.Costs`. `--collection` l’emporte sur le fichier
Inspect, et un message le dit quand les deux diffèrent.

## Changer la façon de lire le tableau

Tout ce que vous pouvez modifier est dans `config`. Omettez une clé pour garder la valeur par
défaut :

| Clé | Défaut | Effet |
| --- | --- | --- |
| `structure.dataset_path` | la sélection, ou `null` | Le tableau analysé : `$.Sheet` ou `$.Sheet.Table`. |
| `structure.header_row` | `null` | La ligne de la feuille qui contient l’en-tête, comptée à partir de 1, à la place de celle qui est détectée. À utiliser quand la détection choisit la mauvaise ligne, ou n’en trouve pas. |

`header_row` s’applique à une feuille ; un tableau nommé a son propre en-tête. La ligne doit
contenir au moins une valeur. Une feuille sans en-tête reconnaissable arrête `scan` et `report`
avec le code de sortie `4` et un message qui dit de le régler. Les clés inconnues et les valeurs
d’un mauvais type sont des erreurs qui nomment la clé, jamais ignorées, et `flatten`, `arrays`
et `errors` n’existent pas pour un classeur.

## Types, dates et cellules vides

Les cellules gardent leur type Excel : un nombre est un nombre, un booléen un booléen, un texte
une chaîne. Excel n’a qu’un seul type de nombre, donc un nombre entier comme `21` est lu comme
un entier, même dans une colonne de montants comme `10.5`. Les dates et les heures sont lues
comme du texte ISO (`2026-01-31`), que le détecteur de dates reconnaît, donc une colonne de
dates a le type `date`. Une formule est lue comme sa dernière valeur calculée. Une cellule vide
est une valeur manquante, comme une cellule CSV vide.

## Avertissements

Inspect prévient de ce avec quoi un scan devra composer :

| Code | Quand |
| --- | --- |
| `blocks_not_split` | Des lignes vides se trouvent parmi les données. Les blocs séparés par des lignes vides ne sont pas découpés en plusieurs tableaux ; les lignes vides sont sautées. |
| `duplicate_headers`, `blank_headers` | L’en-tête répète un nom ou laisse une cellule vide. Les colonnes gardent leur position, et le rapport les nomme `id#1`, `id#2`. |
| `merged_cells` | Des plages fusionnées se trouvent dans les données : seule la cellule en haut à gauche a une valeur. |
| `multi_level_header` | Des cellules d’en-tête sont fusionnées, comme dans un en-tête sur deux niveaux. Seule la dernière ligne est lue comme en-tête. |

Les cellules fusionnées au-dessus de l’en-tête, comme un titre, sont ignorées. Les entrées
informatives `candidate_not_eligible` expliquent pourquoi une feuille a été laissée de côté.

## Inspecter un classeur de nouveau

Relancez `tabalyst inspect` quand le classeur a changé. La détection et les avertissements sont
réécrits ; votre `config` est gardé. `--reset-config` le remplace par celui qui est détecté, et
`--force` remplace un fichier qui ne peut pas être gardé, comme un fichier écrit pour une autre
version du format, un fichier dont le `config` est invalide, ou un fichier Inspect écrit pour
une source JSON. `scan` et `report` refusent un tel fichier d’une autre sorte, avec le code de
sortie `2`, au lieu de le lire avec les mauvaises règles. Si la feuille ou le tableau configuré
n’est plus dans le classeur, le nouveau fichier le signale (`configured_path_not_found`), et
`scan` et `report` s’arrêtent avec le code de sortie `2` et listent les feuilles qui existent.

## Quel réglage l’emporte

Un nouveau fichier Inspect part des couches situées sous lui : le `scan.excel.header_row` d’un
fichier `--config` est écrit dans son `config`, pour que le fichier ne défasse pas ce que
demandait la configuration.

De la priorité la plus basse à la plus haute :

1. les valeurs par défaut de Tabalyst ;
2. le tableau détecté par Inspect, quand le classeur n’a pas de fichier Inspect ;
3. la section `scan.excel` de chaque fichier `--config` (`dataset_path`, `header_row`) ;
4. le `config` du fichier Inspect à côté du classeur ;
5. `--collection`.

## Limites

- Un motif comme `*.xlsx` saute les fichiers de verrouillage qu’Excel garde à côté d’un classeur
  ouvert (`~$book.xlsx`), comme il saute les fichiers Inspect.

- Un seul tableau par exécution. Un classeur n’est pas scanné feuille par feuille, et les
  relations entre feuilles ne sont pas analysées.
- Les blocs séparés par des lignes vides, et les lignes de total ou de note sous les données, ne
  sont pas reconnus : une ligne de total compte comme un enregistrement.
- Une vraie cellule d’erreur (`#DIV/0!`) et une formule jamais calculée se lisent comme des
  cellules vides, et ne peuvent pas être comptées.
- Calamine lit une feuille en mémoire, environ 0,9 octet par octet de son XML. Un classeur dont
  une feuille dépasse 1 Gio de XML est refusé. La lecture d’une feuille d’un million de lignes
  de huit colonnes demande environ 4 secondes et 360 Mo.
- Les classeurs protégés par un mot de passe sont refusés avec le code de sortie `4`.

## Messages et codes de sortie

`--verbose` liste tous les candidats et les avertissements informatifs ; `--quiet` ne garde que
les avertissements et les erreurs. Les messages utilisent la sortie d’erreur.

| Code | Signification |
| --- | --- |
| `0` | L’inspection a fonctionné, y compris quand elle n’a rien sélectionné. |
| `2` | Problème de configuration : format de classeur non pris en charge, fichier Inspect invalide, tableau non résolu, ou feuille configurée disparue (dans `scan` et `report`). |
| `4` | Le classeur ne peut pas être lu : endommagé, protégé par un mot de passe, vide, trop grand, ou sans en-tête dans la feuille. Aucun fichier n’est écrit. |
| `1` | Un autre échec, comme une sortie qui ne peut pas être écrite. |

## API Python

```python
import tabalyst

result = tabalyst.inspect("sales.xlsx")
print(result.path)
print(result.document.detection.selection.path)
```

`tabalyst.inspect()` et `tabalyst.generate_inspections()` acceptent les classeurs comme les
fichiers JSON, avec `config_path`, `reset_config` et `force`. `tabalyst.scan()` lit le tableau
nommé par `ScanConfig(excel={"dataset_path": "$.Sales"})` ; sans lui, un classeur est une erreur
qui dit de choisir.
