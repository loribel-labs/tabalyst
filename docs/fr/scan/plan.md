---
title: "Planifier les analyses"
description: "Ce que montre tabalyst scan --plan, comment le planificateur choisit les analyses sous des limites de mémoire, de cellules et de processeur, quand une exécution demanderait une confirmation, les décisions et les raisons d’un plan, les conseils d’échantillonnage stratifié et le plan d’un échantillon intelligent, et les fonctions Python qui le renvoient."
---

`tabalyst scan --plan` montre quelles autres analyses seraient utiles et possibles pour un
fichier, ce que chacune coûterait et celles auxquelles le scan répond déjà. La commande n’en
exécute aucune et n’écrit rien à côté de la source. Le plan est expérimental pendant la bêta.
Toutes les analyses qu’il propose peuvent être exécutées avec [`tabalyst scan --deep`](deep.md),
et `tabalyst report` exécute de lui-même celles qui sont utiles et peu coûteuses.

```console
tabalyst scan customers.csv --plan
```

Si le scan du fichier que Tabalyst a conservé est à jour (même contenu, mêmes réglages et même
version), seule la planification s’exécute. Sinon, la première lecture s’exécute et son résultat
est conservé, comme avec `tabalyst scan`. Le plan va sur la sortie standard ; les messages vont
sur la sortie d’erreur.

```text
Plan for basic.csv (plan 84f918d7e204, planner 1).
22 candidates: 5 selected, 16 already answered by the scan, 1 left out.

Selected:
  1. temporal_distribution [period_counts]: rows / joined (up to 1.7 KiB, CPU moderate, automatic)
  2. pattern_validation [family_recognizer]: rows / id (up to 2.0 KiB, CPU moderate, automatic)
  3. pattern_validation [family_recognizer]: rows / name (up to 2.0 KiB, CPU moderate, automatic)
  4. pattern_validation [family_recognizer]: rows / amount (up to 2.0 KiB, CPU moderate, automatic)
  5. pattern_validation [family_recognizer]: rows / notes (up to 2.0 KiB, CPU moderate, automatic)

Not applicable:
  1 x the field mixes types, so a typed analysis would be unreliable

A second reading of the source is needed (30 cells, CPU very_low). Memory: 24.0 MiB to 24.0 MiB, about 24.0 MiB.
Estimated time: under a second (a guide from the first pass, not a promise).
Running it would not ask for a confirmation.
```

## Ce que contient le plan

Le planificateur regarde le scan, jamais la source. Pour chaque champ, il considère les analyses
qui le concernent :

| Analyse | Ce qu’elle ajoute |
| --- | --- |
| `exact_frequencies` | Le nombre exact de chaque valeur distincte d’un champ d’au plus 1 000 valeurs (s’exécute avec `--deep`) |
| `numeric_histogram` | La répartition des nombres, avec la médiane et les quantiles exacts quand les entiers ont une petite étendue (s’exécute avec `--deep`) |
| `length_distribution` | Les longueurs du texte (s’exécute avec `--deep`) |
| `exact_distinct` | Le nombre exact de valeurs distinctes d’un champ qui ressemble à un identifiant (s’exécute avec `--deep`) |
| `analytical_distinct` | Le nombre exact de valeurs distinctes d’un champ après `nfc`, `trim` et `collapse_whitespace`, quand le scan a cessé de compter et qu’une de ces étapes a changé une valeur. Déjà donnée quand le scan a gardé sa table, sans objet quand aucune étape n’a changé de valeur. `tabalyst report` la choisit de lui-même pour une colonne d’identifiants (un ID avec une valeur dans chaque enregistrement) ; sinon, elle est demandée ou exécutée avec `--deep` |
| `pattern_validation` | Les formes structurelles comptées sur toutes les occurrences, et pas seulement sur un échantillon des valeurs distinctes (s’exécute avec `--deep`). Ne demande aucune lecture quand le scan contient toutes les valeurs distinctes avec leur nombre exact |
| `temporal_distribution` | Les dates comptées par jour, par mois ou par année, telles qu’elles sont écrites (s’exécute avec `--deep`). Aussi pour une colonne de dates avec heure |
| `datetime_parts` | Les dates par année et mois, par jour de la semaine et par heure, avec les dates ambiguës lues dans chaque ordre, les dates invalides par raison et les dates après une borne que vous donnez. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `numeric_shape` | L’asymétrie, l’aplatissement, les valeurs extrêmes de Tukey et les décimales d’un champ numérique, avec un histogramme logarithmique et un histogramme à effectifs égaux. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `position_drift` | Les enregistrements, les valeurs et les valeurs manquantes de chaque dixième du fichier pour un champ, et ses valeurs par dixième quand il en a peu de différentes. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `missing_matrix` | Pour une colonne à laquelle il manque une valeur, les enregistrements où elle manque en même temps que chaque autre colonne. Une candidate par colonne, un seul décompte pour le jeu de données. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `missing_patterns` | Pour un jeu de données, les enregistrements selon l’ensemble exact des colonnes où il leur manque une valeur. Une candidate pour le jeu de données, nommée `$`, qui partage le décompte de `missing_matrix`. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `date_order` | Pour une paire de colonnes de dates dont l’échantillon montre l’une avant l’autre ou le même jour, les enregistrements où la première date vient après la seconde. Une candidate par paire, qui lit toujours la source. `tabalyst report` la choisit de lui-même |
| `date_delta` | Pour une paire de colonnes de dates, ou de dates avec heure, de même sorte dont l’échantillon montre l’une avant l’autre ou en même temps, la distribution des durées écoulées (`second - first`). Une candidate par paire. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `date_stats` | Pour une colonne de dates et une colonne numérique, le nombre, la somme, la moyenne et la dispersion des nombres par année et mois (ou par année), par jour de la semaine et par heure. Une candidate par paire. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `grouped_temporal_distribution` | Pour une colonne de dates, avec ou sans heure, et une colonne de catégories, les nombres exacts par jour, par mois ou par année et par catégorie, avec l’association du V de Cramér. Une candidate par paire. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `array_profile` | Le nombre de tableaux de chaque longueur pour un champ JSON qui contient des tableaux. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `structure_variants` | Les ensembles de clés qu’ont les objets d’un champ JSON, et les enregistrements eux-mêmes sous le champ `$`. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `character_profile` | La carte exacte des caractères d’un champ de texte. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `text_profile` | Les mots, les lignes et les chiffres des textes d’un champ dont les valeurs atteignent 80 caractères. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `fingerprint_distinct` | Les valeurs distinctes d’un champ dont les valeurs sont trop longues pour l’ensemble exact, distinguées par une empreinte de 128 bits, et les textes trouvés plus d’une fois. Demandée, ou exécutée avec `--deep`, jamais d’elle-même |
| `sensitive_forms` | Les masques des valeurs d’un champ masqué et leurs classes, sans aucune valeur ni aucun nombre sous un plancher. Demandée, ou exécutée avec `--deep`, jamais d’elle-même. `exact_distinct` s’applique aussi à un champ masqué ou caché, sous forme de deux nombres. Les deux sont désactivées tant que `deep.sensitive.enabled` n’est pas réglé |
| `residual_values` | Les valeurs que les formes et les détecteurs laissent de côté, avec leurs nombres exacts, et l’exemple et les valeurs distinctes de chaque forme (s’exécute avec `--deep`). Ne demande aucune lecture quand le scan contient toutes les valeurs distinctes avec leur nombre exact, et ne donne alors aucun enregistrement |
| `duplicate_rows_count` | Le nombre exact de copies en trop de lignes entières d’un fichier CSV à un seul jeu de données, compté avec le moteur de Dedup dans une lecture à part, sans écrire aucun fichier. La candidate s’appelle `duplicate_rows_count:<dataset>:$`. Déjà donnée quand le scan les a comptées exactement ou qu’un compte rendu de Dedup valide les prouve (`copies_proved`), sans objet quand le scan a été réglé pour ne pas les compter. `tabalyst report` la choisit de lui-même pour un petit tableau avec une colonne d’identifiants dont le nombre de valeurs distinctes est connu ; sinon, elle est demandée ou exécutée avec `--deep` |
| `missing_id_copies` | Pour chaque colonne d’identifiants d’un fichier CSV à un seul jeu de données à laquelle il manque une valeur, le nombre exact de copies en trop des lignes qui n’y ont pas de valeur, compté avec le moteur de Dedup dans une lecture à part, sans écrire aucun fichier. La candidate s’appelle `missing_id_copies:<dataset>:$` et ses paramètres `memory_mb`, `disk_mb`, `max_rows` et `columns` (les identifiants des champs et leurs positions à partir de 1, qui font partie de la clé). Sans objet s’il n’y a pas de telle colonne, quand le scan a laissé des enregistrements de côté, ou quand le scan n’a pas compté les copies et qu’aucun compte rendu de Dedup ne les donne. `tabalyst report` la choisit de lui-même à côté d’un nombre exact de copies et d’un nombre exact de valeurs distinctes de la colonne ; sinon, elle est demandée ou exécutée avec `--deep` |
| `duplicates_report` | Les valeurs trouvées plus d’une fois dans une colonne dont presque toutes les valeurs sont différentes, avec leurs nombres (s’exécute avec `--deep`). Aussi les combinaisons répétées de deux colonnes, quand vous les demandez |

Chaque candidate reçoit une décision :

- **selected** (choisie) : demandée, ou assez utile et assez peu coûteuse pour être choisie
  automatiquement. Les analyses choisies partagent une seule lecture de la source.
- **already_satisfied** (déjà donnée) : le scan contient déjà la réponse, par exemple une
  énumération de 17 valeurs dont tous les nombres sont listés. Elle n’est jamais exécutée de
  nouveau, et le plan dit où est la réponse.
- **rejected** (rejetée) : sans objet pour le champ (aucune valeur, un type mélangé, un champ
  sensible dont les valeurs sont retenues, sauf pour les décomptes qui ne contiennent aucune
  valeur, `exact_distinct` et `sensitive_forms`, quand `deep.sensitive.enabled` est réglé), de
  trop peu d’intérêt, ou au-delà du budget de mémoire. Un rejet ne dit jamais que l’analyse est
  impossible.

Un plan ne contient aucune valeur de vos données ni aucune date : le même scan donne le même
plan sur n’importe quel ordinateur, quel que soit le nombre de processus.

## Paires de colonnes

La plupart des analyses concernent une seule colonne. `pearson_correlation` concerne une paire
de colonnes numériques du même jeu de données, et un fichier de 100 colonnes numériques a 4 950
paires : le planificateur ne les liste donc pas toutes. Il note chaque paire des colonnes
éligibles sur les lignes que le scan a échantillonnées, sans lire la source, et liste les
meilleures.

Une paire est une candidate comme une autre, avec `partner` (le second champ) et `exploration`,
ce qu’en dit l’échantillon :

```json
{"id": "pearson_correlation:rows:column_2+column_3",
 "display": "price and cost", "partner": "column_3",
 "exploration": {"scope": "interior_rows", "pairs": 900,
                 "coefficient": 0.987977, "lower": 0.986307,
                 "upper": 0.989444, "score": 0.986307}}
```

`scope` dit quelles lignes ont servi : `interior_rows` (les lignes échantillonnées à l’intérieur
du fichier, pas uniformes sur tout le fichier) ou `all_rows` (un échantillon complet, le fichier
entier). `lower` et `upper` bornent le coefficient à 95 %, et `score` est la borne inférieure de
sa valeur absolue, qui classe les paires et donne l’intérêt (100 fois la note, 45 au moins pour
un choix automatique). Quand la corrélation de rang est active (`deep.pearson.rank_bins`),
l’exploration contient aussi `rank_coefficient`, `rank_lower`, `rank_upper` et `rank_score` pour
le coefficient de Spearman de l’échantillon, et l’intérêt est celui de la plus grande des deux
notes. Les chiffres sont arrondis à six décimales. Une paire sans note, parce que trop peu de
lignes ont les deux nombres ou qu’une colonne ne varie pas, porte une raison (`reason`) à la
place d’un coefficient et n’est listée que si vous l’avez demandée.

Le plan a aussi un membre `relations` qui dit ce qu’a fait l’exploration, pour chaque jeu de
données d’au moins deux colonnes numériques : les lignes utilisées, les colonnes numériques, les
colonnes gardées, celles qui ont été laissées de côté par raison (`constant`, `identifier_like`,
`sensitive_exposure`, `repeated_path`, `not_in_sample`, `too_few_values`, `column_budget`), les
paires possibles, notées et laissées sans définition (par raison), les paires listées et le
travail dépensé (`work`), soit les paires multipliées par les lignes comparées. Un jeu de
données qui n’a pas pu être exploré a `unavailable` : `no_sample`, `sample_reduced` ou
`too_few_rows`.

Le travail de l’exploration est borné comme le reste : `deep.pearson.max_columns` (50) et
`deep.pearson.max_work` (1 000 000 de paires multipliées par des lignes). Au-delà, les colonnes
les moins remplies sont laissées de côté et comptées comme `column_budget`. Le planificateur
liste 20 paires au plus (`max_candidates`) et en choisit 8 au plus de lui-même
(`automatic_pairs`) ; une paire qu’il n’a pas choisie dit `pairs_budget`.

## Tableaux d’une catégorie selon une caractéristique

`category_crosstab` concerne une colonne de peu de valeurs, la catégorie, et une autre colonne,
dont il compte la forme, la longueur, le préfixe ou la valeur (sa **caractéristique**) pour
chaque catégorie. Comme une paire, un tableau est une candidate avec un `partner` (la colonne de
la caractéristique), ici avec la caractéristique dans ses paramètres, et son exploration dit ce
que montre l’échantillon de lignes. L’ordre compte : `column_1>column_2` est la catégorie
`column_1` selon la colonne `column_2`.

```json
{"id": "category_crosstab:rows:column_1>column_2:pattern",
 "display": "region and client_id (pattern)", "partner": "column_2",
 "parameters": {"feature": "pattern", "max_categories": 30, "examples": 3,
                "rule_purity": 90, "rule_support": 30},
 "exploration": {"scope": "interior_rows", "rows": 900, "categories": 12,
                 "classes": 5, "purity": 0.964853, "cramers_v": 0.944099,
                 "score": 0.938529, "stable": true}}
```

`score` est le V de Cramér corrigé du tableau sur l’échantillon, qui classe les tableaux et
donne l’intérêt (100 fois la note, 45 au moins pour un choix automatique) ; `stable` dit si
l’échantillon a les effectifs nécessaires pour s’y fier, et un tableau qui ne les a pas est
quand même listé, puisque le fichier entier peut les avoir. `rows` sont les lignes de
l’échantillon qui ont une catégorie et une valeur à classer. Un tableau sans note, parce qu’une
seule catégorie ou une seule classe a des lignes ou qu’il y en a trop peu, porte une raison
(`reason`) et n’est listé que si vous l’avez demandé. Le plan contient le nombre de classes et
jamais leurs étiquettes : aucune valeur de vos données.

Le membre `relations.tables` du plan dit ce qu’a fait l’exploration pour chaque jeu de données
qui a une colonne pouvant être une catégorie : les lignes utilisées, combien de catégories et de
colonnes elle a gardées, celles qu’elle a laissées de côté par raison (`sensitive_exposure`,
`repeated_path`, `identifier_like`, `near_unique`, `single_value`, `too_many_categories`,
`no_frequencies`, `not_in_sample` et, pour les caractéristiques, `not_text`, `no_pattern`,
`unreadable_pattern`, `few_lengths`, `few_prefixes`, `column_budget`), les tableaux possibles,
notés et laissés sans définition (par raison), les tableaux listés, le travail dépensé (`work`,
les tableaux multipliés par les lignes codées) et `cells`, le plus grand tableau en lignes
multipliées par des classes.

Le travail est borné comme le reste : `deep.crosstab.max_columns` (50) et
`deep.crosstab.max_work` (1 000 000 de tableaux multipliés par des lignes). Le planificateur
liste 20 tableaux au plus (`max_candidates`) et en choisit 8 au plus de lui-même
(`automatic_tables` ; les autres disent `tables_budget`). Parmi les caractéristiques des deux
mêmes colonnes, il ne choisit de lui-même que la meilleure : les autres disent
`redundant_feature`, et une demande ou `--deep` les prend toutes. La caractéristique `value`
croise une catégorie avec une autre catégorie ; de deux colonnes qui pourraient toutes deux être
la catégorie, seule celle qui a le moins de valeurs distinctes (la première du fichier en cas
d’égalité) est l’axe des lignes dans l’exploration, et les caractéristiques dérivées sont
sautées dans le sens inverse pour qu’il ne se rabatte pas sur `length` ou `prefix` ; une demande
peut porter sur l’autre sens.

## Nombres par catégorie

`category_stats` concerne une catégorie et une colonne numérique, dont il décrit les nombres
pour chaque catégorie. C’est une candidate avec un `partner` (la colonne numérique) et sans
caractéristique, et l’ordre compte : `column_1>column_2` est la catégorie `column_1` et le
nombre `column_2`.

```json
{"id": "category_stats:rows:column_1>column_2",
 "display": "type_contrat and prime_annuelle", "partner": "column_2",
 "method": "group_moments",
 "parameters": {"max_categories": 30, "bins": 50, "strategy": "linear"},
 "exploration": {"scope": "interior_rows", "rows": 900, "groups": 6,
                 "eta_squared": 0.35, "epsilon_squared": 0.34, "score": 0.58}}
```

`score` est la racine carrée du rapport de corrélation corrigé de la paire sur l’échantillon (la
part de la variance du nombre qu’expliquent les catégories, corrigée de leur nombre), qui classe
les paires et donne l’intérêt (100 fois la note, 45 au moins pour un choix automatique). `rows`
sont les lignes de l’échantillon qui ont une catégorie et un nombre, et `groups` les catégories
parmi elles (`other` n’y participe pas). Une paire sans note, parce qu’une seule catégorie a des
lignes, qu’il y en a trop peu ou que le nombre ne varie pas, porte une raison (`reason`) et
n’est listée que si vous l’avez demandée.

Le membre `relations.stats` du plan dit ce qu’a fait l’exploration pour chaque jeu de données
qui a une catégorie et un nombre : les lignes utilisées, les catégories et les colonnes
numériques gardées, celles qui ont été laissées de côté par raison (comme pour les tableaux et
les paires), les paires possibles, notées et laissées sans définition (par raison), les paires
listées et le travail dépensé (`work`, les paires multipliées par les lignes). Il est borné par
`deep.stats.max_columns` (50) et `deep.stats.max_work` (1 000 000). Le planificateur liste 20
paires au plus et en choisit 2 au plus de lui-même (`automatic_stats` ; les autres disent
`stats_budget`). De deux colonnes qui pourraient toutes deux être la catégorie, seule celle qui
a le moins de valeurs distinctes est la catégorie dans l’exploration.

## Nombres par partie d’une date

`date_stats` concerne une colonne de dates et une colonne numérique, dont il décrit les nombres
pour chaque année et mois (ou chaque année), jour de la semaine et heure de la date. La date
vient en premier : `column_23>column_26` est la date `column_23` et le nombre `column_26`.

```json
{"id": "date_stats:rows:column_23>column_26",
 "display": "date_debut and prime_annuelle", "partner": "column_26",
 "method": "period_moments",
 "parameters": {"max_months": 600, "granularity": "month", "date_order": ""}}
```

Rien n’est exploré sur l’échantillon : toutes les paires d’une colonne de dates éligible et
d’une colonne numérique éligible sont listées dans l’ordre des colonnes, 40 au plus
(`deep.date_stats.max_candidates`). `granularity` vaut `year` quand l’étendue du scan contient
plus de `max_months` mois. L’intérêt est de 40, sous le seuil automatique, donc
`tabalyst report` n’en choisit aucune de lui-même ; `--deep` les prend toutes. Le membre
`relations.date_stats` du plan donne, pour chaque jeu de données qui a une date et un nombre,
les colonnes de dates et numériques gardées, celles qui ont été laissées de côté par raison, les
paires possibles et les paires listées.

## Durées écoulées et dates par catégorie

`date_delta` partage l’exploration de `date_order` sur l’échantillon de lignes
(`relations.deltas`), pour les paires de colonnes de dates, ou de dates avec heure, de même
sorte, et liste jusqu’à `deep.date_delta.max_candidates` (`20`) paires ordonnées (intérêt de
`40`, jamais choisies automatiquement sauf si vous le configurez).
`grouped_temporal_distribution` note des paires d’une colonne de dates, avec ou sans heure, et
d’une colonne de catégories sur l’échantillon de lignes par le V de Cramér corrigé
(`relations.grouped_temporal`) et liste jusqu’à `deep.grouped_temporal.max_candidates` (`40`, ou
`200` dans `tabalyst insights`, intérêt de `40`).

## Conseils de stratification

```console
tabalyst scan customers.csv --plan --stratify-by province,language --sample-size 1000
```

`--stratify` ajoute au plan des conseils pour
l’[échantillonnage stratifié](../sample/stratified.md), et `--stratify-by` évalue aussi les
strates de plusieurs colonnes ensemble (une liste séparée par des virgules, répétée pour
d’autres combinaisons). L’option ne lit que le scan : la source n’est pas relue, et le conseil
est une recommandation, pas un fait des données. Le conseil ne fait pas partie du choix des
analyses et n’est pas écrit dans le document de la seconde lecture.

Pour chaque colonne, il dit si elle peut être une clé à elle seule et sinon pourquoi : un
identifiant, des valeurs presque uniques, une seule valeur, plus de 50 valeurs distinctes, un
décompte que le scan a cessé de suivre, ou des valeurs que retient l’exposition. Pour une
colonne qui le peut, il donne :

- `strata`, les valeurs distinctes plus une strate pour les valeurs manquantes (une valeur
  manquante est une strate à part entière, comme le fait `tabalyst sample`), avec son
  `strata_basis` : `exact`, `estimate` (le scan n’a fait qu’estimer le nombre) ou `bound` ;
- `smallest_share` et `largest_share`, d’après les fréquences exactes, et
  `size_for_every_stratum`, la plus petite taille de `stratified` : une ligne de chaque strate ;
- avec `--sample-size`, `uncovered_at_size` : les strates au-delà de la taille, que `stratified`
  ne peut pas contenir (il garde une ligne de chaque strate, donc une taille inférieure à leur
  nombre est refusée). `rare_strata` avertit d’une valeur rare ou d’une telle taille.

Pour une combinaison de colonnes, il donne `strata_bound`, le plus grand nombre de combinaisons que permettent les colonnes : le produit de leurs nombres de strates, calculé avec une arithmétique saturante (elle ne déborde jamais ; `saturated` dit que le produit a dépassé 2^63 - 1) et plafonné par le nombre d’enregistrements. Quand un nombre n’est qu’une estimation, le produit s’appelle `estimated_strata`, et la borne utilise à la place le maximum certain de chaque colonne. L’échantillon de lignes donne `observed`, les combinaisons qu’il contient : il en existe au moins autant, ou exactement autant quand l’échantillon contient toutes les lignes (`observed_exact`). `risk` vaut `low`, `moderate` (au-dessus de 1 000 strates), `high` (au-dessus de 10 000) ou `excessive` (au-dessus de 100 000, les états que peut contenir un échantillon, ou saturé). Une borne élevée prouve un risque, pas une explosion : les combinaisons qui existent peuvent être bien moins nombreuses. Pour un risque `high` ou `excessive`, le conseil suggère `reduce_fields`, `set_explicit_limit` (`--max-strata`) et `use_smart`.

## Plan d’un échantillon intelligent

```console
tabalyst scan customers.csv --plan --smart --sample-size 1000
```

`--smart` ajoute au plan celui d’un échantillon intelligent. Un échantillon intelligent vise à
couvrir la diversité et les cas rares d’un fichier, pas à lui ressembler : ses proportions
n’estiment pas la population. Le plan dit ce que viserait l’échantillon et ce qu’il coûterait ;
il lit le scan et le document de la seconde lecture s’il est à jour, jamais la source, et
n’écrit rien. [`tabalyst sample --sample-method smart`](../sample/smart.md) choisit les lignes
d’après ce plan.

Le plan liste des **cibles**, chacune étant une chose qu’il vaut la peine d’avoir dans
l’échantillon, avec un poids (`weight`) et une `obligation` :

| Famille | Cibles |
| --- | --- |
| `low_cardinality` | chaque valeur distincte d’une colonne d’au plus 100 valeurs, et ses cellules manquantes ; avec une seconde lecture à jour, chaque valeur d’une colonne d’au plus 500 valeurs que la seconde lecture a comptée exactement |
| `structured_string` | chaque forme déduite et les valeurs qu’aucune forme ne prend (la seconde lecture les compte sur toutes les occurrences), la plus courte et la plus grande longueur |
| `numeric` | le minimum, le maximum, zéro, chaque signe quand les deux existent, dix intervalles de même largeur |
| `date` | la première et la dernière date, chaque format quand il y en a plusieurs, chaque année |
| `quality` | chaque anomalie possible ou problème confirmé du scan qu’une ligne peut montrer, les lignes qui répètent une ligne précédente, les cellules vides de chaque colonne qui en a et pour laquelle il n’y a pas encore de cible, les cellules qu’un retrait ou une réduction des espaces a changées, les chaînes dont la longueur n’est pas la longueur habituelle, un groupe de variantes d’une même valeur (`Montreal`, `MONTREAL`) par groupe, les caractères que personne n’attend dans une colonne (caractères de contrôle, sauts de ligne, tabulations, espaces insécables, caractères invisibles, caractère de remplacement, caractères non ASCII dans une colonne qui en a dans au plus 5 % de ses chaînes), les valeurs qu’une colonne de texte ne contient qu’une fois et, avec une seconde lecture à jour, chaque valeur qu’un détecteur lit comme invalide ou ne reconnaît pas (une adresse avec une espace à l’intérieur, un symbole de devise dans une colonne de nombres) |
| `relations` | les exceptions à un [tableau d’une catégorie selon une caractéristique](#tableaux-dune-catégorie-selon-une-caractéristique), quand la seconde lecture l’a calculé |

Une cible nomme ce qu’elle représente par une référence au scan et ne contient jamais une valeur
de vos données. Une cible rare pèse plus qu’une cible fréquente, jusqu’à un plafond ; une cible
dont la fréquence est inconnue a un poids neutre, et sa `frequency` vaut `unknown`. Une cible
est `mandatory` quand le plan peut la promettre : les valeurs d’une colonne dont la table des
valeurs est complète, et les problèmes confirmés. Les autres sont `optional`. Une cible que
l’échantillon ne sait pas encore reconnaître dit `not_evaluable` et pourquoi (aucune règle du
scan n’est dans ce cas aujourd’hui). Une ligne en double est une seule cible pour tout le
fichier, couverte par n’importe quelle ligne qui répète une ligne précédente : un échantillon
garde au moins une telle ligne, pas une par groupe de copies.

Chaque colonne a un catalogue qui dit ce que promettent les cibles. `catalog_complete` : chaque
valeur que la colonne peut prendre a une cible. `known_values_only` : seules les valeurs que le
scan a vues en ont une, et aucune valeur en dehors d’elles n’est promise (le scan a cessé de
suivre les valeurs distinctes de cette colonne). Une colonne qui a trop de valeurs, une seule
valeur ou des valeurs que retient l’exposition n’a aucune cible, et la raison est donnée. Le
plan couvre ses cibles, pas tous les phénomènes des données.

Le plan donne aussi :

- `size` : les lignes demandées, le nombre de cibles obligatoires (une ligne chacune suffit, et
  des lignes qui couvrent plusieurs cibles en demandent moins) et la taille au-delà de laquelle
  seule la réserve grandit ;
- `reserve` : la part des lignes (20 % par défaut) gardée pour des lignes ordinaires. Elle cède
  la place aux cibles obligatoires ;
- `candidates` : les lignes que la sélection garderait en mémoire, quelques-unes par cible, et
  si elles tiennent dans le budget ;
- `passes` : les lectures de la source d’ici à l’échantillon, chacune avec sa raison. Un
  échantillon intelligent lit la source une fois de plus pour choisir ses lignes. Une seconde
  lecture demandée avant lui, avec `--deep`, est une lecture à part, annoncée avec ce qu’elle
  ajouterait : l’échantillon ne la lance pas de lui-même. Un document de seconde lecture
  conservé et à jour est utilisé et n’ajoute aucune lecture.

Les poids et les limites sont les [réglages `smart`](../reference/configuration.md#réglages-de-léchantillon-intelligent).

## Mémoire et coût

Chaque analyse indique la mémoire dont elle a besoin dans trois cas : au moins ce que prouve
déjà le scan, la taille probable, et un maximum ferme tiré des nombres du scan. Le budget est
débité du maximum, donc une sélection ne le dépasse jamais. La mémoire que plusieurs analyses
partagent est comptée une seule fois, et la lecture de la source aussi, quel que soit le nombre
d’analyses. Ces chiffres mesurent les structures de données des analyses, pas tout le processus.
Ils viennent de mesures des structures qu’utilise Tabalyst : un ensemble d’un million
d’identifiants de 12 caractères est ainsi compté pour environ 133 Mo, ce qui explique qu’un plan
automatique laisse de côté de tels décomptes exacts.

Chaque analyse et la lecture reçoivent aussi une classe de processeur, `very_low`, `low`,
`moderate` ou `high`, d’après le travail qu’elles ajoutent à chaque cellule. Les classes sont
mesurées sur la seconde lecture, lecture de chaque cellule comprise. Un compteur d’entiers ou un
intervalle coûte environ 1 microseconde par cellule, autant que la première lecture y passe, ce
qui explique que les deux soient `moderate` ; il en va de même d’une validation de formes
(environ 1,3 microseconde, et un peu plus pour chaque facette des formes qu’elle compte, rien
pour le nombre de formes) et d’un décompte de dates par période (environ 1,6 microseconde). Une
paire de colonnes numériques coûte environ 1,5 microseconde par cellule de ses deux colonnes,
donc `moderate` aussi ; une colonne que partagent plusieurs paires n’est lue qu’une fois. Un
tableau coûte de 0,3 à 0,6 microseconde par cellule de ses deux colonnes, selon sa
caractéristique, ce qui est `low`, et une colonne n’est convertie qu’une fois pour tous les
tableaux qui l’utilisent.

## Automatique, demandée et forcée

Ce que le planificateur choisit de lui-même reste dans des limites qui le gardent peu coûteux :

| Limite | Choix automatique | Demandée ou forcée |
| --- | --- | --- |
| Mémoire (maximum ferme) | 128 Mio | 512 Mio, jamais dépassés |
| Cellules de la lecture | 100 millions | aucune limite |
| Classe de processeur | `moderate` au plus | aucune limite |
| Intérêt attendu | 45 sur 100 au moins | ne fait qu’ordonner les analyses |

Les limites comptent la mémoire en octets et le travail en cellules, jamais un temps mesuré,
donc le même scan donne le même plan sur n’importe quel ordinateur.

`--deep` planifie la seconde lecture comme si elle était forcée : toutes les analyses qui
s’appliquent et qui tiennent dans le budget de 512 Mio, quelles que soient les limites
automatiques.

```console
tabalyst scan customers.csv --plan --deep
```

Les analyses choisies disent alors `forced` au lieu d’`automatic`. `tabalyst scan --deep` sans
`--plan` [exécute la seconde lecture](deep.md) avec elles.

## Temps estimé et confirmation

Quand une seconde lecture est nécessaire, le texte du plan se termine par un temps estimé, sous
forme de fourchette, d’après le temps qu’a mis la première lecture à lire le fichier :

```text
Estimated time: 4 s to 9 s (a guide from the first pass, not a promise).
Running it would ask for a confirmation first: its memory is above what an automatic choice may take.
```

L’estimation est indicative : la compression, le cache du disque et la largeur des
enregistrements la changent. Elle ne fait pas partie du plan, qui reste le même d’un ordinateur
à l’autre. Une exécution demanderait une confirmation avant de commencer quand la sélection
dépasse une limite automatique, parce qu’elle a été demandée ou forcée, ou quand la borne haute
de l’estimation atteint deux minutes. Ce que le planificateur choisit de lui-même ne demande
jamais rien. Avec plusieurs fichiers, le texte se termine par une ligne pour tous : les temps
s’additionnent et la mémoire est la plus grande.

## Options

`--plan` accepte les options qui choisissent la façon de lire le fichier (`-c`, `--delimiter`,
`--encoding`, `--collection`, `--workers`, `-q`, `--no-progress`). Elle refuse `-o`, `-d`,
`--force` et `--counters`, qui écrivent. `--deep` montre le plan forcé avec `--plan`, et exécute
la seconde lecture sans elle.

## API Python

```python
import tabalyst

plan = tabalyst.plan_document("customers.scan.json")
for candidate in plan.candidates:
    print(candidate.id, candidate.selection.state)

scan = tabalyst.scan("customers.csv")
plan = tabalyst.plan_analyses(
    scan,
    requests=[tabalyst.AnalysisRequest("numeric_histogram", field="age")],
)
print(plan.summary.second_pass_required)
```

`tabalyst.plan_analyses(scan)` planifie à partir d’un résultat de scan en mémoire.
`tabalyst.plan_document(path)` planifie à partir d’un document de scan ; un rapport est refusé,
parce qu’il garde moins de valeurs d’échantillon que son scan. `requests` nomme les analyses à
choisir en premier, et `automatic=False` ne choisit rien d’autre. Une demande de paire nomme les
deux colonnes, `tabalyst.AnalysisRequest("pearson_correlation", field="price", partner="cost")`,
et fonctionne pour une paire que l’échantillon n’a pas montrée ; avec `field` seul, elle demande
les paires listées qui utilisent la colonne. Une demande des valeurs répétées d’une combinaison
nomme les deux colonnes,
`tabalyst.AnalysisRequest("duplicates_report", field="client", partner="year")` ; elle n’est
jamais proposée d’elle-même. Une demande de tableau nomme la catégorie, la colonne et la
caractéristique, `tabalyst.AnalysisRequest("category_crosstab", field="region",
partner="client_id", feature="pattern")` ; sans `feature`, elle demande toutes les
caractéristiques. Elle peut porter `rules=[("east", "basic")]`, des règles à vérifier contre le
tableau (l’étiquette d’une catégorie et celle de la classe que ses lignes devraient prendre), et
a alors besoin des trois noms. Une demande sur une analyse, un jeu de données ou un champ
inconnu lève `tabalyst.ConfigurationError`.
`stratify=tabalyst.Stratify(combinations=[("province", "language")], sample_size=1000)` ajoute
les [conseils de stratification](#conseils-de-stratification) dans `plan.stratification` ; sans lui,
le plan n’a pas ce membre. `tabalyst.plan_sampling(scan, size=1000)` renvoie le
[plan d’un échantillon intelligent](#plan-dun-échantillon-intelligent) d’un résultat de scan ; `deep=` donne le
résultat de la seconde lecture qu’il peut utiliser, et `dataset=` nomme le jeu de données d’un
scan qui en a plusieurs. `tabalyst.generate_plans(inputs, smart=tabalyst.Smart(size=1000))` le
donne comme `sampling` dans chaque réussite. `tabalyst.generate_plans(inputs)` planifie
plusieurs sources, comme le fait la commande ; `forced=True` planifie une seconde lecture
forcée, et le résultat dit si exécuter les plans ensemble demanderait une confirmation
(`requires_confirmation`). `plan.model_dump(mode="json")` donne le plan en JSON.

`tabalyst.plan_second_pass(scan)` renvoie le plan avec son temps estimé et dit si l’exécuter
demande une confirmation. La fonction ne demande jamais rien et n’exécute rien :

```python
second = tabalyst.plan_second_pass(scan, forced=True)
print(second.estimate)
print(second.requires_confirmation, second.confirmation.reasons)
```

Les raisons sont `memory_over_automatic`, `cells_over_automatic`, `cpu_over_automatic` et
`time_over_threshold`. Le nombre d’intervalles d’un histogramme vient des réglages `deep` d’un
[fichier de configuration](../reference/configuration.md#réglages-de-la-seconde-lecture) ;
`plan_second_pass(scan, deep=tabalyst.DeepSettings(bins=50))` les prend explicitement.
L’exécution d’un plan est décrite dans [la seconde lecture](deep.md#api-python).
