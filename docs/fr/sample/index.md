---
title: "Tabalyst Sample"
description: "Créez avec Tabalyst des échantillons CSV plus petits (début, fin, mixte, aléatoire, stratifié, stratifié équilibré ou intelligent) et choisissez la méthode qui convient."
---

Utilisez `tabalyst sample` pour créer un CSV plus petit sans changer le fichier source.

```console
tabalyst sample customers.csv --smart --rows 1000
```

Cette commande crée `customers.sample.csv` à côté de `customers.csv`.

- **Conservés tels quels :** l’en-tête, l’ordre des colonnes, les valeurs brutes des cellules et
  l’encodage configuré.
- **Taille :** choisissez `--rows` (nombre fixe) ou `--percent`, l’un des deux exactement.
  `stratified-balanced` est l’exception : il prend `--per-value` et sa taille découle des
  données.
- **Sécurité :** les fichiers existants ne sont remplacés qu’avec `--force` ; la source ne peut
  jamais être écrasée.

## Quelle méthode utiliser

| Méthode | Quand l’utiliser | Lectures |
| --- | --- | --- |
| [`smart`](smart.md) (recommandée) | Vous voulez toutes les valeurs des petites colonnes, les extrêmes et les cas étranges | 2 au plus (1 avec un scan à jour) |
| [`random`](random.md) | Vous voulez un échantillon rapide qui garde les proportions du fichier | 1 |
| [`stratified`](stratified.md) | Vous voulez un échantillon d’une taille donnée qui garde les proportions d’un champ, ou de quelques-uns, avec une ligne de chaque valeur | 2 |
| [`stratified-balanced`](stratified-balanced.md) | Vous voulez jusqu’à N lignes de chaque valeur, pour que les valeurs rares soient bien représentées | 1 |
| [`first`, `last`](first-last.md) | Vous n’avez besoin que du début ou de la fin du fichier | 1 |
| [`mixed`](mixed.md) | Vous voulez le début, la fin et un tirage aléatoire du reste dans un seul échantillon | 2 |

`--smart` est la forme courte de `--sample-method smart`. Les autres méthodes se choisissent
avec `--sample-method`.

## Règles communes à toutes les méthodes

- **Taille :** un pourcentage s’arrondit à la ligne entière supérieure. Un échantillon de 100 %
  contient tous les enregistrements ; un CSV réduit à son en-tête donne une sortie réduite à son
  en-tête.
- **Options :** une option que la méthode choisie ne lit pas est une erreur (code de sortie 2),
  jamais ignorée en silence.
- **Validation :** l’en-tête, les guillemets et le nombre de champs de chaque enregistrement CSV
  sont vérifiés.
- **Durée de lecture :** lire un grand fichier peut prendre des minutes. Voir
  l’[échantillon intelligent](smart.md#ce-quil-coûte) pour l’estimation et la confirmation.

## Choisir l’emplacement des sorties

Utilisez `-o` pour donner le nom complet du fichier de sortie quand vous échantillonnez une
seule source :

```console
tabalyst sample customers.csv --sample-method first --rows 100 -o test.csv
```

Utilisez `-d` pour placer dans un dossier les échantillons d’une ou de plusieurs sources.
Tabalyst développe les caractères génériques, même dans les interpréteurs de commandes qui ne le
font pas :

```console
tabalyst sample *.csv --sample-method random --percent 5 -d samples/
```

- Les sorties se nomment `customers.sample.csv`, `orders.sample.csv`, et ainsi de suite.
- `-o` n’accepte qu’une seule entrée une fois les motifs développés ; `-o` et `-d` ne se
  combinent pas.
- Les motifs récursifs `**` ne sont pas pris en charge.

## Lire d’autres formats de CSV

Le séparateur par défaut est la virgule. L’encodage est détecté d’après les 4 premiers Mio du
fichier : UTF-8, avec ou sans indicateur d’ordre des octets, UTF-16 après son indicateur d’ordre
des octets, ou sinon Windows-1252 (`cp1252`), sauf si le fichier mélange de l’UTF-8 et d’autres
octets ; l’échantillon est écrit dans le même encodage. Imposez l’un ou l’autre au besoin :

```console
tabalyst sample data.csv --sample-method random --rows 100 --delimiter ";" --encoding cp1252
```

`--config` lit la même configuration JSON stricte que `tabalyst report` ; `--delimiter` et
`--encoding` l’emportent sur ses réglages CSV.

## Aller plus loin

- [Échantillon intelligent](smart.md) : ce qu’il couvre et comment il est choisi.
- [Format du compte rendu d’un échantillon intelligent](format.md) : le compte rendu JSON écrit
  à côté de lui.
- [CLI : tabalyst sample](../reference/cli/sample.md) : toutes les options.
- [API Python : échantillonnage](../reference/python-api/sample.md).
