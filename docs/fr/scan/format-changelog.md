---
title: "Journal des modifications du format du scan"
description: "Version actuelle du format et révisions du document JSON écrit par tabalyst scan."
---

Un document de scan écrit par `tabalyst scan` identifie son contrat expérimental par trois champs :

```json
{
  "format": "tabalyst.scan",
  "format_version": "0.2.0",
  "format_revision": 4
}
```

`format` identifie la sorte de document. `format_version` nomme la famille de compatibilité, et
`format_revision` augmente à chaque changement significatif de structure ou de sens dans cette
famille. Le [profil JSON](../report/profile-changelog.md) a sa propre version et son propre
journal. Les révisions de la bêta peuvent être incompatibles ; aucune migration automatique
n’est fournie. `tabalyst report --scan` ne lit que la version actuelle de Scan : scannez de
nouveau la source pour utiliser un document plus ancien.

## Version 0.2.0, révision 1 (2026-10-06)

C’est le point de départ du [format du scan](format.md) actuel. Il décrit les sources CSV, JSON,
JSONL et Excel, leur configuration effective, les jeux de données, les champs, les détecteurs,
les faits sur les enregistrements, les limites et les diagnostics.

## Version 0.2.0, révision 2 (2026-10-10)

Ajoute `run` (début, durée, temps, processus, pic de mémoire), `source.shape` (taille globale de
la source), les membres `quote`, `bom` et `line_ending` du CSV, et `details` dans les
diagnostics ; `measures_limited` est un diagnostic par champ.

Aussi dans la révision 2 :

- `values.cardinality` nomme son domaine (`domain`, `original`), son `accuracy` et son
  `identity_accuracy`. Un nombre limité ajoute `upper_bound` et, pour la raison
  `distinct_limit`, `threshold_reached_at_record` et `overflow_detected_at_record`.
- `scan.limits.max_samples` est la taille de l’échantillon que le scan garde par champ : 10 000
  par défaut (100 auparavant), au plus 100 000 et au plus `max_distinct_per_field`. La valeur
  effective est dans `config`.
- `values.samples` est l’échantillon des valeurs d’origine (pas des valeurs d’analyse) :
  `selection` vaut `all` (toutes les valeurs distinctes, dans l’ordre d’apparition) ou
  `bottom_k` (les `k` valeurs de plus petite priorité de hachage, avec `k`, `hash` et
  `threshold`), ce qui remplace `uniform_distinct` et `first_seen`. Chaque entrée gagne `id`,
  `count_accuracy` et `identity_accuracy`. Pour un champ sensible, `kept` peut être inférieur à
  `of`.
- `values.cardinality.estimate` : l’estimation KMV du nombre de valeurs distinctes d’un champ
  limité (`accuracy` vaut `estimated`), quand l’échantillon a vu tout le champ.
- `scan.random_seed` est un entier de 0 à 2^64 - 1.
- Les valeurs plus longues que `scan.limits.max_stored_value_length` ont leur propre petit
  échantillon, `values.samples.long_texts` : un aperçu borné, les longueurs d’origine,
  `truncated` et une empreinte du texte complet, avec une identité `fingerprint_based` (voir
  [Textes longs](format.md#textes-longs)). Elles ne sont plus exclues de l’estimation du nombre de
  valeurs distinctes, qui additionne les valeurs conservées et les textes longs
  (`estimate.parts` ; `k` et `theta_hex` passent dans les parties). Nouvelles limites :
  `max_long_samples` (100), `long_preview_chars` (200) et `max_sample_memory` (512 Mio).
- Les échantillons ont un budget de mémoire : `values.samples` et `long_texts` peuvent porter
  `requested_k` et la `reason` `memory_budget` quand une taille a été réduite, et le scan ajoute
  l’avertissement `sample_budget` (voir
  [Tailles des échantillons](format.md#tailles-des-échantillons-et-budget-de-mémoire)). Un lot de lignes
  CSV et un lot de valeurs lues au fil de l’eau sont aussi bornés en taille.
- Un échantillon `bottom_k` est complété par `values.samples.by_length` : un petit bottom-k des
  valeurs de chaque longueur, pour qu’une longueur rare reste visible, avec les longueurs et les
  valeurs au-delà des limites additionnées dans `other` (voir
  [Échantillons par longueur](format.md#échantillons-par-longueur)). Nouvelles limites :
  `max_samples_per_length` (100) et `max_length_strata` (64) ; `count_accuracy` peut maintenant
  valoir `partial`, pour une longueur suivie après sa première occurrence. L’avertissement
  `sample_budget` et les tailles en vigueur les couvrent aussi.
- Chaque jeu de données a un échantillon de lignes, `records.sample` : les premières et les
  dernières lignes et un choix reproductible de lignes de l’intérieur, avec les cellules du même
  enregistrement pour chaque champ projeté (voir [Échantillon de lignes](format.md#échantillon-de-lignes)).
  Nouveaux réglages `records.sample.rows` (1 000), `edge` (50), `cell_chars` (200) et
  `max_bytes` (16 Mio). Un rapport garde le bloc avec une partie de ses lignes.
- `derived.patterns` (facultatif) : les formes structurelles déduites des échantillons de chaque
  champ de texte, avec leur signature, leur rendu, leur couverture des valeurs distinctes, leurs
  recoupements et ce qui a été exclu (voir [Formes déduites](format.md#formes-déduites)).
  Nouveaux réglages `scan.pattern_inference.enabled`, `max_patterns`, `max_value_length` et
  `min_distinct`. `run.timings` gagne `derived`. Un champ sur lequel la déduction lève une
  erreur reçoit une entrée `failed` et une erreur `pattern_inference_failed`.
- `observations` (facultatif) : ce que le scan a trouvé sur les données, séparé de ses limites,
  avec un statut (`informational`, `candidate_anomaly`, `confirmed_issue`), des résumés et les
  indicateurs `has_observations`, `has_quality_issues` et `has_limits` (voir
  [Observations et limites](format.md#observations-et-limites)). Nouveaux réglages
  `scan.observations.enabled` et `max_items`. `run.timings.derived` les comprend. Un échec lève
  une erreur `observations_failed` et laisse le membre de côté.
- Une étape de normalisation qui n’a rien changé a `equals`, l’étape dont elle prend le nombre,
  et garde ce nombre même quand la table des valeurs distinctes a été libérée ; `variant_groups`
  est complet et vide quand aucune étape n’a changé de chaîne (voir
  [Étapes de normalisation](format.md#étapes-de-normalisation)).
- `records.preview` est retiré : les premiers enregistrements sont le début de
  l’[échantillon de lignes](format.md#échantillon-de-lignes), avec les mêmes cellules. Le réglage
  `scan.records.preview` est refusé, avec l’emplacement de ses remplaçants
  (`scan.records.sample.edge`, et `report.row_sample` pour les lignes que montre un rapport).
- `run.counters` (facultatif) : le travail des échantillonneurs, écrit par
  `tabalyst scan --counters`.
- Le document de scan est écrit sans indentation par défaut ; le nouveau réglage
  `output.json_indent` la rétablit (voir
  [Écriture du document](format.md#écriture-du-document)). Le contenu ne change pas.
- Le schéma JSON du document et un validateur de ses invariants font partie du paquet (voir
  [Format du scan](format.md#schéma-json)).
- `values.samples` a `kept` et `of` : le nombre de valeurs qu’il liste et le nombre que le scan
  a échantillonné. Les deux sont égaux dans un scan ; un
  [rapport](../report/json-profile.md#échantillons-réduits) en garde moins.

## Version 0.2.0, révision 3

- `numeric.coverage` (`of`, `share`) : les valeurs analysables (`values.count`) que décrivent
  les statistiques numériques. Une colonne de montants écrits avec un symbole de devise ne
  couvre que ses nombres sans symbole.
- Un champ qu’un détecteur de codes (`postal_code`, `phone`, `uuid`, `ip_address`) lit pour au
  moins la moitié de ses valeurs éligibles, et pour au moins autant de valeurs que n’en contient
  le bloc numérique, a `numeric` réglé à `not_applicable` avec la raison `code_interpretation` :
  la médiane de codes postaux ne veut rien dire.
- Les règles d’observation passent à la version 2 et gagnent `minority_length`.
- Les nombres ambigus comme `1,234` sont lus dans la convention que prouvent les autres nombres
  de leur colonne (au moins `detectors.number.min_evidence`, sans aucun qui prouve l’autre) et
  comptés dans `numeric` ; avec une virgule décimale prouvée, `1.250` compte pour 1250.
  `details.ambiguity.resolution` de `number` la nomme avec la `source` `evidence`, les preuves
  (`evidence`) et les nombres `resolved`. Nouveaux réglages `detectors.<id>.infer_convention` et
  `min_evidence` pour `number`, `currency`, `percentage` et `quantity`. Le Scan ne compte aucun
  nombre d’un montant et ne change pas pour les trois derniers : la seconde lecture lit les
  valeurs avec une unité d’après les preuves de leur propre détecteur.

## Version 0.2.0, révision 4 (Tabalyst 0.7.0)

La révision 4 réunit les changements de la découverte hiérarchique des formes et de la
classification des champs ; elle est livrée avec Tabalyst 0.7.0.

- Chaque champ a une `classification` (`family`, `type`, `basis`, `state`, `traits`, `evidence`,
  `alternatives`, `rule_version`) : voir [Classification](format.md#classification).
  `engine.classification` consigne la version des règles qui l’a écrite, et un Scan classé par
  d’autres règles que les règles actuelles donne un avertissement qui dit de scanner de nouveau.
- Les quatre bornes des types de texte sont le nouveau réglage `scan.classification`
  (`very_short_max_length`, `short_max_length`, `medium_max_length`, `long_max_length`, 5 / 20 /
  50 / 255 par défaut). Elles remplacent les clés de mêmes noms de `report.string_analysis`, qui
  sont maintenant refusées avec leur nouvel emplacement. Elles font partie de la configuration
  du scan, donc en changer une change `config_sha256`.
- La classification lit maintenant les détecteurs : Liste de valeurs, Oui/non, Constante,
  Montant, Pourcentage, Quantité, Date et heure, Heure, Courriel, Téléphone, Code postal, URL,
  Adresse IP et UUID rejoignent Entier, Nombre décimal, Date et Texte. Deux types crédibles que
  rien ne départage donnent un repli avec `state` `undetermined` et les deux dans
  `alternatives`. Les particularités `single_pattern`, `multiple_patterns` et `constant` sont
  émises. `engine.classification` vaut `{"catalogue": 2}`. Toujours la révision 4 : la
  classification n’est pas encore publiée.
- La classification lit le nom du champ avec un ensemble versionné de règles en français et en
  anglais : voir [Noms](format.md#noms). Un nom renforce un type que soutiennent les valeurs
  (une preuve avec le rôle `supports`), départage des types soutenus (le résultat est alors un
  `candidate`, et les autres types sont `outranked_by_name` ou `weakened_by_name` dans
  `alternatives`) ou en affaiblit un (une preuve avec le rôle `contradicts`). Un type que seul
  le nom suggère est une possibilité `name_only`, jamais le résultat. `engine.classification`
  devient `{"catalogue": 3, "names": 1}` et `rule_version` combine les deux
  (`catalogue * 1000 + names`, 3001 ici). Toujours la révision 4.
- La classification lit les noms d’identifiants : `identifier/id` et `identifier/unique_id`
  (voir [Identifiants](format.md#identifiants)). Une règle de nom du groupe des identifiants et
  des valeurs compatibles (une colonne de texte ou d’entiers avec au moins deux valeurs
  présentes, aucune hors de sa famille) donnent un ID ; il remplace un Texte ou un simple
  Entier, et le type remplacé est une possibilité avec la raison `replaced_by_role`. Un
  identifiant unique n’a en plus aucune position manquante, n’est pas sous un tableau JSON et a
  un nombre exact de valeurs d’analyse distinctes égal au nombre de valeurs présentes ; ses
  preuves portent les mesures `values.cardinality` et `missing.count` avec leur portée,
  `partial` quand le scan a exclu des enregistrements. L’état des deux est `candidate`. Un UUID
  garde son type avec la possibilité `uuid_name`. Nouvelles particularités `observed_unique` et
  `first_column` ; `high_cardinality` reste inutilisée. `engine.classification` devient
  `{"catalogue": 4, "names": 2}` (`rule_version` 4002). Toujours la révision 4.
- `values.samples.cases` garde les cas des règles qu’un champ enfreint d’après l’observation :
  les cellules qui finissent ou commencent par des espaces ou qui en répètent (`kind` `leading`,
  `trailing`, `repeated`) et, pour un champ avec une longueur minoritaire, les cellules de
  chaque longueur d’analyse autre que la dominante. Chaque classe a son nombre exact de cellules
  et un bottom-k de textes d’origine avec leurs nombres exacts, donc un cas rare ne dépend plus
  de l’échantillon des valeurs distinctes (voir
  [Cas des règles observées](format.md#cas-des-règles-observées)). Nouveaux réglages
  `scan.limits.max_cases_per_class` (5, 0 désactive les cas) et `max_case_lengths` (32, 0
  désactive ceux qui portent sur les longueurs) ; un huitième de `max_sample_memory` leur est
  réservé.
- La valeur par défaut de `scan.exposure.sensitive_values` devient `show` (c’était `mask`) : les
  colonnes sensibles ne sont pas traitées à part dans cette bêta, donc leurs valeurs sont
  listées et des formes en sont déduites comme pour toute autre colonne. `mask` et `hide`
  gardent leur sens. La structure du document ne change pas ; le membre `sensitive` d’un champ
  dit toujours si un détecteur sensible a reconnu des valeurs, et `exposure` vaut maintenant
  `show`, sauf si le réglage demande autre chose.
- Chaque entrée de `derived.patterns` a une `eligibility` (`state`, `score`, `reasons`) : si le
  champ mérite une recherche de formes, décidé avant de construire la moindre forme (voir
  [Formes déduites](format.md#formes-déduites)). Seul un champ `eligible` a des formes
  déduites. La `reason` d’une entrée `not_applicable` est la première raison qui a écarté le
  champ ; `technical_type` disparaît.
- Une colonne d’entiers d’au moins 4 chiffres, comme un numéro de registre, est maintenant lue
  comme du texte et peut avoir des formes. Les entiers plus courts, les nombres décimaux, le
  texte libre et une poignée de mots sont `low_relevance` ; les booléens et les objets ou
  tableaux seuls sont `excluded`.
- `string_characteristics` devient un [profil des caractères](format.md#profil-des-caractères) et
  garde ses neuf compteurs. Il ajoute des compteurs par classe de caractère (minuscules et
  majuscules ASCII, autres lettres latines, autres lettres, chiffres ASCII et autres), par début
  (`starts_uppercase`, `starts_lowercase`), par espaces (`with_tabs`,
  `with_non_breaking_spaces`), par composition (`ascii_only`, `letters_only`, `digits_only`,
  `alphanumeric_only`, `letters_and_digits`) et pour les caractères à problème
  (`with_invisible_characters`, `with_replacement_character`), le total `characters`, le nombre
  exact `distinct_characters` et l’inventaire `special_characters`, ces deux derniers étant des
  enveloppes de mesure. Nouveaux réglages `scan.limits.max_special_characters` (256, 0 désactive
  l’inventaire) et `max_distinct_characters` (1 024).
- `derived.characters` ajoute une [carte des caractères](format.md#carte-des-caractères) de chaque
  champ : les caractères les plus fréquents, les écritures et les catégories des caractères, la
  casse de la fin des valeurs, les mots à initiale majuscule et les emoji, comptés d’après les
  échantillons. Nouveau réglage `scan.limits.max_top_characters` (20, 0 désactive la carte).
- Les formes déduites deviennent une hiérarchie de **familles** (grammaire 2).
  `derived.patterns` a un `algorithm.version` à côté de sa `grammar`, et une entrée `complete` a
  `population`, `families`, `other` et `limits` à la place de `candidates`, `other`, `overlaps`
  et `limits`. Une famille réunit les valeurs d’une même structure, ou de structures fusionnées
  au bord d’un bloc (`AK-1234` avec `AK-1234X`, listées dans `composition`), et liste ses
  `patterns` : une forme par combinaison de longueurs, chacune de longueur fixe avec ses
  constantes repliées dans la signature (`'INV-'999`, `'INV-'9999`). Une forme qui contient
  plusieurs structures fusionnées a une entrée de `nodes` pour chacune. Chaque nombre est donné
  en valeurs distinctes (`d`) et en occurrences (`o`). `candidates`, `generalization`,
  `merged_structures`, `confidence`, `lengths` et `overlaps` disparaissent : il n’y a aucune
  compatibilité avec la liste plate de la révision 3.
- La notation des signatures change (grammaire 2) : `A` une majuscule, `a` une minuscule, `@`
  une lettre de l’une ou l’autre casse, `X` une majuscule ou un chiffre, `x` une minuscule ou un
  chiffre, `#` une lettre ASCII ou un chiffre, `9` un chiffre. Les sortes d’éléments
  `upper_digit` et `lower_digit` sont nouvelles, et `alphanumeric` ne lit plus les lettres non
  ASCII.
- Une structure qui n’a qu’une valeur est une famille à elle seule, et la généralisation des
  plus petites structures en structures plus larges disparaît. Une combinaison de longueurs que
  `max_patterns_per_family` tient hors d’une famille est comptée dans un tableau `lengths` de
  cette famille.
- `scan.pattern_inference` a de nouveaux réglages : `max_values` (10 000, au plus 20 000),
  `max_families` (16), `max_patterns_per_family` (32), `max_depth` (3, au plus 4) ;
  `max_patterns` compte maintenant les formes et les nœuds d’un champ (128, au plus 1 024).
- Les nœuds d’une forme ne sont plus seulement les structures d’une composition. Un nœud a une
  `facet` (`composition`, ou `head:N`, `tail:N` et `token:N` pour les premiers ou les derniers
  caractères d’un élément et pour un élément entier), un `gain` (`bits_d`, `bits_o`, `sigma`)
  pour un nœud de contenu, et ses propres `nodes` (un préfixe plus long, ou une facette qui en
  dépend). Une facette de contenu qu’aucun nœud ne lit est un tableau de la famille (`tables`,
  avec les mêmes noms de `facet` et le `gain` de la facette) ; les cellules et `others` d’un
  tableau totalisent la famille. Une forme replie au plus trois caractères d’un élément comme
  constante, sauf si toutes les valeurs répètent l’élément. La limite `max_depth` nomme le
  réglage du même nom quand l’arbre a été coupé.
- Un nœud a une `value` : le texte qu’il fixe à sa facette (le début, la fin ou l’élément
  entier, ou la structure d’un nœud de `composition`), et `also` quand un nœud dont l’unique
  enfant couvre 95 % a été fusionné avec lui (ce que fixait ce nœud). La
  [seconde lecture](deep-format.md) lit un nœud d’après elle quand elle compte toutes les
  occurrences.
- Les détecteurs `email`, `phone` et `postal_code` (version 2) ajoutent `keys` à leurs
  `details` : les clés qu’ils déclarent, comptées exactement sur tout le fichier pendant la
  première lecture et gardées par des planchers (l’extension et le domaine d’une adresse lue
  depuis la droite, la région et l’indicatif ou la zone d’un numéro, le premier caractère et la
  zone d’un code postal). Un niveau liste ses `keys` (`key`, `occurrences`, et les `keys` et
  `others` en dessous) et ses `others` (`keys`, `occurrences`) ; `status` vaut `complete`,
  `limited` (`max_tracked` ou `not_tested`), `not_applicable` (aucune valeur reconnue) ou
  `disabled` (`exposure`). Les clés sont publiées aussi pour un champ masqué, sans exemple ni
  ligne de l’échantillon. Nouveau réglage `scan.exposure.detector_keys` (`aggregate`, ou `mask`
  pour rétablir le masquage).

### Après Tabalyst 0.7.0 (révision 4)

- `details.ambiguity.same_day` du détecteur `date` compte les dates dont les deux lectures
  donnent le même jour (`06-06-2020`). Elles sont reconnues sans format et ne sont plus
  ambiguës.

### Après Tabalyst 0.8.4 (révision 4)

- `config.csv.encoding` vaut `auto` par défaut : l’encodage d’un fichier CSV est détecté d’après
  ses 4 premiers Mio : `utf-8-sig` pour UTF-8 avec ou sans indicateur d’ordre des octets,
  `utf-16` après un indicateur d’ordre des octets UTF-16, sinon `cp1252`, sauf si le fichier
  mélange de l’UTF-8 avec d’autres octets. `source.encoding` nomme l’encodage utilisé, jamais
  `auto`, et la seconde lecture lit la source avec lui. Un document écrit avec l’ancienne valeur
  par défaut `utf-8-sig` a un autre `config_sha256`.

### Après Tabalyst 0.8.5 (révision 4)

- La classification émet la particularité `fixed_length` quand toutes les valeurs présentes ont
  la même longueur d’analyse (après les étapes NFC, trim et espaces), avec au moins deux valeurs
  présentes et plus d’une valeur distincte. Un nombre JSON n’a pas de longueur de chaîne et ne
  l’a jamais. Comme `first_column` et `observed_unique`, c’est un fait sur la colonne qui ne
  prouve jamais un rôle. `engine.classification` devient `{"catalogue": 5, "names": 2}`
  (`rule_version` 5002) ; un Scan écrit auparavant est réutilisé avec un avertissement qui vous
  dit de scanner de nouveau.
