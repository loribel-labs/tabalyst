---
title: "Tabalyst Compare"
description: "Comparer deux fichiers CSV aux mêmes colonnes : compter les lignes supprimées, modifiées et ajoutées, et voir chaque valeur avant et après."
---

Utilisez `tabalyst compare` pour trouver ce qui a changé entre deux versions d’un fichier CSV. La
commande compte les lignes supprimées, modifiées et ajoutées, compte les valeurs qui diffèrent
dans chaque colonne, et les montre avant et après. Les deux fichiers sont seulement lus.

**C’est une première version.** Elle compare deux fichiers CSV qui ont les mêmes colonnes dans le
même ordre. Les options, la page et le document JSON peuvent changer dans les prochaines
versions. La page, le résumé et les messages sont en anglais seulement : il n’y a pas d’option
`--language`.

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

Different values by column
  price                                  2
  stock                                  1
```

Elle écrit deux fichiers à côté du fichier comparé :

| Fichier | Contenu |
| --- | --- |
| `products-new.compare.html` | Une page web avec les nombres, les colonnes qui ont changé, les lignes modifiées avec chaque valeur avant et après, et les lignes supprimées et ajoutées. Elle fonctionne hors ligne. `--no-html` évite de l’écrire |
| `products-new.compare.json` | Le même résultat en document JSON, pour un script |

Les deux fichiers contiennent des valeurs de vos données : partagez-les en conséquence.

## Ce qui compte comme une différence

Les valeurs sont comparées comme du texte, sans aucune conversion : `3.50` et `3.5` sont
différents, comme `Paris` et `Paris ` (une espace à la fin). Les guillemets autour d’une cellule
et les fins de ligne du fichier ne comptent pas.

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

La clé est une seule colonne, présente dans les deux fichiers, et chaque fichier ne doit contenir
chaque valeur de clé qu’une fois. Sinon, la commande s’arrête et nomme la première répétition :

```text
Error: Key column 'category' repeats a value in products.csv (data record 4): rows cannot be matched by key.
```

## Grands fichiers

Compare choisit comment lire les fichiers d’après leur taille et un budget de mémoire, 1 024 Mio
par défaut (`--memory-budget-mb`). La ligne `Method` dit ce qui a été utilisé.

| Méthode | Quand | Comment |
| --- | --- | --- |
| `memory` | Dix fois la taille des deux fichiers tient dans le budget : environ 100 Mio de CSV en tout par défaut | Lit les deux fichiers en entier |
| `stream`, avec `--key` | Au-delà du budget | Indexe les lignes de la référence par clé, en mémoire puis dans une base temporaire sur le disque, supprimée à la fin. Les nombres sont les mêmes qu’avec `memory` |
| `stream`, par ordre | Au-delà du budget | Lit les deux fichiers ligne par ligne et garde en avance une fenêtre de lignes de la référence |

Par ordre, `stream` ne reconnaît pas un bloc de lignes supprimées plus long que sa fenêtre : ces
lignes et celles qui les suivent comptent alors comme supprimées et ajoutées. Une note dans le
résumé dit quand les nombres peuvent être une estimation. Utilisez `--key` quand le fichier a une
clé, sinon un budget plus grand ou `--window`. Avec `memory`, une très longue suite de lignes
changées est aussi appariée de façon approximative ; la page et `settings.alignment` dans le
document JSON le disent.

`--method memory` ou `--method stream` impose le choix. Quand `memory` demande plus que le
budget, la commande pose la question avant de commencer ; hors d’un terminal, il lui faut
`--yes`.

## Le document JSON

`<name>.compare.json` a pour `format` `tabalyst.compare`, pour `format_version` `0.2.0` et pour
`format_revision` 1. Le format est expérimental. Il contient :

| Membre | Contenu |
| --- | --- |
| `reference`, `compared` | Nom, taille, SHA-256, encodage et lignes de chaque fichier |
| `settings` | Méthode, budget de mémoire, appariement, clé et `alignment` : `exact`, ou `approximate` quand les nombres peuvent être une estimation |
| `columns` | Les colonnes, dans l’ordre |
| `rows` | `reference`, `compared`, `deleted`, `matched`, `unchanged`, `modified` et `added` |
| `values` | `reference`, `compared` et `different` |
| `by_column` | Le nombre de valeurs différentes de chaque colonne, `0` compris |
| `examples` | Les premières lignes `deleted`, `modified` et `added`, avec le `total` de chacune |

Par exemple, une des lignes modifiées ci-dessus :

```json
{
  "reference_record": 2,
  "compared_record": 2,
  "key": null,
  "changes": [
    {
      "column": "price",
      "before": "149.00",
      "after": "159.00"
    }
  ]
}
```

Les enregistrements sont numérotés à partir de 1, la première ligne après l’en-tête. Le document
et la page gardent les 100 premières lignes de chaque sorte ; `--max-examples` change ce nombre.
Les nombres portent toujours sur les fichiers entiers.

## Limites de cette première version

- Fichiers CSV seulement, deux à la fois : ni Excel, ni JSON, ni dossier, ni motif.
- Les mêmes colonnes dans le même ordre. Une colonne ajoutée, retirée, renommée ou déplacée
  arrête la commande avec une erreur.
- Une seule colonne de clé, sans valeur répétée.
- Aucune tolérance : ni arrondi, ni conversion de dates, ni option pour ignorer la casse, les
  espaces ou une colonne.
- Une différence n’est pas un échec : le code de sortie est `0`, que les fichiers diffèrent ou
  non. Un script lit les nombres dans le document JSON.
- Pas encore de fonction Python publique, ni de réglages `compare` dans le fichier de
  configuration.

Toutes les options et tous les codes de sortie sont dans la
[référence de `tabalyst compare`](../reference/cli/compare.md). Pour trouver les lignes répétées
dans un seul fichier, utilisez [Tabalyst Dedup](../dedup/index.md).
