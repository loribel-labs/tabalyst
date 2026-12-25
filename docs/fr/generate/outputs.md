---
title: "Fichiers et dossiers de sortie de Generate"
description: "Où tabalyst generate place les fichiers CSV principaux, le dossier de fichiers complémentaires à côté de chacun, et les métadonnées de génération que règlent --metadata et --no-metadata."
---

Depuis Tabalyst 0.8.4, `tabalyst generate` place les données que vous utilisez au premier niveau
de la destination et tout le reste dans un dossier à côté. Une exécution simple écrit un CSV et
rien de plus :

```console
tabalyst generate --example computer --rows 100000 --locales fr -d output
```

```text
output/
└── computers-fr.csv
```

Une exécution avec un profil d’anomalies écrit le CSV avec erreurs au premier niveau, et
l’original propre, le journal des modifications et le résumé dans un dossier qui porte son nom :

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic -d output
```

```text
output/
├── computers-fr.dirty_realistic.csv
└── computers-fr.dirty_realistic/
    ├── computers-fr.csv
    ├── computers-fr.dirty_realistic.changes.csv
    └── computers-fr.dirty_realistic.summary.json
```

## Fichiers principaux et fichiers complémentaires

Chaque exécution suit les mêmes règles, pour tous les exemples, tous les profils et vos propres
paquets :

- Un **fichier principal** contient les données pour lesquelles l’exécution est faite. Il se
  trouve directement dans la destination.
- Tout autre fichier est un **fichier complémentaire** : l’original propre d’un fichier altéré,
  le journal des modifications, le résumé, la vérité de référence, les fichiers des succursales
  d’Insurance, les métadonnées. Il va dans le dossier de son fichier principal, dont le nom est
  celui du fichier principal sans le `.csv` final : `dataset.profile.csv` a le dossier
  `dataset.profile/`.
- Le dossier n’existe que s’il contient au moins un fichier. Aucun fichier complémentaire n’est
  jamais écrit au premier niveau de la destination.
- Les fichiers gardent les noms qu’ils avaient avant 0.8.4 ; seul leur dossier a changé.

Un jeu de données et son dossier forment un ensemble que vous pouvez déplacer ou copier seul :
les références à l’intérieur du dossier sont relatives.

Quand un profil d’anomalies altère un jeu de données, le CSV altéré devient le fichier principal
et le CSV propre devient un de ses fichiers complémentaires. Avec plusieurs profils, chaque
profil est un ensemble à part, et chaque dossier contient une copie identique de l’original
propre. Les lignes ne sont toujours générées qu’une fois :

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic,dirty_stress -d output
```

```text
output/
├── computers-fr.dirty_realistic.csv
├── computers-fr.dirty_realistic/
│   ├── computers-fr.csv
│   ├── computers-fr.dirty_realistic.changes.csv
│   └── computers-fr.dirty_realistic.summary.json
├── computers-fr.dirty_stress.csv
└── computers-fr.dirty_stress/
    ├── computers-fr.csv
    ├── computers-fr.dirty_stress.changes.csv
    └── computers-fr.dirty_stress.summary.json
```

Chaque langue est aussi un ensemble à part : `--locales en,fr` donne les ensembles
`computers-en.*` et `computers-fr.*` côte à côte.

## Insurance

Le CSV combiné est le fichier principal ; les trois fichiers des succursales sont ses fichiers
complémentaires :

```text
output/
├── insurance-combined.csv
└── insurance-combined/
    ├── insurance-main.csv
    ├── insurance-ontario.csv
    ├── insurance-quebec.csv
    └── insurance-combined.meta.json
```

Avec un profil d’anomalies, le fichier combiné altéré est le fichier principal, et son dossier
contient le fichier combiné propre, les fichiers des succursales, le journal des modifications,
le résumé et, pour un profil à scénarios, tous les fichiers de vérité de référence (`truth.csv`,
`rules.json`, `metrics.json`, `manifest.json` et, pour un profil d’apprentissage automatique,
`ml_labels.csv`, `splits.csv` et `latent.csv`) :

```text
output/
├── insurance-combined.dirty_realistic.csv
└── insurance-combined.dirty_realistic/
    ├── insurance-combined.csv
    ├── insurance-main.csv
    ├── insurance-ontario.csv
    ├── insurance-quebec.csv
    ├── insurance-combined.dirty_realistic.changes.csv
    └── insurance-combined.dirty_realistic.summary.json
```

Avec `--relational`, chaque table est un fichier principal. Leur vérité de référence va dans un
seul dossier partagé, `insurance-relational/`, ou un dossier par langue quand plusieurs sont
demandées (`insurance-relational-en/`, `insurance-relational-fr/`) :

```text
output/
├── customers.csv
├── contracts.csv
├── claims.csv
├── payments.csv
└── insurance-relational/
    ├── customers.truth.csv
    ├── customers.manifest.json
    └── ...
```

## Métadonnées de génération

Les métadonnées d’une exécution consignent ce qui permet de la reproduire : le paquet et sa
version, le SHA-256 de chaque fichier du paquet, les options effectives (lignes, graine, date de
référence, période, langue, profils, marché et unités quand ils s’appliquent) et les versions de
Tabalyst et de Python.

| Exécution | Par défaut | `--metadata` | `--no-metadata` |
| --- | --- | --- | --- |
| Simple, un CSV | non écrites | écrites | non écrites |
| Avec un profil d’anomalies | écrites | écrites | non écrites |
| Insurance (fichiers des succursales) | écrites | écrites | non écrites |
| Avec vérité de référence | écrites | écrites | non écrites |
| Relationnelle | écrites | écrites | non écrites |

Par défaut, les métadonnées ne sont écrites que si l’ensemble a de toute façon un dossier, donc
une exécution simple reste un seul CSV. `--metadata` et `--no-metadata` ne peuvent pas être
combinés.

Les métadonnées n’ont jamais leur propre fichier quand un document JSON de l’ensemble peut les
contenir. Elles vont, dans cet ordre de préférence :

1. dans le `manifest.json` de la vérité de référence, comme son membre `metadata` ;
2. sinon dans le `summary.json` des anomalies, comme son membre `metadata` ;
3. sinon dans un fichier de métadonnées du dossier : `computers.meta.json` pour Computer,
   `<dataset>.meta.json` pour les autres paquets.

Un membre que le document hôte donne déjà (la version du paquet, la version de Tabalyst) n’est
pas répété dans ses `metadata`. `--no-metadata` ne retire que ce bloc ou ce fichier facultatif :
les résumés, les journaux des modifications, la vérité de référence, les empreintes du manifeste
et les références restent tels quels.

Un fichier de demande Computer (`--request`) accepte `"metadata": true`, `false` ou `null` ;
`null`, comme un membre absent, est le mode automatique. `--metadata` et `--no-metadata`
l’emportent sur la demande.

## `-o` et `-d`

`-d` nomme le dossier de destination et Tabalyst nomme les fichiers principaux. `-o` nomme
lui-même le fichier principal et suit les mêmes règles : son dossier porte son nom, et son
journal des modifications et son résumé aussi. L’original propre et le fichier de métadonnées
gardent leurs noms habituels :

```console
tabalyst generate --example computer --locales fr --anomaly-profile dirty_realistic -o output/pcs.csv
```

```text
output/
├── pcs.csv
└── pcs/
    ├── computers-fr.csv
    ├── pcs.changes.csv
    └── pcs.summary.json
```

`-o` accepte un seul profil d’anomalies, une seule langue, et un paquet à un seul jeu de
données : Computer, CRM, commerce en ligne ou un de vos paquets à un seul jeu de données.
Insurance, `--relational` et plusieurs profils demandent `-d`.

## Fichiers existants et `--force`

Tous les chemins sont prévus avant la moindre écriture. Sans `--force`, un fichier principal ou
complémentaire qui existe déjà, ou un fichier là où doit aller un dossier, arrête la commande
avant toute écriture.

Avec `--force`, les fichiers de l’exécution sont remplacés. Un fichier de métadonnées qu’une
exécution précédente du même paquet a laissé dans le dossier d’un ensemble, et que cette
exécution n’écrit plus, est supprimé, avec le dossier s’il est alors vide :

```console
tabalyst generate --example computer --locales fr -d output --metadata
tabalyst generate --example computer --locales fr -d output --no-metadata --force
```

```text
Created: output/computers-fr.csv
Removed: output/computers-fr/computers.meta.json
```

Rien d’autre n’est supprimé : ni un rapport ou une page Insights que vous avez écrits dans un
dossier, ni un fichier d’un autre outil ou d’un autre paquet, ni un fichier de métadonnées
illisible, et jamais un dossier qui contient encore un fichier. Les fichiers qu’une version
antérieure de Tabalyst a écrits au premier niveau de la destination restent où ils sont ; il n’y
a pas de migration automatique.

Une exécution qui échoue ne publie rien de ce qu’elle n’a pas pu terminer, restaure les fichiers
qu’elle remplaçait et retire les dossiers qu’elle a créés s’ils sont vides.

## Ce qu’affiche la commande

La commande liste les fichiers principaux, puis chaque dossier de fichiers complémentaires avec
le nombre de fichiers qu’elle y a écrits, puis la ligne des durées :

```text
Created: output/computers-fr.dirty_realistic.csv
Other files: output/computers-fr.dirty_realistic/ (3 files)
30,000 rows in 8.2s (3,659 rows/s), 6,214 cells changed
```

L’API Python renvoie les mêmes chemins : `GenerateResult.paths` liste tous les fichiers écrits,
`main_paths` les fichiers principaux, `folders` chaque dossier avec ses fichiers, et `removed`
les fichiers de métadonnées supprimés par `--force` (voir la
[référence de l’API Python](../reference/python-api/generate.md)).

## Changements depuis les versions précédentes

Avant 0.8.4, tous les fichiers étaient écrits au premier niveau de la destination, Computer
écrivait toujours `computers.meta.json`, et `-o` n’écrivait que le CSV et, pour Computer, son
journal des modifications. Les scripts qui lisent un journal des modifications, un résumé, un
original propre, un fichier de succursale ou un fichier de vérité de référence au premier niveau
de la destination doivent maintenant le lire dans le dossier de son fichier principal. Les noms
des fichiers n’ont pas changé, et les fichiers CSV contiennent les mêmes octets pour les mêmes
options.
