---
title: "Format des comptes rendus de Dedup"
description: "Le compte rendu JSON écrit pour chaque source par tabalyst dedup et le compte rendu de lot dedup.summary.json - membres, statuts, nombres qui concordent toujours, raisons d’échec et schémas JSON."
---

`tabalyst dedup` écrit deux sortes de documents JSON. Le compte rendu d’une source,
`<stem>.dedup.json`, a `format: "tabalyst.dedup"`. Le compte rendu de lot, `dedup.summary.json`,
a `format: "tabalyst.dedup.batch"`. Les deux ont `format_version: "0.2.0"` et
`format_revision: 1`, et les deux sont expérimentaux tant que Tabalyst est en bêta : une
révision ultérieure peut changer la structure, et Tabalyst ne migre pas les documents plus
anciens. Voir le [journal des modifications du format](format-changelog.md).

Les schémas JSON sont `tabalyst/schemas/tabalyst.dedup.schema.json` et
`tabalyst/schemas/tabalyst.dedup.batch.schema.json` dans le paquet installé. Ils sont générés à
partir des mêmes modèles que les documents et refusent les membres inconnus et tout autre
`format_revision`.

Aucun des deux documents ne contient de cellule de vos données. Les comptes rendus n’utilisent
ni chemin absolu, ni message qui pourrait citer une valeur.

## Compte rendu d’une source

Le compte rendu est écrit en dernier, une fois publiés les fichiers CSV qu’il liste. Un compte
rendu avec le `status` `complete` prouve donc que tout l’ensemble existe. Tous les membres sont
toujours présents ; ce qui ne s’applique pas vaut `null`.

```json
{
  "format": "tabalyst.dedup",
  "format_version": "0.2.0",
  "format_revision": 1,
  "generator": {"name": "tabalyst", "version": "0.7.1"},
  "status": "complete",
  "source": {
    "name": "customers.csv",
    "size_bytes": 66,
    "mtime_ns": 1792768622411063100,
    "content_sha256": "bd9787d9..."
  },
  "settings": {
    "max_rows": 10000000,
    "delimiter": ",",
    "encoding": "utf-8-sig",
    "identity": "full_decoded_csv_row_v1"
  },
  "records": {
    "total": 6,
    "distinct": 3,
    "singletons": 1,
    "duplicate_groups": 2,
    "groups_occurring_twice": 1,
    "groups_occurring_three_plus": 1,
    "extra_copies": 3,
    "duplicate_group_occurrences": 5,
    "max_occurrences": 3,
    "extra_copy_percent": 50.0
  },
  "outputs": {
    "csv_files_created": 3,
    "unique": {
      "file": "customers.unique.csv",
      "rows": 3,
      "size_bytes": 42,
      "sha256": "90212a72..."
    },
    "duplicates": {
      "file": "customers.duplicates.csv",
      "rows": 2,
      "size_bytes": 29,
      "sha256": "04abc2f6..."
    },
    "duplicates_all": {
      "file": "customers.duplicates_all.csv",
      "rows": 5,
      "size_bytes": 60,
      "sha256": "d8618623..."
    }
  },
  "run": {
    "passes": 2,
    "storage_mode": "memory",
    "duration_seconds": 0.0093,
    "first_pass_seconds": 0.0012,
    "second_pass_seconds": 0.0073,
    "memory_peak_bytes": null
  }
}
```

Les empreintes sont raccourcies ici ; un vrai compte rendu contient les 64 caractères hexadécimaux.

### Membres d’un compte rendu complet

| Membre | Contenu |
| --- | --- |
| `generator` | Le `name` et la `version` de Tabalyst qui l’a écrit |
| `source` | `name` du fichier, `size_bytes`, `mtime_ns` (date de modification en nanosecondes) et `content_sha256` de la source telle qu’elle a été lue |
| `settings` | `max_rows`, le `delimiter`, l’`encoding` avec lequel le fichier a été lu (celui qui est détecté quand le réglage est `auto`) et l’`identity` d’une ligne, `full_decoded_csv_row_v1` |
| `records` | Les nombres, ci-dessous |
| `outputs` | `csv_files_created`, et pour chacun de `unique`, `duplicates` et `duplicates_all`, `null` ou `file`, `rows`, `size_bytes` et `sha256` du fichier tel qu’il est écrit |
| `run` | `passes` (`1` ou `2`), `storage_mode` (`memory` ou `disk`), `duration_seconds`, `first_pass_seconds`, `second_pass_seconds` (`null` avec une seule lecture) et `memory_peak_bytes` (`null` sauf si `--verbose` l’a mesuré) |

`outputs` est l’inventaire des fichiers publiés par l’exécution. C’est aussi ce que Tabalyst
utilise pour savoir qu’un fichier qui porte un nom de sortie est le sien. `settings.max_rows`
est la limite de l’exécution ; un résultat reste valable quand vous l’augmentez, et une source
qui a plus d’enregistrements qu’une limite abaissée est traitée de nouveau et échoue.

### Nombres

| Membre de `records` | Signification |
| --- | --- |
| `total` | Enregistrements de données, sans l’en-tête |
| `distinct` | Lignes différentes ; les lignes de `unique.csv` |
| `singletons` | Lignes présentes une seule fois |
| `duplicate_groups` | Lignes présentes au moins deux fois ; les lignes de `duplicates.csv` |
| `groups_occurring_twice` | Groupes d’exactement deux occurrences |
| `groups_occurring_three_plus` | Groupes de trois occurrences ou plus |
| `extra_copies` | Occurrences après la première de leur ligne |
| `duplicate_group_occurrences` | Occurrences des lignes des groupes, premières comprises ; les lignes de `duplicates_all.csv` |
| `max_occurrences` | Le plus grand nombre d’occurrences d’une ligne ; `0` quand `total` vaut `0` |
| `extra_copy_percent` | `100 * extra_copies / total`, et `0` quand `total` vaut `0` |

Ces relations sont toujours vraies, et Tabalyst refuse d’écrire ou de réutiliser un compte rendu
qui en enfreint une :

```text
total = distinct + extra_copies
distinct = singletons + duplicate_groups
duplicate_group_occurrences = duplicate_groups + extra_copies
duplicate_groups = groups_occurring_twice + groups_occurring_three_plus
duplicate_groups = 0 if and only if max_occurrences <= 1
groups_occurring_three_plus > 0 if and only if max_occurrences >= 3
unique.rows = distinct
duplicates.rows = duplicate_groups
duplicates_all.rows = duplicate_group_occurrences
passes = 1 if and only if duplicate_groups = 0
```

`unique` et `duplicates` sont présents si et seulement si `duplicate_groups` est supérieur à
`0`, et `duplicates_all` si et seulement si `max_occurrences` vaut `3` ou plus.
`csv_files_created` est le nombre de fichiers qui ne sont pas `null`.

### Aucun doublon

Une source sans doublon n’a pas de CSV. `outputs.csv_files_created` vaut `0`, `unique`,
`duplicates` et `duplicates_all` valent `null`, `passes` vaut `1` et `second_pass_seconds` vaut
`null`. Un fichier avec seulement un en-tête a tous ses nombres à `0`.

### Compte rendu d’échec

Une source qui échoue reçoit un compte rendu avec le `status` `failed`. Il n’a ni `records` ni
`outputs`, et n’annonce aucun CSV :

```json
{
  "format": "tabalyst.dedup",
  "format_version": "0.2.0",
  "format_revision": 1,
  "generator": {"name": "tabalyst", "version": "0.7.1"},
  "status": "failed",
  "source": {
    "name": "customers.csv",
    "size_bytes": 84,
    "mtime_ns": 1792768646688491500
  },
  "settings": {
    "max_rows": 3,
    "delimiter": ",",
    "encoding": "utf-8-sig",
    "identity": "full_decoded_csv_row_v1"
  },
  "failure": {
    "reason": "row_limit_exceeded",
    "message": "The file has more than 3 data records.",
    "limit": 3
  },
  "partial": {"records_read": 4, "certified": false}
}
```

`failure.reason` est un code stable ; `message` est une phrase fixe sans chemin ni cellule.
`partial.records_read` vaut `null` quand l’échec ne le connaissait pas, et `certified` vaut
toujours `false` : rien dans un compte rendu d’échec n’est un résultat. `source` contient la
taille et `mtime_ns` quand ils ont pu être lus. Un compte rendu d’échec est écrit quand c’est
possible ; sinon, c’est l’erreur d’origine qui est signalée. Un refus avant tout travail (une
collision, une option invalide) n’écrit rien.

| `reason` | Situation | Code de sortie |
| --- | --- | --- |
| `row_limit_exceeded` | Plus de `max_rows` enregistrements | `4` |
| `invalid_csv` | Fichier vide, enregistrement de mauvaise largeur, enregistrement mal formé, cellule de plus de 131 072 caractères | `4` |
| `encoding_error` | Le fichier ne peut pas être décodé avec l’encodage | `4` |
| `source_unreadable` | La source ne peut pas être ouverte ou lue | `4` |
| `source_changed` | La source a changé entre les deux lectures | `4` |
| `insufficient_disk_space` | Le stockage temporaire ou une sortie n’a pas trouvé de place | `1` |
| `storage_unavailable` | Le dossier temporaire ou la base est inutilisable | `1` |
| `output_unwritable` | Une sortie ou le compte rendu ne peut pas être écrit | `1` |
| `unexpected_error` | Tout autre échec | `1` |

Dans un lot, une source refusée par une vérification des sorties juste avant son traitement
échoue seule, avec la raison `output_refused`, et n’a pas de compte rendu.

### En cours

Avant de changer les fichiers d’un résultat précédent, Tabalyst remplace le compte rendu par un
autre dont le `status` est `in_progress`. Il liste les fichiers du résultat précédent
(`recovery.previous_outputs`) et les fichiers en cours de publication
(`recovery.planned_outputs`), chacun avec `file`, `size_bytes` et `sha256`. Il permet de prouver
l’origine des fichiers de sortie si l’exécution est interrompue, pour que la suivante puisse les
réparer. Ce n’est pas un résultat et il n’est jamais réutilisé. Un compte rendu lu au repos est
`complete` ou `failed` ; un `in_progress` veut dire qu’une exécution s’est arrêtée.

## Compte rendu de lot

`dedup.summary.json` est écrit par une exécution avec un motif ou plusieurs entrées ; voir
[Lots et fichiers déjà traités](batch.md#le-compte-rendu-du-lot). Il est remplacé à chaque exécution
et décrit cette exécution.

| Membre | Contenu |
| --- | --- |
| `generator` | Comme dans le compte rendu d’une source |
| `status` | `complete` ; `partial` quand une partie des sources éligibles a échoué ; `failed` quand toutes ont échoué |
| `inputs` | Les motifs et les fichiers donnés |
| `output_dir` | Le dossier donné avec `-d`, relatif au dossier du compte rendu de lot (donc `.`), ou `null` sans `-d` |
| `counters` | `found`, `eligible`, `excluded`, `done`, `skipped` et `failed` |
| `totals` | `processed` (sources traitées pendant cette exécution) et `reused` (sources sautées, d’après leurs comptes rendus précédents), chacun avec `sources`, `records`, `extra_copies` et `duplicate_groups` ; rien n’est compté deux fois |
| `outputs` | `csv_files_created` par cette exécution seulement, `reports_available` et `reports_updated` |
| `duration_seconds` | La durée de l’exécution |
| `sources` | Une entrée par fichier trouvé, ci-dessous |
| `diagnostics` | Une note pour une source refusée juste avant son traitement ou dont le compte rendu d’échec n’a pas pu être écrit |

Chaque entrée de `sources` a `file`, `status` (`DONE`, `SKIPPED`, `FAILED` ou `EXCLUDED`),
`reason` (`already_processed` pour `SKIPPED`, la raison de l’échec pour `FAILED`, la raison de
l’exclusion pour `EXCLUDED`, `null` pour `DONE`), `verification` (`metadata` ou `digest` pour
`SKIPPED`), `report`, `records` (`total`, `distinct`, `extra_copies` et `duplicate_groups`, pris
dans le compte rendu de la source) et `csv_files_created`. Un fichier exclu n’a ni compte rendu
ni nombre. Les compteurs se recoupent : `found` est `eligible` plus `excluded`, et `eligible`
est `done` plus `skipped` plus `failed`.

```json
{
  "format": "tabalyst.dedup.batch",
  "format_version": "0.2.0",
  "format_revision": 1,
  "generator": {"name": "tabalyst", "version": "0.7.1"},
  "status": "complete",
  "inputs": ["customers.csv", "products.csv"],
  "output_dir": null,
  "counters": {"found": 2, "eligible": 2, "excluded": 0,
               "done": 2, "skipped": 0, "failed": 0},
  "totals": {
    "processed": {"sources": 2, "records": 9, "extra_copies": 3,
                  "duplicate_groups": 2},
    "reused": {"sources": 0, "records": 0, "extra_copies": 0,
               "duplicate_groups": 0}
  },
  "outputs": {"csv_files_created": 3, "reports_available": 2,
              "reports_updated": 2},
  "duration_seconds": 0.0146,
  "sources": [
    {
      "file": "customers.csv", "status": "DONE", "reason": null,
      "verification": null, "report": "customers.dedup.json",
      "records": {"total": 6, "distinct": 3, "extra_copies": 3,
                  "duplicate_groups": 2},
      "csv_files_created": 3
    },
    {
      "file": "products.csv", "status": "DONE", "reason": null,
      "verification": null, "report": "products.dedup.json",
      "records": {"total": 3, "distinct": 3, "extra_copies": 0,
                  "duplicate_groups": 0},
      "csv_files_created": 0
    }
  ],
  "diagnostics": []
}
```

Les chemins du compte rendu de lot sont relatifs à son dossier et utilisent `/`. Quand il
n’existe pas de chemin relatif (un autre lecteur), seul le nom est donné.

## Lire les comptes rendus depuis un script

Lisez d’abord `status` : seul `complete` contient `records` et `outputs`. Comparez `format`,
`format_version` et `format_revision` avant de vous fier à un autre membre. Pour savoir si un
fichier CSV est celui que décrit un compte rendu, comparez sa taille et son `sha256` à
l’inventaire.

```python
import json

with open("customers.dedup.json", encoding="utf-8") as stream:
    report = json.load(stream)
if report["status"] == "complete":
    print(report["records"]["extra_copies"])
```
