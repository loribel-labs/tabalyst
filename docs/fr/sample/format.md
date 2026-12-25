---
title: "Format du compte rendu d’un échantillon intelligent"
description: "Ce que contient le compte rendu JSON écrit à côté d’un échantillon intelligent - le plan, les lignes choisies, la couverture par famille et pondérée, les cibles manquées et pourquoi - et comment le lire sans le prendre pour une garantie."
---

`tabalyst sample --smart` écrit `<stem>.sample.json` à côté de l’échantillon. C’est le compte
rendu de ce que l’échantillon visait et de ce qu’il couvre. Le document a
`format: "tabalyst.sample"`, `format_version: "0.2.0"` et son propre `format_revision`, qui vaut
`1`. Le format est expérimental tant que Tabalyst est en bêta. Le schéma JSON est
`tabalyst/schemas/tabalyst.sample.schema.json`, généré à partir des mêmes modèles que le
document.

```console
tabalyst sample customers.csv --smart --rows 1000
```

La commande écrit aussi `<stem>.sample.html`, une page produite à partir de ce seul document. La
page ne fait pas partie du format : elle n’ajoute rien que le JSON ne dise pas.

## Ce qu’il promet, et ce qu’il ne promet pas

- `coverage.scope` vaut `target_catalog` : la couverture est celle des cibles du plan. Un cas
  qu’aucune cible ne décrit peut manquer, et le compte rendu ne le sait pas.
- Les proportions de l’échantillon ne sont pas celles du fichier : les cas rares sont choisis
  exprès. N’estimez pas la population à partir de lui. Le membre `statements` le répète sous
  forme de codes (`catalog_not_population`, `proportions_not_population`,
  `heuristic_no_optimum`).
- Les lignes sont choisies par une couverture gloutonne d’un ensemble borné de candidates. La
  couverture est mesurée, aucun optimum n’est promis.

## Membres

| Membre | Contenu |
| --- | --- |
| `engine`, `source` | Le moteur et la source du [scan](../scan/format.md) sur lequel repose l’échantillon, tels qu’ils étaient |
| `request` | `method` (`smart`), `rows` (la taille demandée, d’après `--rows` ou `--percent`), `percent` s’il a été donné, et la `seed` du choix |
| `output` | Le fichier CSV écrit : `name`, `rows` (sans l’en-tête), `columns`, `encoding`, `delimiter` et `order: "source"` |
| `run` | `started_at`, `duration_seconds`, `timings` (`reading`, `selection`, `other`), `peak_memory_bytes`, `records_read`, `cells_read`, `source_verified` et `passes` |
| `plan` | Le [plan de l’échantillon intelligent](../scan/plan.md#plan-dun-échantillon-intelligent) suivi : cibles, poids, tailles, réserve, budget de candidates et lectures annoncées |
| `selection` | Comment les lignes ont été trouvées : `rows`, `by_cover`, `by_worst`, `by_reserve`, `shortfall`, la `reserve` et le `pool` |
| `coverage` | Ce que couvrent les lignes, plus bas |
| `statements` | Des codes qui disent pour quoi il ne faut pas prendre l’échantillon |
| `targets` | Une entrée par cible du plan, plus bas |

`run.passes` compte les lectures de la source qu’a coûtées l’échantillon : `scan` est vrai quand
aucun scan à jour n’était conservé et que le fichier a d’abord été scanné, et `total` ajoute la
sélection. La source est vérifiée : son empreinte, calculée pendant la lecture, est comparée à
celle du scan avant toute écriture, et un fichier qui a changé ne laisse aucune sortie.

### Sélection

Les lignes `by_cover` ont été choisies pour couvrir des cibles. Les lignes `by_worst` sont
celles qui montrent le plus de poids d’anomalies à la fois (au plus `smart.worst_rows` d’entre
elles et un vingtième de la taille), gardées même quand leurs cibles sont déjà couvertes. Les
lignes `by_reserve` sont des lignes ordinaires, choisies par un hachage de leur position avec
une graine. `reserve.planned` est la part accordée par le plan (20 % de la taille par défaut,
moins quand les cibles obligatoires ont besoin de la place) ; `reserve.taken` est ce que
contient l’échantillon, davantage quand les cibles ont demandé moins de lignes que prévu, et
`reserve.adjusted` le dit. `shortfall` est le nombre de lignes qui manquent à la taille demandée
quand le budget a gardé trop peu de lignes candidates ; il vaut 0 dans une exécution normale.

`pool` dit ce que la lecture a gardé en mémoire : au plus `per_target` candidates par cible, les
`candidate_rows` gardées, leur `peak_bytes` en texte source, le `budget_bytes` et les
`refused_rows` que le budget a écartées. Une ligne est gardée entière : l’échantillon ne
contient jamais d’aperçu ni de ligne tronquée.

### Couverture

| Membre | Contenu |
| --- | --- |
| `defined` | Les cibles du plan |
| `evaluable` | Celles que l’échantillon pouvait tester sur une ligne. Les autres sont `not_evaluable` (comme une ligne en double, qui demande l’empreinte de toutes les lignes) ou `unresolved` |
| `observed` | Les cibles évaluables qu’au moins une ligne de la source couvre |
| `covered` | Les cibles évaluables qu’au moins une ligne de l’échantillon couvre |
| `weighted` | Les poids `total` et `covered` des cibles évaluables, et leur `share` |
| `mandatory` | Les cibles obligatoires : `defined`, `covered`, et les identifiants encore `missing` |
| `families` | Les mêmes nombres pour chaque famille de cibles |
| `missing` | Les cibles non couvertes les plus lourdes, les obligatoires d’abord, 20 au plus, chacune avec sa `reason` ; `missing_total` les compte toutes |
| `verification` | Les cibles dont le plan a compté exactement les lignes, comparées à ce que la lecture a trouvé |

Une cible n’est pas couverte pour l’une de ces raisons :

- `size` : l’échantillon est trop petit, et des cibles plus lourdes ont pris les lignes ;
- `budget` : le budget de lignes candidates a écarté ses lignes ;
- `not_observed` : aucune ligne de la source ne la couvre. Le scan ne pouvait pas toujours le
  savoir : une classe de largeur égale entre le minimum et le maximum peut être vide.

`verification` est la preuve que les tests s’accordent avec le scan. Pour chaque cible dont le
plan connaît exactement la fréquence, la lecture compte les lignes qui la couvrent. `checked`
cibles ont été comparées, `agreed` d’entre elles concordent, et `disagreed` liste les
identifiants qui diffèrent. Une différence est un défaut à signaler, pas une propriété de vos
données.

### Cibles

Chaque entrée de `targets` a l’`id` d’une cible du plan et son `status` :

| Statut | Signification |
| --- | --- |
| `covered` | Au moins une ligne de l’échantillon la couvre |
| `not_covered` | L’échantillon ne la couvre pas ; `reason` dit pourquoi |
| `not_evaluable` | L’échantillon ne peut pas la reconnaître sur une ligne ; `reason` dit pourquoi |
| `unresolved` | Le plan la disait prête, mais ce à quoi elle renvoie n’était plus dans le scan |

Une entrée donne aussi `observed` (les lignes de la source qui couvrent la cible), `candidates`
(les lignes gardées pour elle) et, quand le plan l’a comptée exactement, `expected` et `agrees`.

## Journal des modifications du format

| Révision | Changement |
| --- | --- |
| 1 | Première révision, avec la famille de version 0.2.0 : le compte rendu d’un échantillon intelligent (`request`, `output`, `run`, `plan`, `selection`, `coverage`, `statements`, `targets`). Elle ouvre la famille ; les changements incompatibles sont permis pendant la bêta et consignés ici. Le plan intégré a les poids de base `missing`, `remark` et `character` (`plan.settings.weights.base`) et le réglage `worst_rows`, et `selection` a `by_worst`, depuis l’ajout des cibles de cellules vides, de remarques, de caractères et de valeurs rares et des pires lignes ; la révision reste à `1` tant que la famille n’est pas publiée. |
