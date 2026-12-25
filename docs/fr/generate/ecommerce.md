---
title: "Générer des commandes en ligne"
description: "Comment créer un CSV synthétique de commandes en ligne aux États-Unis et au Canada avec des poids réalistes par État et par province, et quels défauts ses profils d’anomalies injectent."
---

L’exemple de commerce en ligne crée un CSV de commandes de détail aux États-Unis et au Canada,
chacune rattachée à un client, à un calendrier de livraison, à un mode de paiement et à un
montant.

```console
tabalyst generate --example ecommerce -o ecommerce-orders.csv
```

Le fichier a 15 colonnes et 20 000 lignes par défaut ; `--rows` change le nombre de lignes et
`--seed` les données. La même graine donne le même fichier.

## Contenu du fichier

Les 15 colonnes forment trois groupes. Les commandes d’un même client partagent `customer_id`,
`customer_segment`, `country`, `state_province` et `city`, tirés parmi 2 000 clients
synthétiques.

| Groupe | Colonnes |
| --- | --- |
| Commande (4) | `order_id` (`ORD-000001`, ...), `order_date`, `ship_date`, `delivery_date` |
| Client et géographie (5) | `customer_id` (`CUST-00001`, ...), `customer_segment`, `country`, `state_province`, `city` |
| Vente (6) | `currency`, `channel`, `payment_method`, `category`, `order_amount`, `order_status` |

Des règles relient les colonnes entre elles. Le fichier propre n’y fait aucune exception :

- **Géographie (`US` 80 %, `CA` 20 %)** : `country` vaut `US` pour environ 80 % des clients et
  `CA` pour environ 20 %. Dans chaque pays, `state_province` suit le poids de la population, sur
  les 50 États américains plus `DC` (`CA`, `TX`, `FL` et `NY` dominent aux États-Unis, par
  exemple) et les 13 provinces et territoires du Canada (`ON` environ 39 %, `QC` environ 22 %,
  `BC` environ 14 %, `AB` environ 12 %). Chaque `state_province` choisit parmi ses villes
  principales selon le poids de leur population.
- **Devise** : `currency` vaut `USD` quand `country` vaut `US`, et `CAD` quand il vaut `CA`.
- **Segment de clientèle** : `customer_segment` vaut `Returning` (55 %), `New` (30 %) ou `VIP`
  (15 %).
- **Canal et paiement** : `channel` vaut `Web` (62 %) ou `Mobile App` (38 %). `Apple Pay`
  n’apparaît que sur les commandes `Mobile App` ; `Credit Card`, `Debit Card`, `PayPal` et
  `Gift Card` apparaissent sur les deux canaux.
- **Catégories et statut de la commande** : `category` a six valeurs (`Apparel`,
  `Home & Kitchen`, `Electronics`, `Beauty & Health`, `Sports & Outdoors`, `Books & Media`).
  `order_status` vaut `Delivered`, `Shipped`, `Returned` ou `Cancelled` : `Apparel` a un taux de
  retour plus élevé (14 %) et `Books & Media` un taux plus faible (2 %).
- **Dates** : `order_date` va de 2022 à la fin de septembre 2026 avec une croissance annuelle de
  25 %. Les commandes des cinq derniers jours avant la date de référence `2026-09-30`, ce jour
  compris, sont encore en transit : elles sont `Shipped`, ou `Cancelled` (4 %). Aucune commande
  plus ancienne n’est `Shipped`, donc ce statut est rare dans le fichier par défaut : environ
  0,4 % des commandes. `ship_date` est un jour après `order_date` et vide pour `Cancelled`.
  `delivery_date` est quatre jours après `ship_date` et vide pour `Cancelled` ou `Shipped`.
- **Montant de la commande** : `order_amount` est tiré entre 15 et 1 200 (tirage log-normal,
  médiane 65), multiplié selon `category` (`Electronics` 2,6, `Home & Kitchen` 1,3,
  `Sports & Outdoors` 1,2, `Apparel` 0,9, `Beauty & Health` 0,7, `Books & Media` 0,45) et selon
  le mois de `order_date` (1,25 en novembre, 1,35 en décembre, 0,9 en janvier, 0,85 en février).

Ce sont des enregistrements synthétiques. Rien n’y vient d’un vrai magasin.

## Choisir la période

Tabalyst 0.8.4 ou une version ultérieure place les commandes dans une année ou dans n’importe
quel intervalle de jours :

```console
tabalyst generate --example ecommerce --year 2024 -o 2024.csv
tabalyst generate --example ecommerce --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

`order_date` tombe dans la période, les deux jours compris. `ship_date` et `delivery_date` en
découlent et peuvent tomber après la fin de la période quand un `--as-of-date` plus tardif
observe les données une fois les commandes arrivées. La date de référence devient la fin de la
période sauf si vous donnez `--as-of-date`, donc les commandes passées dans les cinq derniers
jours sont encore `Shipped`, une part plus grande du fichier quand la période est courte. La
saisonnalité, la croissance et les défauts de `rule_breaks` tiennent sur toute période. Voir
[Choisir la période des données](index.md#choisir-la-période-des-données).

## Ajouter des défauts volontaires

Le profil d’anomalies `dirty_realistic` garde le fichier propre et écrit une copie altérée, un
journal des cellules modifiées et un résumé JSON :

```console
tabalyst generate --example ecommerce --rows 5000 -d ecom-dirty/ --anomaly-profile dirty_realistic
```

| Colonne | Défaut | Taux |
| --- | --- | ---: |
| `order_id` | Copié d’une autre ligne, ce qui crée des doublons | 0,5 % |
| `order_date` | Écrit jour en premier, `30-09-2026` | 2 % |
| `country` | Remplacé par `USA` (lignes `US`) ou `Canada` (lignes `CA`) | 4 % |
| `city` | Écrit en majuscules | 3 % |
| `city` | Une espace ajoutée à la fin | 3 % |
| `category` | Écrit en minuscules | 4 % |
| `payment_method` | Vidé | 2 % |
| `order_amount` | Écrit `$68.50`, avec un préfixe de devise | 2,5 % |
| `order_amount` | Écrit avec une virgule décimale | 1,5 % |
| `order_amount` | Vidé | 1 % |

## Enfreindre volontairement les règles

Le profil `rule_breaks` ne touche pas aux formats et enfreint les règles qui relient les
colonnes, chaque modification étant marquée par sa `class` dans `changes.csv` :

```console
tabalyst generate --example ecommerce -d ecom-rules/ --anomaly-profile rule_breaks
```

| Classe | Ce qui change | Taux |
| --- | --- | ---: |
| `delivery_before_order` | `delivery_date` mis à `2021-01-15` sur une commande `Delivered` | 1,5 % |
| `delivered_when_cancelled` | `delivery_date` mis à `2026-06-15` sur une commande `Cancelled` | 10 % |
| `currency_vs_country` | `currency` mis à `CAD` sur une commande `US` | 1 % |
| `state_vs_country` | `state_province` mis à `QC` sur une commande `US` | 1 % |
| `apple_pay_on_web` | `payment_method` mis à `Apple Pay` sur une commande `Web` | 1,5 % |
| `negative_amount` | Signe moins ajouté à `order_amount` sur une commande `Delivered` | 1 % |

## Étapes suivantes

- [Tabalyst Generate](index.md) explique les paquets et comment écrire votre propre profil
  d’anomalies.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
- [Générer des contacts CRM](crm.md), [Générer des offres d’ordinateurs](computer.md) et
  [Générer des clients d’assurance](insurance.md) décrivent les autres exemples.
