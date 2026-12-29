---
title: "Tabalyst Compare"
description: "Comparer deux fichiers CSV aux mêmes colonnes, ou plusieurs fichiers à une même référence : compter les lignes supprimées, modifiées et ajoutées, et voir chaque valeur avant et après."
---

Utilisez `tabalyst compare` pour trouver ce qui a changé entre deux versions d’un fichier CSV. La
commande compte les lignes supprimées, modifiées et ajoutées, compte les valeurs qui diffèrent
dans chaque colonne, et les montre avant et après. Les fichiers sont seulement lus.

Elle compare des fichiers CSV qui ont les mêmes colonnes dans le même ordre. Quand la structure ou
les lignes ne sont pas les mêmes, comme dans des exports annuels,
[comparez leurs colonnes](#comparer-les-colonnes-de-plusieurs-fichiers). Les
options, la page et le document JSON peuvent changer dans les prochaines versions.

```console
tabalyst compare products.csv products-new.csv
```

Le premier fichier est la référence (l’original), le second lui est comparé. Pour ce
`products.csv` :

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,12
102,Office chair,Furniture,149.00,4
103,Notebook A5,Paper,3.50,260
104,Monitor stand,Furniture,45.00,18
105,USB hub,Electronics,24.90,31
106,Whiteboard,Furniture,89.00,7
```

et ce `products-new.csv` :

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,12
102,Office chair,Furniture,159.00,4
103,Notebook A5,Paper,3.5,260
105,USB hub,Electronics,24.90,0
106,Whiteboard,Furniture,89.00,7
```

la commande affiche :

```text
Tabalyst Compare
---------------------------------------------------------------
Reference    products.csv
Compared     products-new.csv
Columns      5 (same structure)
Matching     by row order
Method       memory

Rows
  Reference rows                         6
  Compared rows                          5
  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            2  (40.00% of 5)
    Modified                             3  (60.00% of 5)
  Added rows                             0

Values
  Reference values                      30
  Compared values                       25
  Different values                       3  (12.00% of 25)

Different values by nature
  Other number                           2  (66.67% of 3)
  Same number                            1  (33.33% of 3)

Different values by column
  price                                  2
  stock                                  1
```

Elle écrit deux fichiers à côté du fichier comparé :

| Fichier | Contenu |
| --- | --- |
| `products-new.compare.html` | Une page web avec les nombres, la nature des différences, un tableau des colonnes qui ont changé, à trier et à filtrer, avec les changements répétés et des exemples de chacune, les lignes modifiées avec chaque valeur avant et après, et les lignes supprimées et ajoutées. Elle fonctionne hors ligne. `--no-html` évite de l’écrire |
| `products-new.compare.json` | Le même résultat en document JSON, pour un script |

Avec `--details`, elle écrit aussi un dossier de [pages de
détails](#graphiques-et-pages-de-détails) avec des graphiques.

Ces fichiers contiennent des valeurs de vos données : partagez-les en conséquence.

## Ce qui compte comme une différence

Les valeurs sont comparées comme du texte, sans aucune conversion : `3.50` et `3.5` sont
différents, comme `Paris` et `Paris ` (une espace à la fin). Les guillemets autour d’une cellule
et les fins de ligne du fichier ne comptent pas. Vous pouvez [écarter une colonne ou accepter un
petit écart entre deux nombres](#ignorer-une-colonne-ou-accepter-un-écart).

| Nombre | Signification | Exemple |
| --- | --- | --- |
| Lignes supprimées (`Deleted rows`) | Lignes de la référence qui ne correspondent à aucune ligne comparée | 1 |
| Lignes appariées (`Matched rows`) | Lignes trouvées dans les deux fichiers, inchangées ou modifiées | 5 |
| Modifiées (`Modified`) | Lignes appariées avec au moins une valeur différente | 3 |
| Lignes ajoutées (`Added rows`) | Lignes du fichier comparé qui ne correspondent à aucune ligne de la référence | 0 |
| Valeurs comparées (`Compared values`) | Toutes les colonnes de toutes les lignes appariées | 25 |
| Valeurs différentes (`Different values`) | Valeurs comparées qui diffèrent | 3 |

Les nombres tombent toujours juste : les lignes de la référence sont les lignes supprimées plus
les lignes appariées, et les lignes comparées sont les lignes ajoutées plus les lignes appariées.
Avec `--key`, les lignes écartées parce que leur clé est répétée s’ajoutent de chaque côté.

## La nature d’une différence

Chaque valeur différente a une seule nature : ce que ses deux textes prouvent, jamais pourquoi ils
diffèrent. Les natures sont essayées dans cet ordre et la première qui convient l’emporte.

| Nature | Libellé (dans le résumé) | Exemple |
| --- | --- | --- |
| `emptied` | Valeur vidée (`Emptied`) | `12` devient vide, ou seulement des espaces |
| `filled` | Valeur remplie (`Filled`) | Une valeur vide devient `12` |
| `whitespace` | Espaces (`Spaces`) | `New  York` devient `New York` |
| `case` | Casse (`Letter case`) | `PARIS` devient `Paris` |
| `accents` | Accents (`Accents`) | `Montréal` devient `Montreal` |
| `same_number` | Même nombre (`Same number`) | `3,50` devient `3.5` |
| `same_date` | Même date (`Same date`) | `2026-04-13` devient `13/04/2026` |
| `ambiguous_number` | Nombre ambigu (`Ambiguous number`) | `1,234` devient `1234` |
| `ambiguous_date` | Date ambiguë (`Ambiguous date`) | `03/04/2026` devient `2026-04-03` |
| `leading_zeros` | Zéros au début (`Leading zeros`) | `007` devient `7` |
| `other_number` | Autre nombre (`Other number`) | `149` devient `159`, ou `3.50` devient `350` |
| `other_date` | Autre date (`Other date`) | `2026-04-13` devient `2026-04-14` |
| `type_changed` | Type changé (`Type changed`) | `12` devient `N/A` : un nombre, une date et un texte sont trois types |
| `punctuation` | Ponctuation (`Punctuation`) | `Saint-Jean` devient `Saint Jean` |
| `other_text` | Autre texte (`Other text`) | Tout le reste |

- `case`, `accents` et `punctuation` couvrent aussi les différences plus légères : `MONTRÉAL`
  changé en `Montreal` est `accents`.
- `ambiguous_number` et `ambiguous_date` veulent dire qu’une valeur se lit de deux façons et que la
  réponse dépend de la lecture : `03/04/2026` est le 3 avril ou le 4 mars. Compare lit chaque valeur
  seule ; il n’utilise pas le reste de la colonne pour décider. Pour les dates, vous pouvez
  [donner l’ordre](#dates-qui-se-lisent-de-deux-façons).
- Un décimal simple est lu avec son point : `39.900` et `39.9` sont le même nombre.
- Seule une valeur vide, ou faite d’espaces, est vide : `N/A` et `NULL` sont du texte.

Un changement trouvé au moins deux fois dans une colonne, avec la même valeur avant et la même
après, est un **changement répété**. Leurs nombres sont exacts ; la page et le document JSON
donnent les 20 plus fréquents de chaque colonne.

### Dates qui se lisent de deux façons

`--date-order` dit comment lire une date comme `03/04/2026` : `dmy` pour le jour en premier, `mdy`
pour le mois en premier. La différence devient alors `same_date` ou `other_date` :

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order dmy
```

- **Sans cette option, ces dates restent ambiguës.** La commande les compte et nomme l’option :

  ```text
  Note: 2 different values are dates that read in two ways, such as 03/04/2026. Use --date-order dmy or --date-order mdy to settle them, or --date-order auto to search for the order.
  ```

- **Un seul ordre pour tous les fichiers**, la référence et le fichier de départ compris. Quand l’ordre
  dépend de la provenance de la ligne, [donnez-le selon la valeur d’une colonne](#un-ordre-pour-chaque-valeur-dune-colonne).
  Sinon, n’utilisez pas l’option quand une colonne mélange les deux ordres, ou quand un fichier écrit ses dates dans
  un autre ordre que les autres : des dates seraient mal lues, et compteraient comme une autre date
  ou comme une nouvelle différence qui n’en est pas une.
- **Compare avertit quand il voit les deux ordres.** `25/04/2026` ne se lit qu’avec le jour en
  premier et `04/26/2026` qu’avec le mois en premier. Quand une colonne a des dates des deux sortes,
  dans un même fichier ou d’un fichier à l’autre, la commande affiche un avertissement avec leurs
  nombres, avec ou sans l’option. La page et le document JSON le disent aussi. Seules les dates qui
  diffèrent entre deux fichiers sont regardées.

  ```text
  Warning: dates are written in both orders (column 'ordered': 1 day first and 1 month first in orders-mixed.csv). --date-order dmy or mdy would read some of the dates such as 03/04/2026 wrong: leave it out, or search for the column that gives the order with --date-order auto.
  ```

- **Elle ne tranche que les dates qui se lisent de deux façons.** `25/04/2026` n’a qu’une lecture et
  la garde, quel que soit l’ordre. Les nombres ne changent pas.

### Un ordre pour chaque valeur d’une colonne

Les fichiers assemblés à partir de plusieurs sources mélangent souvent les deux ordres, mais chaque
source garde le sien. Quand une colonne nomme la source, `--date-order-by` lit les dates de chaque
ligne dans l’ordre de sa valeur :

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order-by source --date-order east=dmy --date-order west=mdy
```

- **Un `--date-order VALUE=dmy` ou `VALUE=mdy` par valeur.** Les valeurs sont des textes exacts, casse
  et espaces compris ; `=dmy` vaut pour les cellules vides.
- **La valeur est lue dans la référence**, et donne l’ordre de toutes les dates de la ligne, dans la
  référence, le fichier de départ et les fichiers comparés. Une valeur fausse dans un autre fichier ne
  change rien.
- **Rien n’est deviné.** Les dates des lignes qui ont une autre valeur restent ambiguës et sont
  comptées. Ajoutez `--date-order dmy` ou `--date-order mdy`, sans valeur, pour donner un ordre à ces
  lignes.
- **Elle ne tranche que les dates qui se lisent de deux façons**, comme `--date-order` seule.

Le résumé, la page et le document JSON disent ce que chaque ordre a fait. Pour chaque valeur et chaque
fichier, ils comptent les dates tranchées, celles encore ambiguës et celles contraires à l’ordre, qui ne
se lisent que dans l’autre. Seules les dates qui diffèrent entre deux fichiers sont comptées :

```text
Dates by order, among those that differ from the reference
                                      Rows     Settled   Ambiguous    Contrary
  'east' (dmy)                           2
    orders-clean.csv                                 1           0           0
  'west' (mdy)                           2
    orders-clean.csv                                 1           0           0
  other values (no order)                1
    orders-clean.csv                                 0           1           0
```

- **La règle est vérifiée.** Compare avertit quand une valeur n’est pas dans la référence, et quand des
  dates de ses lignes ne se lisent que dans l’autre ordre. L’avertissement sur les deux ordres d’une
  colonne disparaît alors, puisque la règle les explique.

  ```text
  Warning: some dates read only in the other order than the one of their row: 'east' (mdy), 1 in orders-clean.csv. The dates such as 03/04/2026 of these rows may be read wrong and count as another date: check the orders given.
  ```

- **Un seul ordre par ligne, dans tous les fichiers.** Si un nettoyage a écrit les dates d’une source
  dans l’ordre contraire, elles sont mal lues, et seule une date qui n’a qu’une lecture le révèle. Une
  date écrite `2026-04-03` n’a pas ce problème.
- **La commande s’arrête avant de lire les lignes** quand la colonne n’est pas dans l’en-tête, quand une
  valeur est donnée deux fois, ou quand une valeur est donnée sans `--date-order-by`.

### Laisser Compare chercher l’ordre

Quand vous ne connaissez pas les ordres, `--date-order auto` les cherche dans la référence et dans le
fichier de départ, avant la comparaison :

```console
tabalyst compare orders.csv orders-clean.csv --key id --date-order auto
```

```text
Date order   by column 'source': dmy for 'east', mdy for 'west'
             found by --date-order auto
             same as --date-order-by source --date-order east=dmy --date-order west=mdy
```

- **Seules les dates à une seule lecture prouvent un ordre.** `25/04/2026` prouve le jour en premier et
  `04/26/2026` le mois en premier. Un ordre demande 10 lignes d’un même fichier qui le prouvent, et aucune
  date contraire.
- **Un seul ordre quand toutes les preuves concordent.** C’est alors celui de toutes les lignes, sans
  colonne.
- **Une colonne quand les deux ordres sont là.** Compare garde une colonne qui les explique sans une seule
  date contraire. Quand plusieurs colonnes conviennent, il garde celle qui tranche le plus de dates, puis
  celle qui a le moins de valeurs, et nomme les autres. La clé, les colonnes de dates et celles qui ont
  plus de 1 000 valeurs sont écartées.
- **La colonne que vous connaissez.** Avec `--date-order-by source --date-order auto`, seul l’ordre de
  chaque valeur est cherché. Une date contraire écarte alors sa valeur, et pas les autres.
- **Les fichiers comparés ne prouvent rien** : un nettoyage a pu inverser le jour et le mois. Les dates des
  colonnes données à `--ignore` ne prouvent rien non plus.

Les ordres trouvés servent ensuite comme si vous les aviez donnés. Le résumé, la page et le document JSON
montrent les lignes qui prouvent chaque ordre, et les options qui donnent le même résultat sans
recherche :

```text
Proofs of the date order: rows with a date that reads in one order only
                                 Day first Month first
  'east' (dmy)
    orders.csv                          16           0
  'west' (mdy)
    orders.csv                           0          16
```

- **Rien n’est trouvé sans assez de preuves.** Les dates restent ambiguës et sont comptées, et un
  avertissement dit pourquoi :

  ```text
  Warning: --date-order auto found no order: the dates are written in both orders and no column explains them without a contrary date. The dates such as 03/04/2026 stay ambiguous. If you know the column, name it with --date-order-by COLUMN: the order of each value is then searched for on its own.
  ```

- **La recherche lit une fois de plus la référence et le fichier de départ**, environ 20 secondes pour un
  fichier d’un million de lignes et 50 colonnes. Sans `auto`, rien n’est cherché.
- **Un ordre qui change d’une colonne de dates à l’autre**, ou qui dépend de deux colonnes à la fois, n’est
  pas trouvé.

## Ignorer une colonne ou accepter un écart

Deux options disent ce qui n’est pas une différence pour vous. Sans elles, rien ne change. Dans le
premier exemple, le stock bouge tous les jours et un prix peut être faux d’un centime :

```console
tabalyst compare products.csv products-new.csv --ignore stock --tolerance price=0.01
```

```text
Matching     by row order
Ignored      stock
Tolerance    0.01 for price
Method       memory

Rows
  Reference rows                         6
  Compared rows                          5
  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            4  (80.00% of 5)
      Within the tolerance               1
    Modified                             1  (20.00% of 5)
  Added rows                             0

Values
  Reference values                      30
  Compared values                       20
  Different values                       1  (5.00% of 20)
  Within the tolerance                   1  (5.00% of 20)

Different values by nature
  Other number                           1  (100.00% of 1)

Different values by column
  price                                  1

Values within the tolerance by column
  price                                  1  (largest gap 0)
```

Le produit 105, dont seul le stock a changé, est maintenant inchangé. Le produit 103 aussi, dont le
prix est écrit `3.5` au lieu de `3.50` : il est compté à part, dans la tolérance.

### Ignorer une colonne

`--ignore COLUMN` écarte une colonne, comme une date de mise à jour ou un identifiant technique.
Répétez l’option pour chaque colonne.

- **Ses valeurs ne sont pas comparées**, dans aucun fichier, fichier de départ compris. Elles n’ont
  ni nombre, ni nature, ni statut, et n’aident pas à apparier les lignes par ordre.
- **Les résultats nomment les colonnes ignorées**, dans le résumé, en haut de chaque page et dans le
  document JSON. Une colonne ignorée n’est jamais donnée avec 0 différence : Compare n’a pas regardé.
- **Ses valeurs restent visibles** dans les lignes supprimées et ajoutées, où la page la marque comme
  ignorée.
- **Deux lignes de même clé** qui ne diffèrent que par une colonne ignorée sont des copies exactes.
- **Les fichiers doivent toujours avoir les mêmes colonnes dans le même ordre**, les colonnes
  ignorées aussi.
- **Une colonne inconnue est une erreur**, trouvée avant la lecture des fichiers, comme la colonne
  clé.

### Accepter un écart entre deux nombres

`--tolerance` donne le plus grand écart qui n’est pas une différence, ce nombre compris : `0.01` pour
toutes les colonnes, `weight=0.5` pour une seule. Répétez l’option pour nommer plusieurs colonnes ;
la tolérance d’une colonne l’emporte sur celle de toutes les colonnes.

```console
tabalyst compare a.csv b.csv --key id --tolerance 0.01 --tolerance weight=0.5
```

- **L’écart est absolu et exact.** Il est calculé sur des nombres décimaux, sans arrondi : `0.1` et
  `0.3` ont un écart d’exactement `0.2`. Il n’y a pas de tolérance en pourcentage.
- **Une tolérance est un nombre simple**, avec un point décimal, à partir de 0 : `--tolerance 0`
  accepte le même nombre écrit autrement.
- **Rien n’est fusionné en silence.** Une valeur dans la tolérance n’est pas une valeur différente, et
  n’est pas non plus une valeur identique : chaque colonne donne le nombre de ces valeurs et leur plus
  grand écart. Une ligne sans autre changement est inchangée, et le nombre de ces lignes est donné.
- **Seuls deux nombres ont un écart.** Une date, un texte, une valeur vide, un nombre avec une unité ou
  un signe comme `5%`, et un nombre qui se lit de deux façons comme `1,234` sont comparés comme avant.
- **Les lignes sont appariées avant la tolérance.** Sans `--key`, deux lignes sont prises pour une
  seule ligne modifiée quand la moitié de leurs textes sont égaux, quelle que soit la tolérance. Deux
  lignes d’un fichier de même clé ne sont des copies exactes que si leurs textes sont les mêmes.
- **Avec [`--start`](#ce-que-devient-un-fichier-de-départ)**, une valeur dans la tolérance compte comme
  correcte, au départ et maintenant. Une valeur qui était différente et qui est maintenant dans la
  tolérance a son propre statut, `repaired_within_tolerance` : `repaired` veut toujours dire
  exactement le texte de la référence.

## Apparier les lignes par ordre ou par clé

Par défaut, les lignes sont appariées **selon leur ordre**. Cela convient à un fichier modifié sur
place : des lignes retirées, des valeurs changées. Deux lignes qui diffèrent sont prises pour une
seule ligne modifiée quand au moins la moitié de leurs valeurs sont égales. En dessous, la ligne
de la référence compte comme supprimée et la ligne comparée comme ajoutée.

Si l’ordre des lignes a changé, par exemple après un tri, utilisez `--key` avec une colonne qui
identifie chaque ligne :

```console
tabalyst compare products.csv products-sorted.csv --key id
```

Deux lignes de même clé sont toujours appariées, même très différentes. Ici,
`products-sorted.csv` contient les lignes de `products-new.csv` dans l’ordre inverse, plus un
nouveau produit. Par clé, Compare trouve ce qui a vraiment changé :

```text
Matching     by key column 'id'

  Deleted rows                           1  (16.67% of 6)
  Matched rows                           5
    Unchanged                            2  (40.00% of 5)
    Modified                             3  (60.00% of 5)
  Added rows                             1
```

Par ordre, les deux mêmes fichiers donnent 5 lignes supprimées et 5 lignes ajoutées. Beaucoup de
lignes supprimées et ajoutées à la fois sont souvent le signe qu’il faut une clé.

La clé est une seule colonne, présente dans tous les fichiers.

### Clés répétées

Quand un fichier contient plusieurs fois la même clé, Compare avertit et continue. Dans chaque
fichier, seule la **première ligne** d’une clé est comparée. Les suivantes sont écartées, et
comptées à part des lignes supprimées, ajoutées et modifiées :

- une **copie exacte** (`exact copy`) est identique à la première ligne de sa clé dans le même
  fichier ;
- un **conflit** (`conflict`) en diffère par au moins une valeur.

Ici, `products-merged.csv` contient les lignes de `products-new.csv`, puis de nouveau le produit
102, inchangé, et le produit 103 avec un autre prix et un autre stock :

```text
  Matched rows                           5
  Added rows                             0

Rows left out: their key came earlier in the file
  Reference rows                         0  (exact copies 0, conflicts 0)
  Compared rows                          2  (exact copies 1, conflicts 1)
```

La commande affiche aussi un avertissement, et son code de sortie reste `0` :

```text
Warning: key column 'id' repeats values. Only the first row of each key is compared; rows left out: 2 in products-merged.csv (exact copies 1, conflicts 1).
```

La page et le document JSON montrent ces lignes et, pour un conflit, les valeurs qui diffèrent.
Les lignes sans clé partagent la clé vide : la première est comparée, et leur nombre est donné.
Beaucoup de conflits sont souvent le signe que la colonne n’est pas une clé. Pour trouver les
lignes répétées d’un seul fichier, utilisez [Tabalyst Dedup](../dedup/index.md).

### Clés probablement modifiées

Une ligne dont la clé a changé est une ligne supprimée et une ligne ajoutée. Avec `--key`, Compare
cherche ces lignes parmi les lignes supprimées et les lignes ajoutées, sans aucune option. Ici,
`products-keys.csv` est `products.csv` avec deux clés réécrites, `0102` et `0105`, une clé
remplacée, `P-104`, et un autre prix pour le produit 102 :

```text
  Deleted rows                           3  (50.00% of 6)
  Matched rows                           3
  Added rows                             3

Probable key changes, counted above as deleted and added
  Same row, other key                    3  (100.00% of 3 deleted rows)
    Same content                         2
    Same key rewritten                   2
    Both                                 1
```

La commande affiche aussi un avertissement :

```text
Warning: the key 'id' of some rows was probably changed: 3 in products-keys.csv. Each of them is still counted as a deleted row and an added one.
```

Deux indices sont comptés à part, et une paire peut avoir les deux :

- **Même contenu** (`Same content`) : toutes les autres valeurs comparées sont identiques. La ligne
  doit avoir au moins deux autres valeurs non vides, car des lignes moins remplies se ressemblent
  souvent par hasard.
- **Même clé réécrite** (`Same key rewritten`) : seuls les espaces, la casse ou les zéros en tête de
  la clé diffèrent, comme `102` et `0102`. Les autres valeurs peuvent avoir changé.

Ce qu’il faut savoir avant de les lire :

- **Aucun compte ne change.** Ces lignes restent parmi les lignes supprimées et les lignes ajoutées,
  et leurs valeurs ne sont pas comparées.
- **Une paire n’est donnée que si aucune autre ligne ne convient.** Quand plusieurs lignes
  conviennent, ou quand les deux indices se contredisent, les lignes sont comptées comme non
  départagées et ne sont dans aucune paire.
- **`--ignore` et `--tolerance` s’appliquent** : une colonne ignorée ne compte pas, et un nombre dans
  la tolérance de sa colonne est identique.
- **Certaines lignes ne peuvent pas être retrouvées** : celles dont la clé a été remplacée et dont le
  contenu a aussi changé. Les lignes écartées parce que leur clé est répétée ne sont pas cherchées.

La page a une section avec les paires de chaque indice, la nature des changements de clé, et les clés
avant et après.

## Plusieurs fichiers face à une référence

Donnez plusieurs fichiers après la référence pour les voir côte à côte,
par exemple le même fichier nettoyé de plusieurs façons. Ici, `products-shop.csv` est une autre
version de `products.csv` :

```console
tabalyst compare products.csv products-new.csv products-shop.csv --key id --label Site --label Shop
```

```text
Tabalyst Compare
---------------------------------------------------------------
Reference    products.csv (6 rows)
Compared     [1] Site
             [2] Shop
Columns      5 (same structure)
Matching     by key column 'id'
Method       memory

                                       [1]         [2]
  Compared rows                          5           7
  Deleted rows                           1           0
  Matched rows                           5           6
    Unchanged                            2           3
    Modified                             3           3
  Added rows                             0           1
  Compared values                       25          30
  Different values                       3           3
    Of the compared values          12.00%      10.00%

Different values by nature
  Emptied                                0           1
  Letter case                            0           2
  Same number                            1           0
  Other number                           2           0
```

- **Chaque fichier est comparé à la référence seule**, jamais aux autres fichiers. Ses nombres
  sont les mêmes que dans une comparaison à part.
- **`--key` est obligatoire.** Un appariement par ordre n’est pas assez sûr pour mettre des
  fichiers côte à côte.
- **L’ordre est le vôtre.** Les fichiers sont montrés dans l’ordre où vous les donnez. Compare
  donne des nombres et des parts, jamais une note ni un classement.
- **`--label` nomme un fichier** dans les résultats. Donnez-la une fois par fichier, dans le même
  ordre. Sans elle, un fichier porte son propre nom, suivi de sa position quand plusieurs fichiers
  ont le même nom : `products.csv (2)`.
- **Au plus 20 fichiers.** Un fichier donné deux fois, ou la référence donnée de nouveau parmi les
  fichiers à comparer, est une erreur.
- **Les valeurs différentes sont comptées sur les lignes appariées de chaque fichier.** Un fichier
  qui a perdu beaucoup de lignes a moins de valeurs à vérifier : lisez aussi ses lignes supprimées.

Il y a un seul document et une seule page pour tous les fichiers, nommés d’après la référence et
écrits à côté d’elle : `products.compare.json` et `products.compare.html`. La page donne les
nombres, les natures et les colonnes avec une colonne par fichier, puis les lignes de chaque
fichier. Avec `--details`, les pages sont communes aussi : `charts-overview.html` compare les
fichiers sur les mêmes échelles, chaque colonne modifiée a une page pour tous les fichiers, et
`rows.html` se filtre par fichier.

## Ce que devient un fichier de départ

`--start` ajoute un troisième fichier : celui dont viennent les fichiers
comparés. La référence est la bonne version, le fichier de départ a des différences avec elle, et
chaque fichier comparé est le fichier de départ après un nettoyage. Compare dit alors ce qui a été
réparé, ce qui ne l’a pas été et ce qui est nouveau.

Ici, `products-import.csv` est une copie abîmée de `products.csv` :

```text
id,name,category,price,stock
101,DESK LAMP,Lighting,39.90,12
102,Office chair,Furniture,149,4
103,Notebook A5,Paper,,260
104,Monitor stand,furniture,45.00,18
105,USB hub,Electronics,24.90,31
```

et `products-fixed.csv` est cette copie après un nettoyage :

```text
id,name,category,price,stock
101,Desk lamp,Lighting,39.90,13
102,Office chair,Furniture,149,4
103,Notebook A5,Paper,0,260
104,Monitor stand,Furniture,45.00,18
106,Whiteboard,Furniture,89.00,7
```

```console
tabalyst compare products.csv products-fixed.csv --start products-import.csv --key id
```

Le résumé se termine par :

```text
Since the starting file products-import.csv
Rows
  In the three files                     4
  Lost since the start                   1
  Missing at the start                   1
    Restored                             1
  Added at the start                     0
    Removed                              0
  Duplicates at the start                0
    Duplicates removed                   0
Values of the rows in the three files
  Different at the start                 4
    Repaired                             2
      Share                         50.00%
    Not touched                          1
      Share                         25.00%
    Changed, still different             1
      Share                         25.00%
  Correct at the start                  16
    New difference                       1
      Share                          6.25%
    Reformatted date                     0
      Share                          0.00%
  Emptied since the start                0
```

Chaque valeur qui diffère de la référence, au départ ou maintenant, a un seul statut :

| Statut | Libellé (dans le résumé) | Référence | Départ | Comparé |
| --- | --- | --- | --- | --- |
| `repaired` | Réparée (`Repaired`) | `Desk lamp` | `DESK LAMP` | `Desk lamp` |
| `repaired_within_tolerance` | Réparée dans la tolérance (`Repaired within tolerance`), avec [`--tolerance`](#accepter-un-écart-entre-deux-nombres) seulement | `3.50` | vide | `3.49` |
| `untouched` | Non touchée (`Not touched`) | `149.00` | `149` | `149` |
| `still_different` | Changée, toujours différente (`Changed, still different`) | `3.50` | vide | `0` |
| `new` | Nouvelle différence (`New difference`) | `12` | `12` | `13` |
| `reformatted` | Date reformatée (`Reformatted date`) | `2026-04-25` | `2026-04-25` | `25/04/2026` |

- **Les lignes et les valeurs sont comptées à part.** Une valeur n’a un statut que dans les lignes
  présentes dans les trois fichiers. Une ligne absente d’un fichier compte comme une ligne, jamais
  comme une ligne de valeurs altérées : ici, le produit 105 est perdu et le produit 106 est
  rétabli.
- **Chaque part vient avec ses nombres.** Les deux derniers statuts sont une part des valeurs
  correctes au départ, les autres une part des valeurs différentes au départ.
  Dans l’exemple, 2 sur 4 font 50 % et 1 sur 16 fait 6,25 %.
- **Lisez aussi les lignes perdues.** Un fichier qui a perdu des lignes a moins de différences à
  réparer : ses parts ne portent que sur les lignes qu’il a encore.
- **Une valeur est réparée quand elle est exactement celle de la référence.** `3.5` au lieu de
  `3.50` reste une différence, sauf si `--tolerance` l’accepte.
- **Une date reformatée n’est pas une nouvelle différence.** La valeur était correcte au départ et
  reste la même date, écrite autrement. Une date ambiguë reste une nouvelle différence tant que
  [`--date-order`](#dates-qui-se-lisent-de-deux-façons) ne la tranche pas, pour toutes les lignes ou
  [selon la valeur d’une colonne](#un-ordre-pour-chaque-valeur-dune-colonne).
- **Les valeurs vidées sont montrées à part** : celles qui avaient un texte au départ et n’en ont
  plus, alors que la référence en a un. Elles sont déjà comptées dans les statuts, parmi les
  nouvelles différences ou les valeurs changées, toujours différentes.
- **Un doublon est une ligne qui répète une clé plus souvent que la référence.** Les doublons
  supprimés sont une part des doublons au départ. Ils sont comptés par clé : peu importe laquelle
  des lignes a été supprimée.
- **`--key` est obligatoire**, même avec un seul fichier comparé.
- **Avec plusieurs fichiers**, chacun est lu face au même fichier de départ, côte à côte, dans
  l’ordre où vous les donnez. Compare donne des nombres et des parts, jamais une note ni un
  classement.
- **Le fichier de départ est seulement lu**, comme les autres. Il ne peut être ni la référence ni
  l’un des fichiers comparés.

Par exemple, `orders-import.csv` est une copie de `orders.csv` avec un client en minuscules, sur
deux lignes identiques. Le nettoyage l’a réparé, mais a écrit chaque date avec le jour en premier :

```console
tabalyst compare orders.csv orders-clean.csv --start orders-import.csv --key id --date-order dmy
```

```text
Since the starting file orders-import.csv
Rows
  In the three files                     3
  Lost since the start                   0
  Missing at the start                   0
    Restored                             0
  Added at the start                     0
    Removed                              0
  Duplicates at the start                1
    Duplicates removed                   1
      Share                        100.00%
Values of the rows in the three files
  Different at the start                 1
    Repaired                             1
      Share                        100.00%
    Not touched                          0
      Share                          0.00%
    Changed, still different             0
      Share                          0.00%
  Correct at the start                   8
    New difference                       0
      Share                          0.00%
    Reformatted date                     3
      Share                         37.50%
  Emptied since the start                0
```

Sans `--date-order`, deux de ces trois dates comptent comme de nouvelles différences, parce que
`03/04/2026` et `06/05/2026` se lisent de deux façons.

La page a une section **Depuis le départ** : les valeurs, les lignes, les réparations par nature de
la différence au départ, avec les doublons, et par colonne. Le tableau des colonnes se trie par
chaque nombre et se filtre par nom, par nature et par statut ; le filtre par statut s’applique aussi
à ses exemples des trois valeurs. Les tableaux de lignes disent si le fichier de départ a la ligne,
et les lignes modifiées montrent sa valeur. Avec `--details`, `charts-overview.html` dessine les
statuts, les réparations par nature et par colonne, et les nouvelles différences à côté des dates
reformatées, puis par nature ; chaque colonne qui diffère au départ ou maintenant a une page.

## Graphiques et pages de détails

`--details` écrit aussi des pages dans un dossier à côté de la page web,
qui y mène par des liens :

```console
tabalyst compare products.csv products-new.csv --details
```

```text
products-new.compare.html
products-new.compare/charts-overview.html
products-new.compare/rows.html
products-new.compare/col-04-price.html
products-new.compare/col-05-stock.html
```

| Page | Contenu |
| --- | --- |
| `charts-overview.html` | Les différences par nature ; une carte de chaleur des colonnes modifiées par nature, en part ou en nombre ; la place des lignes supprimées, modifiées et ajoutées dans les fichiers ; combien de valeurs diffèrent dans chaque ligne modifiée |
| `rows.html` | Les lignes modifiées, supprimées et ajoutées, les clés probablement modifiées et les clés répétées, avec un filtre par texte, par sorte et, avec `--start`, par statut. Elle contient les lignes gardées en exemple, jusqu’à `--max-examples` de chaque sorte |
| `col-<position>-<name>.html` | Une page par colonne qui a une différence : ses natures, ses changements répétés, les [écarts](#écarts-entre-les-nombres-et-entre-les-dates) entre ses nombres ou ses dates, et des exemples avant et après |

- **Une barre latérale**, sur chaque page, liste ses sections, la page principale, les pages de
  détails et les colonnes qui en ont une. Elle change aussi le thème et imprime. Sur un petit
  écran, elle devient une barre en haut de la page. Sans `--details`, la page principale l’a
  aussi, avec ses sections seulement.
- **Chaque graphique a un tableau** avec les mêmes chiffres.
- **Les graphiques demandent une connexion réseau.** Les pages qui en ont chargent Apache ECharts
  depuis un CDN, dans une version précise vérifiée par son empreinte. Aucune donnée de la page
  n’est envoyée. Sans connexion, un message remplace chaque graphique et les tableaux restent. La
  page principale et `rows.html` ne chargent rien de l’extérieur.
- **Au plus 100 colonnes ont une page**, celles qui ont le plus de différences, car chaque page
  pèse environ 300 Ko. La carte de chaleur dessine les 50 colonnes qui ont le plus de différences.
  Les tableaux de la page principale et de la vue d’ensemble contiennent toutes les colonnes
  modifiées.
- **Les positions** sont comptées dans au plus 200 tranches d’enregistrements qui se suivent. Des
  changements proches les uns des autres dans le fichier forment un groupe de barres.
- **Relancer la commande** remplace ces pages et supprime celles qui ne sont plus écrites, même
  sans `--details`. Elle ne supprime jamais un fichier que Compare n’a pas écrit. Avec
  `--no-html`, aucune page n’est écrite ni supprimée.

### Écarts entre les nombres et entre les dates

La page d’une colonne dit de combien ses valeurs ont changé : la valeur après moins la valeur avant,
pour les différences de nature `other_number` et `other_date`.

- **Les chiffres** : combien de nombres ont augmenté et diminué, ou combien de dates sont plus tardives
  et plus anciennes, avec le plus petit et le plus grand écart.
- **Le graphique** : les différences par intervalle, des deux côtés de 0. Les intervalles ne changent
  jamais, pour que les colonnes et les fichiers se lisent sur une même échelle : 1, 2, 5, 10, 20, 50 et
  ainsi de suite pour les nombres, à partir de 0,01 ; moins de 1 jour, 1 jour, 2 à 7, 8 à 30, 31 à 365 et
  plus de 365 jours pour les dates. Ils n’ont pas tous la même largeur : la longueur d’une barre est un
  nombre de différences.
- **Les écarts les plus fréquents** : les écarts exacts trouvés au moins deux fois, comme `+100` ou
  `+1 jour`, 20 au plus. Leurs nombres sont exacts.
- **Une valeur qui se lit de deux façons n’a pas d’écart.** Ces différences sont comptées à part, comme
  celles entre deux heures sans date. [`--date-order`](#dates-qui-se-lisent-de-deux-façons) tranche pour
  les dates.
- **Une valeur dans la tolérance n’a pas d’écart ici** : ce n’est pas une différence.
- **L’écart est toujours mesuré avec la référence**, même avec `--start`. Avec plusieurs fichiers, chacun
  a son graphique, sur les mêmes intervalles et la même échelle.

## Comparer les colonnes de plusieurs fichiers

`--columns` compare les colonnes au lieu des lignes. Utilisez cette option pour des fichiers de
structure semblable et de contenu différent, comme des exports annuels, où apparier les lignes
n’a pas de sens :

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns
```

La commande prend de 2 à 20 fichiers et compare chacun au précédent, dans l’ordre où vous les
donnez. Elle affiche un résumé et écrit `2023.columns.json` et la page web
`2023.columns.html` à côté du premier fichier :

```text
Tabalyst Compare, columns
---------------------------------------------------------------
Files        [1] 2023.csv
             [2] 2024.csv
             [3] 2025.csv
Columns      9: 3 changed, 2 without a change found, 4 not in every file
Each file is compared with the previous one.

                                       [1]         [2]         [3]
  Rows                               1,000       1,200       1,100
  Columns                                7           8           7
    Added                                -           1           1
    Removed                              -           0           2
    Changed                              -           3           3
      Missing values                     -           1           1
      Range of numbers                   -           1           1
      Range of dates                     -           1           1
      New values                         -           1           1

Columns with a change
  order_date                       present    1 change    1 change
  status                           present    1 change    1 change
  amount                           present   2 changes   2 changes
  country                          present        same     removed
  note                             present        same     removed
  channel                                -       added        same
  country_code                           -           -       added
```

- **Les colonnes sont associées par leur nom exact**, quel que soit leur ordre. Une colonne
  absente d’un fichier n’arrête pas la commande. Une colonne renommée apparaît comme retirée, puis
  ajoutée. Quand un fichier répète un nom, la première colonne de ce nom va avec la première des
  autres fichiers, la deuxième avec la deuxième, et ainsi de suite.
- **Tous les chiffres viennent de [Tabalyst Scan](../scan/index.md)**, lancé sur chaque fichier
  avec les mêmes réglages : type, valeurs manquantes, valeurs distinctes, puis minimum, maximum,
  moyenne et médiane pour une colonne de nombres, première et dernière date pour une colonne de
  dates, et les valeurs avec leur nombre et leur part pour une colonne dont la liste de valeurs
  est courte. C’est une colonne que Scan classe comme catégorielle, ou un texte d’au plus
  49 valeurs, présentes deux fois en moyenne. Aucun scan n’est enregistré.
- **Une colonne est changée** quand son type, sa part de valeurs manquantes, son minimum ou son
  maximum, sa première ou sa dernière date, ou sa liste de valeurs n’est pas la même que dans le
  fichier précédent. Toute différence compte, il n’y a pas de seuil. Les valeurs distinctes, la
  moyenne et la médiane sont affichées avec leur écart et ne marquent pas une colonne. Compare ne
  donne pas de note, et ne dit pas si un changement est un problème.
- **Une valeur n’est dite nouvelle ou disparue que si la liste du fichier qui ne l’a pas est
  complète.** Scan liste les 100 valeurs les plus fréquentes d’une colonne. Au-delà, la page dit
  que ce n’est pas vérifiable. Les valeurs sont listées comme Scan les lit, sans les espaces
  autour.

La page a les nombres de chaque fichier, puis un tableau avec une ligne par colonne et une case
par fichier. Chaque ligne se déplie pour montrer les mesures et les valeurs. `--label`, donné une
fois par fichier, le premier compris, nomme les fichiers. `--output`, `--no-html`, `--language`,
`--delimiter`, `--encoding` et `--force` fonctionnent comme d’habitude. Les options propres aux
lignes, comme `--key`, sont refusées.

### Distributions des colonnes

Avec `--details`, `--columns` compte aussi comment les valeurs de chaque colonne se répartissent dans
chaque fichier :

```console
tabalyst compare 2023.csv 2024.csv 2025.csv --columns --details
```

La commande ajoute un dossier, `2023.columns/`, avec une page par colonne, et cette liste au résumé :

```text
Largest distribution shifts since the previous file
  order_date                       100.00%
  status                            23.83%
  amount                            20.06%
  country                            1.72%
  email                              1.05%
  channel                            0.08%
```

- **Une page a un graphique et un tableau.** Le graphique trace une courbe par fichier, ou des barres
  pour une liste de valeurs (une carte de chaleur au-delà de 4 fichiers), en part des valeurs
  présentes. Le tableau donne les comptes exacts. Les graphiques chargent Apache ECharts depuis un
  CDN ; la page principale ne charge rien.
- **Les intervalles sont les mêmes pour tous les fichiers.** Les nombres ont au plus 30 intervalles de
  même largeur. Quand une valeur extrême laisserait presque toutes les autres dans un seul, les bornes
  suivent les quantiles, et la page le dit. Les dates sont comptées par année, une colonne dont la
  liste de valeurs est courte par valeur, et tout autre texte par longueur.
- **L’écart de distribution va de 0 % à 100 %.** C’est la part des valeurs qui devraient changer
  d’intervalle pour passer de la distribution du fichier précédent à celle d’un fichier. La page
  principale a une colonne pour trier selon cet écart. Il n’a pas de seuil et ne marque pas une
  colonne comme changée. Il dépend des intervalles : comparez-le entre fichiers plutôt qu’entre
  colonnes. Les dates d’exports annuels ont un écart proche de 100 % chaque année, comme dans cet
  exemple, et c’est normal.
- **Un fichier n’est lu une seconde fois que si c’est nécessaire** : pour les colonnes de nombres qui
  ont plus de 100 000 valeurs distinctes, ou que Scan a cessé de compter. La progression et le résumé
  le disent. Cette lecture dure à peu près autant que le scan.

Une colonne dont les valeurs sont masquées n’a pas de distribution. Au plus 100 colonnes ont une page,
celles dont l’écart est le plus grand ; le document JSON contient toutes les distributions. Les autres
chiffres sont les mêmes avec et sans `--details`.

## Langue des pages

Les pages sont écrites en anglais par défaut. `--language fr` écrit en
français la page web, les pages de détails et leurs graphiques :

```console
tabalyst compare products.csv products-new.csv --language fr
```

Seuls les mots des pages changent, avec la façon d’écrire les nombres (`1 234`, `12,50 %`). Les
valeurs, les noms de colonnes, les noms donnés avec `--label`, les noms de fichiers et le document
JSON restent tels quels. Le résumé et les messages de la commande sont en anglais. Un résultat a
une seule langue : relancez la commande avec l’autre pour remplacer les pages, ou utilisez `-o`
pour garder les deux. Compare ne lit aucun fichier de configuration ; le réglage
`report.language` ne change donc pas ses pages. Cette documentation cite les libellés des pages en
français.

## Grands fichiers

Compare choisit comment lire les fichiers d’après leur taille et un budget de mémoire, 1 024 Mio
par défaut (`--memory-budget-mb`). La ligne `Method` dit ce qui a été utilisé.

| Méthode | Quand | Comment |
| --- | --- | --- |
| `memory` | Dix fois la taille de la référence, du fichier de départ et du plus grand fichier comparé tient dans le budget : environ 100 Mio de CSV en tout par défaut | Lit les fichiers en entier |
| `stream`, avec `--key` | Au-delà du budget | Indexe les lignes de la référence par clé, en mémoire puis dans une base temporaire sur le disque, supprimée à la fin. Les nombres sont les mêmes qu’avec `memory` |
| `stream`, par ordre | Au-delà du budget | Lit les deux fichiers ligne par ligne et garde en avance une fenêtre de lignes de la référence |

Par ordre, `stream` ne reconnaît pas un bloc de lignes supprimées plus long que sa fenêtre : ces
lignes et celles qui les suivent comptent alors comme supprimées et ajoutées. Une note dans le
résumé dit quand les nombres peuvent être une estimation. Utilisez `--key` quand le fichier a une
clé, sinon un budget plus grand ou `--window`. Avec `memory`, une très longue suite de lignes
changées est aussi appariée de façon approximative ; la page et `reading.alignment` dans le
document JSON le disent.

Avec plusieurs fichiers comparés, la référence est lue une fois et les autres l’un après l’autre :
la mémoire n’augmente pas avec leur nombre. Le plus grand décide de la méthode pour tous.
Un fichier de départ est gardé avec la référence, dans le même budget.

Les changements répétés et les écarts répétés sont comptés exactement avec toutes les méthodes. Quand
ils sont trop nombreux pour le budget de mémoire, leur compte passe dans une base temporaire sur le
disque, supprimée à la fin. La recherche des clés modifiées fait de même.

`--method memory` ou `--method stream` impose le choix. Quand `memory` demande plus que le
budget, la commande pose la question avant de commencer ; hors d’un terminal, il lui faut
`--yes`.

## Le document JSON

`<name>.compare.json` a pour `format` `tabalyst.compare`, pour `format_version` `0.2.0` et pour
`format_revision` 6. Le format est expérimental. Il contient :

| Membre | Contenu |
| --- | --- |
| `settings` | Appariement, clé, `date_order` (`dmy`, `mdy` ou `null`), `date_order_by` (sa colonne, `column`, et l’ordre de ses valeurs, `orders`, ou `null`), `ignored_columns`, `tolerances`, budget de mémoire et limites des exemples |
| `columns` | Toutes les colonnes des fichiers, dans l’ordre, colonnes ignorées comprises |
| `reference` | Nom, taille, SHA-256, encodage, lignes et `keys` de la référence |
| `start` | Le fichier de départ comparé à la référence, avec les membres d’une entrée de `compared` ; `null` sans `--start` |
| `compared` | Une liste avec une entrée par fichier comparé, dans l’ordre où ils ont été donnés |
| `across_files` | Les fichiers pris ensemble : les natures et les colonnes, avec le nombre de fichiers (`files`) qui ont une différence |
| `mixed_dates` | Les colonnes dont les dates sont écrites dans les deux ordres de jour et de mois, avec les nombres `day_first`, `month_first` et `contradicting` (contraires à l’ordre de leur ligne) de chaque fichier ; vide quand il n’y en a pas. Avec `date_order_by`, seulement les colonnes qui ont une date contraire |
| `date_order_groups` | Pour chaque valeur de `date_order_by`, puis pour les autres lignes (`value` vaut `null`) : son ordre, ses lignes dans la référence (`rows`) et, pour chaque fichier, les dates `settled`, `ambiguous`, `day_first`, `month_first` et `contradicting` ; vide sans `--date-order-by` |
| `date_order_search` | Ce que `--date-order auto` a trouvé, `null` sans lui : le résultat (`outcome` : `by_column`, `one_order` ou `not_found`, avec sa raison, `problem`), la colonne (`column`), ses valeurs (`values`) avec leur ordre et les lignes qui le prouvent dans chaque fichier, les autres colonnes qui expliquent les ordres (`other_columns`) et les `options` qui donnent les mêmes ordres. Les ordres trouvés sont aussi dans `settings` |

Une entrée de `compared` contient :

| Membre | Contenu |
| --- | --- |
| `label` | Le nom du fichier dans les pages : celui donné avec `--label`, ou son nom de fichier |
| `file` | Les mêmes informations que `reference`, pour le fichier comparé |
| `reading` | Méthode, estimation de mémoire, fenêtre, index des clés et `alignment` : `exact`, ou `approximate` quand les nombres peuvent être une estimation |
| `notices` | Ce qu’il faut savoir avant de lire les nombres : un `code` et le nombre de lignes (`rows`) ou de valeurs (`values`) concernées, l’autre étant `null` |
| `rows` | `reference`, `compared`, `deleted`, `matched`, `unchanged`, `unchanged_tolerated`, `modified`, `added`, `reference_repeated` et `compared_repeated`, avec des parts |
| `values` | `reference`, `compared`, `different` et `tolerated`, les deux derniers avec leur part |
| `natures` | Le nombre (`count`), la part (`share`) et le nombre de colonnes (`columns`) de chaque nature trouvée |
| `columns` | Toutes les colonnes qui ne sont pas ignorées : leurs différences, leurs natures avec jusqu’à 3 exemples de chacune, leurs changements répétés (`transformations`), leur `tolerance`, et les valeurs qui y sont : `tolerated`, `tolerated_share` et `largest_tolerated_gap` ; et les écarts (`gaps`) entre ses nombres (`numbers`) et ses dates (`dates`) |
| `positions` | Où sont les lignes changées : `reference` donne les lignes `deleted` et `modified` par tranche, `compared` les lignes `added` |
| `modified_rows_by_changes` | Combien de lignes modifiées (`rows`) ont 1, 2, 3... valeurs différentes (`different`), avec leur part |
| `examples` | Des lignes `deleted`, `modified` et `added`, avec le `total` de chacune |
| `probable_key_changes` | Avec `--key`, les lignes supprimées probablement retrouvées parmi les lignes ajoutées, sous une autre clé ; `null` sinon |
| `repair` | Avec `--start`, ce que deviennent les différences du fichier de départ ; sinon `null` |

Avec `--key`, `keys` contient `distinct`, `repeated_keys`, `repeated_rows`, `exact_copies`,
`conflicts`, `empty_rows` et `examples` ; sinon, il vaut `null`. Une part va de 0 à 1, et vaut
`null` quand il n’y a rien à diviser. Les codes des avis sont `reference_keys_repeated`,
`compared_keys_repeated`, `reference_keys_empty`, `compared_keys_empty`,
`alignment_approximate`, `rows_added`, `keys_probably_changed` et `dates_ambiguous`.

Dans `settings`, `ignored_columns` liste les colonnes écartées. Elles ne sont dans aucune autre liste
de faits sur les colonnes, et n’ont jamais un nombre de 0 ; `values.compared` ne compte pas leurs
valeurs. Dans `tolerances`, `every` est la tolérance de toutes les colonnes, ou `null`, et `columns`
contient les colonnes qui ont la leur. Les tolérances et les écarts sont des textes, pour qu’un script
lise le nombre décimal exact. Avec `--ignore stock --tolerance price=0.01` :

```json
{
  "ignored_columns": ["stock"],
  "tolerances": {
    "every": null,
    "columns": [
      {
        "column": "price",
        "tolerance": "0.01"
      }
    ]
  }
}
```

`rows.unchanged_tolerated` compte, parmi les lignes inchangées, celles qui ont une valeur dans la
tolérance. Dans une colonne sans tolérance, `tolerance` vaut `null` et `tolerated` vaut 0.

Dans l’[exemple avec des clés modifiées](#clés-probablement-modifiées), `probable_key_changes` est, sans
ses exemples (`examples`) :

```json
{
  "pairs": 3,
  "deleted_share": 1.0,
  "added_share": 1.0,
  "same_content": 2,
  "rewritten_key": 2,
  "both": 1,
  "undecided_deleted": 0,
  "undecided_added": 0,
  "natures": [
    {
      "nature": "leading_zeros",
      "count": 2,
      "share": 0.6666666666666666
    },
    {
      "nature": "type_changed",
      "count": 1,
      "share": 0.3333333333333333
    }
  ]
}
```

`pairs` est `same_content` plus `rewritten_key` moins `both`. Un exemple a `reference_record` et
`compared_record`, la clé avant (`before`) et après (`after`), sa nature (`nature`), et les indices
`same_content` et `rewritten_key`.

Dans `gaps`, `numbers` vaut `null` dans une colonne sans deux nombres différents, et `dates` sans deux dates
différentes. `measured` est `increases` plus `decreases`, et les parts sont celles de `measured`. `intervals`
va du premier intervalle qui a un écart au dernier : la borne la plus proche de 0 est dans l’intervalle,
l’autre n’y est pas, et `null` veut dire sans borne. Pour les dates, les bornes sont `lower_days` et
`upper_days`, les écarts sont des durées ISO 8601 comme `P1D` ou `-PT2H`, et `not_measured` compte les heures
sans date.

Dans `positions`, un fichier est découpé en `slices` tranches de `rows_per_slice`
enregistrements, au plus 200. `listed` contient seulement celles qui ont un changement, avec leur
`first_record` et leur `last_record`. Les lignes laissées de côté parce que leur clé est répétée
n’y sont pas comptées.

Dans `across_files`, `natures` donne le nombre (`count`) de chaque nature dans tous les fichiers, et
`columns` les valeurs différentes (`different`) de chaque colonne. Une différence trouvée dans deux
fichiers compte deux fois. Dans l’exemple à deux fichiers :

```json
{
  "column": "stock",
  "files": 2,
  "different": 2
}
```

Avec `--start`, `repair` contient `rows`, `values`, `natures`, `new_natures` et `columns`. Dans
l’exemple avec un fichier de départ, `values` est :

```json
{
  "different_at_start": 4,
  "repaired": 2,
  "repaired_within_tolerance": 0,
  "untouched": 1,
  "still_different": 1,
  "repaired_share": 0.5,
  "repaired_within_tolerance_share": 0.0,
  "untouched_share": 0.25,
  "still_different_share": 0.25,
  "new": 1,
  "new_share": 0.0625,
  "reformatted": 0,
  "reformatted_share": 0.0,
  "emptied": 0,
  "new_emptied": 0,
  "still_different_emptied": 0,
  "checked": 20,
  "correct_at_start": 16,
  "different_now": 3,
  "different_in_restored_rows": 0,
  "different_in_lost_rows": 0
}
```

- `different_at_start` est la somme des quatre premiers statuts, et `checked` celle de
  `different_at_start` et de `correct_at_start`.
- `different_now` réunit `untouched`, `still_different`, `new` et `reformatted`.
- `emptied` vaut `new_emptied` plus `still_different_emptied`, le premier compté dans `new`, le second
  dans `still_different`.
- `different_now` plus `different_in_restored_rows` donne `values.different` du fichier comparé ;
  `different_at_start` plus `different_in_lost_rows` donne celui de `start`.
- Dans `rows`, `matched_at_start` vaut `in_all` plus `lost`, `missing_at_start` vaut `restored`
  plus `still_missing`, et `added_at_start` vaut `added_kept` plus `added_removed` ; `added_new`
  compte les lignes ajoutées que le fichier de départ n’a pas.
- Dans `rows` aussi, `duplicates_at_start` vaut `duplicates_removed` plus `duplicates_kept`, et
  `duplicates_new` compte ceux que le fichier de départ n’a pas. `start_repeated` et
  `compared_repeated` comptent toutes les lignes écartées, même quand la référence répète la clé
  autant de fois.
- `natures` donne les statuts pour chaque nature du fichier de départ, `new_natures` les natures
  des nouvelles différences, et `columns` la même chose pour chaque colonne, avec des `examples`
  des trois valeurs.
- Dans `examples` du fichier comparé, une ligne supprimée ou ajoutée a `in_start`, et une valeur
  changée a `start` et `status` ; ils valent `null` sans `--start`, ou quand le fichier de départ
  n’a pas la ligne.

Dans `compared`, la colonne `price` du premier exemple est :

```json
{
  "column": "price",
  "different": 2,
  "matched_share": 0.4,
  "difference_share": 0.6666666666666666,
  "main_nature": "same_number",
  "natures": [
    {
      "nature": "same_number",
      "count": 1,
      "share": 0.5,
      "examples": [
        {
          "reference_record": 3,
          "compared_record": 3,
          "key": null,
          "before": "3.50",
          "after": "3.5"
        }
      ]
    },
    {
      "nature": "other_number",
      "count": 1,
      "share": 0.5,
      "examples": [
        {
          "reference_record": 2,
          "compared_record": 2,
          "key": null,
          "before": "149.00",
          "after": "159.00"
        }
      ]
    }
  ],
  "transformations": {
    "distinct": 2,
    "repeated": 0,
    "covered": 0,
    "listed": []
  },
  "tolerance": null,
  "tolerated": 0,
  "tolerated_share": 0.0,
  "largest_tolerated_gap": null,
  "gaps": {
    "numbers": {
      "measured": 1,
      "increases": 1,
      "increases_share": 1.0,
      "decreases": 0,
      "decreases_share": 0.0,
      "ambiguous": 0,
      "distinct": 1,
      "repeated": 0,
      "covered": 0,
      "smallest": "10",
      "largest": "10",
      "listed": [],
      "intervals": [
        {
          "lower": "10",
          "upper": "20",
          "count": 1,
          "share": 1.0
        }
      ]
    },
    "dates": null
  }
}
```

Les enregistrements sont numérotés à partir de 1, la première ligne après l’en-tête. Le document
et la page gardent les 100 premières lignes supprimées, ajoutées, copies exactes et conflits, et
100 lignes modifiées choisies pour que chaque nature en ait ; `--max-examples` change ce nombre.
Les nombres portent toujours sur les fichiers entiers.

### Le document de `--columns`

`<name>.columns.json` est un autre document : `format` `tabalyst.compare.columns`,
`format_version` `0.2.0` et `format_revision` 2. Il est expérimental lui aussi. Il contient :

| Membre | Contenu |
| --- | --- |
| `settings` | Séparateur, exposition des valeurs sensibles et `max_listed_values` |
| `summary` | Les colonnes `changed` et `unchanged` présentes dans tous les fichiers, et celles `in_some_files` |
| `files` | Nom, libellé, taille, SHA-256, encodage, lignes et colonnes de chaque fichier, et `since_previous` : l’écart de lignes, les colonnes ajoutées, retirées et changées |
| `columns` | Une entrée par nom de colonne, avec `by_file` et `values` |

Dans `by_file`, `facts` contient les mesures de la colonne dans un fichier, et `since_previous` son
`status` (`added`, `removed`, `changed`, `unchanged` ou `absent`), les codes de ses `changes` et
les écarts. Les valeurs nouvelles et disparues ont un `status` : `complete`, `partial` quand il
peut y en avoir d’autres, ou `not_verifiable`. Dans `values`, un `count` à `null` est une valeur
qui n’est pas listée dans un fichier dont la liste n’est pas complète.

Avec `--details`, `settings.distributions` vaut `true` et chaque colonne a ses `distributions` et son
`largest_shift`, qui valent `null` sinon. Une distribution a un `kind` (`numbers`, `years`, `lengths`
ou `values`), un `binning` (`each`, un intervalle par nombre ou par valeur, `equal` ou `quantiles`),
ses `intervals` et `by_file`. Un intervalle va de `lower` à `upper`, qu’il contient quand
`upper_included` vaut `true`. Pour `values`, `intervals` vaut `null` et les comptes suivent l’ordre des
`values` de la colonne. Dans `by_file`, `null` est un fichier sans la colonne ; `status` vaut
`counted`, `withheld` pour des valeurs masquées ou `not_counted` ; `source` vaut `scan` ou
`second_reading` ; `counts` et `shares` ont un chiffre par intervalle, `others` compte les valeurs qui
ne sont dans aucun intervalle, et `shift` est l’écart de distribution depuis le fichier précédent, de
0 à 1.

| Révision | Version | Changement |
| --- | --- | --- |
| 1 | 0.8.9 | Premier format |
| 2 | Depuis 0.8.10 | `distributions` et `largest_shift` dans chaque colonne, et `distributions` dans `settings` |

### Révisions du format

| Révision | Version | Changement |
| --- | --- | --- |
| 1 | 0.8.5 à 0.8.7 | Premier format : un seul fichier comparé, `by_column` avec le nombre de chaque colonne |
| 2 | 0.8.8 | `compared` est une liste et contient les résultats de chaque fichier ; `across_files`, les natures, les changements répétés, les clés répétées, les positions, les parts, les avis et le fichier de départ (`start`, `repair`) s’ajoutent ; `by_column` devient `columns`, et la méthode passe de `settings` à `reading` |
| 3 | 0.8.9 | La nature `ambiguous` devient `ambiguous_number` et `ambiguous_date`. Dans `repair`, le statut `reformatted` n’est plus compté dans `new` ; les valeurs vidées et les doublons s’ajoutent. `settings` a `date_order`, chaque avis a `values`, et `mixed_dates` s’ajoute |
| 4 | 0.8.10 | `settings` a `ignored_columns` et `tolerances` ; les colonnes ignorées ne sont dans aucune liste de colonnes, sauf la première. S’ajoutent `unchanged_tolerated` dans `rows`, `tolerated` dans `values`, et `tolerance`, `tolerated` et `largest_tolerated_gap` dans chaque colonne. Dans `repair`, le statut `repaired_within_tolerance` s’ajoute. S’ajoutent aussi `probable_key_changes`, l’avis `keys_probably_changed` et les `gaps` de chaque colonne |
| 5 | 0.8.11 | `settings` a `date_order_by`, `date_order_groups` s’ajoute, et chaque fichier de `mixed_dates` a `contradicting` |
| 6 | Depuis 0.8.12 | `date_order_search` s’ajoute |

Un document d’une révision antérieure ne suit pas le schéma de la révision 6 : relancez la comparaison.

## Limites

- Fichiers CSV seulement : ni Excel, ni JSON, ni dossier, ni motif.
- Les mêmes colonnes dans le même ordre. Une colonne ajoutée, retirée, renommée ou déplacée
  arrête la commande avec une erreur, sauf avec `--columns`.
- Une seule colonne et des valeurs exactes pour `--date-order-by`, données ou trouvées par `--date-order auto` : pas de motif, et un seul ordre par ligne dans tous les
  fichiers.
- Une seule colonne de clé. Seule la première ligne d’une clé répétée est comparée.
- Une tolérance est un écart absolu entre deux nombres : ni en pourcentage, ni entre deux dates.
- Une clé modifiée est seulement signalée : les deux lignes ne sont pas comparées entre elles.
- Aucune option n’ignore une nature, comme la casse.
- Une différence n’est pas un échec : le code de sortie est `0`, que les fichiers diffèrent ou
  non. Un script lit les nombres dans le document JSON.
- Pas encore de fonction Python publique, ni de réglages `compare` dans le fichier de
  configuration.

Toutes les options et tous les codes de sortie sont dans la
[référence de `tabalyst compare`](../reference/cli/compare.md). Pour trouver les lignes répétées
dans un seul fichier, utilisez [Tabalyst Dedup](../dedup/index.md).
