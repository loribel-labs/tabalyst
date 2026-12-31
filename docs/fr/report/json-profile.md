---
title: "Profil JSON"
description: "Structure du profil JSON écrit par tabalyst report : un document de scan avec un bloc report, ses colonnes, ses constats et ses versions."
---

Chaque exécution de `tabalyst report` écrit un profil JSON à côté du rapport HTML, sous le même
nom : `orders.html` vient avec `orders.json`. Pour une source JSON, les noms par défaut sont
`orders.report.html` et `orders.report.json`, pour que le profil ne remplace jamais la source.
Le profil contient le résultat complet de l’analyse ; le rapport HTML est construit à partir de
lui. Utilisez-le pour lire les résultats de Tabalyst dans des scripts ou d’autres outils.

Le profil est écrit sans indentation, sauf si `output.json_indent` vaut `true` dans la
[configuration](../reference/configuration.md#réglages-de-sortie).

Le profil est un [document de scan](../scan/format.md) auquel s’ajoute un bloc `report`. Tout ce
que le scan a mesuré reste là où le scan le met, aux mêmes chemins (`datasets[].fields[]`,
`source`, `config`, `scope`, `diagnostics`), et le bloc `report` ajoute ce que présente le
rapport : ses réglages, le résumé de chaque jeu de données et les projections de ses colonnes.
Un outil qui lit les documents de scan lit aussi le profil : voir
[Lire la base](#lire-la-base).

Le format est **expérimental** : il peut changer de façon incompatible d’une version à l’autre.
Vérifiez toujours d’abord `format_version` et `format_revision`. Cette page décrit le format
`0.2.0`, révision `13`.

## Exemple

Un profil abrégé pour un `orders.csv` de cinq lignes :

```json
{
  "format": "tabalyst.report",
  "format_version": "0.2.0",
  "format_revision": 13,
  "engine": { "...": "versions of the engine and the detectors" },
  "status": "complete",
  "run": { "...": "start, duration and timings of the scan" },
  "source": {
    "format": "csv",
    "name": "orders.csv",
    "size_bytes": 274,
    "sha256": "7d426449...",
    "encoding": "utf-8-sig",
    "csv": { "delimiter": ",", "...": "header, quote, BOM, line ending" }
  },
  "config": { "...": "the effective scan settings" },
  "config_sha256": "e3b0c442...",
  "scope": { "records_read": 5, "records_analyzed": 5 },
  "datasets": [
    {
      "id": "rows",
      "kind": "table",
      "record_count": 5,
      "fields": [ { "id": "column_3", "display": "amount", "...": "facts" } ]
    }
  ],
  "diagnostics": [],
  "report": {
    "generated_at": "2026-10-06T12:00:00Z",
    "generator": { "name": "tabalyst", "version": "0.7.0" },
    "processing_seconds": 0.0098,
    "config": { "string_analysis": {}, "value_examples": {} },
    "base_scan": {
      "format": "tabalyst.scan",
      "format_version": "0.2.0",
      "format_revision": 4,
      "engine_version": "0.7.0",
      "source_sha256": "7d426449...",
      "config_sha256": "e3b0c442...",
      "facts_sha256": "91ab0c55..."
    },
    "datasets": [
      {
        "id": "rows",
        "kind": "table",
        "summary": {
          "row_count": 5,
          "column_count": 6,
          "missing_count": 2,
          "duplicate_row_count": 1
        },
        "date_summary": { "...": "present when a column contains dates" },
        "columns": [
          {
            "id": "column_3",
            "name": "amount",
            "path": "amount",
            "position": 3,
            "inferred_type": "mixed",
            "type_counts": { "number": 3, "text": 1 },
            "type_confidence": 0.75,
            "missing_count": 1,
            "missing_percent": 20.0,
            "distinct_count": 3,
            "examples": ["25.00", "12.50", "not available"],
            "classification": {
              "family": "other",
              "type": "mixed",
              "basis": "fallback",
              "state": "established",
              "traits": [],
              "evidence": [
                {
                  "source": "technical_type",
                  "id": "mixed",
                  "role": "supports",
                  "scope": {
                    "population": "present_values",
                    "of": 4,
                    "partial": false,
                    "accuracy": "exact"
                  }
                }
              ],
              "alternatives": [],
              "rule_version": 5002
            },
            "detectors": []
          }
        ],
        "structure": null,
        "relations": { "...": "deduced relationships" },
        "insights_summary": { "...": "ranked insights summary" },
        "understand": { "...": "figures of the Understand your data group" },
        "guide": { "...": "plain reading of the data" }
      }
    ]
  }
}
```

## Champs du premier niveau

| Champ | Type | Contenu |
| --- | --- | --- |
| `format` | chaîne | `"tabalyst.report"` ; un document de scan a `"tabalyst.scan"` |
| `format_version` | chaîne | Famille du format expérimental, `"0.2.0"` |
| `format_revision` | entier | Révision du rapport dans la famille, augmentée à chaque changement de structure ou de sens |
| `engine`, `status`, `run`, `source`, `config`, `config_sha256`, `scope`, `diagnostics` | | La base du scan, comme dans un [document de scan](../scan/format.md). `config` est la configuration effective du scan, celle qui est consignée dans le document de scan pour un rapport construit avec `--scan`. `source` est le fichier que le scan a lu |
| `datasets` | tableau | Les jeux de données du scan, avec leurs enregistrements et leurs champs : les faits mesurés. Les échantillons des champs sont réduits (voir [Échantillons réduits](#échantillons-réduits)) |
| `derived` | objet | Facultatif : les [formes déduites](../scan/format.md#formes-déduites) du scan, reprises telles quelles parce que les échantillons réduits ne permettent pas de les recalculer |
| `observations` | objet | Facultatif : les [observations et limites](../scan/format.md#observations-et-limites) du scan, reprises telles quelles. Le rapport y lit ses constats de qualité et ses limites (voir [Constats](#constats)) |
| `analyses` | objet | Facultatif : ce que la [seconde lecture](../scan/deep.md) a fait pour ce rapport (voir [`analyses`](#analyses)) |
| `report` | objet | Ce qu’ajoute le rapport (voir ci-dessous) |

## `analyses`

Le rapport lance de lui-même une seconde lecture quand le planificateur trouve une analyse utile
et peu coûteuse, et `--deep` la force. Ce membre dit ce qui s’est passé et contient en entier le
[document de la seconde lecture](../scan/deep-format.md) de l’exécution :

| Champ | Contenu |
| --- | --- |
| `mode` | Qui a décidé : `auto` (le planificateur), `forced` (`--deep`, ou `deep.mode` réglé à `force`) ou `off` (`deep.mode` réglé à `off`) |
| `outcome` | `ran` (des analyses ont été calculées), `reused` (les résultats conservés d’une exécution précédente suffisaient), `nothing_selected`, `disabled`, `unavailable` (des analyses qui ont besoin de la source n’ont pas pu la lire) ou `failed` (une seconde lecture automatique a rencontré une erreur et le rapport s’en passe) |
| `reason` | Pourquoi, pour `disabled`, `unavailable` et `failed` ; une phrase |
| `deep` | Le document de la seconde lecture : son `plan` liste toutes les analyses candidates avec la décision prise et sa raison (gardée, déjà donnée par le scan, ou laissée de côté), et `analyses` contient les résultats, chacun avec son `status` et sa `reason`. Une candidate du plan contient `id`, `analyzer`, `dataset`, `field`, `display`, `partner` (pour une paire de colonnes), `applicability` et `selection` ; ses coûts, son exécution et ses paramètres sont dans le document de la seconde lecture écrit à côté du scan. `plan_id` est l’identité de ce plan entier |

Les résultats comprennent la corrélation des paires de colonnes numériques que le plan a gardées
(`pearson_correlation`, voir
[Corrélation entre deux colonnes](../scan/deep.md#corrélation-entre-deux-colonnes)) : une entrée
d’`analyses` nomme les deux champs (`field` et `partner`) et le plan a un membre `relations` qui
dit quelles colonnes ont été explorées. Les tableaux d’une catégorie selon une caractéristique
(`category_crosstab`, voir [Une catégorie selon une
caractéristique](../scan/deep.md#une-catégorie-selon-une-caractéristique-dune-autre-colonne)) y sont aussi,
avec `partner` la colonne de la caractéristique et `relations.tables` dans le plan, de même que
les nombres d’une colonne par catégorie (`category_stats`, voir [Les nombres d’une colonne par
catégorie](../scan/deep.md#les-nombres-dune-colonne-par-catégorie)), avec `partner` la colonne
numérique et `relations.stats` dans le plan. La distribution des nombres (`numeric_shape`, voir
[La distribution des nombres](../scan/deep.md#la-distribution-des-nombres)) et les parties des
dates (`datetime_parts`, voir [Les parties des dates](../scan/deep.md#les-parties-des-dates))
sont aussi des entrées d’`analyses`, tout comme la dérive d’une colonne le long du fichier
(`position_drift`, voir
[Une colonne le long du fichier](../scan/deep.md#une-colonne-le-long-du-fichier)) et les colonnes
manquantes ensemble (`missing_matrix`, voir
[Colonnes manquantes ensemble](../scan/deep.md#colonnes-manquantes-ensemble)), avec les
combinaisons de valeurs manquantes d’un jeu de données sous le champ `$` (`missing_patterns`,
voir [Combinaisons de valeurs manquantes](../scan/deep.md#combinaisons-de-valeurs-manquantes)), les
longueurs des tableaux et les ensembles de clés des objets d’un fichier JSON (`array_profile` et
`structure_variants`, voir [Tableaux et ensembles de clés dans le
JSON](../scan/deep.md#tableaux-et-ensembles-de-clés-dans-le-json)), les mots et les lignes des textes longs
et leurs empreintes (`text_profile` et `fingerprint_distinct`, voir
[Textes longs](../scan/deep.md#textes-longs)) et les masques et les classes d’une colonne masquée
(`sensitive_forms`, voir [Colonnes sensibles sans aucune
valeur](../scan/deep.md#colonnes-sensibles-sans-aucune-valeur)), qui ne contiennent jamais une
valeur de cette colonne.

Un rapport construit avec `--scan` ne lit aucune source : les analyses qui en ont besoin sont
`skipped` avec la raison `source_not_read`. Un rapport écrit avant l’existence de la seconde
lecture n’a pas d’`analyses`, et son HTML n’a ni section Analyses ni section Seconde lecture. Le
bloc `insights_summary` de chaque jeu de données calcule d’avance, à partir d’`analyses`, les
notes d’intérêt, le classement et les compteurs du résumé, alors que les cartes d’analyse
complètes du HTML sont tirées d’`analyses` au moment de l’affichage et ne sont pas conservées.

## `report`

| Champ | Contenu |
| --- | --- |
| `generated_at` | Date et heure UTC du rapport (ISO 8601) |
| `generator` | `name` (`tabalyst`) et `version` du Tabalyst qui a écrit le rapport |
| `processing_seconds` | Durée du scan et du profil, en secondes ; quand le scan a été fait par une commande précédente (un document de scan donné avec `--scan`, ou un scan à jour réutilisé), la durée du scan consignée dans le document plus le temps de le lire et de construire le profil |
| `config` | Les réglages de présentation : `string_analysis` (`length_distribution_max_length` et `examples_per_length` ; les bornes de longueur sont dans le `config.classification` de la racine), `value_examples` et `row_sample`. Les réglages de l’analyse sont le `config` de la racine. Voir la [configuration](../reference/configuration.md) |
| `base_scan` | L’identité de la base du scan que contient le rapport (voir ci-dessous) |
| `datasets` | Une projection par jeu de données montré, identifiée par l’`id` du jeu de données (voir ci-dessous) |

Un changement des réglages de présentation change `report.config` et rien d’autre : il ne lance
jamais un nouveau scan.

## `base_scan`

| Champ | Contenu |
| --- | --- |
| `format`, `format_version`, `format_revision` | Le format de la base du scan, `tabalyst.scan` à sa propre révision : la `format_revision` de la racine est celle du rapport |
| `engine_version` | Version du moteur qui a scanné |
| `source_sha256`, `config_sha256` | SHA-256 du fichier source et de la configuration du scan |
| `facts_sha256` | SHA-256 des faits de la base : le document sans `run` et sans le contenu des échantillons, de leurs strates par longueur et des échantillons de lignes. Un rapport et le scan dont il vient ont la même valeur, quels que soient leurs réglages de présentation ou la taille de leurs échantillons |

## Lire la base

`tabalyst.scan_document.load_base(path)` lit un document de scan ou un rapport et renvoie le
même modèle `ScanResult` : pour un rapport, la fonction ignore `report`, et elle refuse un
document dont la base n’est pas à la révision actuelle ou ne correspond pas à son `base_scan`.
`load_document(path)` dit aussi si le fichier est un scan ou un rapport et à quoi il peut encore
servir. Un rapport peut être envoyé seul : il est lu et affiché sans le scan ni la source.

## Échantillons réduits

Le rapport garde moins de valeurs d’échantillon que le scan : au plus
`report.config.value_examples.kept_per_column` valeurs distinctes par champ (100 par défaut),
celles de plus petite priorité de hachage : un sous-ensemble de celles du scan avec les mêmes
nombres exacts, et le même quelle que soit la taille de l’échantillon du scan. Chaque bloc
`values.samples` dit combien il en liste, `kept`, sur combien le scan en a échantillonné, `of`.
Dans un scan, `kept` est égal à `of`. Les
[échantillons par longueur](../scan/format.md#échantillons-par-longueur) d’un champ gardent leurs
longueurs, leurs nombres et leur précision, et aucune valeur : chaque strate a `kept` à 0. Les
[cas des règles observées](../scan/format.md#cas-des-règles-observées) gardent leurs nombres
et aucun texte : chaque classe a `kept` à 0 et un `listed` vide.

L’[échantillon de lignes](../scan/format.md#échantillon-de-lignes) d’un jeu de données (`records.sample`)
garde son en-tête et les lignes que demande `report.config.row_sample` : les `start` premières,
les `end` dernières et les `middle` lignes de l’intérieur de plus petites priorités, 10 de
chaque par défaut, un sous-ensemble exact des lignes du scan. `kept` dit combien il en liste et
`of` combien le scan en a échantillonné.

Un rapport dont `kept` est inférieur à `of` s’affiche et se lit comme toute base de scan, mais
il ne peut pas servir d’entrée à un calcul qui lit des échantillons : utilisez pour cela le
document de scan de la source.

## `report.datasets`

Les projections des jeux de données du scan, dans l’ordre où le rapport les montre. Ce sont des
résumés et des choix de présentation calculés à partir des faits de `datasets[].fields[]` : une
colonne a ici l’`id` du champ du scan qu’elle présente. Un fichier CSV a un seul jeu de données,
`rows`, dont les enregistrements sont les lignes du fichier ; un classeur Excel aussi, avec les
lignes du tableau analysé. Un fichier JSON a un jeu de données par collection analysée, comme
`$.customers[]`, en général une seule : la collection sélectionnée par
[Inspect](../inspect/json.md) ou nommée avec `--collection`. Un fichier JSONL a un seul jeu de
données, `$[]`. Les rapports construits par les commandes n’ont pas de jeu de données `$` pour
le reste du document. Voir le [format du scan](../scan/format.md) pour les jeux de données d’un
scan.

| Champ | Type | Contenu |
| --- | --- | --- |
| `id` | chaîne | Identifiant du jeu de données : `rows`, `$` ou un chemin de collection comme `$.customers[]` |
| `kind` | chaîne | `table` (CSV), `document` ou `collection` (JSON) |
| `summary` | objet | Nombres du jeu de données (voir ci-dessous) |
| `date_summary` | objet ou `null` | Nombres de dates du jeu de données, quand au moins une colonne contient des valeurs de date |
| `columns` | tableau | Un profil par colonne, dans l’ordre du fichier pour CSV et dans l’ordre de découverte pour JSON |
| `structure` | objet ou `null` | Chemins d’un jeu de données JSON, conteneurs compris (voir ci-dessous) ; `null` pour les fichiers CSV |
| `table` | objet | Ce qu’affichent pour le jeu de données les tableaux Aperçu des colonnes et Qualité par colonne et les cartes du bilan de qualité : `error_count`, `issue_count`, `observation_count` (colonnes par indicateur), `signals` (une entrée par code de constat et par unité, avec les colonnes derrière son total) et `quality` (colonnes avec des erreurs, avec seulement des points à vérifier et sans constat) |
| `relations` | objet ou `null` | Déductions mathématiques et tableaux de contingence calculés d’avance à partir de `analyses.deep` et des réglages d’exposition des colonnes (voir [`relations`](#relations)) ; `null` seulement dans les profils de la révision `7` ou d’une révision antérieure |
| `insights_summary` | objet ou `null` | Notes d’intérêt, classement et choix des cartes mises en avant, calculés d’avance à partir de `analyses.deep` et des réglages d’exposition des colonnes (voir [`insights_summary`](#insights_summary)) ; `null` seulement dans les profils de la révision `8` ou d’une révision antérieure |
| `understand` | objet ou `null` | Ce qu’affiche le groupe Comprendre les données : les chiffres de la vue d’ensemble, les colonnes par famille et par type, les lignes de l’aperçu des données (voir [`understand`](#understand)) ; `null` seulement dans les profils de la révision `10` ou d’une révision antérieure |
| `guide` | objet ou `null` | La lecture en mots simples des données : résumé, rôle de chaque colonne, ordre des constats, indices et une conclusion par section (voir [`guide`](#guide)) ; `null` seulement dans les profils de la révision `11` ou d’une révision antérieure |

Dans un jeu de données JSON, une colonne est un champ qui contient des chaînes, des nombres, des
booléens ou des nuls, nommé par son chemin : `email`, `address.city`, `orders[].total`. Les
objets et les tableaux eux-mêmes ne sont pas des colonnes, sauf ceux qui sont gardés entiers à
la limite `scan.json.flatten.max_depth`, qui sont des colonnes de type `complex`. Une ligne est
un enregistrement du jeu de données.

## `summary`

Nombres sur tout le jeu de données :

- taille : `row_count` (enregistrements), `column_count`, `cell_count` (les places où une valeur
  pourrait être : une par ligne et par colonne pour CSV ; pour JSON, les occurrences de chaque
  champ plus les objets où il est absent) ;
- valeurs manquantes : `missing_count`, `missing_percent` ;
- normalisation : `trim_count`, `collapse_internal_whitespace_count` ;
- structure : `duplicate_row_count`, `empty_row_count`, `empty_column_count`,
  `constant_column_count` ;
- `duplicate_row_status` : `complete` ; `limited` quand plus de lignes distinctes que
  `scan.limits.max_tracked_records` ont été lues, `duplicate_row_count` étant alors une borne
  inférieure ; ou `disabled` quand `scan.records.duplicates` vaut `false`, `duplicate_row_count`
  étant alors `null` ;
- familles de colonnes : `numeric_column_count`, `date_column_count`, `string_column_count` ;
- distributions des types : `inferred_type_counts`, `inferred_type_percents` et, par
  classification, `type_family_counts`, `type_family_percents`, `type_counts` et
  `type_percents` : colonnes par famille (clé `identifier`) et par type (clé
  `identifier/unique_id`).

Les pourcentages sont des nombres de 0 à 100.

## `columns`

Chaque profil de colonne contient toujours :

| Champ | Contenu |
| --- | --- |
| `id` | Identifiant stable tiré de la position, comme `column_3`. Utilisez-le plutôt que `name`, qui peut être vide ou répété |
| `name` | Texte de l’en-tête pour CSV ; chemin du champ pour JSON |
| `path` | Chemin du champ tel que le scan l’affiche : le texte de l’en-tête pour CSV, un chemin comme `orders[].total` pour JSON |
| `position` | Position dans le fichier pour CSV, dans l’ordre de découverte pour JSON, à partir de 1 |
| `inferred_type` | `empty`, `complex`, `boolean`, `integer`, `number`, `date`, `text` ou `mixed`. Une colonne de dates est `date` même avec plusieurs formats ou des valeurs ambiguës. `complex` est une colonne JSON dont toutes les valeurs présentes sont des objets ou des tableaux gardés entiers à la limite d’aplatissement ; `type_counts` compte alors `object` et `array` |
| `type_counts` | Nombre de valeurs présentes de chaque type |
| `type_confidence` | Part des valeurs présentes acceptées par le type déduit, de 0 à 1. Pour les colonnes `mixed`, la part de la plus grande famille de types ; `null` pour les colonnes `empty` |
| `type_error_count`, `type_error_percent` | Valeurs en dehors du type déduit ; `null` pour les colonnes `mixed`. Le pourcentage porte sur les valeurs analysables (non manquantes) de la colonne |
| `missing_count`, `missing_percent` | Cellules manquantes ; pour JSON, aussi les objets où le champ est absent. Le pourcentage porte sur les cellules de la colonne (les lignes d’un CSV ; pour JSON, les occurrences du champ plus les objets où il est absent) |
| `normalization` | Valeurs changées par chaque étape de normalisation et groupes de variantes (voir ci-dessous) ; les cellules manquantes ne sont pas comptées |
| `distinct_count` | Nombre de valeurs distinctes après normalisation, même pour une colonne masquée ; `null` quand une limite du scan a arrêté le décompte |
| `classification` | La famille et le type de la colonne, avec `basis`, `state`, `traits`, `evidence`, `alternatives` et `rule_version`. C’est la `classification` du champ du scan (voir [Classification](../scan/format.md#classification)), précisée par la seconde lecture quand elle donne un fait qui manquait au scan : un `identifier/id` dont le scan n’a pas pu terminer le nombre de valeurs distinctes devient `identifier/unique_id` quand un nombre exact de la seconde lecture le prouve, celui d’après normalisation en premier (voir [Nombre exact de valeurs distinctes](../scan/deep.md#nombre-exact-de-valeurs-distinctes)). Un rapport sans seconde lecture utilisable contient la classification du scan |
| `summary` | Ce que les tableaux Aperçu des colonnes et Qualité par colonne et les aperçus disent de la colonne, construit avec le rapport et fait de codes et de nombres, jamais d’une phrase : `findings` (`missing`, `errors` et `issues`, chaque constat avec son code, sa classe, son nombre, son unité, sa population, sa part, sa précision et ses exemples déjà passés par l’exposition, et chaque liste avec son état d’évaluation et les contrôles qui la fondent), `overview` (le profil et les faits de sa phrase), `details` (valeurs et mesures représentatives), `values` (les exemples affichés et les occurrences des valeurs, complètes ou échantillonnées, voir `selection`), `finding_details` (les preuves derrière les points à vérifier du tableau des constats : `variants`, les groupes de variantes de graphie, `dates`, les paires de formats qui conviennent aux mêmes valeurs ambiguës avec les valeurs sans ambiguïté pour chaque ordre jour-mois et les formats lus sans aucun doute, `patterns`, la forme dominante et les formes minoritaires avec des exemples pris dans un échantillon (absent pour une colonne masquée ou cachée, qui n’a pas de forme), `lengths`, la longueur dominante et les autres longueurs de la colonne avec leurs nombres et des textes d’exemple de chaque longueur, lus dans les cas du scan (les textes sont masqués ou retenus selon l’exposition ; les longueurs et les nombres non ; `complete` dit que les exemples sont tous les textes distincts de la longueur), `whitespace`, les cellules que chaque étape d’espaces a changées, les cellules exactes de chaque sorte (`kinds` : `leading`, `trailing`, `repeated`, avec `occurrences` et `complete`) et des textes d’exemple de chaque sorte tirés des cas du scan (la valeur garde ses espaces), et `types`, la composition d’une colonne mélangée par type technique avec le type dont elle est le plus proche (des codes et des nombres, aucune valeur) ; un membre est absent quand la colonne n’a pas d’observation de sa règle), `flags` et, pour une colonne d’identifiants seulement, `identifier_uniqueness` (`null` pour toute autre colonne) : si l’ID est unique sur toutes les lignes et après dédoublonnage des lignes, avec les répétitions qu’expliquent des copies exactes de lignes entières et celles qui restent entre des enregistrements distincts (parmi les lignes qui ont un ID quand certains enregistrements n’en ont pas), une lecture indicative `near_unique` de celles qui restent (jamais une garantie), les preuves derrière chaque chiffre et les preuves refusées. Il contient des codes et des entiers exacts, jamais une phrase ni une valeur d’ID, et ne change ni la classification ni `identifier.repetition` (voir la [révision 5](profile-changelog.md#version-020-révision-5)). Les mots sont écrits au moment de construire le rapport |
| `exposure` | `mask`, `hide` ou `show` pour une colonne sensible, la façon dont ses valeurs apparaissent dans `summary` et dans les lignes de l’échantillon de données ; `null` sinon |
| `detectors` | Les détecteurs qui ont reconnu des valeurs de la colonne, dans l’ordre du scan (voir ci-dessous) ; vide quand aucun n’en a reconnu |

`summary.values.selection` vaut `complete` quand toutes les fréquences disponibles sont listées.
Une `enumeration` principale garde cette liste complète même au-dessus de
`report.config.value_examples.full_distribution_max_distinct`, si la mesure des fréquences du
scan est complète. Sinon, le profil utilise un échantillon borné, varié ou aléatoire.

Les statistiques d’une colonne ne sont pas répétées ici : une page de colonne et le rapport HTML
les lisent là où le scan les garde, dans le champ de `datasets` qui a le même `id`.

| Statistiques | Où |
| --- | --- |
| Nombres : `minimum`, `maximum`, `mean`, `median` (limitée quand une limite du scan l’a arrêtée) | `numeric` du champ |
| Dates : nombres de valeurs valides, ambiguës et invalides, formats et indices d’ambiguïté | l’entrée `date` des `detectors` du champ, et `temporal` |
| Texte : statistiques et distribution des longueurs | `string_lengths` du champ |
| Présence, types natifs, détail des valeurs manquantes, première et dernière valeurs | `presence`, `native_types`, `missing` et `values` du champ |

Le rapport montre les dates ambiguës telles que le scan les a trouvées : les indices pour chaque
ordre jour-mois (`DMY`, `MDY`) sont montrés et jamais appliqués, et l’ordre n’est résolu que par
`scan.detectors.date.ambiguous_order`. La seconde lecture les lit d’après ce que prouve la
colonne dans ses propres résultats (`datetime_parts`, `temporal_distribution`), ce que dit la
section Analyses ; les nombres du scan ne changent pas.

## `normalization`

Ce que la normalisation du scan a fait aux valeurs présentes de la colonne. Les valeurs brutes
ne sont jamais changées.

| Champ | Contenu |
| --- | --- |
| `trim_count`, `trim_percent` | Valeurs changées par le retrait des espaces autour. Le pourcentage porte sur toutes les cellules de la colonne, manquantes comprises, donc il est plus bas que la part parmi les valeurs de texte |
| `collapse_internal_whitespace_count`, `collapse_internal_whitespace_percent` | Valeurs changées par la réduction des espaces internes répétées, comptées après le retrait des espaces autour ; même dénominateur que `trim_percent` |
| `stages` | Un élément par étape, dans l’ordre : `raw`, `nfc`, `trim`, `collapse_whitespace`, `casefold`, `strip_accents` (voir ci-dessous) |
| `variant_group_count` | Valeurs normalisées écrites d’au moins deux façons brutes ; `null` sauf si `variant_group_status` vaut `complete` |
| `variant_group_status` | `complete`, `limited` quand une limite du scan a arrêté le décompte et qu’une étape a changé une chaîne, ou `not_applicable` sans valeur de texte |
| `variant_groups` | Les plus grands groupes (`scan.limits.max_variant_groups`), chacun avec sa clé de comparaison `key`, son nombre d’occurrences `count`, `distinct_count` (graphies brutes), `variants` (`value` et `count`, au plus `scan.limits.max_variants_per_group`) et `truncated` ; masqués pour une colonne sensible, vides quand elle est cachée |
| `variant_groups_truncated` | `true` quand il y a plus de groupes que ceux qui sont listés |

Chaque élément de `stages` a :

| Champ | Contenu |
| --- | --- |
| `stage` | Nom de l’étape ; `raw` décrit les valeurs telles qu’elles sont lues |
| `enabled` | `false` quand l’étape est désactivée dans `scan.normalization` |
| `changed_count`, `changed_percent` | Valeurs que l’étape a changées, à partir de l’étape active précédente ; `null` pour `raw` et les étapes désactivées |
| `distinct_count` | Valeurs distinctes après l’étape ; `null` sauf si `distinct_status` vaut `complete`. Une étape qui n’a rien changé a le nombre de la précédente, même quand le scan l’a limité (voir [Étapes de normalisation](../scan/format.md#étapes-de-normalisation)) |
| `distinct_status` | `complete`, `limited`, `not_applicable` (aucune valeur) ou `disabled` |

Un groupe de variantes est une équivalence pour l’analyse, comme `Montréal`, `montreal` et
`MONTREAL`, pas la preuve que les valeurs veulent dire la même chose.

## `detectors`

Chaque élément décrit ce qu’un détecteur du scan a reconnu dans la colonne. Les détecteurs qui
ont reconnu des valeurs ou qui en ont trouvé d’ambiguës ou d’invalides sont listés, de même que
ceux qui ont échoué.

| Champ | Contenu |
| --- | --- |
| `id` | Identifiant du détecteur, comme `email`, `date` ou `pattern:order_id` |
| `status` | `complete`, ou `failed` quand le détecteur s’est arrêté sur une erreur |
| `primary` | `true` pour l’interprétation principale du scan, le seul détecteur qui a atteint `scan.detection.minimum_share` |
| `eligible_count` | Valeurs que le détecteur pouvait examiner |
| `matched_count`, `matched_percent` | Valeurs reconnues, et leur part des valeurs éligibles |
| `ambiguous_count` | Valeurs avec plus d’une lecture, comme `01/02/2026` |
| `invalid_count` | Valeurs de la bonne forme mais au contenu impossible, comme `2026-02-30` |
| `formats` | Formats trouvés, chacun avec `format`, `count` et `percent` des valeurs éligibles |
| `coverage` | Couverture complète du scan, avec les nombres de valeurs testées, non testées et non reconnues ; `null` pour un détecteur en échec |
| `evidence` | Exemples exposés, en nombre borné, de valeurs reconnues, ambiguës, invalides et non reconnues ; `null` pour un détecteur en échec |
| `details` | Métadonnées du scan propres au détecteur, soumises à l’exposition |
| `adaptive` | Métadonnées sur les sauts et les contrôles de la détection adaptative, s’il y a lieu |

## Constats

Les projections ne contiennent aucune liste de problèmes : le rapport lit les constats du scan,
que le document contient tels quels. Ce sont les mêmes dans le bloc `observations` et dans les
pages du rapport HTML.

- **Anomalies de qualité et remarques.** `observations.items` liste ce que le scan a trouvé,
  chaque élément avec une `rule`, un `status` (`confirmed_issue`, `candidate_anomaly` ou
  `informational`), le `field` et le `dataset` concernés, un `count` sur `of` et son `accuracy`
  (`exact`, `lower_bound` ou `sample`). Une colonne a des anomalies de qualité quand un élément
  sur son `field` est un problème confirmé ou une anomalie possible ; une remarque, comme des
  valeurs manquantes, n’en est pas une. Voir
  [Observations et limites](../scan/format.md#observations-et-limites).
- **Limites.** `observations.limits` liste ce que le scan n’a pas pu établir : `measure` (sa
  place dans le résultat du scan, comme `values.cardinality`, `numeric.median` ou
  `structure.paths`), `reason` (comme `distinct_limit`, `global_budget`, `value_too_long`,
  `field_limit`, `record_budget` ou `memory_budget`), `limit` et `lower_bound`, un minimum
  prouvé quand il y en a un. Une mesure limitée n’est jamais présentée comme exacte.
- **Diagnostics.** `diagnostics`, à la racine, sont les événements techniques du scan, comme les
  enregistrements exclus : `code`, `level`, `message`, `count`, `dataset` (`null` pour tout le
  scan), `field` et jusqu’à `scan.errors.max_locations` `locations`.
- **Nombres de structure.** `datasets[].structure.untracked_observations` compte les valeurs
  sous des chemins au-delà de `scan.limits.max_fields` et `depth_truncated_observations` les
  valeurs plus profondes que `scan.limits.max_depth`, comptées mais pas analysées.
- **Lignes.** `datasets[].records.sample.rows` liste les lignes que montre le rapport, chacune
  avec son numéro logique `record`, ses `origins` (`start`, `middle`, `end`) et ses `values` par
  identifiant de champ.

Sans bloc `observations` (`scan.observations.enabled` vaut `false`), le rapport dit que les
constats ne sont pas calculés ; il ne les reconstruit pas.

## `structure`

La forme d’un jeu de données JSON ; `null` pour les fichiers CSV.

| Champ | Contenu |
| --- | --- |
| `record_types` | Nombre d’enregistrements de chaque type natif, comme `{"object": 60}` |
| `path_count` | Nombre de chemins ; `null` quand `path_status` vaut `limited` |
| `path_status` | `complete`, ou `limited` quand le jeu de données a plus de chemins que `scan.limits.max_fields` |
| `max_depth_seen` | Profondeur de la valeur analysée la plus profonde |
| `fields` | Un élément par chemin, dans l’ordre de découverte, conteneurs compris (voir ci-dessous) |

Chaque élément de `fields` a :

| Champ | Contenu |
| --- | --- |
| `id` | Identifiant du champ du scan |
| `path` | Chemin depuis l’enregistrement, comme `orders[].total` |
| `depth` | Nombre de segments du chemin : `orders[].total` a une profondeur de 3 |
| `parent` | Chemin du champ parent, `null` à la racine de l’enregistrement |
| `native_types` | Occurrences de chaque type JSON : `object`, `array`, `string`, `integer`, `number`, `boolean`, `null` |
| `occurrences` | Valeurs trouvées à ce chemin |
| `parent_type` | `record`, `object`, ou `array` pour les éléments d’un tableau |
| `parent_count`, `present_count`, `absent_count` | Parents qui pourraient contenir le champ, ceux qui l’ont et ceux qui ne l’ont pas ; `absent_count` vaut `null` pour les éléments d’un tableau |
| `present_percent` | Part des parents qui ont le champ ; `null` pour les éléments d’un tableau, qui comptent des éléments |
| `collection` | Pour un tableau analysé comme son propre jeu de données, l’identifiant de ce jeu de données |
| `arrays` | Pour les tableaux : `count`, `empty_count`, `minimum_length`, `maximum_length`, `mean_length` et `item_count` ; `null` sinon |
| `column` | `true` quand le champ est aussi listé dans `columns` |

## `relations`

Des déductions mathématiques déterministes construites pour chaque jeu de données à partir de
`analyses.deep` (`category_crosstab` et `pearson_correlation`) et des réglages d’exposition des
colonnes (`mask`/`hide`). Ce bloc contient des codes, des identifiants de colonnes, des nombres,
des rapports et des matrices de contingence préparées, jamais de texte en langage naturel ni
d’affirmation de cause. La section HTML **Relations** lit directement ce bloc sans
recalculer les notes ni les groupes.

```json
{
  "status": "complete",
  "available": true,
  "summary": {
    "equivalence_class_count": 1,
    "categorical_count": 3,
    "primary_count": 1,
    "secondary_count": 2,
    "correlation_count": 1,
    "primary_correlation_count": 1,
    "withheld_count": 0
  },
  "equivalence_classes": [
    {
      "id": "eq:01",
      "canonical_column_id": "column_1",
      "member_column_ids": ["column_1", "column_2"],
      "cardinality": 3,
      "relation_ids": [
        "category_crosstab:rows:column_1>column_2:value"
      ]
    }
  ],
  "categorical": [ { "id": "...", "tier": "primary" } ],
  "correlations": [ { "id": "...", "tier": "primary" } ],
  "exploration": { "tables": [], "pairs": [] }
}
```

| Champ | Contenu |
| --- | --- |
| `status` | `complete` quand il y a des déductions, `empty` quand aucune relation utilisable n’a été trouvée, ou `unavailable` quand `analyses.deep` ne s’est pas exécuté |
| `available` | `true` quand `categorical` ou `correlations` a au moins une entrée |
| `summary` | Nombres agrégés : `equivalence_class_count`, `categorical_count`, `primary_count`, `secondary_count`, `correlation_count`, `primary_correlation_count` et `withheld_count` (analyses omises parce qu’une colonne est `mask` ou `hide`) |
| `equivalence_classes` | Composantes connexes des bijections exactes de valeurs `1-1` (`feature` `"value"`, aucune exception, `purity_forward == 1.0`, `purity_reverse == 1.0`, au moins deux classes non vides, axes `other` vides), chacune avec son `canonical_column_id` déterministe, ses `member_column_ids` ordonnés, sa `cardinality` et ses `relation_ids` |
| `categorical` | Éléments `category_crosstab` préparés (`primary` d’abord, puis `secondary`) avec `relation_kind` (`equivalence`, `functional_dependency`, `near_functional`, `association`), `tier`, `tier_reasons`, `strength_code`, `low_signal`, les liens de redondance du graphe (`mirror_of`, `equivalent_via`, `transitive_via`, `redundant_feature_of`), les métriques exactes (`baseline`, `purity_forward`, `purity_reverse`, `lift = purity_forward - baseline`, `cramers_v`, `corrected_cramers_v`, `stable`, `low_share`), les `classes` et les `rows` normalisées (chaque cellule avec `count`, `share`, `dominant`, `exception`), `exceptions`, `rules` et `provided_rules` |
| `correlations` | Paires `pearson_correlation` terminées avec `strength_code` (`negligible`, `weak`, `moderate`, `strong`), `low_signal` et `tier` (`primary` ou `secondary`) |
| `exploration` | Nombres structurés de l’exploration du planificateur (`tables`, `pairs`) pour le jeu de données |

Une relation `categorical` a `low_signal: true` quand `lift < 0.02`, quand `stable` vaut `false`
sans `rules` candidates, ou quand `corrected_cramers_v` vaut `null`. Son `tier` est `secondary`
dès que `tier_reasons` n’est pas vide (`redundant_feature`, `redundant_mirror`,
`equivalent_member`, `transitive_relation`, `low_lift`, `unstable_no_rule`, `undefined_score`),
et `primary` sinon.

Tout `category_crosstab` ou `pearson_correlation` qui concerne une colonne dont `exposure` vaut
`mask` ou `hide` est omis de `equivalence_classes`, `categorical` et `correlations` et compté
dans `summary.withheld_count`.

## `insights_summary`

Des notes d’intérêt déterministes, un classement global et le choix des cartes mises en avant,
construits pour chaque jeu de données à partir de `analyses.deep` et des réglages d’exposition
des colonnes (`mask`/`hide`). Ce bloc contient des codes fermés, des identifiants, des nombres
et des notes d’intérêt normalisées dans `[0.0, 1.0]`, jamais de texte en langage naturel. La
section HTML **Analyses** lit directement ce bloc sans recalculer l’intérêt ni reclasser les
cartes.

```json
{
  "status": "complete",
  "available": true,
  "max_featured": 5,
  "max_featured_per_family": 2,
  "summary": {
    "total_cards": 12,
    "dataset_cards": 1,
    "column_cards": 11,
    "featured_cards": 5,
    "families_count": 4,
    "columns_covered": 8,
    "withheld_count": 0,
    "by_family": [
      {
        "family": "drift",
        "count": 4,
        "featured_count": 2,
        "max_salience": 0.771751
      }
    ]
  },
  "dataset_items": [ { "card_id": "...", "rank": 0 } ],
  "column_items": [
    {
      "card_id": "...",
      "family": "drift",
      "scope": "both",
      "column_ids": ["column_1"],
      "salience": 0.771751,
      "featured": true,
      "rank": 1,
      "metric_code": "cramers_v",
      "metric_value": 0.771751,
      "accuracy": "exact",
      "count": 100000,
      "secondary_count": 1240,
      "withheld_exposure": false
    }
  ]
}
```

| Champ | Contenu |
| --- | --- |
| `status` | `complete` quand il y a des éléments, `empty` quand aucune analyse admissible au rapport n’a été produite, ou `unavailable` quand `analyses.deep` ne s’est pas exécuté |
| `available` | `true` quand `summary.total_cards > 0` |
| `max_featured`, `max_featured_per_family` | Plafonds de sélection appliqués à `column_items` (`5` au total, `2` par famille) |
| `summary` | Compteurs du jeu de données : `total_cards`, `dataset_cards`, `column_cards`, `featured_cards`, `families_count`, `columns_covered`, `withheld_count` et `by_family` (`family`, `count`, `featured_count`, `max_salience`) |
| `dataset_items` | Éléments qui portent sur le jeu de données (`missing`, `structure` de la racine), ordonnés par famille et par `card_id`, avec `rank: 0` et `featured: true` |
| `column_items` | Éléments qui portent sur des colonnes (`scope: "both"`), triés de façon déterministe par `(-salience, family_order, min_column_position, card_id)` avec `rank` `1..N` |

Chaque élément de `dataset_items` et de `column_items` contient `card_id` (qui correspond à
l’identifiant de la carte affichée), `analysis_id`, `family`, `scope`, `column_ids`, `analyzer`,
`salience`, `featured`, `rank`, un `metric_code` fermé, `metric_value`, `accuracy`, `count`,
`secondary_count` et `withheld_exposure`.

Les règles d’exposition sont celles des cartes affichées : les colonnes retenues (`mask` ou
`hide`) n’écrivent jamais de valeur brute ni d’empreinte et règlent `withheld_exposure: true`
(comptées dans `summary.withheld_count`) ; `sensitive_forms` (`forms`) est omis et compté dans
`withheld_count` quand `exposure` vaut `hide`, et les éléments `missing` omettent les membres
retenus.

## `understand`

Les chiffres du premier groupe du rapport, Comprendre les données, calculés une seule fois pour
chaque jeu de données. Ce bloc contient des codes, des nombres, des parts et des identifiants de
colonnes, jamais une phrase : la page l’affiche tel quel.

```json
{
  "rule_version": 2,
  "overview": {
    "records": 100000,
    "columns": 34,
    "cells": 3400000,
    "present_cells": 2977831,
    "missing_cells": 422169,
    "completeness": 0.8758,
    "size_bytes": 26315510,
    "duplicate_records": { "status": "complete", "count": 8 },
    "empty_records": 0
  },
  "composition": {
    "families": [
      {
        "family": "numeric",
        "count": 4,
        "share": 0.1176,
        "types": [
          {
            "type": "integer",
            "count": 2,
            "column_ids": ["column_3", "column_8"]
          }
        ],
        "column_ids": ["column_3", "column_8"]
      }
    ],
    "technical": [
      { "type": "text", "count": 24, "share": 0.7059, "declined": true }
    ]
  },
  "highlights": {
    "max_items": 16,
    "shown_items": 8,
    "glance_items": 6,
    "items": [
      {
        "code": "record_identifier",
        "column_ids": ["column_1"],
        "params": {
          "interpretation": "unique_after_row_deduplication"
        },
        "accuracy": "exact",
        "target": { "section": null, "column_id": "column_1" }
      }
    ],
    "withheld": []
  },
  "distributions": {
    "max_items": 12,
    "shown_items": 6,
    "items": [
      {
        "column_id": "column_22",
        "family": "temporal",
        "kind": "periods",
        "total": 90138,
        "accuracy": "exact",
        "source": "scan",
        "period": "1y",
        "bars": [
          {
            "label": "2016",
            "start": 2016,
            "end": 2016,
            "count": 1923,
            "share": 0.021334,
            "relative": 0.1403
          }
        ],
        "other": null
      }
    ],
    "skipped": []
  },
  "preview": { "row_count": 5, "records": [1, 2, 3, 4, 5] }
}
```

| Champ | Contenu |
| --- | --- |
| `rule_version` | Version des règles qui construisent ce bloc |
| `overview.records`, `overview.columns` | Enregistrements et colonnes du jeu de données |
| `overview.cells` | Toutes les positions de cellules analysées : enregistrements fois colonnes pour un tableau ; pour JSON, occurrences des champs plus positions absentes sous les objets parents |
| `overview.present_cells`, `overview.missing_cells` | Cellules avec une valeur et cellules sans valeur |
| `overview.completeness` | Part des cellules présentes, dans `[0, 1]` avec six décimales, jamais arrondie à `1` tant qu’une cellule manque ni à `0` tant qu’une cellule est présente ; `null` quand le jeu de données n’a aucune cellule |
| `overview.size_bytes` | Taille du fichier source quand le jeu de données est le fichier entier (CSV, JSON Lines) ; `null` pour une collection d’un fichier JSON ou une feuille d’un classeur |
| `overview.duplicate_records` | Enregistrements exactement en double après la première occurrence : `status` vaut `complete`, `limited` (`count` est une borne inférieure) ou `disabled` (`count` vaut `null`) |
| `overview.empty_records` | Enregistrements sans valeur dans aucune colonne |
| `composition.families` | Une entrée par famille de classification, la plus grande d’abord : `count` et `share` des colonnes, ses `types` (chacun avec son nombre et ses colonnes) et ses `column_ids` dans l’ordre du fichier |
| `composition.technical` | Une entrée par type technique (`inferred_type`), le plus grand d’abord, avec son nombre et sa part des colonnes, et ses `types` : les types de classification de ses colonnes (`family`, `type`, `count`, `column_ids`), les plus grands d’abord, et `declined` : faux quand son seul type a le même code que le type technique (Entier pour le type `integer`), pour que la page n’affiche pas de ligne de types en dessous |
| `highlights.items` | Les Faits marquants, au plus `max_items`, dont la page montre les `shown_items` premiers (et la Vue d’ensemble les `glance_items` premiers comme faits clés) : un de chaque code d’abord, dans l’ordre des codes (ci-dessous), puis les autres candidats de chaque code à tour de rôle (`measure` pour une colonne numérique d’un type de mesure autre que la principale) : `column_ids` les colonnes qu’il nomme, `params` ses chiffres et ses valeurs, `accuracy` (`exact`, `lower_bound`, ou `approximate` quand un chiffre est estimé, comme une médiane lue dans des classes), `target` la colonne (`column_id`) ou la section (`section`) qui le montre en entier |
| `highlights.withheld` | Candidats laissés de côté, avec `reason` : `exposure` (une colonne masquée ou cachée) ou `cap` (au-delà de `max_items`) |
| `distributions.items` | Les Distributions principales, au plus `max_items`, dont la page montre les `shown_items` premières : jusqu’à deux `categories` (les cinq valeurs les plus fréquentes et `other`), un `histogram` de la mesure principale (au plus 12 intervalles, de la seconde lecture ; `equal_ranges` vaut `false` quand le dernier intervalle est plus étroit que les autres) et un `periods` de la colonne de dates principale (par année, ou par tranches de cinq ans au-delà de 30 ans, la dernière période s’arrêtant à la dernière année observée), puis les autres catégories, les colonnes numériques d’un type de mesure (jamais un entier simple, souvent un code) et les colonnes de dates à tour de rôle. `family` est la famille de classification de la colonne. Chaque barre a son `count`, sa `share` du `total` (6 décimales, jamais arrondie à `0` ou à `1` quand elle ne l’est pas) et sa hauteur `relative` à la plus grande barre |
| `distributions.skipped` | Candidates non dessinées, avec `reason` : `no_histogram`, `unequal_bins`, `no_years` ou `single_year` |
| `preview.row_count` | Lignes que l’Aperçu des données montre d’abord |
| `preview.records` | Numéros d’enregistrement de ces lignes |

Les parts sont arrondies à six décimales, et `relative` à quatre. Une famille ou un type sans colonne est laissé de côté.

Les codes de `highlights`, dans leur ordre : `record_identifier` (une colonne qui identifie
chaque enregistrement), `temporal_coverage` (l’étendue de la colonne de dates principale :
`minimum`, `maximum`, `years`, `days`), `category_concentration` (deux valeurs qui forment au
moins la moitié d’une catégorie : `values`, `share`), `equivalent_columns` (`cardinality`),
`determined_by` (une colonne qui en fixe une autre, ou sa `feature`, sur tous les
enregistrements : `rows_examined`), `main_measure` (`minimum`, `median`, `maximum`),
`complete_columns`, `constant_columns` et `empty_columns` (`count`, `of`). Une colonne dont
l’exposition est `hide` ne donne jamais de valeur.

## `guide`

La lecture en mots simples du jeu de données, calculée une seule fois à partir des autres
membres. Ce bloc contient des codes, des chiffres, des identifiants de colonnes et les valeurs
que permet l’exposition, jamais une phrase : le rapport en tire ses phrases.

```json
{
  "rule_version": 2,
  "brief": [
    {
      "code": "contents",
      "column_ids": [],
      "params": { "records": 100000, "columns": 34 }
    }
  ],
  "columns": [
    {
      "column_id": "column_32",
      "role": "measure",
      "use": "measure",
      "params": {},
      "notes": [
        { "code": "mostly_empty", "params": { "missing": 0.87187 } }
      ]
    }
  ],
  "uses": [
    { "use": "measure", "column_ids": ["column_32"] }
  ],
  "themes": [
    {
      "theme": "validity",
      "state": "detected",
      "findings": [
        {
          "code": "semantic.invalid",
          "cls": "error",
          "total": 28,
          "unit": "occurrences",
          "lower_bound": false,
          "columns": 2
        }
      ],
      "column_ids": ["column_16", "column_18"],
      "incomplete_columns": 0
    }
  ],
  "priorities": [
    {
      "code": "semantic.invalid",
      "cls": "error",
      "level": "fix",
      "total": 28,
      "unit": "occurrences",
      "lower_bound": false,
      "share": 0.000147,
      "column_ids": ["column_16", "column_18"],
      "params": {}
    }
  ],
  "shown_priorities": 4,
  "clues": [
    {
      "code": "placeholder_date",
      "column_ids": ["column_23"],
      "params": {
        "end": "last",
        "year": 9999,
        "count": 2,
        "next_year": 2027
      }
    }
  ],
  "shown_clues": 6,
  "more_clues": 0,
  "sections": [
    {
      "section": "limits",
      "code": "limits_effect",
      "column_ids": [],
      "params": { "count": 7, "columns": 7 }
    }
  ]
}
```

| Champ | Contenu |
| --- | --- |
| `rule_version` | Version des règles qui construisent ce bloc |
| `brief[]` | Faits du résumé, dans l’ordre de lecture : `contents`, `record_key`, `families`, `time_span`, `complete` ou `completeness_concentrated` ou `completeness_spread`, `duplicates`, `repeated_information`, `quality`, `start_with`. Un fait qui ne s’applique pas est absent |
| `columns[].role` | À quoi peut servir la colonne : `key`, `reference`, `category`, `yes_no`, `constant`, `measure`, `whole_number`, `date`, `time`, `contact`, `place`, `web`, `text`, `repeated_text`, `mixed`, `empty` ou `unknown`. Il découle de la [classification](../scan/format.md#classification) et ne la remplace jamais |
| `columns[].notes[]` | `mostly_empty` (au moins la moitié des cellules sans valeur), `partly_empty` (au moins 5 %), `dominant_value` (une valeur en occupe au moins 90 %), `even_values`, `average_above` ou `average_below` (la moyenne vaut au moins 1,25 fois la médiane, ou l’inverse), `average_close`, `placeholder_date`, `withheld` (colonne masquée ou cachée) |
| `columns[].use` | Le rôle en cinq groupes : `identify` (`key`, `reference`), `group` (`category`, `yes_no`, `repeated_text`, `place`), `measure` (`measure`, `whole_number`), `time` (`date`, `time`) ou `describe` (`contact`, `web`, `text`) ; `null` pour `constant`, `mixed`, `empty` et `unknown` |
| `uses[]` | Les colonnes de chaque usage qui en a au moins une |
| `themes[]` | Toujours cinq, dans cet ordre : `completeness`, `uniqueness`, `validity`, `consistency`, `rare_values` |
| `themes[].state` | `detected`, `none_detected` (chaque contrôle applicable est allé au bout), `partial` (rien trouvé, mais des valeurs n’ont pas été contrôlées), `not_assessed` ou `not_applicable` |
| `themes[].findings[]` | Une entrée par code, classe et unité de constat, jamais additionnées. `completeness` compte `missing.values` et `presence.empty_column` avec la classe `information` : une valeur manquante n’est ni une erreur ni un point à vérifier. `uniqueness` ajoute `records.duplicates`, dont `columns` vaut 0 |
| `themes[].incomplete_columns` | Colonnes qu’un contrôle du thème n’a pas entièrement examinées |
| `priorities[]` | Une entrée par code de constat et par unité de `table.signals`, plus `records.duplicates` ; ordonnées par niveau, puis par part, puis par nombre |
| `priorities[].level` | `fix` (une erreur), `decide` (demande une réponse sur la source), `clean` (une règle simple suffit) ou `check` (inhabituel, peut-être juste) |
| `priorities[].share` | Part des valeurs contrôlées ; `null` pour un constat compté en groupes |
| `clues[]` | `placeholder_date`, `rare_negative` (au plus 1 % des nombres), `extreme_high` (un maximum d’au moins 100 fois la médiane), `near_miss_values` (une valeur au moins 100 fois plus rare que celle à laquelle elle ressemble), `empty_together` (plusieurs colonnes avec le même nombre de cellules sans valeur), `mostly_empty` |
| `shown_priorities`, `shown_clues` | Combien le rapport en montre avant qu’on ouvre les autres |
| `more_clues` | Indices au-delà des 24 que garde le profil |
| `sections[]` | Une conclusion par section du rapport : `section` est son ancre |

Une colonne masquée ou cachée ne donne aucune valeur à ce bloc : elle a un rôle, sa part de
cellules vides et la note `withheld`.

## Grands entiers

Les compteurs et les statistiques numériques sont des entiers JSON écrits avec tous leurs
chiffres, même au-delà de 2^53 (9 007 199 254 740 992). Le rapport HTML les écrit exactement et
les compare exactement. Un outil qui lit le fichier avec `JSON.parse` en JavaScript arrondit les
entiers au-delà de 2^53 : utilisez un analyseur qui garde les grands entiers (par exemple en les
lisant comme `BigInt`), ou lisez le fichier dans un langage dont les entiers n’ont pas de limite
de taille.

## Versions

- `format_version` nomme la famille du format expérimental. La valeur actuelle est `"0.2.0"`.
- `format_revision` augmente à chaque changement de structure ou de sens. Elle ne change pas
  pour l’apparence du rapport ni pour les gains de performance.
- Les révisions peuvent être incompatibles, et aucune migration n’est fournie. Voir le
  [Journal des modifications du profil JSON](profile-changelog.md).

Le profil contient des valeurs du fichier source, dans les `examples` du rapport, et dans les échantillons et l’échantillon de lignes de la base ; seules les colonnes
sensibles peuvent y être masquées (`scan.exposure.sensitive_values`). Partagez-le comme vous
partageriez les données.
