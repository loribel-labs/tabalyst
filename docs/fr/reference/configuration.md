---
title: "Configuration"
description: "Référence du fichier de configuration JSON que lisent tabalyst report, tabalyst sample, tabalyst dedup, tabalyst scan et l’API Python."
---

Tabalyst lit des fichiers de configuration en JSON strict. Le JSON n’accepte pas de
commentaires ; cette page est la référence qui décrit les réglages pris en charge. Les commandes
lisent les fichiers passés avec `--config`, et l’API Python ceux qui sont passés avec
`config_path` ; aucun fichier n’est lu automatiquement. `tabalyst.json` n’est qu’un nom d’usage.

Un seul fichier peut configurer toutes les commandes, avec un objet par outil. L’objet `scan`
contient les réglages de l’analyse, lus par `tabalyst scan` et `tabalyst report` et décrits dans
[Réglages du scan](#réglages-du-scan). L’objet `report` contient les réglages de présentation du
rapport, décrits dans [Réglages du rapport](#réglages-du-rapport). L’objet `output`, au premier
niveau, règle la façon d’écrire les documents ; il est décrit dans
[Réglages de sortie](#réglages-de-sortie). L’objet `deep`, au premier niveau, règle les
histogrammes de la seconde lecture ; il est décrit dans
[Réglages de la seconde lecture](#réglages-de-la-seconde-lecture). L’objet `dedup`, au premier niveau, règle
`tabalyst dedup` ; il est décrit dans [Réglages de Dedup](#réglages-de-dedup). L’objet `csv`, au
premier niveau, contient les réglages CSV de `tabalyst sample` et de `tabalyst dedup` :

```json
{
  "report": {"string_analysis": {"examples_per_length": 5}},
  "csv": {"delimiter": ";"},
  "scan": {
    "csv": {"delimiter": ";"},
    "values": {"null_markers": ["N/A"]},
    "records": {"duplicates": true}
  }
}
```

Chaque commande valide le fichier entier, y compris les sections qu’elle n’utilise pas, donc un
réglage mal orthographié ou inconnu est toujours une erreur. Les valeurs explicites de la ligne
de commande, comme `--delimiter` et `--encoding`, ont le dernier mot.

## Réglages du rapport

Le rapport s’appuie sur Tabalyst Scan : il réutilise un scan conservé et à jour quand c’est
possible, ou lit le CSV avec les réglages `scan` effectifs, puis présente le résultat avec les
réglages de l’objet `report` ci-dessous. Ceux-ci ne règlent que la présentation : les changer ne
scanne jamais la source de nouveau.

```json
{
  "report": {
    "string_analysis": {
      "length_distribution_max_length": 50,
      "examples_per_length": 10
    },
    "value_examples": {
      "kept_per_column": 100,
      "full_distribution_max_distinct": 50,
      "short_text_max_length": 20,
      "short_text_percentile": 0.95,
      "short_text_result_size": 20,
      "long_text_result_size": 20,
      "long_text_truncate_at": 30,
      "truncation_suffix": "...",
      "inline_display_size": 3
    },
    "row_sample": {"start": 10, "middle": 10, "end": 10},
    "dedup_report": null,
    "language": "en"
  }
}
```

`report.language` est la langue des pages de [`tabalyst report`](cli/report.md) (le rapport et
ses pages `--details`) et de [`tabalyst insights`](cli/insights.md) : `en` (par défaut) ou `fr`.
L’option `--language` le remplace. Il ne change que les mots des pages : le profil JSON ne
contient aucune langue, et les valeurs, les noms de colonnes, les codes et les clés JSON ne sont
jamais traduits. Toute autre valeur est une erreur de configuration.

`report.dedup_report` est le fichier ou le dossier du compte rendu de Dedup qui prouve les
copies de lignes derrière l’unicité des colonnes d’identifiants, comme l’option `--dedup-report`
de [`tabalyst report`](cli/report.md), qui le remplace. Sources CSV seulement ; le chemin n’est
pas conservé dans le rapport.

### Échantillon de lignes

Le rapport montre des lignes de l’[échantillon de lignes](../scan/format.md#échantillon-de-lignes) du
scan : les `report.row_sample.start` premiers enregistrements, les `end` derniers et `middle`
enregistrements tirés de l’intérieur, 10 de chaque par défaut, au plus 1 000 de chaque et jamais
plus que ce que le scan a gardé (voir [Enregistrements](#enregistrements)). Les lignes tirées sont
celles des plus petites priorités, un sous-ensemble de celles du scan, et ne sont pas uniformes
sur tout le fichier. Ce réglage ne limite jamais l’analyse du fichier complet, et le changer ne
scanne jamais la source de nouveau. Les valeurs des colonnes sensibles sont masquées ou cachées
comme dans le reste du rapport (voir
[Comment le rapport utilise les réglages du scan](#comment-le-rapport-utilise-les-réglages-du-scan)).

### Analyse des textes

Les valeurs présentes des colonnes `text` sont classées d’après leur longueur maximale en
`very_short`, `short`, `medium`, `long` ou `very_long`, avec les bornes de
[`scan.classification`](#bornes-des-longueurs-de-texte) (5, 20, 50 et 255 caractères par défaut). Le type
Texte d’une colonne est décidé avec les mêmes bornes, mais sur la longueur médiane : une colonne
peut être de type Texte court et `medium` dans cette section quand quelques valeurs sont
longues. Une longueur fixe est consignée à part quand le minimum et le maximum sont égaux. Les
valeurs manquantes ne comptent pas dans les longueurs. Les longueurs moyenne et médiane sont
calculées pour chaque colonne de texte ; le rapport les laisse vides quand la longueur fixe
donne déjà la même information.

`length_distribution_max_length` ne peut pas dépasser `scan.classification.medium_max_length` ;
les deux réglages sont dans des objets différents, donc le rapport s’arrête avec une erreur
quand ils se contredisent. Quand le maximum de la colonne est au plus
`length_distribution_max_length`, le JSON contient aussi le nombre exact d’occurrences de chaque
longueur observée. Chaque longueur liste jusqu’à `examples_per_length` valeurs d’exemple, prises
parmi les valeurs les plus fréquentes de la colonne, puis parmi ses valeurs échantillonnées.
`distinct_length_count` reste disponible pour chaque colonne de texte, y compris celles dont la
distribution est absente. Le rapport classe les groupes de longueurs par nombre d’occurrences et
montre trois exemples par longueur dans l’infobulle de son Analyse des textes.

### Exemples et profils de valeurs

- `kept_per_column` : le nombre de valeurs de l’échantillon du scan que le rapport garde et d’où
  il tire ses exemples, de 1 à 1 000 (`100` par défaut). Le rapport garde tout l’échantillon du
  scan quand celui-ci n’a pas plus de valeurs, et sinon ce nombre de valeurs : celles de plus
  petite priorité de hachage, que l’échantillon du scan garderait aussi à cette taille. Le
  rapport déclare combien il en a gardé et combien le scan en listait dans `values.samples`
  (`kept` et `of`). Un `scan.limits.max_samples` plus grand ne change donc pas les exemples du
  rapport. Choisir des exemples variés compare les valeurs entre elles, donc la durée augmente
  plus vite que leur nombre : sur les 34 colonnes de l’exemple d’assurance, un rapport tiré d’un
  scan prend environ 1 seconde à 100 valeurs, 3 secondes à 300 et 30 secondes à 1 000, le
  maximum.
- `full_distribution_max_distinct` : jusqu’à cette limite, toutes les valeurs distinctes
  présentes et leur nombre d’occurrences sont gardés dans le JSON. À `50`, la distribution est
  encore complète ; à `51`, Tabalyst choisit des valeurs dans un échantillon reproductible d’au
  plus `kept_per_column` valeurs distinctes.
- `short_text_max_length` et `short_text_percentile` : une colonne est considérée comme du texte
  court quand ce percentile de ses longueurs échantillonnées ne dépasse pas la longueur
  configurée.
- `short_text_result_size` : **nombre de valeurs gardées pour l’infobulle quand une colonne de
  texte court a plus de 50 valeurs distinctes.** Sa valeur par défaut est `20`.
- `long_text_result_size` : limite équivalente pour le texte long. Sa valeur par défaut est
  aussi `20`.
- `long_text_truncate_at` et `truncation_suffix` : limite d’affichage des valeurs de texte long
  gardées, dans le JSON comme dans le rapport.
- `inline_display_size` : nombre de valeurs montrées directement dans la cellule « Exemples ». Ce sont toujours les valeurs gardées les plus fréquentes.

La cellule « Exemples » montre `+N` pour une distribution complète. Pour un profil échantillonné,
elle montre `++` ; l’infobulle montre alors par exemple `20 / 2 992`, soit les valeurs gardées
sur le nombre réel de valeurs distinctes. Les valeurs de l’infobulle sont triées par nombre
d’occurrences décroissant. Pour une colonne sensible, la cellule montre plutôt
« masqué » ou « caché », et l’infobulle liste des valeurs masquées.

### Comment le rapport utilise les réglages du scan

| Comportement du rapport | Réglages du scan |
| --- | --- |
| Lecture du CSV | `scan.csv`, `--delimiter`, `--encoding` |
| Cellules manquantes | `scan.values` : `null_markers`, `null_markers_case_sensitive` et `missing` |
| Nombres de normalisation, valeurs distinctes et groupes de variantes | `scan.normalization` : `nfc`, `trim`, `collapse_whitespace`, `casefold`, `strip_accents` |
| Types déduits | `scan.types.minimum_confidence`, avec les détecteurs `number` et `date` |
| Analyse des dates | `scan.detectors.date` |
| Types des colonnes | `scan.detection.minimum_share`, tous les détecteurs et `scan.classification` |
| Valeurs masquées | `scan.exposure.sensitive_values` |
| Échantillon de lignes (premières, intermédiaires et dernières lignes) | `scan.records.sample` pour les lignes que le scan garde, `report.row_sample` pour celles que le rapport montre |
| Lignes en double | `scan.records.duplicates` et `scan.limits.max_tracked_records` |
| Limites et diagnostics | `scan.limits` et `scan.errors` |

- **Dates.** Une colonne dont les valeurs présentes sont des dates est `date`, même avec
  plusieurs formats ou des valeurs ambiguës. Les valeurs ambiguës comme `02/03/2025` ne sont
  jamais résolues par le scan d’après les autres valeurs de la colonne : le rapport les compte comme
  ambiguës, montre combien de valeurs sans ambiguïté utilisent chaque ordre et, quand un seul
  ordre apparaît, suggère de régler `scan.detectors.date.ambiguous_order`. Le point à vérifier
  `ambiguous_dates` les compte. La seconde lecture peut les lire dans l’ordre que prouvent les
  autres dates de la colonne : voir `deep.datetime.infer_order`.
- **Types des colonnes.** La classification du champ du scan : un détecteur qui reconnaît au
  moins `scan.detection.minimum_share` des valeurs présentes (comme `email`, `phone` ou
  `postal_code`), le type technique, la longueur d’un texte, et le nom de la colonne pour un
  identifiant. La seconde lecture peut préciser un identifiant.
- **Valeurs sensibles.** Les colonnes sensibles ne reçoivent pas de traitement particulier dans
  cette bêta : par défaut, toutes les valeurs sont montrées, y compris dans les exemples, les
  profils de valeurs et l’échantillon de données. Réglez `scan.exposure.sensitive_values` à
  `mask` pour remplacer les valeurs des colonnes qu’un détecteur sensible reconnaît, comme les
  adresses de courriel et les numéros de téléphone (`jane@example.com` devient
  `aaaa@aaaaaaa.aaa`), ou à `hide` pour les retirer.
- **Limites.** Quand une limite du scan arrête une mesure, comme les valeurs distinctes d’une
  colonne qui en a plus de `scan.limits.max_distinct_per_field`, le rapport montre `limited`
  (« limité ») au lieu d’un nombre et liste la colonne dans le point à vérifier
  `limited_measures`.
- **Lignes en double.** Avec plus de lignes distinctes que `scan.limits.max_tracked_records`, le
  nombre de doublons est une borne inférieure, montrée sous la forme `≥ 12`. Avec
  `scan.records.duplicates` réglé à `false`, les doublons ne sont pas cherchés et le rapport
  montre `–`.

Le rapport lit les réglages `scan.csv`, pas les réglages `csv` du premier niveau. Quand un
fichier règle les deux avec des valeurs différentes, le rapport s’arrête avec une erreur,
puisque le fichier serait sinon lu avec des réglages inattendus ; une valeur donnée avec
`--delimiter` ou `--encoding` l’emporte toujours. Le rapport a aussi besoin de toutes les
colonnes : un CSV plus large que `scan.limits.max_fields` est une erreur.

Un rapport construit à partir d’un document de scan avec `tabalyst report --scan` utilise les
réglages consignés dans le document. Ses fichiers de configuration donnent quand même les
réglages de présentation ; les réglages de leur objet `scan` doivent avoir les valeurs
consignées dans le document, sinon le rapport s’arrête avec une erreur (voir
[Rapport à partir d’un scan](../scan/files.md#créer-un-rapport-à-partir-dun-scan)).

### Réglages déplacés

Ces réglages du premier niveau sont refusés avec un message qui donne leur nouvel emplacement.
Les réglages de l’analyse sont passés dans `scan`, ceux de la présentation dans `report` :

| Ancien réglage | Nouvel emplacement |
| --- | --- |
| `missing_values` | `scan.values.null_markers` pour les marqueurs comme `"N/A"` ; les cellules vides et faites seulement d’espaces sont manquantes par défaut (`scan.values.missing`) |
| `normalization.trim` | `scan.normalization.trim` |
| `normalization.collapse_internal_whitespace` | `scan.normalization.collapse_whitespace` |
| `date_detection` | `scan.detectors.date` |
| `type_inference.minimum_confidence` | `scan.types.minimum_confidence` |
| `enum_detection` | `scan.detectors.enumeration` : `maximum_distinct_values` devient `maximum_distinct`, et `minimum_row_count` devient `minimum_values`, qui compte les valeurs présentes et non les lignes |
| `value_examples.candidate_sample_size` | `scan.limits.max_samples` |
| `value_examples.random_seed` | `scan.random_seed` |
| `preview_rows` | `scan.records.sample.edge` et `report.row_sample` |
| `string_analysis` | `report.string_analysis` |
| `report.string_analysis.very_short_max_length`, `short_max_length`, `medium_max_length` et `long_max_length` | `scan.classification.<même clé>` : le type Texte qu’ils décident est écrit dans le scan |
| `value_examples` (sauf les deux ci-dessus) | `report.value_examples` |

## Réglages de sortie

```json
{
  "output": {
    "json_indent": false
  }
}
```

- `output.json_indent` : `false` par défaut. Le document de scan et le JSON du rapport sont
  alors écrits sans indentation, sur une ligne, ce qui les rend environ 60 % plus petits. Avec
  `true`, ils sont indentés de deux espaces et chaque entrée d’échantillon reste sur une ligne
  (environ la moitié de la taille d’un fichier entièrement indenté), ce qui est plus facile à
  lire pour déboguer. Seule la mise en page change : les deux formes contiennent le même
  document. L’historique des exécutions (`executions.json`) et le fichier Inspect sont toujours
  indentés, car ils sont petits et faits pour être lus.

## Réglages de la seconde lecture

L’objet `deep`, au premier niveau, configure la seconde lecture de `tabalyst scan --deep` et de
`tabalyst report`, dans [Ajouter des histogrammes et des médianes exactes](../scan/deep.md). Il
ne fait pas partie de l’objet `scan` : le changer ne périme jamais un scan conservé.

```json
{"deep": {"bins": 50, "bin_strategy": "sample_quantile"}}
```

| Réglage | Défaut | Signification |
| --- | --- | --- |
| `deep.bins` | `100` | Nombre d’intervalles de l’histogramme d’un champ numérique qui n’est pas compté entier par entier, et des nombres des montants, pourcentages et quantités (au plus, pour ceux dont la largeur d’intervalle est une puissance de deux). De 2 à 1 000 |
| `deep.mode` | `auto` | Ce que fait `tabalyst report` de la seconde lecture. `auto` : le planificateur ajoute les analyses utiles et peu coûteuses. `off` : aucune, pour un script qui ne doit lire chaque fichier qu’une fois. `force` : comme `--deep`, avec sa confirmation. `tabalyst scan --deep` est une demande explicite et s’exécute quel que soit le mode |
| `deep.pearson.max_columns` | `50` | Colonnes numériques d’un jeu de données explorées pour former des paires, de 2 à 200. Au-delà, les colonnes les moins remplies sont laissées de côté, et le plan les compte |
| `deep.pearson.max_work` | `1000000` | Paires fois lignes comparées par l’exploration de l’échantillon de lignes. Ce réglage réduit le nombre de colonnes explorées quand `max_columns` ne suffit pas |
| `deep.pearson.max_candidates` | `20` | Nombre maximal de paires que liste le plan, les meilleures d’abord. Une seconde lecture forcée les prend toutes |
| `deep.pearson.automatic_pairs` | `8` | Nombre maximal de paires que `tabalyst report` choisit de lui-même ; `0` n’en choisit aucune. Une paire est choisie quand la borne basse de son intervalle à 95 % vaut au moins 0,45 |
| `deep.pearson.explore_min_pairs` | `30` | Lignes de l’échantillon où les deux colonnes doivent avoir une valeur pour que l’exploration évalue une paire |
| `deep.pearson.min_pairs` | `10` | Lignes du fichier où les deux colonnes doivent avoir une valeur pour qu’un coefficient soit défini. Le changer recalcule les paires |
| `deep.pearson.rank_bins` | `64` | Intervalles par colonne de la grille d’où est tirée la corrélation de rang (Spearman) ; `0` désactive la corrélation de rang, dans le résultat et dans la note des paires. De 4 à 1 024. Le changer recalcule les paires |
| `deep.crosstab.max_categories` | `30` | Catégories qu’un tableau garde comme lignes, les plus fréquentes ; les autres sont `other`. De 2 à 200. Le changer recalcule les tableaux |
| `deep.crosstab.max_classes` | `12` | Classes d’une longueur, d’un préfixe ou d’une valeur, `other` compris, de 3 à 50. Le changer recalcule ces tableaux |
| `deep.crosstab.max_distinct` | `100` | Plus grand nombre de valeurs distinctes qu’une colonne peut avoir pour être une catégorie, de 2 à 1 000 (le scan liste par défaut les fréquences de 100 valeurs, `scan.limits.max_listed_frequencies`) |
| `deep.crosstab.prefix_length` | `2` | Nombre de caractères d’un préfixe, de 1 à 8. Le changer recalcule les tableaux de préfixes |
| `deep.crosstab.examples` | `3` | Lignes gardées comme exemples pour chaque cellule d’un tableau, de 0 à 10 |
| `deep.crosstab.max_exception_cells` | `20` | Nombre maximal de cellules d’exceptions que liste un tableau, les plus grandes d’abord, de 1 à 1 000 ; le résultat dit si elles y sont toutes. Le changer recalcule les tableaux |
| `deep.crosstab.rule_purity`, `deep.crosstab.rule_support` | `90`, `30` | Une catégorie donne une règle candidate quand au moins `rule_support` lignes comptées sont dans sa classe dominante et qu’elles forment `rule_purity` pour cent des siennes |
| `deep.crosstab.max_columns`, `deep.crosstab.max_work` | `50`, `1000000` | Colonnes explorées pour les tableaux, et tableaux fois lignes codés par l’exploration de l’échantillon de lignes |
| `deep.crosstab.max_candidates`, `deep.crosstab.automatic_tables` | `20`, `8` | Nombre maximal de tableaux que liste le plan, et que `tabalyst report` choisit de lui-même (`0` n’en choisit aucun). Un tableau est choisi quand son V de Cramér corrigé vaut au moins 0,45 |
| `deep.crosstab.explore_min_rows` | `30` | Lignes de l’échantillon nécessaires pour que l’exploration évalue un tableau |
| `deep.stats.max_categories` | `30` | Catégories pour lesquelles les nombres sont décrits, les plus fréquentes ; les autres sont `other`. Une catégorie dont le scan liste toutes les valeurs les garde toutes, jusqu’à `deep.stats.max_distinct`. De 2 à 200. Le changer recalcule ces analyses |
| `deep.stats.bins` | `50` | Intervalles où chaque catégorie est comptée, placés selon `deep.bin_strategy`, de 2 à 1 000. Le changer recalcule ces analyses |
| `deep.stats.max_distinct` | `100` | Plus grand nombre de valeurs distinctes qu’une colonne peut avoir pour être une catégorie, de 2 à 1 000 |
| `deep.stats.max_columns`, `deep.stats.max_work` | `50`, `1000000` | Colonnes explorées pour les nombres par catégorie, et paires fois lignes comparées par l’exploration de l’échantillon de lignes |
| `deep.stats.max_candidates`, `deep.stats.automatic_stats` | `20`, `2` | Nombre maximal de paires que liste le plan, et que `tabalyst report` choisit de lui-même (`0` n’en choisit aucune). Une paire est choisie quand la racine carrée de son rapport de corrélation corrigé vaut au moins 0,45 |
| `deep.stats.explore_min_rows` | `30` | Lignes de l’échantillon nécessaires pour que l’exploration évalue une paire |
| `deep.stats.list_unassociated` | `false` | Lister aussi les paires dont la note sur l’échantillon est 0, après les autres et dans la limite de `deep.stats.max_candidates`. Avec peu de lignes échantillonnées par catégorie, un lien faible du fichier entier obtient 0 |
| `deep.shape.max_values` | `100000` | Nombres différents d’une colonne que `numeric_shape` compte exactement. Au-delà, les nombres continuent en intervalles : les nombres de valeurs, les extrêmes et les décimales restent exacts, les quartiles et les valeurs extrêmes de Tukey sont encadrés. De 1 à 10 000 000. Le changer recalcule la distribution |
| `deep.drift.max_tracked` | `1000` | Plus grand nombre de valeurs différentes qu’une colonne peut avoir pour que `position_drift` suive les valeurs elles-mêmes le long du fichier ; le scan doit les lister toutes avec leurs nombres, et il en liste 100 par défaut (`scan.limits.max_listed_frequencies`). Au-delà, seules les valeurs manquantes sont suivies. De 2 à 10 000. Le changer recalcule la dérive |
| `deep.drift.max_listed` | `12` | Valeurs listées avec leurs nombres dans chaque dixième du fichier, les plus fréquentes d’abord ; les autres sont additionnées. De 1 à 100. Le changer recalcule la dérive des colonnes dont les valeurs sont suivies |
| `deep.missing.max_columns` | `100` | Colonnes d’un jeu de données avec des valeurs manquantes qu’acceptent `missing_matrix` et `missing_patterns` ; un jeu de données qui en a plus est laissé de côté, car les paires augmentent comme le carré des colonnes. De 2 à 1 000. Le changer recalcule la matrice |
| `deep.missing.max_listed` | `10` | Colonnes associées listées pour une colonne, celles où une valeur manque le plus souvent en même temps. De 1 à 1 000. Le changer recalcule la matrice |
| `deep.missing.max_patterns` | `1000` | Combinaisons de valeurs manquantes que suit `missing_patterns`, chacune comptée exactement dès son premier enregistrement ; les enregistrements des combinaisons rencontrées ensuite sont additionnés et le résultat dit qu’il n’est pas complet. De 1 à 100 000. Le changer recompte les combinaisons |
| `deep.missing.max_patterns_listed` | `200` | Combinaisons listées dans un résultat `missing_patterns`, les plus fréquentes d’abord ; les autres sont additionnées. De 1 à 10 000. Le changer recompte les combinaisons |
| `deep.date_order.min_share` | `0.99` | Part des lignes échantillonnées avec les deux dates où la première doit précéder la seconde ou lui être égale pour qu’une paire de colonnes de dates soit comptée par `date_order`. De 0,5 à 1. Le changer modifie les paires que liste le plan, pas un résultat |
| `deep.date_order.max_listed` | `10` | Enregistrements en faute listés dans un résultat `date_order`, dans l’ordre du fichier. De 1 à 1 000. Le changer recalcule l’ordre |
| `deep.date_order.max_candidates` | `20` | Nombre maximal de paires de colonnes de dates que liste le plan. De 0 à 1 000 |
| `deep.date_order.automatic_pairs` | `20` | Nombre maximal de paires que `tabalyst report` prend de lui-même. De 0 à 1 000 |
| `deep.date_order.explore_min_pairs` | `30` | Lignes échantillonnées avec les deux dates nécessaires pour évaluer une paire |
| `deep.date_order.max_columns`, `deep.date_order.max_work` | `50`, `1000000` | Colonnes de dates d’un jeu de données et paires fois lignes qu’accepte l’exploration de l’échantillon ; les colonnes les moins remplies sont laissées de côté et comptées |
| `deep.date_delta.min_share` | `0.99` | Part des lignes échantillonnées avec les deux dates où la première doit précéder la seconde ou lui être égale pour qu’une paire soit listée pour `date_delta`. De 0,5 à 1. Le changer modifie les paires que liste le plan, pas un résultat |
| `deep.date_delta.max_candidates` | `20` | Nombre maximal de paires de colonnes de dates que liste le plan pour `date_delta`. De 0 à 1 000 |
| `deep.date_delta.automatic_pairs` | `0` | Nombre maximal de paires que `tabalyst report` prend de lui-même pour `date_delta`. De 0 à 1 000 |
| `deep.date_delta.explore_min_pairs` | `30` | Lignes échantillonnées avec les deux dates nécessaires pour évaluer une paire |
| `deep.date_delta.max_columns`, `deep.date_delta.max_work` | `50`, `1000000` | Colonnes de dates, avec ou sans heure, d’un jeu de données et paires fois lignes qu’accepte l’exploration |
| `deep.date_delta.max_values` | `100000` | Écarts distincts comptés exactement dans `date_delta` avant de passer à des intervalles sur une grille en puissances de deux. De 1 à 10 000 000. Le changer recalcule la paire |
| `deep.date_stats.max_candidates` | `40` | Paires d’une colonne de dates et d’une colonne numérique que liste le plan pour `date_stats`, par jeu de données, dans l’ordre des colonnes ; les autres sont comptées. De 0 à 1 000 |
| `deep.date_stats.max_months` | `600` | Nombre de mois que peut couvrir une colonne de dates pour que `date_stats` groupe ses nombres par année et mois ; au-delà, ils sont groupés par année. De 12 à 12 000. Le changer recalcule ces analyses |
| `deep.date_stats.automatic_pairs` | `0` | Nombre maximal de paires que `tabalyst report` prend de lui-même ; `--deep` prend toutes les paires listées. De 0 à 1 000 |
| `deep.grouped_temporal.max_categories` | `30` | Catégories gardées comme séries séparées dans `grouped_temporal_distribution` ; les autres sont `other`. Une catégorie dont le scan liste toutes les valeurs les garde toutes, jusqu’à `deep.grouped_temporal.max_distinct`. De 2 à 200. Le changer recalcule ces paires |
| `deep.grouped_temporal.max_distinct` | `100` | Plus grand nombre de valeurs distinctes qu’une colonne peut avoir pour être une catégorie dans `grouped_temporal_distribution`, de 2 à 1 000 |
| `deep.grouped_temporal.max_columns`, `deep.grouped_temporal.max_work` | `50`, `1000000` | Colonnes explorées et paires fois lignes comparées par l’exploration de l’échantillon de lignes |
| `deep.grouped_temporal.max_candidates`, `deep.grouped_temporal.automatic_pairs` | `40`, `0` | Nombre maximal de paires que liste le plan, et que `tabalyst report` choisit de lui-même (`--deep` prend toutes les paires listées) |
| `deep.grouped_temporal.explore_min_rows` | `30` | Lignes de l’échantillon nécessaires pour que l’exploration évalue une paire |
| `deep.grouped_temporal.list_unassociated` | `false` | Lister aussi les paires dont la note (V de Cramér) sur l’échantillon est `0`, après les autres et dans la limite de `max_candidates` |
| `deep.arrays.max_lengths` | `10000` | Longueurs différentes que `array_profile` compte une par une ; un champ JSON dont les tableaux couvrent une plage plus large (la plus longue moins la plus courte) est laissé de côté. De 2 à 100 000. Le changer recalcule les longueurs |
| `deep.structure.max_variants` | `1000` | Ensembles de clés que suit `structure_variants`, chacun compté exactement dès son premier objet ; les objets d’un autre ensemble sont additionnés et le résultat dit qu’il n’est pas complet. De 2 à 10 000. Le changer recalcule les ensembles |
| `deep.structure.max_listed`, `deep.structure.max_keys` | `10`, `30` | Ensembles listés, les plus fréquents d’abord (de 1 à 100), et clés nommées dans une liste (de 1 à 200). Les changer recalcule les ensembles |
| `deep.texts.min_length` | `80` | Nombre de caractères qu’une valeur doit atteindre pour que son champ soit un champ de textes, pour `text_profile` et `fingerprint_distinct` ; un champ dont le scan a échantillonné des valeurs comme textes longs en est un aussi. À partir de 1 |
| `deep.texts.max_listed` | `10` | Textes répétés que liste `fingerprint_distinct`, par empreinte et nombre, les plus répétés d’abord. De 1 à 100. Le changer recalcule les empreintes |
| `deep.sensitive.enabled` | `false` | Permet à la seconde lecture de compter les colonnes dont l’exposition est `mask` ou `hide` : le nombre exact de valeurs distinctes des deux et, pour `mask`, les masques des valeurs et leurs classes (`sensitive_forms`), jamais une valeur. Désactivé, une telle colonne est laissée hors de toutes les analyses. Le changer modifie le plan |
| `deep.sensitive.min_count` | `5` | Le seuil de `sensitive_forms` : un masque ou une classe que prennent moins de valeurs est additionné avec les autres, et aucun chiffre n’est donné à son sujet. De 2 à 1 000. Le changer recalcule les masques |
| `deep.sensitive.max_listed`, `deep.sensitive.max_tracked` | `20`, `10000` | Masques listés (de 1 à 1 000) et suivis, chacun compté exactement dès sa première occurrence ; les valeurs d’un autre masque sont additionnées et le résultat dit qu’il n’est pas complet (de 10 à 100 000). Les changer recalcule les masques |
| `deep.datetime.infer_order` | `true` | Lire les dates ambiguës (`03/04/2020`) dans l’ordre que prouvent les dates sans ambiguïté de la colonne quand elles donnent toutes le même (jour-mois ou mois-jour), et les compter avec les autres. `false`, ou les deux ordres dans la colonne, les laisse ambiguës. Un ordre donné par `detectors.date.ambiguous_order` l’emporte toujours. Le changer recalcule la distribution dans le temps et les parties des dates |
| `deep.datetime.min_evidence` | `3` | Le plus petit nombre de dates sans ambiguïté qui doivent prouver l’ordre (jour-mois ou mois-jour) pour que `deep.datetime.infer_order` lise ainsi les dates ambiguës ; en dessous, elles restent ambiguës. À partir de 1. Le changer recalcule la distribution dans le temps et les parties des dates |
| `deep.datetime.as_of` | aucun | Une date du calendrier (`YYYY-MM-DD`) : `datetime_parts` compte les dates qui la suivent. Jamais la date du jour, pour qu’un résultat ne change pas avec l’horloge. Le changer recalcule les parties des dates |
| `deep.measures.max_groups` | `20` | Devises ou unités d’un champ de montants, de pourcentages ou de quantités qui ont leurs propres mesures, les plus fréquentes d’abord ; les autres sont comptées ensemble dans `other`. De 1 à 1 000. Le changer recalcule l’extraction |
| `deep.measures.max_values` | `100000` | Paires différentes d’une devise ou unité et d’un nombre comptées exactement dans un champ. Au-delà, chaque groupe continue en intervalles : les nombres de valeurs, les sommes et les extrêmes restent exacts, la médiane et les quantiles sont estimés. De 1 à 10 000 000. Le changer recalcule l’extraction |
| `deep.patterns.table_bytes` | `65536` | Mémoire du tableau qui compte les valeurs d’une facette d’une famille de formes, par facette et par champ (128 octets par cellule). Quand il est plein, les valeurs les plus fréquentes sont gardées et le résultat dit qu’il est limité. De 1 024 octets à 64 Mio. Le changer recalcule l’analyse |
| `deep.patterns.distinct_bytes` | `1048576` | Mémoire de l’ensemble qui compte les valeurs distinctes des formes d’un champ lu dans le fichier. Au-delà, leurs nombres de valeurs distinctes sont des bornes inférieures (`at_least`). De 1 024 octets à 512 Mio. Le changer recalcule l’analyse |
| `deep.residuals.max_listed` | `20` | Valeurs listées par origine et par état parmi celles que les formes et les détecteurs laissent de côté, les plus fréquentes d’abord. De 1 à 1 000. Le changer recalcule l’analyse |
| `deep.residuals.max_tracked` | `10000` | Valeurs distinctes comptées par origine et par état ; les occurrences des valeurs rencontrées ensuite sont seulement comptées. De 1 à 1 000 000 |
| `deep.residuals.max_value_length` | `100` | Une valeur de plus de caractères que ce nombre est comptée et jamais listée. De 1 à 10 000 |
| `deep.residuals.max_detectors` | `3` | Détecteurs rejoués par champ, en commençant par celui qui a lu le plus de valeurs. De 1 à 20 |
| `deep.residuals.records` | `false` | Donner le premier enregistrement de chaque valeur même quand le scan contient toutes les valeurs distinctes, ce qui oblige la seconde lecture à lire la source |
| `deep.duplicates.max_listed`, `deep.duplicates.max_tracked` | `20`, `10000` | Valeurs répétées listées, les plus répétées d’abord (1 à 1 000), et valeurs répétées dont le nombre est suivi (1 à 1 000 000) ; les occurrences des autres sont seulement comptées |
| `deep.duplicates.records` | `false` | Donner le premier enregistrement de chaque valeur répétée même quand le scan contient toutes les valeurs distinctes, ce qui oblige la seconde lecture à lire la source |
| `deep.copies.memory_mb` | `256` | Taille comptabilisée, en Mio, de la table des lignes distinctes du décompte des copies de lignes en trop (`duplicate_rows_count`, et `missing_id_copies` pour les lignes sans identifiant) avant de passer à une base de données temporaire. `tabalyst report` ne compte de lui-même qu’une table qui devrait tenir dans la mémoire d’un choix automatique (environ 128 Mio). À partir de 1 |
| `deep.copies.disk_mb` | `2048` | Taille estimée, en Mio, de cette base de données temporaire ; le décompte s’arrête, `limited`, quand elle est dépassée. `0` interdit le disque, donc le décompte s’arrête à `memory_mb`. À partir de 0 |
| `deep.copies.max_rows` | `10000000` | Enregistrements que lit le décompte ; un fichier plus long l’arrête, `limited`. À partir de 1 |
| `deep.bin_strategy` | `linear` | `linear` : intervalles de même largeur entre le minimum et le maximum exacts. `sample_quantile` : bornes intérieures aux quantiles de l’échantillon gardé par le scan, pour une distribution très asymétrique ; revient à `linear` quand l’échantillon est trop petit, et le dit |

Les nombres par intervalle sont exacts avec les deux stratégies.

## Réglages d’Insights

L’objet `insights`, au premier niveau, contient les réglages de la seconde lecture que
[`tabalyst insights`](../insights/index.md) lit à la place de ceux de `deep`. Ils décident
combien de paires de colonnes liste le plan, donc combien une page de colonne peut en montrer ;
aucune autre commande ne les lit.

```json
{"insights": {"deep": {"stats": {"max_candidates": 100}}}}
```

| Réglage | Défaut | Signification |
| --- | --- | --- |
| `insights.deep.stats.max_candidates` | `200` | Paires d’une colonne de catégories et d’une colonne numérique qu’Insights liste pour `category_stats`, par jeu de données, les plus associées d’abord ; `tabalyst report` en liste `deep.stats.max_candidates`. De 0 à 1 000 |
| `insights.deep.stats.max_columns`, `insights.deep.stats.max_work` | `50`, `5000000` | Nombre maximal de colonnes explorées pour ces paires, et de paires fois lignes de l’échantillon comparées |
| `insights.deep.stats.list_unassociated` | `true` | Lister aussi les paires dont la note sur l’échantillon de lignes est 0, après les autres : une catégorie à nombreuses valeurs, comme une ville, peut obtenir 0 sur quelques centaines de lignes et expliquer quand même une part des nombres du fichier entier |
| `insights.deep.date_stats.max_candidates` | `200` | Paires d’une colonne de dates et d’une colonne numérique qu’Insights liste pour `date_stats`, par jeu de données. De 0 à 1 000 |
| `insights.deep.grouped_temporal.max_candidates` | `200` | Paires d’une colonne de dates et d’une colonne de catégories qu’Insights liste pour `grouped_temporal_distribution`, par jeu de données, les plus associées d’abord. De 0 à 1 000 |
| `insights.deep.grouped_temporal.max_columns`, `insights.deep.grouped_temporal.max_work` | `50`, `5000000` | Nombre maximal de colonnes explorées pour ces paires, et de paires fois lignes de l’échantillon comparées |
| `insights.deep.grouped_temporal.list_unassociated` | `true` | Lister aussi les paires dont la note (V de Cramér) sur l’échantillon de lignes est `0`, après les autres |

Il n’y a que ces réglages. Un réglage qui change un résultat, comme `deep.stats.max_categories`
ou `deep.bins`, est partagé par le rapport et par Insights, pour que chacun réutilise les
résultats calculés par l’autre : écrit sous `insights.deep`, il est une erreur qui nomme son
chemin sous `deep`.

`insights.charts` change la façon dont les pages dessinent, jamais la seconde lecture :

| Réglage | Défaut | Signification |
| --- | --- | --- |
| `insights.charts.max_colored_categories` | `20` | Une colonne de catégories d’au plus ce nombre de valeurs donne à chacune une couleur, la même sur les barres et sur la distribution ; au-delà, les barres ont une seule couleur et la distribution dessine ce nombre des plus grandes valeurs. De 1 à 20 |

## Réglages de l’échantillon intelligent

L’objet `smart`, au premier niveau, configure le plan d’un échantillon intelligent, dans
[Planifier les analyses qu’un scan pourrait ajouter](../scan/plan.md#plan-dun-échantillon-intelligent), et
l’échantillon que [`tabalyst sample --smart`](../sample/smart.md) en tire. Il ne fait partie ni
de l’objet `scan` ni de `deep` : le changer ne périme jamais un scan conservé ni un résultat de
la seconde lecture.

```json
{"smart": {"reserve_share": 0.3, "weights": {"cap": 12}}}
```

| Réglage | Défaut | Signification |
| --- | --- | --- |
| `smart.max_enum_values` | `100` | Plus grand nombre de valeurs distinctes qu’une colonne peut avoir pour recevoir une cible par valeur. De 1 à 10 000 |
| `smart.max_exact_values` | `500` | Plus grand nombre de valeurs distinctes qu’une colonne peut avoir pour recevoir une cible par valeur quand la seconde lecture a compté exactement chaque valeur (au-dessus de `smart.max_enum_values`, qui limite les valeurs que liste la première lecture). De 1 à 10 000 |
| `smart.near_share` | `0.08` | Part maximale des lignes demandées que peuvent prendre les groupes de valeurs proches (les fautes de frappe d’une catégorie, voir [Échantillon intelligent](../sample/smart.md#fautes-de-frappe-dune-catégorie)), de 0 à 1. Les groupes sont répartis à tour de rôle entre les colonnes, et un échantillon trop petit pour ses cibles obligatoires n’en reçoit aucun. 0 les désactive |
| `smart.near_groups_per_column` | `10` | Nombre maximal de groupes de valeurs proches dans une colonne, de 0 à 1 000. 0 les désactive |
| `smart.near_groups` | `100` | Nombre maximal de groupes de valeurs proches dans le jeu de données, de 0 à 100 000. 0 les désactive. Le plan compte les groupes que ces trois limites laissent de côté parmi les cibles écartées |
| `smart.numeric_bins` | `10` | Intervalles de même largeur entre le minimum et le maximum d’une colonne numérique, de 2 à 100. Une colonne avec moins de trois intervalles possibles n’en reçoit aucun |
| `smart.candidates_per_target` | `2` | Lignes que la sélection garde en mémoire pour chaque cible, de 1 à 3 |
| `smart.reserve_share` | `0.2` | Part des lignes demandées qui est gardée pour les lignes ordinaires, de 0 à 0,9. Elle cède la place aux cibles obligatoires |
| `smart.worst_rows` | `3` | Lignes au plus grand poids d’anomalies réunies que l’échantillon garde quelles que soient leurs cibles, de 0 (désactivé) à 100. Un échantillon leur donne au plus un vingtième de sa taille |
| `smart.max_targets` | `10000` | Nombre maximal de cibles que garde le plan, les plus lourdes d’abord ; le plan compte les autres |
| `smart.max_candidate_bytes` | `67108864` | Mémoire que peuvent prendre les lignes candidates, en octets de texte source |
| `smart.weights.gain`, `smart.weights.floor`, `smart.weights.cap`, `smart.weights.unknown_rarity` | `1`, `0.000001`, `20`, `0.5` | Une cible pèse `min(cap, base * (1 + gain * rarity))`. La rareté va de 0 (la cible couvre toutes les lignes) à 1 (elle couvre une part d’au plus `floor`) ; elle vaut `unknown_rarity` quand la fréquence n’est pas connue |
| `smart.weights.base.*` | voir ci-dessous | Le poids de base de chaque sorte de cible |

Les poids de base sont `confirmed_issue` 10, `candidate_anomaly` 6, `value` 5,
`relation_exception` 5, `pattern` 4, `extreme` 4, `signal` 3, `bin` 2, `missing` 6 (les cellules
vides d’une colonne), `remark` 5 (une remarque du scan qui peut être valide : cellules avec des
espaces retirées ou réduites), `character` 5 (un caractère inattendu dans une colonne),
`exact_value` 2 (une valeur d’une colonne que la seconde lecture a comptée exactement, au-dessus
de `smart.max_enum_values`) et `near_value` 4 (une valeur fréquente entourée de fautes de
frappe) ; la rareté de la cible les augmente. Un poids ne baisse jamais quand la cible devient
plus rare ou que sa base augmente, et ne dépasse jamais `cap`.

## Réglages de Sample

```json
{
  "csv": {
    "encoding": "auto",
    "delimiter": ","
  }
}
```

- `csv.encoding` : encodage des fichiers source pour `tabalyst sample` et `tabalyst dedup`. La
  valeur par défaut, `auto`, le détecte d’après les 4 premiers Mio de chaque fichier : UTF-8
  avec ou sans indicateur d’ordre des octets, UTF-16 après son indicateur d’ordre des octets, ou
  sinon `cp1252`, sauf si le fichier mélange de l’UTF-8 avec d’autres octets. Tout nom
  d’encodage Python, comme `latin-1`, lit tous les fichiers avec cet encodage.
- `csv.delimiter` : séparateur d’un caractère, une virgule par défaut.

## Réglages de Dedup

`tabalyst dedup` et `tabalyst.dedup_csv()` lisent l’objet `dedup`, et l’objet `csv` ci-dessus
pour le séparateur et l’encodage des fichiers qu’ils lisent et écrivent.

```json
{
  "dedup": {
    "max_rows": 10000000,
    "memory_budget_mb": 512,
    "verify_content_on_skip": false
  }
}
```

- `dedup.max_rows` : le plus grand nombre d’enregistrements de données d’une source, 10 000 000
  par défaut et au moins 1. Une source qui en a plus échoue avec `row_limit_exceeded`. L’option
  est `--max-rows`.
- `dedup.memory_budget_mb` : la mémoire en Mio que peuvent prendre les lignes avant que
  l’exécution continue sur disque, 512 par défaut et au moins 1. Ce n’est pas une limite de la
  mémoire du processus ; voir [Exactitude, mémoire et limites](../dedup/limits.md). L’option est
  `--memory-budget-mb`.
- `dedup.verify_content_on_skip` : `false` par défaut. Avec `true`, une source n’est considérée
  comme déjà traitée que si le SHA-256 de la source et de ses sorties correspond au compte
  rendu, comme avec `--verify-content`. La ligne de commande ne peut pas désactiver un `true`
  configuré, et une exécution forcée (`--force`) ne l’utilise pas.

Les clés inconnues de l’objet `dedup` sont refusées. Les options de la ligne de commande
l’emportent sur le fichier de configuration, qui l’emporte sur les valeurs par défaut.

## Réglages du scan

`tabalyst scan`, `tabalyst report` et leurs fonctions Python lisent l’objet `scan` de chaque
fichier de configuration. L’objet complet est :

```json
{
  "scan": {
    "csv": {"encoding": "auto", "delimiter": ","},
    "json": {
      "collections": null, "discovery_max_depth": 3,
      "flatten": {"enabled": true, "separator": ".", "max_depth": null},
      "arrays": {"mode": "preserve"}
    },
    "excel": {"dataset_path": null, "header_row": null},
    "errors": {"policy": null, "max_locations": 10},
    "values": {
      "null_markers": [],
      "null_markers_case_sensitive": true,
      "missing": ["absent", "null", "empty", "blank", "marker"]
    },
    "normalization": {
      "nfc": true, "trim": true, "collapse_whitespace": true,
      "casefold": true, "strip_accents": true
    },
    "limits": {
      "max_fields": 10000, "max_depth": 64, "max_record_observations": 100000,
      "max_line_bytes": 16777216,
      "max_distinct_per_field": 100000, "max_tracked_values": 2000000,
      "max_stored_value_length": 1000, "max_listed_frequencies": 100,
      "max_samples": 10000, "max_long_samples": 100,
      "long_preview_chars": 200, "max_samples_per_length": 100,
      "max_length_strata": 64, "max_cases_per_class": 5,
      "max_case_lengths": 32, "max_sample_memory": 536870912,
      "max_special_characters": 256, "max_distinct_characters": 1024,
      "max_variant_groups": 100,
      "max_variants_per_group": 20, "max_evidence_examples": 10,
      "max_tracked_records": 2000000, "max_listed_records": 10
    },
    "records": {
      "duplicates": true,
      "sample": {
        "rows": 1000, "edge": 50, "cell_chars": 200,
        "max_bytes": 16777216
      }
    },
    "types": {"minimum_confidence": 0.95},
    "classification": {
      "very_short_max_length": 5, "short_max_length": 20,
      "medium_max_length": 50, "long_max_length": 255
    },
    "detection": {
      "minimum_share": 0.95, "warmup_values": 10000, "probe_interval": 100,
      "rare_share": 0.001
    },
    "detectors": {"number": {"enabled": true}},
    "patterns": [],
    "exposure": {"sensitive_values": "mask"},
    "pattern_inference": {
      "enabled": true, "max_values": 10000,
      "max_families": 16, "max_patterns_per_family": 32,
      "max_patterns": 128, "max_depth": 3,
      "max_value_length": 64, "min_distinct": 2
    },
    "observations": {"enabled": true, "max_items": 1000},
    "random_seed": 42
  }
}
```

Cet exemple règle `exposure.sensitive_values` à `mask` ; la valeur par défaut est `show` (voir
[Valeurs sensibles et échantillonnage](#valeurs-sensibles-et-échantillonnage)). Les autres valeurs
montrées sont celles par défaut.

Les scans et les rapports ne lisent pas les réglages `csv` du premier niveau : réglez le
séparateur et l’encodage dans `scan.csv`, ou passez `--delimiter` et `--encoding`.

### Couches et règles de fusion

De la plus faible à la plus forte priorité : les valeurs par défaut de Tabalyst, pour une source
JSON sans fichier Inspect la collection que détecte [Inspect](../inspect/json.md), l’objet
`scan` de chaque fichier `--config` dans l’ordre donné, le `config` du
[fichier Inspect](../inspect/format.md#config) à côté de la source, puis `--delimiter`,
`--encoding` et `--collection`. Pour un classeur, les couches sont les mêmes, avec
`excel.dataset_path` à la place de `json.collections`.

- Les objets fusionnent clé par clé, y compris `detectors.<id>` : un fichier qui contient
  `{"detectors": {"number": {"enabled": false}}}` garde les autres réglages des nombres.
- Une liste remplace entièrement la liste précédente, comme `null_markers`, `patterns` ou
  `collections`.
- Les clés inconnues sont des erreurs.
- `null` n’est accepté que là où un réglage le permet ; il n’y a pas de syntaxe pour supprimer
  un réglage.

Le document de scan contient la configuration effective et son SHA-256 (`config_sha256`). Un
scan conservé n’est réutilisé que si le contenu de la source, cette configuration, la version de
Tabalyst et la version de la découverte des formes qui a trouvé ses `derived.patterns` sont tous
identiques. Un résultat de la seconde lecture qui valide des formes n’est réutilisé que pour la
même découverte. Un scan conservé dont l’empreinte ne correspond plus à sa configuration, comme
un scan écrit avant l’existence d’un réglage, est périmé et refait.

### Sources et erreurs

- `csv.encoding`, `csv.delimiter` : comme pour les rapports. Le premier enregistrement est
  l’en-tête.
- `json.collections` : pour les fichiers JSON, une liste de chemins absolus de collections comme
  `"$.customers[]"` ou `"$.customers[].orders[]"`. Les chemins doivent se terminer par `[]`,
  être uniques et ne pas se contenir l’un l’autre, et sont conservés sous leur forme canonique
  (`$["orders"][]` devient `$.orders[]`). `null` veut dire qu’aucune collection n’est nommée :
  `tabalyst scan` et `tabalyst report` utilisent alors la collection que sélectionne
  [Inspect](../inspect/json.md), ou s’arrêtent avec le code de sortie `2` quand il ne peut pas
  en sélectionner une. Seule `tabalyst.scan()` transforme `null` en découverte automatique de
  tous les tableaux. Pour un fichier JSONL, la valeur est `null` ou `["$[]"]`. Un fichier qui
  liste `json.collections` est partagé par des sources de tous les formats, donc ce réglage est
  ignoré pour les sources JSONL et Excel d’un lot mixte.
- `excel.dataset_path` : pour les fichiers Excel (`.xlsx`, `.xlsm`), le tableau à lire : une
  feuille, `"$.Sales"`, ou un tableau nommé d’une feuille, `"$.Sales.Orders"`. Un nom qui n’est
  pas un identifiant simple est mis entre guillemets, `"$[\"Q1 2026\"]"`. La valeur est
  conservée sous sa forme canonique. `null` veut dire qu’aucun tableau n’est nommé :
  `tabalyst scan` et `tabalyst report` utilisent alors le tableau que sélectionne
  [Inspect](../inspect/excel.md), ou s’arrêtent avec le code de sortie `2` quand il ne peut pas
  en sélectionner un. `tabalyst.scan()` n’a pas de mode automatique : un classeur sans
  `excel.dataset_path` est une erreur.
- `excel.header_row` : la ligne d’une feuille, comptée à partir de 1, qui contient l’en-tête, à
  la place de celle qui est détectée ; `null` (par défaut) la détecte dans les 50 premières
  lignes. Un entier strict à partir de 1.
- `json.discovery_max_depth` : la profondeur jusqu’où Inspect, et la découverte automatique,
  cherchent des tableaux sous un objet racine.
- `json.flatten` : comment les objets imbriqués deviennent des champs. `enabled` (`true` par
  défaut) ; `separator` (`.` par défaut) joint les clés d’un nom de champ comme `address.city` ;
  c’est un caractère qui n’est ni une lettre, ni un chiffre, ni `_`, ni une espace, ni l’un de
  `[ ] " \ $`. `max_depth` (`null` par défaut, sans limite) compte les segments depuis la racine
  de l’enregistrement, une clé ou `[]` à la fois : `address` vaut 1, `address.city` vaut 2,
  `orders[].amount` vaut 3. Un conteneur (objet ou tableau) à cette profondeur est gardé entier
  comme valeur complexe et son contenu n’est pas analysé : rien n’est perdu, aucun avertissement
  n’est donné, et le rapport le montre comme une colonne de type `complex`. `enabled: false` est
  une profondeur de 1. Le séparateur ne change que les noms affichés : une clé qui le contient
  est écrite `["a/b"]`, et les chemins de jeux de données comme `$.customers[]` utilisent
  toujours `.`. Ce n’est pas `limits.max_depth`, qui protège le lecteur et tronque avec un
  avertissement. Les clés en double ne sont pas cherchées dans le contenu sous la profondeur
  d’aplatissement.
- `json.arrays` (`mode`, seulement `preserve`) : les tableaux n’ajoutent jamais
  d’enregistrements. `ignore` et `explode` sont refusés.
- `errors.policy` : `null` (par défaut) est la valeur par défaut du format de la source,
  `strict` pour CSV et JSON, `tolerant` pour JSONL. `strict` s’arrête au premier enregistrement
  mal formé, comme un enregistrement CSV avec un mauvais nombre de champs, un objet JSON avec
  une clé en double ou une ligne JSONL qui n’est pas du JSON valide. `tolerant` exclut ces
  enregistrements, les compte et marque le scan `partial`. Une syntaxe invalide dans un fichier
  JSON, un texte impossible à décoder et des fichiers illisibles arrêtent le scan avec les deux
  politiques.
- `errors.max_locations` : combien d’emplacements d’enregistrements liste chaque diagnostic.

Les réglages `json.collections`, `json.flatten`, `json.arrays` et `errors.policy` sont ceux que
modifie un [fichier Inspect](../inspect/format.md#config), sous les noms
`structure.dataset_path`, `flatten`, `arrays` et `errors.policy`. Pour un classeur, ce sont
`excel.dataset_path` et `excel.header_row`, sous les noms `structure.dataset_path` et
`structure.header_row`.

### Valeurs et valeurs manquantes

- `values.null_markers` : chaînes qui représentent une valeur manquante, comme `"N/A"`,
  comparées après avoir retiré les espaces autour.
- `values.null_markers_case_sensitive` : réglez-le à `false` pour reconnaître aussi `n/a`.
- `values.missing` : les catégories comptées comme manquantes : `absent` (la clé ou la colonne
  n’existe pas dans un enregistrement), `null`, `empty` (`""`), `blank` (seulement des espaces)
  et `marker`. Chaque composante reste listée dans le résultat.

### Normalisation

Chaque étape peut être désactivée. Elles s’exécutent dans cet ordre : `nfc` (composition
Unicode), `trim`, `collapse_whitespace`, `casefold` et `strip_accents`. Les trois premières
produisent la valeur analytique qu’utilisent les listes et les détecteurs ; toutes les étapes
comptent les valeurs qu’elles changent et groupent les variantes qui deviennent égales, comme
`Montréal` et `MONTREAL`. Les valeurs brutes ne sont jamais modifiées.

### Limites

Les limites bornent la mémoire et la taille de la sortie. Une mesure qui atteint une limite est
marquée `limited` dans le résultat, jamais estimée. Les valeurs au-dessus du maximum sont
refusées avant le début du scan.

| Réglage | Défaut | Maximum | Quand la limite est atteinte |
| --- | --- | --- | --- |
| `max_fields` | 10 000 | 1 000 000 | Les nouveaux chemins de champs d’un jeu de données sont comptés mais pas analysés. |
| `max_depth` | 64 | 1 000 | Le contenu JSON plus profond est compté mais pas analysé. |
| `max_record_observations` | 100 000 | 100 000 000 | L’enregistrement est une erreur, ou est exclu avec `tolerant`. |
| `max_line_bytes` | 16 777 216 (16 Mio) | 268 435 456 (256 Mio) | JSONL seulement : une ligne plus longue n’est pas analysée. C’est une erreur, ou elle est exclue avec `tolerant`. La mémoire nécessaire pour lire une ligne est d’environ 7 à 13 fois sa taille. |
| `max_distinct_per_field` | 100 000 | 50 000 000 | Les valeurs distinctes du champ cessent d’être conservées ; les fréquences et la cardinalité deviennent limitées. |
| `max_tracked_values` | 2 000 000 | 500 000 000 | Valeurs distinctes conservées pour tout le scan ; le plus gros champ est libéré d’abord. |
| `max_stored_value_length` | 1 000 | 1 000 000 | Les valeurs plus longues sont comptées, pas conservées ; un petit échantillon garde un aperçu et une empreinte de certaines. |
| `max_listed_frequencies` | 100 | 100 000 | Valeurs les plus fréquentes listées par champ. |
| `max_samples` | 10 000 | 100 000 | Taille de l’échantillon de valeurs distinctes que le scan garde par champ, avec leurs nombres exacts. |
| `max_long_samples` | 100 | 10 000 | Taille de l’échantillon de textes longs (au-dessus de `max_stored_value_length`) gardé par champ ; 0 n’en garde aucun. |
| `long_preview_chars` | 200 | 1 000 000 | Caractères d’un texte long gardés comme aperçu. Ne dépasse jamais `max_stored_value_length`. |
| `max_samples_per_length` | 100 | 10 000 | Valeurs distinctes gardées par longueur suivie dans les [échantillons par longueur](../scan/format.md#échantillons-par-longueur) ; 0 les désactive. |
| `max_length_strata` | 64 | 10 000 | Longueurs suivies par champ dans les échantillons par longueur ; les autres sont additionnées dans `other` ; 0 les désactive. |
| `max_cases_per_class` | 5 | 100 | Textes d’origine gardés par classe des [cas des règles observées](../scan/format.md#cas-des-règles-observées) (une sorte d’espace, une longueur analytique) ; 0 désactive les cas. |
| `max_case_lengths` | 32 | 256 | Longueurs analytiques suivies par champ dans les cas par longueur ; les autres sont additionnées dans `other` ; 0 les désactive. |
| `max_sample_memory` | 536 870 912 (512 Mio) | 1 099 511 627 776 | Octets, selon un modèle de coût, que peuvent prendre les échantillons de tout le scan ; un échantillon est réduit pour tenir et le dit (`requested_k`, `reason`). |
| `max_top_characters` | 20 | 1 000 | Caractères et séquences d’émojis que la [carte des caractères](../scan/format.md#carte-des-caractères) liste par champ ; 0 désactive la carte. |
| `max_special_characters` | 256 | 100 000 | Caractères spéciaux distincts que le [profil des caractères](../scan/format.md#profil-des-caractères) liste par champ ; au-delà, l’inventaire est `limited` et n’en liste aucun ; 0 le désactive. |
| `max_distinct_characters` | 1 024 | 1 114 112 | Caractères distincts que le profil des caractères compte exactement par champ ; au-delà, le nombre est `limited`. |
| `max_variant_groups` | 100 | 100 000 | Groupes de variantes de normalisation listés par champ. |
| `max_variants_per_group` | 20 | 10 000 | Variantes listées par groupe. |
| `max_evidence_examples` | 10 | 1 000 | Valeurs d’exemple par état de détecteur. |
| `max_tracked_records` | 2 000 000 | 500 000 000 | Enregistrements distincts conservés pour tout le scan afin de trouver les doublons, environ 80 octets chacun ; les enregistrements suivants sont encore comparés à ceux qui sont conservés, donc les nombres de doublons deviennent des bornes inférieures. |
| `max_listed_records` | 10 | 10 000 | Numéros d’enregistrements listés par bloc d’enregistrements. |

`max_distinct_per_field` ne peut pas dépasser `max_tracked_values`, et `max_samples` ne peut pas
dépasser `max_distinct_per_field`. Quand `max_samples` n’est pas réglé, il vaut 10 000, ou
`max_distinct_per_field` quand celui-ci est plus petit ; le document de scan consigne la valeur
en vigueur. Les compteurs, les statistiques et la couverture des détecteurs restent exacts après
qu’une limite est atteinte.

Les deux réglages ont des rôles différents, et ce ne sont pas ceux du rapport :

| Réglage | Outil | Signification |
| --- | --- | --- |
| `scan.limits.max_distinct_per_field` | Scan, et Report par le scan qu’il lance | Valeurs distinctes comptées exactement ; au-delà, la cardinalité est `limited` |
| `scan.limits.max_samples` | Scan | Taille de l’échantillon de valeurs distinctes gardé dans le document de scan |
| `report.value_examples.kept_per_column` | Report | Valeurs d’échantillon que le rapport garde par colonne, au plus 1 000 (100 par défaut) : les plus petites priorités de l’échantillon du scan, donc un sous-ensemble de celui-ci |
| `report.value_examples.*` | Report | Ce que montre le rapport et comment il choisit des exemples parmi les valeurs qu’il a gardées |
| `report.row_sample.start`, `middle`, `end` | Report | Lignes de l’échantillon que le rapport garde et montre : les premières, celles de l’intérieur de plus petite priorité, les dernières (0 à 1 000 chacune, 10 par défaut, jamais plus que ce que le scan a gardé) |

### Enregistrements

- `records.preview` n’existe plus : les premiers enregistrements sont le début de l’échantillon
  de lignes (`records.sample.edge`). Le régler est une erreur qui nomme ce qui le remplace.
- `records.duplicates` : réglez-le à `false` pour sauter la détection des doublons, qui conserve
  une empreinte par enregistrement distinct, jusqu’à `limits.max_tracked_records`. Le nombre de
  doublons est alors `disabled`.
- `records.sample` : l’[échantillon de lignes](../scan/format.md#échantillon-de-lignes) de chaque jeu de
  données. `rows` est sa taille totale (1 000 par défaut, jusqu’à 100 000 ; 0 le désactive),
  `edge` le nombre de premières et de dernières lignes (50 par défaut ; `2 * edge` ne peut pas
  dépasser `rows`, donc le milieu a `rows` - 2 * `edge` lignes), `cell_chars` les caractères
  gardés par cellule (200 par défaut) et `max_bytes` le budget, selon un modèle de coût, des
  lignes gardées par tout le scan (16 Mio par défaut, à partir de 1 Mio). Un échantillon plus
  grand ou des cellules plus larges demandent un budget plus grand ; quand il est dépassé, le
  milieu rétrécit et le document le dit.

### Types et interprétations

- `types.minimum_confidence` : part des valeurs qui doivent concorder pour qu’un champ reçoive
  un type technique comme `integer` ou `date`, sinon `mixed`.
- `detection.minimum_share` : part des valeurs qu’un détecteur doit reconnaître pour devenir une
  interprétation candidate du champ.
- `detection.warmup_values` : 10 000 par défaut, jusqu’à 1 000 000. Les premières valeurs
  distinctes de chaque champ passent par tous les détecteurs. Un détecteur qui n’en a reconnu
  aucune, pas même comme invalide ou ambiguë, est ensuite sauté pour les autres valeurs du
  champ, qui comptent comme `not_tested` dans sa couverture. `number` et `date` ne sont jamais
  sautés. Un champ avec moins de valeurs distinctes est toujours analysé par tous les
  détecteurs. Réglez-le à `0` pour tester chaque valeur avec chaque détecteur, comme avant
  l’existence de ce réglage.
- `detection.rare_share` : 0,001 par défaut, de 0 à 1. Un détecteur qui a reconnu au plus cette
  part des valeurs de la phase d’essai, et aucune dans sa seconde moitié, est sauté aussi : ses
  réactions étaient rares et ont cessé. La valeur par défaut permet 10 valeurs pour une phase
  d’essai de 10 000. Un détecteur qui reconnaît encore des valeurs à la fin de la phase d’essai
  reste actif, comme dans une colonne triée où les correspondances deviennent fréquentes, et de
  même un détecteur sensible qui n’a trouvé que des valeurs invalides. `0` ne saute que les
  détecteurs qui n’ont rien reconnu.
- `detection.probe_interval` : 100 par défaut, jusqu’à 1 000 000. Après la phase d’essai,
  environ une valeur distincte sur ce nombre, choisie par un hachage de la valeur, passe encore
  par tous les détecteurs. Le scan donne un avertissement `detector_skipped_reacted`, qui veut
  dire que les nombres d’un détecteur sauté sont incomplets pour le champ, quand celui-ci
  reconnaît une de ces valeurs de contrôle après n’avoir rien reconnu pendant la phase d’essai
  ou, pour un détecteur rare, quand il reconnaît au moins 10 valeurs de contrôle, plus souvent
  que ne le permet `detection.rare_share`. `0` désactive ces contrôles.

Un détecteur sauté après la phase d’essai peut manquer des valeurs rares qui apparaissent plus
loin dans le fichier, y compris des valeurs sensibles comme une adresse de courriel dans une
colonne de commentaires : une telle valeur ne serait pas masquée. Réglez
`detection.warmup_values` à `0` quand toutes les valeurs sensibles doivent être trouvées.

### Bornes des longueurs de texte

`classification` contient les quatre bornes qui nomment les types Texte d’une colonne : Texte
très court jusqu’à `very_short_max_length` caractères, Texte court jusqu’à `short_max_length`,
Texte moyen jusqu’à `medium_max_length`, Texte long jusqu’à `long_max_length` et Texte très long
au-delà. Le type est décidé sur la médiane exacte des longueurs des valeurs présentes, pas sur
le maximum. Les bornes doivent être des nombres entiers d’au moins 1, strictement croissants.

La section `report.string_analysis` lit les mêmes bornes sur la longueur maximale (voir
[Analyse des textes](#analyse-des-textes)). Ce sont des réglages du scan parce que le type Texte
est écrit dans le document de scan : en changer un change la configuration du scan, donc un scan
conservé est périmé et la source est scannée de nouveau. C’étaient auparavant des réglages de
`report.string_analysis` ; les anciennes clés sont refusées avec leur nouvel emplacement (voir
[Réglages déplacés](#réglages-déplacés)).

### Détecteurs

Chaque détecteur a `enabled` (`true` par défaut) et les réglages ci-dessous. Tout autre
identifiant de détecteur est une erreur.

| Détecteur | Réglages et valeurs par défaut |
| --- | --- |
| `number` | `conventions` : `["dot", "comma"]`, les séparateurs décimaux acceptés ; `ambiguous_convention` : `null`, ou `dot` ou `comma` pour lire d’une seule façon les valeurs comme `1,234` ; `infer_convention` : `true`, les lire dans la convention que prouvent les autres nombres de la colonne ; `min_evidence` : 3, le plus petit nombre de nombres qui doivent la prouver. |
| `date` | `orders` : `["YMD", "MDY", "DMY"]` ; `separators` : `["-", "/", "."]` ; `ambiguous_order` : `null`, ou `MDY` ou `DMY` pour lire d’une seule façon les valeurs comme `02/03/2025` ; `month_languages` : `["en", "fr"]`. |
| `boolean` | `pairs` : `[["true", "false"], ["yes", "no"], ["y", "n"], ["oui", "non"], ["vrai", "faux"]]`. |
| `enumeration` | `minimum_values` : 500 ; `maximum_distinct` : 49 ; `case_sensitive` : `true`. |
| `email` | `max_tracked_domains` : 10 000 ; `max_listed_domains` : 20. |
| `url` | `schemes` : `["http", "https", "ftp"]` ; `www` : `true`, accepter les adresses qui commencent par `www.` ; `max_tracked_hosts` : 10 000 ; `max_listed_hosts` : 20. |
| `phone` | `regions` : `["nanp", "fr"]` ; `nanp` couvre le Canada et les États-Unis. |
| `postal_code` | `regions` : `["ca", "us"]`, codes postaux canadiens et codes ZIP. |
| `currency` | `conventions`, `ambiguous_convention`, `infer_convention` et `min_evidence`, comme pour `number`. |
| `percentage` | `conventions`, `ambiguous_convention`, `infer_convention` et `min_evidence`, comme pour `number`. |
| `quantity` | `conventions`, `ambiguous_convention`, `infer_convention` et `min_evidence`, comme pour `number` ; `max_tracked_units` : 10 000 ; `max_listed_units` : 20. |
| `uuid` | Aucun autre réglage. |
| `ip_address` | `versions` : `["ipv4", "ipv6"]`. |

`ambiguous_convention` et `ambiguous_order` résolvent les valeurs ambiguës. Sans eux, le scan
lit les nombres ambigus comme `1,234` dans la convention que prouvent au moins `min_evidence`
autres nombres de la même colonne, quand aucun ne prouve l’autre ; une virgule décimale prouvée
de cette façon fait aussi lire `1.250` comme 1250. Les réglages de `currency`, `percentage` et
`quantity` ne changent pas le scan, qui ne compte aucun nombre d’un montant : la seconde lecture
les applique aux nombres des valeurs avec une unité, d’après ce que prouve le même détecteur
(`1,250 Kg`, `$1.250`). Les dates ambiguës ne sont lues d’après ce que prouve leur colonne que
dans la seconde lecture (`deep.datetime.infer_order`).

### Formes

`patterns` ajoute vos propres détecteurs, signalés comme `pattern:<id>` :

```json
{
  "scan": {
    "patterns": [
      {
        "id": "customer_number",
        "regex": "C-\\d{4}",
        "description": "Customer number",
        "accepts": ["string"],
        "sensitive": false,
        "max_input_length": 256
      }
    ]
  }
}
```

- `id` : 1 à 64 lettres, chiffres, `_` ou `-`, unique.
- `regex` : une expression régulière Python d’au plus 1 000 caractères qui doit correspondre à
  toute la valeur.
- `accepts` : types natifs testés, parmi `string`, `integer`, `number` et `boolean` ;
  `["string"]` par défaut.
- `sensitive` : `true` masque les champs où la forme est reconnue.
- `max_input_length` : les valeurs plus longues ne sont pas testées ; 256 par défaut, au plus
  10 000.

Au plus 200 formes. Les expressions régulières s’exécutent sans limite de temps : n’utilisez que
des expressions auxquelles vous faites confiance, car certaines peuvent prendre très longtemps
sur certaines valeurs.

### Déduction des formes

Après un scan, les formes de structure de chaque champ de texte sont déduites de ses
échantillons (voir [Formes déduites](../scan/format.md#formes-déduites)). Ce ne sont pas les
formes configurées ci-dessus.

| Réglage | Défaut | Maximum | Signification |
| --- | --- | --- | --- |
| `pattern_inference.enabled` | `true` | | `false` saute la déduction et laisse `derived` hors du document. |
| `pattern_inference.max_values` | 10 000 | 20 000 | Valeurs distinctes d’un champ que lit la découverte. |
| `pattern_inference.max_families` | 16 | 1 024 | Nombre maximal de familles par champ ; les autres sont comptées dans `other`. |
| `pattern_inference.max_patterns_per_family` | 32 | 1 024 | Nombre maximal de formes par famille ; les autres longueurs sont comptées dans un tableau. |
| `pattern_inference.max_patterns` | 128 | 1 024 | Nombre maximal de formes et de nœuds par champ ; les nœuds de plus faible gain partent d’abord. |
| `pattern_inference.max_depth` | 3 | 4 | Niveaux de l’arbre sous une famille : la forme, les nœuds qui lisent les premiers ou les derniers caractères d’un élément, puis les nœuds qui en dépendent. |
| `pattern_inference.max_value_length` | 64 | 1 000 | Les valeurs plus longues ne participent pas et sont comptées comme exclues. |
| `pattern_inference.min_distinct` | 2 | 1 000 | Valeurs distinctes dont un champ a besoin pour qu’on y cherche des formes. |

### Observations

Après un scan, les observations, les anomalies de qualité et les limites de ses faits sont
écrites dans `observations` (voir
[Observations et limites](../scan/format.md#observations-et-limites)).

| Réglage | Défaut | Maximum | Signification |
| --- | --- | --- | --- |
| `observations.enabled` | `true` | | `false` laisse `observations` hors du document. |
| `observations.max_items` | 1 000 | 100 000 | Nombre maximal d’observations, et de limites, qui sont listées ; les nombres des résumés restent complets. |

### Valeurs sensibles et échantillonnage

- `exposure.sensitive_values` : comment les valeurs des champs sensibles (adresses de courriel,
  numéros de téléphone, adresses IP et formes sensibles) apparaissent dans le résultat. `show`
  (par défaut) les garde ; `mask` remplace les lettres par `A` ou `a` et les chiffres par `9` ;
  `hide` retire les valeurs et garde les nombres. Les fichiers d’échantillon gardent toujours
  les valeurs de la source.
- `exposure.detector_keys` : `aggregate` (par défaut) publie les clés que déclarent les
  détecteurs `email`, `phone` et `postal_code` (extension et domaine, région et indicatif
  régional, zone postale) même pour un champ masqué ou caché, sous forme de nombres d’au moins 5
  occurrences, sans exemple ni ligne de l’échantillon ; `mask` les retient pour un tel champ.
- `random_seed` : graine du hachage qui ordonne les échantillons de valeurs, un entier de 0 à
  2^64 - 1, pour que deux scans du même fichier avec les mêmes réglages soient identiques.
