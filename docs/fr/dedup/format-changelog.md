---
title: "Journal des modifications du format de Dedup"
description: "Version et révisions actuelles du format des documents JSON écrits par tabalyst dedup - le compte rendu d’une source et le compte rendu de lot."
---

Un compte rendu écrit par `tabalyst dedup` identifie son contrat expérimental par trois champs :

```json
{
  "format": "tabalyst.dedup",
  "format_version": "0.2.0",
  "format_revision": 1
}
```

`format` identifie la sorte de document : `tabalyst.dedup` pour le compte rendu d’une source et
`tabalyst.dedup.batch` pour `dedup.summary.json`. `format_version` nomme la famille de
compatibilité, et `format_revision` augmente pour les changements notables de structure ou de
sens à l’intérieur de celle-ci. Chaque sorte a sa propre révision. Les révisions de la bêta
peuvent être incompatibles ; il n’y a pas de migration automatique. Un compte rendu d’une autre
révision n’est pas reconnu comme un résultat de Tabalyst : traitez la source de nouveau avec
`--force`. Les membres sont décrits dans [Format des comptes rendus de Dedup](format.md).

## Compte rendu d’une source, version 0.2.0, révision 1

Le point de départ du format. Un compte rendu décrit une source et a trois variantes,
distinguées par `status` :

- `complete` : `generator`, `source` (nom, taille, `mtime_ns`, SHA-256), `settings` (`max_rows`,
  `delimiter`, `encoding`, `identity`), `records` (les nombres exacts et `extra_copy_percent`),
  `outputs` (`csv_files_created` et, pour chaque CSV, `null` ou son nom de fichier, ses lignes,
  sa taille et son SHA-256) et `run` (lectures, mode de stockage, durées, pic de mémoire ou
  `null`).
- `failed` : `source`, `settings`, `failure` (une `reason` stable, un `message` et, pour la
  limite de lignes, la `limit`) et `partial` (`records_read`, `certified` toujours `false`). Il
  n’a ni `records` ni `outputs`.
- `in_progress` : le compte rendu écrit pendant le remplacement des fichiers d’un résultat
  précédent, avec `recovery` (`previous_outputs` et `planned_outputs`). Ce n’est pas un
  résultat.

### Après Tabalyst 0.8.4 (révision 1)

- `settings.encoding` est le codec avec lequel la source a été lue. Avec le réglage par défaut
  `auto`, c’est celui qui est détecté (`utf-8-sig`, `utf-16` ou `cp1252`), jamais `auto`, donc
  il peut être comparé au `source.encoding` d’un document de scan.

## Compte rendu de lot, version 0.2.0, révision 1

Le point de départ de `dedup.summary.json` : `generator`, `status` (`complete`, `partial` ou
`failed`), `inputs`, `output_dir`, `counters`, `totals` (`processed` et `reused`), `outputs`,
`duration_seconds`, `sources` et `diagnostics`.

Un compte rendu de Dedup ne contient ni cellule de vos données ni chemin absolu. Après la
première version stable, un changement de structure ou de sens d’une variante augmentera
`format_revision`.
