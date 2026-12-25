---
title: "Générer des contacts CRM"
description: "Comment créer un CSV synthétique de contacts CRM avec entreprises, étapes du cycle de vie et opportunités, et quels défauts son profil d’anomalies injecte."
---

L’exemple CRM crée un CSV de contacts commerciaux, chacun rattaché à une entreprise, avec une
étape du cycle de vie et, pour certains, une opportunité ouverte ou fermée.

```console
tabalyst generate --example crm -o crm-contacts.csv
```

```text
Created: crm-contacts.csv
20,000 rows in 3.1s (6,412 rows/s)
```

Le fichier a 26 colonnes et 20 000 lignes par défaut ; `--rows` change le nombre de lignes et
`--seed` les données. La même graine donne le même fichier. Les durées ci-dessus viennent d’une
seule machine et ne sont pas une promesse.

## Contenu du fichier

Les 26 colonnes forment trois groupes. Les contacts d’une même entreprise partagent toutes les
colonnes de l’entreprise, car ils renvoient à la même parmi 400 entreprises générées.

| Groupe | Colonnes |
| --- | --- |
| Contact (14) | `contact_id` (`C000001`, `C000002`, ...), `first_name`, `family_name`, `person_language` (`en` ou `fr`), `email`, `phone`, `job_title`, `lead_source`, `lifecycle_stage`, `lead_status`, `owner`, `marketing_opt_in`, `created_at`, `last_activity_at` |
| Entreprise (8) | `company_id`, `company_name`, `industry`, `company_size`, `country`, `city`, `province_code`, `postal_code` |
| Opportunité (4) | `opportunity_stage`, `opportunity_amount`, `opportunity_probability`, `opportunity_close_date` |

Des règles relient les valeurs entre elles, donc le fichier peut servir à tester des analyses
entre colonnes. Le fichier propre n’y fait aucune exception :

- Les villes, les codes de province et les codes postaux sont canadiens. Chaque ville garde sa
  province.
- `person_language` suit la province de l’entreprise : environ 65 % de `fr` au Québec, 20 % en
  Ontario et de 1 % à 6 % dans les autres provinces (6 % au Nouveau-Brunswick), le reste en
  `en`. Les prénoms et les noms de famille suivent la langue.
- Les 400 entreprises sont réparties entre les villes en proportion de leur taille dans leur
  province, sans le bruit d’un tirage au hasard : Montréal en compte environ 48 et Québec
  environ 31. Le Québec compte environ 80 % des entreprises, puis l’Ontario, puis chacune des
  autres provinces. Chaque entreprise a le même nombre de contacts, donc les contacts et les
  opportunités d’une ville suivent aussi sa taille.
- `industry` dépend de la ville. Le logiciel, la finance et les services professionnels dominent
  à Montréal, Toronto et Vancouver ; la santé, l’éducation et les services professionnels à
  Québec, Ottawa, Victoria et Halifax ; la fabrication et la logistique en Alberta, en
  Saskatchewan et au Manitoba ; l’hôtellerie, le commerce de détail et la santé dans les
  provinces de l’Atlantique et le Nord ; la fabrication et le commerce de détail dans les autres
  villes. `company_size` dépend du secteur : les hôtels et les cabinets de conseil sont surtout
  petits, les écoles, les banques et les usines plus grandes.
- Environ deux tiers des contacts n’ont pas d’opportunité : leur `opportunity_stage` indique
  `None` et les autres colonnes d’opportunité sont vides. Les autres ont une étape (`Discovery`,
  `Proposal`, `Negotiation`, `Closed Won` ou `Closed Lost`), un montant, une probabilité et une
  date de clôture.
- `lifecycle_stage` suit l’opportunité : `Opportunity` tant qu’elle est ouverte, `Customer` une
  fois gagnée, `Lead` ou `Qualified` une fois perdue, et `Lead`, `Qualified` ou `Customer` sans
  opportunité. `lead_status` suit `lifecycle_stage` : `New`, `Working`, `Negotiating` ou
  `Converted`.
- `opportunity_probability` suit l’étape : de 10 à 25 en `Discovery`, de 30 à 50 en `Proposal`,
  de 60 à 85 en `Negotiation`, 100 si elle est gagnée et 0 si elle est perdue. À l’intérieur
  d’une étape, elle suit une courbe en cloche autour de 17, 40 et 72, avec un écart type de 4, 5
  et 6 points (un tirage normal coupé aux bornes).
- Les dates se suivent. `created_at` va de 2019 au milieu de 2026, avec 25 % de contacts de plus
  chaque année. `last_activity_at` n’est jamais avant `created_at`, jamais après le 2026-09-30
  et jamais une fin de semaine. Une opportunité ouverte se clôt du 2026-10-01 au 2027-09-30, une
  opportunité fermée de 2024 au 2026-09-30 et jamais avant la création du contact. Environ 3 %
  des dates de clôture tombent un samedi et environ 1 % un dimanche ; les autres dates de fin de
  semaine sont déplacées au vendredi ou au lundi voisin.
- `opportunity_amount` est tiré entre 1 500 et 175 000, avec beaucoup de petites affaires et peu
  de grandes : la médiane est d’environ 18 000 et environ 3 % des montants dépassent 100 000 (un
  tirage log-normal). Deux facteurs s’appliquent ensuite. Le mois de `opportunity_close_date` :
  1,1 en janvier, 0,8 en juillet, 0,7 en août, 1,2 en septembre et 0,9 en décembre. Et
  `company_size` : 0,5 pour `1-10`, 0,8 pour `11-50`, 1,6 pour `201-1000` et 2,5 pour `1001+`.
  Un montant peut donc passer un peu sous 1 500 ou atteindre environ 525 000. Enfin, environ
  60 % des montants sont arrondis à la centaine, comme un chiffre tapé à la main, et les autres
  gardent leurs cents, comme un devis calculé.
- `owner` suit des territoires de vente, 20 personnes en tout, selon la première règle qui
  s’applique :
  1. Une affaire de 75 000 ou plus va à un responsable de grands comptes : Avery Bouchard ou
     Riley Thompson, dans toutes les provinces.
  2. Montréal va à Jordan Tremblay ou Camille Gagnon, Toronto à Alex Chen ou Priya Sharma.
  3. Le reste du Québec va à l’une de dix personnes (Taylor Roy, Morgan Lee, Maxime Côté, Émilie
     Lavoie, Olivier Pelletier, Sophie Bergeron, Gabriel Leblanc, Julie Fortin, Mathieu
     Gauthier, Isabelle Morin), le reste de l’Ontario à Ryan Mitchell, Emma Wilson ou Kevin
     Nguyen.
  4. Toutes les autres provinces vont à Sam Patel.
- `lead_source` a dix valeurs et dépend de `company_size`. Les petites entreprises viennent
  surtout de `Website`, `Organic Search`, `Referral` et `Paid Search` ; les grandes de
  `Outbound`, `Partner`, `Event` et `Trade Show`. `LinkedIn` et `Webinar` complètent le reste.
  Sur l’ensemble du fichier, `Website` domine avec environ 23 %.
- `marketing_opt_in` vaut `true` pour environ 30 % des contacts.
- Les valeurs manquantes dépendent d’autres colonnes. `phone` est vide pour environ 60 % des
  contacts sans `email`, contre 3 % des autres. `last_activity_at` est vide pour environ 22 %
  des contacts au stade `Lead` mais 2 % des clients. `opportunity_amount` est vide pour environ
  20 % des affaires en `Discovery` et jamais une fois gagnées.
- Les adresses de courriel utilisent le domaine réservé `.example` et les numéros de téléphone
  la plage fictive `555`, donc aucun ne mène à une vraie personne.

Ce sont des enregistrements synthétiques. Rien n’y vient d’un fichier de clients.

## Choisir la période

Tabalyst 0.8.4 ou une version ultérieure crée les contacts dans une période de votre choix :

```console
tabalyst generate --example crm --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

`created_at` tombe dans la période, les deux jours compris. `last_activity_at` et
`opportunity_close_date` gardent leur distance avec la date de référence, qui devient la fin de
la période sauf si vous donnez `--as-of-date` : une dernière activité n’est jamais après le jour
où les données sont observées, et une date de clôture prévue peut tomber après la fin de la
période. Voir [Choisir la période des données](index.md#choisir-la-période-des-données).

## Ajouter des défauts volontaires

Le profil d’anomalies `dirty_realistic` écrit une copie altérée des contacts. Le fichier altéré
est le fichier principal ; l’original propre, le journal de toutes les cellules modifiées et le
résumé vont dans un dossier qui porte son nom
([Fichiers et dossiers de sortie de Generate](outputs.md)) :

```console
tabalyst generate --example crm --rows 5000 -d crm-dirty/ --anomaly-profile dirty_realistic
```

```text
Created: crm-dirty/crm-contacts.dirty_realistic.csv
Other files: crm-dirty/crm-contacts.dirty_realistic/ (3 files)
5,000 rows in 0.8s (6,468 rows/s), 2,557 cells changed
```

Le dossier contient `crm-contacts.csv`, `crm-contacts.dirty_realistic.changes.csv` et
`crm-contacts.dirty_realistic.summary.json`. Depuis Tabalyst 0.8.4, `-o` accepte aussi un
profil : `-o contacts.csv` y écrit le fichier altéré et place les autres dans `contacts/`.

Le profil touche ces colonnes, chacune sur la part de lignes indiquée :

| Colonne | Défaut | Lignes |
| --- | --- | ---: |
| `email` | Vidé | 6 % |
| `email` | Copié d’une autre ligne, ce qui crée des doublons | 2 % |
| `email` | Remplacé par `invalid-address` | 1 % |
| `phone` | Vidé | 5 % |
| `phone` | Espaces à l’intérieur du numéro | 12 % |
| `company_name` | Écrit en majuscules | 3 % |
| `country` | Remplacé par `CA` au lieu de `Canada` | 6 % |
| `industry` | Écrit en minuscules | 4 % |
| `lead_source` | Écrit en minuscules | 4 % |
| `opportunity_amount` | Vidé | 4 % |
| `opportunity_amount` | Écrit `12 500,00 $`, la forme monétaire française | 2 % |
| `opportunity_amount` | Écrit `12500.00 CAD`, avec un code de devise | 1 % |
| `opportunity_probability` | Mis à `120`, hors de l’étendue | 1 % |
| `created_at` | Écrit jour en premier, `30-09-2026` | 2 % |
| `owner` | Une espace ajoutée à la fin | 3 % |
| `job_title` | Écrit en minuscules | 3 % |

Un défaut qui ne peut pas s’appliquer à une ligne, comme vider une cellule déjà vide, n’est pas
compté : le résumé donne les lignes demandées, appliquées et sautées de chaque opération. Comme
le journal nomme chaque cellule modifiée, un profil du fichier altéré peut être comparé à ce qui
a été injecté, par exemple avec [Tabalyst Report](../report/index.md).

## Enfreindre volontairement les règles

Le profil `rule_breaks` ne touche pas aux formats et enfreint les règles qui relient les
colonnes, pour qu’une analyse entre colonnes puisse être mesurée face à des exceptions connues :

```console
tabalyst generate --example crm -d crm-rules/ --anomaly-profile rule_breaks
```

Chaque modification porte, dans la dernière colonne du journal, une `class` qui nomme la règle
enfreinte. Avec les 20 000 lignes par défaut :

| Classe | Ce qui change | Lignes modifiées |
| --- | --- | ---: |
| `probability_vs_stage` | `opportunity_probability` mis à `90` sur une affaire perdue, ou à `5` en `Negotiation` | 80 |
| `lifecycle_vs_stage` | `lifecycle_stage` mis à `Customer` sur une affaire perdue | 40 |
| `status_vs_lifecycle` | `lead_status` mis à `Converted` pour un `Lead` | 77 |
| `closed_in_future` | `opportunity_close_date` mis à `2027-03-15` sur une affaire gagnée | 19 |
| `activity_before_creation` | `last_activity_at` mis à `2018-06-01`, avant tous les `created_at` | 100 |
| `owner_vs_territory` | `owner` mis à `Sam Patel` au Québec | 74 |
| `company_name_variant` | Une lettre retirée de `company_name`, donc une entreprise a deux noms | 40 |

Une règle ne s’applique qu’aux lignes qu’elle vise, comme les affaires perdues, donc le nombre
de lignes modifiées dépend des données. Le résumé le donne pour chaque opération.

## Étapes suivantes

- [Tabalyst Generate](index.md) explique les paquets et comment écrire votre propre profil
  d’anomalies.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
- [Générer des offres d’ordinateurs](computer.md),
  [Générer des commandes en ligne](ecommerce.md) et
  [Générer des clients d’assurance](insurance.md) décrivent les autres exemples.
