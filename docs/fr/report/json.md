---
title: "Rapports de fichiers JSON et JSONL"
description: "Transformez un fichier JSON en rapport HTML interactif et en profil JSON avec tabalyst report, une vue par collection d’enregistrements."
---

`tabalyst report` lit les fichiers JSON aussi bien que les fichiers CSV :

```console
tabalyst report orders.json
```

Cette commande crée `orders.report.html` (le rapport), `orders.report.json` (le profil) et
`executions.json` à côté de `orders.json`. La partie `.report` évite que le profil remplace la
source. `-o` et `-d` fonctionnent comme pour les fichiers CSV.

## Fichiers JSONL

Les fichiers en `.jsonl` ou `.ndjson` contiennent un objet JSON par ligne. Leur rapport se fait
de la même façon, avec un seul jeu de données `$[]` dont les enregistrements sont les lignes :

```console
tabalyst report events.jsonl
```

Cette commande crée `events.report.html` et `events.report.json`. Une ligne qui n’est pas du
JSON valide, qui n’est pas un objet, qui contient un objet avec une clé en double ou qui dépasse
`scan.limits.max_line_bytes` est exclue et comptée ; le rapport la liste dans son point sur les
*enregistrements exclus*, avec les numéros de lignes physiques. Le rapport est alors partiel et
la commande affiche un avertissement. Réglez `errors.policy` à `strict`, dans le `config` d’un
[fichier Inspect](../inspect/json.md#fichiers-jsonl-et-ndjson) ou dans `scan.errors.policy`, pour
vous arrêter plutôt à la première ligne de ce genre. Les lignes vides sont ignorées, et un
fichier sans aucune ligne d’enregistrement est une erreur.

## Jeu de données

Le rapport analyse une seule **collection** d’enregistrements, choisie par
[Tabalyst Inspect](../inspect/json.md) : un tableau à la racine, ou un tableau dans un objet à
la racine, comme `customers` dans `{"customers": [...]}`. C’est le jeu de données du rapport,
par exemple `$.customers[]`. Quand la source n’a pas de fichier Inspect, Tabalyst l’inspecte de
lui-même et utilise la collection sélectionnée. Les valeurs hors de la collection ne sont pas
analysées.

Quand plusieurs tableaux sont également plausibles, ou que le fichier n’a aucune collection
d’objets, le rapport s’arrête avec le code de sortie `2` avant toute analyse et liste les
candidats. Lancez `tabalyst inspect data.json` et réglez `config.structure.dataset_path` dans le
fichier qu’il écrit, ou passez la collection avec `--collection`, qui l’emporte sur le fichier
Inspect :

```console
tabalyst report data.json --collection products
tabalyst report data.json --collection '$.catalog.products[]'
```

La commande qui s’arrête liste une commande prête à lancer par collection. Pour créer le rapport
de toutes les collections en une commande, utilisez `--all-collections`, qui écrit
`data.<collection>.html` et `data.<collection>.json` pour chaque tableau (ajoutez `-d` pour
choisir le dossier) :

```console
tabalyst report data.json --all-collections -d reports
```

Une collection s’écrit comme un chemin, `$.catalog.products[]`, ou sous la forme courte sans `$`
ni `[]`, `catalog.products` : les clés qui mènent au tableau. Le tableau à la racine d’un
fichier est `$[]`, ou `.` sous la forme courte. Une clé faite de chiffres, comme la catégorie
dans `groups.121`, est acceptée telle quelle ; toute autre clé qui n’est pas un identifiant
simple se met entre guillemets, comme dans `["my key"]`.

Un fichier JSON dont le seul contenu est un objet, un nombre ou un tableau de valeurs simples
n’a pas de collection.

Pour un rapport sur plusieurs collections d’un même fichier, passez `--collection` une fois pour
chacune, ou listez-les dans le réglage `scan.json.collections` d’un
[fichier de configuration](../reference/configuration.md) passé avec `--config`. Le rapport a
alors un jeu de données par collection, et un sélecteur **Jeu de données** dans la navigation
permet de passer de l’un à l’autre. Chaque jeu de données a sa propre vue d’ensemble, ses
colonnes, ses points à vérifier et son échantillon de données. Les règles du fichier Inspect,
comme la profondeur d’aplatissement, s’appliquent à la source quelle que soit la façon de
choisir les collections.

## Colonnes

Chaque champ qui contient des chaînes, des nombres, des booléens ou des nuls est une colonne,
nommée par son chemin depuis l’enregistrement :

| Enregistrement JSON | Colonnes |
| --- | --- |
| `{"id": 1, "address": {"city": "Paris"}}` | `id`, `address.city` |
| `{"tags": ["a", "b"]}` | `tags[]` |
| `{"orders": [{"total": 3}]}` | `orders[].total` |

Les objets et les tableaux eux-mêmes ne sont pas des colonnes, sauf si la profondeur
d’aplatissement (`config.flatten.max_depth` du fichier Inspect, ou le réglage de scan
`json.flatten.max_depth`) les garde entiers : à cette profondeur, un objet ou un tableau est une
colonne de type `complex` et son contenu n’est pas analysé. Un champ absent d’un enregistrement
est manquant, comme un nul ou une chaîne vide. Dans l’échantillon de données, un champ absent
s’affiche `absent`, et les valeurs d’un champ sous un tableau sont jointes par `, `.

## Structure

La section **Structure du JSON** liste tous les chemins des enregistrements, objets et tableaux
compris, comme `orders`, `orders[]` et `orders[].total`, avec :

- les types JSON trouvés à ce chemin ;
- la présence : la part des objets parents qui ont le champ, et combien ne l’ont pas ;
- pour les tableaux, leurs longueurs (minimum, maximum, moyenne) et combien sont vides ;
- le rôle du chemin : une colonne, un conteneur ou une collection analysée comme son propre jeu
  de données.

Les rapports CSV n’ont pas de section de structure : toutes les lignes ont les mêmes colonnes.

## Détecteurs et formats

La section **Détecteurs** liste, pour chaque colonne des rapports CSV et JSON, ce que les
détecteurs du scan ont reconnu : courriels, numéros de téléphone, dates, nombres et les autres
détecteurs intégrés, avec la part de valeurs reconnues et les formats trouvés. Le détecteur
marqué comme **principal** est l’interprétation dont part la classification de la colonne.

La structure du profil est décrite dans la [référence du profil JSON](json-profile.md).
