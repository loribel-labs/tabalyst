---
title: "Format de la seconde lecture"
description: "Structure du document deep.json écrit par tabalyst scan --deep, avec son identité, son plan, son exécution, ses analyses et ses résultats, et le journal des révisions du format."
---

`tabalyst scan --deep` et `tabalyst report` écrivent un document JSON à côté du scan :
`deep.json` à côté d’un `scan.json` conservé, ou `<stem>.deep.json` à côté d’un
`<stem>.scan.json`. Cette page décrit le format `tabalyst.scan.deep`, version `0.2.0`, révision
`7`. Le format est **expérimental** : il peut changer de façon incompatible d’une version à
l’autre. Vérifiez toujours d’abord `format`, `format_version` et `format_revision`. Tabalyst ne
migre pas un document d’une autre révision, il le refait. Consultez
[Ajouter des histogrammes et des médianes exactes](deep.md) pour savoir ce que fait la commande.

## Premier niveau

```json
{
  "format": "tabalyst.scan.deep",
  "format_version": "0.2.0",
  "format_revision": 7,
  "status": "complete",
  "base": {
    "format_revision": 4,
    "engine_version": "0.7.0",
    "source_sha256": "6d4d860f...",
    "config_sha256": "67dbd515...",
    "facts_sha256": "b1d9ecee..."
  },
  "settings": {"bins": 100, "bin_strategy": "linear"},
  "settings_sha256": "3cc11de3...",
  "plan": {"...": "..."},
  "run": {"...": "..."},
  "analyses": ["..."]
}
```

| Membre | Signification |
| --- | --- |
| `status` | `complete` quand toutes les analyses sont complètes, `partial` sinon |
| `base` | Le scan sur lequel repose le document : la révision de son format, la version de Tabalyst, l’empreinte de la source, celle des réglages et celle de ses faits. Un document n’est valide que pour ce scan |
| `settings` | Les réglages `deep` de l’exécution, avec leur empreinte |
| `plan` | Le plan qui a été exécuté, en entier, tel que le décrit [`tabalyst scan --plan`](plan.md) |
| `run` | Ce qu’a fait la dernière exécution |
| `analyses` | Une entrée par analyse choisie, dans l’ordre du plan |

Le scan lui-même ne fait pas partie du document, qui ne le réécrit jamais.

## Exécution

```json
{
  "started_at": "2026-10-09T04:27:13Z",
  "duration_seconds": 0.03,
  "timings": {"reading": 0.0035, "analysis": 0.0246, "other": 0.0019},
  "workers": 1,
  "peak_memory_bytes": 83402752,
  "source_read": true,
  "source_verified": true,
  "records_read": 5000,
  "cells_read": 10000,
  "executed": 2,
  "reused": 0,
  "skipped": 0
}
```

`source_verified` dit que l’empreinte des octets lus a été comparée à la fin avec celle du scan,
comme elle doit l’être avant toute écriture. Une exécution qui n’a rien lu, parce que tous les
résultats étaient conservés, a `source_read` et `source_verified` à `false`. `cells_read` compte
les cellules transmises aux analyses, pas celles de tout le fichier. `peak_memory_bytes` couvre
tout le processus, donc il comprend le travail précédent du même processus, comme une première
lecture.

## Une analyse

```json
{
  "id": "numeric_histogram:rows:column_2",
  "analyzer": "numeric_histogram",
  "analyzer_version": 1,
  "dataset": "rows",
  "field": "column_2",
  "display": "price",
  "method": "bins",
  "parameters": {"bins": 100, "strategy": "linear"},
  "domain": "analytical",
  "key": "7900c328...",
  "status": "complete",
  "result": {"kind": "bins", "...": "..."}
}
```

Une analyse d’une paire de champs a aussi `partner`, l’identifiant du second champ, et son
`display` nomme les deux (`price and cost`). Le champ de l’entrée est le premier de la paire
dans l’ordre du jeu de données.

`domain` vaut `analytical` : les valeurs sont celles du scan après sa normalisation, donc
`" 1 "` et `"1"` sont la même valeur. Il vaut `original` pour `exact_distinct`, qui compte les
valeurs telles qu’elles sont dans le fichier, comme le fait le nombre de valeurs distinctes du
scan ; l’analyse `analytical_distinct` compte les valeurs d’analyse quand le scan n’a pas pu le
faire. `key` identifie ce dont dépend le résultat (voir ci-dessous). `status` vaut :

| Statut | Signification |
| --- | --- |
| `complete` | Le résultat est là et concorde avec le scan |
| `failed` | L’analyse n’a pas donné de résultat ; `reason` dit pourquoi et `detail` donne des nombres ou le type d’une exception, jamais une valeur de vos données |
| `skipped` | L’analyse a été choisie mais ne s’est pas exécutée : elle demande la source et le rapport a été fait sans la lire (`source_not_read` pour un rapport d’un document de scan, `source_unavailable` quand la source n’est pas à côté), ou elle n’a pas d’exécuteur (`not_available`) |
| `limited` | L’analyse a rencontré une limite et dit ce qu’elle contient. Seuls les ensembles exacts (`exact_distinct`, `analytical_distinct`) le font (raison `memory_budget`) : leur résultat est une borne inférieure. Les histogrammes ne le font jamais, leur taille ne dépend pas des données |

Les raisons d’un échec sont `scan_mismatch` (les nombres de la seconde lecture ne sont pas ceux
qu’a donnés le scan, ou une valeur ne peut pas être lue comme l’a lue le scan, par exemple un
nombre décimal dans un champ compté par entier), `unrepresentable` (un résultat qui ne tient pas
dans un float64) et `analysis_error` (l’analyse a levé une exception).

## Résultats

**`dense_counts`** : un compteur par entier, pour un champ d’entiers dont l’étendue contient au
plus 65 536 entiers. Tout y est exact.

```json
{
  "kind": "dense_counts",
  "count": 5000,
  "min": 18,
  "max": 90,
  "distinct": 73,
  "values": [{"value": 18, "count": 74}, {"value": 19, "count": 71}],
  "modes": [29],
  "modes_truncated": false,
  "median": {"level": 0.5, "value": 53, "accuracy": "exact"},
  "quantiles": [{"level": 0.05, "value": 21, "accuracy": "exact"}]
}
```

`values` liste les entiers présents, par ordre croissant. `modes` liste toutes les valeurs à
égalité pour la plus fréquente, dix au plus. `quantiles` a les niveaux 0,05, 0,25, 0,5, 0,75 et
0,95.

**`bins`** : le nombre dans chaque intervalle d’un champ numérique.

```json
{
  "kind": "bins",
  "strategy": "linear",
  "requested_strategy": "linear",
  "bounds_source": "range",
  "count": 5000,
  "min": 0.18,
  "max": 999.96,
  "edges": [0.18, 10.1778, "..."],
  "counts": [44, 43, "..."],
  "outside": {"below": 0, "above": 0},
  "median": {
    "level": 0.5,
    "value": 496.43,
    "accuracy": "estimated",
    "lower": 490.07,
    "upper": 500.07
  },
  "quantiles": ["..."]
}
```

L’intervalle `i` contient les valeurs de `edges[i]` compris à `edges[i + 1]` exclu ; le dernier
comprend aussi le maximum. Les `counts` sont exacts. Les `edges` sont écrits comme des nombres,
et un bord qu’un float64 ne peut pas représenter exactement peut être arrondi dans le fichier,
même si les nombres ont utilisé sa valeur exacte. `bounds_source` vaut `range` (largeurs égales
entre le minimum et le maximum exacts), `rows` ou `distinct` (quantiles de l’échantillon de
lignes ou de l’échantillon de valeurs distinctes, pour `bin_strategy: "sample_quantile"`), ou
`grid` (multiples d’une puissance de deux, dans un résultat `measures` au-delà de `max_values` ;
le premier et le dernier bord sont le minimum et le maximum exacts). Quand l’échantillon ne peut
pas placer les bornes, `strategy` vaut `linear` alors que `requested_strategy` vaut
`sample_quantile`, et `reason` vaut `sample_too_small` ou `sample_without_spread`. `outside`
compte les valeurs au-delà des bornes du scan ; toute valeur autre que zéro fait échouer
l’analyse.

Un quantile de niveau `q` parmi `n` valeurs est interpolé linéairement entre les valeurs de
rangs `(n - 1) * q` arrondi vers le bas et vers le haut ; la médiane d’un nombre pair est la
moyenne des deux valeurs du milieu. `accuracy` vaut `exact` quand le quantile est lu dans des
compteurs d’entiers, et `estimated` quand il est lu dans des intervalles : `lower` et `upper`
l’encadrent alors, et le vrai quantile est toujours entre les deux.

**`lengths`** : le même bloc que `string_lengths` dans le [format du scan](format.md) : `count`,
`min_length`, `max_length`, `mean_length`, `median_length` et `length_histogram`, avec `kind` en
plus.

**`distinct`** : le nombre exact de valeurs d’origine distinctes d’un champ.

```json
{"kind": "distinct", "accuracy": "exact", "values": 1000000,
 "distinct": 998317, "redundant": 1683, "unique": false}
```

`values` est le nombre de valeurs sur lequel porte le décompte (les chaînes de contenu et les
entiers, nombres et booléens JSON ; les cellules vides, faites d’espaces, avec un marqueur ou
nulles ne sont pas des valeurs), `redundant` vaut `values - distinct` et `unique` vaut
`distinct == values`.

**`analytical_distinct`** : le nombre exact de valeurs d’analyse distinctes d’un champ.

```json
{"kind": "analytical_distinct", "accuracy": "exact",
 "stages": ["nfc", "trim", "collapse_whitespace"],
 "values": 1000000, "distinct": 996120, "redundant": 3880,
 "unique": false, "changed": 5210}
```

Les membres `values`, `distinct`, `redundant` et `unique` se lisent comme dans `distinct`, dans
le domaine du nombre de valeurs distinctes du scan après les étapes actives `stages`. `changed`
est le nombre de valeurs dont le texte normalisé diffère du texte écrit ; il est comparé aux
compteurs des étapes dans le scan (entre le plus grand et leur somme), et un nombre qui ne
concorde pas échoue avec `scan_mismatch`. L’analyse a le domaine `analytical`. Un décompte
arrêté est un résultat `distinct_limited`.

**`distinct_limited`** : ce que prouve un décompte arrêté.

```json
{"kind": "distinct_limited", "accuracy": "lower_bound",
 "values_read": 640000, "lower_bound": 639112}
```

Le champ a au moins `lower_bound` valeurs distinctes parmi les `values_read` premières. Ce n’est
jamais le nombre du champ.

**`frequencies`** : le nombre exact de chaque valeur distincte d’un champ d’au plus 1 000
valeurs, de la plus fréquente à la moins fréquente (à égalité, par texte puis par type). Les
valeurs sont celles d’analyse, comme dans `frequencies` du [format du scan](format.md) : chacune
a son type natif, donc la chaîne `7`, la chaîne `007` et l’entier `7` sont trois valeurs.

```json
{"kind": "frequencies", "count": 5000, "distinct": 180,
 "values": [{"value": "007", "type": "string", "count": 74}],
 "modes": [{"value": "007", "type": "string", "count": 74}],
 "modes_truncated": false}
```

`modes` liste les valeurs à égalité pour la plus fréquente, dix au plus.

**`pattern_counts`** : les familles, les formes et les nœuds que le scan a déduits pour un champ
(voir [Formes déduites](format.md#formes-déduites)), comptés sur toutes les valeurs du
fichier, dans le domaine d’origine.

```json
{
  "kind": "pattern_counts",
  "accuracy": "exact",
  "computed_from": "source",
  "grammar_version": 2,
  "algorithm_version": 1,
  "values": 3000,
  "matched": 2990,
  "families": [{
    "id": "f1",
    "occurrences": 2990,
    "distinct": {"count": 2410, "accuracy": "exact"},
    "patterns": [{
      "id": "f1.p1",
      "render": "AA-9999",
      "occurrences": 2985,
      "distinct": {"count": 2405, "accuracy": "exact"},
      "rest": 85,
      "nodes": [{
        "id": "f1.p1.n1",
        "render": "'AK-'9999",
        "occurrences": 2900,
        "distinct": {"count": 2300, "accuracy": "exact"},
        "rest": 2900
      }]
    }],
    "tables": [{
      "facet": "head:1",
      "capacity": 512,
      "cells": [{"value": "AK", "occurrences": 2900},
                {"value": "KL", "occurrences": 80}],
      "others": 5,
      "saturated": true
    }],
    "new_variants": {"length": 5, "segment": 80}
  }],
  "unknown_structure": 10,
  "excluded": {"non_string": 0, "too_long": 0, "too_complex": 0}
}
```

Chaque valeur compte une seule fois, pour la forme ou le nœud le plus profond qui la lit :
`rest` est ce que lit une forme ou un nœud et qu’aucun de ses `nodes` ne lit, et `occurrences`
vaut `rest` plus les `occurrences` de ses `nodes`. Une famille additionne ses `patterns`, les
combinaisons de longueurs que contient sa table `lengths` et ses nouvelles variantes de
longueur. Les valeurs se totalisent : `matched + unknown_structure + excluded = values`, où
`matched` est la somme des familles et `excluded` la somme de ses trois membres. Une valeur
qu’aucune famille ne lit est une observation sur la structure, jamais une erreur.

`new_variants` compte les valeurs d’une famille connue que le scan n’a jamais vues : un ensemble
de longueurs (`length`, la famille lit la structure mais aucune forme n’a ces longueurs) ou la
valeur d’un segment que lit une facette (`segment`, comme un préfixe absent de l’échantillon),
pour une facette dont toutes les valeurs de l’échantillon étaient des cellules. Ni l’une ni
l’autre n’est une structure inconnue ou une valeur invalide.

Chaque entrée de `tables` compte les valeurs d’une facette de la famille sur toutes les
occurrences : les cellules que le scan a listées et les valeurs qu’il n’a jamais vues. Au plus
`capacity` cellules sont gardées, les plus fréquentes ; `others` compte les occurrences des
autres valeurs et `saturated` dit que la table est limitée. La table de `lengths` liste des
combinaisons de longueurs.

`distinct` est `exact` quand le scan contient toute la distribution ou quand l’ensemble des
valeurs distinctes a tenu dans `deep.patterns.distinct_bytes` ; sinon, il est `at_least` et le
nombre est une borne inférieure. `computed_from` vaut `samples` quand les nombres exacts du scan
suffisaient (rien n’a été lu), `source` quand le fichier a été lu. Le résultat a les mêmes
membres dans les deux cas.

**`periods`** : les dates d’un champ par période du calendrier.

```json
{
  "kind": "periods",
  "accuracy": "exact",
  "granularity": "month",
  "temporal_kind": "date",
  "zone": "as_written",
  "values": 3000,
  "count": 2990,
  "ambiguous": 8,
  "unplaced": 2,
  "first": "2016-09",
  "last": "2027-08",
  "periods": [{"period": "2016-09", "count": 21}]
}
```

`granularity` vaut `day`, `month` ou `year`, et `period` s’écrit `YYYY-MM-DD`, `YYYY-MM` ou
`YYYY`. `periods` liste dans l’ordre les périodes non vides. `count` est le nombre de dates de
`temporal_kind` que le scan a comptées, `ambiguous` les valeurs ambiguës du scan, et `unplaced`
les autres valeurs de contenu (qui ne sont pas des dates, sont invalides ou d’une autre sorte) :
`values = count + ambiguous + unplaced`.

**`pearson`** : la corrélation d’une paire de champs numériques sur les lignes où les deux ont
un nombre.

```json
{
  "kind": "pearson",
  "accuracy": "exact_counts",
  "precision": "float64",
  "rule": "pairwise_complete",
  "source": "source",
  "min_pairs": 10,
  "rows": 3000,
  "pairs": 2571,
  "excluded": {"first_missing": 0, "second_missing": 429, "both_missing": 0},
  "defined": true,
  "coefficient": 0.995454,
  "mean_first": 0.0082,
  "mean_second": 0.5288,
  "std_first": 1.0016,
  "std_second": 3.0249,
  "covariance": 3.0158,
  "slope": 3.0062,
  "intercept": 0.5041,
  "r_squared": 0.99093,
  "rank": {
    "kind": "spearman_binned", "accuracy": "estimated", "bins": 64,
    "bins_first": 64, "bins_second": 64, "edges_first": "rows", "edges_second": "rows",
    "defined": true, "coefficient": 0.99337, "lower": 0.96413, "upper": 0.99999
  }
}
```

`rows = pairs + first_missing + second_missing + both_missing`. `first_missing` compte les
lignes avec un nombre dans la seconde colonne seulement, `second_missing` dans la première
seulement, `both_missing` dans aucune. Les moyennes, les dispersions (de la population) et la
covariance sont celles des `pairs` lignes communes. Les nombres sont exacts ; le coefficient est
calculé en virgule flottante de 64 bits (`precision`). Quand `defined` vaut `false`, il n’y a ni
`coefficient` ni moyennes, et `reason` vaut `insufficient_pairs` (moins de `min_pairs` lignes
communes), `zero_variance_first` ou `zero_variance_second` ; un coefficient n’est jamais écrit
`0` faute de données. `source` vaut `samples` quand l’échantillon de lignes complet du scan
contenait toutes les lignes (fichiers CSV d’au plus 1 000 lignes), `source` quand le fichier a
été lu.

`slope`, `intercept` et `r_squared` sont la droite du second champ selon le premier sur les
`pairs` lignes communes, tirée des mêmes moments croisés ; ils sont présents quand `coefficient`
l’est. `rank` est présent quand `deep.pearson.rank_bins` ne vaut pas `0` : le coefficient de
Spearman lu dans une grille de `bins` par `bins` intervalles, coupés aux quantiles de ce que le
scan a gardé (`edges_first` et `edges_second` valent `rows`, `distinct` ou `range`). C’est une
**estimation** (`accuracy` vaut `estimated`) : `coefficient` est le coefficient de Pearson des
rangs moyens des intervalles, et `lower` et `upper` encadrent le coefficient de Spearman exact,
quel que soit l’ordre des valeurs dans leurs intervalles. `bins_first` et `bins_second` comptent
les intervalles qui contiennent une ligne. Quand `defined` vaut `false`, il n’y a pas de
coefficient et `reason` vaut `insufficient_pairs`, `single_bin_first` ou `single_bin_second`.

**`crosstab`** : le tableau des lignes de chaque catégorie par classe d’une caractéristique d’un
autre champ. Voir [Une catégorie selon une
caractéristique](deep.md#une-catégorie-selon-une-caractéristique-dune-autre-colonne).

```json
{
  "kind": "crosstab",
  "accuracy": "exact_counts",
  "precision": "float64",
  "source": "source",
  "feature": {"kind": "prefix", "version": 1, "prefix_length": 2},
  "categories": {"field": "column_1", "display": "region", "domain": "analytical",
                 "classes": [{"id": "c1", "label": "QC"}, {"id": "other", "label": "other", "kind": "other"}]},
  "classes": {"field": "column_2", "display": "client_id", "domain": "original",
              "classes": [{"id": "x1", "label": "QC"}, {"id": "other", "label": "other", "kind": "other"}]},
  "rows": 300, "counted": 299,
  "excluded": {"category_missing": 0, "feature_missing": 1, "both_missing": 0, "unclassified": 0},
  "counts": [[100, 0], [0, 0]],
  "row_totals": [100, 0], "column_totals": [100, 0],
  "by_category": [], "purity": {}, "association": {}, "exceptions": {}, "rules": []
}
```

(L’exemple est abrégé : `by_category`, `purity`, `association`, `exceptions` et `rules` sont
décrits ci-dessous et dans la page citée plus haut.)
`rows = counted + category_missing + feature_missing + both_missing + unclassified`, et les
marges totalisent `counted`. Le premier axe, `categories`, donne les lignes de `counts`, le
second, `classes`, ses colonnes ; la dernière classe de chaque axe est `other`, qui reste quand
aucune ligne n’y tombe. Le `domain` d’un axe est le domaine des valeurs qu’il lit : une
catégorie est `analytical`, un `pattern` ou un `prefix` est `original`, et un `length` ou un
`value` est `analytical`. L’analyse elle-même a le domaine `mixed`. Le `kind` de `feature` vaut
`pattern`, `length`, `prefix` ou `value` (la valeur du champ elle-même, face à ses valeurs les
plus fréquentes).

- `by_category[i]` a `rows`, `classified` (les lignes dans le tableau), `feature_missing`,
  `unclassified`, `coverage` (`classified / rows`), `dominant` (l’indice de la classe qui réunit
  le plus de lignes de la catégorie, la première à égalité), `dominant_count`, `purity`
  (`dominant_count / classified`) et `exceptions` (`classified - dominant_count`).
- `purity.forward` et `purity.reverse` ont `dominant`, `total` et `value` ; le second va de la
  classe vers la catégorie. `purity.baseline` est la part de la classe la plus fréquente.
- `association` a `defined`, `n`, `effective_categories`, `effective_classes` (les axes qui ont
  un nombre) et, quand elle est définie, `chi_square`, `degrees`, `cramers_v`, `corrected` (le V
  corrigé du biais), `low_share` (la part des cellules dont l’effectif attendu est inférieur à
  5, sur les axes d’au moins 5 lignes), `stable` et `sparse` (le nombre d’axes de moins de 5
  lignes, qui restent dans le tableau et ne participent pas à `stable`). Quand `defined` vaut
  `false`, il n’y a pas de score et `reason` vaut `single_category`, `single_class` ou
  `too_few_rows` ; un score n’est jamais écrit `0` faute de données.
- `exceptions` a `count` (les lignes hors de la classe dominante de leur catégorie), `cells`,
  `complete` (toutes les cellules sont listées) et `listed`, les plus grandes cellules, 20 au
  plus par défaut (`deep.crosstab.max_exception_cells`), chacune avec `category` et `column`
  (des indices), `count` et `examples` : jusqu’à trois `{record, value}` dans l’ordre du
  fichier, la valeur étant coupée à 64 caractères.
- `rules` ne sont que des candidates : `status` vaut `candidate`, `provenance` vaut `learned`,
  avec `category` et `column` (des indices), `support`, `confidence` et `exceptions`.
- `provided_rules` (seulement quand la demande a donné des règles) vérifient les règles qu’a
  écrites un utilisateur : `provenance` vaut `provided`, avec `status` (`holds`, `violated`,
  `no_rows`, `unknown_category`, `unknown_class`), `category_label` et `class_label`, `category`
  et `column` (des indices, absents pour une étiquette inconnue), `support` (les lignes classées
  de la catégorie), `confidence`, `exceptions` et `counter_examples`, les cellules hors de la
  classe sous la forme de `listed`.

Les nombres sont exacts et les chiffres qui en sont calculés (pureté, V) sont en virgule
flottante de 64 bits (`precision`). `source` vaut `samples` quand l’échantillon de lignes
complet du scan contenait toutes les lignes (fichiers CSV d’au plus 1 000 lignes).

**`category_stats`** : les nombres d’une colonne décrits pour chaque valeur d’une catégorie.
Voir [Les nombres d’une colonne par catégorie](deep.md#les-nombres-dune-colonne-par-catégorie).

```json
{
  "kind": "category_stats",
  "accuracy": "exact_counts",
  "precision": "float64",
  "source": "source",
  "categories": {"field": "column_22", "display": "type_contrat", "domain": "analytical",
                 "classes": [{"id": "c1", "label": "auto"}, {"id": "other", "label": "other", "kind": "other"}]},
  "rows": 3000, "counted": 2998,
  "excluded": {"category_missing": 2, "value_missing": 0, "both_missing": 0},
  "bins": {"strategy": "linear", "requested_strategy": "linear", "bounds_source": "range",
           "edges": [-3097.96, -2937.04, "...", 4948.16]},
  "overall": {"count": 2998, "min": -3097.96, "max": 4948.16, "sum": 3669685.72,
              "mean": 1224.04, "std": 825.89, "positive": 2973, "negative": 25, "zero": 0,
              "counts": ["..."], "median": {"...": "..."}, "quantiles": ["..."]},
  "groups": [{"rows": 1228, "value_missing": 0, "count": 1228, "...": "..."}],
  "association": {"defined": true, "n": 2998, "groups": 6, "eta_squared": 0.3465,
                  "epsilon_squared": 0.3454, "score": 0.5877}
}
```

`rows = counted + category_missing + value_missing + both_missing` : une ligne avec un nombre et
sans catégorie, une ligne avec une catégorie et sans nombre (la cellule est vide, n’est pas un
nombre ou ne tient pas dans un nombre à virgule flottante de 64 bits) et une ligne sans l’un ni
l’autre. `groups` suivent `categories.classes` (`other` en dernier) et chacun résume les nombres
d’une catégorie : `count`, `min`, `max`, `sum`, `mean`, `std` (de la population), `positive`,
`negative` et `zero` (qui totalisent `count`), `counts` (un compteur par intervalle de `bins`,
qui totalisent `count`), `median` et `quantiles` (niveaux 5, 25, 50, 75 et 95 %), plus ses
`rows` (avec ou sans nombre) et `value_missing`. Une catégorie sans nombre a un `count` de `0`
et aucun des autres membres sauf `counts`. `overall` est le même résumé pour tous les groupes
ensemble. `bins.edges` a les extrêmes du scan et les bords intérieurs, strictement croissants ;
l’intervalle `i` est `[edges[i], edges[i + 1])`, le dernier étant fermé à droite, et un nombre
va dans un intervalle par comparaison de nombres à virgule flottante de 64 bits. `bounds_source`
vaut `range`, `rows` ou `distinct`. Les nombres d’occurrences, les minimums et les maximums sont
exacts ; la somme, la moyenne et la dispersion sont calculées en virgule flottante de 64 bits
(`precision`) ; les quantiles sont des estimations lues dans les intervalles (`accuracy` vaut
`estimated`), avec des bornes `lower` et `upper` dont la vraie valeur ne peut pas sortir.
`association` est la part de la variance qu’expliquent les catégories : `eta_squared`, la même
corrigée du nombre de groupes (`epsilon_squared`, jamais inférieure à 0) et sa racine carrée
`score`, sur les `n` nombres des `groups` catégories nommées (`other` n’y participe pas). Quand
`defined` vaut `false`, il n’y a pas de chiffre et `reason` vaut `too_few_rows`,
`single_category` ou `no_variance`. `source` vaut `samples` quand l’échantillon de lignes
complet du scan contenait toutes les lignes (fichiers CSV d’au plus 1 000 lignes).

**`date_stats`** : les nombres d’une colonne décrits par partie d’une date. Voir [Les nombres
d’une colonne par partie d’une date](deep.md#les-nombres-dune-colonne-par-partie-dune-date).

```json
{
  "kind": "date_stats",
  "accuracy": "exact_counts",
  "precision": "float64",
  "zone": "as_written",
  "source": "source",
  "temporal_kind": "date",
  "granularity": "month",
  "date": "column_23", "date_display": "date_debut",
  "rows": 3000, "counted": 2694,
  "excluded": {"date_missing": 0, "value_missing": 0, "both_missing": 0,
               "ambiguous": 299, "unplaced": 7},
  "overall": {"count": 2694, "rows": 2694, "value_missing": 0, "min": -3097.96,
              "max": 4948.16, "sum": 3282972.2, "mean": 1218.62, "std": 822.46,
              "positive": 2671, "negative": 23, "zero": 0},
  "periods": [{"period": "2016-09", "count": 15, "rows": 15, "...": "..."}],
  "weekdays": [{"value": 0, "count": 384, "rows": 384, "...": "..."}],
  "hours": [],
  "by_period": {"defined": true, "n": 2694, "groups": 127, "eta_squared": 0.0532,
                "epsilon_squared": 0.0067, "score": 0.082},
  "by_weekday": {"defined": true, "n": 2694, "groups": 7, "eta_squared": 0.0029,
                 "epsilon_squared": 0.0007, "score": 0.0269}
}
```

Le plan nomme l’analyse `date_stats:<dataset>:<date>><number>` : la colonne de dates est le
`field`, la colonne numérique le `partner`.
`rows = counted + date_missing + value_missing + both_missing + ambiguous + unplaced`. Chaque
groupe de `periods`, `weekdays` et `hours`, ainsi qu’`overall`, est un résumé de nombres sans
intervalles : `count`, `rows`, `value_missing`, `min`, `max`, `sum`, `mean`, `std` (de la
population), `positive`, `negative` et `zero` (qui totalisent `count`) ; un groupe sans nombre
n’a que ses nombres d’occurrences. `periods` liste dans l’ordre les périodes non vides,
`YYYY-MM` avec la `granularity` `month` ou `YYYY` avec `year` (quand l’étendue du scan contient
plus de `deep.date_stats.max_months` mois). `weekdays` a les 7 jours (lundi est `0`) et est vide
pour une colonne d’heures ; `hours` a les heures présentes, pour les dates avec heure et les
heures seulement, et est vide pour les dates. Les nombres des périodes, des jours et des heures
totalisent chacun `counted`. Les nombres d’occurrences, les minimums et les maximums sont
exacts ; la somme, la moyenne et la dispersion sont en virgule flottante de 64 bits
(`precision`). `by_period` et `by_weekday` (absents pour les heures) sont les parts de la
variance expliquée, comme l’`association` de `category_stats`. `resolution` est présent quand
l’ordre des dates ambiguës de la colonne a été lu d’après ses preuves. `source` vaut `samples`
quand l’échantillon de lignes complet du scan contenait toutes les lignes (fichiers CSV d’au
plus 1 000 lignes).

**`grouped_periods`** : les nombres exacts d’une colonne de dates par période et par catégorie.
Voir [Dates dans le temps par catégorie](deep.md#dates-dans-le-temps-par-catégorie).

```json
{
  "kind": "grouped_periods",
  "accuracy": "exact_counts",
  "source": "source",
  "temporal_kind": "date",
  "granularity": "month",
  "zone": "as_written",
  "date": "column_1", "date_display": "joined",
  "categories": {
    "field": "column_2", "display": "tier", "domain": "analytical",
    "classes": [
      {"id": "c1", "label": "gold"},
      {"id": "other", "label": "other", "kind": "other"}
    ]
  },
  "rows": 1000, "counted": 995,
  "excluded": {
    "date_missing": 5, "category_missing": 0,
    "both_missing": 0, "ambiguous": 0, "unplaced": 0
  },
  "first": "2024-01", "last": "2024-12",
  "periods": ["2024-01", "2024-02"],
  "series": [
    {"total": 520, "counts": [40, 45]},
    {"total": 0, "counts": [0, 0]}
  ],
  "association": {
    "defined": true, "n": 995, "cramers_v": 0.18,
    "corrected": 0.16, "stable": true
  }
}
```

Le plan nomme l’analyse `grouped_temporal_distribution:<dataset>:<date>><category>` : la date
est `field` et la catégorie `partner`. `granularity` vaut `day` (étendue d’au plus 732 jours),
`month` (au plus 60 ans) ou `year`. `periods` liste les périodes non vides par ordre croissant
(`YYYY-MM-DD`, `YYYY-MM` ou `YYYY`) ; `first` et `last` sont omis quand `counted == 0`. `series`
a une entrée par classe de `categories`, alignée sur `periods`, dont les valeurs `total`
totalisent `counted`.
`rows = counted + date_missing + category_missing + both_missing + ambiguous + unplaced`.
`association` est `TableAssociation` (V de Cramér), calculée sur `periods` et les catégories
nommées (sans `other`). `resolution` est présent quand des dates ambiguës ont été résolues
d’après les preuves. `source` vaut `samples` quand l’échantillon de lignes complet du scan
couvre les deux colonnes.

**`numeric_shape`** : la distribution des nombres d’une colonne. Voir
[La distribution des nombres](deep.md#la-distribution-des-nombres).

```json
{
  "kind": "numeric_shape",
  "accuracy": "exact",
  "storage": "table",
  "count": 3000,
  "distinct": 2338,
  "moments": {"precision": "float64", "skewness": 5.1256, "excess_kurtosis": 51.2233},
  "tukey": {"accuracy": "exact",
            "q1": {"level": 0.25, "value": 9.86, "accuracy": "exact"},
            "q3": {"level": 0.75, "value": 37.9025, "accuracy": "exact"},
            "iqr": 28.0425,
            "fences": [{"factor": 1.5, "low": -32.20375, "high": 79.96625,
                        "below": {"certain": 0, "possible": 0},
                        "above": {"certain": 235, "possible": 235}}]},
  "scale": {"places": [{"places": 2, "count": 3000}], "max_places": 2,
            "trailing_zero": 279, "mixed": false},
  "log": {"kind": "bins", "strategy": "log", "requested_strategy": "log", "bounds_source": "range", "...": "..."},
  "equal_count": {"kind": "bins", "strategy": "sample_quantile", "...": "..."}
}
```

`storage` vaut `table` quand chaque nombre différent a été compté (`accuracy` vaut `exact`) et
`grid` au-delà de `deep.shape.max_values` (`exact_counts`) : `distinct` n’existe qu’avec la
table, les quartiles de `tukey` sont des estimations lues dans des intervalles dont la largeur
est une puissance de deux (`accuracy` vaut `bounds`, avec `lower` et `upper` sur `q1` et `q3`),
et chaque nombre d’une borne est encadré par `certain` et `possible`. `moments` contient
`skewness` (le troisième moment standardisé de la population) et `excess_kurtosis` (le
quatrième, moins 3), à partir de sommes centrées en virgule flottante de 64 bits (`precision`),
ou une `reason` à la place : `no_variance`, `too_few_values` ou `not_representable`.
`tukey.fences` a les bornes pour un `factor` de 1,5 et de 3 écarts interquartiles (`low`,
`high`) et les nombres strictement au-delà, `below` et `above`. `scale.places` compte les
nombres selon les chiffres écrits après le séparateur décimal, `trailing_zero` ceux dont la
dernière décimale est un 0, et `mixed` vaut `true` quand les nombres décimaux n’ont pas tous le
même nombre de décimales. `log` (absent avec une `log_reason`, `non_positive`, quand un nombre
n’est pas positif) et `equal_count` sont des histogrammes `bins` (voir `numeric_histogram`) dont
la `strategy` vaut `log` (bornes à rapports égaux) ou `sample_quantile` ; les nombres sont
exacts quel que soit le stockage.

**`datetime_parts`** : les parties des dates du calendrier d’un champ. Voir
[Les parties des dates](deep.md#les-parties-des-dates).

```json
{
  "kind": "datetime_parts",
  "accuracy": "exact",
  "temporal_kind": "date",
  "zone": "as_written",
  "values": 1500, "count": 1316, "ambiguous": 0, "invalid": 52, "unplaced": 132,
  "scan_not_tested": 0,
  "invalid_reasons": [{"reason": "invalid_calendar_date", "count": 37}],
  "year_months": [{"period": "2022-03", "count": 38}],
  "weekdays": [{"value": 0, "count": 190}],
  "as_of": "2023-06-30", "after_as_of": 818
}
```

`values = count + ambiguous + invalid + unplaced` ; `count` et `ambiguous` sont ceux du bloc
`temporal` du scan et `invalid` l’`invalid` de son détecteur de dates (les `scan_not_tested`
valeurs qu’il n’a pas testées ont été lues ici, et en ont ajouté au plus autant). `year_months`
liste dans l’ordre les mois présents, sous la forme `{period: "YYYY-MM", count}` ; les nombres
par année et par mois de l’année en sont des sommes et ne sont pas répétés. `weekdays` (0 pour
lundi à 6) liste tous les jours de la semaine et `hours` (0 à 23) les heures présentes, pour les
dates avec heure et les heures ; une colonne d’heures (`temporal_kind` vaut `time`) n’a que
`hours`. Les dates sont placées selon la date du calendrier telle qu’elle est écrite (`zone`).
`as_of` et `after_as_of` existent quand `deep.datetime.as_of` est réglé. `simulation` existe
quand `ambiguous` ne vaut pas 0 : `readings` a une entrée par ordre (`DMY`, `MDY`) avec les
`year_months`, les `weekdays` et le nombre `placed` que donneraient les dates ambiguës, et
`after_as_of`.

**`resolution`** (dans `periods` et `datetime_parts`, absent quand les dates ambiguës n’ont pas
été lues) : l’ordre dans lequel les dates ambiguës ont été lues. Les deux résultats ont aussi
`resolved`, le nombre de dates ambiguës que cela a rendues valides (0 sans `resolution`).
`order` vaut `DMY` ou `MDY`, `source` vaut `evidence` (les dates sans ambiguïté de la colonne ne
se lisent que dans cet ordre, quel que soit leur séparateur ; l’ordre de la configuration n’est
pas une `resolution`, le scan l’a déjà utilisé) et `evidence` compte les dates sans ambiguïté
par ordre. Les dates `resolved` sont comptées dans `count` et `ambiguous` vaut 0
(`values = count + ambiguous + invalid + unplaced`). Voir
[Dates ambiguës lues d’après les preuves](deep.md#dates-ambiguës-lues-daprès-les-preuves).

**`measures`** : les nombres d’un champ de montants avec une devise, de pourcentages ou de
quantités avec une unité, lus comme les a lus le `detector` du scan (`currency`, `percentage` ou
`quantity`).

```json
{
  "kind": "measures",
  "accuracy": "exact",
  "storage": "table",
  "computed_from": "source",
  "detector": "currency",
  "values": 2000,
  "parsed": 1662,
  "ambiguous": 99,
  "invalid": 67,
  "unparsed": 172,
  "scan_not_tested": 0,
  "homogeneous": false,
  "overall": {
    "count": 1662,
    "distinct": 1654,
    "numeric": {"count": 1662, "min": -9985.75, "max": 997.93, "...": "..."},
    "modes": [26.83, 167.93, 412.57, 542.35,
              577.06, 585.4, 645.85, 992.14],
    "modes_truncated": false,
    "histogram": {"kind": "bins", "bounds_source": "range", "...": "..."}
  },
  "groups": [
    {"marker": "$", "count": 906, "numeric": {"...": "..."},
     "histogram": {"...": "..."}}
  ],
  "markers": {
    "kind": "currency",
    "count": 1761,
    "distinct": 3,
    "listed": [{"value": "$", "count": 1005, "parsed": 906, "share": 0.5707}],
    "truncated": false,
    "modes": ["$"],
    "dominant_share": 0.5707,
    "rare": {"share_below": 0.01, "markers": 0, "count": 0},
    "layout": {"before": 1312, "after": 449, "spaced": 756, "unspaced": 1005}
  }
}
```

- `values` sont les valeurs du champ : `parsed` ont un nombre, `ambiguous` ont une partie
  numérique que les réglages peuvent lire de deux façons (comptées, sans jamais recevoir de
  nombre), `invalid` ont la forme d’un montant qui n’en est pas un, et `unparsed` sont les
  autres. Elles totalisent `values`. Quand le détecteur du scan a testé toutes les valeurs, les
  trois premiers sont ses `matched`, `ambiguous` et `invalid`, et les nombres de chaque devise
  ou unité sont ceux de ses `details` ; une différence donne `scan_mismatch`. `scan_not_tested`
  compte les valeurs que le détecteur du scan n’a pas testées et que la seconde lecture a lues :
  elle trouve au moins ce qu’a trouvé le scan, jamais plus que ce qu’ajoutent ces valeurs.
- `resolved` et `resolution` apparaissent quand les valeurs sans ambiguïté de la colonne
  prouvent une convention pour les valeurs ambiguës : `resolution` a la `convention` (`dot` ou
  `comma`), la `source` (`evidence`) et l’`evidence`, les valeurs sans ambiguïté que le
  détecteur du scan a comptées dans chaque convention. `resolved` est le nombre de valeurs lues
  ainsi (les ambiguës et, avec `comma`, `1.250` lu comme 1250), `parsed` les comprend et
  `ambiguous` est ce qui reste, 0. Sinon, `resolved` vaut 0 et `resolution` est absent. Voir
  [Valeurs avec une unité lues d’après les
  preuves](deep.md#valeurs-avec-une-unité-lues-daprès-les-preuves).
- `overall`, chacun des `groups` et `other` sont des niveaux. Un niveau a `count`, `numeric`
  (les membres du bloc `numeric` du scan, `coverage` étant la part de `values`), `histogram` (un
  résultat `dense_counts` ou `bins`) et, avec le `storage` `table`, `distinct` (les nombres
  différents) et `modes` (dix au plus). `groups` sont les devises ou les unités qui ont un
  nombre, les plus fréquentes d’abord, au nombre de `max_groups` ; `other` (absent quand il est
  vide) réunit les autres, avec `markers`, leur nombre. Rien n’est converti : `homogeneous` vaut
  `false` quand plusieurs devises ou unités ont des nombres.
- `storage` vaut `table` quand chaque nombre a été compté exactement : la médiane, les quantiles
  et les modes sont `exact`, et `accuracy` vaut `exact`. Au-delà de `max_values` paires
  différentes d’un marqueur et d’un nombre, chaque groupe continue dans des intervalles dont la
  largeur est une puissance de deux : `storage` vaut `grid`, `accuracy` vaut `exact_counts`, les
  nombres, les sommes et les extrêmes restent exacts, la médiane de `numeric` est `limited`
  (raison `max_values`) et les quantiles de l’histogramme sont des estimations avec leurs
  bornes. La largeur ne dépend que de l’étendue des nombres, pas de leur ordre.
- `markers` compte les valeurs écrites avec chaque devise, `%` ou unité, lues ou ambiguës
  (`parsed` d’entre elles ont un nombre) : `count`, `distinct`, `listed` par nombre décroissant
  puis par texte (`truncated` au-delà de 1 000), `modes`, `dominant_share`, `rare` (les
  marqueurs écrits dans moins de 1 % d’entre elles) et `layout` (le marqueur `before` ou `after`
  le nombre, `spaced` ou non). `kind` vaut `currency`, `percent` ou `unit`.
- `percent_range`, pour les pourcentages seulement, compte les valeurs lues sous 0 (`below`), de
  0 à 100 (`within`) et au-dessus de 100 (`above`).
- `computed_from` vaut `samples` quand le scan contient toutes les valeurs distinctes avec leur
  nombre exact : la source n’est pas lue et le résultat est le même.

**`residual_values`** : les valeurs que les formes et les détecteurs laissent de côté.

```json
{
  "kind": "residual_values",
  "accuracy": "exact",
  "computed_from": "source",
  "records": true,
  "values": 3000,
  "tables": [
    {
      "source": "pattern", "state": "other",
      "occurrences": 100, "distinct": 3, "complete": true,
      "untracked": 0, "too_long": 0, "truncated": false,
      "listed": [
        {"value": "x", "count": 38, "first_record": 23},
        {"value": "n/a", "count": 33, "first_record": 13}
      ]
    },
    {
      "source": "detector", "detector": "date", "state": "invalid",
      "occurrences": 131, "distinct": 83, "complete": true,
      "untracked": 0, "too_long": 0, "truncated": true,
      "listed": [{"value": "2002-02-31", "count": 5, "first_record": 604}],
      "reasons": [{"reason": "invalid_calendar_date", "count": 131}]
    }
  ],
  "patterns": [
    {"id": "p1", "render": "XX9999", "occurrences": 1622,
     "distinct": 1619, "distinct_accuracy": "exact",
     "example": "CH7427", "first_record": 3}
  ],
  "pattern_excluded": {"non_string": 0, "too_long": 0, "too_complex": 0},
  "detectors": [
    {"detector": "date", "eligible": 3000, "matched": 2705, "ambiguous": 0,
     "invalid": 131, "not_matched": 164, "scan_not_tested": 0}
  ]
}
```

- Une table contient ce qu’une source laisse de côté dans un état. La source `pattern` a l’état
  `other` : les valeurs qu’aucune forme candidate ne lit. Une source `detector` nomme un
  détecteur du scan, rejoué sur le texte d’analyse de chaque valeur comme l’a lue la première
  lecture, et a l’état `invalid` (la forme que cherche le détecteur, mais une valeur qui ne
  tient pas) ou `not_matched`. Une table sans occurrence est absente.
- `occurrences` est exact. Une valeur entre dans la table à sa première rencontre, donc le
  nombre de chaque valeur listée est exact. Au plus `max_tracked` valeurs distinctes sont
  suivies par table ; les occurrences des valeurs rencontrées ensuite sont seulement comptées
  dans `untracked`, une valeur de plus de `max_value_length` caractères est comptée dans
  `too_long` et jamais listée, et `complete` vaut alors `false`. `distinct` compte les valeurs
  suivies ; `listed` contient les `max_listed` plus fréquentes, par nombre puis par texte, et
  `truncated` dit que davantage étaient suivies.
- `reasons` répartissent les occurrences d’une table `invalid` selon la raison qu’a donnée le
  détecteur.
- `patterns` donne à chaque forme candidate du scan ses `occurrences` (chaque valeur compte pour
  la forme la plus précise qui la lit, comme dans `pattern_counts`), le nombre `distinct` de
  valeurs qu’elle lit sur toutes les occurrences (`exact`, ou `at_least` quand le budget de
  mémoire a arrêté les ensembles), une valeur qu’elle lit et, avec `records`, l’enregistrement
  de cette valeur. `pattern_excluded` compte les valeurs que les formes ne testent pas : les
  chaînes plus longues que ce que lit la déduction, les chaînes de trop d’éléments et les
  nombres ou booléens JSON.
- `detectors` répète les nombres de chaque détecteur rejoué. Ils sont comparés à la couverture
  du scan : exactement quand le scan a testé toutes les valeurs et, quand il en a laissé sans
  test (détection adaptative), au moins ce qu’il a compté et pas plus que ce que ces valeurs
  peuvent ajouter. Une différence donne `scan_mismatch`.
- `records` vaut `true` quand la source a été lue : chaque valeur listée a alors le
  `first_record` (à partir de 1) de sa première occurrence. Quand le scan contient toutes les
  valeurs distinctes avec leur nombre exact, la source n’est pas lue, `computed_from` vaut
  `samples`, `records` vaut `false` et les enregistrements sont absents ; le réglage
  `deep.residuals.records` lit quand même la source.

**`duplicates`** et **`duplicates_limited`** : les valeurs trouvées plus d’une fois dans une
colonne qui ressemble à un identifiant, ou dans une combinaison de deux colonnes.

```json
{
  "kind": "duplicates",
  "accuracy": "exact",
  "computed_from": "source",
  "records": true,
  "values": 1000000,
  "distinct": 999890,
  "redundant": 110,
  "unique": false,
  "repeated": {
    "distinct": 100, "occurrences": 210, "tracked": 100,
    "untracked": 0, "complete": true, "truncated": true,
    "listed": [{"value": "8a1f03c9d2", "count": 4, "first_record": 52113}]
  }
}
```

- `values` sont les valeurs lues, `distinct` les valeurs d’origine distinctes (exact),
  `redundant` vaut `values - distinct` et `unique` dit que rien ne se répète.
  `repeated.distinct` est le nombre de valeurs présentes plus d’une fois et
  `repeated.occurrences` toutes leurs occurrences, la première de chacune comprise.
- La valeur d’une entrée listée a son `count` (exact) et, avec `records`, son `first_record`.
  Jusqu’à `max_tracked` valeurs répétées sont suivies ; les occurrences des autres sont dans
  `untracked` et mettent `complete` à `false` et la précision à `exact_counts`. `listed`
  contient les `max_listed` plus répétées.
- Quand la source est lue, une valeur est gardée sous forme d’une empreinte BLAKE2b de 128 bits
  avec l’enregistrement de sa première occurrence, pour que la mémoire ne dépende pas de la
  longueur des valeurs ; deux valeurs entrent en collision avec une probabilité inférieure à une
  sur 10^20 pour un milliard de valeurs. Quand le scan contient toutes les valeurs distinctes
  avec leur nombre exact, celles qui se répètent s’en déduisent (`computed_from` vaut `samples`,
  sans enregistrement).
- Pour une combinaison de deux colonnes (une demande de l’analyse avec un `partner`), `columns`
  les nomme, `values` sont les lignes où les deux ont une valeur, `incomplete` les lignes où
  l’une n’en a pas, et la `value` d’une entrée listée est la liste de leurs valeurs. La source
  est toujours lue.
- `duplicates_limited` est le résultat quand le budget de mémoire a arrêté la recherche
  (`status` vaut `limited`, raison `memory_budget`) : `values_read` valeurs ont été rencontrées,
  dont au moins `distinct` valeurs distinctes et `repeated` répétées. C’est une borne
  inférieure, jamais un nombre définitif.

**`position_drift`** : un champ suivi selon la position dans le fichier.

```json
{
  "kind": "position_drift",
  "accuracy": "exact",
  "records": 1003, "values": 869, "missing": 134,
  "slices": [
    {"first_record": 1, "records": 101, "values": 97, "missing": 4},
    {"first_record": 102, "records": 100, "values": 0, "missing": 100}
  ],
  "missing_association": {
    "defined": true, "n": 1003,
    "effective_categories": 2, "effective_classes": 10,
    "chi_square": 747.43, "degrees": 9, "cramers_v": 0.863,
    "corrected": 0.858, "low_share": 0.0, "stable": true, "sparse": 0
  },
  "followed": {
    "distinct": 4,
    "listed": [
      {"value": "QC", "type": "string", "count": 429,
       "counts": [101, 100, 99, 24, 22, 32, 29, 22, 0, 0],
       "first_slice": 0}
    ],
    "other": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "association": {"defined": true, "corrected": 0.704, "...": "..."}
  }
}
```

- `slices` contient toujours dix entrées. Leurs `records` totalisent le `record_count` du jeu de
  données, `values + missing = records` dans chacune, et la somme des `values` est égale au
  `values.count` du scan, sinon le résultat est `scan_mismatch`. `new_values`, les valeurs
  distinctes vues pour la première fois dans la tranche, n’est présent qu’avec `followed`.
- `missing_association` et `followed.association` ont les membres de l’`association` d’un
  résultat `crosstab` : `defined` vaut `false`, avec une `reason` (`single_category` quand rien
  ne manque), quand il n’y a pas de score. La première est le tableau de la présence (deux
  lignes) par tranche, la seconde celui de chaque valeur distincte par tranche.
- `followed` est présent quand le plan a demandé les valeurs (`values` vaut 1) et liste les
  `max_listed` plus fréquentes par nombre, puis par texte, puis par type, avec `counts`, son
  nombre exact dans chacune des dix tranches, et `first_slice` (0 à 9). `other` additionne dans
  chaque tranche les nombres des valeurs non listées. Les nombres de chaque valeur sont comparés
  aux fréquences que liste le scan, entrée par entrée.
- Tous les nombres sont exacts. Les valeurs d’un champ dont l’exposition est `mask` ou `hide` ne
  sont jamais lues : le planificateur laisse le champ de côté.

**`missing_matrix`** : les colonnes auxquelles il manque une valeur en même temps qu’à une colonne.

```json
{
  "kind": "missing_matrix",
  "accuracy": "exact",
  "records": 1003, "missing": 134, "columns": 4, "partners": 3,
  "truncated": false,
  "listed": [
    {"field": "column_4", "display": "ref", "missing": 144, "both": 120}
  ]
}
```

- `missing` est le nombre d’enregistrements du jeu de données sans valeur pour la colonne,
  `records - values.count` du scan, qui est vérifié. `columns` est le nombre de colonnes du jeu
  de données dans la matrice, celle-ci comprise, et `partners` combien des autres n’ont pas de
  valeur dans au moins un des mêmes enregistrements.
- `listed` contient au plus `max_listed` partenaires, par part décroissante des enregistrements
  où les deux manquent parmi ceux où il manque une valeur à l’une ou à l’autre
  (`both / (missing + partner.missing - both)`), puis par `both`, puis dans l’ordre du document.
  Une partenaire est nommée par son identifiant de champ et son chemin d’affichage ; `missing`
  est son propre nombre et `both` les enregistrements où il manque une valeur aux deux.
  `truncated` vaut `true` quand `partners` dépasse la liste.
- La matrice d’un jeu de données est calculée une seule fois pour toutes ses colonnes, quelles
  que soient celles que choisit le plan, et un plan dont le paramètre `columns` n’est pas le
  nombre que donne le scan échoue avec `scan_mismatch`.

**`missing_patterns`** : les enregistrements d’un jeu de données selon l’ensemble exact des
colonnes où il leur manque une valeur. Le plan la nomme `missing_patterns:<dataset>:$`, une
seule pour le jeu de données.

```json
{
  "kind": "missing_patterns",
  "accuracy": "exact",
  "records": 1003,
  "columns": [
    {"field": "column_3", "display": "phone", "missing": 134},
    {"field": "column_4", "display": "ref", "missing": 144}
  ],
  "complete_records": 845,
  "distinct": 3,
  "complete": true,
  "untracked": 0,
  "listed": [
    {"columns": ["column_3", "column_4"], "count": 120},
    {"columns": ["column_4"], "count": 24}
  ],
  "other_patterns": 1,
  "other_records": 14
}
```

- `columns` sont les colonnes de la matrice de `missing_matrix`, dans l’ordre du document,
  chacune avec `missing`, `records - values.count` du scan, qui est vérifié.
- Une combinaison est l’ensemble des colonnes où il manque une valeur à un enregistrement qui en
  a une dans toutes les autres : chaque enregistrement est compté dans une seule combinaison.
  `complete_records` ont une valeur dans toutes les colonnes. `listed` contient au plus
  `max_listed` combinaisons (`max_patterns_listed`, 200 par défaut), par `count` décroissant,
  puis celles qui ont le moins de colonnes, puis par ordre d’apparition ; ses `columns` sont des
  identifiants de champs dans l’ordre du document. `other_patterns` et `other_records`
  additionnent les combinaisons non listées.
- Une combinaison est suivie dès son premier enregistrement, jusqu’à `max_patterns` (1 000 par
  défaut), et comptée exactement. Les enregistrements d’une combinaison rencontrée une fois la
  table pleine sont additionnés dans `untracked`, `complete` vaut alors `false` et `distinct`
  est une borne inférieure. `complete_records`, les nombres listés, `other_records` et
  `untracked` totalisent `records`.
- Un plan dont le paramètre `columns` n’est pas le nombre que donne le scan échoue avec
  `scan_mismatch`.

**`date_order`** : l’ordre des dates de deux colonnes, enregistrement par enregistrement.

```json
{
  "kind": "date_order",
  "accuracy": "exact",
  "records": 100000, "compared": 69105, "equal": 0, "broken": 22,
  "excluded": {"missing": 16408, "not_a_date": 0, "ambiguous": 14487, "other_kind": 0},
  "truncated": true,
  "listed": [{"record": 11656, "first": "2026-12-09", "second": "2021-08-01"}]
}
```

- L’analyse appartient à la première colonne de la paire ; le `partner` de l’analyse est la
  seconde. Les enregistrements `compared` ont dans les deux colonnes une date de même sorte ;
  parmi eux, `equal` tombent à la même date ou au même instant et `broken` ont la première après
  la seconde. `records` vaut `compared` plus les quatre nombres d’`excluded`, et est comparé au
  scan (`scan_mismatch`).
- `listed` contient au plus `max_listed` enregistrements hors de l’ordre, dans l’ordre du
  fichier, `record` comptant à partir de 1 ; `first` et `second` sont en ISO 8601. `truncated`
  vaut `true` quand `broken` dépasse la liste.
- Paramètre du plan : `max_listed`. Il fait partie de la clé du résultat.

**`date_delta`** : la distribution des durées écoulées (`second - first`) entre deux colonnes de
dates.

```json
{
  "kind": "date_delta",
  "accuracy": "exact",
  "precision": "exact",
  "source": "source",
  "temporal_kind": "date",
  "unit": "days",
  "records": 1000, "compared": 980,
  "excluded": {
    "missing": 20, "not_a_date": 0,
    "ambiguous": 0, "other_kind": 0
  },
  "negative": 3, "zero": 12, "positive": 965,
  "numeric": {"count": 980, "min": -4, "max": 365, "mean": 48.2},
  "quantiles": [
    {"level": 0.5, "value": 42, "accuracy": "exact"}
  ],
  "histogram": {"kind": "dense_counts", "count": 980, "...": "..."}
}
```

- Le plan nomme l’analyse `date_delta:<dataset>:<first>><second>` : `first` est `field` et
  `second` est `partner`. `unit` vaut `days` (différence exacte en jours entiers du calendrier)
  pour le `temporal_kind` `date`, et `seconds` pour `datetime_naive` ou `datetime_aware`.
- `records = compared + missing + not_a_date + ambiguous + other_kind`, et
  `compared = negative + zero + positive`.
- Jusqu’à `deep.date_delta.max_values` durées distinctes sont comptées dans une table exacte
  (`accuracy` vaut `exact`), qui donne un histogramme `dense_counts` pour les étendues d’au plus
  65 536 jours entiers ou un histogramme `bins` sinon. Au-delà de `max_values`, les durées
  s’accumulent dans des intervalles en puissances de deux (`accuracy` vaut `exact_counts`, avec
  des quantiles estimés et bornés).
- Quand `compared == 0`, `numeric` et `histogram` sont omis et `quantiles` est vide.
  `resolution_first` et `resolution_second` apparaissent quand des dates ambiguës de l’une ou
  l’autre colonne ont été résolues d’après les preuves.
- `source` vaut `samples` quand l’échantillon de lignes complet du CSV couvre les deux colonnes.
  Paramètres du plan : `max_values` et `bins`.

**`duplicate_rows`** : les copies en trop de lignes entières d’un fichier CSV, comptées avec le
moteur de Dedup.

```json
{
  "kind": "duplicate_rows",
  "accuracy": "exact",
  "identity": "full_decoded_csv_row_v1",
  "calculation_version": 1,
  "records": 2600, "distinct_rows": 2000, "extra_copies": 600, "duplicate_groups": 540,
  "storage": "memory",
  "source_sha256": "6d4d860f..."
}
```

- L’analyse appartient au jeu de données, sous le champ `$`
  (`duplicate_rows_count:<dataset>:$`), et seule une source CSV à un seul jeu de données l’a.
  `identity` dit comment deux lignes sont comparées : les cellules décodées de la ligne entière,
  sans normalisation, comme les compare `tabalyst dedup`. `calculation_version` change avec la
  signification du nombre.
- `accuracy` vaut `exact` : la lecture est allée jusqu’à la fin du fichier. `extra_copies` est
  ce que Dedup donne pour lui, `records` le nombre d’enregistrements de données (comparé au
  scan, `scan_mismatch`), et `source_sha256` le SHA-256 qu’a calculé la lecture, qui doit être
  celui du scan (sinon `StaleSource`, et aucun document n’est écrit). L’analyse est `complete`.
- `accuracy` vaut `lower_bound` : la lecture s’est arrêtée à un plafond après `records`
  enregistrements. L’analyse est `limited` avec la `reason` `memory_budget`, `disk_budget` ou
  `row_limit`, `extra_copies` et `duplicate_groups` sont des bornes inférieures, `distinct_rows`
  compte les lignes lues, et il n’y a pas de `source_sha256`.
- `storage` vaut `memory` ou `disk` : où a fini la table des lignes distinctes. Aucun fichier
  n’est écrit à côté de la source.
- Paramètres du plan : `memory_mb`, `disk_mb` et `max_rows` (les réglages `deep.copies`). Ils
  font partie de la clé du résultat.

**`missing_id_copies`** : les copies en trop des lignes auxquelles il manque une valeur, par
colonne d’identifiants d’un fichier CSV.

```json
{
  "kind": "missing_id_copies",
  "accuracy": "exact",
  "identity": "full_decoded_csv_row_v1",
  "calculation_version": 1,
  "records": 2280,
  "storage": "memory",
  "columns": [
    {"field": "column_1", "rows_without_id": 40,
     "distinct_rows_without_id": 25,
     "extra_copies_without_id": 15}
  ],
  "source_sha256": "da113752..."
}
```

- L’analyse appartient au jeu de données, sous le champ `$` (`missing_id_copies:<dataset>:$`),
  et une seule lecture compte toutes les colonnes de `columns`. Une cellule a une valeur quand
  le scan l’a comptée dans `values.count` ; `rows_without_id` est comparé au scan
  (`scan_mismatch`) et `records` à son nombre d’enregistrements. Une copie répète la ligne
  entière, donc `extra_copies_without_id` est exactement le nombre de copies en trop des lignes
  auxquelles il manque une valeur dans cette colonne, et `distinct_rows_without_id` le nombre de
  lignes distinctes parmi elles.
- `accuracy` vaut `exact` : la lecture est allée jusqu’à la fin du fichier et `source_sha256`
  est celui du scan. `lower_bound` : elle s’est arrêtée à un plafond (`memory_budget`,
  `disk_budget` ou `row_limit`, l’analyse est `limited`), tous les nombres sont des bornes
  inférieures et il n’y a pas de `source_sha256`.
- Paramètres du plan : `memory_mb`, `disk_mb`, `max_rows` et `columns` (une liste JSON de
  l’identifiant de champ et de la position, à partir de 1, de chaque colonne). Ils font partie
  de la clé du résultat.

**`array_profile`** : les longueurs des tableaux d’un champ.

```json
{
  "kind": "array_profile",
  "accuracy": "exact",
  "arrays": 414, "empty": 61, "items": 998,
  "min_length": 0, "max_length": 5, "mean_length": 2.41,
  "quantiles": [
    {"level": 0.5, "value": 2, "accuracy": "exact"}
  ],
  "length_histogram": [
    {"length": 0, "count": 61},
    {"length": 1, "count": 86}
  ]
}
```

- `arrays`, `empty`, `items`, `min_length` et `max_length` sont comparés au bloc `arrays` du
  scan, qui a compté les mêmes occurrences. `length_histogram` contient toutes les longueurs
  présentes, par ordre croissant, et les `quantiles` (niveaux 0,05, 0,25, 0,5, 0,75 et 0,95)
  sont exacts et calculés à partir de lui, comme pour un histogramme d’entiers. Une source qui a
  plus de longueurs distinctes que n’en permettait le plan (`max_lengths`) échoue avec
  `scan_mismatch`.

**`structure_variants`** : les ensembles de clés des objets d’un champ, ou des enregistrements.

```json
{
  "kind": "structure_variants",
  "accuracy": "exact",
  "objects": 500, "keys": 4, "always": 2,
  "key_names": ["id", "tags", "orders", "addr"],
  "key_names_truncated": false,
  "distinct": 4, "complete": true, "untracked": 0,
  "listed": [
    {"count": 268, "keys": 4, "absent": [], "absent_total": 0},
    {"count": 146, "keys": 3, "absent": ["addr"], "absent_total": 1}
  ],
  "other_objects": 0
}
```

- Les enregistrements d’une source JSON sont le champ `$` du plan, que le scan ne contient comme
  aucun champ : `candidate.field` vaut `"$"` et son affichage `$`. `objects` est comparé aux
  occurrences de l’objet dans le scan (`native_types.object`, ou `record_count` pour `$`), et
  les objets qui contiennent chaque clé au `presence.present` du champ en dessous.
- Un ensemble est formé des clés que le scan a nommées sous l’objet (`keys` en tout, les
  `max_keys` premières étant nommées dans `key_names` dans l’ordre du scan, avec
  `key_names_truncated`). `listed` contient au plus `max_listed` ensembles, les plus fréquents
  d’abord (à égalité, par ordre d’apparition). `keys` est le nombre de clés qu’a l’ensemble,
  `absent` les clés de `key_names` qui lui manquent et `absent_total` combien de clés lui
  manquent en tout. `always` compte les clés que tous les objets ont.
- Au plus `max_variants` ensembles sont suivis, chacun compté exactement dès son premier objet.
  `complete` vaut `false` quand un objet avait un autre ensemble : `distinct` est alors une
  borne inférieure, `untracked` compte ces objets, et `other_objects` les objets des ensembles
  suivis qui ne sont pas listés.

**`text_profile`** : les mots, les lignes et les chiffres des textes d’un champ.

```json
{
  "kind": "text_profile",
  "accuracy": "exact",
  "texts": 3000, "characters": 610108, "words": 117718,
  "min_words": 15, "max_words": 63, "mean_words": 39.24,
  "lines": 4023, "max_lines": 2, "multi_line": 1023,
  "digits": 117285, "digit_share": 0.192,
  "word_buckets": [{"low": 8, "high": 15, "count": 35}],
  "line_buckets": [{"low": 1, "high": 1, "count": 1977}],
  "digit_buckets": [0, 87, 1640, 1209, 64, 0, 0, 0, 0, 0, 0]
}
```

- `texts` est le nombre de chaînes de contenu du champ et est comparé au scan. Les textes sont
  ceux d’origine : un mot est ce que coupe `str.split`, une ligne ce que coupe `str.splitlines`,
  un chiffre un chiffre décimal d’Unicode (catégorie `Nd`). Une classe compte les textes dont le
  nombre va de `low` à `high` (0 ; 1 ; de 2 à 3 ; de 4 à 7 ; et ainsi de suite), de la première
  qui contient un texte à la dernière. `digit_buckets` a 11 nombres : les textes sans chiffre,
  puis ceux dont les chiffres forment jusqu’à un dixième des caractères, jusqu’à deux dixièmes,
  et ainsi de suite jusqu’à la totalité.

**`character_profile`** : la carte exacte des caractères d’un champ.

```json
{
  "kind": "character_profile",
  "basis": "exact",
  "values": 3000, "characters": 21089, "distinct": 37,
  "top": [{"char": "e", "codepoint": 101, "occurrence_count": 2760}],
  "scripts": [{"name": "LATIN", "occurrence_count": 20860}],
  "categories": [{"name": "Ll", "occurrence_count": 17665}],
  "ends_uppercase": 0, "ends_lowercase": 3000, "title_case": 2967,
  "with_emoji": 0, "emoji_sequences": 0, "emoji": []
}
```

- Les membres sont ceux de la [carte des caractères](format.md#carte-des-caractères) du scan, comptés
  sur toutes les chaînes d’origine au lieu des échantillons. `values` est le nombre de chaînes
  de contenu du champ et est comparé au scan. Un champ qui a plus de caractères ou d’emoji
  distincts que n’en contiennent les tables est `limited` (raison `character_limit`) et n’a pas
  de résultat. Quand le scan liste toutes les valeurs distinctes, il répond seul, donc l’analyse
  ne s’exécute pas.

**`fingerprint_distinct`** : les valeurs distinctes d’un champ, distinguées par une empreinte.

```json
{
  "kind": "fingerprint_distinct",
  "accuracy": "fingerprint_based",
  "algorithm": "blake2b", "bits": 128,
  "values": 3000, "distinct": 300, "redundant": 2700, "unique": false,
  "repeated": 299, "repeated_occurrences": 2999,
  "listed": [{"digest": "992bd5b9...", "count": 21}],
  "truncated": true
}
```

- Une valeur est désignée par l’empreinte que le scan donne à ses textes longs : BLAKE2b sur le
  type natif, un octet NUL et le texte en UTF-8, 128 bits, en hexadécimal. `values` est comparé
  au scan, et `distinct` à son nombre de valeurs distinctes quand il l’a compté, ou à la borne
  inférieure qu’il a prouvée. `repeated` compte les valeurs distinctes trouvées plus d’une fois,
  `repeated_occurrences` leurs occurrences, et `listed` les `max_listed` trouvées le plus
  souvent (puis par empreinte), `truncated` disant qu’il y en a d’autres. Quand la mémoire du
  plan ne suffit pas, le résultat est `distinct_limited` (statut `limited`, raison
  `memory_budget`).

**`sensitive_forms`** : les masques et les classes d’un champ masqué, sans aucune valeur.

```json
{
  "kind": "sensitive_forms",
  "accuracy": "exact",
  "exposure": "mask",
  "values": 4000, "forms": 10, "complete": true, "untracked": 0,
  "min_count": 5,
  "listed": [{"form": "999.999.9.999", "count": 690}],
  "other_forms": 0, "other_values": 0,
  "classes": {
    "detector": "ip_address",
    "listed": [{"form": "ipv4_private", "count": 2700}],
    "other": 8, "unclassified": 0
  }
}
```

- Une `form` est le masque que l’exposition donne au texte d’analyse d’une valeur, et une classe
  est prise dans une liste fermée : pour `ip_address`, la version et la plage (`ipv4_public`,
  `ipv4_private`, `ipv4_loopback`, `ipv4_link_local`, `ipv4_shared`, `ipv4_multicast`,
  `ipv4_unspecified`, `ipv4_reserved` et les mêmes pour `ipv6`), pour `phone`, `fr_01` à
  `fr_09`, `nanp_geographic`, `nanp_toll_free` et `nanp_premium`. `classes` est absent pour un
  champ qu’aucun de ces détecteurs ne lit, et `unclassified` compte les valeurs que le détecteur
  n’a pas lues, nombres natifs compris.
- Aucun nombre inférieur à `min_count` n’est écrit : les masques et les classes qui ont moins de
  valeurs sont additionnés dans `other_forms`, `other_values` et `other`, de même que le moins
  fréquent de la liste quand la somme serait sinon inférieure à `min_count`. `listed` contient
  au plus `max_listed` masques, les plus fréquents d’abord (à égalité, par texte). `forms`
  compte les masques distincts, une borne inférieure quand `complete` vaut `false` : au plus
  `max_tracked` masques sont suivis, chacun compté exactement dès sa première occurrence, et
  `untracked` valeurs en ont un autre (elles font partie d’`other_values`).
- `values` est comparé au scan, et chaque masque que liste le scan à son nombre, donc un champ
  masqué dont les fréquences diffèrent échoue avec `scan_mismatch`. Un champ dont l’exposition
  est `hide` n’a pas ce résultat, et le document ne contient jamais une valeur du champ.

Le résultat `distinct` de l’analyse `exact_distinct` peut aussi être celui d’un champ dont
l’exposition est `mask` ou `hide`, quand `deep.sensitive.enabled` vaut `true` (la valeur par
défaut est `false`) ; le paramètre `exposure` de l’analyse la nomme alors. Il contient les deux
mêmes nombres.

## Clé et réutilisation

La `key` d’une analyse est une empreinte du scan sur lequel elle repose, de l’analyse et de sa
version, du champ (et de son partenaire, pour une paire ou un tableau), de la méthode avec ses
paramètres effectifs et du domaine des valeurs. Parmi ces paramètres figurent :

- le nombre d’intervalles et la stratégie ;
- pour un tableau, la caractéristique, ses classes et les seuils de ses règles ;
- pour une extraction de mesures, le détecteur, `max_groups`, `max_values` et les intervalles ;
- pour les valeurs laissées de côté, les sources et les réglages de `deep.residuals` ;
- pour les valeurs répétées, les réglages de `deep.duplicates` ;
- pour les nombres par catégorie, les catégories gardées, les intervalles et leur stratégie ;
- pour `date_delta`, `max_values` et `bins` ;
- pour `grouped_temporal_distribution`, la granularité, l’ordre des dates et `max_categories` ;
- pour une colonne suivie selon la position, si ses valeurs sont suivies et combien sont listées ;
- pour les valeurs manquantes ensemble, le nombre de colonnes et les partenaires listées ;
- pour les longueurs des tableaux, le plus grand nombre de longueurs comptées ;
- pour les ensembles de clés, le plus grand nombre d’ensembles suivis, listés et nommés ;
- pour les textes, les textes listés ;
- pour les colonnes sensibles, le plancher, les masques listés et suivis et le détecteur des
  classes ;
- pour le décompte d’un champ masqué ou caché, son exposition.

La clé ne contient ni budget, ni estimation, ni présentation. Une exécution garde les analyses
complètes du document conservé dont elle redonnerait la clé, et calcule les autres. Un document
dont la `base` n’est pas celle du scan actuel ne correspond à aucune de ses clés et est refait,
de même qu’un fichier d’un autre format ou d’une autre révision, ou un fichier qui n’est pas
valide.

## Schéma JSON

Le paquet contient le schéma JSON du document,
`tabalyst/schemas/tabalyst.scan.deep.schema.json`, généré à partir des mêmes modèles que
l’écriture. Il décrit ce qu’accepte un lecteur.

## Journal des modifications

### Version 0.2.0, révision 7

Le résultat `date_delta` de l’analyse `date_delta` (la distribution des durées écoulées
`second - first` entre deux colonnes de dates de même sorte, nommée
`date_delta:<dataset>:<first>><second>`), le membre de réglages `deep.date_delta` et le bloc de
plan `relations.deltas`. Le résultat `grouped_periods` de l’analyse
`grouped_temporal_distribution` (les nombres exacts d’une colonne de dates par `day`, `month` ou
`year` et par classe de catégorie, avec l’association du V de Cramér, nommée
`grouped_temporal_distribution:<dataset>:<date>><category>`), les membres de réglages
`deep.grouped_temporal` et `insights.deep.grouped_temporal`, et le bloc de plan
`relations.grouped_temporal`. Un document de la révision 6 est refait.

### Version 0.2.0, révision 6

Le résultat `date_stats` de l’analyse `date_stats` (les nombres d’une colonne par année et mois
ou par année, par jour de la semaine et par heure d’une colonne de dates, nommée
`date_stats:<dataset>:<date>><number>`), le membre de réglages `deep.date_stats`
(`max_candidates`, `max_months`, `automatic_pairs`) et le bloc de plan `relations.date_stats`,
ainsi que le membre de réglages `deep.stats.list_unassociated` (les paires de `category_stats`
de score 0 sur l’échantillon de lignes, listées après les autres, réglé par
`tabalyst insights`). Une catégorie de `category_stats` dont le scan liste toutes les valeurs,
numériques ou de texte, garde toutes ses valeurs jusqu’à `deep.stats.max_distinct` : son
paramètre `max_categories` est le nombre de ses valeurs quand il dépasse le réglage. Un document
de la révision 5 est refait.

### Version 0.2.0, révision 5

Le résultat `missing_patterns` de l’analyse `missing_patterns` (les enregistrements d’un jeu de
données selon l’ensemble exact des colonnes où il leur manque une valeur, une seule analyse pour
le jeu de données, nommée `missing_patterns:<dataset>:$`) et les membres de réglages
`deep.missing.max_patterns` et `deep.missing.max_patterns_listed`. Un document de la révision 4
est refait.

### Version 0.2.0, révision 4

Le résultat `analytical_distinct` de l’analyse `analytical_distinct` (le nombre exact de valeurs
distinctes après `nfc`, `trim` et `collapse_whitespace`, `complete`, ou `limited` sous la forme
d’un résultat `distinct_limited`). Le résultat `duplicate_rows` de l’analyse
`duplicate_rows_count` (les copies en trop de lignes entières d’un fichier CSV, comptées avec le
moteur de Dedup dans une lecture à part, `complete` ou `limited`) et le membre de réglages
`deep.copies` (`memory_mb`, `disk_mb`, `max_rows`). Le plan nomme l’analyse
`duplicate_rows_count:<dataset>:$`. Le résultat `missing_id_copies` de l’analyse
`missing_id_copies` (les copies en trop des lignes auxquelles il manque une valeur dans chaque
colonne d’identifiants, `complete` ou `limited` ; le plan la nomme
`missing_id_copies:<dataset>:$`). Un document de la révision 3 est refait.

### Version 0.2.0, révision 3 (Tabalyst 0.7.0)

Le résultat `date_order` de l’analyse `date_order` (l’ordre de deux dates d’un enregistrement),
le membre de réglages `deep.date_order` et le bloc de plan `relations.orders` (l’exploration des
paires de colonnes de dates sur l’échantillon de lignes). Le résultat `character_profile` de
l’analyse `character_profile` (la carte exacte des caractères d’un champ). Le résultat
`pattern_counts` suit la hiérarchie du scan : `families` (chacune avec ses `patterns` et leurs
`nodes`, les valeurs `distinct` de chacun avec leur précision, les `tables` de ses facettes et
ses `new_variants`), `unknown_structure` et `algorithm_version` remplacent `candidates`, `other`
et `overlaps`. Les réglages ont le membre `deep.patterns` (`table_bytes`, `distinct_bytes`), et
les paramètres de plan de `pattern_validation` les membres `nodes`, `facets`, `table_bytes`,
`distinct_bytes`, `grammar_version`, `algorithm_version` et `discovery_sha256` : les trois
derniers disent quelle découverte a produit les formes que compte le résultat, donc un résultat
n’est réutilisé que pour la même. Un document de la révision 2 est refait.

### Version 0.2.0, révision 2

Le résultat `pearson` a la droite de la paire (`slope`, `intercept`, `r_squared`) et la
corrélation de rang `rank` (`spearman_binned`, une estimation avec des bornes certaines) ;
l’analyse `pearson_correlation` est à la version 2 et les réglages ont `deep.pearson.rank_bins`.
Le résultat `crosstab` a la sorte de caractéristique `value` (une catégorie face à une autre
catégorie), `exceptions.complete` et le membre `provided_rules` ; les réglages ont
`deep.crosstab.max_exception_cells`. Une demande peut contenir des `rules`, qui font partie de
la clé du tableau.

Les résultats `periods` et `datetime_parts` peuvent contenir une `resolution` (les dates
ambiguës lues d’après les preuves de la colonne, `deep.datetime.infer_order`), et le paramètre
de plan `date_order`. Les résultats `numeric_shape` de l’analyse `numeric_shape` (asymétrie,
aplatissement, valeurs extrêmes de Tukey, décimales, histogrammes logarithmique et à effectifs
égaux) et `datetime_parts` de l’analyse `datetime_parts` (année et mois, jour de la semaine et
heure, dates après une borne, dates ambiguës selon chaque lecture, dates invalides par raison).
La `strategy` d’un résultat `bins` peut valoir `log`. Les réglages ont les membres `deep.shape`
et `deep.datetime`.

Les résultats `position_drift` de l’analyse `position_drift` (les enregistrements, les valeurs
et les valeurs manquantes de chaque dixième du fichier, les valeurs suivies par tranche) et
`missing_matrix` de l’analyse `missing_matrix` (les enregistrements où il manque une valeur à
une colonne en même temps qu’à chaque autre colonne). Les réglages ont les membres `deep.drift`
et `deep.missing`.

Les résultats `array_profile` de l’analyse `array_profile` (les longueurs des tableaux d’un
champ JSON), `structure_variants` de `structure_variants` (les ensembles de clés des objets, et
des enregistrements sous le champ `$`), `text_profile` de `text_profile` (les mots, les lignes
et les chiffres des textes longs), `fingerprint_distinct` de `fingerprint_distinct` (les valeurs
distinctes par empreinte de 128 bits, avec la précision `fingerprint_based`) et
`sensitive_forms` de `sensitive_forms` (les masques et les classes d’un champ masqué, avec un
plancher). L’analyse `exact_distinct` s’exécute aussi sur un champ masqué ou caché, avec le
paramètre de plan `exposure`. Les réglages ont les membres `deep.arrays`, `deep.structure`,
`deep.texts` et `deep.sensitive`.

Le résultat `category_stats` de l’analyse `category_stats` : le nombre, les extrêmes, la somme,
la moyenne, la dispersion, les signes et l’histogramme d’un nombre pour chaque valeur d’une
catégorie, avec des quantiles estimés et la part de la variance qu’expliquent les catégories.
Les réglages ont le membre `deep.stats`, et le plan les membres `relations.stats` et
`budgets.automatic_stats`.

Les résultats `residual_values` de l’analyse `residual_values` (les valeurs que les formes et
les détecteurs laissent de côté, et les formes sur toutes les occurrences) et `duplicates` et
`duplicates_limited` de l’analyse `duplicates_report` (les valeurs répétées d’un identifiant ou
d’une combinaison de deux colonnes). Les réglages ont les membres `deep.residuals` et
`deep.duplicates`.

Le résultat `measures` de l’analyse `measure_extraction` : les nombres des montants, des
pourcentages et des quantités avec une unité, pour tout le champ et pour chaque devise ou unité,
et les devises ou les unités comme une énumération. Le `bounds_source` d’un résultat `bins` peut
valoir `grid`. Les réglages ont le membre `deep.measures` (`max_groups`, `max_values`). Un
document de la révision 1 est refait. Le résultat peut contenir `resolved` et une `resolution`
(les nombres ambigus lus d’après les preuves de la colonne), et le paramètre de plan
`number_convention`.

### Version 0.2.0, révision 1

Première révision du format, introduite avec `tabalyst scan --deep` : `base`, `settings`,
`plan`, `run` et `analyses`, avec les résultats `dense_counts`, `bins`, `lengths`, `distinct`,
`distinct_limited` et `frequencies`, et le domaine `original`. Les membres sans valeur sont omis
plutôt qu’écrits `null`. Les résultats `pattern_counts` et `periods` ont été ajoutés avec les
exécuteurs de `pattern_validation` et `temporal_distribution`, et le domaine `original` est
aussi celui de `pattern_validation`, sans nouvelle révision : le format n’était pas encore
publié. Le résultat `pearson`, le membre `partner` d’une analyse et les membres `partner`,
`exploration` et `relations` du plan (voir [Plan](plan.md#paires-de-colonnes)) sont arrivés avec
`pearson_correlation`, aussi sans nouvelle révision. De même pour le résultat `crosstab`, le
domaine `mixed`, et `relations.tables`, la `feature` d’une demande et les candidates de
`category_crosstab` dans le plan (voir [Plan](plan.md#tableaux-dune-catégorie-selon-une-caractéristique)),
avec les membres `deep.crosstab` des réglages.
