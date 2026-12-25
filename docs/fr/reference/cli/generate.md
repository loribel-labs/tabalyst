---
title: "CLI : tabalyst generate"
description: "Les entrées, les sorties et les options de la commande tabalyst generate."
---

`tabalyst generate` valide un paquet Generate et écrit des données CSV synthétiques. La commande
existe depuis Tabalyst 0.6.2 ; les paquets, `--example computer` et les options marquées
Computer demandent 0.7.0 ou une version ultérieure. `-o` et `--locales en` ou `fr` pour
Computer, plusieurs noms dans `--anomaly-profile`, `--workers`, `--no-progress` et l’affichage
de la progression et des durées demandent 0.7.3 ou une version ultérieure. La disposition des
sorties (fichiers principaux au premier niveau, les autres dans un dossier à côté de chacun),
`--metadata` et `--no-metadata` demandent 0.8.4 ou une version ultérieure. Voir
[Tabalyst Generate](../../generate/index.md) pour une présentation,
[Fichiers et dossiers de sortie de Generate](../../generate/outputs.md) pour la disposition, et
[Recettes de Generate](../../generate/recipes.md) pour des commandes à copier.

Générer à partir d’un paquet :

```console
tabalyst generate PACKAGE (-o FILE.csv | -d DIR) [options]
```

Générer à partir d’un exemple fourni :

```console
tabalyst generate --example NAME (-o FILE.csv | -d DIR) [options]
```

Valider sans rien écrire :

```console
tabalyst generate (PACKAGE | --example NAME) --validate-only
```

Lister les profils d’anomalies :

```console
tabalyst generate [PACKAGE | --example NAME] --list-profiles
```

Donnez exactement une source : le dossier d’un paquet ou son `dataset.yaml`, ou `--example crm`,
`--example ecommerce`, `--example insurance` ou `--example computer`. Exactement une destination
est obligatoire, sauf avec `--validate-only` et `--list-profiles`. Un fichier YAML
`definition_version: 1` arrête la commande avec `PACKAGE_FORMAT`.

| Option | Signification |
| --- | --- |
| `--example NAME` | Utiliser l’exemple fourni `crm`, `ecommerce`, `insurance` ou `computer`. |
| `-o`, `--output FILE` | Écrire le CSV principal dans `FILE` ; les autres fichiers vont dans le dossier `FILE` sans `.csv`. Une seule langue (Computer : l’anglais sauf avec `--locales fr`), un seul profil d’anomalies, un paquet à un seul jeu de données (Computer, CRM, commerce en ligne). Avec `--anomaly-profile`, le CSV contient les erreurs et le dossier contient l’original propre, `FILE.changes.csv` et `FILE.summary.json`. |
| `-d`, `--output-dir DIR` | Écrire les fichiers CSV principaux dans un dossier, et les autres fichiers de chacun dans un dossier qui porte son nom. |
| `--rows N` | Remplacer le nombre de lignes générées ; pour l’assurance, répartir le total combiné entre les succursales. |
| `--seed INTEGER` | Remplacer la graine aléatoire de départ. |
| `--year YYYY` | Placer la date principale de chaque ligne dans cette année civile, du 1er janvier au 31 décembre. Pas pour Computer, qui la refuse. Demande 0.8.4 ou une version ultérieure. |
| `--start-date YYYY-MM-DD` | Premier jour de la période, compris. Va avec `--end-date`. Pas pour Computer. |
| `--end-date YYYY-MM-DD` | Dernier jour de la période, compris, pas avant `--start-date`. Va avec `--start-date`. Pas pour Computer. |
| `--as-of-date YYYY-MM-DD` | Remplacer la date de référence. Avec une période, la valeur par défaut est la fin de la période. |
| `--anomaly-profile NAME` | Produire la variante avec anomalies choisie, le journal des cellules modifiées et le résumé (avec `-d`). Disponible dans tous les paquets (Computer, CRM, Insurance). Donnez plusieurs noms séparés par des virgules (`--anomaly-profile a,b`) pour obtenir une variante de chacun (avec `-d`). Un nom inconnu liste ceux qui sont disponibles. |
| `--list-profiles` | Lister les profils d’anomalies disponibles pour le paquet, ou pour tous les exemples fournis quand l’option est utilisée sans paquet. |
| `--request FILE` | Computer : lire `rows`, `seed`, `as_of_date`, `generation_profile`, `output_profile`, `market`, `locales`, `unit_style`, `unit_columns`, `anomaly_profile` et `metadata` (`true`, `false` ou `null`) dans un objet JSON. Les options explicites l’emportent. |
| `--generation-profile NAME` | Computer : orienter la sélection du catalogue. |
| `--output-profile NAME` | Choisir les colonnes écrites. Computer : `compact`, `standard`, `extended`. Insurance : `default` (33 colonnes dans les succursales, 34 dans le combiné), `extended` (43 colonnes dans les succursales, 44 dans le combiné), `complete` (50 colonnes dans les succursales, 51 dans le combiné), ou les profils aplatis (`flattened`, `flattened-extended`, `flattened-complete`). |
| `--relational` | Insurance : générer 4 tables relationnelles (`customers.csv`, `contracts.csv`, `claims.csv`, `payments.csv` en anglais ; `clients.csv`, `contrats.csv`, `reclamations.csv`, `paiements.csv` en français) avec leur vérité de référence complète. |
| `--row-order NAME` | Insurance : choisir l’ordre des contrats (`default`, `branch`, `chronological`, `agency`, `shuffled`). |
| `--english` | Insurance : alias de `--locales en`, gardé par compatibilité. |
| `--market ca\|us` | Computer : le marché des offres. |
| `--locales en\|fr\|en,fr` | Langues à générer. Insurance : `en` par défaut (`insurance-main.csv`), avec `fr` (`insurance-main.csv` avec des en-têtes et des valeurs en français) ou `en,fr` (`insurance-main-en.csv`, `insurance-main-fr.csv`). Computer : `en,fr` par défaut avec `-d`, `en` avec `-o`. |
| `--unit-style numeric\|localized` | Computer : nombres simples ou valeurs avec unités. |
| `--unit-columns A,B` | Computer : les colonnes de mesures à écrire avec des unités ; implique `localized`. |
| `--validate-only` | Valider le paquet et ne rien écrire. |
| `-f`, `--force` | Remplacer les fichiers générés qui existent déjà, et supprimer un fichier de métadonnées d’une exécution précédente du même paquet que cette exécution n’écrit plus. |
| `--metadata` | Écrire les métadonnées de génération même quand le jeu de données serait sinon un CSV seul. |
| `--no-metadata` | Ne pas écrire les métadonnées de génération facultatives. Ne peut pas être combiné avec `--metadata`. Sans l’un ni l’autre, les métadonnées ne sont écrites que si le jeu de données a de toute façon un dossier d’autres fichiers. |
| `--no-progress` | Cacher la ligne de progression. Elle est aussi cachée hors d’un terminal. |
| `--workers N` | Computer : processus qui génèrent les lignes ; 1 en utilise un seul. Par défaut, 5 000 lignes ou plus en utilisent un par processeur libre, 6 au plus. |

Dans un terminal, la commande montre sa progression sur une ligne réécrite à mesure que le
travail avance, avec le temps écoulé et une estimation du temps restant :

```text
Generating rows 8,000/20,000 (40%) - 4.4s, about 6.6s left
Injecting errors (en) 20,000/20,000 (100%) - 0.6s
```

Quand elle se termine, elle affiche les fichiers créés et une ligne finale avec le nombre de
lignes, la durée totale, le débit, le nombre de cellules modifiées et la répartition du temps.
Cette ligne est affichée aussi hors d’un terminal, donc un journal la garde :

```text
Created: pcs.csv
Other files: pcs/ (3 files)
20,000 rows in 9.2s (2,170 rows/s), 5,672 cells changed: generating rows 8.7s, injecting errors 0.5s
```

`Created` nomme chaque fichier principal et `Other files` chaque dossier de fichiers
complémentaires avec le nombre de fichiers qui y sont écrits. Une ligne `Removed` nomme un
fichier de métadonnées périmé que `--force` a supprimé.

Avec plusieurs processus, la ligne donne leur nombre, par exemple `(5,495 rows/s, 3 processes)`.
Les fichiers sont les mêmes quel que soit le nombre de processus, donc une graine donne toujours
les mêmes données.

`--year` ne peut pas être combiné avec `--start-date` ou `--end-date`. Une période est lue dans
la ligne de commande, l’API Python ou les `defaults` d’un paquet, et la ligne de commande
l’emporte ; un fichier `--request` ne la contient pas. Une période incorrecte arrête la commande
avec `GENERATION_PERIOD`, et une période incorrecte déclarée par un paquet avec
`PACKAGE_PERIOD`. Computer refuse les trois options parce que ses dates de sortie viennent du
catalogue ; utilisez plutôt `--as-of-date`. Voir
[Choisir la période des données](../../generate/index.md#choisir-la-période-des-données).

Les options explicites remplacent les valeurs par défaut du paquet. Les chemins sont vérifiés
avant la génération ; le paquet et les ressources fournies ne peuvent pas être écrasés. Un
profil d’anomalies choisi fait du CSV altéré le fichier principal et garde le CSV propre dans
son dossier.

Un profil à scénarios de l’assurance (ses opérations déclarent `scenario_id`) écrit aussi
`<dataset>.<profile>.truth.csv`, `.rules.json`, `.metrics.json` et `.manifest.json` dans le
dossier du fichier altéré, publiés avec les autres fichiers et protégés de la même façon : s’ils
existent déjà, il faut `--force`. Voir [Fichiers de vérité de référence de
l’assurance](../../generate/insurance-ground-truth.md). Un profil peut fixer un nombre minimal
de lignes : `rare_events` s’arrête sous 100 000 lignes, et les autres profils à scénarios V2
(`format_vs_business`, `anomaly_diversity`, `clustered_errors`, `missing_mechanisms`,
`schema_drift`, `ml_fraud_imbalanced`, `ml_leakage_test`, `ml_multitask`, `technical_stress`)
sous 10 000 lignes, en nommant le profil, le minimum et les lignes demandées. Insurance génère
en anglais par défaut (`insurance-main.csv`, en-têtes anglais, données démographiques
anglo-saxonnes, et tables relationnelles `customers`, `contracts`, `claims`, `payments`).
Utilisez `--locales fr` pour le français (`insurance-main.csv`, en-têtes et données
démographiques en français, `clients`, etc.) ou `--locales en,fr` pour les deux
(`insurance-main-en.csv`, `insurance-main-fr.csv`, etc.). L’option `--english` est gardée comme
alias de `--locales en`. Voir
[Événements rares de l’assurance](../../generate/insurance-rare-events.md) et
[Générer des clients d’assurance](../../generate/insurance.md).
