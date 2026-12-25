---
title: "Tabalyst Generate"
description: "Comment créer des jeux de données CSV synthétiques à partir des exemples CRM, commerce en ligne, assurance et ordinateurs fournis, ou d’un paquet Generate."
---

Tabalyst Generate crée des jeux de données CSV synthétiques pour les tests, les démonstrations
et l’enseignement. Installez Tabalyst 0.7.0 ou une version ultérieure pour utiliser les paquets
décrits ici. Écrire un seul CSV Computer avec `-o`, une seule langue avec `--locales en` ou
`fr`, plusieurs profils d’anomalies, `--workers`, la ligne de progression et le relevé des
durées demandent Tabalyst 0.7.3 ou une version ultérieure.

```console
tabalyst generate --example crm -o crm-contacts.csv
tabalyst generate --example insurance --rows 3000 -d insurance-output/
tabalyst generate --example computer --rows 10000 -d computer-output/
```

Pour des commandes à copier selon la tâche, avec leurs options expliquées, voir
[Recettes de Generate](recipes.md).

Chaque exemple fourni a sa propre page, avec ses colonnes, ses règles et ses défauts :

| Exemple | Ce qu’il crée | Page |
| --- | --- | --- |
| `crm` | Un CSV de 20 000 contacts commerciaux avec entreprises, étapes du cycle de vie et opportunités. | [Générer des contacts CRM](crm.md) |
| `ecommerce` | Un CSV de 20 000 commandes en ligne aux États-Unis et au Canada, avec dates d’expédition, catégories et montants. | [Générer des commandes en ligne](ecommerce.md) |
| `insurance` | Trois CSV de succursales et un CSV combiné de clients d’assurance, avec contrats et sinistres, en anglais par défaut (`--locales fr` pour le français). | [Générer des clients d’assurance](insurance.md) |
| `computer` | Des offres d’ordinateurs en anglais et en français, avec composants, prix et stock, de 40 à 111 colonnes. | [Générer des offres d’ordinateurs](computer.md) |

Ce sont des enregistrements synthétiques ; le rapport public actuel sur l’assurance utilise un
jeu de données séparé et ne change pas. Tout exemple peut aussi servir de modèle à votre propre
paquet (voir plus bas).

## Utiliser un paquet

Un exemple est un paquet Generate : un dossier avec un `dataset.yaml` et un `catalog.yaml`, plus
les schémas et les tables CSV qu’ils référencent. Passez le dossier d’un paquet, ou son
`dataset.yaml`, à la place de `--example` :

```console
tabalyst generate my-package/ -d out/ --rows 500
tabalyst generate my-package/ --validate-only
```

`--validate-only` vérifie le paquet sans rien écrire. Le format des paquets est expérimental
pendant la bêta. Les anciens fichiers YAML `definition_version: 1`, qu’acceptait Tabalyst 0.6.2,
ne sont plus lus : la commande s’arrête avec l’erreur `PACKAGE_FORMAT` et il n’y a pas de
conversion automatique. Installez Tabalyst 0.6.2 pour continuer à utiliser un tel fichier.

## Choisir la période des données

Tabalyst 0.8.4 ou une version ultérieure peut placer les données dans une période de votre choix
au lieu de celle pour laquelle l’exemple a été écrit. `--year` est la forme courte, et
`--start-date` avec `--end-date` donne les jours exacts :

```console
tabalyst generate --example ecommerce --year 2024 -o 2024.csv
tabalyst generate --example crm --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

La période est un intervalle fermé : les deux jours sont compris, et un seul jour est une
période valide. Elle dit quand l’activité a eu lieu. Elle fonctionne avec `ecommerce`, `crm` et
`insurance`, et avec les paquets que vous écrivez (voir plus bas). `computer` la refuse.

La période contraint la **date principale** de chaque ligne, l’événement qui la rattache à la
période. Toutes les autres dates en découlent et peuvent sortir de la période, comme une
livraison en janvier pour une commande passée le 30 décembre quand les données sont observées
plus tard, avec `--as-of-date`.

| Exemple | Date principale, toujours dans la période | Dates libres d’en sortir |
| --- | --- | --- |
| `ecommerce` | `order_date` | `ship_date`, `delivery_date` |
| `crm` | `created_at` | `last_activity_at`, `opportunity_close_date` |
| `insurance` | début du contrat (`start_date`, `date_debut` en français) | dates de naissance, de fin, de sinistre et de paiement |

Les règles sont les mêmes partout :

- `--year` ne peut pas être combiné avec `--start-date` ou `--end-date`.
- `--start-date` et `--end-date` vont ensemble : l’une sans l’autre est une erreur, et la fin ne
  peut pas précéder le début.
- Le nombre de lignes est gardé. Une période ne donne jamais en silence un fichier plus court.
- La même graine et la même période donnent le même fichier.
- Sans option de période, les données sont ce qu’elles étaient avant. La seule exception est une
  correction des profils Insurance `missing_mechanisms`, `ml_leakage_test` et `ml_multitask`,
  qui ne touchent plus les lignes du Québec d’avant 2024.
- Les profils d’anomalies continuent d’enfreindre leur règle quelle que soit la période : les
  dates qu’ils écrivent sont mesurées à partir de la ligne ou de la période, pas fixées dans le
  passé.

Un problème de période arrête la commande avec le code `GENERATION_PERIOD` (ou `PACKAGE_PERIOD`
quand un paquet déclare une mauvaise période) :

```text
Error: GENERATION_PERIOD: year cannot be combined with start_date or end_date.
Error: GENERATION_PERIOD: a period needs both start_date and end_date; end_date is missing.
```

### La date de référence suit la période

`--as-of-date` est le jour où les données sont observées. Elle décide des statuts (une commande
encore en transit, la dernière activité d’un contact) et ne répond pas à la même question que la
période : des contrats signés en 2025 peuvent être observés en 2027. Avec une période et sans
`--as-of-date`, la date de référence est le dernier jour de la période, donc un fichier de 2024
est observé le 31 décembre 2024. Un `--as-of-date` explicite l’emporte toujours, même avant le
début de la période :

```console
tabalyst generate --example ecommerce --year 2024 --as-of-date 2024-06-30 -o orders.csv
```

### Ce que change une période courte

La forme des données résiste à une période courte : la saisonnalité mensuelle des montants
d’`ecommerce`, leur croissance annuelle, et les jours de semaine où `crm` enregistre de
l’activité. Les détails liés au jour d’observation gardent leur distance avec lui : les
commandes en transit sont celles des cinq derniers jours, date de référence comprise. Une
période plus courte ne contient aucune commande livrée, puisqu’une livraison prend cinq jours :
sur un seul jour, chaque commande est en transit ou annulée.

### Insurance : une cohorte, pas un portefeuille

Pour `insurance`, la période sélectionne les contrats **signés** pendant celle-ci. Rien n’est
généré qui ait commencé avant la date de début, donc :

- l’ancienneté d’un client est au plus la durée de la période : une période d’un an ne contient
  aucun contrat de plus d’un an ;
- les renouvellements restent chaînés mais commencent dans la période, donc un contrat ne peut
  pas avoir plus de renouvellements que la période n’en permet ;
- le début du contrat n’est jamais après la date de référence : avec `--as-of-date` à
  l’intérieur de la période, la cohorte s’arrête ce jour-là.

Les régimes datés de l’assureur (la migration de la succursale de l’Ontario, le schéma v2.0, le
lancement d’un produit de voyage, le tarif moderne, le schéma v2.1) sont répartis sur la période
dans les mêmes proportions que sur les dix années d’origine, donc les fichiers qui en dépendent,
comme le profil `schema_drift`, retrouvent tous les régimes sur une période d’un an. Ils durent
proportionnellement moins longtemps. Une période de quelques jours peut laisser un régime vide,
et un scénario qui en a besoin échoue alors en donnant son nombre au lieu de réussir en silence.
Une période qui finit avant 1958, ou une date de référence avant la date de début, est refusée.

L’autre lecture possible, tous les contrats actifs pendant la période quel que soit leur début,
est une fonction différente et n’est pas disponible.

### Computer n’accepte pas de période

`computer` refuse volontairement `--year`, `--start-date` et `--end-date` :

```text
Error: GENERATION_PERIOD: the computer package does not support a generation period: its release_date comes from the catalog model_year, so a period could only filter which models exist rather than move their dates. Use --as-of-date to set the date the data is observed.
```

La date de sortie d’une offre vient de l’année du modèle dans une vraie entrée du catalogue,
donc une période ne pourrait pas déplacer une date, seulement retirer les modèles qui sont en
dehors. C’est un filtre sur le catalogue, une autre fonction, et elle n’est pas réalisée. La
limite vient du catalogue, ce n’est pas un oubli. `--as-of-date` fonctionne toujours pour
Computer.

### Périodes dans votre propre paquet

Un paquet peut déclarer une période dans ses `defaults`, à côté de `seed` et de `as_of_date`. La
ligne de commande l’emporte sur le paquet :

```yaml
defaults:
  rows: 20000
  start_date: '2024-01-01'
  end_date: '2024-12-31'
```

Pour qu’une période déplace les dates d’un paquet, celui-ci nomme une date principale et le rôle
de chaque autre date. La période s’applique à une colonne qui porte `period_role: anchor` ; une
date qui doit garder sa distance avec l’observation porte `period_role: follow` ; toute autre
date est laissée telle quelle. Le paquet déclare aussi l’intervalle que couvre la date
principale quand aucune période n’est demandée :

```yaml
period:
  dataset: ecommerce-orders
  anchor: order_date
  native:
    start: '2022-01-01'
    end: '2026-09-30'
```

`native` doit correspondre aux `min` et `max` de la colonne principale dans son schéma. Demander
une période à un paquet sans date principale échoue avec `GENERATION_PERIOD` au lieu d’écrire
l’intervalle d’origine. `--validate-only` valide quand même un tel paquet. Une période déclarée
dans un fichier `--request` n’est pas prise en charge : ce fichier n’est lu que par Computer,
qui refuse la période.

Une opération d’anomalie qui écrit une date peut la nommer par rapport à la ligne ou à la
période, pour que le défaut reste un défaut quelle que soit la période. Une date écrite
`@order_date-365d` est 365 jours avant l’`order_date` de la même ligne ; `@as_of+166d` est 166
jours après la date de référence ; `@period.start` et `@period.end` sont les bornes de la
période (l’intervalle d’origine quand aucune période n’est demandée, dès que le paquet en
déclare un). Les mêmes formes fonctionnent dans une condition `when`, après un signe de
comparaison : `'>=@as_of-90d'`. La valeur d’une opération `replace` ne peut donc plus commencer
par un `@` littéral.

## Créer une variante avec anomalies

Un profil d’anomalies écrit un CSV altéré comme fichier principal, avec le CSV propre intact, un
journal des cellules modifiées et un résumé JSON dans un dossier qui porte son nom. Le profil de
l’assurance ne modifie que le jeu de données combiné :

```console
tabalyst generate --example insurance --rows 3000 --anomaly-profile dirty_realistic -d insurance-dirty/
```

Insurance propose `dirty_realistic` et `dirty_stress`, qui donne à chacune de 45 sortes de
défauts un nombre fixe de lignes ([page de l’assurance](insurance.md)). CRM et commerce en ligne
proposent `dirty_realistic` ([page du CRM](crm.md), [page du commerce en ligne](ecommerce.md)),
et Computer propose quatre profils de plus ([page des ordinateurs](computer.md)). Chaque exemple
propose aussi `rule_breaks`, qui ne touche pas aux formats et enfreint volontairement les règles
entre colonnes, chaque modification étant nommée par une `class` dans le journal des
modifications. Un profil d’assurance dont les opérations déclarent des scénarios écrit aussi la
vérité de référence de l’exécution : voir
[Fichiers de vérité de référence de l’assurance](insurance-ground-truth.md).

Pour obtenir plusieurs niveaux d’erreurs à la fois, nommez plusieurs profils avec `-d`. Les
lignes sont générées une seule fois et chaque profil fait sa propre variante, donc le fichier
propre et toutes les variantes décrivent les mêmes lignes :

```console
tabalyst generate --example computer --rows 30000 -d out/ --locales en --anomaly-profile dirty_realistic,dirty_stress
```

Cette commande écrit `computers-en.dirty_realistic.csv` et `computers-en.dirty_stress.csv`,
chacun avec un dossier du même nom qui contient le `computers-en.csv` propre, son journal
`.changes.csv` et son `.summary.json`. Avec `-o`, un seul profil est permis. Voir
[Fichiers et dossiers de sortie de Generate](outputs.md).

Un nom de profil inconnu arrête la commande avec la liste des noms disponibles.

## Écrire un profil d’anomalies

Un paquet déclare ses profils sous `anomaly_profiles`. Chaque opération nomme un `kind`, en
général une `column`, et combien de lignes elle touche : exactement l’un de `rate` (une part des
lignes, de 0 à 1) ou `count` (un nombre absolu de lignes). Donner les deux, ou aucun, est une
erreur.

```yaml
anomaly_profiles:
  stress:
    targets: [customers]
    operations:
      - kind: format
        column: id
        value: double_hyphen
        count: 3
        class: id_hyphen
      - kind: replace
        column: country
        value: quebec
        count: 1
      - kind: duplicate_row
        count: 2
        class: copies
```

Utilisez `count` quand un défaut doit rester aussi rare dans un grand fichier que dans un
petit : `count: 1` change une ligne sur 3 000 comme sur 100 000, alors que `rate` croît avec le
fichier. Une opération avec `count` choisit ses lignes parmi celles qu’elle peut changer (la
condition `when` est vraie et la cellule accepte le changement), et deux opérations `count` ne
choisissent jamais la même ligne, donc chaque ligne défectueuse appartient à une seule classe.
Un `count` supérieur au nombre de lignes, ou aux lignes qui restent pour l’opération, arrête la
commande ; un fichier de résultat n’est jamais écrit à moitié. Une `class` facultative (un
identifiant en minuscules) nomme le défaut ; elle est copiée dans une colonne `class` du fichier
`*.changes.csv` et dans le résumé. Un profil sans `class` écrit les mêmes fichiers qu’avant.

| `kind` | Effet |
| --- | --- |
| `set_missing` | Vide une cellule. |
| `replace` | Met dans la cellule la valeur littérale `value`. |
| `duplicate` | Copie une valeur d’une ligne précédente de la même colonne. |
| `swap` | Échange la cellule avec la colonne nommée par `value`, quand les deux sont remplies et différentes. |
| `format` | Réécrit la cellule comme le dit `value` (ci-dessous). |
| `duplicate_row` | Remplace la ligne par une copie exacte d’une ligne de sortie précédente. L’opération n’a ni `column` ni `value`, et s’exécute après les autres opérations de la ligne : une ligne remplacée perd leurs modifications, que le résumé compte alors comme sautées. |

Les valeurs de `format` sont `upper`, `lower`, `strip`, `date_slash`, `phone_spaces`,
`insert_space` (une espace à l’intérieur d’un mot), `double_space` (la première espace doublée),
`drop_char` (un caractère retiré), `double_hyphen` (le premier trait d’union doublé), `suffix_x`
(ajoute `_X`), `strip_accents`, `negate` (un signe moins devant un nombre non nul),
`leading_apostrophe`, `drop_digit`, `insert_double_space`, `trailing_space`, `double_char` (une
lettre écrite deux fois), `swap_first_two`, `transpose` (deux lettres voisines échangées),
`replace_char` (une lettre remplacée par une autre de la même casse), `phone_double_space`
(`+1-514-...` devient `+1  514-...`), `date_dmy` (`2024-03-31` vers `31-03-2024`), `date_iso`
(l’inverse) et, pour un nombre décimal simple, `currency_suffix` (`1234.18 $`),
`currency_prefix` (`$1234.18`), `currency_fr` (`1 234,18 $`) et `currency_code` (`1234.18 CAD`).
Un `when: {column: text}` facultatif limite une opération aux lignes dont la cellule est égale
au texte. Avec `rate`, une demande qui ne peut pas s’appliquer, comme `double_hyphen` sur une
cellule sans trait d’union, n’est pas comptée comme un défaut. Le résumé donne les lignes
demandées, appliquées et sautées de chaque opération.

Choisissez `-o` pour nommer vous-même le CSV principal : avec un profil d’anomalies, le CSV
contient les erreurs et le dossier du même nom les autres fichiers. `-o` accepte un seul profil
et un paquet à un seul jeu de données (Computer, CRM, commerce en ligne) ; l’assurance demande
`-d`. Utilisez `-d` pour plusieurs CSV. Les fichiers de sortie qui existent déjà demandent
`--force`. Rien n’est écrit par défaut à côté du paquet ni dans le dossier courant.

## Fichiers et dossiers de sortie

Depuis Tabalyst 0.8.4, les fichiers CSV principaux sont au premier niveau de la destination et
tous les autres fichiers (original propre, journal des modifications, résumé, vérité de
référence, fichiers des succursales, métadonnées) vont dans un dossier qui porte le nom de leur
fichier principal. Une exécution simple écrit un CSV et rien d’autre ; `--metadata` ajoute les
métadonnées de génération et `--no-metadata` les laisse de côté. Voir
[Fichiers et dossiers de sortie de Generate](outputs.md).

Utilisez `--seed` et `--as-of-date YYYY-MM-DD` pour remplacer les valeurs par défaut du paquet.
La génération est reproductible avec le même paquet, les mêmes options et le même environnement.
La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
