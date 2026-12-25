---
title: "Format du scan"
description: "Structure du document JSON écrit par tabalyst scan, avec son premier niveau, ses jeux de données, ses champs, ses enveloppes de mesure, ses détecteurs et ses diagnostics."
---

`tabalyst scan data.csv` écrit par défaut un `scan.json` réutilisable ; `-o` et `-d` exportent
un `<stem>.scan.json` autonome. Les deux sont des documents JSON qui décrivent chaque champ de
la source. Cette page décrit le format `tabalyst.scan`, version `0.2.0`, révision `4`. Le format
est **expérimental** : il peut changer de façon incompatible d’une version à l’autre. Vérifiez
toujours d’abord `format`, `format_version` et `format_revision` ; les changements sont listés
dans le [Journal des modifications du format du scan](format-changelog.md).

## Premier niveau

```json
{
  "format": "tabalyst.scan",
  "format_version": "0.2.0",
  "format_revision": 4,
  "engine": {
    "version": "0.7.0",
    "normalization_version": 1,
    "detectors": {"number": 1, "date": 1, "email": 1, "...": 1},
    "classification": {"catalogue": 5, "names": 2}
  },
  "status": "complete",
  "run": {
    "started_at": "2026-10-06T12:00:00Z",
    "duration_seconds": 0.0023,
    "timings": {
      "reading": 0.0009,
      "analysis": 0.001,
      "finalize": 0.0003,
      "derived": 0.0,
      "other": 0.0001
    },
    "workers": 1,
    "peak_memory_bytes": 58720256
  },
  "source": {
    "format": "csv",
    "name": "orders.csv",
    "size_bytes": 63,
    "modified_at": "2026-09-27T05:06:40.930099Z",
    "sha256": "fe7a56e5...",
    "encoding": "utf-8-sig",
    "shape": {
      "lines": 4,
      "records": 3,
      "columns": 3,
      "fields": 3,
      "datasets": 1,
      "cells": 9,
      "missing_cells": 0,
      "records_with_missing": 0,
      "empty_records": 0,
      "duplicate_records": 0
    },
    "csv": {
      "delimiter": ",",
      "quote": "\"",
      "header": ["id", "amount", "email"],
      "bom": true,
      "line_ending": "lf"
    }
  },
  "config": {"...": "effective scan configuration"},
  "config_sha256": "030617af...",
  "scope": {
    "collections": null,
    "records_read": 3,
    "records_analyzed": 3,
    "records_excluded": 0,
    "exclusions": {}
  },
  "datasets": [],
  "diagnostics": []
}
```

- `engine` : la version de Tabalyst, la version de la normalisation et la version de chaque
  détecteur qui s’est exécuté.
- `status` : `complete` quand tous les enregistrements de la portée ont été analysés, `partial`
  quand des enregistrements ont été exclus sous la politique d’erreurs `tolerant`. Un fichier
  qui ne peut pas être lu ne produit aucun document.
- `run` : ce qui varie d’une exécution à l’autre sur la même source, séparé de la description
  des données. `started_at` et `duration_seconds` donnent l’heure et le temps de traitement.
  `timings` répartit la durée en secondes : `reading` (lecture et décodage de la source, hachage
  compris), `analysis` (analyse des valeurs ; avec plusieurs processus, le temps qu’y passe le
  processus principal, attente comprise), `finalize` (calcul final des jeux de données),
  `derived` (les [formes déduites](#formes-déduites) et les
  [observations](#observations-et-limites)) et `other` (préparation et assemblage du résultat) ;
  les cinq parties totalisent `duration_seconds`. `workers` est le nombre de processus qui ont
  analysé des valeurs (1 dans le processus principal). `peak_memory_bytes` est le pic de mémoire
  du processus principal, sans les autres processus, à la fin du scan : il couvre tout le
  processus et vaut `null` quand la plateforme ne le donne pas.
- `source` : le fichier tel qu’il a été lu. `size_bytes` et `sha256` couvrent tous les octets
  lus. `encoding` est l’encodage du CSV (celui qui a été détecté quand `csv.encoding` vaut
  `auto` : `utf-8-sig`, `utf-16` ou `cp1252`), ou `utf-8` ou `utf-8-sig` pour JSON, et `null`
  pour un classeur Excel. `shape` donne sa taille globale : `lines` (lignes physiques d’un
  fichier CSV, en-tête et cellules à plusieurs lignes compris, `null` pour les autres formats),
  les `records` analysés, les `columns` d’un tableau CSV ou Excel (`null` pour JSON et JSONL),
  les `fields` et `datasets` trouvés, et `cells` (`records` fois `columns`, `null` pour JSON et
  JSONL), `missing_cells`, `records_with_missing`, `empty_records` et `duplicate_records`
  (`null` quand un nombre est limité ou désactivé), additionnés sur les jeux de données. `csv`
  vaut `null` pour les sources qui ne sont pas CSV. `csv` donne aussi le caractère de citation
  `quote`, si le fichier commence par un indicateur d’ordre des octets UTF-8 (`bom`) et sa fin
  de ligne `line_ending` (`lf`, `crlf`, `cr`, `mixed`, ou `null` sans aucun saut de ligne).
  `excel` vaut `null` sauf si la source est un classeur : il donne le tableau lu, comme décrit
  [ci-dessous](#sources-excel).
- `config` : la configuration effective complète, avec toutes les valeurs par défaut, comme dans
  la section `scan` d’un
  [fichier de configuration](../reference/configuration.md#réglages-du-scan). `config_sha256` est
  le SHA-256 de son JSON canonique (clés triées, sans espaces, UTF-8) : deux scans qui ont la
  même valeur ont utilisé les mêmes réglages.
- `scope` : les enregistrements lus, analysés et exclus, les exclusions étant comptées par
  raison (`width_mismatch`, `duplicate_key`, `record_too_large` et, pour JSONL, `invalid_line`,
  `not_object` et `line_too_long`). `collections` vaut `null` pour CSV, JSONL et Excel ; pour
  JSON, il donne le `mode` (`auto` ou `explicit`) et les chemins de collections demandés
  (`requested`).

## Sources Excel

Un classeur est lu un tableau à la fois, celui que nomme `config.excel.dataset_path`.
`source.excel` consigne lequel :

```json
"excel": {
  "dataset_path": "$.Orders",
  "sheet": "Orders",
  "table": null,
  "range": "A4:I124",
  "header_row": 4,
  "header": ["order_id", "order_date", "customer"]
}
```

`dataset_path` est `$.Sheet` ou `$.Sheet.Table` ; `table` est le nom d’un tableau nommé, ou
`null` pour une feuille. `range` est la plage A1 de l’en-tête et des données réellement lus,
`header_row` la ligne de l’en-tête dans la feuille, à partir de 1, et `header` les cellules de
l’en-tête, qui nomment les champs. Les enregistrements sont les lignes remplies sous l’en-tête,
avec `location.line` pour la ligne de la feuille, à partir de 1. Les valeurs gardent leur type
Excel : les entiers sont `integer`, les autres nombres `number`, les booléens `boolean` ; les
dates et les heures sont des valeurs `string` en ISO 8601 que reconnaît le détecteur de dates.
`config.excel` contient `dataset_path` et `header_row`, et participe à `config_sha256`.

## Jeux de données

Une source CSV a un seul jeu de données, `rows`, et une source Excel aussi : son tableau. Une
source JSON a un jeu de données par collection d’enregistrements, et un jeu de données
`document` quand sa racine n’est pas un tableau et que les collections ont été découvertes
automatiquement (`mode` vaut `auto`). Une source JSONL a un seul jeu de données, `$[]`. Les
commandes choisissent la collection avec [Inspect](../inspect/json.md) et la nomment
explicitement, donc un scan fait par `tabalyst scan` ou `tabalyst report` a le `mode` `explicit`
et aucun jeu de données `document` ; seule `tabalyst.scan()` sans `json.collections` découvre
des collections.

```json
{
  "id": "$.customers[]",
  "kind": "collection",
  "collection_path": [{"key": "customers"}, {"items": true}],
  "record_count": 4,
  "record_types": {"object": 4},
  "structure": {
    "paths": {"status": "complete", "value": 5},
    "untracked_observations": 0,
    "depth_truncated_observations": 0,
    "max_depth_seen": 3
  },
  "records": {"...": "record facts, described below"},
  "fields": []
}
```

- `kind` : `table` (CSV et Excel), `collection` ou `document` (JSON).
- `record_count` : les enregistrements analysés ; `record_types` : les enregistrements par type
  JSON.
- `structure` : le nombre de chemins de champs distincts, et ce que les limites `max_fields` et
  `max_depth` ont laissé de côté.
- `records` : des faits sur les enregistrements entiers, décrits à la section suivante.

## Enregistrements

Chaque jeu de données décrit ses enregistrements dans leur ensemble : les enregistrements avec
des valeurs manquantes, les enregistrements vides, les enregistrements en double et un
échantillon de lignes entières.

```json
{
  "with_missing": {"count": 2, "records": [2, 5]},
  "empty": {"count": 1, "records": [5]},
  "duplicates": {
    "count": {"status": "complete", "value": 1},
    "records": [3]
  }
}
```

- Les valeurs d’un enregistrement sont ses chaînes, ses nombres, ses booléens et ses nulls :
  toutes les cellules d’une ligne CSV. Un champ JSON absent d’un enregistrement n’en est pas une
  valeur.
- `with_missing` : les enregistrements avec au moins une valeur manquante, selon le réglage
  `values.missing`. `empty` : les enregistrements dont toutes les valeurs manquent.
- `duplicates` : les enregistrements égaux à un enregistrement précédent du même jeu de données,
  au-delà de sa première occurrence. Deux enregistrements sont égaux quand chaque valeur, son
  champ et son type natif sont égaux, les valeurs étant comparées brutes, avant normalisation.
  `count` est une enveloppe de mesure : `limited` avec la raison `record_budget` quand plus
  d’enregistrements distincts que `limits.max_tracked_records` ont été lus, son `lower_bound`
  étant le nombre de doublons trouvés ; `disabled` quand `records.duplicates` vaut `false`.
- `records` liste des numéros d’enregistrement, `limits.max_listed_records` au plus. Les numéros
  sont ceux de `first_record` et des diagnostics.
- `sample` : l’[échantillon de lignes](#échantillon-de-lignes), absent quand `records.sample.rows` vaut 0.
  Il contient les premiers enregistrements, avec leurs valeurs par identifiant de champ, sous
  forme de texte.

### Échantillon de lignes

`records.sample` garde des lignes entières du jeu de données, prises dans la même lecture : les
`edge` premiers enregistrements, les `edge` derniers et, entre les deux, un choix aléatoire mais
reproductible des autres. Chaque ligne a les cellules du même enregistrement pour tous les
champs projetés, donc une analyse ultérieure peut mettre en relation les valeurs de deux champs.

```json
{
  "selection": "start_middle_end",
  "hash": {"algorithm": "blake2b", "version": 1, "bits": 64, "seed": 42},
  "requested": {"rows": 1000, "edge": 50, "middle": 900},
  "middle_k": 900,
  "population": {"records": 3000, "interior": 2900, "scope": "interior_rows"},
  "complete": false,
  "threshold": "4e361452e3b67ee0",
  "fields": ["column_1", "column_2"],
  "fields_limited": false,
  "cell_chars": 200, "truncated_cells": 0,
  "bytes": 2477121, "max_bytes": 16777216,
  "kept": 1000, "of": 1000,
  "rows": [
    {"record": 1, "origins": ["start"],
     "values": {"column_1": ["a"], "column_2": ["1"]}}
  ]
}
```

- `requested` : les tailles demandées. `rows` est le total, `edge` le nombre de lignes à chaque
  extrémité et `middle` le reste, `rows` - 2 * `edge`.
- Une ligne a le numéro `record`, ses `origins` (`start`, `middle`, `end` ; un enregistrement à
  la fois au début et à la fin d’un petit jeu de données est listé une seule fois avec
  `["start", "end"]`) et ses `values` : du texte par identifiant de champ, les valeurs d’un
  chemin répété étant listées dans l’ordre, un null JSON donné comme `null`, `null` pour une
  cellule cachée, aucune clé pour un champ absent de l’enregistrement. Les chaînes vides, les
  espaces et les marqueurs de valeur nulle sont montrés tels qu’ils ont été lus. Les lignes sont
  dans l’ordre de la source dans chaque groupe : début, milieu, fin.
- Le milieu est tiré de l’intérieur seulement, des enregistrements `edge` + 1 au nombre
  d’enregistrements moins `edge` (`population.interior`, `scope` vaut `interior_rows`). Ce n’est
  pas un échantillon uniforme de tout le jeu de données : n’ajoutez pas les extrémités à une
  estimation sur tout le jeu de données. Le choix dépend de la position d’un enregistrement,
  jamais de son contenu (deux enregistrements identiques sont deux observations), du
  `random_seed` et de la version du hachage, donc la même source et la même configuration
  donnent les mêmes lignes avec n’importe quel nombre de processus.
- `complete` vaut `true` quand tous les enregistrements sont dans l’échantillon, ce qui est le
  cas d’un jeu de données d’au plus `rows` enregistrements. `threshold` est la plus grande
  priorité gardée dans le milieu, écrite quand certains enregistrements de l’intérieur n’ont pas
  été gardés.
- Une cellule est coupée à `cell_chars` caractères (toutes les valeurs d’un chemin répété
  ensemble). La ligne nomme les champs coupés dans `truncated` et `truncated_cells` les compte :
  une ligne avec une cellule coupée ou cachée ne peut pas servir à une relation sur ce champ.
  `fields` liste les champs projetés ; `fields_limited` vaut `true` quand `limits.max_fields` a
  laissé des chemins sans suivi.
- Les valeurs sensibles passent par l’exposition de leur champ : une cellule qui contient une
  valeur cachée vaut `null`.
- `bytes` est la taille des lignes selon un modèle de coût, et `max_bytes` le budget de tout le
  scan (`records.sample.max_bytes`). Quand le budget est dépassé, le milieu rétrécit d’abord
  (`middle_k` inférieur à `requested.middle`), puis le début et la fin gardent ce qui tient, et
  le bloc donne la `reason` `memory_budget`.
- Un rapport garde ce bloc avec les lignes que demande `report.row_sample` (10 au début, 10
  échantillonnées et 10 à la fin par défaut) : `kept` dit combien il en liste et `of` combien le
  scan en a échantillonné.

## Champs

Les champs sont listés dans l’ordre de découverte. Un champ est un chemin dans les
enregistrements : une colonne CSV, une clé JSON ou les éléments `[]` d’un tableau.

| Clé | Contenu |
| --- | --- |
| `id`, `path`, `display`, `name`, `parent` | Identité : un identifiant comme `f4`, le chemin sous forme de segments, sa forme lisible comme `orders[].amount` (clés jointes par `json.flatten.separator`), le dernier segment et l’identifiant du champ parent. |
| `collection` | Pour un tableau JSON devenu un jeu de données à part, l’identifiant de ce jeu de données. |
| `first_record`, `occurrences` | Le premier enregistrement avec une valeur, et le nombre de valeurs à ce chemin. |
| `presence` | `parent_count`, `present` et `absent` : combien de fois le champ existe là où il pourrait exister. |
| `native_types` | Valeurs par type natif : `string`, `integer`, `number`, `boolean`, `null`, `object`, `array`. |
| `strings` | Chaînes par catégorie : `empty`, `blank` (seulement des espaces), `marker` (un marqueur de valeur nulle configuré) et `content`. |
| `missing` | Le nombre de valeurs manquantes, les catégories qu’il comprend et chaque composante. |
| `arrays` | Pour les champs de tableaux : nombre, tableaux vides, longueurs minimale, maximale et totale. |
| `values` | Valeurs analysables : `count`, `cardinality`, `frequencies`, `samples`, `first` et `last`. |
| `string_characteristics`, `string_lengths` | Le [profil des caractères](#profil-des-caractères) : casse, classes de caractères, composition, espaces, caractères invisibles, caractères spéciaux et caractères distincts ; statistiques et histogramme des longueurs. |
| `numeric`, `booleans`, `temporal` | Statistiques numériques exactes, nombres de booléens, étendue et formats des dates. Les nombres d’une colonne qui prouve une seule convention décimale comprennent ses nombres ambigus (voir [Détecteurs](#détecteurs)). `numeric.coverage` donne la part des valeurs analysables que décrivent les statistiques ; un champ que lit un détecteur de codes (`postal_code`, `phone`, `uuid`, `ip_address`) n’a pas de bloc `numeric` (`not_applicable`, raison `code_interpretation`). |
| `normalization` | Pour chaque étape de normalisation, combien de valeurs elle a changées et les valeurs distinctes restantes, plus les groupes de variantes qui se normalisent en une même valeur (voir [Étapes de normalisation](#étapes-de-normalisation)). |
| `technical_type` | `integer`, `number`, `date`, `boolean`, `text`, `mixed` ou `empty`, avec `confidence`, `counts` et `outside_count`. |
| `detectors` | Un résultat par détecteur, décrit ci-dessous. |
| `interpretations` | `candidates`, les détecteurs qui ont reconnu au moins 95 % des valeurs, et `primary`, l’unique candidat quand il y en a exactement un. |
| `classification` | La famille et le type du champ, avec ce qui les a décidés : voir [Classification](#classification). |
| `sensitive`, `exposure` | Si le champ contient des valeurs sensibles, et comment elles sont exposées : `mask`, `hide`, `show`, ou `null` pour les autres champs. |

Les valeurs sont listées sous forme de texte avec leur type natif, par exemple
`{"value": "12.50", "type": "string", "count": 1}`. Les listes utilisent la valeur d’analyse :
les espaces autour sont retirées et les espaces répétées réduites.

## Classification

Chaque champ a une `classification` qui nomme sa famille et son type. Elle est décidée d’après
les seuls blocs du champ, pendant la première lecture, donc un Scan donne la même classification
avec un ou plusieurs processus et sans la source.

```json
{
  "family": "text",
  "type": "text_short",
  "basis": "inferred",
  "state": "established",
  "traits": [],
  "evidence": [
    {"source": "technical_type", "id": "text", "role": "supports",
     "scope": {"population": "present_values", "of": 3, "partial": false,
               "accuracy": "exact"}},
    {"source": "measure", "id": "string_lengths.median_length",
     "role": "supports",
     "scope": {"population": "present_values", "of": 3, "partial": false,
               "accuracy": "exact"}}
  ],
  "alternatives": [],
  "rule_version": 5002
}
```

| Clé | Contenu |
| --- | --- |
| `family`, `type` | Codes en minuscules avec des tirets bas : `text` et `text_short`, `numeric` et `integer`. Une seule paire par champ ; les propriétés secondaires sont dans `traits`. |
| `basis` | `inferred` quand les preuves ont décidé, `fallback` quand c’est le type technique ou un repli, `declared` pour une contrainte que déclare l’utilisateur (pas encore produit). |
| `state` | `established` quand les valeurs elles-mêmes soutiennent le type, `candidate` quand il repose sur un nom et des valeurs compatibles, `undetermined` quand les preuves n’ont pas permis davantage. |
| `evidence` | Les faits utilisés : `source` (`detector`, `technical_type`, `measure`, `name_rule`, `position`), leur `id` (l’identifiant d’un détecteur, le nom d’une mesure ou l’identifiant d’une règle de nom), leur `role` (`supports`, `contradicts`, `context`) et leur `scope` (la population que couvre le fait, sa taille, s’il est partiel et sa précision). |
| `alternatives` | Les types considérés et non retenus, avec une `reason`. Jamais une conclusion. |
| `traits` | Propriétés secondaires qui ne changent jamais la paire : `single_pattern` ou `multiple_patterns` (d’après les [formes déduites](#formes-déduites)), `constant` (une seule valeur distincte dans une colonne typée), `observed_unique` (le nombre exact de valeurs distinctes est égal au nombre de valeurs présentes), `first_column` (première colonne d’un tableau CSV ou Excel) et `fixed_length` (toutes les valeurs présentes ont la même longueur d’analyse, avec au moins deux valeurs et plus d’une valeur distincte). Les trois dernières sont des faits sur la colonne et ne prouvent jamais un rôle. |
| `rule_version` | La version des règles qui ont décidé, sous forme d’un seul entier : la version du catalogue multipliée par 1 000 plus la version des règles de noms (5002 est le catalogue 5 et les règles de noms 2). `engine.classification` consigne les deux séparément. |

Il n’y a ni score ni pourcentage de confiance : les preuves et l’état disent à quel point le
résultat est ferme.

Cette version décide :

- **Autre / Vide** pour un champ sans valeur présente, y compris un objet ou un tableau JSON,
  dont les valeurs ne sont pas analysées.
- **Les types portés par un détecteur**, quand il atteint `detection.minimum_share` de ses
  valeurs éligibles (tout détecteur listé dans `interpretations.candidates`, pas seulement
  l’interprétation principale) : `numeric/currency`, `numeric/percentage` et
  `numeric/quantity` ; `contact/email` et `contact/phone` ; `geographic/postal_code` ;
  `web_network/url`, `web_network/ip_address` et `web_network/uuid`. Un type de détecteur passe
  devant Liste de valeurs, Texte et les types numériques, donc une colonne de longs courriels
  reste `contact/email`. Un nombre seul n’est jamais `currency` ni `percentage` : seul leur
  détecteur, qui demande le symbole ou le `%`, les donne.
- **Catégorie** : `categorical/boolean` d’après le détecteur `boolean` ou un type technique
  `boolean` (deux catégories comme `M` et `F` ne font jamais un Oui/non) ; `categorical/enum`
  d’après le détecteur `enumeration` sur un champ de texte ; `categorical/constant` pour un
  champ de texte avec une seule valeur d’analyse exacte dans au moins deux occurrences
  présentes.
- **Date et heure** : `temporal/date` d’après un type technique `date` ; `temporal/datetime`
  (avec ou sans fuseau horaire) et `temporal/time` d’après le détecteur `date` et les sortes de
  `temporal`. Une colonne qui mélange des natures garde celle qui a le plus de valeurs et liste
  les autres dans `alternatives` avec la raison `minority_kind`.
- **Nombres** : `numeric/integer` et `numeric/number` d’après le type technique quand aucun type
  de détecteur n’est en concurrence (`basis` vaut `fallback`). Une liste de valeurs candidate
  sur une colonne numérique est une possibilité avec la raison `numeric_type_kept`.
- **Identifiant**, d’après un nom et des valeurs compatibles : `identifier/id` et
  `identifier/unique_id`, toujours `candidate` (voir [Identifiants](#identifiants)).
- **Autre / Mélangé** pour un type technique `mixed` qu’aucun détecteur ne précise.
- **Texte**, d’après un type technique `text`, en cinq longueurs : `text_very_short`,
  `text_short`, `text_medium`, `text_long` et `text_very_long`. Le type de longueur est décidé
  d’après la médiane exacte des longueurs des valeurs présentes (`string_lengths`), avec les
  bornes de [`scan.classification`](../reference/configuration.md#bornes-des-longueurs-de-texte) ; une
  médiane de 5,5 donne un Texte court avec les valeurs par défaut. Le maximum ne la remplace
  jamais : quand `string_lengths` n’est pas complet, le type est `text` seul, `state` vaut
  `undetermined` et `alternatives` liste les cinq longueurs avec la raison
  `string_lengths_<status>`.

Quand deux types crédibles ne peuvent pas être départagés, le résultat est un repli explicite et
jamais le premier dans l’ordre des détecteurs : `state` vaut `undetermined`, les deux candidats
sont dans `alternatives` avec la raison `conflicting_candidates` et leurs preuves ont le rôle
`context`. Deux types de détecteurs, ou deux sortes de dates de même poids, donnent
`other/unknown`. Un type de détecteur qui lit aussi une colonne numérique, comme `postal_code`
ou `phone` sur des entiers de cinq ou dix chiffres, laisse `numeric/integer` indéterminé : les
valeurs ne peuvent pas dire si les chiffres sont un code ou une quantité.

### Noms

Le nom d’un champ est lu après ses valeurs, par des règles versionnées en français et en anglais
(`email`, `courriel`, `code_postal`, `date_naissance`, `is_active`...). Un nom ne crée jamais un
type. Il peut seulement :

- **Renforcer** un type que les valeurs soutiennent déjà : la règle est ajoutée à `evidence`
  avec le rôle `supports`. Le type et le `state` ne changent pas.
- **Départager** des types que les valeurs soutiennent autant l’un que l’autre. Des entiers de
  cinq chiffres nommés `postal_code` deviennent `geographic/postal_code`, et les mêmes nombres
  nommés `postal_code_status` restent `numeric/integer`. Un conflit tranché par un nom a le
  `state` `candidate`, parce que le résultat repose sur un nom et des valeurs compatibles ;
  l’autre type est dans `alternatives` avec la raison `outranked_by_name` ou `weakened_by_name`.
- **Affaiblir** un type : un nom comme `email_status` ou `customer_id_length` décrit une
  propriété de la chose qu’il nomme, pas la chose. Si les valeurs soutiennent quand même le
  type, il est gardé et la règle `name.derived_measure` est ajoutée avec le rôle `contradicts`.

Un type que seul le nom suggère est listé dans `alternatives` avec la raison `name_only` quand
le type technique le permet, et n’est jamais le résultat : une colonne nommée `email` qui
contient du texte libre est du Texte.

Les noms sont comparés par mots entiers, jamais par morceaux de mots, après la normalisation
Unicode, la séparation du CamelCase et des sigles (`CustomerID`, `ZIPCode`), le retrait des
accents et l’harmonisation des séparateurs, donc `CustomerID`, `customer_id` et `CUSTOMER-ID` se
lisent de la même façon. L’en-tête ou la clé ne change pas. Pour un champ JSON, la clé du champ
est le nom, et les clés au-dessus ne sont que du contexte : `postal.code` comme une seule clé
est un code postal, `postal` qui contient `code` n’en est pas un. Les noms d’identifiants (`id`,
`customer_id`, `id_client`, `order_ref`...) donnent le [rôle d’identifiant](#identifiants).

La section Analyse des textes du rapport nomme la longueur d’une colonne d’après son maximum
avec les mêmes bornes (sa classe de longueur), donc une colonne peut avoir le type Texte court
et la classe `medium`. Voir [Longueurs et textes
longs](../reference/types-and-patterns/types.md#longueurs-et-textes-longs).

### Identifiants

`identifier/id` est le seul type que créent ensemble un nom et les valeurs. Il demande :

- une règle de nom d’identifiant (`id`, `identifiant`, un nom qui commence ou finit par `id`,
  qui finit par `ref` ou `key`, ou qui a `customer` ou `order` avec `id`), sans
  affaiblissement : `customer_id_length` et `order_id_status` décrivent une propriété d’un
  identifiant, pas un identifiant ;
- des valeurs compatibles : un type technique `text` ou `integer` sans aucune valeur présente en
  dehors de sa famille, et au moins deux valeurs présentes.

Le rôle remplace un Texte de n’importe quelle longueur ou un simple Entier, et rien d’autre. Le
type remplacé reste dans `alternatives` avec la raison `replaced_by_role`. Un Entier que lit
aussi `postal_code` ou `phone` (cinq ou dix chiffres) est indéterminé, et le nom d’identifiant
tranche. Un type de détecteur, Liste de valeurs, Constante, Nombre décimal, un type de date ou
d’heure, Oui/non et Autre gardent leur type : un identifiant ne l’emporte jamais sur un type
plus précis, et le rôle est alors une possibilité avec la raison `name_only`. Un UUID garde
`web_network/uuid` et liste le rôle avec la raison `uuid_name`. L’état est `candidate`, jamais
`established` : le rôle repose sur un nom, pas sur les valeurs seules.

`identifier/unique_id` est un ID pour lequel tout ceci est vrai :

- le champ n’est pas sous un tableau JSON ;
- aucune position ne manque (`missing.count` vaut 0, et le champ n’est absent d’aucun
  enregistrement, même si `values.missing` ne compte pas `absent`) ;
- le nombre de valeurs d’analyse distinctes est exact et complet, et égal au nombre de valeurs
  présentes. Les valeurs d’analyse suivent les étapes NFC, trim et espaces, donc `A` et ` A `
  sont la même valeur. Un nombre limité ou estimé ne donne jamais un identifiant unique dans le
  Scan. Le rapport peut préciser un ID dont le décompte a été limité avec un nombre exact de la
  [seconde lecture](deep.md#nombre-exact-de-valeurs-distinctes) : d’abord le nombre de valeurs d’analyse
  (`analytical_distinct`), sinon celui des valeurs d’origine (`exact_distinct`) quand aucune
  étape d’analyse n’a changé de valeur.

Les preuves d’un identifiant unique ajoutent les mesures `values.cardinality` et
`missing.count`, avec la portée qu’elles couvrent : les valeurs présentes et les positions du
jeu de données, et `partial` réglé quand le scan a exclu des enregistrements de ce jeu de
données. Une unicité vue dans la portée scannée ne garantit ni une clé métier, ni l’unicité
future, ni l’unicité des enregistrements que le scan a exclus.

Une colonne sans nom d’identifiant reste en dehors d’Identifiant, quelles que soient sa position
et son unicité : une première colonne de dates, d’horodatages ou de montants distincts garde son
type avec les particularités `first_column` et `observed_unique`. `observed_unique` demande au
moins deux valeurs présentes. La particularité `high_cardinality` n’est pas émise : aucun seuil
ne découle des limites que suit le Scan.

## Enveloppes de mesure

Une mesure qui peut être limitée, désactivée ou sans objet est placée dans une enveloppe avec un
`status` :

```json
{"status": "complete", "value": 42}
{"status": "limited", "reason": "distinct_limit",
 "limit": 100000, "lower_bound": 100001}
{"status": "not_applicable", "reason": "no_values"}
{"status": "disabled"}
{"status": "failed", "reason": "detector_error", "diagnostic": 3}
```

- `complete` : exacte pour sa population.
- `limited` : une limite configurée a arrêté la mesure. `lower_bound`, quand il est présent, est
  un minimum prouvé ; aucune estimation n’est jamais donnée comme une valeur.
- `not_applicable` : sans signification ici, par exemple sans valeur.
- `disabled` : désactivée par la configuration, ou cachée parce que le champ est sensible.
- `failed` : un échec technique ; `diagnostic` est son indice dans `diagnostics`.

Un scan peut être `complete` alors que certaines de ses mesures sont `limited` : l’état du scan
porte sur les enregistrements, l’enveloppe sur une mesure.

## Valeurs distinctes et échantillons

`values.cardinality` compte les valeurs distinctes d’un champ dans le domaine d’origine : les
valeurs telles qu’elles ont été décodées, avant toute étape de normalisation, donc `00123`,
`123` et ` 123 ` sont trois valeurs. C’est une enveloppe qui a plus de membres que les autres :

```json
{"status": "complete", "value": 3, "accuracy": "exact",
 "domain": "original", "identity_accuracy": "exact"}
{"status": "limited", "reason": "distinct_limit", "limit": 100000,
 "lower_bound": 100001, "domain": "original",
 "identity_accuracy": "exact", "upper_bound": 250000,
 "threshold_reached_at_record": 100000,
 "overflow_detected_at_record": 100001}
```

- `domain` : ce qui est compté. `original` est le seul domaine qu’écrit un scan.
- L’`accuracy` d’un nombre `complete` vaut `exact`. Une enveloppe `complete` sans `accuracy`,
  comme dans les autres mesures, est exacte pour la population qu’elle déclare.
- `identity_accuracy` : comment deux valeurs sont distinguées. `exact` signifie que les valeurs
  égales sont comparées en entier, jamais par une empreinte.
- `upper_bound` : le maximum certain d’un nombre `limited`, le nombre de valeurs analysées du
  champ (`values.count`).
- `threshold_reached_at_record` et `overflow_detected_at_record` : pour la raison
  `distinct_limit`, les enregistrements (numérotés comme `first_record`) où la table a atteint
  `scan.limits.max_distinct_per_field` valeurs distinctes et où une de plus a été prouvée. Un
  enregistrement avec plusieurs valeurs du champ compte une seule fois. Ils sont absents pour
  les autres raisons et quand un membre est inconnu : un membre absent n’est jamais `null` et
  jamais zéro.

Quand la table des valeurs distinctes est libérée, `values.cardinality` peut contenir une
estimation (`estimate`) du nombre de valeurs distinctes, d’après l’échantillon décrit
ci-dessous :

```json
"estimate": {"accuracy": "estimated", "method": "kmv", "value": 187500.0,
             "relative_standard_error": 0.01, "k": 10000,
             "theta_hex": "0000a3f1..."}
```

- `accuracy` vaut `estimated` : la valeur est une estimation statistique, jamais un nombre
  exact. `relative_standard_error` est son erreur relative attendue (environ 1 % pour `k` à
  10 000).
- `value` est maintenu entre les bornes certaines `lower_bound` et `upper_bound` ;
  `unclamped_value` est l’estimation brute, présente seulement quand une borne l’a changée.
- `theta_hex` est le seuil de l’échantillon (voir `threshold` ci-dessous). Il est absent pour un
  champ sensible.
- Un champ avec des [textes longs](#textes-longs) a deux domaines, les valeurs conservées et les
  textes longs, que l’estimation additionne. `parts` donne chacun sous la forme
  `{domain, accuracy, value, relative_standard_error, k, theta_hex}` : `accuracy` vaut `exact`
  pour un domaine dont l’échantillon n’a rien écarté (sans `k` ni `theta_hex`) et `estimated`
  sinon. `relative_standard_error` est celle de la somme, et `k` et `theta_hex` sont alors dans
  les parties, pas dans l’estimation elle-même.
- Il n’y a pas d’estimation quand une valeur n’est entrée dans aucun échantillon parce que le
  [budget de mémoire](#tailles-des-échantillons-et-budget-de-mémoire) a accordé une taille de 0.

`values.samples` liste des valeurs d’origine distinctes avec leurs nombres exacts, chaque entrée
ayant la forme `{id, value, type, count, count_accuracy, identity_accuracy}` :

- `selection` vaut `all` quand l’échantillon liste toutes les valeurs distinctes du champ (au
  plus `scan.limits.max_samples`, 10 000 par défaut), dans l’ordre où elles ont été vues pour la
  première fois.
- Sinon, `selection` vaut `bottom_k` : les `k` valeurs de plus petite priorité, par priorité
  croissante. La priorité d’une valeur est un hachage stable de son type et de son texte
  (`hash` : `algorithm`, `version`, `bits` et `seed`, qui est `scan.random_seed`), donc
  l’échantillon dépend de l’ensemble des valeurs distinctes et de `k`, pas de l’ordre des
  enregistrements, de la lecture par lots ni du nombre de processus. `threshold` est la plus
  grande priorité gardée, en chiffres hexadécimaux, présent dès qu’une valeur a été écartée.
- Les nombres sont exacts pour tout le champ (`count_accuracy` vaut `exact`) : une valeur de
  l’échantillon a été comptée dès sa première occurrence. Ils ne forment pas un classement : la
  valeur la plus fréquente peut être absente, et les nombres d’un échantillon ne décrivent pas
  les autres valeurs.
- `id` numérote l’entrée dans la liste du scan. Un rapport qui garde une partie des entrées
  garde leur `id`.
- Les valeurs sont dans le domaine d’origine (`00123`, `123` et ` 123 ` sont trois entrées),
  contrairement à `values.frequencies`, qui liste des valeurs d’analyse.
- `kept` est le nombre d’entrées listées et `of` le nombre de valeurs d’origine échantillonnées.
  Un scan écrit les deux égaux, sauf pour un champ sensible : l’exposition s’applique après le
  calcul, `mask` fusionne les valeurs de même masque et `hide` n’en liste aucune, donc `kept`
  est inférieur à `of` et les valeurs d’origine ne peuvent pas être retrouvées à partir du
  document. Un [rapport](../report/json-profile.md#échantillons-réduits) qui contient le scan comme
  base garde aussi moins de valeurs et le dit avec un `kept` inférieur à `of`.

`max_samples` ne peut pas dépasser `max_distinct_per_field` ; quand il n’est pas réglé, il suit
un `max_distinct_per_field` plus bas.

### Textes longs

Une valeur plus longue que `scan.limits.max_stored_value_length` (1 000 caractères par défaut)
n’est jamais conservée. Elle est comptée et mesurée comme toute valeur, et un petit échantillon
de ces valeurs est écrit dans `values.samples.long_texts`, absent pour un champ qui n’en a pas :

```json
"long_texts": {"selection": "bottom_k", "k": 100, "preview_chars": 200,
               "occurrences": 36143, "kept": 100, "of": 100,
               "digest": {"algorithm": "blake2b", "bits": 128},
               "hash": {"algorithm": "blake2b", "version": 1, "bits": 128, "seed": 0},
               "threshold": "00a1f3...",
               "listed": [{"id": 0, "digest": "c2f3e568...", "type": "string",
                           "preview": "data customer contract...", "truncated": true,
                           "original_length_chars": 1520, "original_length_bytes": 1520,
                           "count": 2, "count_accuracy": "exact",
                           "identity_accuracy": "fingerprint_based"}]}
```

- `occurrences` compte exactement toutes les occurrences d’une valeur longue. Les longueurs
  minimale, maximale, totale et moyenne sont dans `string_lengths`.
- Une entrée garde un aperçu, `preview` (les `scan.limits.long_preview_chars` premiers
  caractères, 200 par défaut, coupés entre deux caractères), les longueurs d’origine en
  caractères et en octets, `truncated` (l’aperçu est plus court que le texte) et le `digest`,
  l’empreinte du texte complet. Deux textes au même début sont deux entrées. L’aperçu ne dit
  rien de certain sur la forme ni sur l’alphabet du texte entier.
- `identity_accuracy` vaut `fingerprint_based` : deux textes sont la même entrée quand leurs
  empreintes de 128 bits sont égales, et non parce que les textes entiers ont été comparés.
- `selection`, `k`, `hash` et `threshold` fonctionnent comme pour les valeurs : `all` tant
  qu’aucun texte n’a été écarté, puis `bottom_k`. L’échantillon contient au plus
  `scan.limits.max_long_samples` textes (100 par défaut ; 0 n’en garde aucun, et les occurrences
  sont quand même comptées).
- La liste des valeurs (`selection`, `kept`, `of`) ne décrit que les valeurs qui tiennent dans
  la longueur conservée.
- Pour un champ sensible, le bloc ne liste rien (`kept` vaut 0, pas `of`) : un aperçu et une
  empreinte sont la valeur elle-même.

### Échantillons par longueur

Un échantillon `bottom_k` favorise les longueurs qu’ont la plupart des valeurs : une longueur
que peu de valeurs partagent peut en être absente. `values.samples.by_length` le complète par un
échantillon pour chaque longueur, pour qu’une longueur rare reste visible. Il est écrit pour un
champ dont l’échantillon est `bottom_k`, et absent quand l’échantillon liste toutes les valeurs
(`selection` vaut `all`) ou quand `scan.limits.max_samples_per_length` vaut 0 :

```json
"by_length": {"domain": "original", "unit": "characters",
              "per_length_k": 100, "max_lengths": 64, "limited": false,
              "tracked": 3,
              "strata": [
                {"length": 4, "selection": "all", "kept": 2, "of": 2,
                 "occurrences": 5, "count_accuracy": "exact",
                 "ids": [10210, 10211]},
                {"length": 8, "selection": "bottom_k", "kept": 100, "of": 100,
                 "occurrences": 999990, "count_accuracy": "exact",
                 "threshold": "0004c1...", "ids": [3, 8, 11, "..."]}
              ],
              "listed": [{"id": 10210, "value": "abcd", "type": "string",
                          "count": 3, "count_accuracy": "exact",
                          "identity_accuracy": "exact"}]}
```

- `domain` vaut `original` et `unit` vaut `characters` (les points de code du texte d’origine) :
  la longueur de `00123` est 5, quelle que soit la normalisation.
- Une strate est un bottom-k des valeurs d’une même longueur, avec au plus `per_length_k`
  valeurs (`scan.limits.max_samples_per_length`, 100 par défaut). Elle utilise la même priorité
  que l’échantillon, donc une valeur présente dans les deux est la même entrée. `occurrences`
  est le nombre exact d’occurrences de cette longueur, `of` les valeurs échantillonnées et
  `kept` celles qui sont listées ; `selection` vaut `all` tant que la strate n’a écarté aucune
  valeur, et `threshold` fonctionne comme pour l’échantillon.
- Une strate liste l’`id` de ses valeurs. Une valeur déjà présente dans `samples.listed` n’est
  pas copiée : seules les autres sont dans `by_length.listed`, dont les identifiants poursuivent
  la numérotation de `samples.listed`.
- Les nombres sont exacts (`count_accuracy` vaut `exact`) pour une longueur suivie dès sa
  première occurrence, comme pour l’échantillon. Une longueur admise plus tard a un
  `count_accuracy` `partial` et `tracking_started_at_occurrence` : ses nombres couvrent les
  occurrences à partir de celle-là, et aucune de ses fréquences n’est exacte. Un scan suit
  chaque longueur dès sa première occurrence, donc il écrit aujourd’hui `exact`.
- Au plus `scan.limits.max_length_strata` longueurs (64 par défaut) sont suivies par champ, les
  premières rencontrées. Les autres sont additionnées dans `other` :
  `{"lengths": 32, "occurrences": 96}`, le nombre de longueurs non suivies et leurs occurrences,
  et `limited` vaut `true`. Les strates et `other` totalisent les valeurs conservées du champ.
  Les longueurs minimale, maximale et moyenne restent exactes dans `string_lengths`.
- Les valeurs plus longues que `scan.limits.max_stored_value_length` ne sont pas dans les
  strates : elles ont [leur propre échantillon](#textes-longs).
- Pour un champ sensible, les strates gardent leurs `length`, `of` et `occurrences` et ne
  listent rien (`kept` vaut 0, `ids` est vide, sans `threshold`).
- Un [rapport](../report/json-profile.md#échantillons-réduits) garde les strates sans leurs valeurs :
  `kept` vaut 0.
- `scan.limits.max_samples_per_length` et `max_length_strata` à 0 désactivent les échantillons
  par longueur. Les deux sont dans la [configuration](../reference/configuration.md).

### Cas des règles observées

Un cas rare, comme deux cellules sur 100 000 qui finissent par une espace, manque souvent à un
échantillon de valeurs distinctes. `values.samples.cases` le garde : pendant qu’il lit les
valeurs, le scan compte les cellules de chaque cas et garde un petit bottom-k de leurs textes
d’origine avec des nombres exacts. Le membre est absent quand le champ n’a aucun cas.

```json
"cases": {"per_class_k": 5,
          "whitespace": [
            {"kind": "trailing", "occurrences": 2, "selection": "all",
             "kept": 2, "of": 2,
             "listed": [{"value": "CLI-000017 ", "count": 1},
                        {"value": "CLI-004000  ", "count": 1}]}
          ],
          "lengths": {"max_lengths": 32,
                      "classes": [
                        {"length": 6, "occurrences": 2, "selection": "all",
                         "kept": 1, "of": 1,
                         "listed": [{"value": "CLI-12", "count": 2}]}
                      ]}}
```

- `whitespace` a une classe pour chaque `kind` qui a une cellule : `leading` et `trailing`
  (l’étape `trim` a changé le texte) et `repeated` (l’étape `collapse_whitespace` l’a changé).
  Un texte de deux sortes est un cas des deux. `occurrences` est le nombre exact de cellules :
  `repeated` est égal au nombre `changed` de l’étape `collapse_whitespace`, et `leading` et
  `trailing` encadrent celui de `trim`.
- `lengths` n’est écrit que si le champ a une longueur minoritaire (l’observation
  `minority_length`) et a une classe pour chaque longueur d’analyse (celle de `string_lengths`),
  sauf la dominante. Les `scan.limits.max_case_lengths` premières longueurs (32 par défaut) sont
  suivies ; les cellules des autres sont additionnées dans `other`, comme pour les
  [échantillons par longueur](#échantillons-par-longueur).
- Une classe liste au plus `per_class_k` textes (`scan.limits.max_cases_per_class`, 5 par
  défaut), choisis par la priorité de l’échantillon, donc le choix ne dépend ni de l’ordre des
  valeurs ni du nombre de processus. `count` est le nombre exact d’occurrences de ce texte
  d’origine dans tout le champ. `selection` vaut `all` tant que la classe n’a écarté aucun
  texte : la liste contient alors tous les textes distincts du cas. Sinon, elle vaut `bottom_k`
  et `threshold` fonctionne comme pour l’échantillon.
- Un cas contient son propre texte : ce n’est pas un `id` de `samples.listed`. Un texte plus
  long que `scan.limits.max_stored_value_length` est compté dans `occurrences` et jamais listé.
- Un champ sensible suit son exposition : `mask` fusionne les textes de même masque et
  additionne leurs nombres, `hide` n’en liste aucun, et ni l’un ni l’autre n’écrit de
  `threshold`. Les `occurrences` restent.
- Un [rapport](../report/json-profile.md#échantillons-réduits) garde les nombres des cas et vide
  leurs listes.
- `scan.limits.max_cases_per_class` à 0 désactive les cas, `max_case_lengths` à 0 désactive ceux
  qui portent sur les longueurs. Les deux sont dans la
  [configuration](../reference/configuration.md).

### Tailles des échantillons et budget de mémoire

Le scan limite la mémoire que peuvent prendre ses échantillons d’après un modèle de leur coût,
pas en la mesurant (`scan.limits.max_sample_memory`, 512 Mio par défaut). Les tailles sont
réservées dans l’ordre de lecture de la source, donc elles sont les mêmes avec n’importe quel
nombre de processus. Un champ ne prend jamais plus qu’une part égale du budget, donc une source
aux très nombreuses colonnes les réduit toutes de la même façon. L’échantillon de textes longs
et les échantillons par longueur prennent chacun leur réservation sur un huitième du budget, et
les cas des règles observées sur un autre huitième. Les échantillons par longueur réservent,
dans le même ordre, le coût d’une strate pleine pour chaque longueur qu’ils peuvent suivre. Les
cas réservent le coût de toutes leurs classes (les sortes d’espaces et `max_case_lengths`
longueurs) à raison de `per_class_k` textes chacune ; quand le budget accorde moins de textes,
`per_class_k` est la taille en vigueur, et `requested_per_class_k` et la `reason`
`memory_budget` disent ce qui était demandé (l’avertissement `sample_budget` ne les compte pas).

Quand le budget accorde moins que `scan.limits.max_samples` (ou `max_long_samples`), le bloc
écrit la taille en vigueur dans `k`, la taille demandée dans `requested_k` et la `reason`
`memory_budget` (le bloc des textes longs n’a que `requested_k`), et un avertissement
`sample_budget` dit combien de champs ont été réduits. Les échantillons par longueur font de
même avec `max_lengths`, `requested_max_lengths` et `reason`, seulement pour un champ qui a plus
de longueurs que le budget n’en a accordé : un champ qui tient dans les longueurs accordées n’a
rien perdu et ne dit rien. Un accord de 0 longueur écrit le bloc avec `tracked` à 0 et `limited`
à `true`. Un échantillon plus petit reste un bottom-k : son estimation a l’erreur plus grande de
son `k`. Une taille de 0 n’échantillonne rien pour ce champ (`kept` et `of` valent 0) et le
champ n’a pas d’estimation. Les nombres, les longueurs, les statistiques et les tables exactes
ne sont pas touchés. Un échantillon qui contient toutes les valeurs de son champ (`selection`
vaut `all`) n’est jamais réduit.

### Compteurs d’une exécution

`tabalyst scan --counters` (`tabalyst.scan(..., counters=True)`) ajoute `run.counters.sampling`,
le travail des échantillonneurs additionné sur les champs : `hashed_keys`, `admitted_keys`,
`hit_keys` (les occurrences de valeurs déjà dans un échantillon), `rejected_keys`,
`evicted_keys`, `long_texts_hashed`, `long_bytes_hashed`, `bottom_k_fields`, `reduced_fields`,
`strata_fields` (les champs avec des échantillons par longueur), `strata_limited_fields` (ceux
qui ont des valeurs dans `other`), `k_effective_min`, `k_effective_max`, `sample_model_bytes`,
`long_model_bytes` et `length_model_bytes`. Sans l’option, le membre est absent. Un chiffre que
le scan n’a pas mesuré n’est pas écrit. Les compteurs décrivent l’exécution, pas les données.

### Écriture du document

`tabalyst scan` écrit le document sans indentation par défaut, puisque les entrées des
échantillons le rendent volumineux (environ 10 Mo pour 90 000 entrées). Réglez
`output.json_indent` à `true` dans la
[configuration](../reference/configuration.md#réglages-de-sortie) pour l’indenter, avec chaque
entrée d’échantillon sur une ligne. Le contenu est le même.

## Formes déduites

Après avoir lu toute la source, un scan déduit les formes structurelles de chaque champ éligible
à partir des échantillons qu’il a gardés, sans relire la source. Elles sont écrites dans le
membre `derived.patterns` du premier niveau, une entrée par champ, et ne sont pas les
[formes configurées](../reference/configuration.md#formes), qui sont des détecteurs. Une forme
est ici une structure, comme deux majuscules suivies de quatre chiffres, trouvée parmi les
valeurs distinctes d’un champ : la découverte d’une structure, pas une règle que les données
doivent suivre.

```json
{
  "derived": {
    "patterns": {
      "grammar": {"name": "tabalyst.pattern", "version": 2},
      "algorithm": {"version": 1},
      "domain": "original",
      "fields": [
        {
          "dataset": "rows",
          "field": "column_1",
          "status": "complete",
          "eligibility": {
            "state": "eligible", "score": 1.0,
            "reasons": ["regular_structure"]
          },
          "population": {
            "source": "samples", "selection": "all", "complete": true,
            "available": 3000, "distinct": 3000,
            "occurrences": 3000, "occurrences_basis": "exact",
            "excluded": {
              "long_text_occurrences": 0, "non_string_values": 0,
              "empty_values": 0, "too_long_values": 0,
              "too_complex_values": 0
            }
          },
          "families": [
            {
              "id": "f1", "key": "UP-D", "d": 3000, "o": 3000,
              "patterns": [
                {
                  "id": "f1.p1",
                  "signature": [
                    {"kind": "literal", "text": "CLI", "min": 1, "max": 1},
                    {"kind": "literal", "text": "-", "min": 1, "max": 1},
                    {"kind": "digit_ascii", "min": 7, "max": 7}
                  ],
                  "render": "'CLI-'9{7}",
                  "format": "AAA-9{7}",
                  "lengths": [3, 7],
                  "d": 2178, "o": 2178,
                  "examples": [0, 1, 2],
                  "nodes": []
                }
              ],
              "tables": [],
              "examples": [0, 1, 2]
            }
          ],
          "other": {"structures": 0, "d": 0, "o": 0},
          "limits": []
        }
      ]
    }
  }
}
```

- `grammar` nomme la version des règles qui coupent une valeur en éléments et écrivent une
  signature, et celle de la notation de `render`. Un changement des règles augmente sa
  `version`. `algorithm.version` est la version de la découverte elle-même (ses scores et ses
  constantes).
- Chaque champ a une entrée. `status` vaut `complete`, `failed` ou `not_applicable` avec une
  `reason`. `failed` signifie que la déduction a levé une erreur sur ce champ (`reason` vaut
  `inference_error`) : `diagnostic` est l’indice d’une erreur `pattern_inference_failed` dans
  `diagnostics`, qui nomme le champ et le type de l’exception, et les autres champs et le reste
  du scan ne sont pas touchés.
- Chaque entrée a une `eligibility` : si le champ mérite une recherche de formes, décidé d’après
  les faits et les échantillons du scan avant de construire la moindre forme. Seul un champ
  `eligible` a des formes déduites ; les autres sont `not_applicable`, et leur `reason` est la
  première raison qui les a écartés. `state` vaut :
  - `eligible` : les valeurs ont une structure régulière.
  - `low_relevance` : le champ peut être évalué, mais une forme le décrirait mal (texte libre,
    une poignée de mots, nombres décimaux).
  - `excluded` : `exposure` (les valeurs d’un [champ sensible](#valeurs-sensibles) sont masquées
    ou cachées, donc aucune forme n’est déduite), `booleans_only`, `structures_only` (seulement
    des objets ou des tableaux), `long_texts_only` ou `no_values`.
  - `not_assessable` : il manque une information, `samples_withheld` ou `too_few_distinct`.

  `score` va de 0 à 1 et classe les champs (0 pour un champ exclu ou impossible à évaluer) ; un
  champ est éligible à partir de 0,35. `reasons` l’expliquent : `regular_structure` (au plus 6
  formes de longueur fixe, comme `AA-9999`, couvrent au moins 90 % des valeurs) ou
  `many_fixed_lengths` (ce n’est pas le cas, comme pour des ISBN avec des traits d’union ou du
  texte libre), `integer_digits` (une colonne d’entiers d’au moins 4 chiffres, lue comme du
  texte) ou `small_integers` (des entiers plus courts, lus comme des nombres ou des mesures),
  `decimal_numbers`, `no_structural_marks` (ni chiffre ni séparateur), `few_distinct` (moins de
  8 valeurs distinctes) et `semantic_detector` (un détecteur dit déjà ce que sont les valeurs,
  comme des dates, ce qui baisse le score sans exclure le champ).
- `population` est ce qu’a lu la déduction : les valeurs distinctes de
  l’[échantillon](#valeurs-distinctes-et-échantillons) du champ et de ses
  [échantillons par longueur](#échantillons-par-longueur), une seule fois chacune. `complete` vaut
  `true` quand la population contient toutes les valeurs distinctes du champ : l’échantillon est
  `all` et rien n’a été exclu ni coupé. `available` compte les valeurs utilisables et `distinct`
  celles qui ont participé. `excluded` compte les autres : les occurrences des
  [textes longs](#textes-longs), dont l’aperçu ne donne jamais la forme du texte entier
  (`long_text_occurrences`), et les valeurs qui ne sont ni des chaînes ni des entiers (un entier
  est lu comme son texte décimal), qui sont vides, qui sont plus longues que
  `scan.pattern_inference.max_value_length` ou qui ont plus de 32 éléments.
- `families` réunissent les valeurs d’une même structure : les classes de leurs éléments
  (chiffres, majuscules, minuscules, autres lettres) et leurs séparateurs, sans les longueurs
  (`key` : `UP-D` est des majuscules, un trait d’union, des chiffres). Deux structures qui ne
  diffèrent qu’au début ou à la fin d’un bloc, d’une ou de deux positions, forment une seule
  famille quand la partie qu’elles partagent est au moins aussi longue : `AK-12345` et
  `AK-1234X` (`composition` liste leurs clés). Chaque famille a un `id` (`f1`, `f2`, ...),
  classé par la plus grande de ses parts des valeurs distinctes et des occurrences, et ses
  nombres : `d` valeurs distinctes et `o` occurrences. Une structure qui n’a qu’une valeur est
  une famille à elle seule.
- Une famille liste ses `patterns`, une forme pour chaque combinaison de longueurs trouvée dans
  les valeurs, avec un `id` comme `f1.p1` : `'INV-'999`, `'INV-'9999` et `'INV-'99999` sont
  trois formes d’une même famille. Une forme a une longueur fixe à chaque position, jamais un
  intervalle. Sa `signature` est la liste de ses éléments : une classe de caractères
  (`digit_ascii`, `upper_ascii`, `lower_ascii`, `letter_unicode` pour les lettres de n’importe
  quelle écriture, `upper_digit`, `lower_digit`, `alphanumeric`) répétée de `min` à `max` fois
  (toujours le même nombre), ou un texte littéral (`literal`). Les séparateurs, les espaces et
  les signes sont toujours littéraux. Les caractères que toutes les valeurs d’une forme ont au
  début d’un élément deviennent un littéral : `'AK-'9999` ; une valeur fixe et les séparateurs
  qui la touchent sont écrits comme un seul bloc de texte, et une espace seule entre deux
  éléments telle quelle : `'AK-' 9999`. Une forme qui n’a qu’une valeur ne replie rien.
- `render` est une lecture courte de la signature : `9` pour un chiffre, `A` pour une majuscule,
  `a` pour une minuscule, `@` pour n’importe quelle lettre, `X` pour une majuscule ou un
  chiffre, `x` pour une minuscule ou un chiffre, `#` pour une lettre ou un chiffre, un nombre
  entre accolades pour les répétitions plus longues, et les lettres et chiffres littéraux entre
  apostrophes : `AA9999'A'` est deux majuscules, quatre chiffres et la lettre A. La `signature`
  fait référence. `format` est la forme exacte de la valeur la plus courante, et `lengths` les
  longueurs de ses éléments (un bloc fusionné compte pour un seul).
- Quand une forme contient plusieurs structures fusionnées, ses dernières positions prennent les
  classes de toutes (`'AK-'9999X`), et `nodes` liste les structures avec leurs propres nombres
  (`'AK-'99999`, `'AK-'9999A`), avec la `facet` `composition`. Les nombres de ces nœuds
  totalisent la forme, ceux des formes la famille.
- Une forme a aussi des **nœuds de contenu** quand une partie de ses valeurs se distingue par
  les premiers ou les derniers caractères d’un élément, ou par un élément court. `facet` dit ce
  que lit le nœud, en comptant à partir de 1 les éléments de la `key` de la structure (`UP-D` en
  a trois : les majuscules, le trait d’union et les chiffres) : `head:1` les premiers caractères
  des majuscules, `tail:3` les derniers caractères des chiffres, `token:3` l’élément entier (au
  plus 4 caractères). Un nœud a une `signature` et un `render` comme une forme (`'AK-'9999` ;
  une fin est écrite après la classe : `9{4}'00'`), sa `value` (le texte qu’il fixe à sa
  facette, écrit de gauche à droite, comme `AK` ; pour un nœud de `composition`, la structure
  qu’il lit), `also` quand un nœud a été fusionné avec lui (ce que fixait ce nœud : des paires
  `facet` et `value`), ses nombres `d` et `o`, son `level` (2 sous une forme) et un `gain` :
  `bits_d` et `bits_o`, les bits qu’il économise quand les valeurs sont décrites par lui plutôt
  que par la forme (une longueur de description, sur les valeurs distinctes et sur les
  occurrences ; l’un est négatif quand le nœud n’est gardé que pour l’autre mesure), et `sigma`,
  la part des bits des caractères qu’il lit qu’économise sa facette. Une facette est publiée à
  partir d’un `sigma` de 0,10, et seulement quand les caractères qu’elle lit s’écartent du
  hasard : des lettres tirées au hasard ne forment aucun nœud. Les nœuds d’une facette sont une
  partie de la forme, les autres valeurs en étant le reste. Un préfixe plus long de la même
  facette (`'AK'` puis `'AK1'`), ou une facette qui dépend du nœud (l’année, une fois le préfixe
  connu), est imbriqué dans ses `nodes`, jusqu’à `scan.pattern_inference.max_depth` niveaux (la
  forme est le premier). Chaque valeur compte pour le nœud le plus profond qui la contient.
- `d` et `o` comptent des valeurs distinctes et des occurrences. Les valeurs distinctes sont
  celles de la population. `o` est `exact` quand la population contient toutes les valeurs
  distinctes (`occurrences_basis`), et sinon un indicateur de découverte sur un échantillon : ce
  n’est pas la part des lignes du fichier, que seule une lecture ultérieure peut donner. Chaque
  valeur compte pour une seule famille et une seule forme.
- `examples` sont des identifiants d’entrées de l’échantillon du champ (voir
  [Valeurs distinctes et échantillons](#valeurs-distinctes-et-échantillons)). Un rapport garde moins de
  valeurs d’échantillon, donc certains identifiants peuvent y être introuvables.
- Les `tables` d’une famille sont de deux sortes. La `facet` `lengths` liste les combinaisons de
  longueurs que `scan.pattern_inference.max_patterns_per_family` a tenues hors de ses formes.
  Une facette de contenu (`head:N`, `tail:N`, `token:N`) publiée mais qu’aucun nœud ne lit,
  parce que les valeurs qu’elle répartit ne dépendent pas des nœuds, est un tableau de la
  famille : des `cells` avec `value` (les caractères, écrits de gauche à droite), `d` et `o`,
  `others` pour le reste, et le `gain` de la facette. Les cellules et `others` totalisent la
  famille.
- `other` compte les structures qu’aucune famille publiée ne lit, avec leurs valeurs distinctes
  (`d`) et leurs occurrences (`o`). `limits` nomme les budgets qui ont agi : `max_values` (la
  population a été réduite à `scan.pattern_inference.max_values`), `max_families`,
  `max_patterns_per_family`, `max_patterns` (les formes et les nœuds du champ, les nœuds de plus
  faible gain partant en premier) et `max_depth` (un nœud était au-delà de
  `scan.pattern_inference.max_depth` niveaux et a été laissé de côté).
- `scan.pattern_inference.enabled` à `false` laisse `derived` hors du document. Un
  [rapport](../report/json-profile.md) contient le bloc tel quel.

## Profil des caractères

`string_characteristics` compte les chaînes d’un champ d’après la nature de leurs caractères. Il
travaille sur les valeurs brutes, avant normalisation, et compte des occurrences de valeurs (une
valeur trouvée trois fois compte trois fois). Les parts ne sont pas conservées.

| Groupe | Membres |
| --- | --- |
| Casse | `uppercase`, `lowercase`, `mixed_case`, `no_letters`, `starts_uppercase`, `starts_lowercase` |
| Classes | `with_ascii_lowercase`, `with_ascii_uppercase`, `with_other_latin_letters`, `with_non_latin_letters`, `with_ascii_digits`, `with_other_digits` |
| Composition | `ascii_only`, `non_ascii`, `letters_only`, `digits_only`, `alphanumeric_only`, `letters_and_digits` |
| Espaces | `with_surrounding_whitespace`, `with_repeated_whitespace`, `with_line_breaks`, `with_tabs`, `with_non_breaking_spaces` |
| Caractères à problème | `with_control_characters`, `with_invisible_characters` (U+200B à U+200D, U+FEFF, U+2060), `with_replacement_character` (U+FFFD) |
| Totaux | `characters` (les caractères de toutes les valeurs), `distinct_characters` |
| Caractères spéciaux | `special_characters` : l’inventaire de la ponctuation et des symboles |

`distinct_characters` est le nombre exact de caractères distincts du champ. Il est `limited`
(raison `character_limit`) au-dessus de `limits.max_distinct_characters`. `special_characters`
liste, pour chaque caractère qui n’est ni une lettre, ni un chiffre, ni une espace, ni un
caractère de contrôle ou de mise en forme, son `char`, son `codepoint`, son `value_count` (les
valeurs distinctes qui le contiennent) et son `occurrence_count` (les occurrences de valeurs qui
le contiennent), le plus fréquent d’abord. La mesure donne `value_count_accuracy` : `exact`, ou
`upper_bound` pour un champ dont la table des valeurs distinctes a été libérée, puisqu’une
valeur qui revient dans un lot ultérieur est comptée de nouveau (`occurrence_count` reste
exact). Au-dessus de `limits.max_special_characters` caractères distincts, la mesure est
`limited` et n’en liste aucun, pour qu’une liste partielle ne soit jamais prise pour le tout.
Pour un champ sensible exposé avec `mask` ou `hide`, les compteurs restent et les deux
distributions sont `disabled`.

## Carte des caractères

`derived.characters.fields` a une entrée par champ, dans l’ordre des jeux de données et des
champs, chacune étant une [enveloppe de mesure](#enveloppes-de-mesure) de la carte des caractères
de ses chaînes (`status` vaut `complete`, `limited`, `not_applicable`, `disabled` ou `failed`).
Elle est calculée après le scan à partir des échantillons, jamais à partir de la source.

```json
{
  "dataset": "rows", "field": "name",
  "characters": {
    "status": "complete",
    "value": {
      "basis": "exact",
      "values": 4, "characters": 20, "distinct": 11,
      "top": [{"char": "a", "codepoint": 97, "occurrence_count": 3}],
      "scripts": [{"name": "LATIN", "occurrence_count": 20}],
      "categories": [{"name": "Ll", "occurrence_count": 17}],
      "ends_uppercase": 0, "ends_lowercase": 4, "title_case": 3,
      "with_emoji": 0, "emoji_sequences": 0, "emoji": []
    }
  }
}
```

- `basis` vaut `exact` quand le scan a listé toutes les valeurs distinctes, et `sample` quand la
  carte ne compte que les échantillons conservés. Une [seconde lecture](deep-format.md) la rend
  exacte.
- `top` liste les `limits.max_top_characters` caractères les plus fréquents (20 par défaut),
  lettres et chiffres compris, du plus fréquent au moins fréquent, puis par point de code. `A`
  et `a` sont deux caractères.
- `scripts` donne les caractères des lettres par écriture (le premier mot du nom Unicode :
  `LATIN`, `CYRILLIC`, `CJK`...). `categories` donne tous les caractères par catégorie générale
  Unicode (`Lu`, `Nd`, `Po`...) et totalise `characters`.
- `ends_uppercase` et `ends_lowercase` comptent les valeurs dont le dernier caractère est une
  majuscule ou une minuscule, et `title_case` les valeurs dont chaque mot commence par une
  majuscule (`Jean-Pierre`, pas `McDonald`). Les trois comptent des occurrences de valeurs.
- `emoji` liste les suites d’emoji les plus fréquentes (un emoji avec son teint et ses liants,
  un drapeau ou une touche forment une seule suite). Les emoji sont reconnus par une table
  d’intervalles, une approximation des emoji d’Unicode.
- Au-dessus de 65 536 caractères distincts ou de 10 000 emoji distincts, l’entrée est `limited`
  avec la raison `character_limit` et ne liste rien. Un champ exposé avec `mask` ou `hide` est
  `disabled`. `limits.max_top_characters` à 0 retire le bloc.

## Étapes de normalisation

`normalization.stages` liste `raw`, puis chaque étape dans l’ordre (`nfc`, `trim`,
`collapse_whitespace`, `casefold`, `strip_accents`). Chacune a `enabled`, `changed` (les valeurs
que l’étape a modifiées, à partir du résultat de l’étape active précédente ; `null` pour `raw`
et les étapes désactivées) et `cardinality` (les valeurs distinctes après l’étape, dans une
[enveloppe de mesure](#enveloppes-de-mesure)).

Une étape dont `changed` vaut 0 n’a rien modifié, donc elle laisse les valeurs distinctes telles
qu’elle les a trouvées. Elle a alors `equals`, le nom de l’étape dont elle prend le nombre
(l’étape active précédente, ou `raw`), et sa `cardinality` est celle de cette étape : exacte
quand celle-ci l’est, et `limited` avec les mêmes raison, limite et `lower_bound` quand la table
des valeurs distinctes a été libérée. L’estimation et la borne supérieure du nombre brut ne sont
que dans `values.cardinality`. `changed` est compté sur tout le scan, donc cela reste vrai même
quand la table a été abandonnée avant la fin.

Une étape qui a changé quelque chose après la libération de la table a un nombre `limited` sans
borne ni `equals` : ses valeurs distinctes ne peuvent pas être reconstruites à partir de valeurs
abandonnées. Une étape suivante qui n’a rien changé prend ce nombre. Quand aucune étape active
n’a changé de chaîne, `variant_groups` est complet et vide même si la table a été libérée,
puisqu’aucune graphie ne peut être regroupée avec une autre.

## Observations et limites

Après le scan, Tabalyst transforme ses faits en constats, écrits dans le membre `observations`
du premier niveau. Ils sont calculés à partir des nombres et des formes déduites, sans lire la
source, et ne contiennent aucune valeur, seulement des nombres et des références (champs,
enregistrements, diagnostics, formes).

```json
{
  "observations": {
    "version": 2,
    "truncated": false,
    "summary": {
      "informational": 19,
      "candidate_anomalies": 24,
      "confirmed_issues": 0,
      "limits": 7,
      "has_observations": true,
      "has_quality_issues": true,
      "has_limits": true
    },
    "datasets": [{"dataset": "rows", "...": "same as summary"}],
    "items": [
      {
        "id": "o1", "rule": "duplicate_rows", "category": "records",
        "status": "candidate_anomaly", "dataset": "rows",
        "population": "records", "count": 8, "of": 3000,
        "accuracy": "exact", "records": [1521, 1814]
      }
    ],
    "limits": [
      {
        "id": "l1", "dataset": "rows", "field": "column_19",
        "measure": "values.samples", "reason": "exposure"
      }
    ]
  }
}
```

- Une **observation** a une `rule`, une `category` et un `status`. `informational` est une
  remarque qui peut être tout à fait valide, comme une colonne presque vide. `candidate_anomaly`
  est un signal qu’aucune règle ne peut confirmer, comme une forme rare ou des lignes en double.
  `confirmed_issue` est un défaut dû à la structure de la source, comme des enregistrements
  exclus ou des noms de colonnes vides. `population` dit ce que compte `count` sur `of` ;
  `accuracy` vaut `exact`, `lower_bound` (une limite empêche le nombre d’être exact, et
  `limited_by` la nomme) ou `sample`.
- Les règles de la version 2 sont `excluded_records`, `ambiguous_header`, `duplicate_rows`,
  `mixed_types`, `type_outliers`, `ambiguous_dates`, `variant_groups`, `minority_pattern`,
  `minority_length` (une longueur réunit au moins 95 % d’au moins 20 chaînes et les autres au
  plus 5 % : une valeur mal formée qu’une forme a absorbée), `missing_values`, `empty_column`,
  `constant_column`, `trimmed_cells` et `collapsed_whitespace`. Une règle s’applique à un champ,
  à un jeu de données ou à tout le scan (sans `dataset`). Leurs seuils sont des constantes de la
  version.
- Une **limite** est ce que le scan n’a pas pu établir : une mesure arrêtée par une limite du
  scan (`values.cardinality`, `records.duplicates.count`), un échantillon réduit par le budget
  de mémoire ou retenu par l’exposition, une structure tronquée ou une déduction qui a échoué.
  Ce n’est jamais un défaut des données, donc elle est listée à part des observations. Une étape
  qui répète la limite de son entrée n’est pas listée de nouveau.
- `summary` et `datasets` (un par jeu de données) comptent les constats et donnent trois
  indicateurs : `has_observations` (une observation quelconque), `has_quality_issues` (une
  anomalie possible ou un problème confirmé) et `has_limits`. Ils portent sur le scan et sur
  chaque jeu de données ; pour un champ, lisez les éléments.
- Les `items` sont triés par statut (problèmes confirmés d’abord), puis par jeu de données et
  par champ, et au plus `scan.observations.max_items` (1 000) d’entre eux et des limites sont
  listés. `truncated` dit qu’une liste est plus courte que son nombre ; les nombres de `summary`
  sont complets.
- `scan.observations.enabled` à `false` laisse le membre de côté. Si le calcul échoue, le membre
  est aussi laissé de côté et une erreur `observations_failed` dans `diagnostics` le dit ; le
  scan est complet. Un [rapport](../report/json-profile.md) contient le membre tel quel ; ses
  `issues` ne changent pas.

## Schéma JSON

Le paquet contient le schéma JSON du document de scan,
`tabalyst/schemas/tabalyst.scan.schema.json`, aussi disponible par
`tabalyst.scanner.schema.scan_schema()`. Il décrit le document de base, `derived` (les
[formes déduites](#formes-déduites)) et `observations` (les
[observations](#observations-et-limites)), et accepte les espaces de noms `analyses` et
`report`, que des extensions de la base peuvent ajouter. Le paquet contient aussi le schéma du
rapport, `tabalyst/schemas/tabalyst.report.schema.json`
(`tabalyst.report_schema.report_schema()`). Les règles qui lient plusieurs membres, comme un
nombre qui doit être égal à la somme de ses parties, sont vérifiées par
`tabalyst.scanner.validation.check_scan()`, qui renvoie les invariants enfreints.

## Détecteurs

```json
{
  "id": "number",
  "version": 1,
  "status": "complete",
  "coverage": {
    "eligible": 2, "tested": 2, "matched": 2, "ambiguous": 0,
    "invalid": 0, "not_matched": 0, "not_tested": 0,
    "share_tested": 1.0, "share_eligible": 1.0
  },
  "formats": [{"format": "0", "count": 1}, {"format": "0.0", "count": 1}],
  "evidence": {
    "matched": ["12.50", "7"], "ambiguous": [],
    "invalid": [], "not_matched": []
  },
  "details": {},
  "adaptive": null
}
```

Chaque détecteur est listé pour chaque champ, avec le statut `complete`, `not_applicable`,
`disabled` ou `failed`.

- `coverage` : les valeurs `eligible` d’un type accepté, réparties en `matched`, `ambiguous`
  (plusieurs lectures, comme `01/02/2026`), `invalid` (la bonne forme avec un contenu faux,
  comme un 13e mois), `not_matched` et `not_tested`. Les parts sont arrondies à quatre
  décimales.
- `formats` : les formes reconnues, comme `YYYY-MM-DD` ou `#,##0.0`, par nombre.
- `evidence` : les premières valeurs distinctes de chaque état.
- `details` : des nombres propres au détecteur, comme les domaines des courriels ou les indices
  d’ambiguïté. Les détecteurs `email`, `phone` et `postal_code` ajoutent `keys` : l’extension et
  le domaine d’une adresse, la région et l’indicatif d’un numéro, le premier caractère et la
  zone d’un code postal, comptés exactement avec leurs occurrences (`key`, `occurrences`, puis
  les `keys` et `others` en dessous) et publiés même pour un champ masqué ; voir
  `scan.exposure.detector_keys`.
- `adaptive` : `null` quand le détecteur a testé toutes les valeurs du champ. Quand il n’a
  reconnu aucune des `detection.warmup_values` premières valeurs distinctes, ou au plus
  `detection.rare_share` d’entre elles et aucune dans la seconde moitié de cette phase d’essai,
  il est sauté pour les autres valeurs sauf des valeurs de contrôle, et `adaptive` vaut
  `{"skipped_after": 10000, "warmup_reactions": 0, "not_tested": 1200, "diagnostic": null}` : la
  taille de la phase d’essai, les valeurs qu’il y a reconnues, les valeurs qu’il n’a pas testées
  (comprises dans `coverage.not_tested`) et l’indice d’un avertissement
  `detector_skipped_reacted` quand les valeurs de contrôle ont été reconnues plus souvent que ne
  le permettait la phase d’essai, ce qui signifie que ses nombres sont incomplets. `number` et
  `date` ne sont jamais sautés.

Les détecteurs intégrés sont `number`, `date`, `boolean`, `enumeration`, `email`, `url`,
`phone`, `postal_code`, `currency`, `percentage`, `quantity`, `uuid` et `ip_address`. Les formes
de la configuration apparaissent sous le nom `pattern:<id>`. Les détecteurs vérifient la
syntaxe, jamais l’existence réelle.

Les indices sont publiés, et la configuration résout une ambiguïté, par exemple avec
`detectors.date.ambiguous_order`. Les nombres sont aussi lus d’après les preuves de leur propre
colonne, sans jamais deviner :

- Quand au moins `detectors.number.min_evidence` (3) nombres sans ambiguïté d’un champ utilisent
  une convention et qu’aucun n’utilise l’autre, les nombres ambigus (`1,234`) sont lus dans
  cette convention et comptés dans `numeric`. Avec une virgule décimale prouvée (`2,5`,
  `1.234,56`), une valeur comme `1.250` est lue comme 1250, un groupe de milliers, et non comme
  1,25.
- Une colonne qui utilise les deux conventions, ou trop peu de preuves, est lue comme avant :
  ses nombres ambigus restent hors de `numeric`. Des espaces entre les milliers (`1 234`) ne
  prouvent rien à elles seules.
- Le détecteur `number` nomme ce qui a été fait dans `details.ambiguity.resolution` :

  ```json
  {"convention": "comma", "source": "evidence",
   "evidence": {"comma": 490, "dot": 0}, "resolved": 110}
  ```

  `resolved` compte les nombres lus d’après les preuves. Sa `coverage` et ses `formats`
  décrivent toujours la façon dont les valeurs sont écrites, donc `1,234` y reste `ambiguous` et
  `numeric.count` peut dépasser `coverage.matched`.
- `detectors.number.infer_convention: false` désactive la règle, et
  `detectors.number.ambiguous_convention` l’emporte toujours sur elle.
- Les nombres JSON et Excel sont déjà des nombres : ils sont gardés tels quels, jamais lus dans
  une convention. Seules les valeurs de texte le sont.

La seconde lecture lit les nombres d’un tel champ comme le scan les a comptés.

Les dates dont les deux lectures donnent le même jour (`06-06-2020`) n’ont pas besoin d’un
ordre. Le détecteur `date` les compte comme reconnues, sans format, et publie leur nombre dans
`details.ambiguity.same_day`. Elles ne sont ni dans `count` et `candidates` (les dates ambiguës)
ni dans `evidence`, puisqu’elles ne prouvent aucun ordre.

## Valeurs sensibles

Un champ est sensible quand un détecteur sensible (`email`, `phone`, `ip_address`, ou une forme
déclarée `sensitive`) a reconnu une de ses valeurs. Avec l’exposition `mask`, ses valeurs
listées, ses exemples et ses groupes de variantes montrent des masques : les majuscules
deviennent `A`, les autres lettres `a` et les chiffres `9`. Les masques égaux sont fusionnés.
Sous `mask` et `hide`, les blocs `numeric` et `temporal` d’un champ sensible sont `disabled`,
puisqu’un minimum ou une étendue de dates est déjà une valeur. Les nombres d’occurrences ne sont
jamais masqués.

## Diagnostics

```json
{
  "code": "csv_width_mismatch",
  "level": "error",
  "message": "...",
  "count": 2,
  "dataset": "rows",
  "field": null,
  "detector": null,
  "details": {},
  "locations": [{"record": 2, "line": 3}, {"record": 3, "line": 4}]
}
```

`measures_limited` a un diagnostic par champ (`field` est l’identifiant du champ), avec
`details.measures` qui associe chaque mesure limitée, comme `values.cardinality`, à sa raison ;
son `count` est le nombre de mesures limitées. `details` est vide pour les autres codes.

Les diagnostics décrivent des événements techniques, pas la qualité des données :
enregistrements exclus, limites atteintes (`field_limit`, `depth_limit`, `measures_limited`,
`global_budget`, `record_budget`, `sample_budget`), collections introuvables, échecs de
détecteurs et échec d’une analyse qui suit le scan (`pattern_inference_failed`,
`observations_failed`). `level` vaut `error` ou `warning`. `count` est toujours complet ;
`locations` liste au plus `errors.max_locations` emplacements, avec `record` et `line` pour CSV
et JSONL, `record` et `element` pour JSON. Pour JSONL, `line` est le numéro de la ligne
physique, lignes vides comprises, et `record` compte les lignes non vides.
