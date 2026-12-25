---
title: "Générer des offres d’ordinateurs"
description: "Comment créer des offres d’ordinateurs synthétiques en anglais et en français, choisir leurs colonnes, leur catalogue, leur marché et leurs unités, écrire un CSV avec erreurs, et quels défauts ses profils d’anomalies injectent."
---

L’exemple Computer crée des offres d’ordinateurs à vendre : portables, ordinateurs de bureau,
mini PC, tout-en-un, ordinateurs monocartes et serveurs, chacun avec ses composants, son prix,
son stock et ses avis.

```console
tabalyst generate --example computer --rows 10000 -d computer-output/
```

```text
Created: computer-output/computers-en.csv
Created: computer-output/computers-fr.csv
10,000 rows in 3.5s (2,864 rows/s, 3 processes)
```

`computers-en.csv` et `computers-fr.csv` décrivent les mêmes 10 000 offres : seuls les libellés
changent (`Laptop` et `Ordinateur portable`, `Black` et `Noir`). Depuis Tabalyst 0.8.4, une
exécution sans erreurs n’écrit que les fichiers CSV. `--metadata` ajoute
`computers-en/computers.meta.json` et `computers-fr/computers.meta.json`, qui consignent la
demande, la version de Tabalyst et l’empreinte SHA-256 de chaque fichier de ressources utilisé,
pour que chaque fichier puisse être reproduit seul. Avec un profil d’anomalies, les mêmes
métadonnées vont dans le résumé de chaque profil (voir
[Fichiers et dossiers de sortie de Generate](outputs.md)). La valeur par défaut est de 10
lignes ; `--rows` et `--seed` changent le nombre et les données. La même graine donne les mêmes
fichiers. Les durées viennent d’une seule machine et ne sont pas une promesse.

## Un fichier, avec ou sans erreurs

`-o` écrit un seul CSV, en anglais sauf si vous demandez le français avec `--locales fr`. Avec
un profil d’anomalies, le fichier contient les erreurs, et un dossier qui porte son nom contient
l’original propre, le fichier `.changes.csv` qui liste toutes les cellules modifiées et le
résumé :

```console
tabalyst generate --example computer --rows 30000 -o pcs.csv --anomaly-profile dirty_realistic
```

```text
Created: pcs.csv
Other files: pcs/ (3 files)
30,000 rows in 9.1s (3,286 rows/s, 3 processes), 8,506 cells changed: generating rows 7.9s, injecting errors 1.2s
```

Le dossier `pcs/` contient `computers-en.csv` (l’original propre), `pcs.changes.csv` et
`pcs.summary.json`. Avant Tabalyst 0.8.4, `-o` écrivait `pcs.changes.csv` à côté de `pcs.csv`,
sans copie propre ni résumé. `--locales en`, `--locales fr` ou `--locales en,fr` choisit les
langues ; avec `-d`, les deux sont écrites sauf si vous en choisissez une.

## Colonnes, catalogue et marché

| Option | Ce qu’elle choisit |
| --- | --- |
| `--output-profile` | Les colonnes : `compact` (40, par défaut), `standard` (70) ou `extended` (111). |
| `--generation-profile` | La sorte de produits que favorise le catalogue : `balanced` (par défaut), `consumer`, `business`, `gaming`, `creator`, `workstation`, `enterprise`, `mixed` ou `portable_only`. |
| `--market` | Le marché des offres : `ca` (dollars canadiens, par défaut) ou `us` (dollars américains). |
| `--unit-style` | `numeric` (nombres simples, par défaut) ou `localized` (`64 GB` en anglais, `64 Go` en français). |
| `--unit-columns` | Les colonnes de mesures écrites avec des unités, par exemple `memory_gb,display_size_in` ; l’option implique `localized`. |

Les trois profils s’emboîtent : `standard` a toutes les colonnes de `compact`, et `extended`
toutes celles de `standard`. Les valeurs de texte qui nomment quelque chose (catégories, types
de vendeurs, entrepôts, disponibilité, promotions) sont traduites dans le fichier français ; les
codes techniques comme `wifi_7` ou `tpm_2_0` sont les mêmes dans les deux langues.

### Profil compact : 40 colonnes

| Groupe | Colonnes |
| --- | --- |
| Identité (2) | `product_id`, `sku` |
| Catalogue (8) | `brand`, `product_family`, `model`, `generation`, `model_year`, `computer_type`, `form_factor`, `product_segment` |
| Processeur (5) | `cpu_brand`, `cpu_family`, `cpu_model`, `cpu_cores`, `cpu_threads` |
| Graphisme (5) | `gpu_brand`, `gpu_family`, `gpu_model`, `gpu_type`, `gpu_vram_gb` |
| Mémoire et stockage (4) | `memory_type`, `memory_gb`, `storage_type`, `storage_gb` |
| Écran (4) | `display_size_in`, `display_type`, `display_resolution`, `display_refresh_rate_hz` |
| Système (3) | `operating_system`, `color`, `weight_kg` |
| Offre (9) | `currency`, `list_price`, `current_price`, `stock_quantity`, `stock_status`, `release_date`, `rating`, `review_count`, `market` |

`product_id` est unique dans un fichier. `sku` identifie une configuration (les composants, la
couleur, le système d’exploitation et le marché), donc les lignes de même configuration le
partagent.

### Profil standard : 70 colonnes, 30 de plus

| Groupe | Colonne | Contenu |
| --- | --- | --- |
| Produit | `mpn` | Référence du fabricant : `MPN-` et une empreinte. Comme `sku`, elle identifie une configuration. |
| Produit | `product_category` | L’une de 7 catégories : portables, ordinateurs de bureau, mini PC, tout-en-un, stations de travail, ordinateurs monocartes, serveurs. |
| Produit | `product_subcategory` | L’une de 17, comme portable grand public, portable de jeu, portable professionnel, PC de petit format. |
| Processeur | `cpu_architecture` | `x86_64` ou `arm64`. |
| Processeur | `cpu_max_clock_ghz` | Fréquence maximale, de 2,4 à 5,6 GHz. |
| Processeur | `npu_tops` | Puissance de l’accélérateur d’IA en TOPS ; 0 s’il n’y en a pas. |
| Processeur | `ai_pc_class` | `npu_capable` à partir de 40 TOPS, sinon `none`. |
| Système | `os_family` | `windows`, `macos`, `linux` ou `none`. |
| Système | `keyboard_layout` | `ca_multilingual` pour le marché `ca`, `us_english` pour `us`. |
| Système | `language` | `en_fr` pour le marché `ca`, `en` pour `us`. |
| Écran | `display_brightness_nits` | Luminosité, de 250 à 1 000 nits. Vide sans écran intégré. |
| Écran | `display_touch` | `true` ou `false` ; les écrans tactiles sont rares. |
| Écran | `display_finish` | `matte` ou `glossy`. Vide sans écran intégré. |
| Connectivité | `wifi_standard` | `wifi_5`, `wifi_6e`, `wifi_7` ou `wifi_none`. |
| Connectivité | `bluetooth_version` | `5.0`, `5.3`, `5.4` ou `none`. |
| Connectivité | `ethernet_speed` | `1_gbps`, `2.5_gbps`, `10_gbps`, `25_gbps` ou `none`. |
| Ports | `usb_a_ports`, `usb_c_ports`, `hdmi_ports` | Nombre de ports de chaque sorte. |
| Alimentation | `battery_wh` | Capacité de la batterie, de 48 à 100 Wh. Seuls les portables en ont une ; vide sinon. |
| Alimentation | `power_adapter_w` | Puissance de l’adaptateur ou du bloc d’alimentation, de 27 à 1 600 W. |
| Châssis | `chassis_material` | `aluminum`, `steel`, `magnesium_alloy`, `aluminum_plastic`, `steel_plastic` et quelques autres. |
| Caméra et sécurité | `camera_type` | `none`, `1080p`, `1080p_ir` ou `1440p_ir`. |
| Caméra et sécurité | `biometric_type` | `none`, `fingerprint`, `face_recognition` ou une combinaison. |
| Offre | `discount_percent` | 0, 5, 10 ou 15 : la remise qui fait passer de `list_price` à `current_price`. |
| Offre | `price_tier` | `entry` sous un prix de liste de 1 500 (1 125 en dollars américains), sinon `premium`. |
| Offre | `condition` | Toujours `new`. |
| Offre | `warranty_period` | `12_months`, `24_months` ou `36_months`. |
| Cycle de vie | `product_age_months` | Mois entre `release_date` et la date de référence. |
| Cycle de vie | `product_lifecycle_status` | `current` avant 24 mois, `mature` ensuite. |

### Profil étendu : 111 colonnes, 41 de plus

| Groupe | Colonne | Contenu |
| --- | --- | --- |
| Écran | `display_aspect_ratio` | `16:10`, `16:9` ou `3:2`. Vide sans écran intégré. |
| Écran | `display_hdr` | `none`, `hdr10`, `displayhdr_400`, `displayhdr_1000` ou `true_black_500`. Vide sans écran intégré. |
| Écran | `display_color_gamut` | `srgb_62`, `srgb_100` ou `dci_p3_100`. Vide sans écran intégré. |
| Processeur | `npu_brand`, `npu_family` | Le fabricant (Intel, AMD, Apple) et la famille de l’accélérateur d’IA, comme `intel_ai_boost`. Vides s’il n’y en a pas. |
| Processeur | `copilot_plus_pc` | `true` à partir de 40 TOPS d’accélérateur d’IA, sinon `false`. |
| Connectivité | `cellular_type` | `none` ou `5g`. Seuls les portables peuvent avoir `5g`. |
| Connectivité | `docking_support` | `none`, `usb_c`, `thunderbolt` ou `thunderbolt_4`. |
| Connectivité | `ethernet_port` | `true` quand `ethernet_speed` n’est pas `none`. |
| Ports | `thunderbolt_ports`, `displayport_ports` | Nombre de ports de chaque sorte. |
| Ports | `card_reader_type` | `none`, `sd`, `sdxc`, `sd_uhsii`, `microsd` ou `nano_sim`. |
| Emplacements | `memory_slots_total`, `memory_slots_used` | Emplacements de mémoire ; ceux qui sont utilisés ne dépassent jamais le total. |
| Emplacements | `m2_slots_total`, `m2_slots_used` | Emplacements de stockage M.2, avec la même règle. |
| Emplacements | `upgradeability_level` | `none`, `low`, `medium`, `high` ou `very_high`. |
| Dimensions | `width_mm`, `depth_mm`, `height_mm` | Taille de la machine, de 85 à 615, de 56 à 720 et de 9 à 470 mm. |
| Châssis | `chassis_finish` | La finition. Dans le catalogue actuel, elle prend les mêmes valeurs que `chassis_material`. |
| Audio et saisie | `microphone_type` | `none`, `dual_array`, `triple_array` ou `quad_array`. |
| Audio et saisie | `speaker_configuration` | `none`, `internal_mono`, `stereo`, `quad_speaker` ou `six_speaker`. |
| Audio et saisie | `keyboard_type` | L’une de 8 valeurs, comme `backlit_chiclet`, `backlit_gaming`, `external_keyboard`, `wireless_keyboard` ou `none`. |
| Sécurité | `trusted_platform` | `tpm_2_0`, `apple_secure_enclave` ou `none`. |
| Promotion | `promotion_type` | Aucune promotion, remise en pourcentage, promotion saisonnière ou liquidation. Il n’y en a aucune quand `discount_percent` vaut 0. |
| Promotion | `promotion_status` | Active quand il y a une remise (`Active` dans le fichier anglais), sinon aucune promotion. |
| Historique des prix | `lowest_price_30d`, `highest_price_30d`, `average_price_30d` | Calculés à partir d’un court historique synthétique : le prix actuel et jusqu’à deux prix précédents, égaux au prix de liste avec une remise de 0 à 15 %. |
| Historique des prix | `price_change_30d_percent` | Variation du prix actuel par rapport au dernier prix précédent de cet historique, en pourcentage. |
| Cycle de vie | `product_generation` | `current` moins de 12 mois après la sortie, `previous` moins de 36, `legacy` ensuite. |
| Ventes | `popularity_level` | `high` à partir de 100 unités vendues en 30 jours, `medium` à partir de 30, sinon `low`. |
| Ventes | `units_sold_30d` | Unités vendues en 30 jours : de 0 à 5 en rupture de stock, sinon environ un tiers de `review_count` plus 0 à 60. |
| Ventes | `sales_rank` | Rang tiré des unités vendues ; plus il y a d’unités, meilleur (plus bas) est le rang. |
| Ventes | `conversion_rate` | Part des visites qui finissent par un achat, de 0,005 à 0,15 ; 0,005 en rupture de stock. |
| Ventes | `return_rate` | Part des unités retournées, environ de 0,06 à 0,11 ; meilleure est la note, plus elle est basse. |
| Distribution | `seller`, `seller_type` | Un vendeur du marché et sa sorte (détaillant, distributeur, reconditionneur, revendeur agréé, vendeur de place de marché, fabricant). La boutique d’un fabricant ne vend que sa marque. |
| Distribution | `warehouse` | Un entrepôt du marché, comme Canada Est, Centre ou Ouest. |
| Distribution | `shipping_availability` | Non disponible en rupture de stock, disponibilité limitée sous 5 unités, sinon disponible (`Unavailable`, `Limited availability` et `Available` en anglais). |

Les valeurs suivent des règles de cohérence, pas des estimations du marché :

- Chaque offre prend ses composants dans un catalogue de marques, de familles, de modèles et de
  générations, et un modèle n’a que les processeurs, les cartes graphiques, la mémoire, le
  stockage, les écrans et les systèmes d’exploitation que le catalogue liste pour lui.
- Une carte graphique dédiée a de la mémoire et une carte intégrée n’en a pas, et un processeur
  n’a jamais moins de threads que de cœurs.
- `current_price` ne dépasse jamais `list_price`. Les prix sont calculés à partir de la
  configuration (plus de mémoire, de stockage, de cœurs ou de mémoire graphique coûte plus cher)
  et d’une remise de 0, 5, 10 ou 15 % ; ce ne sont pas de vrais prix.
- `stock_status` vaut `out_of_stock` exactement quand `stock_quantity` vaut 0.
- `release_date` tombe dans l’année du modèle et jamais après la date de référence
  (`--as-of-date`, le 30 septembre 2026 par défaut).
- `rating` est vide quand `review_count` vaut 0. Les avis viennent avec le temps : un produit
  reçoit au plus un avis tous les deux jours depuis sa sortie, et environ 30 % des produits
  sortis il y a moins d’un an n’en ont encore aucun, donc leur `rating` est vide, contre presque
  aucun des plus anciens.

Beaucoup de lignes partagent un modèle, puisque le catalogue est fini : un grand fichier répète
des configurations, chaque ligne avec son propre `product_id`, son stock et ses avis, tandis que
`sku` et `mpn` se répètent avec la configuration.

## Ajouter des défauts volontaires

Computer a cinq profils d’anomalies. Ils gardent le fichier propre et écrivent une copie
altérée, un journal des modifications et un résumé, avec `-d` comme avec `-o`.

| Profil | Effet |
| --- | --- |
| `dirty_realistic` | Quelques défauts sur quelques pour cent des lignes (tableau ci-dessous). |
| `dirty_stress` | Les mêmes sortes de défauts sur une plus grande part des lignes. |
| `unit_variants` | Seulement les unités : `16` devient `16 GB` dans certaines cellules de mémoire, de stockage et de mémoire graphique. |
| `unit_variants_extended` | La même chose pour 14 colonnes de mesures (taille d’écran, fréquence de rafraîchissement, batterie, poids, dimensions et autres). Demande `--output-profile extended`. |
| `rule_breaks` | Aucun défaut de format : il enfreint volontairement les règles entre colonnes (tableau plus bas). |

`dirty_realistic` et `dirty_stress` modifient les mêmes colonnes :

| Colonne | Défaut | `dirty_realistic` | `dirty_stress` |
| --- | --- | ---: | ---: |
| `memory_gb` | Vidé | 2,5 % | 12 % |
| `cpu_model` | Vidé | 1,5 % | 8 % |
| `release_date` | Écrit avec des barres obliques | 2 % | 10 % |
| `current_price` | Remplacé par `N/A` | 1 % | 6 % |
| `stock_status` | Mal orthographié `in_stok` | 1,5 % | 8 % |
| `gpu_vram_gb` | Mis à `0` sur une carte graphique dédiée | 4 % | 18 % |
| `stock_quantity` | Mis à `0` sur une offre en stock | 3 % | 15 % |
| `memory_gb` | Suivi de `GB` (`16 GB`) | 8 % | 15 % |
| `storage_gb` | Suivi de `GB` | 5 % | 10 % |
| `gpu_vram_gb` | Suivi de `GB` | 3 % | 6 % |

Les deux dernières colonnes sont la part des lignes sur laquelle chaque défaut est demandé. Un
défaut avec une condition (une carte graphique dédiée, une offre en stock) n’est appliqué qu’aux
lignes qui la remplissent, et le résumé compte les autres comme sautées. Comme un
`stock_quantity` à `0` alors que le statut dit `in_stock` contredit la règle ci-dessus, de
telles offres sont de vrais défauts qu’un profil du fichier devrait trouver.

Un nom de profil inconnu arrête la commande avec la liste des noms disponibles. Pour obtenir
plusieurs niveaux à la fois, nommez plusieurs profils avec `-d` : les lignes sont générées une
seule fois et chaque profil fait sa propre variante.

```console
tabalyst generate --example computer --rows 30000 -d out/ --locales en --anomaly-profile dirty_realistic,dirty_stress
```

### Enfreindre volontairement les règles

`rule_breaks` enfreint les règles listées ci-dessus, pour qu’une analyse entre colonnes puisse
être mesurée face à des exceptions connues. Chaque modification porte sa `class` dans la
dernière colonne du journal. Le profil utilise les colonnes du profil `compact`, donc il
fonctionne avec tous les profils de sortie :

```console
tabalyst generate --example computer --rows 30000 -d out/ --anomaly-profile rule_breaks
```

| Classe | Ce qui change | Lignes modifiées sur 30 000 |
| --- | --- | ---: |
| `current_above_list` | `current_price` et `list_price` échangés, donc le prix actuel dépasse le prix de liste | 75 |
| `threads_below_cores` | `cpu_cores` et `cpu_threads` échangés, donc il y a moins de threads que de cœurs | 39 |
| `vram_vs_gpu_type` | `gpu_vram_gb` mis à `8` sur une carte graphique intégrée | 93 |
| `stock_status_vs_quantity` | `stock_status` mis à `out_of_stock` alors qu’il y a du stock | 117 |
| `release_after_as_of` | `release_date` mis 258 jours après la date de référence (`2027-06-15` avec le `2026-09-30` du paquet), donc après elle et après l’année du modèle | 90 |
| `rating_without_reviews` | `review_count` mis à `0` sur un produit noté | 120 |
| `display_without_size` | `display_type` mis à `ips` sur une machine sans écran intégré | 64 |

Un échange ne change pas la ligne quand les deux cellules sont égales, comme pour une offre sans
remise, et une règle ne s’applique qu’aux lignes qu’elle vise, donc le résumé donne le nombre de
lignes modifiées de chaque opération. Les fichiers anglais et français changent les mêmes
lignes.

## Pas d’option de période

Computer n’accepte pas `--year`, `--start-date` ni `--end-date` : la commande s’arrête avec
`GENERATION_PERIOD`. La date de sortie d’une offre vient de l’année du modèle dans une vraie
entrée du catalogue, donc une période ne pourrait pas déplacer une date, seulement retirer les
modèles qui sont en dehors. C’est un filtre sur le catalogue, qui n’est pas réalisé, et le refus
est une limite du catalogue, pas une anomalie. Utilisez `--as-of-date` pour régler le jour où
les données sont observées. Voir
[Choisir la période des données](index.md#choisir-la-période-des-données).

## Gros fichiers

À partir de 5 000 lignes, Computer génère les lignes dans plusieurs processus, un par processeur
libre et 6 au plus. `--workers N` règle leur nombre, et `--workers 1` garde un seul processus.
Les fichiers sont les mêmes quel que soit le nombre, donc une graine donne toujours les mêmes
données. Sur une machine à quatre processeurs, 1 000 000 d’offres avec un profil d’anomalies ont
pris environ trois minutes avec trois processus.

Dans un terminal, la commande montre sa progression sur une ligne avec le temps restant ;
`--no-progress` la cache. Elle finit toujours par une ligne qui donne les lignes, la durée
totale, le débit, les cellules modifiées et la répartition du temps.

## Étapes suivantes

- [Tabalyst Generate](index.md) explique les paquets et comment écrire votre propre profil
  d’anomalies.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
- [Générer des contacts CRM](crm.md), [Générer des commandes en ligne](ecommerce.md) et
  [Générer des clients d’assurance](insurance.md) décrivent les autres exemples.
