---
title: "Lire les résultats exacts, estimés et limités"
description: "Explique comment Tabalyst qualifie chaque chiffre d’exact, d’estimé, d’échantillon, de limité ou de fondé sur une empreinte, et en quoi l’échantillon de valeurs distinctes, l’échantillon de lignes et l’échantillon intelligent diffèrent."
---

Chaque chiffre d’un document Tabalyst dit comment il a été obtenu. Lisez ce mot avant d’utiliser
le nombre : il vous dit si vous pouvez le citer, le borner ou seulement vous en servir comme
indice. Cette page liste ces mots, l’endroit où ils apparaissent dans le JSON et dans le
rapport, et les trois sortes d’échantillons qu’un document Tabalyst peut contenir.

## Les cinq qualités d’un chiffre

Le rapport affiche l’une de cinq étiquettes à côté d’un chiffre. Le JSON porte la même
information dans les membres `status` et `accuracy`.

| Étiquette dans le rapport | Dans le JSON | Ce que vous pouvez dire |
| --- | --- | --- |
| exact (« exact ») | `status: "complete"`, `accuracy: "exact"` ou rien | Le chiffre a été compté sur toutes les valeurs du fichier, pour la population qu’il nomme. |
| estimé (« estimated ») | `accuracy: "estimated"`, avec `method` et `relative_standard_error` | Une estimation statistique à partir d’un échantillon des valeurs distinctes, avec une erreur attendue. Ne la citez jamais comme un nombre compté. |
| échantillon (« sample ») | `accuracy: "sample"` | Compté sur un échantillon, pas sur tout le fichier. Il ne décrit que l’échantillon. |
| au moins (« at least ») | `status: "limited"` ou `accuracy: "lower_bound"`, avec `lower_bound` | Une limite configurée a arrêté la mesure. Le vrai chiffre est au moins celui-ci, et `upper_bound` le borne par le haut quand elle est connue. |
| non calculé (« not computed ») | `status: "not_applicable"`, `"disabled"` ou `"failed"` | Le scan ne l’a pas produit, et `reason` dit pourquoi. Un chiffre absent n’est jamais zéro. |

Un scan peut être `complete` alors que certaines de ses mesures sont `limited` : le statut du
scan porte sur les enregistrements, l’enveloppe d’une mesure porte sur cette mesure. Le
[format du scan](format.md#enveloppes-de-mesure) décrit chaque enveloppe.

## Exact l’est pour une population nommée

Un nombre exact est exact pour ce qu’il compte, et le JSON le nomme :

- Les valeurs sont comptées dans le **domaine d’origine** (`00123`, `123` et ` 123 ` sont trois
  valeurs) ou dans le **domaine analytique** (après les étapes de normalisation).
  `values.cardinality` est d’origine. `values.frequencies` est analytique.
- `scope` et `population` disent quels enregistrements ont été comptés. Un nombre sur les lignes
  intérieures d’un jeu de données n’est pas un nombre sur tout le jeu de données.
- `identity_accuracy` dit comment deux valeurs ont été distinguées. `exact` veut dire que les
  valeurs égales ont été comparées en entier. `fingerprint_based` veut dire que deux textes sont
  la même entrée quand leurs empreintes de 128 bits sont égales ; c’est ainsi que les textes
  longs sont suivis. C’est une empreinte, pas une comparaison des textes complets.
- `count_accuracy` vaut `exact` quand le compte a commencé à la première occurrence d’une
  valeur. Pour une longueur suivie sur le tard, il vaut `partial`, et
  `tracking_started_at_occurrence` dit où le compte a commencé.

## Ce que change la seconde lecture

La première lecture (`tabalyst scan`) ne lit jamais le fichier deux fois, donc une colonne à
forte cardinalité finit `limited` ou `estimated`. La [seconde lecture](deep.md) relit la source
et peut remplacer un tel chiffre par un chiffre exact : nombre exact de valeurs distinctes
d’origine, fréquences exactes, histogrammes et médianes exacts, formes comptées sur chaque
occurrence, dates par période, corrélations et tableaux croisés d’une catégorie et d’une
caractéristique.

Ses résultats sont dans leur propre document, `<stem>.deep.json`, et dans le membre `analyses`
d’un rapport. Ils gardent leurs propres mots : `exact`, `exact_counts`, `lower_bound` pour un
nombre de valeurs distinctes arrêté par une limite et, pour une médiane lue dans des classes,
`estimated` avec une borne `lower` et une borne `upper` qui encadrent toujours la vraie valeur.

Une estimation est remplacée, jamais affinée : le scan garde son estimation, et la seconde
lecture ajoute le chiffre exact à côté.

## Trois sortes d’échantillons

Un document Tabalyst peut contenir trois choses différentes appelées échantillon. Elles
répondent à des questions différentes, et aucune n’est un échantillon uniforme du fichier.

| | Échantillon de valeurs distinctes | Échantillon de lignes | Échantillon intelligent |
| --- | --- | --- | --- |
| Où | `values.samples` d’un champ, dans le [format du scan](format.md#valeurs-distinctes-et-échantillons) | `records.sample` d’un jeu de données, dans le [format du scan](format.md#échantillon-de-lignes) | `<stem>.sample.json` et son fichier CSV, dans le [format de l’échantillon](../sample/format.md) |
| Ce qu’il contient | Des valeurs distinctes d’origine d’un champ, chacune avec son nombre exact sur tout le champ | Des lignes entières, avec les cellules de chaque champ projeté | Des lignes entières de la source, écrites dans un fichier CSV plus petit |
| Comment il est choisi | Toutes (`all`) les valeurs distinctes, ou les `bottom_k` de plus petite priorité selon un hachage stable de la valeur | Les premières et les dernières lignes, et un choix reproductible de lignes entre les deux | Une couverture gloutonne des cibles d’un plan, à partir d’un ensemble borné de lignes candidates |
| Dépend de | L’ensemble des valeurs distinctes et `k` seulement, pas de l’ordre des enregistrements | La position d’un enregistrement et la graine, jamais de son contenu | Le scan, la seconde lecture si elle est à jour, la taille demandée et la graine |
| Utile pour | Voir de vraies valeurs, déduire des formes, des nombres exacts par valeur listée | Relier les valeurs de deux champs, les aperçus, explorer des paires | Tester et relire un fichier plus petit qui montre encore tous les cas que le plan connaît |
| Pas pour | Un classement (la valeur la plus fréquente peut être absente) ni les nombres des valeurs non listées | Estimer tout le jeu de données : le milieu n’est tiré que de l’intérieur | Estimer des proportions : les cas rares sont choisis exprès |

### L’échantillon de valeurs distinctes

Ses nombres sont exacts pour tout le champ, car chaque valeur a été comptée dès sa première
occurrence. Ce qui est échantillonné, c’est la liste, pas les nombres. Quand le champ n’a pas
plus de valeurs distinctes que `scan.limits.max_samples`, l’échantillon les liste toutes.
Au-delà, il garde les `k` de plus petite priorité, et la cardinalité du champ est alors une
`estimate` (KMV) avec une erreur connue, tenue entre ses bornes certaines.

### L’échantillon de lignes

Il existe pour qu’une analyse ultérieure puisse relier deux champs sur les mêmes lignes. Un
rapport garde moins de lignes que le scan et le dit avec un `kept` inférieur à `of`. Le milieu
est tiré de l’intérieur (`population.scope` vaut `interior_rows`), donc n’ajoutez pas les
extrémités à une estimation sur tout le fichier.

### L’échantillon intelligent

Un [échantillon intelligent](../sample/smart.md) est un fichier CSV choisi pour couvrir un
catalogue de cibles : les valeurs des colonnes à faible cardinalité, les formes, les extrêmes,
les dates, les observations de qualité et les exceptions aux relations. Son compte rendu dit ce
qu’il couvre et ce qu’il ne couvre pas :

- `coverage.scope` vaut `target_catalog`. La couverture est celle des cibles du plan, pas de
  tous les phénomènes des données. Un cas qu’aucune cible ne décrit peut manquer, et le compte
  rendu ne peut pas le savoir.
- Les proportions de l’échantillon ne sont pas celles du fichier. N’estimez pas la population à
  partir de lui.
- Les lignes viennent d’une couverture gloutonne d’un ensemble borné. La couverture est mesurée
  et aucun optimum n’est promis.
- Chaque cible dont le plan a compté exactement les lignes est vérifiée pendant la lecture
  (`verification`). Une différence veut dire que le test et le scan ne s’accordent pas.

## Règles pratiques

1. Ne citez un chiffre comme un nombre compté que si son étiquette dit exact, et citez sa
   population avec lui.
2. Traitez `estimated` comme un ordre de grandeur avec une erreur déclarée, et `at least` comme
   un plancher.
3. Ne lisez jamais un chiffre absent comme zéro. Regardez `reason`.
4. Servez-vous d’un échantillon pour regarder des valeurs, jamais pour en déduire les
   proportions du fichier.
5. Quand un chiffre exact compte, demandez la [seconde lecture](deep.md)
   (`tabalyst scan --deep`) et lisez son document.
