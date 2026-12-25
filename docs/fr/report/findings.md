---
title: "Catalogue des constats"
description: "Tous les constats d’erreur, de point à vérifier et d’information que Tabalyst Report donne sur une colonne, avec leur code, ce qu’ils comptent, quand ils s’appliquent, leur détail et leurs limites, tels que le profil JSON les contient."
---

Un **constat** est ce qu’une règle a trouvé dans une colonne : un nombre d’une seule unité, dans
une population, avec sa précision. Tabalyst a trois classes de constats. Une **erreur** est une
valeur qu’une règle déterministe prouve invalide. Un **point à vérifier** est une ambiguïté ou
un écart qui mérite un coup d’œil, jamais la preuve d’une erreur. Une **information** est un
fait sur une colonne. Il n’y a pas de classe Avertissement.

Chaque constat a un `code` stable. Cette page les liste tous, tels que le
[profil JSON](json-profile.md) les contient. Le rapport HTML est une lecture des mêmes données
et ses mots peuvent changer ; les codes et les membres ci-dessous n’en dépendent pas.

```text
report.datasets[].columns[].summary.findings
  missing   Missing positions of the column
  errors    Errors: findings, state and checks behind them
  issues    Issues: findings, state and checks behind them
```

## Les codes en un coup d’œil

Douze codes donnent un constat dans `errors` ou `issues`. Deux autres énoncent un fait.

| Code | Classe | Compte | Unité | Sur | Membre de détail |
| --- | --- | --- | --- | --- | --- |
| `temporal.invalid_calendar` | Erreur | Dates qui n’existent pas | occurrences | valeurs de date | aucun |
| `semantic.invalid` | Erreur | Valeurs qui n’ont pas la forme ou la syntaxe de leur type | occurrences | valeurs testées par le détecteur | aucun |
| `type.outside_family` | Erreur | Valeurs qui ne sont pas des nombres dans une colonne numérique | occurrences | valeurs présentes | aucun |
| `temporal.ambiguous_date` | Point à vérifier | Dates qui conviennent à deux ordres jour-mois | occurrences | valeurs de date | `dates` |
| `number.ambiguous` | Point à vérifier | Nombres qui ont plus d’une lecture | occurrences | valeurs testées par le détecteur | aucun |
| `categorical.case_variants` | Point à vérifier | Groupes de graphies d’un même texte | groupes | aucune population | `variants` |
| `pattern.minority` | Point à vérifier | Valeurs distinctes d’une forme rare | valeurs distinctes | valeurs distinctes | `patterns` |
| `length.minority` | Point à vérifier | Valeurs d’une longueur rare | occurrences | valeurs de texte | `lengths` |
| `type.mixed` | Point à vérifier | Valeurs en dehors du type technique le plus proche | occurrences | valeurs présentes | `types` |
| `identifier.repetition` | Point à vérifier | Répétitions après la première occurrence | occurrences | valeurs présentes | aucun |
| `text.surrounding_whitespace` | Point à vérifier | Valeurs avec des espaces autour du texte | occurrences | valeurs de texte | `whitespace` |
| `text.repeated_whitespace` | Point à vérifier | Valeurs avec des espaces répétées à l’intérieur | occurrences | valeurs de texte | `whitespace` |
| `presence.empty_column` | Information | Positions d’une colonne vide | positions | positions | aucun |
| `values.constant_column` | Information | Positions d’une colonne constante | positions | positions | aucun |

Dans le JSON, un constat a : `code`, `cls` (`error`, `issue`), `field`, `count`, `unit`,
`population` (sa sorte `kind` et sa taille `size`), `share` (numérateur, dénominateur,
pourcentage), `accuracy`, `status`, `basis` (les identifiants des observations qui le fondent),
`examples` avec `examples_state`, et `overlaps`. Un nombre est exact, sauf si son `accuracy`
vaut `lower_bound` (une limite l’a arrêté), `sample` ou `estimated`. Une part a sa propre
précision et vaut `null` quand la population n’est pas connue.

```json
{
  "code": "temporal.ambiguous_date",
  "cls": "issue",
  "field": "column_5",
  "count": 10857,
  "unit": "occurrences",
  "population": {"kind": "occurrences", "size": 99994},
  "accuracy": "exact",
  "status": "detected",
  "basis": ["o4"],
  "examples_state": "shown"
}
```

Deux constats ne sont jamais additionnés, sauf si l’un prouve qu’ils couvrent les mêmes
valeurs ; `overlaps` liste les codes dont le chevauchement est prouvé et est vide sinon. Les
totaux du jeu de données n’additionnent que les constats d’un même code comptés dans une même
unité.

## Erreurs

Une erreur demande une colonne dont la classification est `established`. Sur une colonne dont le
type n’est que `candidate` ou est `undetermined`, le même fait est donné comme un point à
vérifier avec le même code, et l’aperçu du constat le dit.

### `temporal.invalid_calendar`

- **Catégorie :** colonnes temporelles (Date, Date et heure, Heure).
- **Compte :** les valeurs que le détecteur de dates lit comme une date et refuse : une date
  impossible dans le calendrier (`2025-02-30`), une heure (`25:00`) ou un décalage impossible,
  des séparateurs mélangés (`2025/01-15`) et une composante de mauvaise largeur.
- **Source :** le détecteur `date`, `coverage.invalid`, sur ses valeurs éligibles. Une valeur
  qui n’a pas la forme d’une date n’est pas comptée.
- **Détail :** aucun ; les exemples viennent avec le constat.
- **Limites :** les raisons ne sont pas séparées. Une date acceptée peut quand même être fausse.
  Restreindre `scan.detectors.date.orders` fait compter comme invalide une date d’un ordre
  exclu.

### `semantic.invalid`

- **Catégorie :** colonnes classées Courriel, Téléphone, Code postal, URL, Adresse IP ou UUID.
  Un seul code couvre les six ; le détecteur est nommé dans `basis`.
- **Compte :** les valeurs qui n’ont pas la forme du type, ou qui l’ont sans en respecter la
  syntaxe. Par exemple `K0J S9` dans une colonne de codes postaux, une espace dans la partie
  locale d’un courriel, un indicatif régional qu’aucun numéro de téléphone n’a, un code postal
  canadien avec une lettre que Postes Canada n’utilise pas, un port au-dessus de 65 535, un
  octet au-dessus de 255, ou un chiffre non hexadécimal dans un UUID.
- **Source :** le détecteur du type de la colonne, `coverage.invalid` plus
  `coverage.not_matched`. Un détecteur d’un autre type qui trouve des valeurs dans la colonne ne
  la contraint pas.
- **Détail :** aucun.
- **Limites :** la syntaxe seulement, aucun code n’est cherché dans une liste. Le type est
  établi par le détecteur et le nom de la colonne, donc une valeur en dehors compte.

### `type.outside_family`

- **Catégorie :** colonnes classées et typées Entier ou Nombre décimal.
- **Compte :** les valeurs présentes qui ne sont pas des nombres : un mot, un symbole ou un code
  de devise. Les décimaux d’une colonne d’entiers sont des nombres et ne sont pas comptés.
- **Source :** `technical_type.outside_count`, exact sur les valeurs lues.
- **Détail :** aucun.
- **Limites :** dit quelles valeurs ne sont pas des nombres, pas ce qu’elles auraient dû être.
  Les colonnes Date, Oui/non et Texte n’ont pas de contrôle : une date impossible a son propre
  code, et une colonne de texte n’a pas de famille dont une valeur pourrait sortir.

## Points à vérifier

Un point à vérifier ne demande pas de classification établie : il énonce ce que le scan a
trouvé, dans n’importe quelle colonne. Une date ambiguë dans une colonne de texte est un point à
vérifier.

### `temporal.ambiguous_date`

- **Compte :** les dates que deux ordres de jour et de mois configurés lisent toutes deux comme
  valides, comme `03/04/2024`.
- **Source :** l’observation `ambiguous_dates`, sur les valeurs de date.
- **Détail** (`finding_details.dates`) : `ambiguous_count` ; `candidates`, les paires de formats
  qui conviennent aux mêmes valeurs avec leurs nombres ; `readings`, les valeurs sans ambiguïté
  pour chaque ordre jour-mois ; `formats`, les formats lus sans aucun doute, chacun avec son
  ordre et son nombre ; `more_candidates` et `more_formats` quand les listes sont bornées (six
  chacune). Aucun exemple : un format est une forme.
- **Réglages :** `scan.detectors.date.ambiguous_order` (`DMY` ou `MDY`) lit les valeurs d’une
  seule façon, et le scan ne donne alors aucune observation. `deep.datetime.infer_order` permet
  à la seconde lecture de les lire d’après ce que prouve la colonne. Voir
  [Configuration](../reference/configuration.md#détecteurs).
- **Limites :** une date ambiguë n’est pas fausse. Tabalyst ne devine jamais l’ordre.

### `number.ambiguous`

- **Compte :** les nombres dont les séparateurs permettent plus d’une lecture, comme `1,234`.
- **Source :** le détecteur `number`, `coverage.ambiguous`, sur ses valeurs éligibles. Un nombre
  donné par un détecteur testé en partie est une borne inférieure.
- **Détail :** aucun.
- **Réglages :** `scan.detectors.number.ambiguous_convention`, `infer_convention` et `min_evidence`.
- **Limites :** un nombre ambigu n’est pas faux. Tabalyst ne devine pas.

### `categorical.case_variants`

- **Compte :** les groupes de valeurs qui ne diffèrent que par la casse, les accents ou les
  espaces, comme `Montréal` et `MONTREAL`. L’unité est le groupe, jamais les occurrences qu’il
  contient, et il n’y a pas de population, donc pas de part.
- **Source :** l’observation `variant_groups`, construite par les étapes de normalisation.
- **Détail** (`finding_details.variants`) : les plus grands groupes, chacun avec sa clé de
  comparaison, son nombre d’occurrences, ses graphies distinctes et leurs nombres, la plus
  fréquente d’abord ; `truncated` signale une liste bornée. Masqué pour une colonne masquée,
  vide pour une colonne cachée.
- **Réglages :** `scan.normalization.casefold`, `strip_accents`, `trim`, `collapse_whitespace` ;
  `scan.limits.max_variant_groups` et `max_variants_per_group`.
- **Limites :** les variantes sont des graphies d’un même texte ; elles ne prouvent pas que les
  graphies veulent dire la même chose. La graphie la plus fréquente est la cible probable d’une
  correction, les autres sont les candidates à revoir.

### `pattern.minority`

- **Compte :** les valeurs distinctes écrites dans une forme que peu de valeurs partagent.
- **Règle :** une forme couvre au moins 80 % des valeurs distinctes et les formes minoritaires
  au plus 5 % chacune. Ces seuils sont des constantes de la version des règles, pas des
  réglages.
- **Source :** l’observation `minority_pattern` et les formes déduites. La précision est
  `sample` quand la découverte a lu un échantillon des valeurs distinctes (le contrôle est alors
  `partial`, raison `patterns_sample`).
- **Détail** (`finding_details.patterns`) : la forme dominante avec ses valeurs distinctes ; les
  formes minoritaires, les plus grandes d’abord (cinq au plus), chacune avec ses valeurs
  distinctes et jusqu’à trois exemples pris dans un échantillon ; `more_patterns`. Une forme
  peut ne montrer aucun exemple, ce qui ne dit rien des autres.
- **Limites :** une forme rare est un écart à examiner, pas une contrainte. Une colonne masquée
  ou cachée n’a ni forme ni détail.

### `length.minority`

- **Compte :** les valeurs de texte dont la longueur diffère de celle que partagent presque
  toutes les valeurs.
- **Règle :** au moins 20 valeurs de texte, une longueur en réunit au moins 95 % et les autres
  longueurs au plus 5 % ensemble. Les longueurs comptent les caractères de la valeur après
  normalisation. Deux longueurs légitimes rendent la règle sans objet (état `not_applicable`,
  raison `no_dominant_length`).
- **Source :** l’observation `minority_length`, d’après l’histogramme exact des longueurs.
- **Détail** (`finding_details.lengths`) : la longueur dominante, et chaque autre longueur avec
  son nombre et jusqu’à trois textes d’exemple (cinq longueurs au plus ; `more_lengths`). Les
  textes suivent l’exposition de la colonne ; les longueurs et les nombres non.
- **Limites :** une longueur minoritaire peut être légitime. Elle trahit souvent une valeur mal
  formée qu’une forme a absorbée.

### `type.mixed`

- **Compte :** les valeurs en dehors du type technique le plus proche, dans une colonne dont le
  type technique est `mixed`.
- **Source :** l’observation `mixed_types`, sur les valeurs présentes.
- **Détail** (`finding_details.types`) : la composition de la colonne par type technique
  (`type`, `count`) par nombre décroissant, et le type dont elle est le plus proche. Des codes
  et des nombres, aucun exemple.
- **Limites :** une valeur d’un autre type peut être légitime. La composition liste tous les
  types comptés, et pas seulement les valeurs en dehors du type le plus proche.

### `identifier.repetition`

- **Catégorie :** colonnes classées dans la famille Identifiant.
- **Compte :** les valeurs présentes moins les valeurs distinctes (`N - D`) : les occurrences
  après la première de chaque identifiant. Pour `A, A, A, B`, c’est 2.
- **Source :** le nombre exact de valeurs analytiques distinctes. Quand il n’est pas exact, le
  contrôle est `not_assessed` (raison `cardinality_not_exact`). Un identifiant unique a prouvé
  son unicité et n’en a aucune.
- **Détail :** aucun. La carte de la [page de colonne](read-report.md#page-de-colonne) renvoie au
  bloc *Unicité de l’identifiant*, qui sépare les répétitions qu’expliquent des copies exactes
  de lignes entières de celles qui restent entre des enregistrements distincts.
- **Limites :** ce n’est ni le nombre d’occurrences en double ni le nombre d’identifiants qui se
  répètent. Le nombre est brut : il reste le même, que les répétitions viennent de lignes
  copiées ou de deux enregistrements différents qui partagent un ID. La décomposition est dans
  `summary.identifier_uniqueness` du [profil JSON](profile-changelog.md) ; elle ne transforme
  jamais ce point à vérifier en erreur et ne le cache jamais.

### `text.surrounding_whitespace` et `text.repeated_whitespace`

- **Compte :** les valeurs de texte que l’étape `trim` a changées (espaces avant ou après le
  texte), et celles que l’étape `collapse_whitespace` a changées (espaces répétées à
  l’intérieur).
- **Source :** les observations `trimmed_cells` et `collapsed_whitespace`. Les deux sont des
  remarques dans le scan ; le rapport les donne comme des points à vérifier. Une étape
  désactivée donne `not_assessed` (raison `stage_disabled`).
- **Détail** (`finding_details.whitespace`) : `stages`, les cellules que chaque étape a
  changées ; `examples` de l’échantillon, par `kind` (`leading`, `trailing`, `repeated`),
  jusqu’à trois par sorte, chaque valeur gardant ses espaces. Une valeur de deux sortes est
  listée sous la première. Les nombres sont donnés par étape, jamais par sorte, et l’échantillon
  ne dit rien des exemples laissés de côté.
- **Réglages :** `scan.normalization.trim` et `collapse_whitespace`.
- **Limites :** les espaces sont souvent invisibles et ne disent rien du sens de la valeur.

## Informations

Deux faits sur une colonne ne sont jamais une erreur ni un point à vérifier et n’ont pas
d’entrée dans `errors` ou `issues`. Ce sont des observations du scan (`empty_column` et
`constant_column`, statut `informational`), contenues dans `observations.items`.

| Code | Signification |
| --- | --- |
| `presence.empty_column` | Toutes les positions de la colonne sont manquantes |
| `values.constant_column` | Toutes les valeurs présentes sont les mêmes |

## Valeurs manquantes

Les positions manquantes ont leur propre membre, `findings.missing`, séparé des erreurs et des
points à vérifier : une valeur manquante n’est jamais à elle seule une erreur ni un point à
vérifier. Il contient `count`, `unit` (`positions`, ou `occurrences` sous un tableau JSON),
`population`, `share`, toujours exacts, et `components` : `absent`, `null`, `empty`, `blank` et
`marker`. La définition d’une valeur manquante est `scan.values.missing`.

## États d’un contrôle

Chaque liste (`errors`, `issues`) a un `state` et des `assessments`, un par contrôle, avec son
`code`, son `state`, son `accuracy`, `eligible`, `tested` et `reason`. Ils distinguent une
colonne saine d’une colonne qu’un contrôle n’a pas couverte.

| État | Signification |
| --- | --- |
| `detected` | Le contrôle s’est exécuté et a trouvé quelque chose |
| `none_detected` | Le contrôle s’est exécuté en entier et n’a rien trouvé |
| `partial` | Le contrôle n’a couvert qu’une partie des valeurs, donc un nombre est une borne inférieure et aucune absence n’est prouvée |
| `not_assessed` | Le contrôle était désactivé ou ne s’est jamais exécuté |
| `not_applicable` | Le contrôle n’a pas de sens pour cette colonne |
| `failed` | Le contrôle a donné un diagnostic ; ce n’est jamais une valeur invalide |

La raison (`reason`) d’une évaluation, quand il y en a une :

| Raison | État | Signification |
| --- | --- | --- |
| `not_temporal`, `not_semantic_type`, `not_numeric_type`, `not_identifier` | `not_applicable` | La classification de la colonne n’est pas celle que concerne le code |
| `no_values`, `no_text`, `too_few_values`, `no_dominant_length` | `not_applicable` | Rien à tester, ou la règle n’a pas de sens sur ces valeurs |
| `disabled`, `stage_disabled`, `detector_missing`, `no_check` | `not_assessed` | Un détecteur ou une étape est désactivé ou absent, ou aucun contrôle n’existe |
| `patterns_unavailable` | `not_assessed` | Le scan n’a déduit aucune forme pour la colonne |
| `cardinality_not_exact` | `not_assessed` | Le nombre de valeurs distinctes n’est pas exact |
| `observations_truncated` | `partial` | `scan.observations.max_items` a coupé la liste des observations |
| `observations_unavailable` | `not_assessed` | Le scan ne contient pas d’observations |
| `patterns_sample` | `partial` | Les formes ont été déduites d’un échantillon |

L’état d’une liste entière est `detected` quand elle contient un constat. Sinon, les contrôles
applicables décident : tous dans un même état donnent cet état, un mélange qui comprend un
contrôle terminé ou partiel est `partial`, et un mélange de `failed` et de `not_assessed` est
`failed`.

## Exemples et colonnes sensibles

`examples` et les membres de `finding_details` passent par l’exposition de la colonne avant
d’être écrits : `shown`, `masked` (masques fusionnés) ou `hidden` (aucun), dans
`examples_state`. Les nombres, les longueurs, les formats et les noms de types décrivent des
formes et des quantités et restent quelle que soit l’exposition. Un exemple est coupé à 64
caractères, avec `truncated`. Les exemples viennent des échantillons que contient déjà le scan,
jamais du fichier source, donc un cas rare peut n’en avoir aucun.

## Observations du scan

Les constats sont construits à partir des `observations` du scan, reprises telles quelles dans
le profil. Voici les règles de la version 2, avec la catégorie et le statut que fixe la version.
Voir aussi [Observations et limites](../scan/format.md#observations-et-limites).

| Règle | Catégorie | Statut | Portée | Code du constat |
| --- | --- | --- | --- | --- |
| `excluded_records` | enregistrements | problème confirmé | jeu de données | aucun |
| `ambiguous_header` | noms | problème confirmé | jeu de données | aucun |
| `duplicate_rows` | enregistrements | anomalie possible | jeu de données | aucun |
| `mixed_types` | types | anomalie possible | champ | `type.mixed` |
| `type_outliers` | types | anomalie possible | champ | aucun |
| `ambiguous_dates` | dates | anomalie possible | champ | `temporal.ambiguous_date` |
| `variant_groups` | normalisation | anomalie possible | champ | `categorical.case_variants` |
| `minority_pattern` | formes | anomalie possible | champ | `pattern.minority` |
| `minority_length` | formes | anomalie possible | champ | `length.minority` |
| `missing_values` | présence | information | champ | `findings.missing` |
| `empty_column` | présence | information | champ | `presence.empty_column` |
| `constant_column` | valeurs | information | champ | `values.constant_column` |
| `trimmed_cells` | normalisation | information | champ | `text.surrounding_whitespace` |
| `collapsed_whitespace` | normalisation | information | champ | `text.repeated_whitespace` |

Les observations sans code de constat restent dans `observations.items`. L’observation
`type_outliers` compte les valeurs en dehors d’un type technique ; l’erreur
`type.outside_family` lit le type technique lui-même, et une colonne Date ou Oui/non n’a pas de
constat pour cela.

Les autres codes de constats (`type.outside_family`, `semantic.invalid`,
`temporal.invalid_calendar`, `number.ambiguous`, `identifier.repetition`) lisent des détecteurs,
le type technique ou le nombre de valeurs distinctes plutôt qu’une observation.

## Totaux du jeu de données

`report.datasets[].table` additionne les constats des colonnes. `quality` compte les colonnes
avec des erreurs, avec seulement des points à vérifier et sans constat. `signals` a une entrée
par code et par unité, avec `total`, `lower_bound` et les `columns` concernées, chacune avec son
`count`. Voir [Profil JSON](json-profile.md).
