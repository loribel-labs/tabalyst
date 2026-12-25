---
title: "Recettes de Generate"
description: "Commandes tabalyst generate à copier et coller : premiers fichiers, taille, période, erreurs, langues, colonnes et paquets, avec leurs options."
---

Chaque recette est une commande que vous pouvez copier et lancer telle quelle, suivie du rôle de
chacune de ses parties. Lancez-la dans n’importe quel dossier : les fichiers y sont écrits.
Installez Tabalyst 0.8.4 ou une version ultérieure pour utiliser toutes les recettes de cette
page ; la plupart fonctionnent déjà avec 0.7.3. Pour la liste complète des options, voir
[CLI : tabalyst generate](../reference/cli/generate.md).

Deux options choisissent où vont les fichiers, et les recettes utilisent les deux :

- `-o FILE.csv` écrit un CSV principal sous le nom que vous lui donnez.
- `-d DIR` écrit dans un dossier et laisse Tabalyst nommer les fichiers.

Plusieurs recettes utilisent les mêmes noms. Tabalyst ne remplace jamais un fichier de lui-même :
pour les lancer l’une après l’autre dans le même dossier, changez le nom ou ajoutez
[`--force`](#relancer-et-maîtriser-les-fichiers-annexes).

## Créer votre premier fichier

Un CSV de 20 000 contacts commerciaux :

```console
tabalyst generate --example crm -o contacts.csv
```

- `--example crm` utilise l’exemple CRM fourni. Les autres sont `ecommerce`, `insurance` et
  `computer`.
- `-o contacts.csv` écrit le CSV sous ce nom.

Un CSV de commandes en ligne :

```console
tabalyst generate --example ecommerce -o orders.csv
```

Des offres d’ordinateurs, en anglais et en français, dans un dossier :

```console
tabalyst generate --example computer -d computers
```

- `-d computers` écrit `computers-en.csv` et `computers-fr.csv` dans le dossier `computers`.
  Computer écrit les deux langues par défaut avec `-d`.

Des clients d’assurance, dans un dossier :

```console
tabalyst generate --example insurance -d insurance
```

- Insurance demande `-d` : la commande écrit un CSV combiné et place les trois fichiers des
  succursales dans un dossier à côté.

## Choisir la taille et répéter un résultat

Un fichier plus petit :

```console
tabalyst generate --example crm --rows 1000 -o contacts.csv
```

- `--rows 1000` remplace le nombre de lignes de l’exemple. Pour l’assurance, c’est le total
  partagé entre les succursales.

Les mêmes données à chaque fois :

```console
tabalyst generate --example crm --rows 1000 --seed 42 -o contacts.csv
```

- `--seed 42` remplace la graine aléatoire de l’exemple. Les mêmes options et la même graine
  donnent le même CSV, donc vous pouvez régénérer un fichier pour un test.

Une autre graine donne d’autres lignes :

```console
tabalyst generate --example crm --rows 1000 --seed 43 -o contacts-b.csv
```

## Placer les données dans une période

Demande Tabalyst 0.8.4. Toutes les dates d’une année civile :

```console
tabalyst generate --example ecommerce --year 2024 -o orders-2024.csv
```

- `--year 2024` place la date principale de chaque ligne entre le 1er janvier et le 31 décembre 2024.

Une période exacte, les deux jours compris :

```console
tabalyst generate --example crm --start-date 2025-01-01 --end-date 2025-03-31 -o q1.csv
```

- `--start-date` est le premier jour et `--end-date` le dernier. Donnez les deux, et pas
  `--year` en plus.

Une période et le jour où les données sont observées :

```console
tabalyst generate --example ecommerce --year 2024 --as-of-date 2024-06-30 -o orders.csv
```

- `--as-of-date` est la date de référence des données, le « aujourd’hui » des statuts et des
  âges. Avec une période, c’est la fin de la période sauf si vous la réglez.

Computer refuse `--year`, `--start-date` et `--end-date` : ses dates de sortie viennent du
catalogue. Réglez plutôt la date de référence :

```console
tabalyst generate --example computer --as-of-date 2025-06-30 -o pcs.csv
```

Voir [Choisir la période des données](index.md#choisir-la-période-des-données) pour ce que change
une période courte.

## Ajouter des erreurs aux données

Une copie sale pour des exercices de nettoyage :

```console
tabalyst generate --example crm --anomaly-profile dirty_realistic -o dirty.csv
```

- `--anomaly-profile dirty_realistic` injecte dans le CSV des erreurs comme des fautes de
  frappe, des vides et des formats incohérents.
- Le fichier principal `dirty.csv` contient les erreurs. Le dossier `dirty/` à côté contient
  l’original propre, la liste de toutes les cellules modifiées et un résumé :

```text
.
├── dirty.csv
└── dirty/
    ├── crm-contacts.csv
    ├── dirty.changes.csv
    └── dirty.summary.json
```

La même chose, dans un dossier :

```console
tabalyst generate --example ecommerce --anomaly-profile dirty_realistic -d out
```

- Avec `-d`, Tabalyst nomme les fichiers d’après l’exemple et le profil, par exemple
  `ecommerce-orders.dirty_realistic.csv`.

Enfreindre les règles métier plutôt que les formats :

```console
tabalyst generate --example ecommerce --anomaly-profile rule_breaks -d out
```

- `rule_breaks` est disponible pour tous les exemples. Il produit des valeurs bien formées mais
  impossibles, comme une date de livraison avant la date de commande.

Voir quels profils propose un exemple :

```console
tabalyst generate --example insurance --list-profiles
```

- `--list-profiles` n’écrit rien. Sans `--example`, l’option liste les profils de tous les
  exemples fournis. Avec un nom de profil inconnu, la commande liste les noms valides.

Plusieurs variantes en une exécution :

```console
tabalyst generate --example computer --anomaly-profile dirty_realistic,dirty_stress -d out
```

- Séparez les noms par une virgule, sans espace. Chaque profil donne son propre CSV altéré et
  son propre dossier. Les lignes ne sont générées qu’une fois, donc chaque dossier contient le
  même original propre. Plusieurs profils demandent `-d`.

Un profil construit pour un banc d’essai :

```console
tabalyst generate --example insurance --rows 10000 --anomaly-profile format_vs_business -d out
```

- Les profils à scénarios d’Insurance écrivent aussi leur vérité de référence (`truth.csv`,
  `rules.json`, `metrics.json`, `manifest.json`) dans le dossier.
- Certains profils demandent un nombre minimal de lignes : 100 000 pour `rare_events`, 10 000
  pour les autres profils à scénarios. En dessous, la commande s’arrête et nomme le profil, le
  minimum et les lignes que vous avez demandées. Voir
  [Fichiers de vérité de référence de l’assurance](insurance-ground-truth.md) et
  [Événements rares de l’assurance](insurance-rare-events.md).

## Choisir la langue, le marché et les colonnes de Computer

Seulement le français, dans un fichier :

```console
tabalyst generate --example computer --locales fr -o pcs-fr.csv
```

- `--locales fr` génère en français. Avec `-o`, Computer écrit en anglais sauf si vous demandez
  le français. Les deux langues ensemble (`en,fr`) demandent `-d`.

Le marché américain, en dollars américains :

```console
tabalyst generate --example computer --market us -d computers
```

- `--market us` règle le marché des offres. La valeur par défaut est `ca`, en dollars canadiens.

Plus de colonnes :

```console
tabalyst generate --example computer --output-profile extended -d computers
```

- `--output-profile` choisit les colonnes : `compact` (40, par défaut), `standard` (70) ou
  `extended` (111). Chaque profil contient le précédent.

Seulement des offres de jeu :

```console
tabalyst generate --example computer --generation-profile gaming -o pcs.csv
```

- `--generation-profile` oriente les produits que choisit le catalogue. Les valeurs sont
  `balanced` (par défaut), `consumer`, `business`, `gaming`, `creator`, `workstation`,
  `enterprise`, `mixed` et `portable_only`.

Des valeurs avec leurs unités, comme `32 GB` :

```console
tabalyst generate --example computer --unit-style localized -o pcs.csv
```

- `--unit-style localized` écrit les mesures avec leurs unités. La valeur par défaut, `numeric`,
  écrit des nombres simples.

Des unités sur deux colonnes seulement :

```console
tabalyst generate --example computer --unit-columns memory_gb,display_size_in -o pcs.csv
```

- `--unit-columns` liste les colonnes de mesures à écrire avec des unités, séparées par des
  virgules. L’option implique `localized`, et les colonnes doivent être dans le profil de sortie
  choisi.

Un gros fichier, avec plusieurs processus :

```console
tabalyst generate --example computer --rows 200000 --workers 4 -d computers
```

- `--workers 4` génère les lignes dans 4 processus. Par défaut, 5 000 lignes ou plus utilisent
  un processus par processeur libre, 6 au plus. `--workers 1` en utilise un seul. Les fichiers
  sont les mêmes quel que soit le nombre, donc une graine donne toujours les mêmes données.

Tout dans un fichier de demande :

```console
tabalyst generate --example computer --request request.json -d computers
```

- `--request` lit les options dans un objet JSON. Une option de la ligne de commande l’emporte
  sur le fichier.

```json
{
  "rows": 5000,
  "seed": 7,
  "generation_profile": "gaming",
  "output_profile": "standard",
  "locales": ["fr"]
}
```

Les membres que le fichier accepte sont `rows`, `seed`, `as_of_date`, `generation_profile`,
`output_profile`, `market`, `locales`, `unit_style`, `unit_columns`, `anomaly_profile` et
`metadata`. Voir [Générer des offres d’ordinateurs](computer.md).

## Choisir la langue et les tables d’Insurance

Des en-têtes et des valeurs en français :

```console
tabalyst generate --example insurance --locales fr -d insurance
```

- Insurance écrit en anglais par défaut. `--locales fr` écrit des en-têtes, des valeurs et des
  données démographiques en français. `--english` est un ancien alias de `--locales en`.

L’anglais et le français côte à côte :

```console
tabalyst generate --example insurance --locales en,fr -d insurance
```

- Chaque langue est un ensemble à part : `insurance-combined-en.csv` et
  `insurance-combined-fr.csv`, chacun avec son dossier.

Plus de colonnes :

```console
tabalyst generate --example insurance --output-profile extended -d insurance
```

- `--output-profile` vaut `default` (33 colonnes dans les succursales), `extended` (43) ou
  `complete` (50). Les profils `flattened`, `flattened-extended` et `flattened-complete`
  aplatissent le fichier combiné de la même façon.

Quatre tables liées au lieu d’un fichier plat :

```console
tabalyst generate --example insurance --relational -d insurance
```

- `--relational` écrit `customers.csv`, `contracts.csv`, `claims.csv` et `payments.csv`
  (`clients`, `contrats`, `reclamations` et `paiements` en français). Leur vérité de référence
  va dans le dossier `insurance-relational/`.

Des contrats triés par date :

```console
tabalyst generate --example insurance --row-order chronological -d insurance
```

- `--row-order` vaut `default`, `branch`, `chronological`, `agency` ou `shuffled`. Utilisez
  `shuffled` pour tester un outil qui ne doit pas dépendre de l’ordre.

## Utiliser votre propre paquet

Vérifier un paquet sans rien écrire :

```console
tabalyst generate my-package/ --validate-only
```

- `--validate-only` vérifie le paquet et n’écrit rien. La commande affiche
  `Valid Generate package.` ou l’erreur. L’option fonctionne aussi avec `--example`.

Générer à partir du paquet :

```console
tabalyst generate my-package/ --rows 500 -d out
```

- Le premier argument est le dossier du paquet ou son `dataset.yaml`. Utilisez-le à la place de
  `--example` ; l’un ou l’autre, pas les deux. Les options des autres recettes fonctionnent avec
  lui, sauf celles marquées Computer ou Insurance.

## Relancer, et maîtriser les fichiers annexes

Remplacer des fichiers qui existent déjà :

```console
tabalyst generate --example crm -o contacts.csv --force
```

- Sans `--force`, un fichier existant arrête la commande avant toute écriture :
  `Generate output already exists. Use --force to replace it`.
- `-f` est la forme courte.

Écrire les métadonnées de génération d’une exécution simple :

```console
tabalyst generate --example crm -o contacts.csv --metadata
```

- `--metadata` consigne le paquet, les options, la graine et les versions dans un fichier du
  dossier `contacts/`. Sinon, une exécution simple n’écrit que le CSV.

Ne jamais écrire les métadonnées :

```console
tabalyst generate --example crm --anomaly-profile dirty_realistic -d out --no-metadata
```

- `--no-metadata` ne retire que les métadonnées. Le journal des modifications, le résumé et
  l’original propre restent. L’option ne peut pas être combinée avec `--metadata`. Voir
  [Métadonnées de génération](outputs.md#métadonnées-de-génération).

Une sortie discrète pour un script ou un journal :

```console
tabalyst generate --example computer --rows 100000 -o pcs.csv --no-progress
```

- `--no-progress` cache la ligne de progression. Elle est de toute façon cachée hors d’un
  terminal. La ligne finale avec les lignes, la durée et les cellules modifiées est toujours
  affichée.

## Où vont les fichiers

Toutes les recettes suivent la même disposition : le CSV principal au premier niveau, et tout le
reste dans un dossier qui porte son nom. Voir
[Fichiers et dossiers de sortie de Generate](outputs.md) pour la disposition de chaque exemple.
