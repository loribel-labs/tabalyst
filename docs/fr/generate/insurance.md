---
title: "Générer des clients d’assurance"
description: "Comment créer des fichiers synthétiques de clients d’assurance pour trois succursales et un fichier combiné, quelles règles relient leurs colonnes, et quels défauts injectent les profils dirty_realistic, dirty_stress et rule_breaks."
---

L’exemple de l’assurance crée les fichiers de clients d’un assureur fictif : un CSV pour chacune
de trois succursales et un CSV combiné qui les empile. Chaque ligne est un client avec une
adresse, un contrat et, parfois, une réclamation.

```console
tabalyst generate --example insurance --rows 3000 -d insurance-output/
```

```text
Created: insurance-output/insurance-combined.csv
Other files: insurance-output/insurance-combined/ (4 files)
Done in 2.6s
```

Le fichier combiné est le fichier principal. Depuis Tabalyst 0.8.4, les trois fichiers des
succursales et les métadonnées de génération (`insurance-combined.meta.json`) vont dans le
dossier `insurance-combined/` à côté ; `--no-metadata` laisse les métadonnées de côté (voir
[Fichiers et dossiers de sortie de Generate](outputs.md)). La commande demande `-d`, puisqu’elle
écrit plusieurs fichiers. Les durées viennent d’une seule machine et ne sont pas une promesse.

## Les succursales

`--rows` est le total du fichier combiné, partagé entre les succursales dans des proportions
fixes. Sans `--rows`, la valeur par défaut est de 275 000 lignes.

| Fichier | Part | Lignes par défaut | Lignes avec `--rows 3000` |
| --- | ---: | ---: | ---: |
| `insurance-main.csv` | 73 % | 200 000 | 2 182 |
| `insurance-ontario.csv` | 9 % | 25 000 | 273 |
| `insurance-quebec.csv` | 18 % | 50 000 | 545 |
| `insurance-combined.csv` | 100 % | 275 000 | 3 000 |

Pour unifier et simplifier les noms de fichiers, la succursale principale s’appelle toujours
`insurance-main.csv`, dans toutes les langues. L’ancien nom `insurance-principal.csv` n’est plus
utilisé.

Le fichier combiné a les mêmes 33 colonnes qu’une succursale, plus `branch` (`filiale` en
français), qui nomme la succursale de la ligne (`main`, `ontario` ou `quebec` en anglais ;
`principal`, `ontario` ou `quebec` en français) : 34 colonnes en tout. Par défaut, les colonnes
et les valeurs sont en anglais ; passez `--locales fr` pour le français, ou `--locales en,fr`
pour les deux.

## Contenu des fichiers

| Groupe | Colonnes |
| --- | --- |
| Client (7) | `id_client` (`CLI-00000001`, ...), `civilite`, `prenom`, `nom`, `date_naissance`, `sexe`, `langue_preferee` |
| Adresse (10) | `numero_voie`, `type_voie`, `nom_voie`, `orientation`, `appartement`, `ville`, `province_code`, `province_nom`, `code_postal`, `pays_code` |
| Coordonnées (2) | `courriel`, `telephone` |
| Contrat (9) | `id_contrat`, `type_contrat`, `date_debut`, `date_fin`, `statut_contrat`, `prime_annuelle`, `frequence_paiement`, `mode_paiement`, `agence_code` |
| Fiche (2) | `date_creation`, `date_modification` |
| Réclamation (3) | `date_reclamation`, `montant_reclamation`, `reclamation_status` |

Ces noms de colonnes sont ceux des fichiers en français (`--locales fr`) ; la
[correspondance des colonnes](#correspondance-des-colonnes-entre-les-langues) donne les noms anglais.

### Profil de sortie étendu

Passez `--output-profile extended` pour ajouter 10 colonnes du domaine après les colonnes de base :

```console
tabalyst generate --example insurance -d out/ --output-profile extended
```

| Groupe | Colonnes |
| --- | --- |
| Détail de la réclamation (4) | `date_sinistre`, `montant_couverture`, `franchise`, `montant_indemnise` |
| Détail du contrat (2) | `date_resiliation`, `statut_paiement` |
| Distribution (3) | `canal_acquisition`, `courtier_id`, `produit_code` |
| Activité (1) | `nombre_reclamations` |

Les fichiers des succursales ont 43 colonnes ; `insurance-combined.csv` garde `filiale` en 35e
position et a 44 colonnes. Les fichiers propres respectent les invariants du domaine :
`date_sinistre` précède `date_reclamation`, `montant_indemnise` ne dépasse jamais la couverture
moins la franchise, `date_resiliation` n’existe que pour les contrats résiliés, et `courtier_id`
n’est rempli que si `canal_acquisition` vaut `courtier`.

### Profil de sortie complet

Passez `--output-profile complete` pour ajouter les colonnes des tranches B et C après les
colonnes étendues :

```console
tabalyst generate --example insurance -d out/ --output-profile complete
```

| Groupe | Colonnes |
| --- | --- |
| Tranche B (4) | `taux_remboursement`, `consentement_communication`, `gestionnaire_id`, `segment_client` |
| Tranche C (3) | `date_observation`, `version_source`, `source_system` |

Les fichiers des succursales ont 50 colonnes ; `insurance-combined.csv` en a 51 (avec
`filiale`). Toutes les colonnes respectent des règles strictes du domaine : `taux_remboursement`
est un nombre décimal borné entre `0.00` et `1.00`, `consentement_communication` est un
indicateur booléen, `gestionnaire_id` suit la forme `GES-XXX`, `segment_client` vaut
`particulier`, `professionnel`, `entreprise` ou `vip`, et la tranche C contient les versions des
logiciels (`v1.0`, `v2.0`, `v2.1`) et les systèmes informatiques d’origine (`SYS_PRI`, `SYS_QC`,
`SYS_ON_CORE`, `SYS_ON_LEGACY`).

## Langues

Le générateur d’assurance prend en charge l’anglais et le français. Les tirages aléatoires et
les propriétés des entités restent déterministes : générer avec la même graine produit les mêmes
fiches de clients, adaptées à la langue choisie.

### Anglais (par défaut : `--locales en`)

Par défaut, Insurance génère les fichiers de clients en anglais :

```console
tabalyst generate --example insurance --rows 3000 -d out/
```

- **Noms de fichiers** : `insurance-main.csv`, `insurance-ontario.csv`, `insurance-quebec.csv`
  et `insurance-combined.csv`.
- **En-têtes** : noms de colonnes en anglais (`customer_id`, `title`, `first_name`, `last_name`,
  `branch`, `annual_premium`, etc.).
- **Données démographiques et civilités** : prénoms et noms anglo-saxons ; civilités `Mr.` et `Ms.`.
- **Valeurs de catégories** : termes anglais (`auto`, `home`, `life`, `travel` pour les types de
  contrat ; `active`, `expired`, `suspended`, `cancelled` pour les statuts de contrat ; `open`,
  `in_progress`, `closed`, `rejected` pour les statuts de réclamation ; `main`, `ontario`,
  `quebec` pour la succursale).
- **Mode relationnel (`--relational`)** : génère `customers.csv`, `contracts.csv`, `claims.csv`
  et `payments.csv`.

`--english` est gardé comme alias de `--locales en`, par compatibilité.

### Français (`--locales fr`)

Passez `--locales fr` pour générer les fichiers de clients en français :

```console
tabalyst generate --example insurance --rows 3000 -d out/ --locales fr
```

- **Noms de fichiers** : `insurance-main.csv` (le même qu’en anglais, à la place de
  `insurance-principal.csv`), `insurance-ontario.csv`, `insurance-quebec.csv` et
  `insurance-combined.csv`.
- **En-têtes** : noms de colonnes en français (`id_client`, `civilite`, `prenom`, `nom`,
  `filiale`, `prime_annuelle`, etc.), ceux que liste
  [Contenu des fichiers](#contenu-des-fichiers).
- **Données démographiques et civilités** : prénoms et noms français ; civilités `M.` et `Mme`.
- **Valeurs de catégories** : termes français (`auto`, `habitation`, `vie`, `voyage` pour les
  types de contrat ; `actif`, `expiré`, `suspendu`, `résilié` pour les statuts de contrat ;
  `ouvert`, `en_cours`, `fermé`, `rejeté` pour les statuts de réclamation ; `principal`,
  `ontario`, `quebec` pour la filiale).
- **Mode relationnel (`--relational`)** : génère `clients.csv`, `contrats.csv`,
  `reclamations.csv` et `paiements.csv`.

### Les deux langues à la fois (`--locales en,fr`)

Passez `--locales en,fr` pour générer les deux variantes en une commande :

```console
tabalyst generate --example insurance --rows 3000 -d out/ --locales en,fr
```

```text
Created: out/insurance-combined-en.csv
Created: out/insurance-combined-fr.csv
Other files: out/insurance-combined-en/ (4 files)
Other files: out/insurance-combined-fr/ (4 files)
Done in 3.1s
```

Quand les deux langues sont écrites, les noms de fichiers reçoivent les suffixes `-en` et `-fr`,
pour que les deux ensembles cohabitent dans le dossier de destination. La succursale principale
s’appelle `insurance-main-en.csv` dans le dossier `insurance-combined-en/`, et
`insurance-main-fr.csv` dans le dossier `insurance-combined-fr/`.

En mode relationnel (`--relational --locales en,fr`), les tables anglaises (`customers.csv`,
`contracts.csv`, `claims.csv`, `payments.csv`) et françaises (`clients.csv`, `contrats.csv`,
`reclamations.csv`, `paiements.csv`) sont écrites côte à côte, et la vérité de référence de
chaque langue va dans son propre dossier, `insurance-relational-en/` et
`insurance-relational-fr/`.

Dans tous les modes, les fichiers d’une langue contiennent les mêmes données qu’une exécution de
cette langue seule avec les mêmes options et la même graine. Les noms et les adresses suivent la
langue, donc les deux ensembles sont deux populations, pas une traduction des mêmes clients.

### Correspondance des colonnes entre les langues

Les tableaux de [Contenu des fichiers](#contenu-des-fichiers) listent les noms de colonnes
français d’origine. En anglais (par défaut), les en-têtes sont traduits ainsi :

| Colonne française (`--locales fr`) | Colonne anglaise (par défaut, `--locales en`) | Profil de sortie |
| --- | --- | --- |
| `id_client` | `customer_id` | Base |
| `civilite` | `title` | Base |
| `prenom` | `first_name` | Base |
| `nom` | `last_name` | Base |
| `date_naissance` | `birth_date` | Base |
| `sexe` | `gender` | Base |
| `langue_preferee` | `preferred_language` | Base |
| `numero_voie` | `street_number` | Base |
| `type_voie` | `street_type` | Base |
| `nom_voie` | `street_name` | Base |
| `orientation` | `street_direction` | Base |
| `appartement` | `unit_number` | Base |
| `ville` | `city` | Base |
| `province_code` | `province_code` | Base |
| `province_nom` | `province_name` | Base |
| `code_postal` | `postal_code` | Base |
| `pays_code` | `country_code` | Base |
| `courriel` | `email` | Base |
| `telephone` | `phone` | Base |
| `id_contrat` | `contract_id` | Base |
| `type_contrat` | `contract_type` | Base |
| `date_debut` | `start_date` | Base |
| `date_fin` | `end_date` | Base |
| `statut_contrat` | `contract_status` | Base |
| `prime_annuelle` | `annual_premium` | Base |
| `frequence_paiement` | `payment_frequency` | Base |
| `mode_paiement` | `payment_method` | Base |
| `agence_code` | `agency_code` | Base |
| `date_creation` | `creation_date` | Base |
| `date_modification` | `modification_date` | Base |
| `date_reclamation` | `claim_date` | Base |
| `montant_reclamation` | `claim_amount` | Base |
| `reclamation_status` | `claim_status` | Base |
| `filiale` (fichier combiné) | `branch` (fichier combiné) | Base |
| `date_sinistre` | `loss_date` | Étendu |
| `montant_couverture` | `coverage_amount` | Étendu |
| `franchise` | `deductible` | Étendu |
| `montant_indemnise` | `indemnity_amount` | Étendu |
| `date_resiliation` | `cancellation_date` | Étendu |
| `statut_paiement` | `payment_status` | Étendu |
| `canal_acquisition` | `acquisition_channel` | Étendu |
| `courtier_id` | `broker_id` | Étendu |
| `produit_code` | `product_code` | Étendu |
| `nombre_reclamations` | `claim_count` | Étendu |
| `taux_remboursement` | `reimbursement_rate` | Complet (Tranche B) |
| `consentement_communication` | `communication_consent` | Complet (Tranche B) |
| `gestionnaire_id` | `manager_id` | Complet (Tranche B) |
| `segment_client` | `customer_segment` | Complet (Tranche B) |
| `date_observation` | `observation_date` | Complet (Tranche C) |
| `version_source` | `source_version` | Complet (Tranche C) |
| `source_system` | `source_system` | Complet (Tranche C) |

Les valeurs suivent les règles du domaine, et les fichiers propres n’y font aucune exception,
donc ils peuvent servir à tester des analyses entre colonnes :

- `type_contrat` vaut `auto`, `habitation`, `voyage` ou `vie`, et `statut_contrat` vaut `actif`,
  `expiré`, `suspendu` ou `résilié`. La date de fin d’un contrat dépend de son statut, et un
  contrat commence après le 18e anniversaire du client.
- Un contrat `voyage` couvre un seul voyage de 3 à 90 jours, commencé dans les trois dernières
  années : il est `expiré` une fois sa date de fin passée, `actif` avant.
- Les primes sont des montants à deux décimales, tirés dans un intervalle qui dépend du produit,
  puis ajustés selon l’âge : une prime `auto` coûte 1,8 fois plus avant 25 ans et 1,3 fois plus
  avant 30 ans, une prime `vie` augmente avec l’âge, et `voyage` coûte 1,5 fois plus à partir de
  65 ans. Elles sont illustratives, pas un guide de tarification.
- `frequence_paiement` est mensuelle, trimestrielle, semestrielle ou annuelle, et
  `mode_paiement` est le prélèvement, la carte, le virement ou le chèque. Un paiement mensuel
  est toujours un prélèvement ou une carte.
- Environ un client sur sept a une réclamation : `date_reclamation`, `montant_reclamation` et
  `reclamation_status` (`ouvert`, `en_cours`, `fermé` ou `rejeté`) sont vides pour les autres.
  Une réclamation tombe pendant son contrat. Si elle a plus d’un an, elle est `fermé` ou
  `rejeté`, et si elle a moins d’un mois, `ouvert` ou `en_cours`. Les montants comptent beaucoup
  de petites réclamations et quelques grandes (un tirage log-normal), et une réclamation `fermé`
  a toujours un montant.
- `date_modification` vient après `date_creation` et après la réclamation, le dernier événement
  de la fiche.
- Les codes d’agence appartiennent à des agences fictives rattachées à des villes. Un client va
  à l’agence de sa ville quand la succursale en a une, sinon à une agence de sa province, sinon
  à n’importe quelle agence de la succursale. La plupart des clients sont au Québec.
- `courriel` est vide pour environ 2 % des clients de moins de 50 ans, 8 % de 50 à 69 ans et
  25 % à partir de 70 ans.
- Les adresses de courriel utilisent le domaine réservé `.example` et les numéros de téléphone
  la plage fictive `555`.

Ce sont des enregistrements synthétiques faits pour les tests et les démonstrations. Ils ne
viennent ni d’un assureur ni d’une étude actuarielle.

## Ajouter des défauts volontaires

Un profil d’anomalies garde les quatre fichiers propres et ajoute une copie altérée du fichier
combiné, un journal de toutes les cellules modifiées et un résumé JSON. Les fichiers des
succursales ne sont jamais altérés.

### Quelques défauts réalistes

`dirty_realistic` touche quelques colonnes sur une petite part des lignes :

```console
tabalyst generate --example insurance --rows 3000 -d out/ --anomaly-profile dirty_realistic
```

```text
Created: out/insurance-combined.dirty_realistic.csv
Other files: out/insurance-combined.dirty_realistic/ (6 files)
Done in 1.7s, 618 cells changed
```

Le fichier combiné altéré est le fichier principal. Son dossier contient le fichier combiné
propre, les trois fichiers des succursales, le journal des modifications et le résumé, qui
consigne aussi les métadonnées de génération.

| Colonne | Défaut | Lignes |
| --- | --- | ---: |
| `courriel` | Vidé | 4 % |
| `courriel` | Copié d’une autre ligne, ce qui crée des doublons | 2 % |
| `telephone` | Espaces à l’intérieur du numéro | 5 % |
| `code_postal` | Vidé | 2 % |
| `pays_code` | Remplacé par `Canada` au lieu du code | 2 % |
| `type_contrat` | Écrit en majuscules | 3 % |
| `prime_annuelle` | Vidé | 1 % |
| `nom` | Écrit en majuscules | 2 % |

### Un nombre fixe de chaque sorte de défaut

`dirty_stress` donne à chacune de 45 sortes de défauts un nombre fixe de lignes, quel que soit
le nombre de lignes générées : un chiffre manquant dans 20 identifiants de client
(`id_client_missing_digit`), une espace doublée dans 54 codes postaux
(`code_postal_double_space`), une faute de frappe dans 79 noms de famille (`nom_typo`), 8 lignes
en double (`duplicate_rows`) et un montant de réclamation négatif (`claim_amount_negative`),
entre autres. Deux défauts ne partagent jamais une ligne, donc chaque ligne défectueuse
appartient à une seule sorte.

```console
tabalyst generate --example insurance --rows 3000 -d out/ --anomaly-profile dirty_stress
```

```text
Created: out/insurance-combined.dirty_stress.csv
Other files: out/insurance-combined.dirty_stress/ (6 files)
Done in 2.8s, 1,064 cells changed
```

Le journal des modifications a une colonne `class` avec le nom de la sorte de chaque
modification, donc vous pouvez compter ce qui a été injecté et le comparer à ce que trouve un
profil du fichier. Le profil demande assez de lignes pour ses nombres fixes : il s’arrête avec
une erreur sur un fichier trop petit, sous environ 1 000 lignes.

### Enfreindre volontairement les règles

`rule_breaks` ne touche pas aux formats et enfreint les règles qui relient les colonnes, pour
qu’une analyse entre colonnes puisse être mesurée face à des exceptions connues. Chaque
modification porte sa `class` dans le journal :

```console
tabalyst generate --example insurance -d out/ --anomaly-profile rule_breaks
```

| Classe | Ce qui change | Lignes modifiées par défaut |
| --- | --- | ---: |
| `end_before_start` | `date_fin` mis à `2016-01-01`, avant tous les débuts (succursale principale) | 797 |
| `status_vs_end_date` | `statut_contrat` mis à `actif` sur un contrat expiré | 1 495 |
| `amount_vs_claim_status` | `montant_reclamation` vidé sur une réclamation `fermé` | 309 |
| `claim_status_without_date` | `reclamation_status` mis à `ouvert` sans réclamation | 707 |
| `civilite_vs_sexe` | `civilite` mis à `M.` pour une femme | 557 |
| `province_name_vs_code` | `province_nom` mis à `Ontario` pour un code du Québec | 618 |
| `agency_vs_branch` | `agence_code` de la succursale de l’Ontario dans celle du Québec | 149 |
| `customer_under_18` | `date_naissance` mis à `2015-05-05` (succursale principale) | 400 |
| `payment_vs_frequency` | `mode_paiement` mis à `chèque` sur un paiement mensuel | 543 |

Une règle ne s’applique qu’aux lignes qu’elle vise, comme les contrats expirés, donc le nombre
de lignes modifiées dépend des données. Le résumé le donne pour chaque opération. Les dates ne
sont remplacées que dans la succursale principale, dont les dates sont en ISO, donc une règle
enfreinte ne s’accompagne jamais d’un défaut de format.

### Profils de référence pour la qualité

Trois profils à scénarios fournissent des bancs d’essai contrôlés pour l’analyse de la qualité
des données et la comparaison d’échantillonnages (10 000 lignes au minimum) :

- `format_vs_business` : des nombres strictement égaux de variantes ou défauts de format (500
  cas) et de violations de règles métier (500 cas), pour comparer la sensibilité des détecteurs
  aux deux sans déséquilibre des classes.
- `anomaly_diversity` : une large couverture des 6 catégories (`format_variant`,
  `format_invalid`, `semantic_invalid`, `business_rule_violation`, `contextual_invalid`,
  `valid_atypical`) et de 7 familles de détecteurs.
- `clustered_errors` : des groupes d’erreurs dans l’espace, par agence et dans le temps (comme
  un lot d’importation raté du système de l’Ontario, avec un `root_cause_id` commun), à côté
  d’anomalies diffuses dans toutes les succursales.

```console
tabalyst generate --example insurance -d out/ --anomaly-profile format_vs_business
```

### Plusieurs profils à la fois et catalogue des profils

Vous pouvez voir tous les profils d’anomalies d’Insurance (ou d’un autre paquet) avec
`--list-profiles` :

```console
tabalyst generate --example insurance --list-profiles
```

Vous pouvez aussi générer plusieurs profils d’anomalies en une seule commande, en passant leurs
noms séparés par des virgules avec `-d` :

```console
tabalyst generate --example insurance -d out/ --anomaly-profile format_vs_business,anomaly_diversity
```

Cette commande génère des fichiers altérés indépendants
(`insurance-combined.format_vs_business.csv`, `insurance-combined.anomaly_diversity.csv`),
chacun avec sa propre vérité de référence, séparée.

### Profils à scénarios avancés

Insurance V2 fournit des profils à scénarios consacrés à des difficultés précises de qualité et
d’apprentissage automatique (10 000 lignes au minimum) :

- `missing_mechanisms` : les modèles de valeurs manquantes de Little et Rubin (1987) (MCAR, MAR
  selon la succursale ou les années récentes, MNAR sur les valeurs extrêmes des réclamations et
  des primes), avec des raisons documentées (`unreported`, `client_refusal`, `system_omission`,
  etc.).
- `schema_drift` : migrations informatiques, périodes tarifaires historiques et franchises
  minimales réglementaires, réparties dans le temps.
- `ml_fraud_imbalanced` : des formes de fraude synthétiques à 1 %, 0,1 % et 0,01 % de
  prévalence, en 4 typologies et sans artefacts évidents, avec du bruit dans les étiquettes et
  des étiquettes d’enquête tardives (`ml_labels.csv`).
- `ml_leakage_test` : des fuites volontaires entre contrats, dans le temps et par raccourci,
  avec des partitions groupées par client et temporelles (`splits.csv`).
- `ml_multitask` : un banc d’essai supervisé à plusieurs cibles, qui combine la survenue d’une
  réclamation, la régression de son coût et la fidélité du client.
- `technical_stress` : contrainte de volume, texte CSV sur plusieurs lignes, Unicode complexe,
  colonnes d’UUID à très nombreuses valeurs et précision extrême des nombres à virgule
  flottante.

### Choisir la période

Tabalyst 0.8.4 ou une version ultérieure génère les contrats signés pendant une période :

```console
tabalyst generate --example insurance --year 2024 --rows 3000 -d out/
```

Seuls existent les contrats qui commencent dans la période, donc aucun client n’a plus
d’ancienneté que la durée de la période, et les chaînes de renouvellements commencent à
l’intérieur. La date de fin, les réclamations, les paiements et les dates de naissance peuvent
sortir de la période. Les régimes datés (système central, schéma v2.0, schéma v2.1, tarif
moderne) sont répartis sur la période dans les mêmes proportions que sur les dix années par
défaut. Voir [Choisir la période des données](index.md#choisir-la-période-des-données).

### Générer une base relationnelle

Passez `--relational` avec `-d` pour générer une base relationnelle normalisée de 4 tables :

```console
tabalyst generate --example insurance -d out/ --relational
```

Par défaut (en anglais), cette commande publie `customers.csv` (22 colonnes), `contracts.csv`
(23 colonnes), `claims.csv` (7 colonnes) et `payments.csv` (7 colonnes) au premier niveau de
`out/`, et la vérité de référence de chaque table dans le dossier partagé
`out/insurance-relational/`. Le `manifest.json` de chaque table la désigne par
`../customers.csv`, donc les tables et le dossier se déplacent ensemble. Passez `--locales fr`
pour générer les tables françaises (`clients.csv`, `contrats.csv`, `reclamations.csv`,
`paiements.csv`), ou `--locales en,fr` pour écrire les deux variantes côte à côte.

## Étapes suivantes

- [Fichiers de vérité de référence de l’assurance](insurance-ground-truth.md) explique les
  profils à scénarios, dont les fichiers de vérité, de règles, de métriques et de manifeste
  décrivent exactement ce qu’une exécution a injecté.
- [Événements rares de l’assurance](insurance-rare-events.md) décrit `rare_events`, un profil de
  cas exacts et très rares pour au moins 100 000 lignes.
- [Tabalyst Generate](index.md) explique les paquets et comment écrire votre propre profil
  d’anomalies.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
- [Tabalyst Report](../report/index.md) analyse un fichier généré, avec ses manques et ses doublons.
- [Générer des contacts CRM](crm.md), [Générer des commandes en ligne](ecommerce.md) et
  [Générer des offres d’ordinateurs](computer.md) décrivent les autres exemples.
