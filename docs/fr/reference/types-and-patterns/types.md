---
title: "Types natifs, types déduits et classification"
description: "Définition de chaque type natif, type déduit, interprétation de détecteur et type de classification, et comment Tabalyst Scan et Report les choisissent."
---

**Tabalyst Scan** consigne les types natifs de chaque champ, déduit un type technique des
valeurs présentes, consigne les détecteurs qui reconnaissent ses valeurs (ses **interprétations
de détecteurs**), puis classe le champ dans une famille et un type. **Tabalyst Report** appelle
le type technique le **type déduit** et le montre à côté du type de classification dans son
[tableau des colonnes](../../report/read-report.md#colonnes) : **Type déduit** et **Type**. La
[vue d’ensemble](index.md) compare les cinq sortes de types sur un exemple.

## Types natifs de la source

`native_types`, dans un champ du scan, compte les valeurs telles qu’elles sont lues, avant toute
déduction technique. Les cellules CSV sont d’abord des chaînes ; JSON et Excel peuvent contenir
des valeurs typées. Le type natif ne décide pas seul du type déduit.

| Type natif | Valeur de la source |
| --- | --- |
| `string` | Texte, y compris un texte qui pourra ensuite être lu comme un nombre ou une date. |
| `integer`, `number` | Un nombre de la source, avec `integer` pour les nombres entiers. |
| `boolean` | Une valeur vrai ou faux de la source. |
| `null` | Un null JSON explicite. |
| `object`, `array` | Conteneurs JSON ; ils peuvent former des chemins ou rester entiers à une limite d’aplatissement. |

Voir `native_types` et `missing` dans le [champ du scan](../../scan/format.md#champs) pour
distinguer la représentation dans la source des règles de valeurs manquantes.

## Types déduits

Le type technique est choisi d’après les valeurs **présentes**, une fois retirées les valeurs
manquantes. Les types scalaires d’origine comptent directement. Les chaînes sont classées par
les règles de date, de booléen et de nombre. Tabalyst choisit la première famille qui atteint
`scan.types.minimum_confidence` : `integer`, `number` (qui accepte aussi les entiers), `date`,
`boolean`, puis `text`. Sinon, il choisit `mixed`. Le rapport consigne `type_counts`,
`type_confidence` et `type_error_count` ; ses **Réglages de l’analyse** donnent le seuil
effectif.

| Type déduit | Quand il apparaît | Distinction importante |
| --- | --- | --- |
| `empty` | Aucune valeur présente analysable. | Un champ qui n’a que des valeurs manquantes n’est pas déduit comme du texte. |
| `complex` | Objets ou tableaux JSON gardés entiers à la profondeur d’aplatissement configurée. | À cette profondeur, leur contenu ne forme pas des colonnes scalaires. |
| `boolean` | Les booléens d’origine ou les chaînes techniques vrai/faux atteignent le seuil. | Le détecteur de booléens, séparé, peut reconnaître d’autres paires de mots configurées. |
| `integer` | Les nombres entiers atteignent le seuil. | Un identifiant avec des zéros au début reste du texte. |
| `number` | Les valeurs numériques, entières et décimales ensemble, atteignent le seuil. | Les conventions décimales configurées décident quelles chaînes sont lues. |
| `date` | Les dates du calendrier, y compris les formes jour/mois ambiguës, atteignent le seuil. | Les dates avec heure et les heures peuvent être reconnues par le détecteur de dates sans devenir des dates techniques du calendrier. |
| `text` | Les valeurs de texte restantes atteignent le seuil. | Un champ de texte peut quand même avoir l’interprétation de détecteur `email` et le type de classification Courriel. |
| `mixed` | Aucune famille n’atteint le seuil. | Aucun nombre d’erreurs de type n’est disponible, car aucun type n’a été accepté. |

**Erreur**, dans le rapport, compte les valeurs présentes en dehors du type déduit accepté. Les
valeurs manquantes sont exclues de son dénominateur. `mixed` donne la plus grande famille comme
confiance mais n’a pas de nombre d’erreurs de type.

## Classification

La classification répond à la question « qu’est-ce que cette colonne ? ». Chaque champ a
exactement une **famille** et un **type** d’un catalogue fermé, décidés pendant la première
lecture d’après le type déduit, les interprétations des détecteurs, les longueurs, la
cardinalité et le nom de la colonne. Le rapport la montre dans la colonne **Type**, avec la
famille seulement là où le type seul n’est pas clair, comme `Texte / Texte court` ou
`Autre / Mélangé`. Le JSON garde les codes (`text` et `text_short`), l’état (`state`), les
preuves (`evidence`) et les autres possibilités (`alternatives`) : voir le
[format du scan](../../scan/format.md#classification).

| Famille | Type (intitulé du rapport et code) | Décidé quand |
| --- | --- | --- |
| Identifiant | Identifiant (`id`) | Le nom de la colonne est un nom d’identifiant et chaque valeur présente est `text` ou `integer`. Toujours un candidat. |
| Identifiant | Identifiant unique (`unique_id`) | Un identifiant sans position manquante et dont le nombre exact de valeurs distinctes est égal à ses valeurs présentes ; la [seconde lecture](../../scan/deep.md#nombre-exact-de-valeurs-distinctes) peut le prouver dans le rapport. |
| Catégorie | Liste de valeurs (`enum`) | Le détecteur `enumeration` est retenu sur un champ de texte. |
| Catégorie | Oui/non (`boolean`) | Le détecteur `boolean` est retenu, ou le type déduit est `boolean`. |
| Catégorie | Constante (`constant`) | Un champ de texte avec une seule valeur analytique, présente au moins deux fois. |
| Nombres | Entier (`integer`), Nombre décimal (`number`) | Le type déduit est `integer` ou `number` et aucun type de détecteur ne le concurrence. |
| Nombres | Montant (`currency`), Pourcentage (`percentage`), Quantité (`quantity`) | Leur détecteur est retenu ; un nombre seul ne les donne jamais. |
| Date et heure | Date (`date`) | Le type déduit est `date`. |
| Date et heure | Date et heure (`datetime`), Heure (`time`) | Le détecteur `date` est retenu sur des dates avec heure ou des heures. |
| Contact | Courriel (`email`), Téléphone (`phone`) | Leur détecteur est retenu. |
| Lieu | Code postal (`postal_code`) | Son détecteur est retenu. |
| Web et réseau | URL (`url`), Adresse IP (`ip_address`), UUID (`uuid`) | Leur détecteur est retenu. |
| Texte | Texte très court, Texte court, Texte moyen, Texte long, Texte très long (`text_very_short` à `text_very_long`) | Le type déduit est `text` et rien de plus précis ne s’applique : le [type de longueur](#longueurs-et-textes-longs) vient de la longueur médiane. |
| Texte | Texte (`text`) | La longueur médiane n’est pas disponible. |
| Autre | Mélangé (`mixed`) | Le type déduit est `mixed` et aucun détecteur ne le précise. |
| Autre | Vide (`empty`) | Le champ n’a aucune valeur présente, y compris un champ JSON fait seulement d’objets ou de tableaux. |
| Autre | Inconnu (`unknown`) | Deux types crédibles n’ont pas pu être départagés ; les deux sont dans `alternatives`. |

L’ordre de la décision explique la plupart des résultats :

1. Les **valeurs** décident : un détecteur retenu l’emporte sur Liste de valeurs, Texte et les
   types numériques, donc une colonne de longues adresses de courriel reste Courriel.
2. Le **nom** départage une égalité, renforce ou affaiblit un type, et ne crée jamais un type à
   lui seul, sauf le rôle d’identifiant.
3. Le **rôle d’identifiant** remplace un Texte de toute longueur ou un Entier simple, et rien de
   plus précis.
4. Des **particularités** (`single_pattern`, `multiple_patterns`, `constant`, `observed_unique`,
   `first_column`, `fixed_length`) sont ajoutées sans changer le type.

Il n’y a pas de pourcentage de confiance : l’état `state` (`established`, `candidate` ou
`undetermined`) et les preuves disent à quel point le type est sûr.

## Interprétations des détecteurs

Une **interprétation de détecteur** dit quelle forme connue un détecteur a reconnue dans les
valeurs d’un champ, comme `email` ou `currency`. Les versions précédentes l’appelaient le *type
sémantique* ; le rapport ne la montre plus dans une colonne, car c’est maintenant le type de
classification qui dit ce qu’est la colonne. Elle reste dans le bloc `interpretations` du scan
et dans le tableau **Détecteurs et formats** du rapport.

Un détecteur devient une interprétation **candidate** quand la part des valeurs éligibles qu’il
reconnaît atteint `scan.detection.minimum_share`. Un champ n’a une interprétation **principale**
que si exactement un détecteur est retenu. La classification lit tous les détecteurs retenus,
pas seulement le principal. Les types techniques `number` et `boolean` ne sont pas répétés comme
interprétations.

| Interprétation de détecteur | Signification | Portée ou condition |
| --- | --- | --- |
| `date` | Syntaxe de date, de date avec heure ou d’heure. | Un champ de dates du calendrier a le type déduit `date` ; le détecteur de dates peut aussi être principal pour un autre champ. |
| `enumeration` | Un ensemble borné de valeurs qui reviennent. | Règle pour le champ entier : assez de valeurs présentes et pas plus de valeurs distinctes que le maximum configuré. |
| `email` | Syntaxe d’une adresse de courriel seule. | Ne vérifie pas la boîte ni le propriétaire du domaine. |
| `url` | Syntaxe d’une URL et de son hôte. | Ne visite pas l’URL et ne résout pas son hôte. |
| `phone` | Syntaxe de téléphone prise en charge. | Ne vérifie pas que le numéro est attribué. |
| `postal_code` | Syntaxe de code postal canadien ou américain. | Ne vérifie pas que l’adresse existe. |
| `currency` | Nombre avec un symbole ou un code de devise. | Un nombre seul n’est pas la preuve d’un montant. |
| `percentage` | Nombre suivi de `%`. | La valeur lue reste telle qu’elle est écrite, comme 12 pour `12%`. |
| `quantity` | Nombre suivi d’un suffixe en forme d’unité. | Les unités ne sont pas validées comme unités physiques. |
| `uuid` | Forme textuelle d’un UUID. | Ne vérifie pas qu’un identifiant a été émis. |
| `ip_address` | Forme textuelle IPv4 ou IPv6. | Ne vérifie ni l’attribution ni l’accessibilité. |
| `pattern:<id>` | Correspondance de toute la valeur avec une expression régulière configurée. | N’existe que pour un [détecteur de forme personnalisée](patterns.md#détecteurs-de-formes-personnalisées). |

Deux détecteurs retenus ne donnent pas une interprétation principale arbitraire. Examinez tous
leurs résultats dans [Formes reconnues](patterns.md) et dans le tableau **Détecteurs et
formats** du rapport.

## Longueurs et textes longs

Trois résultats différents utilisent le mot « long ». Ils lisent des mesures différentes, donc
une colonne peut être longue dans un sens et pas dans un autre.

| Résultat | Où | Mesure | Valeurs |
| --- | --- | --- | --- |
| **Type de longueur** | Type de classification d’une colonne de texte, **Type** du rapport | La longueur **médiane** des valeurs présentes | Texte très court jusqu’à 5 caractères, Texte court jusqu’à 20, Texte moyen jusqu’à 50, Texte long jusqu’à 255, Texte très long au-delà |
| **Classe de longueur** | **Analyse des textes** du rapport, colonne **Classe** | La longueur **maximale** | `very_short`, `short`, `medium`, `long`, `very_long`, avec les mêmes bornes |
| **Texte long** | `values.samples.long_texts` du scan, page de colonne du rapport et seconde lecture | Chaque valeur de la source plus longue que `scan.limits.max_stored_value_length` (1 000 caractères), telle qu’elle est écrite | La valeur est comptée et mesurée mais jamais conservée : un aperçu et une empreinte de 128 bits la remplacent |

Les bornes sont les réglages [`scan.classification`](../configuration.md#bornes-des-longueurs-de-texte). Le
type de longueur et la classe de longueur comptent les caractères de la valeur analytique (après
la composition Unicode, le retrait des espaces autour et la réduction des espaces) ; les valeurs
manquantes ne comptent pas. Par exemple, une colonne de codes courts avec quelques notes de 300
caractères peut être un **Texte court** par sa médiane, avoir la classe de longueur `very_long`
par son maximum, et ne contenir aucun texte long parce qu’aucune valeur ne dépasse 1 000
caractères. Voir [Textes longs](../../scan/format.md#textes-longs) pour le JSON.

## Mesures par famille de valeurs

Le scan garde des mesures indépendamment de son type technique final. Par exemple, un champ
`mixed` peut quand même avoir des mesures numériques pour les valeurs lues comme des nombres. Le
rapport ne montre son tableau **Analyse des nombres** que pour les champs de type déduit
`integer` et `number` avec des statistiques utilisables, et son tableau **Analyse des textes**
que pour les champs de type déduit `text`. La page de colonne de `--details` montre aussi une
sélection bornée des mesures du scan. Vérifiez toujours la population et le statut d’une mesure
avant de la comparer au nombre total de lignes d’une colonne.

### Tous les champs

| Mesure | Population et signification | Où la lire |
| --- | --- | --- |
| Présentes et manquantes | Valeurs trouvées dans un champ, face aux valeurs manquantes ou aux membres JSON absents sous un parent. | `presence` et `missing` du scan ; **Colonnes → Manquantes** du rapport. |
| Valeurs distinctes | Valeurs analytiques présentes différentes, après la composition Unicode, le retrait des espaces autour et la réduction des espaces, quand ils sont activés. | `values.cardinality` et étapes de normalisation du scan ; **Colonnes → Distinctes** du rapport. |
| Fréquences et exemples | Nombres d’occurrences des valeurs listées et échantillon borné de valeurs distinctes. | `values.frequencies` et `samples` du scan ; **Exemples** du rapport et son infobulle. |
| Confiance du type et erreurs | Part des valeurs présentes dans la famille acceptée et nombre de valeurs en dehors. | `technical_type` du scan ; **Type déduit** et **Erreur** du rapport. |
| Groupes de variantes | Graphies d’origine qui partagent une même clé de comparaison finale après les étapes de casse et d’accents, quand elles sont activées. | `normalization` du scan ; **Transformations** du rapport. |

Les nombres de valeurs distinctes et les listes de fréquences peuvent être limités ; les
exemples sont une sélection, pas nécessairement une distribution complète. Un champ `mixed` n’a
pas de nombre d’erreurs de type, car aucune famille n’a été acceptée.

### Valeurs numériques

Le bloc `numeric` du scan mesure chaque valeur numérique acceptée du champ, nombres d’origine et
textes lus selon les règles de nombres configurées. Ses `count`, `native_count` et `text_count`
identifient cette population. Le rapport montre cinq mesures de résumé pour les champs de type
déduit numérique :

| Mesure | Définition | Disponibilité |
| --- | --- | --- |
| Minimum, maximum | Plus petite et plus grande valeur numérique acceptée. | Scan et rapport. |
| Étendue | Maximum moins minimum. | Calculée dans le rapport à partir des deux bornes. |
| Moyenne | Somme divisée par le nombre de valeurs numériques. | Scan et rapport. |
| Médiane | Valeur numérique du milieu, moyenne des deux valeurs du milieu au besoin. | Mesure du scan ; `null` dans le rapport quand sa limite de suivi a été atteinte. |
| Somme | Total des valeurs numériques acceptées. | Scan et page de colonne autonome du rapport. |
| Variance et écart type de la population | Dispersion autour de la moyenne, sur la population numérique. | Scan et page de colonne autonome du rapport. |
| Positives, négatives, nulles | Nombres d’occurrences numériques supérieures, inférieures ou égales à zéro. Les valeurs manquantes et non numériques sont exclues. | Scan et page de colonne autonome du rapport. |
| Décimaux entiers | Valeurs décimales dont la valeur numérique est entière. | Scan et page de colonne autonome du rapport. |

La population numérique peut être plus petite que le nombre de valeurs présentes du champ si
certaines valeurs n’ont pas été lues comme des nombres. Dans le tableau du rapport,
**Distinctes** et **Exemples** décrivent les valeurs normalisées, pas le calcul numérique. Quand
les statistiques numériques sont complètes, `positive + negative + zero` est égal à
`numeric.count`. Par exemple, `10`, `-2.5`, `0`, `4.5` et `1.0` donnent 3 valeurs positives, 1
négative et 1 nulle. Une limite de précision peut rendre la mesure numérique indisponible au
lieu de montrer des nombres de signes partiels.

### Valeurs de texte et longueurs

Le scan mesure la longueur de chaque **chaîne analytique** présente après la composition
Unicode, le retrait des espaces autour et la réduction des espaces internes, quand ils sont
activés. Le profil de texte du rapport n’utilise cette mesure que pour un champ de type déduit
`text`.

| Mesure | Définition | Disponibilité |
| --- | --- | --- |
| Longueur minimale, maximale | Chaîne analytique observée la plus courte et la plus longue, en caractères. | `string_lengths` du scan ; **Min.** et **Max.** du rapport, ou **Fixe** si elles sont égales. |
| Longueur moyenne, médiane | Nombre moyen et médian de caractères, pondéré par les occurrences. | Scan et rapport ; le rapport laisse ces cellules vides quand **Fixe** donne déjà l’unique longueur. |
| Longueur fixe | Le minimum est égal au maximum ; la longueur commune est affichée. | Déduite dans le rapport, sans rien affirmer sur le sens du champ. |
| Distribution des longueurs | Nombre exact d’occurrences de chaque longueur observée. | Histogramme du scan ; **Longueurs** du rapport seulement quand le maximum tient dans `string_analysis.length_distribution_max_length`. |
| Longueurs distinctes | Nombre de longueurs différentes observées. | Profil JSON du rapport, même quand la distribution des longueurs est absente du HTML. |
| Classe de longueur | `very_short`, `short`, `medium`, `long` ou `very_long`, choisie d’après la longueur maximale et les bornes de `scan.classification`. Le type de longueur de la classification utilise les mêmes bornes sur la longueur médiane (voir [Longueurs et textes longs](#longueurs-et-textes-longs)). | **Classe** du rapport. |

Les exemples de longueurs viennent de valeurs listées ou échantillonnées, en nombre borné.
**Distinctes**, dans le tableau Analyse des textes, compte des valeurs, pas des longueurs. Le
scan consigne aussi des caractéristiques des chaînes, comme la casse, le contenu non ASCII, les
sauts de ligne et les espaces.

### Dates et heures

Le détecteur de dates sépare les correspondances sans ambiguïté, les lectures ambiguës, les
valeurs en forme de date mais invalides et les autres valeurs présentes. Le tableau **Analyse
des dates** du rapport apparaît quand il trouve des dates, même si le type déduit du champ n’est
pas `date`.

| Mesure | Définition | Disponibilité |
| --- | --- | --- |
| Valides, ambiguës, invalides, autres | Nombres et pourcentages des valeurs présentes éligibles, selon le résultat. | **Analyse des dates** du rapport et couverture du détecteur dans le scan. |
| Formats | Nombres pour chaque format reconnu, y compris les ordres numériques, les dates avec heure et les heures. | Détecteur du scan et **Formats** du rapport. |
| Indices d’ambiguïté | Valeurs sans ambiguïté pour chaque ordre DMY et MDY ; les indices sont montrés mais pas appliqués aux valeurs ambiguës. | Détails du détecteur du scan et profil des dates du rapport. |
| Étendue temporelle | Minimum et maximum par sorte : `date`, date avec heure sans fuseau, date avec heure et fuseau, ou `time`. Les valeurs avec et sans fuseau ne sont pas comparées entre elles. | `temporal` du scan et page de colonne autonome du rapport. |
| Années | Nombre par année quand la sorte temporelle le permet. | `temporal` du scan et page de colonne autonome du rapport. |

Seul `scan.detectors.date.ambiguous_order` peut résoudre explicitement un ordre jour/mois ambigu
pris en charge. Les valeurs ambiguës ne comptent pas dans le minimum et le maximum temporels.

### Valeurs booléennes et autres significations

Les `booleans` du scan comptent séparément, comme `true` et `false`, les valeurs vrai/faux
d’origine et celles qui sont reconnues techniquement ; la page de colonne autonome du rapport
affiche ces nombres. Le détecteur de booléens configurable peut en plus reconnaître des paires
de mots comme `yes/no` et `oui/non` ; ses nombres et ses formats sont des résultats de
détecteur, différents des nombres de booléens techniques.

Pour `email`, `phone`, `postal_code`, `url`, `currency`, `percentage`, `quantity`, `uuid`,
`ip_address`, `enumeration` et les détecteurs de formes personnalisées, les mesures communes
sont la couverture du détecteur, les nombres par format et des exemples en nombre borné.
Certains détecteurs ajoutent des détails comme les domaines, les hôtes, les unités ou les
versions d’UUID. Ces détails sont dans [Formes reconnues](patterns.md) et dans le
[résultat des détecteurs du scan](../../scan/format.md#détecteurs) ; ils n’impliquent aucune
vérification externe.

### Limites et exposition

Le scan entoure les mesures d’un `status` : `complete`, `limited`, `not_applicable`, `disabled`
ou `failed`. Une mesure limitée n’est jamais estimée ; une borne inférieure, quand il y en a
une, n’est qu’un minimum prouvé. Les champs sensibles peuvent avoir des mesures numériques ou
temporelles désactivées quand les valeurs sont masquées ou cachées, alors que les nombres
restent disponibles. Voir les [enveloppes de mesure](../../scan/format.md#enveloppes-de-mesure) et
les [réglages d’exposition](../configuration.md#valeurs-sensibles-et-échantillonnage).
