---
title: "Formes reconnues"
description: "Catalogue de tous les détecteurs intégrés de Tabalyst et des détecteurs de formes personnalisées, et définition des formes, des familles et des nœuds découverts dans les valeurs de texte."
---

**Tabalyst Scan** applique des détecteurs aux valeurs éligibles d’un champ et consigne le nombre
de valeurs reconnues, ambiguës, invalides, non reconnues et non testées. **Tabalyst Report**
montre les détecteurs qui ont trouvé quelque chose dans **Détecteurs et formats**. Une
correspondance veut dire que la valeur respecte la règle du détecteur ; elle ne prouve pas
qu’une adresse, un numéro de téléphone ou un identifiant existe dans un système externe. La
[page Types](types.md) explique comment un détecteur devient une interprétation de détecteur et
un type de classification.

Trois résultats différents portent le nom de « forme » :

| Résultat | Ce que c’est | Qui le définit | Où |
| --- | --- | --- | --- |
| **Forme découverte** | Une structure trouvée dans les valeurs de texte échantillonnées, écrite dans la notation des formes, comme `'INV-'9999` | Tabalyst, d’après les valeurs | **Formes** du rapport, `derived.patterns` du scan ; voir [Formes découvertes](#formes-découvertes) |
| **Détecteur de forme personnalisée** | Un détecteur `pattern:<id>` qui compare chaque valeur à une expression régulière que vous configurez | Vous, dans `scan.patterns` | **Détecteurs et formats** du rapport ; voir [Détecteurs de formes personnalisées](#détecteurs-de-formes-personnalisées) |
| **Particularité de forme** | `single_pattern` ou `multiple_patterns`, une particularité de la classification qui dit combien de formes découvertes couvrent la colonne | Tabalyst, après la découverte | `classification.traits` ; voir [Classification](types.md#classification) |

Un détecteur de forme personnalisée vérifie une règle que vous connaissez ; une forme découverte
décrit à quoi ressemblent les valeurs, sans aucune règle.

## Détecteurs intégrés

Le tableau liste l’identifiant de chaque détecteur intégré. Ses exemples montrent des formes
représentatives, pas la grammaire complète. Les valeurs par défaut se changent avec
[`scan.detectors`](../configuration.md#détecteurs). Un champ peut avoir des résultats de
plusieurs détecteurs à la fois.

| Détecteur | Ce qui est reconnu | Formes représentatives et limites |
| --- | --- | --- |
| `number` | Nombres entiers, décimaux et notation scientifique, selon les conventions de point et de virgule configurées. | `42`, `12.5`, `12,5`, `1e3` ; `1,234` est ambigu sauf si une convention est réglée ou si les autres nombres de sa colonne en prouvent une. |
| `date` | Dates numériques, dates avec heure ISO, heures et dates avec un nom de mois anglais ou français. | `2026-10-06`, `02/03/2026`, `2026-10-06T12:30Z`, `13:45`, `26 September 2026`. Les ordres et les séparateurs sont configurables ; les dates impossibles sont invalides, et les valeurs DMY/MDY ambiguës ne sont pas résolues par défaut. |
| `boolean` | Paires configurées de valeurs de vérité écrites en texte. | Par défaut : `true/false`, `yes/no`, `y/n`, `oui/non`, `vrai/faux` ; les booléens JSON d’origine sont déjà des valeurs techniques. |
| `enumeration` | Un champ avec peu de valeurs distinctes, considéré en entier. | Par défaut : au moins 500 valeurs éligibles et au plus 49 valeurs analytiques distinctes ; sensible à la casse par défaut. |
| `email` | `local@domain` seul, avec une partie locale simple et une syntaxe de domaine valide. | `name@example.com` ; les noms affichés et les adresses contenues dans des URL ne correspondent pas. La partie locale est limitée à 64 caractères. |
| `url` | URL absolues avec les schémas configurés, ou adresses en `www.`. | Par défaut : `http`, `https`, `ftp` et `www.` ; la syntaxe, l’hôte et le port sont vérifiés sans accès au réseau. |
| `phone` | Formes de téléphone nord-américaines (`nanp`) et françaises (`fr`). | Par défaut, les préfixes nationaux et internationaux pris en charge sont compris ; la ponctuation et les premiers chiffres sont vérifiés, mais pas les plages attribuées. |
| `postal_code` | Codes postaux canadiens et codes américains ZIP / ZIP+4. | Par défaut : `ca`, `us` ; `K1A 0B1`, `12345`, `12345-6789` ; une forme valide ne prouve pas que le code est attribué. |
| `currency` | Nombre avec un symbole de devise pris en charge ou un code ISO avant ou après. | `$12.50`, `12,50 EUR` ; les conventions de nombres s’appliquent toujours. |
| `percentage` | Nombre signé avec une espace facultative et `%`. | `12%`, `-2.5 %` ; la partie numérique n’est pas divisée par 100. |
| `quantity` | Nombre suivi d’un suffixe borné en forme d’unité. | `10m`, `10 Go`, `90 km/h` ; les codes de devise et les terminaisons d’ordinaux sont exclus, et le sens des unités n’est pas validé. |
| `uuid` | Forme hexadécimale de 128 bits, avec tirets, entre accolades ou en `urn:uuid:`. | Les variantes de casse sont consignées ; la version et la variante sont résumées. |
| `ip_address` | IPv4 en notation décimale à points et texte IPv6, y compris les formes compressées et avec IPv4 incluse. | Les octets invalides, les zéros au début, la compression et le nombre de groupes peuvent être signalés. |

`email`, `phone` et `ip_address` sont des détecteurs sensibles. Quand ils reconnaissent un
champ, ses exemples, son profil de valeurs et ses cellules dans l’échantillon de données sont
masqués quand `scan.exposure.sensitive_values` vaut `mask` ; ils sont montrés par défaut. Un
détecteur de forme personnalisée peut aussi être sensible. `postal_code` ne l’est pas par
défaut. Voir les [réglages d’exposition](../configuration.md#valeurs-sensibles-et-échantillonnage).

## Formes découvertes

En plus des détecteurs, **Tabalyst Scan** découvre la structure des colonnes de texte d’après
les valeurs distinctes qu’il a échantillonnées. **Tabalyst Report** la montre dans **Formes**.
Le vocabulaire est court :

| Terme | Signification |
| --- | --- |
| Format | La forme exacte d’une valeur, un symbole par caractère : `AK-1234` donne `AA-9999`. |
| Forme | Les valeurs d’une même structure et d’un même ensemble de longueurs, avec leurs constantes : `'AK-'9999`. Une forme découverte a une longueur fixe à chaque position, jamais un intervalle. |
| Famille | Les formes d’une même structure qui ne diffèrent que par leurs longueurs ou leurs constantes : `'INV-'999`, `'INV-'9999` et `'INV-'99999`. Ce n’est pas une forme ; elle se présente comme la liste de ses formes avec leurs nombres. |
| Facette | Une dimension selon laquelle une famille se précise : sa composition, ses longueurs, ou le contenu d’un élément (ses premiers caractères, ses derniers caractères ou sa valeur entière). |
| Nœud | Une forme plus une contrainte sur une facette, avec ses nombres : la part de `AA-9999` qui commence par `AK`. |
| Tableau | Les valeurs d’une facette avec leurs nombres, quand aucun nœud ne la lit. La somme de ses cellules et de ses *autres* donne la famille. |

Chaque nombre existe en deux mesures : les valeurs distinctes et les occurrences. La notation
est celle qu’explique la page d’une colonne : `9` un chiffre, `A` une majuscule, `a` une
minuscule, `@` une lettre quelconque, `X` une majuscule ou un chiffre, `x` une minuscule ou un
chiffre, `#` une lettre ou un chiffre ASCII, le texte entre guillemets une constante. La
découverte ne lit que les échantillons du scan ; la seconde lecture compte la même hiérarchie
sur toutes les valeurs du fichier. Une valeur qu’aucune famille ne lit est une observation,
jamais une erreur. Voir le [format du scan](../../scan/format.md#formes-déduites) pour le JSON
et [Lire un rapport](../../report/read-report.md#formes) pour la page.

## Détecteurs de formes personnalisées

`scan.patterns` ajoute des détecteurs propres à votre organisation, nommés `pattern:<id>`.
L’expression régulière Python doit correspondre à **toute** la valeur. Par exemple :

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

Ce détecteur reconnaît `C-0042` mais ne peut pas vérifier que le client existe. `accepts`
choisit les types natifs (`string`, `integer`, `number`, `boolean`) ; `sensitive` règle
l’exposition quand la forme est reconnue ; et `max_input_length` saute les valeurs plus longues.
Les [réglages des formes](../configuration.md#formes) précisent les limites et la validation.

## Lire les résultats des détecteurs

| Résultat | Signification | Lecture pratique |
| --- | --- | --- |
| Reconnue | Le détecteur a reconnu la valeur. | Elle compte pour une interprétation de détecteur du champ. |
| Ambiguë | Plusieurs lectures prises en charge restent possibles. | Séparée d’une correspondance sans ambiguïté ; les réglages des dates et des nombres peuvent résoudre certains cas. |
| Invalide | La valeur a la bonne forme mais un contenu impossible ou interdit. | Examinez la valeur et la règle ; c’est différent d’une erreur de type de colonne. |
| Non reconnue | Le détecteur a testé la valeur et sa règle ne convient pas. | Un autre détecteur peut encore la reconnaître. |
| Non testée | La valeur a été sautée, par exemple après la phase d’essai adaptative. | Ne lisez pas son pourcentage de correspondance comme un test complet de toutes les valeurs présentes. |
| Échec | Le traitement du détecteur a échoué pour le champ. | Le diagnostic du scan donne la raison. |

Dans le rapport, **Reconnues** est un nombre et un pourcentage des valeurs éligibles ;
**Ambiguës** et **Invalides** sont des nombres séparés. **Formats** donne des noms de syntaxe et
leurs nombres, qui varient selon le détecteur et la configuration. La détection adaptative peut
sauter des valeurs après sa phase d’essai, alors que `number` et `date` testent toujours chaque
valeur éligible. Le [format du scan](../../scan/format.md#détecteurs) consigne la couverture
complète et des résultats bornés de chaque détecteur ; le
[profil JSON du rapport](../../report/json-profile.md#detectors) garde son résultat exposé. Le
tableau HTML des détecteurs ne liste que ceux qui ont trouvé quelque chose ou qui ont échoué.
