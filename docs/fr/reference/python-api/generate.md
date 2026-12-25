---
title: "API Python : Generate"
description: "Générez des jeux de données synthétiques reproductibles et listez les profils d’anomalies avec l’API Python de Tabalyst Generate."
---

`tabalyst.build_generate_plan()` et `tabalyst.generate_datasets()` planifient et produisent des
jeux de données synthétiques à partir de paquets Generate ou des exemples fournis.
`tabalyst.list_available_anomaly_profiles()` donne le catalogue des profils d’anomalies.

```python
import tabalyst

# Plan and generate the insurance reference dataset with ground truth
plan = tabalyst.build_generate_plan(
    example="insurance",
    anomaly_profile="rare_events",
    rows=100_000,
    seed=42,
    output_dir="artifacts/insurance_run",
)
result = tabalyst.generate_datasets(plan)
print(f"Created {len(result.paths)} files.")
```

## Fonctions

### `tabalyst.build_generate_plan()`

Valide une définition ou un paquet Generate et prévoit tous les fichiers avant d’écrire.

```python
plan = tabalyst.build_generate_plan(
    definition_path=None,
    example="insurance",
    output=None,
    output_dir="out",
    rows=10000,
    seed=42,
    as_of_date="2026-09-16",
    year=None,
    start_date=None,
    end_date=None,
    anomaly_profile="format_vs_business",
    force=False,
    request=None,
    package_path=None,
    generation_profile=None,
    output_profile="default",
    market=None,
    locales="en",
    unit_style=None,
    unit_columns=None,
    validate_only=False,
    workers=None,
    relational=False,
    row_order="default",
    english=False,
    metadata=None,
)
```

| Paramètre | Type | Défaut | Signification |
| --- | --- | --- | --- |
| `definition_path` | `str \| Path \| None` | `None` | Chemin du dossier d’un paquet ou de son `dataset.yaml`. |
| `example` | `str \| None` | `None` | Exemple fourni : `"crm"`, `"ecommerce"`, `"insurance"` ou `"computer"`. |
| `output` | `str \| Path \| None` | `None` | Le fichier CSV principal. Ses autres fichiers vont dans le dossier du même nom sans `.csv`. Demande une seule langue, au plus un profil d’anomalies et un paquet à un seul jeu de données. |
| `output_dir` | `str \| Path \| None` | `None` | Dossier des fichiers CSV principaux ; les autres fichiers de chacun vont dans un dossier qui porte son nom. |
| `rows` | `int \| None` | `None` | Nombre de lignes générées. |
| `seed` | `int \| None` | `None` | Graine aléatoire de départ, pour une reproduction déterministe. |
| `as_of_date` | `str \| None` | `None` | Date de référence au format `YYYY-MM-DD`. |
| `year` | `int \| None` | `None` | Raccourci pour la période du 1er janvier au 31 décembre de cette année. Ne peut pas être combiné avec `start_date` ou `end_date`. Demande 0.8.4 ou une version ultérieure. |
| `start_date` | `str \| None` | `None` | Premier jour de la période, `YYYY-MM-DD`, compris. Demande `end_date`. |
| `end_date` | `str \| None` | `None` | Dernier jour de la période, compris, pas avant `start_date`. Demande `start_date`. |
| `anomaly_profile` | `str \| tuple[str, ...] \| None` | `None` | Nom de profil ou liste de profils séparés par des virgules à injecter. |
| `force` | `bool` | `False` | Écraser les fichiers qui existent déjà. |
| `request` | `str \| Path \| None` | `None` | Computer : un fichier JSON qui contient les options. Un argument l’emporte sur le fichier. |
| `package_path` | `str \| Path \| None` | `None` | Autre nom de `definition_path` ; donnez l’un ou l’autre. |
| `generation_profile` | `str \| None` | `None` | Computer : les produits que choisit le catalogue, comme `"balanced"` (par défaut), `"gaming"` ou `"business"`. |
| `output_profile` | `str \| None` | `None` | Profil des colonnes de sortie. Computer : `"compact"`, `"standard"`, `"extended"`. Insurance : `"default"` (34 colonnes), `"extended"` (44 colonnes), `"complete"` (51 colonnes), ou les profils aplatis (`"flattened"`, `"flattened-extended"`, `"flattened-complete"`). |
| `market` | `str \| None` | `None` | Computer : marché des offres, `"ca"` (par défaut) ou `"us"`. |
| `locales` | `str \| None` | `None` | `"en"`, `"fr"` ou `"en,fr"`. Computer : par défaut les deux avec `output_dir`, l’anglais avec `output`. Insurance : par défaut le français, alors que la ligne de commande écrit en anglais ; donnez `"en"` pour l’anglais. |
| `unit_style` | `str \| None` | `None` | Computer : `"numeric"` (par défaut) ou `"localized"`, des valeurs avec leurs unités. |
| `unit_columns` | `str \| None` | `None` | Computer : colonnes de mesures à écrire avec leurs unités, séparées par des virgules. |
| `workers` | `int \| None` | `None` | Computer : processus qui génèrent les lignes, `1` pour un seul. Par défaut, 5 000 lignes ou plus en utilisent un par processeur libre, 6 au plus. |
| `relational` | `bool` | `False` | Insurance : générer 4 tables relationnelles avec leur vérité de référence (`customers`, `contracts`, `claims` et `payments` en anglais ; `clients`, `contrats`, `reclamations` et `paiements` en français). |
| `row_order` | `str` | `"default"` | Ordre des lignes d’Insurance : `"default"`, `"branch"`, `"chronological"`, `"agency"`, `"shuffled"`. |
| `english` | `bool` | `False` | Insurance : ancien équivalent de `locales="en"` : noms de colonnes et valeurs en anglais. |
| `validate_only` | `bool` | `False` | Valider la configuration sans créer de fichier. |
| `metadata` | `bool \| None` | `None` | `None` n’écrit les métadonnées de génération que pour un jeu de données qui a de toute façon un dossier d’autres fichiers ; `True` toujours ; `False` jamais. Demande 0.8.4 ou une version ultérieure. |

Renvoie un `GeneratePlan` (ou un `ComputerPlan` pour l’exemple Computer). Quand une période est
demandée, `plan.period` est un `tabalyst.GenerationPeriod` avec les chaînes ISO `start_date` et
`end_date`, toutes deux comprises ; il vaut `None` sinon. Une `year` est déjà développée en ces
deux bornes. La période peut aussi venir des `defaults` d’un paquet, et les arguments
l’emportent sur elle. Passer un argument de période pour l’exemple Computer lève
`ConfigurationError` avec le code `GENERATION_PERIOD`, et un plan Computer n’a jamais de
période. Voir
[Choisir la période des données](../../generate/index.md#choisir-la-période-des-données).

Tous les chemins sont prévus avant la moindre écriture, avec la même disposition que la ligne de
commande ([Fichiers et dossiers de sortie de Generate](../../generate/outputs.md)). Chaque
élément de `plan.artifacts` a un `role` (`main`, `original`, `supplementary`, `changes`,
`summary`, `truth`, `manifest` ou `metadata`), un `group` qui nomme l’ensemble de son jeu de
données, et `carries_metadata` sur le seul document qui contient les métadonnées de son
ensemble. Avec `force=True`, `plan.obsolete` liste les fichiers de métadonnées d’une exécution
précédente du même paquet que cette exécution supprimera.

### `tabalyst.generate_datasets()`

Exécute un plan de génération validé, en écrivant les fichiers CSV et la vérité de référence de
façon atomique.

```python
result = tabalyst.generate_datasets(plan, on_progress=None)
```

| Paramètre | Type | Défaut | Signification |
| --- | --- | --- | --- |
| `plan` | `GeneratePlan \| ComputerPlan` | obligatoire | Plan créé par `build_generate_plan()`. |
| `on_progress` | `Callable[[GenerateProgress], None] \| None` | `None` | Fonction facultative qui reçoit l’étape de la génération et la progression des lignes. |

Renvoie un objet `GenerateResult` :

- `result.paths` : tuple des objets `Path` écrits, là où ils sont réellement.
- `result.main_paths` : les fichiers principaux, au premier niveau de la destination.
- `result.folders` : chaque dossier de fichiers complémentaires, avec les fichiers qui y sont
  écrits.
- `result.removed` : les fichiers de métadonnées périmés supprimés avec `force=True`.
- `result.row_counts` : dictionnaire qui associe les identifiants des jeux de données à leur
  nombre de lignes écrites.
- `result.anomaly_counts` : dictionnaire qui associe les clés jeu de données et profil à leur
  nombre de cellules modifiées.
- `result.artifacts` : tuple des `GenerateArtifact` prévus, avec leurs rôles.

### `tabalyst.list_available_anomaly_profiles()`

Liste les profils d’anomalies disponibles, les jeux de données visés et les nombres minimaux de
lignes.

```python
# List profiles for the Insurance example
profiles = tabalyst.list_available_anomaly_profiles(example="insurance")
for p in profiles["insurance"]:
    print(p["id"], p.get("min_rows"))

# List profiles across all built-in examples
all_profiles = tabalyst.list_available_anomaly_profiles()
```

`source` est le chemin d’un paquet à vous, et `example` le nom d’un exemple fourni. Donnez l’un
des deux, ou aucun pour tous les exemples fournis.

Renvoie un dictionnaire qui associe les identifiants des paquets à des listes de descriptions de
profils.

### `tabalyst.validate_generate_package()`

Vérifie que le dossier d’un paquet Generate ou un `dataset.yaml` respecte la spécification des
paquets, sans prévoir de sorties.

```python
validation = tabalyst.validate_generate_package("path/to/package")
if not validation.valid:
    print(validation.errors)
```

## Pages liées

- [CLI : tabalyst generate](../cli/generate.md), pour la ligne de commande.
- [Générer des clients d’assurance](../../generate/insurance.md).
- [Fichiers de vérité de référence de l’assurance](../../generate/insurance-ground-truth.md).
- [Événements rares de l’assurance](../../generate/insurance-rare-events.md).
