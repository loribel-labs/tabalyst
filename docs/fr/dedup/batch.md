---
title: "Lots et fichiers déjà traités"
description: "Comment tabalyst dedup traite plusieurs fichiers CSV, quels fichiers il saute, quand un fichier compte comme déjà traité, et quand il refuse de remplacer un fichier existant."
---

`tabalyst dedup` accepte un ou plusieurs fichiers CSV ou motifs non récursifs avec caractères
génériques. Chaque fichier est traité séparément, dans l’ordre où il est trouvé, et un fichier
qui échoue n’arrête pas les autres. Mettez un motif entre guillemets pour que Tabalyst le
développe lui-même, ce qui fonctionne de la même façon dans PowerShell, `cmd` et les shells
POSIX :

```console
tabalyst dedup "*.csv"
tabalyst dedup "data/*.csv" -d deduped
tabalyst dedup customers.csv orders.csv
```

Tabalyst ne cherche pas dans les sous-dossiers, et `**` est refusé. Deux motifs qui trouvent le
même fichier le traitent une seule fois. Un motif qui ne correspond à aucun fichier est une
erreur d’entrée (code de sortie `4`).

## Dossier de sortie

Par défaut, les sorties sont écrites à côté de chaque source. Avec `-d`, elles vont dans un seul
dossier, créé au besoin. Chaque source a quatre noms de sortie possibles, construits à partir du
nom du fichier sans son extension :

| Nom | Contenu |
| --- | --- |
| `<stem>.unique.csv` | Les lignes distinctes |
| `<stem>.duplicates.csv` | Chaque ligne répétée une fois |
| `<stem>.duplicates_all.csv` | Toutes les occurrences des lignes répétées |
| `<stem>.dedup.json` | Le [compte rendu](format.md) de la source |

## Fichiers qu’un motif saute

Lancer deux fois le même motif ne doit pas relire les résultats de la première exécution. Un
fichier trouvé par un motif est sauté, sans jamais être une erreur, dans ces cas :

| Raison | Le fichier |
| --- | --- |
| `derived_csv` | Se termine par `.sample.csv`, `.unique.csv`, `.duplicates.csv` ou `.duplicates_all.csv`, en majuscules ou en minuscules |
| `dedup_output` | Se termine par `.dedup.json`, ou est `dedup.summary.json` |
| `inspect_file`, `lock_file` | Est un fichier Inspect ou un fichier de verrouillage |
| `output_directory` | Est dans le dossier de sortie, que le motif a atteint par un caractère générique dans sa partie dossier, comme `"*/*.csv" -d out` |

Un fichier que vous nommez vous-même n’est jamais sauté à cause de son suffixe :
`tabalyst dedup customers.unique.csv` traite ce fichier. Les fichiers sautés apparaissent dans
la sortie de `--verbose` et dans le compte rendu du lot, avec leur raison. Un motif qui ne
trouve que des fichiers sautés n’est pas une erreur : la commande signale qu’il ne reste aucun
fichier à traiter et se termine avec `0`.

## Fichiers déjà traités

Une source est **sautée**, avec le statut `SKIPPED` et la raison `already_processed`, quand tout
montre que la dernière exécution est toujours valable :

1. Un compte rendu `<stem>.dedup.json` existe, est complet et a été écrit dans ce format de
   Tabalyst Dedup.
2. Les réglages CSV (séparateur et encodage) sont les mêmes, et le compte rendu ne contient pas
   plus d’enregistrements que `--max-rows` n’en permet.
3. La source a le même nom, la même taille et la même date de modification. Quand seule la date
   de modification diffère, Tabalyst lit le fichier et compare son SHA-256 à celui du compte
   rendu.
4. Les fichiers de sortie listés dans le compte rendu existent tous et ont la taille consignée.
   Aucun autre fichier géré n’existe.

Une source sautée n’écrit rien, pas même son compte rendu. Le résumé dit jusqu’où la
vérification est allée :

```text
Already processed, verified by metadata.
```

`metadata` veut dire que la taille et la date de modification ont été comparées. `digest` veut
dire que le SHA-256 de la source, et des sorties, a été comparé. Si une condition n’est pas
remplie, la source est traitée de nouveau. C’est le cas quand vous changez la source, le
séparateur ou l’encodage, quand vous abaissez trop `--max-rows`, ou quand vous supprimez une
sortie.

Une source sans doublon n’a pas de CSV : son compte rendu prouve à lui seul qu’elle a été traitée.

Une copie de fichier faite avec une nouvelle date de modification est lue et son empreinte
calculée à chaque exécution, jusqu’à ce qu’elle soit traitée de nouveau.

### Exemple

Trois fichiers, deux exécutions. La première les traite :

```text
Tabalyst Dedup
---------------------------------------------------------------
File              Status    Rows       Extra copies  Outputs
---------------------------------------------------------------
customers.csv     DONE            6    3             3
orders.csv        DONE            4    1             2
products.csv      DONE            3    0             0
---------------------------------------------------------------
Eligible files:       3
Processed:            3
Already processed:    0
Failed:               0
New CSV files:        5
JSON reports:         3 available (3 updated)
Batch report:         dedup.summary.json
Result:               COMPLETE
```

La deuxième exécution trouve le dossier tel que la première l’a laissé. Son motif trouve
maintenant aussi les cinq fichiers CSV de la première, qui sont sautés :

```text
Tabalyst Dedup
---------------------------------------------------------------
File              Status    Rows       Extra copies  Outputs
---------------------------------------------------------------
customers.csv     SKIPPED         6    3             0 new
orders.csv        SKIPPED         4    1             0 new
products.csv      SKIPPED         3    0             0 new
---------------------------------------------------------------
Eligible files:       3
Excluded:             5
Processed:            0
Already processed:    3
Failed:               0
New CSV files:        0
JSON reports:         3 available (0 updated)
Batch report:         dedup.summary.json
Result:               COMPLETE
```

`0 new` veut dire que cette exécution n’a créé aucun fichier CSV pour la source, pas que la
source n’a pas de doublon : c’est la colonne `Extra copies` qui le dit. Si vous modifiez
`orders.csv` et relancez la commande, seul `orders.csv` est traité.

### Vérifier le contenu : `--verify-content`

Par défaut, la taille et la date de modification décident. Un outil qui réécrit un fichier avec
la même taille et la même date de modification passerait inaperçu. Passez `--verify-content`, ou
réglez `dedup.verify_content_on_skip` à `true` dans la
[configuration](../reference/configuration.md#réglages-de-dedup), pour décider d’après le SHA-256
de la source et des sorties. Tous les fichiers sont alors relus, ce qui est plus lent sur de
gros fichiers. L’option est refusée avec `--force`, qui traite déjà tout de nouveau.

### Traiter de nouveau : `--force`

`--force` saute la vérification et traite de nouveau chaque source. L’option permet aussi de
remplacer un fichier qui porte un nom de sortie et que Tabalyst n’a pas écrit (voir plus bas).
Elle ne remplace jamais une source.

## Ce que Tabalyst refuse de remplacer

Tabalyst ne modifie et ne remplace jamais une source, avec ou sans `--force`. Le lot entier est
vérifié avant la lecture du premier fichier, et rien n’est écrit quand :

- un nom de sortie est le chemin d’une des sources (code de sortie `4`) ;
- deux sources écriraient le même nom de sortie, comme `data.csv` et `data.tsv`, ou deux
  dossiers avec `-d` (code de sortie `1`) ;
- un nom de sortie est un dossier (code de sortie `4`) ;
- un fichier qui porte un nom de sortie existe et aucun compte rendu de Dedup ne prouve que
  Tabalyst l’a écrit (code de sortie `1`). Un fichier dont la taille a été changée à la main est
  dans ce cas.

```text
Error: Dedup output already exists and no Tabalyst Dedup report proves it is one of its results. Use --force to allow replacing it:
  customers.unique.csv
```

La vérification porte sur les quatre noms d’une source, y compris ceux que cette exécution
n’écrirait pas. Seul `--force` permet de remplacer un fichier que Tabalyst n’a pas écrit, et il
ne supprime jamais un tel fichier s’il ne le remplace pas. Un `dedup.summary.json` qui n’est pas
un compte rendu de lot de Tabalyst suit la même règle.

## Quand une source échoue

Une source peut échouer sans arrêter le lot : CSV invalide, plus d’enregistrements que
`--max-rows`, source qui a changé pendant la lecture, ou problème de stockage. La source reçoit
un compte rendu avec le `status` `failed` et la `reason`, et ses sorties précédentes sont
supprimées, car elles ne décrivent plus la source.

```text
Error [customers.csv]: The file has more than 3 data records. (row_limit_exceeded)
Tabalyst Dedup
---------------------------------------------------------------
File:         customers.csv

Failed: row_limit_exceeded. No CSV files generated.
Report: customers.dedup.json
Status: FAILED
```

Les autres sources sont traitées, et le code de sortie est `4` quand tous les échecs sont des
erreurs d’entrée et `1` dès que l’un d’eux n’en est pas une. Les raisons sont listées dans
[le format du compte rendu](format.md#compte-rendu-déchec).

Les fichiers CSV sont d’abord écrits dans des fichiers temporaires et publiés seulement quand
l’ensemble est valide, puis le compte rendu est écrit en dernier. Un compte rendu complet prouve
que tout l’ensemble a été publié. Si une exécution est interrompue, par exemple avec Ctrl-C, la
suivante répare l’état ; elle supprime aussi les fichiers temporaires de l’exécution
interrompue, et seulement ceux-là.

## Le compte rendu du lot

Quand vous donnez un motif ou plusieurs entrées, `tabalyst dedup` écrit aussi
`dedup.summary.json`, le [compte rendu du lot](format.md#compte-rendu-de-lot), dans le dossier de
sortie, sinon à côté des sources si elles partagent un dossier, sinon dans le dossier courant.
Un seul fichier nommé explicitement n’en écrit pas. Un fichier existant de ce nom n’est remplacé
que si c’est un compte rendu de lot de Tabalyst, ou avec `--force`.

## Deux exécutions en même temps

Tabalyst ne verrouille pas les sorties. Ne lancez pas deux commandes `tabalyst dedup` à la fois
sur les mêmes fichiers ou le même dossier de sortie : elles ne sont pas protégées l’une contre
l’autre. La vérification juste avant chaque source réduit le risque et la reprise après une
interruption garde l’état réparable, mais ni l’une ni l’autre n’est un verrou.
