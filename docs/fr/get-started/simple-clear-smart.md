---
title: "Simple, clair et intelligent"
description: "Parcourez les trois étapes de Tabalyst Scan sur un même fichier d’exemple, d’un scan rapide à un rapport lisible puis à un échantillon intelligent, avec les fichiers écrits à chaque étape."
---

Tabalyst travaille en trois étapes, et chacune est utile seule.

| Étape | Question à laquelle elle répond | Commande | Vous obtenez |
| --- | --- | --- | --- |
| **Simple** | Que contient ce fichier ? | `tabalyst scan` | Un seul document JSON, lu une fois, avec une mémoire bornée. |
| **Clair** | Qu’est-ce que cela veut dire, et avec quelle certitude ? | `tabalyst report` | Un rapport qui indique si chaque chiffre est exact, estimé ou limité. |
| **Intelligent** | Que faire ensuite, et à quel coût ? | `tabalyst scan --plan`, `--deep`, `tabalyst sample --smart` | Un plan d’analyses supplémentaires, des chiffres exacts et un petit fichier qui montre encore tous les cas. |

Les exemples ci-dessous utilisent `examples/datasets/insurance-customers.csv`, dans le dépôt :
3 000 enregistrements fictifs de clients et de contrats sur 34 colonnes. Les mêmes étapes,
lancées sur un fichier généré de 100 000 lignes aux défauts connus, ont leurs sorties dans
`examples/showcase/insurance-customers.scan/` ; les chiffres ci-dessous sont ceux du fichier de
3 000 lignes.

## Simple : scanner le fichier

```console
tabalyst scan examples/datasets/insurance-customers.csv -o customers.scan.json
```

Le scan lit le fichier une fois. Il écrit `customers.scan.json` et, à côté,
`customers.scan.html`, une page qui montre le scan (en anglais). Passez `--no-html` pour n’avoir
que le JSON. Le scan contient, pour chaque colonne, les nombres de valeurs, les types natif et
déduit, les valeurs manquantes, les valeurs distinctes et leurs nombres exacts, des statistiques
exactes, les longueurs, les formes trouvées, un échantillon de lignes entières et les
observations sur la qualité.

Sans `-o`, le scan est rangé dans le stockage local de Tabalyst et réutilisé par la prochaine
commande qui en a besoin, tant que la source et les réglages n’ont pas changé.

La mémoire dépend de limites configurables, pas du nombre de lignes. Certains chiffres sont
limités ou estimés à cause de ces limites. Lisez
[les résultats exacts, estimés et limités](../scan/reading-results.md) avant d’en citer un.

## Clair : lire le rapport

```console
tabalyst report examples/datasets/insurance-customers.csv
```

Le rapport est une page HTML construite à partir d’un profil JSON, et il se lit sans rien
d’autre. Chaque chiffre porte sa qualité : **exact**, **estimé**, **échantillon**, **au moins**
ou **non calculé**. La page s’ouvre sur une vue d’ensemble, puis une section par aspect des
données : types, valeurs manquantes, fréquences, longueurs, formes, dates, observations,
relations et, quand une seconde lecture a eu lieu, ses résultats sous forme d’analyses (unités,
distribution des nombres, parties des dates, valeurs répétées, nombres par catégorie), chaque
chiffre avec sa précision. Voir [Lire un rapport](../report/read-report.md).

`tabalyst report` décide de lui-même si une seconde lecture vaut son coût (voir Intelligent,
plus bas). Il dit ce qu’il a ajouté et ce qu’il a laissé de côté. Passez `--deep` pour la
forcer, ou réglez `deep.mode` à `off` dans un fichier de configuration pour ne jamais la lancer.

## Intelligent : prévoir l’étape suivante

Un scan est une première lecture : il ne lit jamais le fichier deux fois. Demandez ce qu’une
seconde lecture pourrait encore ajouter, et ce qu’elle coûterait, sans rien lancer :

```console
tabalyst scan examples/datasets/insurance-customers.csv --plan
```

```text
Plan for insurance-customers.csv (plan 7a23dae6f250, planner 1).
147 candidates: 43 selected, 70 already answered by the scan, 34 left out.
...
A second reading of the source is needed (102,000 cells, CPU very_low). Memory: 27.6 MiB to 35.1 MiB, about 29.5 MiB.
Estimated time: under a second (a guide from the first pass, not a promise).
Running it would not ask for a confirmation.
```

Le plan est déterministe : il dépend du scan et des réglages, pas de la vitesse de la machine.
Quand l’estimation dépasse les seuils (plusieurs minutes, ou une mémoire au-delà du budget), une
commande qui force la seconde lecture vous demande d’abord de confirmer, une seule fois pour
tout un lot. Hors d’un terminal, elle s’arrête avec le code de sortie 3, sauf si vous passez
`--yes`.

Lancez la seconde lecture quand vous voulez des chiffres exacts :

```console
tabalyst scan examples/datasets/insurance-customers.csv --deep -o customers.scan.json
```

Elle relit la source et écrit `customers.deep.json` à côté du scan : nombres exacts de valeurs
distinctes et fréquences exactes, histogrammes et médianes exacts, formes comptées sur chaque
occurrence, dates par période, et les relations choisies par le planificateur.

### Un échantillon intelligent

Demandez le plan d’un échantillon qui couvrirait les cas que le scan connaît :

```console
tabalyst scan examples/datasets/insurance-customers.csv --plan --smart --sample-size 150
```

```text
Targets: 347 (146 mandatory, 201 optional), 11 the sample cannot recognize yet.
  Low cardinality: 146 targets, 146 mandatory
  Structured strings: 57 targets, 0 mandatory
  Numeric: 53 targets, 0 mandatory
  Dates: 67 targets, 0 mandatory
  Quality: 24 targets, 0 mandatory
```

Puis créez-le :

```console
tabalyst sample examples/datasets/insurance-customers.csv --smart --rows 150 --seed 42
```

```text
Targets:       335 of 336 covered (weighted 99.8%); 347 defined
Mandatory:     146 of 146 covered
Reserve:       49 ordinary rows; the proportions are not those of the population
Readings:      2 of the source (first pass and selection)
```

La commande écrit l’échantillon (`insurance-customers.sample.csv`), son compte rendu
(`insurance-customers.sample.json`) et une page qui montre ce compte rendu
(`insurance-customers.sample.html`, en anglais). La page dit ce que l’échantillon couvre, ce
qu’il ne couvre pas et pourquoi, et quels nombres exacts du plan la lecture a confirmés.

Un échantillon intelligent n’est pas un échantillon aléatoire. Les cas rares sont choisis
exprès, donc ses proportions ne sont pas celles du fichier. La couverture est celle des cibles
que le scan connaît : un cas qu’aucune cible ne décrit peut manquer. Lisez
[le format de l’échantillon](../sample/format.md) et
[les trois sortes d’échantillons](../scan/reading-results.md#trois-sortes-déchantillons).

## Pour aller plus loin

- [Tabalyst Scan](../scan/index.md) : les commandes et les documents.
- [Planifier les analyses](../scan/plan.md) : ce que contient un plan, avec `--stratify` pour
  des conseils sur l’échantillonnage stratifié.
- [Ajouter des histogrammes et des médianes exactes](../scan/deep.md) : la seconde lecture.
- [Tabalyst Sample](../sample/index.md) : échantillons du début, de la fin, aléatoires,
  stratifiés et intelligents.
