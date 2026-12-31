---
title: "Journal des modifications du profil JSON"
description: "Version actuelle du format et révisions du profil JSON écrit par tabalyst report."
---

Le profil JSON qu’écrit `tabalyst report` identifie son contrat expérimental par ces champs :

```json
{
  "format": "tabalyst.report",
  "format_version": "0.2.0",
  "format_revision": 13
}
```

`format` identifie la sorte de document : un rapport est un
[document de scan](../scan/format.md) avec un bloc `report`. `format_version` nomme la famille
de compatibilité. `format_revision` augmente à chaque changement significatif de structure ou de
sens dans cette famille. L’apparence, la documentation, les gains de performance et les
corrections qui respectent le contrat JSON ne la changent pas. Les révisions de la bêta peuvent
être incompatibles ; aucune migration automatique n’est fournie.

## Version 0.2.0, révision 1 (2026-10-06)

C’est le point de départ du [profil JSON](json-profile.md) actuel. Il décrit le profil de
rapport existant, avec les sources CSV, JSON, JSONL et Excel, les réglages effectifs, les
résumés des jeux de données, l’analyse des colonnes, la normalisation, les détecteurs, les
points à vérifier, les aperçus d’enregistrements, les limites et la structure du JSON.

## Version 0.2.0, révision 2 (2026-10-10)

Le profil devient un surensemble du document de scan : il a `format: "tabalyst.report"` et
contient la base du scan aux mêmes chemins (`engine`, `status`, `run`, `source`, `config`,
`config_sha256`, `scope`, `datasets`, `diagnostics`), plus un bloc `report`.

- Les données propres au rapport passent sous `report` : `generated_at`, `processing_seconds`,
  les réglages de présentation (`report.config`, avec seulement `string_analysis` et
  `value_examples`, l’objet `report` des fichiers de configuration ; le `config` de la racine
  est la configuration du scan), `base_scan` (l’identité de la base) et les projections
  (`report.datasets`, avec le résumé, les colonnes et la structure de chaque jeu de données).
  Les `datasets` de la racine sont ceux du scan.
- `source` est celle du scan : `filename` devient `name`, `delimiter` est `source.csv.delimiter`
  (`csv` vaut `null` pour les autres sources).
- Les copies de faits du scan dans les colonnes sont retirées : `scan_details`, `numeric`,
  `string_profile` et `date_profile`. Ils se lisent dans les champs de la base.
- Les échantillons de la base sont réduits et déclarent `kept` et `of`. Le nombre de valeurs que
  le rapport garde par colonne est un réglage de présentation,
  `report.config.value_examples.kept_per_column` (1 à 1 000, 100 par défaut).
- Un rapport contient le membre facultatif `derived` de son scan, les
  [formes déduites](../scan/format.md#formes-déduites), tel quel : les échantillons réduits ne
  permettent pas de les recalculer.
- Un rapport contient le membre facultatif `observations` de son scan, les
  [observations et limites](../scan/format.md#observations-et-limites), tel quel.
- Le rapport lit ses constats dans la base au lieu de conserver les siens :
  `report.datasets[].issues`, `preview` et `limits`, `columns[].with_issues` et
  `summary.with_issues_column_count` sont retirés. Une colonne a des anomalies de qualité quand
  une observation sur son champ est un problème confirmé ou une anomalie possible ; une
  remarque, comme des valeurs manquantes, n’en est pas une (voir
  [Constats](json-profile.md#constats)).
- Les lignes que montre le rapport sont celles de `records.sample` de la base, réduites : les
  premières, celles de l’intérieur de plus petite priorité et les dernières, comme le demande le
  nouveau réglage de présentation `report.config.row_sample` (`start`, `middle`, `end`, 10
  chacun par défaut). `kept` et `of` disent ce qui a été gardé.
- Un rapport contient un membre facultatif `analyses`,
  [ce qu’a fait sa seconde lecture](json-profile.md#analyses) : qui l’a décidée, son issue, et
  le document de la seconde lecture avec son plan et ses résultats. Le rapport HTML ajoute la
  section Seconde lecture, les occurrences validées de chaque forme, les dates par période, et
  le nombre exact de valeurs distinctes et la médiane qu’une limite du scan avait arrêtés. Le
  document de la seconde lecture dans `analyses` contient aussi la corrélation des paires de
  colonnes numériques (`partner` sur une analyse, le résultat `pearson`, `relations` et
  `exploration` dans le plan) et les tableaux d’une catégorie selon une caractéristique (le
  résultat `crosstab`, `relations.tables`, le domaine `mixed`). Le rapport HTML montre les deux
  dans une section Relations avant la section Seconde lecture.
- Le rapport HTML ajoute les sections Observations et Formes, qualifie chaque nombre d’exact,
  estimé, tiré d’un échantillon, « au moins » ou non calculé, et écrit les entiers avec tous
  leurs chiffres (voir [Grands entiers](json-profile.md#grands-entiers)).

## Version 0.2.0, révision 3

Le rapport suit la base du scan à la révision 3 (voir le
[Journal des modifications du format du scan](../scan/format-changelog.md)) :
`numeric.coverage`, le refus de `numeric` pour les codes, l’observation `minority_length` et les
nombres ambigus lus dans la convention que prouve leur colonne, que les statistiques numériques
du rapport comprennent maintenant. Le rapport n’ajoute aucun membre propre. Le document de la
seconde lecture dans `analyses` est à la [révision 2](../scan/deep-format.md#journal-des-modifications) : il
peut contenir les nombres des montants, pourcentages et quantités avec une unité (le résultat
`measures`), que la section Seconde lecture résume en une ligne, les valeurs que les formes et
les détecteurs laissent de côté (`residual_values`) et les valeurs répétées des identifiants et
des clés (`duplicates`, `duplicates_limited`), la droite et la corrélation de rang d’une paire
(`slope`, `intercept`, `rank`), et les tableaux d’une catégorie selon les valeurs d’une autre
colonne avec les règles que vous avez données (`provided_rules`), les nombres d’une colonne
décrits par catégorie (`category_stats` : nombre, extrêmes, moyenne, dispersion et histogramme
de chaque catégorie, et la part de la variance qu’expliquent les catégories), la distribution
des nombres (`numeric_shape` : asymétrie, aplatissement, valeurs extrêmes de Tukey, décimales)
et les parties des dates (`datetime_parts` : année et mois, jour de la semaine, heure, dates
ambiguës selon chaque lecture), la dérive d’une colonne le long du fichier (`position_drift` :
les enregistrements, les valeurs et les valeurs manquantes de chaque dixième du fichier) et les
colonnes manquantes ensemble (`missing_matrix`), les longueurs des tableaux et les ensembles de
clés d’un fichier JSON (`array_profile`, `structure_variants`), les mots, lignes et chiffres des
textes longs et leurs empreintes de 128 bits (`text_profile`, `fingerprint_distinct`), les
masques et les classes d’une colonne masquée (`sensitive_forms`), qui n’en contiennent aucune
valeur, et le nombre de valeurs distinctes d’une colonne masquée ou cachée.

## Version 0.2.0, révision 4 (Tabalyst 0.7.0)

Les quatre bornes de longueur qui nommaient les classes de l’analyse des textes
(`very_short_max_length`, `short_max_length`, `medium_max_length`, `long_max_length`) ne sont
plus dans `report.string_analysis` : ce sont les réglages du scan `scan.classification`, et le
rapport lit les bornes consignées dans le scan qu’il présente. La base du scan contient une
`classification` pour chaque champ (voir le journal du scan). Chaque colonne du rapport contient
sa `classification`, celle du champ du scan précisée par la seconde lecture : un `identifier/id`
dont le scan n’a pas pu terminer le nombre de valeurs distinctes devient `identifier/unique_id`
quand `exact_distinct` le prouve, et une seconde lecture absente, périmée ou incomplète ne
change rien. Elle remplace `columns[].semantic_type`. `summary.semantic_type_counts` et
`summary.semantic_type_percents` sont remplacés par `summary.type_family_counts`,
`summary.type_family_percents`, `summary.type_counts` et `summary.type_percents`, avec les clés
`family` et `family/type`. `inferred_type` et ses nombres restent. Le tableau des colonnes et la
carte des types de colonnes du rapport HTML montrent la classification à la place de
l’interprétation principale. `length_distribution_max_length` ne peut pas dépasser
`scan.classification.medium_max_length`.

Chaque colonne du rapport contient un `summary` et chaque jeu de données un `table` : les
constats (valeurs manquantes, erreurs et points à vérifier avec leurs états d’évaluation), les
faits de la vue d’ensemble, les détails, les preuves derrière les points à vérifier
(`finding_details` : les variantes de graphie, les formats des dates ambiguës, les formes
minoritaires, les longueurs minoritaires, les espaces et les types mélangés ; les exemples des
longueurs et des espaces viennent des cas du scan, avec `examples_from` `cases`, un indicateur
`complete` par longueur et les cellules exactes par sorte d’espace dans `whitespace.kinds`), les
signaux et les nombres de qualité, construits une seule fois avec le document et déjà passés par
l’exposition. Ils contiennent des codes et des nombres ; le HTML en tire ses mots au moment de
l’affichage, sans rien calculer. Les valeurs d’une colonne sont dans `summary.values`
(`selection`, `sampled_distinct_count`, `examples`, `values` et `cut`), passées par
l’exposition : une colonne exposée comme `mask` ou `hide` n’a aucune valeur brute dans sa
projection. `columns[].examples` et `columns[].value_profile` ne sont plus écrits. L’`overview`
d’une colonne contient ses `kind`, `type`, `facts` et `notes` (`partial_scope`,
`ambiguous_left_out`), pas la phrase.

Le plan de `analyses.deep` ne liste, pour chaque candidate, que `id`, `analyzer`, `dataset`,
`field`, `display`, `partner`, `applicability` et `selection`. Les `method`, `parameters`,
`outputs`, `utility`, `costs`, `execution`, `exploration` et `analyzer_version` d’une candidate
restent dans le document de la seconde lecture écrit à côté du scan, qui garde tout le plan.

Le rapport contient le nouveau résultat `date_order` de la seconde lecture sous `analyses` (les
enregistrements où la première date d’une paire de colonnes vient après la seconde). Le rapport
suit la base du scan à la révision 4 (voir le
[Journal des modifications du format du scan](../scan/format-changelog.md)) : l’éligibilité de
chaque champ pour les formes déduites et le profil des caractères de ses textes
(`string_characteristics`). Une page de colonne dit pourquoi une colonne n’a pas de forme, avec
la raison de son éligibilité, et liste les caractères du profil. Les formes déduites sont les
familles et les formes de la grammaire 2 (voir le journal du scan) ; la page liste les formes
d’une colonne. Les formes portent des nœuds de contenu (les premiers ou les derniers caractères
d’un élément, un élément entier) avec leur gain, et des tableaux de contenu, comme le dit le
journal du scan. Le résultat `pattern_counts` de la seconde lecture, que le rapport contient
sous `analyses`, suit aussi la hiérarchie (révision 3 du
[format de la seconde lecture](../scan/deep-format.md)) : familles, formes et nœuds avec leurs
occurrences, leurs valeurs distinctes et leurs tableaux. Le rapport n’ajoute aucun membre
propre, mais il contient la carte des caractères (`derived.characters`) et le résultat
`character_profile` de la seconde lecture, et la page de colonne les dessine. La page HTML d’une
colonne présente la hiérarchie (familles, formes, nœuds en retrait et tableaux, lisibles sans
JavaScript) et le tableau du jeu de données nomme la famille de chaque forme ; rien ne change
dans le JSON. Le rapport contient les `keys` des détecteurs `email`, `phone` et `postal_code`
(voir le journal du scan) dans les `details` du détecteur ; la page de colonne ne les dessine
pas encore.

Les signaux et les nombres de qualité du `table` d’un jeu de données gagnent ce que lit la vue
d’ensemble du rapport HTML. Un signal contient `population` : ce sur quoi porte sa somme, les
valeurs que chaque colonne couverte par le contrôle lui a offertes, et `null` quand une colonne
avec le constat n’a pas de population (groupes de variantes de graphie). Un constat d’une
colonne de qualité (`table.quality`) contient son `cls` (`error` ou `issue`) et son `percent`
(la part de sa population, `null` sans population), pour que les chiffres de chaque classe
soient comptés sans la deviner d’après le code. Le rapport montre jusqu’à huit signaux au lieu
de six.

## Version 0.2.0, révision 5

Chaque colonne au rôle d’identifiant (`identifier/id` ou `identifier/unique_id`, hors d’un
tableau JSON) reçoit `summary.identifier_uniqueness`, construit avec le résumé et `null` pour
toute autre colonne. Il sépare les répétitions de l’ID qu’expliquent des copies exactes de
lignes entières de celles qui restent entre des enregistrements distincts. Il ne contient que
des codes et des entiers exacts, jamais une phrase ni une valeur d’ID :

- `rule_version`, `status` (`complete`, `limited`, `not_assessed`, `failed`), `interpretation`
  (`raw_unique`, `unique_after_row_deduplication`, `unique_among_present_ids`,
  `repeated_between_distinct_records`, `not_assessed`) et `reason`, un code stable qui dit
  pourquoi une conclusion manque ou est refusée ;
- `scope` : le jeu de données, les enregistrements (`source_records`), les enregistrements
  distincts, les valeurs d’ID et les positions manquantes, le domaine des valeurs, la
  `row_identity` (`full_decoded_csv_row_v1` pour un CSV, `scan_record_v1` pour les autres
  sources) et si la portée est `complete` ;
- `raw`, `after_row_deduplication` : `unique`, `id_distinct` et `id_redundant`, avec `null` pour
  ce qui n’est pas connu ;
- `explanation` : `duplicate_row_extra_copies`, `id_repetitions_explained` et
  `id_repetitions_residual` et, pour une colonne avec des valeurs manquantes dont les copies ont
  été comptées, `duplicate_row_extra_copies_without_id` (le membre est absent sinon) ;
- `evidence` : d’où viennent le nombre de valeurs distinctes et les copies en trop (le scan, la
  seconde lecture, dont `duplicate_rows_count` compte les copies avec le moteur de Dedup et
  apparaît comme la source `deep.duplicate_rows_count`, ou un compte rendu de Dedup, avec son
  nom de fichier, sa révision et son origine ; les ID distincts viennent du scan, de la seconde
  lecture qui compte les valeurs d’origine (`deep.exact_distinct`) ou de la seconde lecture qui
  les compte après `nfc`, `trim` et `collapse_whitespace` (`deep.analytical_distinct`)), le
  SHA-256 de la source, les preuves lues et refusées (`rejected`) et, quand deux sources exactes
  se contredisent, le `conflict` (des `duplicate_rows` ou de l’`id_cardinality`). Une colonne
  avec des valeurs manquantes a aussi `missing_id_copies` (`source` `deep.missing_id_copies`,
  `accuracy`, `identity`), absent sinon.

Avec des ID manquants (`reason` `missing_ids`), l’objet reste `limited` et aucun `unique` ne
vaut jamais `true` : un enregistrement sans ID reste parmi les lignes distinctes. Quand la
seconde lecture a compté les copies des lignes sans ID (`missing_id_copies`) et que le total des
copies est exact, les chiffres sont donnés : `id_repetitions_explained` vaut `E - E_missing`
(les copies des lignes qui ont un ID), `id_repetitions_residual` vaut `P - (E - E_missing) - D`,
`raw` contient `D` et `P - D`, et l’interprétation est `repeated_between_distinct_records`
(`after_row_deduplication.unique` vaut alors `false`) ou `unique_among_present_ids` ; avec moins
de deux lignes distinctes qui ont un ID, elle reste `not_assessed`. Sans ce nombre, rien n’est
soustrait et tous les chiffres restent `null`.

- `near_unique`, `null` sauf quand l’interprétation est `repeated_between_distinct_records` et
  qu’aucun ID ne manque : une lecture indicative des répétitions résiduelles, jamais une
  garantie et jamais un rôle. Il contient `model_version`, `signal` (`near_unique`,
  `not_near_unique`, ou `population_too_small` sous 100 lignes distinctes),
  `residual_repetitions` (`R_residual`), `distinct_records` (`U`), `tolerance` et
  `limiting_bound` (`relative`, `root` ou `cap`, le terme du modèle qui fixe la tolérance). La
  tolérance est `min(U // 100, isqrt(U), 1000)` : jusque-là, les répétitions sont `near_unique`.
  Les constantes sont provisoires et en changer une augmente `model_version`.

`identifier.repetition` ne change pas : il continue de compter les répétitions brutes. Les
copies en trop viennent du nombre d’enregistrements en double du scan, ou d’un compte rendu de
[Dedup](../dedup/index.md) valide donné avec `--dedup-report` (le réglage `report.dedup_report`)
ou trouvé à côté d’une source CSV sous le nom `<name>.dedup.json`, ou de la seconde lecture, qui
les compte d’elle-même pour un petit tableau CSV avec une colonne d’identifiants (ou quand elle
a été forcée avec `--deep`) et que le scan ne pouvait que les borner. Un compte rendu de Dedup
valide évite ce décompte. Le rapport ne lance jamais Dedup et ne relit la source que par cette
seconde lecture.

## Version 0.2.0, révision 6

Le rapport contient le nouveau résultat `missing_patterns` de la seconde lecture sous `analyses`
(révision 5 du [format de la seconde lecture](../scan/deep-format.md)) : pour un jeu de données,
sous le champ `$`, les enregistrements selon l’ensemble exact des colonnes où il leur manque une
valeur, avec les enregistrements qui ont toutes leurs valeurs, les combinaisons listées et les
enregistrements laissés de côté. Les réglages de la seconde lecture dans
`analyses.deep.settings.missing` gagnent `max_patterns` et `max_patterns_listed`.

## Version 0.2.0, révision 7

Le rapport contient le nouveau résultat `date_stats` de la seconde lecture sous `analyses`
(révision 6 du [format de la seconde lecture](../scan/deep-format.md)) : pour une colonne de
dates et une colonne numérique, le nombre, les extrêmes, la somme, la moyenne, la dispersion et
les signes des nombres par année et mois (ou par année), par jour de la semaine et par heure,
avec les lignes laissées de côté. Les réglages de la seconde lecture dans
`analyses.deep.settings` gagnent `date_stats` (`max_candidates`, `max_months`,
`automatic_pairs`) et `stats.list_unassociated`, et le plan gagne `relations.date_stats`. Un
résultat `category_stats` d’une catégorie numérique a un groupe pour chacune de ses valeurs,
jusqu’à `deep.stats.max_distinct`, au lieu de ses 30 valeurs les plus fréquentes et de `other`.

## Version 0.2.0, révision 8

Chaque projection de jeu de données dans `report.datasets[]` gagne `relations`
(`DatasetRelations`), qui contient les déductions mathématiques déterministes tirées de
`analyses.deep` (`category_crosstab` et `pearson_correlation`) et des réglages d’exposition des
colonnes (`mask`/`hide`) quand `build_profile` / `attach_summaries` s’exécute :

- `status` (`complete`, `empty`, `unavailable`), `available` (`bool`) et les compteurs de
  `summary` (`equivalence_class_count`, `categorical_count`, `primary_count`, `secondary_count`,
  `correlation_count`, `primary_correlation_count`, `withheld_count`) ;
- `equivalence_classes` : les composantes connexes des bijections exactes de valeurs `1-1` (`0`
  exception, `purity_forward == 1.0`, `purity_reverse == 1.0`, axes non vides >= 2, axes `other`
  vides), avec un `canonical_column_id` déterministe, des `member_column_ids` ordonnés, la
  `cardinality` et les `relation_ids` ;
- `categorical` : des tableaux de contingence préparés (`classes`, `rows` avec la `share` de
  chaque cellule, `dominant`, `exception`, `exceptions`, `rules`, `provided_rules`), des
  métriques exactes (`baseline`, `purity_forward`, `purity_reverse`,
  `lift = purity_forward - baseline`, `cramers_v`, `corrected_cramers_v`, `stable`, `low_share`,
  `strength_code`, `low_signal`), la sorte de relation (`equivalence`, `functional_dependency`,
  `near_functional`, `association`), les liens de redondance du graphe (`redundant_feature_of`,
  `mirror_of`, `equivalent_via`, `transitive_via`) et le `tier` (`primary` | `secondary`) avec
  les codes fermés de `tier_reasons` (`redundant_feature`, `redundant_mirror`,
  `equivalent_member`, `transitive_relation`, `low_lift`, `unstable_no_rule`,
  `undefined_score`), sans aucune phrase libre ;
- `correlations` : les paires `pearson_correlation` terminées avec `strength_code`, `low_signal`
  et `tier` (`primary` | `secondary`) ;
- `exploration` : les nombres structurés de l’exploration du planificateur (`tables`, `pairs`)
  pour le jeu de données.

Toute analyse qui concerne une colonne dont `exposure` vaut `mask` ou `hide` est omise de
`equivalence_classes`, `categorical` et `correlations` et comptée dans `summary.withheld_count`.
La section HTML **Relations** lit directement `report.datasets[].relations` sans
recalculer les notes ni les groupes, et n’apparaît pas pour les profils de la révision `7` ou
d’une révision antérieure.

## Version 0.2.0, révision 9

Chaque projection de jeu de données dans `report.datasets[]` gagne `insights_summary`
(`DatasetInsightsSummary`), qui contient des notes d’intérêt déterministes, un classement global
et le choix des cartes mises en avant, tirés de `analyses.deep` et des réglages d’exposition des
colonnes (`mask`/`hide`) quand `build_profile` / `attach_summaries` s’exécute :

- `status` (`complete`, `empty`, `unavailable`), `available` (`bool`), `max_featured` (`5`),
  `max_featured_per_family` (`2`) et les compteurs de `summary` (`total_cards`, `dataset_cards`,
  `column_cards`, `featured_cards`, `families_count`, `columns_covered`, `withheld_count`,
  `by_family` avec `family`, `count`, `featured_count` et `max_salience`) ;
- `dataset_items` : les éléments qui portent sur le jeu de données (`missing`, `structure` de la
  racine), ordonnés par `FAMILY_ORDER` et `card_id` (`rank = 0`, `featured = true`) ;
- `column_items` : les éléments qui portent sur des colonnes (`scope = "both"`), triés de façon
  déterministe par `(-salience, family_order, min_column_position, card_id)` avec `rank = 1..N`
  et `featured` plafonné à `max_featured` (`5`) au total et à `max_featured_per_family` (`2`)
  par famille ;
- des codes fermés lisibles par un programme : `metric_code` (`missing_record_share`,
  `variant_share`, `epsilon_squared`, `eta_squared`, `undefined`, `cramers_v`, `outlier_share`,
  `residual_share`, `redundant_share`, `unparsed_or_mixed_share`, `invalid_or_ambiguous_share`,
  `multiline_or_digit_share`, `mask_diversity`, `array_variation`), `metric_value`, une
  `salience` normalisée dans `[0.0, 1.0]`, `accuracy`, `count`, `secondary_count` et
  `withheld_exposure`, sans aucune phrase en langage naturel.

Les règles d’exposition (`mask`/`hide`) sont celles de `dataset_insights` : les colonnes
retenues règlent `withheld_exposure = true` (comptées dans `summary.withheld_count`), les
valeurs brutes et les empreintes ne sont jamais écrites, `forms` (`sensitive_forms`) est omis et
compté dans `withheld_count` quand `exposure == "hide"` (décision O61) ou validé quand
`exposure == "mask"`, et les éléments `missing` omettent les membres retenus de
`missing_patterns` / `missing_matrix`. La section HTML **Analyses** lit directement
`report.datasets[].insights_summary` sans recalculer l’intérêt ni le classement, et n’apparaît
pas pour les profils de la révision `8` ou d’une révision antérieure.

## Version 0.2.0, révision 10

Le rapport contient deux nouveaux résultats de la seconde lecture sous `analyses` (révision 7 du
[format de la seconde lecture](../scan/deep-format.md)) :

- `date_delta` : la distribution de la durée écoulée (`second - first`) entre deux colonnes de
  dates de même sorte temporelle (`days` pour les dates du calendrier, `seconds` pour les dates
  avec heure), avec les nombres par signe (`negative`, `zero`, `positive`), les statistiques
  `numeric`, les `quantiles` et un histogramme `dense_counts` ou `bins`.
- `grouped_periods` (`grouped_temporal_distribution`) : les nombres exacts d’une colonne de
  dates par `day`, `month` ou `year` et par classe de catégorie (`categories`, `periods`,
  `series`), avec l’`association` (V de Cramér) entre les périodes et les catégories nommées.

Les réglages de la seconde lecture sous `analyses.deep.settings` gagnent `date_delta`
(`max_columns`, `max_work`, `max_candidates`, `automatic_pairs`, `explore_min_pairs`,
`min_share`, `max_values`, `bins`) et `grouped_temporal` (`max_categories`, `max_distinct`,
`max_columns`, `max_work`, `max_candidates`, `automatic_pairs`, `explore_min_rows`,
`list_unassociated`), et le plan gagne `relations.deltas` et `relations.grouped_temporal`. Les
deux analyses ont `automatic_pairs: 0` par défaut, donc `tabalyst report` sans `--deep` garde
son plan existant.

### Après Tabalyst 0.8.4 (révision 10)

- Les réglages du scan dans le rapport contiennent `csv.encoding: "auto"` par défaut :
  l’encodage d’un fichier CSV est détecté d’après ses 4 premiers Mio (`utf-8-sig`, `utf-16`
  après son indicateur d’ordre des octets, sinon `cp1252`), et `source.encoding` nomme
  l’encodage utilisé.

### Après Tabalyst 0.8.5 (révision 10)

- `columns[].classification` lit le nombre exact des valeurs analytiques de la seconde lecture
  (`analytical_distinct`) avant celui des valeurs d’origine : un `identifier/id` dont elle
  prouve que toutes les valeurs analytiques sont différentes, sans position manquante et hors
  d’un tableau JSON, devient `identifier/unique_id`, avec la preuve
  `analytical_distinct.distinct`. Une valeur précédée d’une espace n’empêche plus une telle
  colonne d’être un identifiant unique.
- La classification contient la particularité `fixed_length` du
  [scan](../scan/format-changelog.md) (`rule_version` 5002).

## Version 0.2.0, révision 11

Chaque jeu de données reçoit un membre `understand` : ce qu’affiche le premier groupe du
rapport, Comprendre les données (voir [`understand`](json-profile.md#understand)).

- `overview` : enregistrements, colonnes, cellules, cellules présentes et manquantes, taux de
  remplissage, taille du fichier quand le jeu de données est le fichier entier, enregistrements
  exactement en double et enregistrements vides.
- `composition` : les colonnes par famille de classification, chacune avec ses types et ses
  colonnes, et par type technique, les plus grands d’abord, avec leurs parts, les types de
  classification de leurs colonnes et s’ils ajoutent quelque chose (`declined`).
- `highlights` : les Faits marquants, au plus seize faits (la page en montre d’abord huit), un
  de chaque code dans un ordre fixe, puis d’autres à tour de rôle, chacun avec ses colonnes, ses
  chiffres, sa précision et l’endroit qui le montre, et les candidats laissés de côté
  (`withheld`).
- `distributions` : les Distributions principales, au plus douze graphiques (la page en montre
  d’abord six) : des catégories, la mesure principale et la colonne de dates principale, puis
  d’autres colonnes de catégories, numériques et de dates à tour de rôle, chacune avec sa
  `family` de classification, ses barres groupées dans le profil, et les candidates non
  dessinées (`skipped`). Un histogramme dit si ses intervalles sont égaux (`equal_ranges`) ; un
  fait marquant dont les chiffres sont estimés a la précision `approximate`.
- Chaque part de ce membre a six décimales et n’est jamais arrondie à `0` ou à `1` quand elle ne
  l’est pas, donc la page n’affiche jamais `100.00%` pour un jeu de données avec une cellule
  manquante.
- `preview` : les enregistrements que l’Aperçu des données montre d’abord.
- Les parts écrites dans les phrases du profil (`summary.overview`) utilisent deux décimales
  fixes (`50.00%`, `more than 99.99%`), comme tous les pourcentages du rapport.

Le rapport lit ces chiffres dans le profil au lieu de les calculer au moment de construire la
page. Un profil de la révision 10 ou d’une révision antérieure n’a pas de membre `understand`.

## Version 0.2.0, révision 12

Chaque jeu de données reçoit un membre `guide` : la lecture en mots simples des données, pour
qui n’est pas spécialiste (voir [`guide`](json-profile.md#guide)).

- `brief` : les faits du résumé qui ouvre la Vue d’ensemble.
- `columns` : le rôle de chaque colonne (à quoi elle peut servir) et des notes sur ses cellules
  vides et ses valeurs.
- `priorities` : les constats et les enregistrements exactement en double dans l’ordre où les
  regarder, chacun avec un niveau (`fix`, `decide`, `clean` ou `check`).
- `clues` : des faits inhabituels qu’aucun contrôle n’appelle erreur ou point à vérifier, comme
  une date de l’an 9999. Ils ne changent aucun nombre d’erreurs ni de points à vérifier.
- `sections` : une conclusion pour chaque section détaillée.

Aucun autre membre ne change. Un profil de la révision 11 ou d’une révision antérieure n’a pas
de membre `guide`.

## Version 0.2.0, révision 13

Le membre [`guide`](json-profile.md#guide) de chaque jeu de données regroupe de deux nouvelles
façons ce qu’il contient déjà. Aucun chiffre d’un autre membre ne change.

- `themes` : les constats par thème (`completeness`, `uniqueness`, `validity`, `consistency`,
  `rare_values`), chacun avec un état qui distingue « rien trouvé » de « non contrôlé ».
- `columns[].use` et `uses` : le rôle de chaque colonne en cinq groupes (`identify`, `group`,
  `measure`, `time`, `describe`).
- `rule_version` vaut 2 : dans `sections`, la conclusion de l’Aperçu des colonnes compte les
  colonnes par usage, donc un lieu compte désormais parmi les colonnes qui peuvent regrouper les
  enregistrements.

Un profil de la révision 12 ou d’une révision antérieure n’a aucun de ces membres.
