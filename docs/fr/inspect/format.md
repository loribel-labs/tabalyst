---
title: "Format d’Inspect"
description: "Structure du fichier Inspect écrit par tabalyst inspect, avec ses zones, la détection, les avertissements, le config que vous pouvez modifier et la façon dont Tabalyst le lit."
---

`tabalyst inspect data.json` écrit `data.json-inspect.json` à côté de la source : un document
JSON qui dit comment Tabalyst comprend la source et contient les règles pour la lire. Cette page
décrit le format `tabalyst.inspect`, version `0.2.0`, révision `1`, sortes `json` et `excel`. Le
format est **expérimental** : il peut changer de façon incompatible d’une version à l’autre. Les
changements sont listés dans le
[journal des modifications du format d’Inspect](format-changelog.md). Pour les commandes, voir
[Inspecter des fichiers JSON et JSONL](json.md) et [Inspecter des classeurs Excel](excel.md). La
sorte `json` est décrite d’abord ; [la sorte `excel`](#fichiers-inspect-des-classeurs-sorte-excel)
suit le même premier niveau avec ses propres `detection` et `config`.

## Premier niveau

```json
{
  "format": "tabalyst.inspect",
  "format_version": "0.2.0",
  "format_revision": 1,
  "inspect": {
    "kind": "json",
    "tabalyst_version": "0.7.0",
    "generated_at": "2026-10-06T12:00:00Z",
    "note": "Edit only the \"config\" section. ..."
  },
  "source": {
    "name": "orders.json",
    "format": "json",
    "size_bytes": 60720,
    "sha256": "ece53017..."
  },
  "detection": {"...": "see below"},
  "warnings": [],
  "config": {
    "structure": {"dataset_path": "$.customers[]"},
    "flatten": {"enabled": true, "separator": ".", "max_depth": null},
    "arrays": {"mode": "preserve"},
    "errors": {"policy": "strict"}
  }
}
```

Les sections viennent toujours dans cet ordre, `config` en dernier. Le fichier est en UTF-8 avec
une indentation de deux espaces. Il ne contient aucun chemin absolu : `source.name` est un nom
de fichier, et les autres chemins désignent un endroit de la source, comme `$.customers[]`.

| Section | Écrite par | Vous la modifiez | Effet sur les scans |
| --- | --- | --- | --- |
| `format`, `format_version`, `format_revision` | Tabalyst | Non | Une version que Tabalyst ne lit pas est refusée. |
| `inspect` | Tabalyst | Non | Aucun. |
| `source` | Tabalyst | Non | Aucun : elle décrit la source au moment de l’inspection. |
| `detection` | Tabalyst | Non | Aucun. |
| `warnings` | Tabalyst | Non | Aucun. |
| `config` | Tabalyst une fois, puis vous | Oui | Les règles qu’appliquent `tabalyst scan` et `tabalyst report`. |

Pour la même source, la même version de Tabalyst et les mêmes réglages, deux inspections
écrivent le même fichier, à l’exception de `inspect.generated_at`.

## `inspect` et `source`

| Clé | Signification |
| --- | --- |
| `inspect.kind` | La sorte d’Inspect : `json` pour les sources JSON, JSONL et NDJSON, `excel` pour les classeurs. |
| `inspect.tabalyst_version` | La version de Tabalyst qui a écrit le fichier. |
| `inspect.generated_at` | Heure UTC de l’inspection, la seule valeur qui varie. |
| `inspect.note` | Un rappel de ne modifier que `config`. |
| `source.name` | Nom de fichier de la source, avec son extension. |
| `source.format` | `json`, `jsonl` pour les fichiers `.jsonl` et `.ndjson`, ou `excel` pour les fichiers `.xlsx` et `.xlsm`. |
| `source.size_bytes` | Octets lus. |
| `source.sha256` | SHA-256 de tous les octets lus. |

`source.sha256` consigne la source au moment de l’inspection. Il ne sert jamais à décider si un
scan conservé peut être réutilisé.

## `detection`

| Clé | Signification |
| --- | --- |
| `scope.structure` | Toujours `complete` : les candidats, les nombres et les types d’éléments viennent de la lecture de toute la source. |
| `scope.detail` | Toujours `bounded` : les champs, les profondeurs et les imbrications viennent des premiers enregistrements de chaque candidat. |
| `scope.limits` | Les bornes appliquées : `records` (premiers enregistrements observés par candidat, 1 000) et `fields` (champs distincts suivis par candidat, 1 000). |
| `scope.discovery_max_depth` | Jusqu’à combien de clés de profondeur les tableaux ont été cherchés, d’après `scan.json.discovery_max_depth` (3 par défaut). |
| `scope.candidates` | `truncated` quand plus de 100 tableaux ont été trouvés. Absent sinon. |
| `root.type` | Type de la racine : `object`, `array`, `string`, `number`, `boolean`, `null`, ou `lines` pour JSONL. |
| `candidates` | Les collections candidates, dans l’ordre du document. |
| `selection` | La collection proposée, ou aucune. |
| `lines` | JSONL seulement. Nombres exacts de lignes : `read` (non vides), `blank`, `objects`, `invalid`, `not_object`. `invalid` comprend les lignes plus longues que `scan.limits.max_line_bytes`. |

Une **collection candidate** est le tableau à la racine, ou un tableau accessible depuis la
racine par des clés d’objets seulement, à une profondeur d’au plus
`scan.json.discovery_max_depth` clés. Les tableaux à l’intérieur des enregistrements d’un
candidat ne sont pas des candidats : ils restent des champs des enregistrements. Un fichier
JSONL a un seul candidat, `$[]`.

| Clé d’un candidat | Signification |
| --- | --- |
| `path` | Chemin absolu, comme `$.customers[]`. |
| `elements` | Nombre exact d’éléments ; pour JSONL, le nombre de lignes qui sont des objets. |
| `element_types` | Nombre exact d’éléments par type, parmi `object`, `array`, `string`, `number`, `boolean`, `null`. |
| `eligible` | `true` quand le candidat a au moins un élément et que tous ses éléments sont des objets. |
| `ineligible_reason` | Seulement s’il n’est pas éligible : `empty` ou `non_object_elements`. |
| `observation` | Détail tiré des premiers enregistrements : `records` observés, `fields` distincts, `max_depth` (clés et `[]`), `nested_objects`, `arrays`, et `complete`, qui vaut `false` quand une borne a coupé l’observation. |

Un champ qui apparaît pour la première fois après les enregistrements observés est absent de
`detection` ; le scan le trouve. Les observations ne sont jamais exhaustives quand `complete`
vaut `false`.

### Sélection

`selection.path` est la collection proposée, ou `null`. `selection.basis` dit pourquoi :

| `basis` | Signification |
| --- | --- |
| `root_array` | La racine est un tableau d’objets. |
| `jsonl_records` | La source est en JSONL et a au moins une ligne qui est un objet. |
| `only_eligible_candidate` | Un seul candidat est éligible. |
| `dominant_candidate` | Plusieurs sont éligibles et le plus grand a au moins 10 fois les éléments du suivant, donné dans `selection.over`. |
| `ambiguous` | Plusieurs sont éligibles et aucun ne se détache. Rien n’est sélectionné. |
| `no_eligible_candidate` | Aucun candidat n’est éligible, ou la racine n’est ni un objet ni un tableau. Rien n’est sélectionné. |
| `candidates_truncated` | Il existe plus de 100 tableaux, donc la liste ne peut pas prouver que l’un se détache. Rien n’est sélectionné. |

Les noms des propriétés ne jouent aucun rôle. Une égalité ne sélectionne jamais. Quand rien
n’est sélectionné, `config.structure.dataset_path` vaut `null` et `tabalyst scan` et
`tabalyst report` s’arrêtent jusqu’à ce que vous le régliez.

## `warnings`

Une liste d’entrées avec `code`, `level` (`warning` ou `info`) et `message`, plus les clés qui
s’appliquent : `path`, `reason`, `count`, et `locations`, une liste de
`{"record": n, "line": n}` d’au plus `scan.errors.max_locations` entrées (le `count` est
toujours complet). Les avertissements ne changent jamais la façon dont un scan lit la source.

| Code | Niveau | Quand | Clés |
| --- | --- | --- | --- |
| `ambiguous_collections` | warning | `basis` vaut `ambiguous` | `count` des candidats éligibles |
| `no_collection` | warning | `basis` vaut `no_eligible_candidate` | `reason` : `scalar_root`, `no_array` ou `no_eligible_array` |
| `candidates_truncated` | warning | La liste des candidats a été coupée à 100 | `count` gardés |
| `candidate_not_eligible` | info | Une entrée par candidat non éligible, pour les 10 premiers seulement | `path`, `reason` (`empty`, `non_object_elements`) |
| `candidate_not_eligible_truncated` | info | Plus de 10 candidats ne sont pas éligibles | `count` des candidats non éligibles |
| `invalid_lines` | warning | Lignes JSONL qui ne sont pas du JSON valide, ou trop longues | `count`, `locations` |
| `non_object_lines` | warning | Lignes JSONL qui sont du JSON valide mais pas des objets | `count`, `locations` |
| `configured_path_not_found` | warning | Après une nouvelle inspection, le `dataset_path` gardé n’est pas un tableau de la source | `path` |
| `source_name_mismatch` | info | `source.name` du fichier existant diffère de la source inspectée | `path` : le nom consigné |

Raisons de `no_collection` : `scalar_root` (la racine n’est ni un objet ni un tableau),
`no_array` (un objet sans tableau accessible par des clés) et `no_eligible_array` (des tableaux
existent et aucun n’est éligible, comme un tableau de valeurs simples).
`configured_path_not_found` n’est émis que pour un chemin que les candidats permettent de
juger : un chemin accessible par des clés seulement, dans la profondeur de découverte. Un chemin
plus profond, ou qui traverse un tableau, est vérifié par le scan.

## `config`

La partie que vous modifiez. Omettez une clé pour garder la valeur de la couche inférieure (voir
[Quel réglage l’emporte](json.md#quel-réglage-lemporte)).

| Clé | Type | Valeur si omise | Écrit par Inspect |
| --- | --- | --- | --- |
| `structure.dataset_path` | chaîne ou `null` | `null` : non décidé | La sélection, ou `null` |
| `flatten.enabled` | booléen | `true` | La valeur effective |
| `flatten.separator` | chaîne | `"."` | La valeur effective |
| `flatten.max_depth` | entier ou `null` | `null` : sans limite | La valeur effective |
| `arrays.mode` | chaîne | `"preserve"` | `"preserve"` |
| `errors.policy` | `"strict"`, `"tolerant"` ou `null` | `null` : la valeur par défaut du format | La valeur résolue, jamais `null` |

Règles :

- `structure.dataset_path` est un chemin absolu qui commence par `$` et se termine par `[]`,
  comme `$.customers[]` ou `$["a.b"][]`. Pour une source JSONL, il doit être `$[]` ou `null`.
  Des chemins égaux écrits différemment sont le même chemin. Écrire `null` ne sélectionne pas la
  découverte automatique de `tabalyst.scan()`.
- `flatten.separator` est exactement un caractère qui n’est ni une lettre, ni un chiffre, ni
  `_`, ni une espace, ni un caractère de contrôle, ni l’un de `[ ] " \ $`. Il change les noms
  des champs, jamais les chemins des collections, qui utilisent toujours `.`. Une clé qui
  contient le séparateur s’écrit `["a/b"]`, donc une clé `a.b` et les clés imbriquées `a` puis
  `b` restent deux champs distincts.
- `flatten.max_depth` vaut `null` ou un entier de 1 à 1 000. La profondeur compte les clés et
  les `[]` : `address` vaut 1, `address.city` vaut 2, `orders[].amount` vaut 3. Un objet ou un
  tableau à cette profondeur est gardé entier comme valeur complexe. `enabled: false` équivaut à
  une profondeur de 1.
- `arrays.mode` n’accepte que `preserve`. `ignore` et `explode` sont refusés.
- `errors.policy` vaut `strict` pour JSON et `tolerant` pour JSONL quand il est `null`.

Un `config` est gardé tel que vous l’avez écrit quand Inspect est relancé : les mêmes clés et
les mêmes valeurs, sans rien ajouter. Tout réglage qui influence le jeu de données, les champs
ou les enregistrements analysés fait partie de l’identité d’un scan.

## Lecture d’un fichier Inspect

Pour le fichier à côté d’une source, Tabalyst valide au premier niveau `format`,
`format_version` et `format_revision`, puis `inspect.kind` et `config` ; les autres sections
sont informatives, donc une `detection` endommagée n’arrête jamais un scan. Il refuse, avec le
code de sortie `2` et le nom du fichier :

| Cas | Le message nomme |
| --- | --- |
| Pas un objet JSON, ou un autre `format` | Le fichier |
| Un `format_version` ou un `format_revision` qu’il ne lit pas | Les deux versions, et les deux solutions : modifier le fichier ou `tabalyst inspect --force` |
| Un `inspect.kind` inconnu ou absent | Les sortes qu’il lit |
| Un `config` absent, une clé inconnue à n’importe quelle profondeur, une valeur d’un mauvais type (y compris un nombre ou un booléen écrit comme une chaîne) ou une valeur hors de l’ensemble pris en charge | La clé, comme `config.flatten.sepator` |

Il n’y a pas de migration pendant la bêta, et Tabalyst ne remplace jamais un fichier invalide
par un choix automatique.

## Copie conservée

Quand une source JSON ou un classeur n’a pas de fichier Inspect et que rien, en ligne de
commande ou dans un fichier `--config`, ne nomme sa collection, `tabalyst scan` et
`tabalyst report` l’inspectent et gardent une copie du résultat dans le stockage local de
Tabalyst, à côté du scan conservé. La copie est refaite dès que diffère le contenu de la source,
la version du format, la version de Tabalyst, la profondeur de découverte (JSON) ou la recherche
de l’en-tête (Excel). Elle est jetable et n’est jamais lue quand un fichier Inspect existe à
côté de la source.

## Fichiers Inspect des classeurs (sorte `excel`)

`tabalyst inspect sales.xlsx` écrit `sales.xlsx-inspect.json` avec le même premier niveau, les
mêmes zones et les mêmes règles de lecture que ci-dessus. Seuls `inspect.kind` (`excel`),
`source.format` (`excel`), `detection` et `config` diffèrent.

```json
{
  "format": "tabalyst.inspect",
  "format_version": "0.2.0",
  "format_revision": 1,
  "inspect": {
    "kind": "excel",
    "tabalyst_version": "0.7.0",
    "generated_at": "2026-10-06T12:00:00Z",
    "note": "..."
  },
  "source": {
    "name": "sales.xlsx",
    "format": "excel",
    "size_bytes": 13344,
    "sha256": "35657227..."
  },
  "detection": {
    "scope": {"structure": "complete", "header_scan_rows": 50},
    "workbook": {"sheets": 3, "tables": 0},
    "candidates": [
      {
        "path": "$.Orders", "kind": "sheet", "sheet": "Orders",
        "visible": true,
        "range": "A4:I124", "header_row": 4, "elements": 120, "eligible": true,
        "observation": {
          "columns": 9, "column_names": ["order_id", "..."],
          "blank_rows": 0, "merged_ranges": 0
        }
      },
      {"path": "$.Notes", "kind": "sheet", "sheet": "Notes", "visible": true,
       "elements": 0, "eligible": false, "ineligible_reason": "no_header"}
    ],
    "selection": {
      "path": "$.Orders", "basis": "dominant_candidate", "over": "$.Regions"
    }
  },
  "warnings": [],
  "config": {"structure": {"dataset_path": "$.Orders", "header_row": null}}
}
```

### `detection` d’un classeur

| Clé | Signification |
| --- | --- |
| `scope.structure` | Toujours `complete` : toutes les feuilles et tous les tableaux sont lus. |
| `scope.header_scan_rows` | Lignes où chercher l’en-tête d’une feuille, à partir de sa première ligne remplie (50). |
| `scope.candidates` | `truncated` quand plus de 100 candidats ont été trouvés. Absent sinon. |
| `workbook` | Le nombre de feuilles (`sheets`) et de tableaux nommés (`tables`). |
| `candidates` | Les feuilles et les tableaux nommés, dans l’ordre du classeur ; les tableaux d’une feuille la suivent. |
| `selection` | Le tableau proposé, ou aucun. |

| Clé d’un candidat | Signification |
| --- | --- |
| `path` | `$.Sheet` pour une feuille, `$.Sheet.Table` pour un tableau nommé ; un nom qui n’est pas un identifiant simple se met entre guillemets, `$["Q1 2026"]`. |
| `kind` | `sheet` ou `table`. |
| `sheet`, `table` | Les noms ; `table` seulement pour un tableau nommé. |
| `visible` | `false` pour une feuille masquée, et pour les tableaux qu’elle contient. |
| `range` | Plage A1 de l’en-tête et des données, comme `A4:I124`. Absent sans tableau. |
| `header_row` | La ligne d’en-tête de la feuille, comptée à partir de 1. Absent sans tableau. |
| `elements` | Lignes de données remplies ; `0` pour un candidat qui n’en a pas. |
| `eligible` | `true` quand le candidat a un en-tête et au moins une ligne de données. |
| `ineligible_reason` | Seulement s’il n’est pas éligible : `no_cells`, `no_header`, `no_data_rows` ou `has_tables`. |
| `observation` | `columns`, `column_names` (les 100 premiers), `blank_rows` parmi les données et `merged_ranges` dans le tableau. Absent sans tableau. |

Une feuille qui contient des tableaux nommés n’est pas éligible (`has_tables`) : ses tableaux le
sont. `selection.basis` prend les valeurs de la sorte JSON qui ont un sens pour un tableau :
`only_eligible_candidate`, `dominant_candidate` (le plus grand tableau éligible a au moins 10
fois les lignes de données du suivant, donné dans `selection.over`), `ambiguous`,
`no_eligible_candidate` et `candidates_truncated`. Les feuilles masquées n’entrent en jeu que si
aucun tableau visible n’est éligible. Les noms des feuilles ne jouent aucun rôle, et une égalité
ne sélectionne jamais.

### Avertissements d’un classeur

Les entrées ont les clés de la sorte JSON. `ambiguous_collections`, `no_collection` (`reason`
`no_eligible_table`), `candidates_truncated`, `candidate_not_eligible`,
`candidate_not_eligible_truncated`, `configured_path_not_found` et `source_name_mismatch` sont
émis comme pour JSON. Cinq codes sont propres aux classeurs, tous au niveau `warning`, avec le
`path` du tableau et un `count` :

| Code | Quand |
| --- | --- |
| `blocks_not_split` | Des lignes vides se trouvent parmi les données d’une feuille ; `count` des lignes vides. |
| `duplicate_headers` | L’en-tête répète des noms ; `count` des noms répétés. |
| `blank_headers` | L’en-tête laisse des cellules vides ; `count` des cellules vides. |
| `merged_cells` | Des plages fusionnées se trouvent dans les données ; `count` des plages. |
| `multi_level_header` | Des cellules fusionnées se trouvent sur la ligne d’en-tête ; `count` des plages. |

### `config` d’un classeur

| Clé | Type | Valeur si omise | Écrit par Inspect |
| --- | --- | --- | --- |
| `structure.dataset_path` | chaîne ou `null` | `null` : non décidé | La sélection, ou `null` |
| `structure.header_row` | entier ou `null` | `null` : la ligne détectée | `null` |

- `structure.dataset_path` est un chemin absolu dont le classeur est la racine, avec une ou deux
  clés : `$.Sales` pour une feuille, `$.Sales.Orders` pour un tableau nommé de cette feuille.
  Des chemins égaux écrits différemment sont le même chemin (`$["Sales"]["Orders"]` est
  `$.Sales.Orders`). Un chemin qui se termine par `[]`, qui a trois clés ou qui ne commence pas
  par `$` est refusé.
- `structure.header_row` est un numéro de ligne compté à partir de 1 (un entier d’au moins 1 ;
  une chaîne, un booléen ou `0` est refusé) qui remplace la ligne d’en-tête détectée d’une
  feuille. Il ne s’applique pas à un tableau nommé. Un nouveau fichier le prend dans le
  `scan.excel.header_row` d’un fichier `--config`, et écrit `null` quand il n’y en a pas.
- `flatten`, `arrays` et `errors` n’existent pas pour un classeur, et une clé inconnue est une
  erreur qui la nomme, comme dans la sorte JSON.

`tabalyst scan` et `tabalyst report` appliquent `config` comme les réglages `excel.dataset_path`
et `excel.header_row` de la
[configuration du scan](../reference/configuration.md#réglages-du-scan). Un fichier Inspect écrit
pour une autre sorte que celle de la source, comme un fichier Inspect JSON à côté d’un classeur,
n’est pas remplacé en silence : `tabalyst inspect --force` le remplace.
