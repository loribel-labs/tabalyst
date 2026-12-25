---
title: "Tabalyst Dedup"
description: "Trouvez les lignes exactement identiques de fichiers CSV et écrivez les lignes uniques, les lignes répétées et toutes leurs occurrences dans de nouveaux fichiers CSV, avec un compte rendu JSON, sans modifier la source."
---

Utilisez `tabalyst dedup` pour trouver les lignes présentes plusieurs fois dans un fichier CSV
et pour obtenir une copie sans les répétitions. Deux lignes ne sont les mêmes que si toutes
leurs cellules sont identiques. Le fichier source n’est jamais modifié.

```console
tabalyst dedup customers.csv
```

Pour ce `customers.csv` :

```text
id,name
101,Alice
102,Bob
101,Alice
103,Charlie
101,Alice
102,Bob
```

la commande affiche :

```text
Tabalyst Dedup
---------------------------------------------------------------
File:         customers.csv
Source rows:  6
Distinct:     3
Groups:       2
Extra copies: 3

Duplicate records found.
CSV files generated:
  customers.unique.csv
  customers.duplicates.csv
  customers.duplicates_all.csv
Report: customers.dedup.json
Status: COMPLETE
```

Elle écrit les fichiers CSV et le compte rendu JSON à côté de la source, ou dans le dossier de
`-d`. Un résultat avec `Status: COMPLETE` est exact : Tabalyst n’approche jamais un nombre. Si
la mémoire, le disque ou le temps ne suffit pas, la commande échoue en donnant une raison (voir
[Exactitude, mémoire et limites](limits.md)).

## Les trois sorties

| Fichier | Lignes | À utiliser pour |
| --- | --- | --- |
| `<stem>.unique.csv` | Chaque ligne distincte une fois, à la place de sa première occurrence | Continuer avec des données sans répétitions |
| `<stem>.duplicates.csv` | Chaque ligne répétée une fois, dans l’ordre de sa première occurrence | Voir quelles lignes sont répétées |
| `<stem>.duplicates_all.csv` | Toutes les occurrences des lignes répétées, premières comprises | Voir toutes les copies d’une ligne répétée, dès qu’une ligne est présente trois fois ou plus |
| `<stem>.dedup.json` | Un compte rendu JSON | Lire les nombres dans un script, voir [le format du compte rendu](format.md) |

Chaque CSV garde l’en-tête, l’ordre des colonnes et l’ordre de la source. Rien n’est trié. C’est
la première occurrence d’une ligne qui est gardée.

Les trois fichiers CSV ne sont pas trois parties séparées de la source : une ligne répétée est à
la fois dans `unique.csv`, dans `duplicates.csv` et dans `duplicates_all.csv`.

Pour l’exemple ci-dessus, `customers.unique.csv` contient les lignes 1, 2 et 4 :

```text
id,name
101,Alice
102,Bob
103,Charlie
```

`customers.duplicates.csv` contient les deux lignes répétées :

```text
id,name
101,Alice
102,Bob
```

`customers.duplicates_all.csv` contient les cinq occurrences de ces deux lignes, dans l’ordre de
la source :

```text
id,name
101,Alice
102,Bob
101,Alice
101,Alice
102,Bob
```

## Quand un CSV est écrit

Tabalyst n’écrit que les fichiers qui apportent une information. Le critère est le plus grand
nombre d’occurrences d’une même ligne.

| La source contient | Fichiers CSV écrits | Compte rendu JSON |
| --- | --- | --- |
| Aucune ligne répétée | Aucun | Oui |
| Des lignes répétées, aucune plus de deux fois | `unique` et `duplicates` | Oui |
| Une ligne présente trois fois ou plus | `unique`, `duplicates` et `duplicates_all` | Oui |

Quand deux copies sont le maximum, `duplicates_all.csv` répéterait chaque ligne de
`duplicates.csv` et n’est pas écrit. Un fichier sans doublon ne reçoit que son compte rendu, où
`outputs.csv_files_created` vaut `0` :

```text
No duplicate records found.
No CSV files generated.
```

Un fichier qui ne contient qu’un en-tête est valide : il n’a aucun enregistrement et aucun CSV
n’est écrit.

## Les nombres

La commande et le compte rendu utilisent les mêmes nombres, dont les totaux concordent toujours.

| Nombre | Signification | Exemple |
| --- | --- | --- |
| Source rows (`records.total`) | Enregistrements de données, sans l’en-tête | 6 |
| Distinct (`records.distinct`) | Lignes différentes ; aussi les lignes de `unique.csv` | 3 |
| Groups (`records.duplicate_groups`) | Lignes présentes au moins deux fois ; aussi les lignes de `duplicates.csv` | 2 |
| Extra copies (`records.extra_copies`) | Occurrences après la première de leur ligne | 3 |
| Occurrences des groupes (`records.duplicate_group_occurrences`) | Groupes plus copies en trop ; aussi les lignes de `duplicates_all.csv` | 5 |

Les lignes de la source (Source rows) sont égales aux lignes distinctes plus les copies en trop
(Extra copies). La première occurrence n’est pas une copie en trop : une ligne présente 3 fois a
2 copies en trop. Une ligne présente une seule fois est un singleton (`records.singletons`), et
les lignes distinctes sont égales aux singletons plus les groupes.

## Ce qui compte comme la même ligne

Une ligne est la liste des cellules décodées du fichier CSV. Deux lignes sont les mêmes quand
elles ont le même nombre de cellules et les mêmes cellules dans le même ordre. Tabalyst ne
change rien avant de comparer :

- `Alice` et `alice` sont deux lignes, comme `Alice` et `Alice ` (une espace à la fin), et `007`
  et `7`.
- Les guillemets n’ont pas d’importance : `"Alice"` et `Alice` sont la même cellule.
- Une cellule qui contient une virgule, un guillemet ou un saut de ligne est une seule cellule.
- Une lettre accentuée écrite sous deux formes Unicode donne deux cellules.

L’en-tête ne fait partie d’aucune ligne. L’identité utilisée s’appelle `full_decoded_csv_row_v1`
dans le compte rendu.

## Plusieurs fichiers

`tabalyst dedup` accepte des fichiers et des motifs avec caractères génériques, et traite chaque
fichier séparément. Un fichier déjà traité et qui n’a pas changé est sauté. Voir
[Lots et fichiers déjà traités](batch.md).

```console
tabalyst dedup "*.csv" -d deduped
```

## Comparaison avec le scan

[Tabalyst Scan](../scan/index.md) et [Tabalyst Report](../report/index.md) comptent les lignes
en double d’un fichier pendant leur analyse. Ce nombre est limité : au-delà de
`scan.limits.max_tracked_records`, c’est une borne inférieure comme `≥ 12`. Utilisez Dedup quand
il vous faut le nombre exact, ou les lignes elles-mêmes. Sous la limite du scan, les deux
nombres sont égaux. Dedup ne lance jamais de scan.

## Utilisé par le rapport

Le rapport peut distinguer les répétitions d’un identifiant expliquées par des copies exactes de
lignes de celles entre des enregistrements distincts (voir
[Unicité de l’identifiant](../report/read-report.md#page-de-colonne)). Il prend le nombre de copies
dans le scan quand ce nombre est complet. Quand il est limité ou désactivé, le rapport lit le
compte rendu `<name>.dedup.json` de cet outil, trouvé à côté d’une source CSV ou donné avec
`--dedup-report`, et ne l’utilise que s’il est complet, décrit le même fichier (même SHA-256),
le même séparateur, le même encodage et le même nombre d’enregistrements, et si ses nombres
concordent. Le rapport ne lance jamais Dedup, ne lit jamais les fichiers CSV écrits par Dedup et
ne modifie jamais son compte rendu.

## Pages

- [Lots et fichiers déjà traités](batch.md) : motifs, fichiers sautés, `--force`,
  `--verify-content` et ce que Tabalyst refuse d’écraser.
- [Exactitude, mémoire et limites](limits.md) : le budget de mémoire, le disque, la limite de
  10 000 000 de lignes et les mesures.
- [Format des comptes rendus de Dedup](format.md) et son
  [journal des modifications](format-changelog.md).
- [Référence de la commande `tabalyst dedup`](../reference/cli/dedup.md) et
  [API Python : Dedup](../reference/python-api/dedup.md).
- [Configuration](../reference/configuration.md#réglages-de-dedup) : les réglages `dedup`.

Dedup ne lit que les fichiers CSV. Il ne modifie pas les lignes de la source, et ne cherche ni
les quasi-doublons, ni les doublons sur certaines colonnes seulement, ni les doublons après une
normalisation.
