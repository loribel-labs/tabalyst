---
title: "Ajouter des histogrammes et des médianes exactes"
description: "Ce que tabalyst scan --deep ajoute à un scan en relisant la source, quand la commande demande une confirmation avant de commencer, quelles analyses elle exécute, où elle écrit son document et comment les résultats conservés sont réutilisés."
---

`tabalyst scan --deep` lit un fichier une seconde fois pour ajouter ce que la première lecture
d’un scan ne contient pas : les histogrammes des champs numériques, avec des médianes et des
quantiles exacts ou estimés, le nombre exact de valeurs distinctes d’un champ qui ressemble à un
identifiant, les nombres exacts d’un champ dont le scan ne liste qu’une partie des valeurs, la
distribution des longueurs d’un champ de texte quand elle manque au scan, les formes déduites
comptées sur toutes les valeurs, les valeurs que les formes et les détecteurs laissent de côté,
les valeurs répétées des identifiants, les copies en trop de lignes entières d’un fichier CSV,
les dates comptées par période, la distribution des nombres (asymétrie, valeurs extrêmes,
décimales), les parties des dates (année et mois, jour de la semaine, heure), les valeurs
manquantes et les valeurs d’une colonne le long du fichier, les colonnes auxquelles il manque
une valeur ensemble, les longueurs des tableaux et les ensembles de clés des objets d’un fichier
JSON, les mots et les lignes des textes longs, les masques des colonnes sensibles, les nombres
des montants, des pourcentages et des quantités avec une unité, la corrélation de paires de
colonnes numériques, des tableaux d’une catégorie selon la forme, la longueur, le préfixe ou la
valeur d’une autre colonne et les nombres d’une colonne par catégorie. La commande les écrit
dans un document à part, `deep.json`, et ne change jamais le scan. La seconde lecture est
expérimentale pendant la bêta. [`tabalyst report`](../reference/cli/report.md#seconde-lecture) la
lance de lui-même pour les analyses utiles et peu coûteuses, et met les résultats dans le
rapport.

```console
tabalyst scan customers.csv --deep
```

Si le scan du fichier que Tabalyst a conservé est à jour (même contenu, mêmes réglages et même
version), seule la seconde lecture s’exécute. Sinon, la première lecture s’exécute et son
résultat est conservé, comme avec `tabalyst scan`. Le fichier est ensuite relu une seule fois,
quel que soit le nombre d’analyses. Les messages vont sur la sortie d’erreur :

```text
Scan: scans\customers.scan.json (scanned)
Second pass [customers.csv]: reading the source again for 2 analyses, estimated under a second.
Second pass: C:\data\scans\customers.deep.json (2 analyses: 2 computed, 0 reused)
```

Sans `-o` ni `-d`, le document est `deep.json`, à côté du `scan.json` conservé dans le stockage
local de Tabalyst. Avec ces options, c’est `<stem>.deep.json`, à côté du scan que vous avez
demandé. Consultez [Scanner des fichiers CSV et JSON](files.md) pour savoir où le scan est
conservé.

## Ce qu’elle ajoute

| Analyse | S’applique à | Ce que reçoit le document |
| --- | --- | --- |
| `numeric_histogram` | Champs numériques | Le nombre de chaque entier quand ils s’étendent sur au plus 65 536 valeurs, avec le mode, la médiane et les quantiles exacts ; sinon, le nombre dans chacun de 100 intervalles, avec une médiane et des quantiles estimés |
| `length_distribution` | Champs de texte dont le scan n’a pas d’histogramme des longueurs | Le nombre exact de chaque longueur |
| `exact_distinct` | Champs dont le scan a cessé de compter les valeurs distinctes | Le nombre exact de valeurs distinctes, le nombre de valeurs sur lequel il porte et combien d’entre elles répètent une valeur précédente |
| `analytical_distinct` | Champs dont le scan a cessé de compter les valeurs distinctes et dont les étapes de normalisation ont changé une valeur | Le nombre exact de valeurs distinctes après `nfc`, `trim` et `collapse_whitespace`, le nombre de valeurs sur lequel il porte et combien d’entre elles répètent une valeur précédente. `tabalyst report` la choisit de lui-même pour un [identifiant](../report/read-report.md) qu’une étape a changé ; sinon, elle est demandée ou exécutée avec `--deep` |
| `exact_frequencies` | Champs d’au plus 1 000 valeurs distinctes dont le scan ne liste que les plus fréquentes | Le nombre exact de chaque valeur |
| `pattern_validation` | Champs de texte avec des formes déduites | Combien de valeurs du fichier entier chaque forme lit, combien ne sont lues par aucune et combien n’ont pas été testées |
| `residual_values` | Champs dont les formes laissent des valeurs de côté, ou qu’un détecteur lit en majorité mais où il trouve des valeurs invalides ou non reconnues | Les valeurs elles-mêmes avec leurs nombres exacts et leurs premiers enregistrements et, pour chaque forme, un exemple et ses valeurs distinctes |
| `duplicates_report` | Colonnes dont presque toutes les valeurs sont différentes, et combinaisons de deux colonnes que vous demandez | Les valeurs trouvées plus d’une fois, avec leurs nombres et leurs premiers enregistrements |
| `duplicate_rows_count` | Fichiers CSV dont le scan ne pouvait que borner les copies de lignes | Le nombre exact de copies en trop de lignes entières, compté avec le moteur de [Dedup](../dedup/index.md) sans écrire de fichier. `tabalyst report` la choisit de lui-même pour un petit tableau avec un identifiant ; sinon, elle est demandée ou exécutée avec `--deep` |
| `missing_id_copies` | Fichiers CSV avec une colonne d’identifiants à laquelle il manque une valeur quelque part | Pour chaque telle colonne, le nombre exact de copies en trop des lignes qui n’y ont pas de valeur, compté avec le moteur de [Dedup](../dedup/index.md) sans écrire de fichier. C’est ce qui permet au rapport de distinguer les répétitions qu’expliquent des lignes copiées de celles qui restent, malgré les ID manquants. `tabalyst report` la choisit de lui-même à côté d’un nombre exact de copies ; sinon, elle est demandée ou exécutée avec `--deep` |
| `temporal_distribution` | Champs de dates, et colonnes de dates avec heure | Les dates comptées par jour, par mois ou par année |
| `datetime_parts` | Champs de dates, colonnes de dates avec heure et d’heures | Les dates comptées par année et mois, par jour de la semaine et par heure, comptées après une borne que vous donnez, avec les dates ambiguës lues dans chaque ordre et les dates invalides comptées par raison |
| `numeric_shape` | Champs numériques | L’asymétrie et l’aplatissement, les valeurs extrêmes de Tukey, les décimales avec lesquelles les nombres sont écrits, et un histogramme logarithmique et un histogramme à effectifs égaux |
| `position_drift` | Champs d’un jeu de données d’au moins 100 enregistrements auxquels il manque une valeur, ou qui ont assez peu de valeurs différentes | Les enregistrements, les valeurs et les valeurs manquantes de chaque dixième du fichier, la tranche où chaque valeur apparaît d’abord, et si la position distingue les valeurs manquantes ou les valeurs entre elles |
| `missing_matrix` | Colonnes d’un jeu de données auxquelles il manque une valeur dans certains enregistrements | Pour chaque colonne, les enregistrements où il lui manque une valeur en même temps qu’à chaque autre colonne |
| `missing_patterns` | Jeux de données où il manque une valeur à deux colonnes ou plus dans certains enregistrements | Les enregistrements selon l’ensemble exact des colonnes où il leur manque une valeur, chacun compté une seule fois |
| `date_order` | Deux colonnes de dates d’un jeu de données dont l’une vient avant l’autre ou le même jour dans presque toutes les lignes échantillonnées | Les enregistrements où la première date vient après la seconde, comptés exactement, avec les premiers d’entre eux |
| `date_delta` | Deux colonnes de dates, ou de dates avec heure, de même sorte dont l’une vient avant l’autre ou en même temps dans presque toutes les lignes échantillonnées | La distribution des durées écoulées (`second - first`) en jours ou en secondes, avec les nombres par signe, les quantiles et l’histogramme. Demandée, ou exécutée avec `--deep` |
| `array_profile` | Champs JSON qui contiennent des tableaux de longueurs différentes | Le nombre de tableaux de chaque longueur, les quantiles des longueurs, les tableaux vides et les éléments |
| `structure_variants` | Objets JSON dont les clés ne sont pas toutes dans chaque objet, et les enregistrements eux-mêmes (`$`) | Les ensembles de clés qu’ont les objets, chacun avec son nombre exact et les clés qui lui manquent |
| `text_profile` | Champs de textes longs (80 caractères ou plus) | Les mots, les lignes et les chiffres des textes, par puissances de deux et par dixième des caractères |
| `character_profile` | Champs qui contiennent du texte | Les caractères les plus fréquents, leurs écritures et leurs catégories, la casse de la fin des valeurs, les mots à initiale majuscule et les emoji, comptés sur toutes les valeurs. Demandée, ou exécutée avec `--deep` ; inutile quand le scan liste toutes les valeurs distinctes |
| `fingerprint_distinct` | Champs dont les valeurs sont trop longues pour l’ensemble exact | Les valeurs distinctes distinguées par une empreinte de 128 bits, et les textes trouvés plus d’une fois, désignés par leur empreinte |
| `sensitive_forms` | Champs sensibles masqués | Les masques des valeurs et, pour les adresses et les numéros de téléphone, leurs classes, sans aucune valeur ni aucun nombre sous un plancher |
| `measure_extraction` | Champs de montants avec une devise, de pourcentages ou de quantités avec une unité | Les nombres des valeurs, avec les mesures d’un champ numérique pour tout le champ et pour chaque devise ou unité, et les unités comptées comme des valeurs |
| `pearson_correlation` | Paires de colonnes numériques d’un même jeu de données | La corrélation de Pearson sur toutes les lignes où les deux colonnes ont un nombre, avec le nombre de ces lignes et des lignes laissées de côté |
| `category_crosstab` | Une colonne de peu de valeurs et une autre colonne de texte ou d’entiers | Le nombre de lignes de chaque catégorie dans chaque forme, longueur, préfixe ou valeur de l’autre colonne, avec la pureté de chaque catégorie, les exceptions, le V de Cramér et des règles candidates |
| `category_stats` | Une colonne de peu de valeurs et une colonne numérique | Pour chaque catégorie : le nombre, les extrêmes, la somme, la moyenne, la dispersion, les signes et un histogramme des nombres, avec des quantiles estimés, et la part de la variance qu’expliquent les catégories |
| `date_stats` | Une colonne de dates et une colonne numérique | Pour chaque année et mois (ou chaque année), jour de la semaine et heure de la date : le nombre, les extrêmes, la somme, la moyenne, la dispersion et les signes des nombres. Demandée, ou exécutée avec `--deep` |
| `grouped_temporal_distribution` | Une colonne de dates, avec ou sans heure, et une colonne de catégories | Les nombres exacts de lignes par jour, par mois ou par année et par catégorie, avec l’association du V de Cramér. Demandée, ou exécutée avec `--deep` |

Un scan contient toujours l’histogramme des longueurs d’un champ de texte, sauf si une limite
l’a arrêté ou s’il a été désactivé : `length_distribution` est donc rare.
`tabalyst scan --plan --deep` montre ce que ferait une exécution.

## Formes sur toutes les valeurs

Le scan déduit une hiérarchie de formes d’un échantillon des valeurs distinctes d’un champ : des
familles (une même structure, comme `AA-9999`), leurs formes de longueur fixe et les nœuds qui
mettent à part une partie des valeurs (`'AK-'9999`). Ses parts comptent des valeurs distinctes,
pas des occurrences. La seconde lecture lit une fois chaque valeur du fichier, telle qu’elle y
est (avant tout nettoyage), trouve sa famille et la compte pour la forme ou le nœud le plus
profond qui la lit. Les nombres se totalisent : les valeurs lues par une famille, celles
qu’aucune famille ne lit (`unknown_structure`) et celles qui n’ont pas été testées (trop
longues, trop d’éléments, ou des nombres et des booléens JSON) forment les valeurs du champ. Le
nombre de formes et de nœuds ne change pas ce que coûte une valeur.

```json
{"kind": "pattern_counts", "accuracy": "exact", "computed_from": "source",
 "values": 3000, "matched": 2990,
 "families": [{"id": "f1", "occurrences": 2990,
   "distinct": {"count": 2410, "accuracy": "exact"},
   "patterns": [{"id": "f1.p1", "render": "AA-9999", "occurrences": 2990,
     "distinct": {"count": 2410, "accuracy": "exact"}, "rest": 2990}],
   "tables": [], "new_variants": {"length": 0, "segment": 0}}],
 "unknown_structure": 10,
 "excluded": {"non_string": 0, "too_long": 0, "too_complex": 0}}
```

Une valeur que le scan n’a jamais vue mais qu’une famille lit est comptée comme une **nouvelle
variante** de cette famille, pas comme une erreur : un préfixe absent de l’échantillon
(`segment`), ou un ensemble de longueurs qu’aucune forme n’a (`length`). Une valeur qu’aucune
famille ne lit est une observation sur sa structure, pas une erreur : la forme dominante n’est
pas une règle de vos données. La seconde lecture ne cherche pas de nouvelles structures parmi
elles. Les valeurs de chaque facette sont comptées dans une table de taille bornée
(`deep.patterns.table_bytes`) : quand elle est pleine, les valeurs les plus fréquentes sont
gardées et le résultat dit qu’il est limité. Les valeurs distinctes de chaque forme et de chaque
nœud sont exactes, sauf si l’ensemble qui les contient dépasserait
`deep.patterns.distinct_bytes` ; le résultat dit alors `at_least`. Quand le scan contient toutes
les valeurs distinctes avec leur nombre exact, les occurrences se déduisent de ces nombres et la
source n’est pas lue (`computed_from` vaut `samples`, le résultat est le même).

## Dates par période

Les dates que le scan a lues sont comptées par jour du calendrier (une étendue d’au plus deux
ans), par mois (au plus 60 ans) ou par année, la période étant fixée avant la lecture. Une
valeur est placée selon la date avec laquelle elle est écrite : le décalage d’une date avec
heure n’est pas converti, donc `2024-03-10T23:30:00-05:00` est le 10, et un changement d’heure
d’été ne déplace rien. Une date qui pourrait se lire jour d’abord ou mois d’abord, et que le
scan n’a pas résolue, est comptée comme `ambiguous` et jamais placée. Les dates et les dates
avec heure ne sont pas réunies : une colonne qui contient les deux n’a pas de distribution.

```json
{"kind": "periods", "accuracy": "exact", "granularity": "month",
 "temporal_kind": "date", "zone": "as_written", "values": 3000, "count": 2990,
 "ambiguous": 8, "unplaced": 2, "first": "2016-09", "last": "2027-08",
 "periods": [{"period": "2016-09", "count": 21}]}
```

Le nombre de dates placées et le nombre de valeurs ambiguës sont ceux du scan ; une différence
fait échouer l’analyse au lieu de donner un résultat.

## Valeurs que les formes et les détecteurs laissent de côté

Le scan compte combien de valeurs distinctes aucune forme ne lit et combien de valeurs un
détecteur trouve invalides ou ne reconnaît pas, et garde quelques exemples. La seconde lecture
garde les valeurs elles-mêmes, avec leurs nombres exacts :

```json
{"kind": "residual_values", "records": true,
 "tables": [{"source": "pattern", "state": "other", "occurrences": 100,
             "distinct": 3, "complete": true,
             "listed": [{"value": "x", "count": 38, "first_record": 23},
                        {"value": "n/a", "count": 33, "first_record": 13},
                        {"value": "??", "count": 29, "first_record": 169}]}]}
```

Vous savez ainsi ce que sont les 100 valeurs d’une colonne de codes qui ne suivent aucune forme
(`n/a`, `??` et `x`) sans ouvrir le fichier, et où se trouve la première de chacune. L’analyse
fait de même pour un détecteur qui lit la plus grande partie d’une colonne : les valeurs
`invalid` d’une colonne de dates (`2024-02-30`, avec la raison `invalid_calendar_date` et les
occurrences de chaque raison) et ses valeurs `not_matched` (`unknown`). Chaque valeur est
comptée dès sa première rencontre, donc son nombre est exact ; au plus 10 000 valeurs distinctes
sont suivies par table (`deep.residuals.max_tracked`), les occurrences des autres sont comptées
sans leurs valeurs et le résultat dit qu’il est borné (`complete` vaut `false`).

Le même résultat donne à chaque forme du scan un exemple, l’enregistrement de sa première valeur
et le nombre exact de valeurs distinctes qu’elle lit sur toutes les occurrences, alors que le
scan comptait les valeurs distinctes d’un échantillon.

Quand le scan contient toutes les valeurs distinctes du champ avec leur nombre exact, la source
n’est pas lue : les valeurs et les nombres s’en déduisent (`computed_from` vaut `samples`), sans
les enregistrements. Réglez `deep.residuals.records` à `true` pour lire quand même la source et
les obtenir. Un champ dont le réglage d’exposition masque ou cache les valeurs est laissé de
côté.

## Valeurs répétées

La seconde lecture liste les valeurs présentes plus d’une fois dans une colonne qui ressemble à
un identifiant (presque toutes les valeurs différentes, ou la moitié sous un nom comme `id` ou
`ref`), avec le nombre exact d’occurrences de chacune et l’enregistrement de la première :

```json
{"kind": "duplicates", "values": 1000000, "distinct": 999890,
 "redundant": 110, "unique": false,
 "repeated": {"distinct": 100, "occurrences": 210,
              "listed": [{"value": "8a1f03c9d2", "count": 4,
                          "first_record": 52113}]}}
```

Une colonne dont le scan a prouvé l’unicité n’est pas lue. Quand le scan contient toutes les
valeurs distinctes, celles qui se répètent se déduisent de ses nombres exacts sans lire la
source (sans enregistrement : réglez `deep.duplicates.records` à `true` pour la lire quand
même). Sinon, chaque valeur est gardée sous forme d’une empreinte de 128 bits avec
l’enregistrement de sa première occurrence : la mémoire croît avec le nombre de valeurs
distinctes, mais pas avec leur longueur. Elle est prise dans le même budget que le nombre exact
de valeurs distinctes, et une recherche que le budget arrête ne prouve qu’une borne inférieure
(`duplicates_limited`), jamais un nombre.

Une combinaison de deux colonnes n’est cherchée que si vous la demandez, par une demande de
l’[API Python](plan.md#api-python) qui nomme les deux colonnes,
`tabalyst.AnalysisRequest("duplicates_report", field="client", partner="year")` ; le
planificateur n’en propose jamais de lui-même. Le résultat donne les combinaisons qui se
répètent (`columns` nomme les deux colonnes), les lignes où l’une d’elles n’a pas de valeur
(`incomplete`) et le premier enregistrement de chacune. La source est toujours lue.

## Montants, pourcentages et quantités

Un scan reconnaît `$12.50`, `12,50 €`, `37%` ou `215 Go` et compte chaque devise ou unité, mais
son bloc `numeric` ne décrit que les nombres écrits sans marqueur. La seconde lecture lit le
nombre de chacune de ces valeurs, de la même façon que le scan, et donne trois niveaux :

1. **Le champ comme champ numérique** : les membres du bloc `numeric` (`count`, `min`, `max`,
   `sum`, `mean`, la variance, `median` et les autres) et un histogramme avec ses quantiles, sur
   toutes les valeurs qui ont un nombre.
2. **La même chose pour chaque devise ou unité** : `Go`, `km/h` et `To` ont chacune leurs
   propres mesures et leur histogramme, les plus fréquentes d’abord (20 au plus, les autres
   ensemble dans `other`).
3. **Les devises ou les unités comme valeurs** : combien il y en a, combien de valeurs utilisent
   chacune et leur part, la plus fréquente, les rares, et si le marqueur est écrit avant ou
   après le nombre, avec une espace ou non.

```json
{"kind": "measures", "accuracy": "exact", "storage": "table",
 "computed_from": "source", "detector": "quantity",
 "values": 2000, "parsed": 1801, "ambiguous": 0, "invalid": 0,
 "unparsed": 199, "scan_not_tested": 0, "homogeneous": false,
 "overall": {"count": 1801, "distinct": 676, "numeric": {"...": "..."},
             "histogram": {"kind": "bins", "...": "..."}},
 "groups": [{"marker": "Go", "count": 775, "numeric": {"...": "..."},
             "histogram": {"kind": "dense_counts", "...": "..."}}],
 "markers": {"kind": "unit", "count": 1801, "distinct": 4,
             "listed": [{"value": "Go", "count": 775, "parsed": 775,
                         "share": 0.4303}],
             "modes": ["Go"], "dominant_share": 0.4303}}
```

Rien n’est converti : `$` et `€` restent deux devises, `Go` et `To` deux unités. Quand le champ
les mélange, `homogeneous` vaut `false` et ses mesures globales additionnent des quantités
différentes : lisez d’abord les groupes. Une valeur comme `$4,825`, que les réglages peuvent
lire comme des milliers ou comme une virgule décimale, est `ambiguous` : elle est comptée avec
sa devise et ne reçoit jamais de nombre, sauf si la colonne prouve une convention (voir [Valeurs
avec une unité lues d’après les preuves](#valeurs-avec-une-unité-lues-daprès-les-preuves)). Les valeurs
qui ont la forme d’un montant sans en être un (`$12.5.0`) sont `invalid`, et les autres
`unparsed`. Les quatre nombres totalisent les valeurs du champ et sont ceux du détecteur du
scan ; une différence fait échouer l’analyse. Pour les pourcentages, `percent_range` compte les
valeurs sous 0, de 0 à 100 et au-dessus de 100.

Les nombres sont comptés exactement, valeur par valeur, donc la médiane, les quantiles et les
modes sont exacts. Quand un champ a plus de 100 000 paires différentes d’une unité et d’un
nombre (`deep.measures.max_values`), chaque groupe continue dans des intervalles dont la largeur
est une puissance de deux : les nombres, les sommes, les moyennes et les extrêmes restent
exacts, et la médiane et les quantiles deviennent des estimations avec leurs bornes (`storage`
vaut `grid`). Quand le scan contient toutes les valeurs distinctes avec leur nombre exact, la
source n’est pas lue (`computed_from` vaut `samples`), et la commande dit combien d’analyses
elle a calculées à partir du scan. Le coût croît avec le nombre de valeurs différentes :
`tabalyst report` laisse de lui-même de côté une colonne de plus de 16 384 valeurs différentes,
et le dit dans son plan ; `--deep` la calcule.

### Valeurs avec une unité lues d’après les preuves

`1,250 Kg`, `1.250 Kg` et `1 250 Kg` sont un nombre et une unité, mais le nombre peut être 1250
ou 1,25. Comme les nombres d’une colonne sans unité, ils sont lus d’après les preuves de la
colonne, celles du détecteur qui les lit (`currency`, `percentage` ou `quantity`) :

- Si au moins `detectors.<id>.min_evidence` (3) valeurs sans ambiguïté de la colonne sont
  écrites dans une convention (`12,5 Kg` est une virgule décimale, `1,234.5 Kg` un point
  décimal) et aucune dans l’autre, les valeurs ambiguës sont lues dans cette convention et
  comptées avec les autres. Avec une virgule décimale prouvée, `1.250 Kg` vaut 1250, un groupe
  de milliers, et non 1,25.
- Si la colonne utilise les deux conventions, ou si trop peu de valeurs en prouvent une, les
  valeurs ambiguës restent `ambiguous` et ne reçoivent pas de nombre.
- Une convention donnée par `detectors.<id>.ambiguous_convention` l’emporte toujours, et
  `detectors.<id>.infer_convention: false` désactive la règle. Un simple `1 250 Kg` se lit de la
  même façon dans les deux conventions et ne prouve rien.

Quand la règle s’applique, le plan le dit (`number_convention` dans les paramètres de l’analyse,
avec la raison `ambiguous_numbers_read_by_evidence`), `resolved` compte les valeurs lues ainsi,
`ambiguous` vaut 0 et `resolution` dit ce qui a été fait et pourquoi :

```json
"parsed": 1000, "ambiguous": 0, "resolved": 382,
"resolution": {"convention": "comma", "source": "evidence",
               "evidence": {"comma": 469, "dot": 0}}
```

`parsed` comprend les valeurs `resolved`. Le scan lui-même ne change pas : sa `coverage` compte
toujours ces valeurs comme `ambiguous`, ce qui explique que la seconde lecture compare ses
nombres à ceux du scan après les avoir ajoutées. Le résultat n’est gardé que pour une convention
donnée : une autre le fait refaire.

## Corrélation entre deux colonnes

La seconde lecture calcule, sur toutes les lignes, la corrélation de Pearson d’une paire de
colonnes numériques. Elle n’essaie pas toutes les paires du fichier. Elle note d’abord toutes
les paires des colonnes éligibles sur les lignes que le scan a échantillonnées, sans lire la
source, garde les meilleures et lit le fichier une fois pour elles.

```json
{"kind": "pearson", "accuracy": "exact_counts", "precision": "float64",
 "rule": "pairwise_complete", "source": "source", "min_pairs": 10,
 "rows": 3000, "pairs": 2571,
 "excluded": {"first_missing": 0, "second_missing": 429,
              "both_missing": 0},
 "defined": true, "coefficient": 0.995454, "mean_first": 0.0082,
 "mean_second": 0.5288, "std_first": 1.0016, "std_second": 3.0249,
 "covariance": 3.0158, "slope": 3.0062, "intercept": 0.5041,
 "r_squared": 0.99093,
 "rank": {"kind": "spearman_binned", "accuracy": "estimated", "bins": 64,
          "bins_first": 64, "bins_second": 64, "edges_first": "rows",
          "edges_second": "rows", "defined": true, "coefficient": 0.99337,
          "lower": 0.96413, "upper": 0.99999}}
```

Seules les lignes où **les deux** colonnes ont un nombre comptent (`pairwise_complete`). Les
moyennes et les dispersions sont celles de ces lignes communes, pas celles de chaque colonne
dans le scan, qui peuvent différer quand les cellules vides ne sont pas les mêmes. `rows` est la
somme de `pairs` et des trois exclusions : rien n’est laissé sans explication. Une valeur manque
quand la cellule est vide, n’est pas un nombre ou ne tient pas dans un nombre à virgule
flottante de 64 bits.

Un coefficient n’est jamais remplacé par `0` quand il ne peut pas être calculé. Il n’y a alors
pas de `coefficient`, et `reason` dit pourquoi : `insufficient_pairs` (moins de lignes communes
que `min_pairs`), ou `zero_variance_first` ou `zero_variance_second` (une colonne qui ne varie
pas sur les lignes communes). Les nombres sont exacts ; le coefficient est calculé en virgule
flottante de 64 bits à partir de moments croisés stables, ce qui garde ses chiffres même pour
des nombres au grand décalage commun. Il mesure une association linéaire entre deux colonnes. Il
ne montre pas que l’une cause l’autre, et il peut être petit pour une relation qui n’est pas une
droite.

**La droite.** `slope` et `intercept` sont la droite des moindres carrés de la seconde colonne
selon la première sur les lignes communes,
`slope = covariance / variance de la première colonne`, et `r_squared` est la part de la
variance de la seconde colonne qu’explique la droite. Ils viennent des mêmes moments croisés que
le coefficient sans coût supplémentaire, existent quand le coefficient existe et s’arrêtent aux
lignes communes : la droite ne dit rien des lignes en dehors de l’étendue de la première
colonne.

**La corrélation de rang.** Une relation qui monte toujours (ou descend toujours) sans être une
droite a un petit coefficient de Pearson et un grand coefficient de Spearman, qui est le
coefficient de Pearson des rangs. Le fichier ne peut pas être trié en mémoire, donc la seconde
lecture compte les lignes communes dans une grille de `bins` par `bins` intervalles
(`deep.pearson.rank_bins`, 64 ; `0` la désactive), dont les bords pour chaque colonne sont des
quantiles de ce que le scan en a gardé (`edges_first` et `edges_second` disent s’il s’agit de
l’échantillon de lignes, des valeurs distinctes ou, quand le scan en a trop peu gardé, de
largeurs égales). Le `coefficient` est le coefficient de Pearson des rangs moyens des
intervalles, et c’est une **estimation** (`accuracy` vaut `estimated`). `lower` et `upper` sont
des bornes certaines : le coefficient de Spearman exact, quels que soient l’ordre des valeurs
dans leurs intervalles et le nombre d’égalités, est entre elles. Des intervalles qui contiennent
peu de lignes resserrent les bornes ; une colonne qui tient dans un seul intervalle n’a pas de
rang, et `reason` vaut `single_bin_first` ou `single_bin_second` (jamais `0`).

**Comment les paires sont choisies.** Une colonne participe quand elle est numérique, varie,
n’est pas un identifiant, n’est pas cachée par l’exposition, ne se répète pas dans un
enregistrement (les éléments d’un tableau) et a assez de nombres dans l’échantillon. Un
identifiant est une colonne de valeurs presque toutes distinctes dont le nom ressemble à celui
d’un identifiant, ou une colonne d’entiers presque entièrement distincte. Le plan compte les
colonnes qu’il a laissées de côté, par raison. Les paires sont notées sur les lignes intérieures
de l’échantillon (un échantillon complet, qui contient toutes les lignes d’un petit fichier, est
utilisé en entier). Une paire est classée par la borne basse de son intervalle à 95 %, pour
qu’un coefficient élevé sur quelques lignes ne passe pas devant un coefficient stable sur
beaucoup. L’intervalle est une estimation qui suppose que les lignes sont tirées au hasard d’une
relation en forme de cloche. Une paire que cet échantillon ne montre pas peut quand même exister
dans le fichier : « non détectée dans l’échantillon » ne veut pas dire « absente ».

**Ce qui est automatique.** `tabalyst report` choisit de lui-même les paires dont la borne basse
est d’au moins 0,45, huit au plus. `--deep` prend toutes les paires que liste le plan, vingt au
plus, après avoir demandé une confirmation si l’estimation le justifie. L’API peut demander
n’importe quelle paire, même une paire que l’échantillon n’a pas montrée.

**Petits fichiers.** Quand le scan a échantillonné toutes les lignes d’un fichier CSV (jusqu’à
1 000 lignes), l’échantillon est le fichier : la paire est calculée à partir de lui et la source
n’est pas relue (`source` vaut `samples`).

Quand la corrélation de rang est active, l’échantillon donne aussi à chaque paire un coefficient
de Spearman (`rank_coefficient`, `rank_lower`, `rank_upper`, `rank_score` dans l’`exploration`
du plan), et une paire est classée par la plus grande de ses deux notes : une relation monotone
qui n’est pas une droite peut ainsi être choisie automatiquement.

## Une catégorie selon une caractéristique d’une autre colonne

Une colonne de peu de valeurs, comme une région, peut déterminer la forme d’une autre colonne,
comme un identifiant de client. La seconde lecture compte, sur toutes les lignes, combien de
lignes de chaque catégorie tombent dans chaque classe d’une **caractéristique** de cette autre
colonne : la forme qui lit sa valeur, sa longueur, ses premiers caractères ou la valeur
elle-même (une autre catégorie). Elle n’essaie pas toutes les combinaisons du fichier. Elle les
note d’abord sur les lignes que le scan a échantillonnées, sans lire la source, garde les
meilleures et lit le fichier une fois pour elles.

```json
{"kind": "crosstab", "accuracy": "exact_counts", "precision": "float64",
 "source": "source", "feature": {"kind": "pattern", "version": 1},
 "categories": {"field": "column_1", "display": "region", "domain": "analytical",
  "classes": [{"id": "c1", "label": "BC"}, {"id": "c2", "label": "ON"},
              {"id": "c3", "label": "QC"}, {"id": "other", "label": "other", "kind": "other"}]},
 "classes": {"field": "column_2", "display": "client_id", "domain": "original",
  "classes": [{"id": "p1", "label": "XX9999"}, {"id": "p2", "label": "999999"},
              {"id": "p3", "label": "9999-XX"}, {"id": "other", "label": "other", "kind": "other"}]},
 "rows": 300, "counted": 299,
 "excluded": {"category_missing": 0, "feature_missing": 1,
              "both_missing": 0, "unclassified": 0},
 "counts": [[0, 1, 99, 0], [2, 95, 2, 0], [96, 3, 1, 0], [0, 0, 0, 0]],
 "row_totals": [100, 99, 100, 0], "column_totals": [98, 99, 102, 0],
 "by_category": [{"rows": 100, "classified": 100, "feature_missing": 0,
   "unclassified": 0, "coverage": 1.0, "dominant": 2, "dominant_count": 99,
   "purity": 0.99, "exceptions": 1}],
 "purity": {"forward": {"dominant": 290, "total": 299, "value": 0.96990},
            "reverse": {"dominant": 290, "total": 299, "value": 0.96990},
            "baseline": 0.34114},
 "association": {"defined": true, "n": 299, "effective_categories": 3,
   "effective_classes": 3, "chi_square": 545.385, "degrees": 4,
   "cramers_v": 0.95500, "corrected": 0.95468, "low_share": 0.0, "stable": true},
 "exceptions": {"count": 9, "cells": 5, "listed": [{"category": 2, "column": 1,
   "count": 3, "examples": [{"record": 25, "value": "384512"}]}]},
 "rules": [{"status": "candidate", "provenance": "learned", "category": 2,
   "column": 0, "support": 100, "confidence": 0.96, "exceptions": 4}]}
```

(L’exemple est abrégé : un vrai résultat liste chaque catégorie dans `by_category`, chaque
cellule dans `counts` et jusqu’à trois lignes par exception.)

**Ce qui est compté.** Les classes sont fixées avant la lecture du fichier, d’après ce que
contient le scan, donc aucune ligne ne peut en créer une nouvelle : les catégories sont les
valeurs les plus fréquentes de la colonne (30 au plus), les classes d’un `pattern` sont les
formes que le scan a déduites, celles d’un `length` les longueurs qu’il a comptées, celles d’un
`prefix` les deux premiers caractères les plus fréquents des valeurs qu’il liste, celles d’un
`value` les valeurs les plus fréquentes de la colonne (au plus `deep.crosstab.max_classes` moins
une). Tout ce qui n’en fait pas partie est `other`, qui reste dans le tableau avec des zéros
quand aucune ligne n’y tombe. Les lignes sans catégorie, sans valeur ou avec une valeur que la
caractéristique ne peut pas classer (un nombre JSON n’a pas de forme) sont laissées hors du
tableau et comptées par cause dans `excluded` : `rows` est donc la somme de `counted` et des
exclusions.

**Ce que dit le tableau.** Chaque cellule est un nombre exact de lignes. La page du rapport
montre la part de chaque catégorie dans chaque classe avant tout score.

- La `coverage` d’une catégorie est la part de ses lignes qui ont une valeur à classer ; une
  catégorie dont la plupart des valeurs manquent dit peu de chose.
- `dominant` est la classe qui réunit le plus de lignes d’une catégorie (en cas d’égalité, la
  première classe listée) et sa `purity` la part des lignes classées de la catégorie qui s’y
  trouvent. Les autres lignes sont ses `exceptions`, avec des nombres exacts et les trois
  premières lignes de chaque cellule, dans l’ordre du fichier, avec le numéro d’enregistrement.
  Les cellules listées sont les 20 plus grandes (`deep.crosstab.max_exception_cells`) ;
  `exceptions.complete` dit si elles y sont toutes, et `cells` combien il y en a.
- `purity.forward` est le même chiffre pour tout le tableau, de la catégorie vers la classe ;
  `reverse` va de la classe vers la catégorie et c’est un autre nombre. `baseline` est la part
  de la classe la plus fréquente : une pureté qui en est proche ne dit rien.
- `association` est le V de Cramér, la force de l’association de 0 à 1, sur les catégories et
  les classes qui ont des lignes (un `other` vide n’y participe pas), et `corrected` le même
  score corrigé du nombre de lignes et de classes, celui dont Tabalyst se sert pour classer.
  Avec une seule catégorie, une seule classe ou trop peu de lignes, il n’y a pas de score et
  `reason` dit pourquoi (`single_category`, `single_class`, `too_few_rows`) : ce n’est jamais
  `0`. Un score est `stable` sauf si les effectifs attendus sont faibles (plus d’un cinquième
  des cellules sous 5, ou une sous 1) sur les catégories et les classes qui ont au moins 5
  lignes ; celles qui en ont moins (`sparse`) sont comptées mais ne rendent pas un score
  instable. Un score instable ne doit pas être appelé fort. Quand le planificateur liste des
  tableaux, un tableau au score instable se classe après tous les tableaux stables du même
  groupe (score d’au moins 0,45, ou inférieur) ; un tableau instable aussi fort se classe avant
  les tableaux stables faibles, et les autres caractéristiques d’une paire de colonnes se
  classent après la première caractéristique de toutes les autres paires. Un tableau instable
  reste toujours listé.
- `rules` sont les **règles candidates** que suggère le tableau : une catégorie dont la classe
  dominante est une vraie forme, une vraie longueur ou un vrai préfixe (pas `other`), avec au
  moins 30 lignes comptées dont 90 % s’y trouvent. Une règle est apprise des données, sans que
  personne l’ait validée, et les exceptions sont ses contre-exemples. Une règle que vous
  approuvez est une autre chose.
- `provided_rules` n’existe que si vous avez donné des règles à vérifier (voir ci-dessous).

Une association n’est pas une cause, et la forme d’un identifiant qui suit sa région est un fait
du fichier, pas une contrainte du système source.

**Deux catégories.** La caractéristique `value` croise une catégorie avec les valeurs d’une
autre colonne qui est aussi une catégorie, par exemple une région et un forfait. Le
planificateur lit dans un seul sens deux colonnes qui pourraient toutes deux être la catégorie,
avec en lignes la colonne qui a le moins de valeurs distinctes (la première du fichier en cas
d’égalité) ; pendant l’exploration automatique, toutes les caractéristiques sont sautées dans le
sens inverse, pour que la paire ne se rabatte jamais sur `length` ou `prefix`. Une demande peut
porter sur l’autre sens.

**Une règle que vous donnez.** L’API peut demander au tableau de vérifier des règles que vous
avez écrites, chacune étant l’étiquette d’une catégorie et l’étiquette de la classe que ses
lignes devraient prendre, `tabalyst.AnalysisRequest("category_crosstab", field="region",
partner="plan", feature="value", rules=[("east", "basic")])`. Chaque règle est vérifiée telle
quelle, sans seuil, dans `provided_rules` : `provenance` vaut `provided`, `status` (`holds`,
`violated`, `no_rows` quand la catégorie n’a aucune ligne classée, `unknown_category` ou
`unknown_class` quand une étiquette n’est pas sur un axe du tableau), `support` (les lignes
classées de la catégorie), `confidence`, `exceptions` et les `counter_examples` : les cellules
qui enfreignent la règle, avec leurs nombres exacts et leurs premières lignes. Une règle que
vous donnez n’est jamais proposée automatiquement et fait partie de la clé du résultat.

**Plusieurs caractéristiques des deux mêmes colonnes.** La forme, la longueur et le préfixe d’un
identifiant disent souvent la même chose et, en cas d’égalité, `value` passe devant eux.
`tabalyst report` ne choisit de lui-même que la caractéristique de tête pour deux colonnes, et
le rapport place les caractéristiques éclipsées (`redundant_feature`) dans le résumé secondaire
plié, alors qu’une demande ou `--deep` garde tous les tableaux calculés dans `analyses` et
`report.datasets[].relations`.

**Comment les tableaux sont choisis.** Une **catégorie** a dans le scan les fréquences exactes
de ses valeurs, de 2 à 100 valeurs distinctes, n’est pas cachée par l’exposition, ne se répète
pas dans un enregistrement, ne ressemble pas à un identifiant et a des valeurs répétées (au plus
la moitié sont distinctes). La **colonne** d’une caractéristique est une colonne de texte,
mélangée ou d’entiers pour laquelle le scan donne des classes : des formes déduites, plus d’une
longueur, plus d’un préfixe parmi les valeurs qu’il liste. Le plan compte les colonnes qu’il a
laissées de côté, par raison. Un tableau est classé par son V de Cramér corrigé sur les lignes
intérieures de l’échantillon (un échantillon complet, qui contient toutes les lignes d’un petit
fichier, est utilisé en entier). Une relation que cet échantillon ne montre pas peut quand même
exister dans le fichier : « non trouvée dans l’échantillon » ne veut pas dire « absente ».

**Ce qui est automatique.** `tabalyst report` choisit de lui-même les tableaux dont le V corrigé
est d’au moins 0,45, huit au plus, une caractéristique pour deux colonnes. `--deep` prend tous
les tableaux que liste le plan, vingt au plus, après avoir demandé une confirmation si
l’estimation le justifie. L’API peut demander n’importe quel tableau, même un tableau que
l’échantillon n’a pas montré.

**Petits fichiers.** Quand le scan a échantillonné toutes les lignes d’un fichier CSV (jusqu’à
1 000 lignes), l’échantillon est le fichier : le tableau est calculé à partir de lui et la
source n’est pas relue (`source` vaut `samples`).

## Les nombres d’une colonne par catégorie

Une catégorie, comme un type de contrat, explique souvent un nombre, comme une prime. La seconde
lecture décrit le nombre pour chaque valeur de la catégorie, sur toutes les lignes : combien il
y a de nombres, le plus petit et le plus grand, leur somme, leur moyenne et leur dispersion,
combien sont positifs, négatifs ou nuls, et un histogramme. Comme pour les corrélations, elle
n’essaie pas toutes les paires du fichier : elle les note d’abord sur les lignes que le scan a
échantillonnées, sans lire la source, garde les meilleures et lit le fichier une fois pour
elles.

```json
{"kind": "category_stats", "accuracy": "exact_counts", "precision": "float64",
 "source": "source", "rows": 3000, "counted": 2998,
 "excluded": {"category_missing": 2, "value_missing": 0, "both_missing": 0},
 "bins": {"strategy": "linear", "requested_strategy": "linear",
          "bounds_source": "range", "edges": [-3097.96, -2937.04, "..."]},
 "overall": {"count": 2998, "min": -3097.96, "max": 4948.16,
             "sum": 3669685.72, "mean": 1224.04, "std": 825.89,
             "positive": 2973, "negative": 25, "zero": 0,
             "counts": ["..."], "median": {"...": "..."}, "quantiles": ["..."]},
 "groups": [{"rows": 1228, "value_missing": 0, "count": 1228,
             "min": -1636.84, "max": 2736.77, "sum": 1358808.14,
             "mean": 1106.52, "std": 571.44,
             "positive": 1217, "negative": 11, "zero": 0,
             "counts": ["..."],
             "median": {"level": 0.5, "value": 1038.98,
                        "accuracy": "estimated", "lower": 925.1,
                        "upper": 1086.02},
             "quantiles": ["..."]}, "..."],
 "association": {"defined": true, "n": 2998, "groups": 6,
                 "eta_squared": 0.3465, "epsilon_squared": 0.3454,
                 "score": 0.5877}}
```

`groups` suivent les classes de `categories` (les valeurs les plus fréquentes de la catégorie,
puis `other` pour le reste ; une catégorie numérique d’au plus `deep.stats.max_distinct` valeurs
garde toutes ses valeurs, et son `other` reste vide), et `rows` est la somme de `counted` et des
trois exclusions : une ligne avec un nombre et sans catégorie (`category_missing`), une ligne
avec une catégorie et sans nombre (`value_missing` : la cellule est vide, n’est pas un nombre ou
ne tient pas dans un nombre à virgule flottante de 64 bits) et une ligne sans l’un ni l’autre.
Une catégorie sans nombre est listée avec ses `rows` et un `count` de `0`, et rien d’autre.

**Exact ou estimé.** Les nombres d’occurrences (`count`, `positive`, `negative`, `zero`, les
`counts` des intervalles) sont exacts, de même que le plus petit et le plus grand nombre. La
somme, la moyenne et la dispersion (`std`, l’écart type de la population) sont calculées en
virgule flottante de 64 bits, la somme à partir de sommes partielles correctement arrondies et
la dispersion à partir de moments stables. Toutes les catégories sont comptées dans les **mêmes
intervalles** (`bins.edges`, placés comme ceux des autres histogrammes, voir
`deep.bin_strategy`), donc les histogrammes de deux catégories peuvent être placés côte à côte.
Un intervalle ne dit pas où sont ses nombres, donc les quantiles (5, 25, 50, 75 et 95 %) sont
des **estimations** : chacun vient avec la plus basse et la plus haute valeur qu’il peut avoir,
resserrées par les extrêmes de la catégorie, et la vraie valeur est toujours entre les deux.

**Ce qu’expliquent les catégories.** `eta_squared` est la part de la variance du nombre
qu’expliquent les catégories (le rapport de corrélation, de 0 à 1). `epsilon_squared` est la
même part corrigée du biais qui croît avec le nombre de catégories, pour qu’une colonne aux
nombreuses valeurs ne paraisse pas meilleure qu’elle ne l’est, et `score` est sa racine carrée.
La classe `other` n’y participe pas. Il n’y a pas de `score` quand les catégories ne peuvent pas
être comparées, et `reason` dit pourquoi au lieu de donner `0` : `too_few_rows`,
`single_category` (une seule catégorie a un nombre) ou `no_variance` (le nombre ne varie
jamais). Le score montre une association, pas une cause : une région peut expliquer un prix sans
le causer.

**Comment les paires sont choisies.** La catégorie suit les règles des tableaux ci-dessus (de 2
à 100 valeurs distinctes, répétées, pas un identifiant, pas cachée par l’exposition) et le
nombre celles des corrélations (numérique, varie, pas un identifiant). Le plan compte les
colonnes qu’il a laissées de côté, par raison, dans `relations.stats`. Une paire est notée par
le rapport corrigé sur les lignes intérieures de l’échantillon (un échantillon complet est
utilisé en entier), et « non trouvée dans l’échantillon » ne veut pas dire « absente ». Quand
les deux colonnes pourraient être la catégorie, comme deux petits codes entiers, celle qui a le
moins de valeurs distinctes est la catégorie, pour qu’une même relation ne prenne pas deux
places. Une demande peut porter sur l’autre sens.

**Ce qui est automatique.** `tabalyst report` choisit de lui-même les paires dont le `score` est
d’au moins 0,45, deux au plus (`deep.stats.automatic_stats`). `--deep` prend toutes les paires
que liste le plan, vingt au plus, après avoir demandé une confirmation si l’estimation le
justifie. L’API peut demander n’importe quelle paire, même une paire que l’échantillon n’a pas
montrée :
`tabalyst.AnalysisRequest("category_stats", field="contract_type", partner="premium")` ; la
catégorie vient en premier.

**Petits fichiers.** Quand le scan a échantillonné toutes les lignes d’un fichier CSV (jusqu’à
1 000 lignes), l’échantillon est le fichier : la paire est calculée à partir de lui et la source
n’est pas relue (`source` vaut `samples`).

## Les nombres d’une colonne par partie d’une date

Une date explique souvent un nombre : les primes par mois de souscription, les réclamations par
jour de la semaine. La seconde lecture décrit le nombre pour chaque année et mois, chaque jour
de la semaine et, pour une colonne de dates avec heure ou d’heures, chaque heure de la date, sur
toutes les lignes : combien il y a de nombres, le plus petit et le plus grand, leur somme, leur
moyenne et leur dispersion, et combien sont positifs, négatifs ou nuls.

```json
{"kind": "date_stats", "accuracy": "exact_counts", "precision": "float64",
 "zone": "as_written", "source": "source", "temporal_kind": "date",
 "granularity": "month", "date": "column_23", "date_display": "date_debut",
 "rows": 3000, "counted": 2694,
 "excluded": {"date_missing": 0, "value_missing": 0, "both_missing": 0,
              "ambiguous": 299, "unplaced": 7},
 "overall": {"count": 2694, "rows": 2694, "value_missing": 0,
             "min": -3097.96, "max": 4948.16, "sum": 3282972.2,
             "mean": 1218.62, "std": 822.46,
             "positive": 2671, "negative": 23, "zero": 0},
 "periods": [{"period": "2016-09", "count": 15, "rows": 15,
              "value_missing": 0, "min": 315.29, "max": 2542.51,
              "sum": 15962.29, "mean": 1064.15, "std": 620.21,
              "positive": 15, "negative": 0, "zero": 0}, "..."],
 "weekdays": [{"value": 0, "count": 384, "sum": 442866.81, "...": "..."},
              "..."],
 "hours": [],
 "by_period": {"defined": true, "n": 2694, "groups": 127,
               "eta_squared": 0.0532, "epsilon_squared": 0.0067,
               "score": 0.082},
 "by_weekday": {"defined": true, "n": 2694, "groups": 7,
                "eta_squared": 0.0029, "epsilon_squared": 0.0007,
                "score": 0.0269}}
```

`periods` liste dans l’ordre les mois qui ont une ligne (`YYYY-MM`). Quand les dates s’étendent
sur plus de 600 mois (`deep.date_stats.max_months`), comme des dates de naissance sur un siècle,
elles sont regroupées par année (`YYYY`) et `granularity` vaut `year`. Les nombres par année
sont les sommes des mois, donc un résultat par mois n’est pas répété par année. `weekdays` a les
7 jours, lundi étant `0`, et `hours` les heures présentes, seulement pour les dates avec heure
et les heures (une colonne d’heures n’a que des heures). Chaque groupe donne ses `rows` (avec ou
sans nombre), `count` (avec un nombre) et `value_missing`.

**Quelles lignes comptent.** Une date est placée selon la date du calendrier telle qu’elle est
écrite : le décalage d’une date avec fuseau n’est pas converti. `rows` est la somme de `counted`
et des lignes laissées de côté : sans date (`date_missing`), avec une date et sans nombre
(`value_missing`), sans l’une ni l’autre (`both_missing`), avec une date dont l’ordre du jour et
du mois est inconnu (`ambiguous`, jamais placée, comme le fait le scan) et avec une valeur qui
n’est pas une date de la sorte de la colonne (`unplaced`). Quand la colonne prouve un ordre pour
ses dates ambiguës, elles sont lues ainsi et placées, et `resolution` dit quel ordre.

**Exact ou estimé.** Les nombres d’occurrences, le plus petit et le plus grand nombre sont
exacts. La somme, la moyenne et la dispersion (`std`, l’écart type de la population) sont
calculées en virgule flottante de 64 bits, comme pour les nombres par catégorie. Il n’y a ni
histogramme ni quantile par période.

**Ce qu’explique la date.** `by_period` et `by_weekday` sont la part de la variance du nombre
qu’expliquent les périodes ou les jours, avec les mêmes `eta_squared`, `epsilon_squared` et
`score` que les nombres par catégorie. Ils notent une paire ; ils ne la choisissent pas.

**Ce qui est automatique.** Rien : `tabalyst report` ne choisit jamais une paire de lui-même
(`deep.date_stats.automatic_pairs` vaut 0). `--deep`, `--details` et `tabalyst insights`
prennent toutes les paires que liste le plan : chaque colonne de dates avec chaque colonne
numérique du jeu de données, dans l’ordre des colonnes, 40 au plus
(`deep.date_stats.max_candidates`) ; le plan compte les autres dans `relations.date_stats`. La
date suit les règles des parties des dates (une seule sorte de date, pas cachée par
l’exposition) et le nombre celles des corrélations (numérique, varie, pas un identifiant). L’API
peut demander une paire :
`tabalyst.AnalysisRequest("date_stats", field="start_date", partner="premium")` ; la date vient
en premier.

**Petits fichiers.** Quand le scan a échantillonné toutes les lignes d’un fichier CSV (jusqu’à
1 000 lignes), la paire est calculée à partir de l’échantillon et la source n’est pas relue
(`source` vaut `samples`).

## La distribution des nombres

Un histogramme dit où sont les nombres ; il ne dit pas si la colonne est asymétrique, si elle a
des valeurs extrêmes ni avec combien de décimales ses nombres sont écrits. La seconde lecture
compte chaque nombre différent de la colonne (jusqu’à `deep.shape.max_values`, 100 000 par
défaut) et décrit la distribution de toute la colonne, exactement là où c’est possible.

```json
{"kind": "numeric_shape", "accuracy": "exact", "storage": "table",
 "count": 3000, "distinct": 2338,
 "moments": {"precision": "float64", "skewness": 5.1256,
             "excess_kurtosis": 51.2233},
 "tukey": {"accuracy": "exact",
           "q1": {"level": 0.25, "value": 9.86, "accuracy": "exact"},
           "q3": {"level": 0.75, "value": 37.9025, "accuracy": "exact"},
           "iqr": 28.0425,
           "fences": [{"factor": 1.5, "low": -32.20375, "high": 79.96625,
                       "below": {"certain": 0, "possible": 0},
                       "above": {"certain": 235, "possible": 235}},
                      {"factor": 3.0, "low": -74.2675, "high": 122.03,
                       "below": {"certain": 0, "possible": 0},
                       "above": {"certain": 90, "possible": 90}}]},
 "scale": {"places": [{"places": 1, "count": 561}, {"places": 2, "count": 1731},
                      {"places": 3, "count": 708}],
           "max_places": 3, "trailing_zero": 279, "mixed": true},
 "log": {"kind": "bins", "strategy": "log", "...": "..."},
 "equal_count": {"kind": "bins", "strategy": "sample_quantile", "...": "..."}}
```

- **Asymétrie et aplatissement.** `skewness` est positif quand la longue queue est à droite,
  `excess_kurtosis` vaut 0 pour une distribution normale et croît avec le poids des queues. Ils
  viennent de sommes centrées en virgule flottante de 64 bits (`precision`) : ils sont justes à
  quelques unités près du douzième chiffre, sans être des fractions exactes. Ils sont absents,
  avec une `reason`, quand ils n’ont pas de sens : `no_variance`, `too_few_values` (moins de 3
  nombres) ou `not_representable`.
- **Valeurs extrêmes de Tukey.** Les bornes sont `q1 - k * iqr` et `q3 + k * iqr` pour `k` = 1,5
  (modérées) et 3 (lointaines) ; `below` et `above` comptent les nombres strictement au-delà.
  Quand `storage` vaut `table`, les quartiles sont exacts et les nombres aussi (`certain` est
  égal à `possible`). Au-delà de `deep.shape.max_values` nombres différents, la colonne continue
  dans des intervalles : les nombres d’occurrences, les extrêmes et les décimales restent
  exacts, les quartiles deviennent des estimations avec des bornes certaines (`accuracy` vaut
  `bounds`), et chaque nombre de valeurs extrêmes est encadré : `certain` compte celles qui sont
  au-delà de la borne quels que soient les vrais quartiles, `possible` celles qui peuvent
  l’être.
- **Décimales.** `places` compte les nombres écrits avec 0, 1, 2... chiffres après le séparateur
  décimal, tels qu’ils sont écrits (`12.50` en a 2) ; `trailing_zero` compte ceux dont la
  dernière décimale est un 0, et `mixed` dit que les nombres décimaux n’ont pas tous le même
  nombre de décimales, ce qui signale souvent deux sources de données.
- **Deux autres vues de la dispersion.** `log` place les intervalles à rapports égaux entre le
  plus petit et le plus grand nombre, ce qui montre une colonne asymétrique ; il demande des
  nombres strictement positifs, et `log_reason` vaut `non_positive` sinon. `equal_count` place
  les bornes intérieures à des quantiles de ce que le scan a gardé (la stratégie
  `sample_quantile` de l’histogramme), pour que les intervalles contiennent chacun à peu près
  autant de nombres. Les nombres des deux sont exacts sur tout le fichier, quel que soit le
  stockage, et les bords ne dépendent que du scan.

`tabalyst report` ne la choisit pas de lui-même : demandez-la avec `--deep` ou
`tabalyst.AnalysisRequest("numeric_shape", field="price")`.

## Les parties des dates

La distribution dans le temps dit quand, avec une granularité choisie d’après l’étendue. Les
parties disent quel mois de quelle année, quel jour de la semaine et quelle heure, toujours par
mois. La seconde lecture lit chaque date comme l’a fait le scan et la place selon la date du
calendrier telle qu’elle est écrite : le décalage d’une date avec heure comme
`2024-03-10T23:30:00-05:00` n’est pas converti, donc les dates et les heures sont celles du
fichier.

```json
{"kind": "datetime_parts", "accuracy": "exact", "temporal_kind": "date",
 "zone": "as_written", "values": 1500, "count": 1316, "ambiguous": 0,
 "invalid": 52, "unplaced": 132, "scan_not_tested": 0,
 "invalid_reasons": [{"reason": "invalid_calendar_date", "count": 37},
                     {"reason": "mixed_separators", "count": 15}],
 "year_months": [{"period": "2022-03", "count": 38},
                 {"period": "2022-04", "count": 36}, "... 26 others"],
 "weekdays": [{"value": 0, "count": 190}, "... 6 others"],
 "as_of": "2023-06-30", "after_as_of": 818}
```

- **Parties.** `year_months` liste dans l’ordre les mois présents (`YYYY-MM`), quelle que soit
  l’étendue. Les nombres par année et par mois de l’année en sont des sommes et ne sont donc pas
  répétés : additionnez les mois d’une année pour l’année, les mois de même numéro pour le mois
  de l’année. `weekdays` (0 pour lundi à 6) liste tous les jours de la semaine, même vides ;
  `hours` (0 à 23) liste les heures présentes, pour les dates avec heure et les heures. Une
  colonne d’heures n’a que des heures.
- **Après une borne.** Quand `deep.datetime.as_of` est réglé à une date (`YYYY-MM-DD`),
  `after_as_of` compte les dates qui viennent après. La borne n’est jamais la date du jour, pour
  qu’un résultat ne change pas avec l’horloge ; sans elle, rien n’est compté.
- **Dates ambiguës.** Une date comme `03/04/2024` peut être le 3 avril ou le 4 mars. Quand la
  colonne ne tranche pas l’ordre (voir
  [Dates ambiguës lues d’après les preuves](#dates-ambiguës-lues-daprès-les-preuves)), le scan la
  compte comme `ambiguous` et ne la place pas, et les parties non plus. `simulation` relit ces
  dates dans chaque ordre (`DMY` et `MDY`) et compte les mois et les jours de la semaine que
  donnerait chaque lecture : seuls le mois et le jour changent entre les lectures, jamais
  l’année. Elle mesure ce que changerait le choix de `detectors.date.ambiguous_order`, sans rien
  appliquer. Il n’y a pas de simulation quand la configuration a déjà choisi un ordre.
- **Dates invalides.** `invalid_reasons` compte les valeurs qui ont la forme d’une date sans en
  être une, par raison donnée par le détecteur (`invalid_calendar_date`, `invalid_time`,
  `mixed_separators`...). Leur total est le nombre `invalid` du détecteur de dates du scan ;
  `unplaced` est toute autre valeur (pas une date, ou une date d’une autre sorte).

`values = count + ambiguous + invalid + unplaced`. `tabalyst report` ne la choisit pas de
lui-même : demandez-la avec `--deep` ou
`tabalyst.AnalysisRequest("datetime_parts", field="created_at")`.

## Dates ambiguës lues d’après les preuves

Une date comme `03/04/2020` peut être le 3 avril ou le 4 mars. Le scan ne devine pas : il la
compte comme `ambiguous` et ne la place pas. La seconde lecture va plus loin quand la colonne
tranche elle-même la question.

- Si les dates sans ambiguïté de la colonne sont toutes jour-mois (`25/03/2020`, `14-07-2021`)
  et qu’aucune n’est mois-jour, chaque date ambiguë est lue jour-mois, et inversement. Les
  séparateurs n’importent pas, ni les dates écrites avec l’année en premier (`2020-03-25`), qui
  ne sont jamais ambiguës.
- Si la colonne a les deux ordres, ou aucun (seulement des dates ambiguës), elles restent
  ambiguës et ne sont pas placées. Il en va de même quand trop peu de dates prouvent l’ordre :
  `deep.datetime.min_evidence` (3 par défaut) est le plus petit nombre de dates sans ambiguïté
  qui doivent se lire dans cet ordre, sans aucune dans l’autre.
- Un ordre donné par `detectors.date.ambiguous_order` l’emporte toujours, et le réglage
  `deep.datetime.infer_order` à `false` désactive la règle.

Quand la règle s’applique, les dates sont recomptées à partir de la source : la distribution
dans le temps et les parties des dates placent les dates ambiguës avec les autres, `resolved`
les compte, `ambiguous` vaut 0 et `resolution` dit ce qui a été fait et pourquoi :

```json
"resolved": 644, "ambiguous": 0,
"resolution": {"order": "DMY", "source": "evidence",
               "evidence": {"DMY": 274, "MDY": 0}}
```

`resolved` compte les dates ambiguës qui sont maintenant valides (elles sont dans `count`) ;
`ambiguous` est ce qui reste. Elles ont été lues jour-mois parce que 274 dates sans ambiguïté
sont jour-mois et qu’aucune n’est mois-jour. Le scan lui-même ne change pas : son bloc
`temporal` laisse toujours ces dates de côté, ce qui explique que les années qu’il compte ne
suffisent plus pour une telle colonne et que la seconde lecture lise la source.

## Une colonne le long du fichier

Une colonne peut changer le long d’un fichier sans qu’aucune valeur soit fausse : le dernier
dixième est exporté par un autre système, un champ cesse d’être rempli à partir d’une certaine
date, un nouveau code apparaît à mi-chemin. Les totaux du scan le cachent. La seconde lecture
coupe les enregistrements en dix tranches de même taille, dans l’ordre du fichier, et compte les
valeurs et les valeurs manquantes de chacune.

```json
{"kind": "position_drift", "accuracy": "exact",
 "records": 1003, "values": 869, "missing": 134,
 "slices": [
   {"first_record": 1, "records": 101, "values": 97, "missing": 4},
   {"first_record": 102, "records": 100, "values": 0, "missing": 100},
   "... 8 others"],
 "missing_association": {"defined": true, "n": 1003,
                         "corrected": 0.8585, "stable": true, "...": "..."}}
```

- **Tranches.** Un enregistrement a une valeur pour le champ ou n’en a pas. La tranche `k` (0 à 9) contient les enregistrements `p` tels que `p * 10 // records = k`, `p` étant la position de l’enregistrement à partir de 0, donc les tranches diffèrent d’un enregistrement au plus. `missing` vaut `records - values` et `first_record` est numéroté à partir de 1. Une cellule est une valeur quand le scan la compte comme un contenu : une cellule vide, une cellule d’espaces, un marqueur de valeur nulle, un `null` JSON et une clé absente sont des enregistrements sans valeur. Les totaux sont comparés à ceux du scan, qui a compté les mêmes cellules.
- **La colonne dérive-t-elle ?** `missing_association` est le V de Cramér (corrigé, comme pour
  [une catégorie selon une caractéristique](#une-catégorie-selon-une-caractéristique-dune-autre-colonne)) de
  la tranche selon la présence d’une valeur : il est proche de 0 quand les valeurs manquantes
  sont réparties également et s’approche de 1 quand elles se concentrent dans quelques tranches.
  Il n’a pas de score, et dit pourquoi, quand rien ne manque.
- **Les valeurs elles-mêmes.** Quand le scan contient toutes les valeurs distinctes du champ
  avec leur nombre exact et qu’il y en a au plus `deep.drift.max_tracked` (1 000 par défaut),
  `followed` compte chaque valeur dans chaque tranche. Le scan liste 100 valeurs par défaut
  (`scan.limits.max_listed_frequencies`), donc une colonne d’au plus 100 valeurs différentes est
  suivie, ou davantage si le scan a été réglé pour en lister plus : `distinct` valeurs, les
  `max_listed` plus fréquentes dans `listed` (`counts` a dix nombres, `first_slice` dit où la
  valeur apparaît d’abord) et les autres additionnées dans `other`. Le `new_values` d’une
  tranche compte les valeurs vues là pour la première fois, et `followed.association` est le V
  de Cramér de la tranche selon la valeur, sur toutes les valeurs. Un champ qui a plus de
  valeurs n’est suivi que par ses valeurs manquantes.

Un changement le long du fichier montre que la colonne a été remplie ou exportée autrement, pas
pourquoi. L’analyse demande au moins 100 enregistrements, laisse de côté un champ qui se répète
dans un enregistrement (les éléments d’un tableau), un champ dont l’exposition retient les
valeurs, et tous les champs quand le scan a laissé des enregistrements de côté (la politique
d’erreurs tolérante), parce que le numéro d’un enregistrement ne donne alors plus sa place. Une
colonne à laquelle rien ne manque et qui a trop de valeurs différentes pour être suivie n’a rien
à montrer et n’est pas proposée.

`tabalyst report` ne la choisit pas de lui-même : demandez-la avec `--deep` ou
`tabalyst.AnalysisRequest("position_drift", field="region")`.

## Colonnes manquantes ensemble

Quand il manque une valeur à deux colonnes dans les mêmes enregistrements, la cause est
probablement la même : un formulaire à moitié rempli, un système qui ne connaît pas un client,
une jointure qui n’a rien trouvé. Le scan compte les valeurs manquantes de chaque colonne et ne
dit rien de leur recoupement. La seconde lecture compte, pour chaque paire de colonnes
auxquelles il manque une valeur quelque part, les enregistrements où elles manquent toutes les
deux.

```json
{"kind": "missing_matrix", "accuracy": "exact",
 "records": 1003, "missing": 134, "columns": 4, "partners": 3,
 "truncated": false,
 "listed": [
   {"field": "column_4", "display": "ref", "missing": 144, "both": 120},
   {"field": "column_6", "display": "note", "missing": 247, "both": 31}]}
```

- **Un résultat par colonne.** Le résultat d’une colonne dit à combien d’enregistrements il
  manque sa valeur (`missing`), parmi les `columns` du jeu de données auxquelles il en manque
  une, à combien de ces colonnes (`partners`) il manque une valeur dans au moins un des mêmes
  enregistrements, et liste les plus fortes : pour chacune, `missing` est son propre nombre et
  `both` les enregistrements où il manque une valeur aux deux colonnes. Tous les nombres sont
  exacts, listés ou non.
- **Les plus fortes d’abord.** Les partenaires sont ordonnées par la part des enregistrements où
  les deux manquent parmi ceux où il manque une valeur à l’une ou à l’autre (120 des 158
  enregistrements auxquels il manque un téléphone ou une référence), puis par `both`.
  `max_listed` d’entre elles sont listées (10 par défaut), et `truncated` dit qu’il y en a
  d’autres. Une colonne qui manque toujours avec une autre a une part de 1.
- **Quelles colonnes.** Celles qui ont une valeur quelque part et auxquelles il en manque une
  ailleurs, qui ne se répètent pas dans un enregistrement et dont l’exposition ne retient pas
  les valeurs. Un jeu de données qui en a plus de `deep.missing.max_columns` (100) est laissé de
  côté, parce que les paires croissent avec le carré du nombre de colonnes, de même qu’un jeu de
  données qui en a moins de deux. La matrice compte les mêmes colonnes, quelles que soient
  celles que choisit un plan.

Les enregistrements sont comptés une seule fois pour toutes les colonnes, dans des ensembles de
bits par lot, donc un fichier large ne coûte guère plus que ses cellules. Les totaux sont
comparés à ceux du scan. L’analyse montre que des valeurs manquent ensemble, pas pourquoi.

`tabalyst report` ne la choisit pas de lui-même : demandez-la avec `--deep` ou
`tabalyst.AnalysisRequest("missing_matrix")`.

## Combinaisons de valeurs manquantes

Les paires disent que deux colonnes manquent ensemble, mais un enregistrement auquel il manque
un téléphone, une référence et un courriel compte dans trois paires. `missing_patterns` compte
chaque enregistrement une seule fois, sous l’ensemble exact des colonnes où il lui manque une
valeur : les enregistrements auxquels il manque un téléphone et une référence et qui ont toutes
leurs autres valeurs forment une combinaison, ceux auxquels il ne manque qu’un téléphone une
autre. C’est ce que dessine un diagramme UpSet, et cela distingue un bloc de colonnes toujours
vides ensemble de colonnes qui manquent chacune de leur côté.

```json
{"kind": "missing_patterns", "accuracy": "exact",
 "records": 1003,
 "columns": [
   {"field": "column_3", "display": "phone", "missing": 134},
   {"field": "column_4", "display": "ref", "missing": 144}],
 "complete_records": 845, "distinct": 3,
 "complete": true, "untracked": 0,
 "listed": [
   {"columns": ["column_3", "column_4"], "count": 120},
   {"columns": ["column_4"], "count": 24}],
 "other_patterns": 1, "other_records": 14}
```

- **Un seul résultat pour le jeu de données.** Le plan l’appelle `missing_patterns:<dataset>:$`.
  Ses `columns` sont celles de la matrice ci-dessus, avec les enregistrements qui manquent à
  chacune ; il en faut deux, et un jeu de données qui dépasse `deep.missing.max_columns` (100)
  est laissé de côté.
- **Chaque enregistrement une seule fois.** `complete_records` ont une valeur dans toutes les
  colonnes ; tout autre enregistrement est dans exactement une combinaison. `listed` contient
  les plus fréquentes, au nombre de `deep.missing.max_patterns_listed` (200 par défaut), puis à
  égalité celles qui ont le moins de colonnes, puis les premières rencontrées. `other_patterns`
  et `other_records` additionnent le reste.
- **Borné.** Un fichier peut contenir de nombreuses combinaisons : chacune est comptée
  exactement dès son premier enregistrement, jusqu’à `deep.missing.max_patterns` (1 000). Les
  enregistrements d’une combinaison rencontrée une fois la table pleine sont additionnés dans
  `untracked`, et `complete` vaut alors `false`.

L’analyse partage la lecture et les tests des cellules de la matrice : demander les deux ne
coûte guère plus qu’une seule. Les totaux sont comparés à ceux du scan. Elle montre que des
valeurs manquent ensemble, pas pourquoi.

Dans le rapport, la carte *Colonnes manquantes ensemble* du jeu de données liste les premières
combinaisons et nomme les **blocs** : les plus grands groupes de deux colonnes ou plus où les
enregistrements auxquels il manque toutes les colonnes du groupe forment au moins 80 % de ceux
auxquels il en manque au moins une, et au moins 1 % des enregistrements. Cinq blocs au plus, les
plus grands d’abord :

```text
date_reclamation, montant_reclamation and reclamation_status go missing together: 85,760 records lack all three, at least 97.1% of the records that lack any one of them.
```

Les blocs sont lus dans `listed`. Quand la liste ne contient pas toutes les combinaisons
(`complete` à `false` ou `other_patterns` au-dessus de 0), les nombres sont des bornes
inférieures, marquées *au moins* : un bloc peut être manqué, jamais inventé.

`tabalyst report` ne la choisit pas de lui-même : demandez-la avec `--deep` ou
`tabalyst.AnalysisRequest("missing_patterns")`.

## Copies en trop de lignes entières

Le scan compte les lignes qui répètent une ligne précédente (`records.duplicates`), mais il
garde en mémoire une empreinte de chaque ligne et cesse de les conserver à
`limits.max_tracked_records` : au-delà de cette limite, son nombre n’est qu’une borne
inférieure. `duplicate_rows_count` les compte exactement avec le moteur de
[`tabalyst dedup`](../dedup/index.md), pour un fichier CSV à un seul jeu de données, et n’écrit
aucun fichier : ni `.unique.csv`, ni `.duplicates.csv`, ni compte rendu. C’est ce qui permet au
rapport d’un [identifiant](../report/read-report.md) de distinguer une répétition causée par une
ligne copiée d’un conflit entre deux lignes.

```json
{"kind": "duplicate_rows", "accuracy": "exact",
 "identity": "full_decoded_csv_row_v1", "calculation_version": 1,
 "records": 2600, "distinct_rows": 2000, "extra_copies": 600, "duplicate_groups": 540,
 "storage": "memory", "source_sha256": "6d4d860f..."}
```

- **Exact ou arrêté.** Le décompte lit le fichier une seule fois, à part, quel que soit le
  nombre de processus de l’exécution. Quand il atteint la fin, `accuracy` vaut `exact`,
  `extra_copies` est ce que donne `tabalyst dedup` pour le fichier et `source_sha256` est
  l’empreinte du fichier entier, qui doit être celle du fichier lu par le scan. Quand il
  rencontre un plafond, il s’arrête : le résultat est `limited` avec la raison `memory_budget`,
  `disk_budget` ou `row_limit`, `accuracy` vaut `lower_bound`, et `extra_copies` et
  `duplicate_groups` sont des bornes inférieures. Un décompte arrêté n’est jamais un nombre
  définitif.
- **Les plafonds** sont `deep.copies.memory_mb` (256), `deep.copies.disk_mb` (2 048, `0`
  interdit le disque) et `deep.copies.max_rows` (10 000 000). La table des lignes distinctes
  reste en mémoire jusqu’à dépasser `memory_mb`, puis passe dans une base de données temporaire
  supprimée à la fin ; le décompte s’arrête quand cette base est estimée au-delà de `disk_mb`.
  Les plafonds sont des octets et des enregistrements, jamais des secondes, donc le même fichier
  s’arrête au même enregistrement sur n’importe quel ordinateur.
- **Inutile.** Quand le scan a compté les copies exactement, le plan marque l’analyse
  `already_satisfied` et ne lit rien. Un scan réglé pour ne pas les compter
  (`records.duplicates: false`) n’est pas contredit : l’analyse ne s’applique pas, et le fichier
  doit être scanné de nouveau avec le décompte actif. Une source qui n’est pas un fichier CSV
  n’a pas cette candidate, ni un fichier dont le scan a laissé des enregistrements de côté.
- **Quand elle s’exécute.** `tabalyst report` ne compte les copies de lui-même que si cela
  tranche l’unicité d’un identifiant : le jeu de données a une colonne que le scan appelle un ID
  (pas un identifiant unique, avec ou sans valeurs manquantes), le nombre du scan est une borne
  inférieure, le nombre exact d’ID distincts est connu ou compté dans la même lecture, la table
  des lignes distinctes tient dans la mémoire que peut prendre un choix automatique (environ
  128 Mio, quelques centaines de milliers d’enregistrements : le décompte devrait rester en
  mémoire, et les plafonds habituels s’appliquent quand même si la table se révèle plus grande),
  et le fichier a au moins trois colonnes. Un compte rendu de [Dedup](../dedup/index.md) valide,
  donné avec `--dedup-report` ou trouvé à côté de la source, remplace le décompte et rien n’est
  lu. Sinon, demandez-la avec `tabalyst.AnalysisRequest("duplicate_rows_count")` ou exécutez-la
  avec `--deep`, qui demande d’abord une confirmation quand le fichier est grand
  ([Confirmation avant de commencer](#confirmation-avant-de-commencer)). Un décompte arrêté à un plafond est gardé
  dans le document de la seconde lecture et réutilisé tant que les plafonds sont les mêmes.

## Copies en trop des lignes sans ID

Quand il manque une valeur à une colonne d’identifiants dans certains enregistrements, les
copies en trop de lignes entières (`records.duplicates`, `duplicate_rows_count`) mélangent deux
sortes : les copies de lignes qui ont un ID, qui expliquent une répétition de l’ID, et les
copies de lignes qui n’en ont pas, qui n’expliquent rien. Une copie répète la ligne entière,
donc une ligne sans ID est copiée avec sa cellule absente : seules les lignes auxquelles il
manque une valeur doivent être suivies. `missing_id_copies` lit une fois un fichier CSV à un
seul jeu de données, garde une table de ces lignes seulement (pas du fichier) et compte, pour
chaque colonne d’identifiants à laquelle il manque une valeur, combien d’entre elles répètent
une ligne précédente. L’analyse n’écrit aucun fichier.

```json
{"kind": "missing_id_copies", "accuracy": "exact",
 "identity": "full_decoded_csv_row_v1", "calculation_version": 1,
 "records": 2280, "storage": "memory",
 "columns": [
   {"field": "column_1", "rows_without_id": 40,
    "distinct_rows_without_id": 25,
    "extra_copies_without_id": 15}],
 "source_sha256": "da113752..."}
```

- **Ce que contient une cellule.** Une cellule a une valeur quand le scan l’a comptée dans
  `values.count` : ni vide, ni faite d’espaces, ni un marqueur de valeur nulle, avec les
  marqueurs de la configuration du scan. Le nombre de lignes sans valeur est comparé à celui du
  scan (`scan_mismatch`).
- **Exact ou arrêté.** Comme pour les
  [copies en trop de lignes entières](#copies-en-trop-de-lignes-entières) : la lecture va jusqu’à la
  fin du fichier et `source_sha256` doit être celui du scan (`exact`), ou elle rencontre un
  plafond (`deep.copies.memory_mb`, `disk_mb`, `max_rows`) et tous les nombres sont des bornes
  inférieures (`lower_bound`, l’analyse est `limited`).
- **Ce qu’en fait le rapport.** `E_present = E - E_missing` : le total `E` vient du scan, d’un
  compte rendu de [Dedup](../dedup/index.md) ou de `duplicate_rows_count`, et `E_missing` est ce
  nombre. Le rapport donne alors les répétitions de l’ID qu’expliquent des copies et celles qui
  restent entre les lignes distinctes qui ont un ID, mais n’appelle jamais l’ID unique : un
  enregistrement sans ID reste parmi les lignes distinctes
  ([Unicité de l’identifiant](../report/read-report.md)).
- **Inutile.** Aucune candidate pour un fichier dont tous les identifiants ont une valeur, une
  source qui n’est pas un fichier CSV, un fichier dont le scan a laissé des enregistrements de
  côté, ou un scan réglé pour ne pas compter les copies (`records.duplicates: false`) quand
  aucun compte rendu de Dedup valide ne donne le total.
- **Quand elle s’exécute.** `tabalyst report` l’exécute de lui-même selon les critères de
  `duplicate_rows_count` : une colonne d’ID à laquelle il manque une valeur, le total des copies
  exact dans le scan, prouvé par un compte rendu de Dedup ou compté dans la même lecture, le
  nombre exact d’ID distincts de cette colonne connu ou compté dans la même lecture, la table
  des lignes sans ID dans la mémoire que peut prendre un choix automatique, et un fichier d’au
  moins trois colonnes. Sinon, demandez-la avec `tabalyst.AnalysisRequest("missing_id_copies")`
  ou exécutez-la avec `--deep`.

## L’ordre de deux dates

Un contrat qui finit avant de commencer, une modification datée d’avant la création : le scan
lit chaque colonne de dates seule et ne peut pas voir que deux dates d’un enregistrement se
contredisent. La seconde lecture compare les dates d’une paire de colonnes, enregistrement par
enregistrement. Le planificateur choisit les paires sur les lignes que le scan a
échantillonnées : la première colonne vient avant la seconde ou le même jour dans au moins 99 %
des lignes qui ont les deux, sans que l’inverse soit vrai aussi (deux colonnes aux mêmes dates
n’ont pas d’ordre à suivre). La paire est orientée : la première colonne est celle qui devrait
venir d’abord.

```json
{"kind": "date_order", "accuracy": "exact",
 "records": 100000, "compared": 69105, "equal": 0, "broken": 22,
 "excluded": {"missing": 16408, "not_a_date": 0, "ambiguous": 14487, "other_kind": 0},
 "truncated": true,
 "listed": [{"record": 11656, "first": "2026-12-09", "second": "2021-08-01"}]}
```

- **Ce qui est comparé.** Les enregistrements où les deux colonnes contiennent une date de même
  sorte (une date, une date avec heure sans fuseau, une date avec heure et fuseau). Chaque
  colonne est lue comme l’a lue le scan : les dates ambiguës (`03/04/2020`) sont placées dans
  l’ordre que prouvent les dates sans ambiguïté de la colonne, quand elles en prouvent un. Une
  date qui reste ambiguë n’est pas comparée.
- **Ce qui est laissé de côté.** `excluded` compte les autres enregistrements par raison, dans
  cet ordre : `missing` (une colonne n’a pas de valeur), `not_a_date`, `ambiguous` et
  `other_kind` (une date face à une date avec heure, ou avec un fuseau face à une sans fuseau).
  `records` est la somme de `compared` et des exclusions, et il est comparé au scan.
- **Dates égales.** La même date ou le même instant dans les deux colonnes est dans l’ordre
  (`equal`) ; seuls les enregistrements `broken` ont la première date après la seconde.
- **Les enregistrements.** `listed` contient les `max_listed` (10) premiers enregistrements hors
  de l’ordre, dans l’ordre du fichier, avec leur numéro (le premier enregistrement est 1) et les
  deux dates en ISO 8601 ; `truncated` dit qu’il y en a d’autres.

`tabalyst report` la choisit de lui-même quand l’échantillon montre l’ordre. Une paire peut
aussi être demandée, la colonne la plus ancienne d’abord :
`tabalyst.AnalysisRequest("date_order", field="start", partner="end")`. Les sources CSV, JSON et
Excel sont prises en charge. Un jeu de données dont le scan a laissé des enregistrements de côté
(une politique d’erreurs tolérante) n’est pas analysé : les numéros de ses enregistrements ne
donnent plus leur place.

## Durée écoulée entre deux dates

`date_delta` décrit la distribution de `second - first` pour une paire de colonnes de dates, ou
de dates avec heure, de même sorte (`date`, `datetime_naive` ou `datetime_aware`). L’analyse
partage l’exploration de `date_order` sur l’échantillon de lignes (en gardant les paires
ordonnées jusqu’à `deep.date_delta.max_candidates`) et exprime les durées en `days` entiers pour
les dates du calendrier ou en `seconds` pour les dates avec heure.

```json
{"kind": "date_delta", "accuracy": "exact", "precision": "exact",
 "source": "source", "temporal_kind": "date", "unit": "days",
 "records": 1000, "compared": 980,
 "excluded": {"missing": 20, "not_a_date": 0, "ambiguous": 0,
              "other_kind": 0},
 "negative": 3, "zero": 12, "positive": 965,
 "numeric": {"count": 980, "min": -4, "max": 365, "mean": 48.2},
 "quantiles": [{"level": 0.5, "value": 42, "accuracy": "exact"}],
 "histogram": {"kind": "dense_counts", "count": 980, "...": "..."}}
```

- **Table exacte ou grille en puissances de deux.** Jusqu’à `deep.date_delta.max_values`
  (`100,000`) durées distinctes sont comptées dans une table exacte (`accuracy` vaut `exact`),
  avec des `dense_counts` pour les étendues d’au plus `65,536` jours entiers ou des `bins`
  sinon. Au-delà de `max_values`, les durées s’accumulent dans des intervalles en puissances de
  deux (`exact_counts`, des nombres et des moments exacts avec des quantiles estimés et bornés).
- **Ce qui est automatique.** Rien (`deep.date_delta.automatic_pairs` vaut `0`) : utilisez
  `--deep`, `--details`, `tabalyst insights` ou
  `tabalyst.AnalysisRequest("date_delta", field="start", partner="end")`.
- **Petits fichiers.** Quand le scan d’un CSV contient toutes les lignes dans son échantillon,
  `source` vaut `samples` et le fichier n’est pas relu.

## Dates dans le temps par catégorie

`grouped_temporal_distribution` compte une colonne de dates, avec ou sans heure (`field`), par
période (`day`, `month` ou `year`, fixée d’après l’étendue du scan comme dans
`temporal_distribution`) et par catégorie (`partner`), avec l’association du V de Cramér entre
les périodes et les catégories nommées.

```json
{"kind": "grouped_periods", "accuracy": "exact_counts",
 "source": "source", "temporal_kind": "date", "granularity": "month",
 "zone": "as_written", "date": "column_1", "date_display": "joined",
 "categories": {"field": "column_2", "display": "tier",
                "classes": [{"id": "c1", "label": "gold"},
                            {"id": "other", "kind": "other"}]},
 "rows": 1000, "counted": 995,
 "excluded": {"date_missing": 5, "category_missing": 0,
              "both_missing": 0, "ambiguous": 0, "unplaced": 0},
 "first": "2024-01", "last": "2024-12",
 "periods": ["2024-01", "2024-02"],
 "series": [{"total": 520, "counts": [40, 45]},
            {"total": 0, "counts": [0, 0]}],
 "association": {"defined": true, "cramers_v": 0.18, "stable": true}}
```

- **Catégories et périodes.** Seules les périodes non vides sont listées, dans l’ordre
  croissant. Les catégories gardent les `deep.grouped_temporal.max_categories` (`30`) valeurs
  les plus fréquentes plus `other`, ou toutes les valeurs distinctes jusqu’à `max_distinct`
  (`100`) quand le scan contient la table complète des fréquences. Les colonnes d’heures sans
  date sont exclues.
- **Ce qui est automatique.** Rien (`deep.grouped_temporal.automatic_pairs` vaut `0`) : utilisez
  `--deep`, `--details`, `tabalyst insights` ou
  `tabalyst.AnalysisRequest("grouped_temporal_distribution", field="when", partner="tier")`.
- **Petits fichiers.** Quand le scan d’un CSV contient toutes les lignes dans son échantillon,
  `source` vaut `samples`.

## Tableaux et ensembles de clés dans le JSON

Un fichier JSON n’est pas un tableau de lignes : un champ peut contenir un tableau de n’importe
quelle longueur, et un objet peut avoir n’importe lesquelles de ses clés. Le scan compte les
tableaux d’un champ et donne le plus court, le plus long et le total de leurs éléments. Il
compte combien d’objets contiennent chaque clé. Il ne dit pas quelle est la longueur habituelle
des tableaux, ni quelles clés les objets ont **ensemble**. La seconde lecture le fait.

```json
{"kind": "array_profile", "accuracy": "exact",
 "arrays": 414, "empty": 61, "items": 998,
 "min_length": 0, "max_length": 5, "mean_length": 2.41,
 "quantiles": [
   {"level": 0.5, "value": 2, "accuracy": "exact"}, "... 4 others"],
 "length_histogram": [
   {"length": 0, "count": 61},
   {"length": 1, "count": 86}, "... 4 others"]}
```

- **Tableaux.** Le résultat compte chaque longueur présente, pour un tableau à n’importe quelle
  profondeur : les éléments d’un tableau d’objets, un tableau dans un tableau. Les quantiles se
  déduisent des nombres de chaque longueur, donc ils sont exacts. Les totaux sont comparés à
  ceux du scan, qui a compté les mêmes tableaux. Pour un champ dont tous les tableaux ont la
  même longueur, le scan donne déjà la réponse (`lengths_constant`), et un champ dont les
  longueurs prennent plus de `deep.arrays.max_lengths` (10 000) valeurs est laissé de côté.

```json
{"kind": "structure_variants", "accuracy": "exact",
 "objects": 500, "keys": 4, "always": 2,
 "key_names": ["id", "tags", "orders", "addr"],
 "distinct": 4, "complete": true, "untracked": 0,
 "listed": [
   {"count": 268, "keys": 4, "absent": [], "absent_total": 0},
   {"count": 146, "keys": 3, "absent": ["addr"], "absent_total": 1}],
 "other_objects": 0}
```

- **Ensembles de clés.** Les objets qui ont les mêmes clés forment un ensemble. Le résultat
  compte exactement les objets de chaque ensemble, pour les objets d’un champ (`addr`,
  `orders[]`) et pour les enregistrements de la source, que le scan ne contient comme aucun
  champ et que le plan nomme `$`. Chaque ensemble liste les clés de l’objet qui lui manquent
  (`absent`, les `deep.structure.max_keys` premières, 30 par défaut, et `absent_total` les
  compte toutes) ; `always` compte les clés que tous les objets ont.
- **Borné.** `deep.structure.max_variants` ensembles (1 000 par défaut) sont suivis, chacun
  compté exactement dès son premier objet. Si les objets en ont davantage, `complete` vaut
  `false`, `distinct` est une borne inférieure et `untracked` compte les objets dont l’ensemble
  n’a pas été suivi. `max_listed` ensembles sont listés, les plus fréquents d’abord (10 par
  défaut) ; les autres sont additionnés dans `other_objects`.
- **Quels objets.** Les clés sont les champs que le scan a nommés sous l’objet, donc un jeu de
  données dont le scan a cessé de nommer les chemins (`untracked_paths`) est laissé de côté, de
  même qu’un champ d’objet qui est seul, n’a aucune clé ou dont toutes les clés sont dans chaque
  objet (`uniform_keys`) : il n’y a qu’un ensemble, et le scan le dit déjà. Un fichier CSV ou
  Excel n’a pas d’objet.

Les deux montrent que des tableaux et des objets diffèrent, pas pourquoi. `tabalyst report` ne
les choisit pas de lui-même : demandez-les avec `--deep` ou
`tabalyst.AnalysisRequest("structure_variants", field="$")`.

## Textes longs

Une colonne de commentaires, de descriptions ou de messages n’est pas une colonne de valeurs :
il n’y en a pas deux pareilles, donc le scan les échantillonne sans les compter. La seconde
lecture lit une fois chaque texte et garde ce qui le compose, jamais le texte.

```json
{"kind": "text_profile", "accuracy": "exact",
 "texts": 3000, "characters": 610108, "words": 117718,
 "min_words": 15, "max_words": 63, "mean_words": 39.24,
 "lines": 4023, "max_lines": 2, "multi_line": 1023,
 "digits": 117285, "digit_share": 0.192,
 "word_buckets": [
   {"low": 8, "high": 15, "count": 35}, "... 2 others"],
 "line_buckets": [
   {"low": 1, "high": 1, "count": 1977}, "... 1 other"],
 "digit_buckets": [0, 87, 1640, 1209, 64, 0, 0, 0, 0, 0, 0]}
```

- **Ce qui est compté.** Un mot est une suite de caractères qui ne sont pas des espaces
  (`str.split`), une ligne est ce que coupe `str.splitlines`, et un chiffre est un chiffre
  décimal d’Unicode. Les textes sont ceux d’origine, avant tout nettoyage. Les classes comptent
  les textes par puissances de deux (0, 1, de 2 à 3, de 4 à 7, et ainsi de suite) de mots et de
  lignes ; `digit_buckets` les compte par dixième des caractères qui sont des chiffres : le
  premier nombre est celui des textes qui n’en ont aucun, les dix suivants ceux des textes dont
  la part va jusqu’à un dixième, deux dixièmes, et ainsi de suite.
- **Mémoire.** L’état se réduit à quelques compteurs, quels que soient les textes. L’analyse
  s’applique à un champ dont la plus longue valeur a au moins `deep.texts.min_length` caractères
  (80) ou dont le scan a échantillonné les valeurs comme des textes longs.

```json
{"kind": "fingerprint_distinct", "accuracy": "fingerprint_based",
 "algorithm": "blake2b", "bits": 128,
 "values": 3000, "distinct": 300, "redundant": 2700, "unique": false,
 "repeated": 299, "repeated_occurrences": 2999,
 "listed": [
   {"digest": "992bd5b9...", "count": 21}, "... 9 others"],
 "truncated": true}
```

- **Textes longs distincts.** Un texte trop long pour l’ensemble exact du décompte des valeurs
  distinctes est distingué par une empreinte de 128 bits (BLAKE2b). Deux textes différents ne
  sont pris pour un seul que si leurs empreintes sont identiques, ce qui a environ une chance
  sur 2^128 d’arriver pour une paire : le nombre est donc `fingerprint_based` et non `exact`.
  L’empreinte est celle que le scan donne à ses textes longs, donc une empreinte listée peut
  être retrouvée dans son échantillon. `listed` montre les `deep.texts.max_listed` textes les
  plus fréquents (10 par défaut) par empreinte et par nombre, jamais le texte. Pour une colonne
  de textes tous différents, le scan donne déjà la réponse.
- **Mémoire.** La table contient 16 octets et un nombre pour chaque texte distinct, dans la
  mémoire que le plan a donnée aux ensembles exacts de l’exécution. Si une colonne en demande
  davantage, son résultat est `limited` avec la raison `memory_budget`, comme pour le nombre
  exact de valeurs distinctes.

`tabalyst report` ne choisit aucune des deux de lui-même. Un champ dont l’exposition masque ou
cache les valeurs n’a ni l’une ni l’autre.

## Colonnes sensibles sans aucune valeur

Le scan masque les valeurs d’une colonne sensible (un courriel, une adresse IP, un numéro de
téléphone) et garde leurs nombres. La seconde lecture peut en compter davantage, avec une seule
règle : le document ne contient jamais une valeur, ni un chiffre qui porte sur si peu de valeurs
qu’il les désigne.

**C’est désactivé par défaut.** Tant que vous ne réglez pas `deep.sensitive.enabled` à `true`,
la seconde lecture laisse de côté toutes les colonnes masquées ou cachées, comme elle l’a
toujours fait, et le plan ne contient aucune candidate `sensitive_forms`. Activez-le dans le
fichier de configuration, `{"deep": {"sensitive": {"enabled": true}}}`, ou en Python avec
`DeepSettings.model_validate({"sensitive": {"enabled": True}})`.

```json
{"kind": "sensitive_forms", "accuracy": "exact", "exposure": "mask",
 "values": 4000, "forms": 10, "complete": true,
 "untracked": 0, "min_count": 5,
 "listed": [{"form": "999.999.9.999", "count": 690}, "... 6 others"],
 "other_forms": 0, "other_values": 0,
 "classes": {"detector": "ip_address",
             "listed": [{"form": "ipv4_private", "count": 2700},
                        {"form": "ipv4_public", "count": 1292}],
             "other": 8, "unclassified": 0}}
```

- **Masques.** Tous les masques que prennent les valeurs, avec leur nombre exact :
  `192.168.1.20` donne `999.999.9.99`. Le scan liste les plus fréquents ; les voici tous. Un
  masque que prennent moins de `deep.sensitive.min_count` valeurs (5 par défaut) n’est pas
  listé, mais additionné dans `other_forms` et `other_values`, de même que le masque listé le
  moins fréquent quand la somme porterait sinon sur moins de valeurs que ce plancher : la somme
  n’est donc pas non plus un chiffre qui porte sur quelques valeurs.
- **Classes.** Pour une colonne que lit un détecteur d’adresses IP ou de numéros de téléphone,
  le nombre de valeurs par classe d’une liste fermée : `ipv4_public`, `ipv4_private`,
  `ipv6_loopback`... pour une adresse, `fr_01` à `fr_09` (la zone d’un numéro français : une
  région, un mobile, une ligne spéciale) et `nanp_geographic`, `nanp_toll_free` et
  `nanp_premium` pour un numéro nord-américain. L’indicatif régional d’un numéro nord-américain
  n’est jamais une classe. Le même plancher s’applique.
- **Le nombre exact de valeurs distinctes.** `exact_distinct` s’exécute aussi sur une colonne
  masquée ou cachée, quand le scan a cessé de compter ses valeurs distinctes : son résultat se
  réduit à deux nombres.
- **Une colonne cachée** (`scan.exposure.sensitive_values` réglé à `hide`) reçoit le nombre
  exact de valeurs distinctes et rien d’autre : pas même ses masques.
- **Aucun lien entre enregistrements.** Ces nombres n’ont ni position, ni ligne, ni autre
  colonne : la dérive le long du fichier, les valeurs manquantes ensemble, les paires, les
  tableaux, les valeurs répétées et les textes longs restent hors d’une colonne sensible.

`tabalyst report` ne choisit pas ces analyses de lui-même, même une fois activées, et
`deep.sensitive` fait partie de la clé d’un résultat. Demandez-les avec `--deep` ou
`tabalyst.AnalysisRequest("sensitive_forms", field="telephone")`.

## Nombre exact de valeurs distinctes

Un scan cesse de compter les valeurs distinctes d’un champ après 100 000 (la limite
`max_distinct_per_field`) et garde une estimation. La seconde lecture les compte toutes,
exactement, sur les valeurs d’origine du fichier : avant tout nettoyage, donc `00123`, `123` et
`123 ` sont trois valeurs, et `Ab` et `AB` deux. Une chaîne JSON `"123"` et l’entier JSON `123`
sont aussi deux valeurs. Les cellules vides, les cellules d’espaces, les marqueurs de valeur
nulle et les nulls JSON ne sont pas des valeurs. Un champ dont l’exposition masque ou cache les
valeurs est compté aussi une fois `deep.sensitive.enabled` réglé (désactivé par défaut) : son
résultat se réduit à ces nombres, sans aucune valeur (voir
[Colonnes sensibles sans aucune valeur](#colonnes-sensibles-sans-aucune-valeur)).

```json
{"kind": "distinct", "accuracy": "exact", "values": 1000000,
 "distinct": 998317, "redundant": 1683, "unique": false}
```

`redundant` vaut `values - distinct` : les occurrences qui en répètent une précédente, pas le
nombre de valeurs présentes plus d’une fois. `unique` vaut `true` quand toutes les valeurs sont
distinctes. Un champ n’est un identifiant que si `unique` vaut `true` ; un nom comme `id` ne
prouve rien.

Le rapport lit ce résultat pour trancher une [classification](format.md#identifiants). Une
colonne au nom d’identifiant dont le scan n’a pas pu compter les valeurs distinctes jusqu’au
bout est `identifier/id`. Quand cette analyse se termine et prouve que toutes les valeurs
présentes sont différentes (`unique` vaut `true` et `values` est le nombre de valeurs présentes
du champ), et que le champ n’a aucune position manquante et n’est pas sous un tableau JSON, le
rapport la classe `identifier/unique_id` et liste le nombre dans `evidence` sous
`exact_distinct.distinct`. Le décompte porte sur les valeurs d’origine, donc il ne tranche la
question que si les étapes de nettoyage (`nfc`, `trim` et `collapse_whitespace`) n’en ont changé
aucune : `"A"` et `" A "` sont ici deux valeurs et n’en font qu’une après `trim`, donc la
colonne reste alors `identifier/id` et le nombre est gardé comme contexte, sauf si le
[décompte après normalisation](#nombre-exact-de-valeurs-distinctes-après-normalisation) tranche. Une seconde
lecture absente, faite pour un autre scan ou terminée `limited` ou `failed` ne change rien : le
rapport garde la classification du scan, et le document de scan ne change jamais.

Une colonne qui reste `identifier/id` parce que son ID se répète peut ne se répéter que parce
que des lignes entières sont copiées. Le rapport sépare alors les deux avec le nombre de copies
exactes de lignes, pris dans le Scan, dans un compte rendu de [Dedup](../dedup/index.md) ou dans
la seconde lecture ([`duplicate_rows_count`](#copies-en-trop-de-lignes-entières)), dans
`identifier_uniqueness` (voir le
[journal du profil](../report/profile-changelog.md#version-020-révision-5)). Les trois sources
sont comparées : deux nombres exacts qui diffèrent sont un conflit, pas un choix.

Le décompte doit tenir en mémoire. Tabalyst planifie la mémoire de chaque champ d’après le scan,
et compte les valeurs d’un champ dans des ensembles formés des entiers compacts des chaînes de
chiffres et des chaînes elles-mêmes. Si un champ demande plus que ce que le plan lui a donné
(par exemple parce que certaines valeurs sont complétées par de longues suites d’espaces que les
longueurs du scan ne montrent pas), le champ **s’arrête** : son résultat est `limited`, avec la
raison `memory_budget`, et dit seulement combien de valeurs ont été lues et combien de valeurs
distinctes ont été prouvées jusque-là. Ce nombre est une borne inférieure, jamais le total. Les
autres analyses de l’exécution ne sont pas touchées.

## Nombre exact de valeurs distinctes après normalisation

`exact_distinct` compte les valeurs d’origine. Le nombre de valeurs distinctes du Scan, quand il
a gardé sa table, compte les valeurs **d’analyse** : les valeurs après les étapes `nfc`, `trim`
et `collapse_whitespace` actives, donc `"A"` et `" A "` n’en font qu’une. Quand le scan a cessé
de compter et qu’une de ces étapes a changé une valeur, aucun des deux nombres n’est
disponible : `analytical_distinct` compte exactement les valeurs d’analyse, avec les mêmes
ensembles, la même mémoire et le même arrêt qu’`exact_distinct`.

```json
{"kind": "analytical_distinct", "accuracy": "exact",
 "stages": ["nfc", "trim", "collapse_whitespace"],
 "values": 1000000, "distinct": 996120, "redundant": 3880,
 "unique": false, "changed": 5210}
```

- **La même lecture que le scan.** Les cellules sont normalisées comme le fait la première
  lecture. `changed` est le nombre de valeurs dont le texte normalisé diffère du texte écrit. Le
  scan compte, pour chaque étape, les valeurs qu’elle a changées, donc `changed` doit être entre
  le plus grand de ces nombres et leur somme. Sinon, l’analyse échoue avec la raison
  `scan_mismatch` et ne donne aucun nombre. Un entier, un nombre ou un booléen JSON n’a rien à
  normaliser et reste tel quel, donc l’entier JSON `123` et le texte `"123"` sont toujours deux
  valeurs.
- **Exact ou arrêté.** Quand la mémoire que le plan a donnée au champ ne suffit pas, le résultat
  est `limited` avec la raison `memory_budget` et contient une borne inférieure, jamais le
  total.
- **Inutile.** Le plan la marque `already_satisfied` quand le scan a gardé sa table
  (`distinct_exact`), et ne l’applique pas quand aucune étape n’a changé de valeur
  (`stages_unchanged`) : le nombre de valeurs d’origine est alors celui des valeurs d’analyse.
  Les mêmes règles que pour `exact_distinct` valent pour les textes longs et pour les colonnes
  sensibles.
- **Quand elle s’exécute.** `tabalyst report` l’exécute de lui-même pour une colonne que le scan
  appelle un ID (pas un identifiant unique) avec une valeur dans chaque enregistrement, quand la
  mémoire de l’ensemble tient dans ce que peut prendre un choix automatique. Sinon, demandez-la
  avec `tabalyst.AnalysisRequest("analytical_distinct")` ou exécutez-la avec `--deep`. Un nombre
  conservé est réutilisé tant que le scan, ses réglages de normalisation et le décompte lui-même
  ne changent pas.

Le rapport la lit en premier pour trancher une [classification](format.md#identifiants) : un
`identifier/id` dont elle prouve que toutes les valeurs d’analyse sont différentes (`unique`
vaut `true`, `values` est le nombre de valeurs présentes et `stages` sont les étapes qu’applique
le scan), sans position manquante et hors d’un tableau JSON, devient `identifier/unique_id`,
avec le nombre dans `evidence` sous `analytical_distinct.distinct`. Une valeur précédée d’une
espace n’empêche plus une colonne unique d’être un identifiant unique. Le nombre de valeurs
d’origine ne décide que si celui-ci est absent.

Le rapport s’en sert aussi pour l’[unicité d’un identifiant](../report/read-report.md) : c’est
le nombre d’ID distincts (`D`) quand le scan n’en a pas, avec la source
`deep.analytical_distinct` et le domaine `analytical`. Si deux nombres exacts de valeurs
distinctes qui devraient concorder diffèrent, l’unicité est `failed` avec la raison
`evidence_conflict`.

## Exact ou estimé

Les nombres d’occurrences sont toujours exacts. Un nombre par entier, ou par intervalle, compte
toutes les valeurs du fichier.

- **Des entiers sur une petite étendue** : Tabalyst compte chaque entier, donc le mode, la
  médiane et tous les quantiles sont exacts. La médiane d’un nombre pair de valeurs est la
  moyenne des deux valeurs du milieu.
- **Les autres nombres** : un intervalle dit combien de valeurs il contient, pas où elles se
  trouvent à l’intérieur. La médiane et les quantiles sont donc des **estimations** : chacun
  vient avec la plus basse et la plus haute valeur qu’il peut avoir, et la vraie valeur est
  toujours entre les deux. Les intervalles sont de même largeur entre le minimum et le maximum
  exacts du scan, et le dernier comprend le maximum.

Le scan garde sa propre médiane. Quand il n’a pas pu la calculer, parce que le champ a trop de
valeurs distinctes, il dit toujours `limited` et la seconde lecture donne l’estimation à côté.
Consultez le [Format de la seconde lecture](deep-format.md) pour savoir comment un résultat
nomme sa précision.

## Réglages

L’objet `deep` d’un [fichier de configuration](../reference/configuration.md#réglages-de-la-seconde-lecture)
règle les intervalles :

```json
{"deep": {"bins": 50, "bin_strategy": "sample_quantile"}}
```

L’objet `deep.pearson` choisit les paires de colonnes numériques : combien de colonnes sont
explorées, combien de travail cela peut prendre et combien de paires le plan liste ou choisit de
lui-même. L’objet `deep.crosstab` fait de même pour les tableaux d’une catégorie selon une
caractéristique, et règle leurs classes (les catégories gardées, la longueur d’un préfixe) et
les seuils des règles candidates. L’objet `deep.stats` le fait pour les nombres par catégorie,
et règle les catégories gardées et les intervalles. L’objet `deep.measures` règle combien de
devises ou d’unités ont leurs propres mesures et combien de nombres sont comptés exactement. Les
objets `deep.residuals` et `deep.duplicates` règlent combien de valeurs sont listées et suivies,
et s’il faut lire la source pour les enregistrements. L’objet `deep.drift` règle combien de
valeurs différentes une colonne peut avoir pour être suivie le long du fichier et combien sont
listées, et `deep.missing` combien de colonnes peut contenir une matrice de valeurs manquantes,
combien de partenaires sont listées et combien de combinaisons sont suivies et listées. L’objet
`deep.copies` règle la mémoire, le disque et les enregistrements que peut utiliser le décompte
des copies de lignes. Les objets `deep.arrays`, `deep.structure`, `deep.texts` et
`deep.sensitive` règlent les longueurs comptées, les ensembles de clés suivis et listés, la
longueur d’un texte et les textes listés, et le plancher sous lequel un masque ou une classe est
regroupé. Voir les
[réglages de la seconde lecture](../reference/configuration.md#réglages-de-la-seconde-lecture).

`bin_strategy: "sample_quantile"` place les bords intérieurs aux quantiles de l’échantillon de
lignes qu’a gardé le scan, ce qui convient à une distribution très asymétrique comme celle de
montants. Les nombres restent ceux du fichier entier. Quand le scan a gardé trop peu de nombres,
les intervalles sont de même largeur et le résultat dit pourquoi. Changer ces réglages ne rend
pas le scan périmé : seuls les histogrammes qui les utilisent sont recalculés.

## Résultats conservés

Chaque résultat est conservé avec une clé formée de ce dont il dépend : le scan, le champ, la
méthode et les réglages qui changent son résultat. Relancez la commande, et le fichier n’est pas
relu :

```text
Scan: scans\customers.scan.json (reused)
Second pass [customers.csv]: every result is already stored, the source is not read again.
Second pass: C:\data\scans\customers.deep.json (2 analyses: 0 computed, 2 reused, unchanged)
```

Si vous changez le nombre d’intervalles, seuls les histogrammes des champs numériques découpés
en intervalles sont recalculés. Si un résultat manque ou a échoué, seul celui-là est calculé. Si
la source, les réglages du scan ou la version de Tabalyst ont changé, le document ne correspond
plus au scan et tout est recalculé ; rien n’est migré.

## Confirmation avant de commencer

La seconde lecture peut être coûteuse sur un très grand fichier. Elle demande une confirmation
avant de commencer quand le temps estimé peut atteindre deux minutes, ou quand la sélection
dépasse ce que Tabalyst choisit de lui-même en mémoire, en cellules ou en processeur. Dans un
terminal, vous répondez à la question ; la réponse par défaut est non.

```console
tabalyst scan huge.csv --deep
tabalyst scan huge.csv --deep --yes
```

`--yes` la lance sans demander. En dehors d’un terminal (un script, un tube, une tâche
planifiée), rien n’est demandé : la commande s’arrête avec le code de sortie `3` et ne lance
rien, sauf si vous passez `--yes`. Le code de sortie `3` suit aussi une réponse négative. Le
scan fait pour planifier la seconde lecture reste conservé. Avec plusieurs fichiers, la question
est posée une seule fois, pour tous.

## Si le fichier a changé ou a disparu

Tabalyst compare la taille du fichier avant de le relire et l’empreinte de ce qu’il a lu à la
fin. Si le fichier n’est pas celui que le scan a lu, les résultats de cette exécution sont
abandonnés et aucun document n’est écrit (un `deep.json` précédent reste tel quel) : la commande
affiche une erreur et se termine avec le code `4`. Scannez de nouveau le fichier pour repartir
de son contenu actuel. Si le fichier ne peut pas être relu, le scan reste valide ; rétablissez
le fichier et relancez la commande. Tabalyst ne copie jamais un fichier dans un fichier
temporaire.

## API Python

```python
import tabalyst

batch = tabalyst.generate_deep(["customers.csv"], confirmed=False)
for done in batch.successes:
    for analysis in done.outcome.document.analyses:
        print(analysis.id, analysis.status)
```

`tabalyst.generate_deep(inputs, confirmed=False)` fait ce que fait la commande et ne pose jamais
de question : quand une confirmation est nécessaire et que `confirmed` est faux, la fonction
lève `tabalyst.ConfirmationRequired` avant de lire quoi que ce soit, avec l’estimation et les
raisons. `tabalyst.prepare_deep(inputs)` scanne les sources ou réutilise les scans et renvoie
les plans avec la confirmation de tout le lot ;
`tabalyst.execute_deep(preparation, confirmed=True)` les exécute.

`tabalyst.run_second_pass(scan, source, plan)` exécute un plan sur une source et renvoie le
document sans l’écrire. `previous=` prend un document conservé dont les résultats sont
réutilisés. Un plan fait pour un autre scan lève `tabalyst.StalePlan` ; un fichier qui a changé
lève `tabalyst.StaleSource` ; un fichier qui ne peut pas être relu lève
`tabalyst.SourceNotReadable`.

## Options

`--deep` accepte les options qui choisissent la façon de lire le fichier et l’emplacement du
scan (`-o`, `-d`, `-f`, `-c`, `--delimiter`, `--encoding`, `--collection`, `--workers`,
`--counters`, `-q`, `-v`, `--no-progress`). Elles s’appliquent à la première lecture ;
`--workers` règle aussi le nombre de processus de la seconde (`--workers 1` garde les deux dans
un seul processus). `--yes` va avec `--deep`. Avec `--plan`, l’option montre le plan sans
l’exécuter.
