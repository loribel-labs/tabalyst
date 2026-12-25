---
title: "Fichiers de vérité de référence de l’assurance"
description: "Contenu des fichiers truth.csv, rules.json, metrics.json et manifest.json d’un profil à scénarios de l’assurance, et comment déclarer les scénarios et les règles qui les produisent."
---

Un **profil à scénarios** de l’exemple de l’assurance injecte des défauts qui appartiennent
chacun à un cas de test nommé, un scénario, et écrit la **vérité de référence** de l’exécution à
côté du CSV altéré : ce qui a été injecté, quelles cellules diffèrent réellement du fichier
propre, quelles lignes enfreignent une règle, avec les nombres exacts et l’empreinte de chaque
fichier. L’évaluation d’une méthode de détection, de nettoyage ou d’échantillonnage lit ces
fichiers au lieu de deviner ce qu’a fait le générateur.

```console
tabalyst generate my-insurance/ --rows 3000 -d out/ --anomaly-profile v2_demo
```

```text
Created: out/insurance-combined.v2_demo.csv
Other files: out/insurance-combined.v2_demo/ (10 files)
Done in 1.0s, 51 cells changed
```

Le fichier combiné altéré est le fichier principal. Depuis Tabalyst 0.8.4, tous les autres
fichiers de l’exécution (les fichiers propres, le journal des modifications, le résumé et les
quatre fichiers ci-dessous) vont dans le dossier `insurance-combined.v2_demo/` à côté (voir
[Fichiers et dossiers de sortie de Generate](outputs.md)).

| Fichier | Contenu |
| --- | --- |
| `<dataset>.<profile>.truth.csv` | Une ligne par cellule ou par ligne de données et par sorte de fait |
| `<dataset>.<profile>.rules.json` | Les règles que teste le profil, avec les conventions pour lire les cellules |
| `<dataset>.<profile>.metrics.json` | Nombres exacts par scénario, règle, catégorie et sorte |
| `<dataset>.<profile>.manifest.json` | Graine, date, versions, scénarios et SHA-256 de tous les autres fichiers |

Les profils `dirty_realistic`, `dirty_stress` et `rule_breaks` ne sont pas des profils à
scénarios : ils écrivent les mêmes fichiers qu’avant et aucun fichier de vérité. Les formats
JSON sont expérimentaux pendant la bêta (`format_version` `0.2.0`, `format_revision` 1, et 2
pour le manifeste) : leur structure peut encore changer.

## Déclarer un profil à scénarios

Un profil est un profil à scénarios quand ses opérations déclarent `scenario_id`. Chaque
opération déclare alors `scenario_id`, `category` et `severity`, utilise `count` (un nombre
exact de lignes, jamais `rate`) et vise le jeu de données combiné `insurance-combined`, dont la
colonne `filiale` dit comment lire chaque date. Copiez le paquet de l’exemple de l’assurance (le
dossier `generate_examples/insurance` du paquet `tabalyst` installé) et ajoutez un profil à son
`dataset.yaml` :

```yaml
anomaly_profiles:
  v2_demo:
    targets: [insurance-combined]
    operations:
    - kind: swap
      column: date_debut
      value: date_fin
      count: 20
      scenario_id: R08
      rule_id: M01
      category: business_rule_violation
      severity: major
      rarity_level: very_rare
      expected_detection: cross_column
      description: Contract ending before it starts
    - kind: replace
      column: statut_contrat
      value: inconnu
      count: 6
      scenario_id: R11
      rule_id: M23
      category: semantic_invalid
      severity: major
      expected_detection: domain
    - kind: format
      column: date_debut
      value: date_mdy_iso
      count: 5
      when: {filiale: quebec}
      scenario_id: F19
      category: contextual_invalid
      severity: major
      expected_detection: contextual
```

| Clé | Signification |
| --- | --- |
| `scenario_id` | Le cas de test, comme `R08` : majuscules, chiffres et `_`, 16 caractères au plus |
| `category` | `format_variant`, `format_invalid`, `semantic_invalid`, `business_rule_violation`, `contextual_invalid` ou `valid_atypical` |
| `severity` | `info`, `minor`, `major` ou `critical` |
| `rule_id` | La règle de `rules.yaml` que le cas enfreint ou teste (facultatif) |
| `rarity_level` | `single` (1 cas), `extremely_rare` (2 à 9), `very_rare` (10 à 74), `rare` (75 à 199), `uncommon` (200 à 999) ou `frequent` (1 000 ou plus) ; le total du scénario doit tomber dans l’intervalle (facultatif) |
| `expected_detection` | Les sortes de contrôles qui devraient réagir, jointes par `\|` : `syntactic`, `domain`, `cross_column`, `uniqueness`, `contextual`, `statistical`, ou `none` (facultatif) |
| `root_cause_id` | Regroupe les effets d’un même incident, comme `ontario_import` (facultatif) |
| `description` | Une ligne de texte libre, copiée dans le manifeste (facultatif) |
| `can_overlap`, `conflicts_with`, `requires` | Si le scénario peut partager des lignes avec d’autres, les scénarios avec lesquels il ne partage jamais une ligne, et les colonnes dont il a besoin (facultatif) |

Les opérations d’un même scénario déclarent la même catégorie, la même gravité, la même règle,
le même niveau, la même cause, la même détection et la même description. Une valeur incorrecte
arrête la commande en donnant le profil et l’indice de l’opération, avant toute génération. Un
scénario `valid_atypical` doit avoir la gravité `info` et la détection `none` : il décrit une
valeur qui n’est pas un défaut.

Un profil peut aussi déclarer `min_rows`, le plus petit nombre de lignes qu’il accepte (au moins
son plus grand `count`) ; la commande s’arrête en dessous. Les `kind` `reuse_value` (répète la
valeur d’une des 1 000 lignes précédentes) et `copy_column` (écrit la valeur d’une autre cellule
de la ligne, dans `value`) et les valeurs de `format` `times_100`, `date_plus_century` et
`postal_other_province` servent au [profil des événements rares](insurance-rare-events.md) ; ils
ne fonctionnent que dans les profils à scénarios.

## Le fichier de vérité

`truth.csv` est en UTF-8, avec un en-tête et une virgule, trié par ligne, colonne et sorte. Une
cellule peut avoir plusieurs lignes, une par sorte :

```text
truth_id,kind,scenario_id,rule_id,category,severity,rarity_level,root_cause_id,group_id,event_id,row_number,column,canonical_value,expected_detection
1,rule_violation,R08,M01,business_rule_violation,major,very_rare,,,1,9,,,cross_column
2,injected,R08,M01,business_rule_violation,major,very_rare,,,1,9,date_debut,2017-11-09,cross_column
3,net_difference,R08,M01,business_rule_violation,major,very_rare,,,1,9,date_debut,2017-11-09,cross_column
4,injected,R08,M01,business_rule_violation,major,very_rare,,,1,9,date_fin,2027-01-03,cross_column
5,net_difference,R08,M01,business_rule_violation,major,very_rare,,,1,9,date_fin,2027-01-03,cross_column
6,rule_violation,R11,M23,semantic_invalid,major,extremely_rare,,,2,27,,,domain
```

| `kind` | La ligne dit |
| --- | --- |
| `injected` | Une opération a changé cette cellule : une ligne par ligne de `changes.csv`, avec le même `event_id` |
| `net_difference` | La cellule finale diffère de la cellule propre. Une cellule qu’une modification ultérieure a rétablie a des événements mais pas cette ligne |
| `rule_violation` | La ligne finale enfreint une règle de `rules.json` ; `column` est vide car le fait porte sur la ligne |
| `relational` | Un cas qui ne se voit qu’en comparant des lignes, comme une clé réutilisée sur deux lignes : une ligne pour chacune, qui partagent un `group_id` comme `R01-12` |
| `valid_atypical` | La cellule est valide mais un détecteur naïf la signalerait : un cas d’un scénario `valid_atypical`, avec la gravité `info` et la détection `none` |

`row_number` compte l’en-tête comme la ligne 1, comme `changes.csv`. La `canonical_value` est ce
que veut dire la cellule propre, écrit d’une seule façon : une date en ISO 8601 (la cellule du
Québec `05-10-2026` est `2026-10-05`), un montant en nombre décimal simple, un texte sans
espaces autour, en NFC. Une date réécrite dans la convention d’une autre succursale garde donc
son jour voulu dans la vérité. Une ligne `rule_violation` prend sa catégorie et sa gravité dans
la règle, et son scénario dans la dernière modification de la ligne qui a touché une colonne de
la règle. Les clés répétées partagent un `group_id` qui nomme la règle et la première ligne,
comme `M21-12`.

## Règles

Les règles sont des données, pas du code. Le paquet de l’assurance les déclare dans
`rules.yaml`, et `rules.json` copie celles que le profil nomme avec `rule_id`. Avant la
publication des fichiers, le générateur vérifie que le fichier propre respecte toutes les règles
du profil ; une ligne propre qui en enfreint une arrête la commande et rien n’est écrit.

| Règle | Ce qui doit être vrai |
| --- | --- |
| `M01` | `date_fin` égale ou postérieure à `date_debut`, quand il y a une fin |
| `M02` | `date_modification` égale ou postérieure à `date_creation` |
| `M03` | `date_naissance` avant `date_debut` |
| `M04` | `date_naissance` du 1900-01-01 à la date de référence |
| `M14` | `prime_annuelle` supérieure à zéro |
| `M21` | `id_contrat` unique |
| `M23` | `type_contrat` et `statut_contrat` parmi les valeurs connues |

Une règle a ses `columns`, un `when` facultatif (où elle s’applique), un `assert` (ce qui doit
être vrai), des `exceptions` (cas permis malgré tout) et, pour les lecteurs humains, ses
`valid_boundaries`. Les opérateurs sont `eq`, `gt`, `gte`, `lt`, `lte`, `between`, `in`,
`not_in`, `regex`, `not_empty`, `empty`, `unique`, `implies`, `and`, `or` et `not`. Un opérande
est un nom de colonne, une constante `{value: "0"}` ou la date de référence
`{param: as_of_date}`, lu comme une `date`, un `decimal` ou un `text`. La date d’une cellule est
lue dans le format de sa succursale (`conventions.date_format` de `rules.json`).

Le test d’une valeur est inconnu quand la cellule est vide ou ne se lit pas dans son type, et un
test inconnu n’est pas une violation. Dans l’exécution ci-dessus, les cinq dates de début du
Québec réécrites en ISO (`F19`) ne peuvent pas être lues comme des dates du Québec : ce sont
donc des défauts de format, qui ne comptent pas comme des violations de fin avant le début.
`M01` a 20 violations, celles de `R08`. Une valeur vide ou mal formée relève d’une règle de
présence ou de format.

## Métriques et manifeste

`metrics.json` recompte tout à partir des fichiers écrits : les lignes par succursale, les
événements, les cellules modifiées, les cellules modifiées distinctes et les différences nettes,
et pour chaque scénario les cas demandés et appliqués, les lignes touchées et la population
éligible (les lignes que chaque opération pouvait changer dans le fichier propre). Il donne
aussi les violations par règle, les cas par catégorie, les lignes de vérité par sorte et, pour
chaque scénario, la probabilité qu’un échantillon manque tous ses cas (voir
[Événements rares de l’assurance](insurance-rare-events.md)) :

```json
{
  "rules": {"M01": 20, "M23": 6},
  "counts": {"events": 31, "changed_cells": 51,
             "distinct_changed_cells": 51,
             "net_differences": 51}
}
```

`manifest.json` contient ce qui fixe chaque octet de l’exécution : `seed`, `as_of_date`, `rows`,
`profile`, `output_profile`, les versions de Tabalyst, du paquet et de la logique de génération
(`generation_version`), les scénarios avec leur description, leurs opérations et les cas
attendus, les colonnes de `truth.csv`, et le nom, la taille et le SHA-256 de tous les autres
fichiers de l’exécution. Chaque fichier a aussi un `path` relatif au manifeste : le fichier
principal altéré est `../insurance-combined.v2_demo.csv`, les fichiers du dossier n’ont que leur
nom. Le membre facultatif `metadata` contient les métadonnées de génération (la demande, le
SHA-256 des fichiers du paquet, la version de Python), absentes avec `--no-metadata`. La
révision 2 du manifeste (Tabalyst 0.8.4) a ajouté `path` et `metadata`. Le même paquet, les
mêmes options et la même version donnent les mêmes octets.

Les schémas JSON des trois fichiers JSON sont dans le dossier `schemas/` du paquet `tabalyst`
installé (`tabalyst.generate.rules.schema.json`, `tabalyst.generate.metrics.schema.json`,
`tabalyst.generate.manifest.schema.json`).

## Étapes suivantes

- [Événements rares de l’assurance](insurance-rare-events.md) décrit le premier profil à
  scénarios fourni, `rare_events`.
- [Générer des clients d’assurance](insurance.md) décrit les colonnes, les succursales et les
  autres profils.
- [Tabalyst Generate](index.md) explique les paquets et les opérations d’anomalie.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
