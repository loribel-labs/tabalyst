---
title: "Types et formes"
description: "Distinguez les cinq sortes de types que Tabalyst Scan et Report donnent à une colonne, du type natif d’une valeur à la classification et aux formes."
---

**Tabalyst Scan** décrit chaque champ par cinq réponses séparées, et **Tabalyst Report** les
montre à des endroits différents. Elles ne se remplacent jamais l’une l’autre : une colonne
d’adresses de courriel a le type natif `string`, le type déduit `text`, l’interprétation de
détecteur `email` et le type de classification **Courriel**, et ses valeurs peuvent suivre une
forme découverte.

| Question | Réponse | Valeurs | Dans le rapport | Dans le JSON |
| --- | --- | --- | --- | --- |
| Comment chaque valeur était-elle stockée dans la source ? | **Type natif** | `string`, `integer`, `number`, `boolean`, `null`, `object`, `array` | Page de colonne | `native_types` du scan |
| À quelle famille appartiennent les valeurs présentes ? | **Type déduit** | `integer`, `number`, `date`, `boolean`, `text`, `mixed`, `empty`, et `complex` dans le rapport | Tableau des colonnes, **Type déduit** | `technical_type` du scan, `inferred_type` du rapport |
| Quelles formes un détecteur a-t-il reconnues ? | **Interprétation de détecteur** | `email`, `url`, `date`, `currency`... et `pattern:<id>` | **Détecteurs et formats** | `interpretations` et `detectors` du scan |
| Qu’est-ce que la colonne ? | **Classification** : une famille et un type | 9 familles et 28 types, comme Identifiant unique, Liste de valeurs, Courriel ou Texte / Texte court | Tableau des colonnes, **Type** | `classification` |
| Quelle structure suivent les valeurs de texte ? | **Formes découvertes** | Formats, formes et familles, comme `'INV-'9999` | **Formes** | `patterns` du scan |

Chaque réponse est calculée à partir de la précédente. Le lecteur donne le type natif. Le type
déduit lit les types natifs et les règles `number`, `date` et `boolean`. Les détecteurs
cherchent des formes connues dans les valeurs. La classification lit le type déduit, les
détecteurs, les longueurs, la cardinalité et le nom de la colonne, et décide d’un seul type. La
découverte des formes s’applique aux valeurs de texte échantillonnées et ajoute à la
classification la particularité `single_pattern` ou `multiple_patterns`.

## Une même colonne, cinq réponses

Un scan de 600 lignes donne, avec les réglages par défaut :

| Colonne et valeurs | Type natif | Type déduit | Interprétation de détecteur | Type (classification) | Forme découverte |
| --- | --- | --- | --- | --- | --- |
| `customer_id` : `C-0001` à `C-0600` | `string` | `text` | aucune | Identifiant unique, un candidat | `'C-0'999` |
| `email` : `user1@example.com`... | `string` | `text` | `email` | Courriel | `'user'999'@example.com'` et d’autres |
| `amount` : `713.67 EUR`... | `string` | `text` | `currency` | Montant | `999.99 'EUR'` et d’autres |
| `created_at` : `2026-10-09T12:56Z`... | `string` | `text` | `date` | Date et heure | `'2026-10-'99'T12:'99'Z'` |
| `comment` : texte libre, longueur médiane d’environ 80 caractères | `string` | `text` | aucune | Texte / Texte long | aucune : le texte libre a peu de pertinence |

Le type déduit `date` ne couvre que les dates du calendrier : les dates avec heure et les heures
y restent `text`, et c’est la classification qui leur donne leur type temporel.

## Pages

- [Types](types.md) : types natifs et types déduits, interprétations des détecteurs, la
  classification et ses 28 types, les longueurs et les textes longs, et les mesures gardées pour
  chaque famille de valeurs.
- [Formes reconnues](patterns.md) : tous les détecteurs intégrés, les détecteurs de formes
  personnalisées, les formes découvertes et comment lire les résultats des détecteurs.
- [Lire un rapport](../../report/read-report.md) explique les tableaux HTML ; le
  [format du scan](../../scan/format.md) et le
  [profil JSON du rapport](../../report/json-profile.md) donnent les champs lisibles par un
  programme.
