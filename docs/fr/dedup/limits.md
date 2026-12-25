---
title: "Exactitude, mémoire et limites"
description: "Pourquoi un résultat complet de Dedup est exact, comment fonctionnent le budget de mémoire et le passage sur disque, la limite de 10 000 000 d’enregistrements, la place des fichiers temporaires et des sorties, et les durées mesurées."
---

Un résultat de Dedup avec `Status: COMPLETE` est exact : les nombres et les fichiers CSV sont
ceux d’une comparaison de toutes les cellules de toutes les lignes. Tabalyst ne donne jamais de
nombre approché de doublons dans Dedup. Quand il manque quelque chose pour être exact (mémoire,
disque, source modifiée), la source échoue avec une `reason` et ne publie aucun CSV, au lieu de
publier un résultat qui pourrait être faux.

Les chiffres de cette page ont été mesurés sur une seule machine (un processeur d’ordinateur
portable à 24 threads, 31 Go de mémoire, un disque NVMe, Windows 11, Python 3.12). Ils donnent
un ordre de grandeur ; ce ne sont pas des garanties, et ils peuvent changer avant Tabalyst 1.0.

## Comment Dedup reste exact

- **Des lignes entières.** L’identité d’une ligne est la liste de ses cellules décodées. Dedup
  garde l’identité complète de chaque ligne distincte et la compare à chaque nouvelle ligne. Il
  ne décide jamais que deux lignes sont égales parce qu’une empreinte courte correspond.
- **Deux lectures.** Dedup lit la source une fois pour compter, puis une seconde fois pour
  écrire les fichiers CSV, seulement s’il y a un doublon. Une source sans doublon est lue une
  fois.
- **Une source stable.** La taille et la date de modification sont comparées au début et à la
  fin de chaque lecture, et le SHA-256 des deux lectures doit être le même. Une source qui
  change pendant le travail de Dedup échoue avec `source_changed` et ne publie rien.
- **Des nombres vérifiés.** Les lignes de chaque sortie sont comparées aux nombres de la
  première lecture avant la publication des fichiers. Un désaccord arrête l’exécution avec
  `unexpected_error`.

## Limite de lignes

Une source peut contenir 10 000 000 d’enregistrements de données par défaut ; l’en-tête n’est
pas compté. `--max-rows` (ou `dedup.max_rows`) change la limite, qui doit être d’au moins 1.
Exactement `max_rows` enregistrements sont permis. À l’enregistrement suivant, la source échoue
avec `row_limit_exceeded` : aucun CSV n’est publié, et le compte rendu d’échec consigne la
limite et `records_read`, avec `certified` à `false`. Les autres fichiers du lot continuent. Les
nombres d’une source en échec ne sont pas donnés, puisqu’ils ne seraient pas complets.

Un enregistrement est un enregistrement CSV, pas une ligne de texte : une cellule avec un saut
de ligne appartient à un seul enregistrement. Une cellule de plus de 131 072 caractères, la
limite du module `csv` avec lequel Tabalyst lit, fait échouer la source avec `invalid_csv`,
comme pour `tabalyst sample`.

## Budget de mémoire

Dedup garde en mémoire les lignes qu’il a vues, et passe sur disque quand elles prennent trop de
place. `--memory-budget-mb` (ou `dedup.memory_budget_mb`) règle le budget en Mio, 512 par défaut
et au moins 1. Il compte les octets des lignes conservées plus un coût fixe par ligne, jamais la
mémoire du processus, donc le même fichier mène au même choix sur toutes les machines. Des
lignes de peu de colonnes restent en mémoire jusqu’à environ 2,5 à 3,3 millions de lignes
distinctes avec le budget par défaut.

Quand le budget est atteint, la commande le dit, par exemple
`memory budget reached at record 3,100,000, continuing on disk`, et continue sans perdre une
ligne. Le compte rendu consigne alors `run.storage_mode` `disk` au lieu de `memory`. Le résultat
ne dépend pas du mode. Sur le même fichier, le passage par le disque prend de 1,6 à 2,7 fois
plus de temps que la mémoire.

La mémoire de travail d’une exécution reste sous le budget plus environ 150 Mio, en mémoire
comme sur disque. Un budget de 1 Mio s’exécute dans environ 70 Mio. Pour garder en mémoire, ce
qui est plus rapide, des fichiers d’environ 9 millions de lignes courtes distinctes au plus,
donnez davantage :

```console
tabalyst dedup big.csv --memory-budget-mb 2048
```

La mémoire n’est utilisée que si le fichier en a besoin. Si vous donnez un budget que la machine
n’a pas, c’est le système qui décide, pas Tabalyst.

## Disque temporaire

Le passage sur disque utilise une base SQLite temporaire dans un dossier privé du dossier
temporaire du système. Utilisez `--temp-dir` pour la placer sur un volume qui a de la place. Le
dossier est supprimé quand l’exécution se termine, est interrompue ou échoue, et avant le début
de la seconde lecture.

Prévoyez environ la taille des lignes distinctes plus 20 à 50 octets pour chacune, et gardez
64 Mio libres : 0,7 Gio pour 10 millions de lignes distinctes de 4 cellules, 2,7 Gio pour 10
millions de lignes de 20 cellules. Avant le passage sur disque et après chaque validation, Dedup
vérifie l’espace libre. S’il n’y en a pas assez, ou si le dossier est absent, illisible ou est
un fichier, la source échoue avec `insufficient_disk_space` ou `storage_unavailable`, les
fichiers temporaires sont supprimés et rien n’est publié.

## Disque pour les sorties

Les fichiers CSV sont écrits à côté de la source (ou dans `-d`). Les trois fichiers ensemble
prennent au plus environ deux fois la taille de la source, et moins quand il y a peu de
doublons. Les sorties sont d’abord écrites dans des fichiers temporaires de ce dossier :
prévoyez donc qu’elles existent en double au moment où elles remplacent un résultat précédent.

Dedup ne vérifie pas l’espace nécessaire aux sorties avant de commencer. Si le volume se remplit
pendant la seconde lecture, la source échoue avec `insufficient_disk_space` et ne publie rien,
ce qui peut arriver après une première lecture de plusieurs minutes sur un très gros fichier.

## Durées mesurées

Lignes de 4 cellules (environ 50 octets), budget par défaut, 25 % de copies en trop. `Mode` est
le mode de stockage de la première lecture.

| Enregistrements | Mode | Durée | Pic de mémoire (working set) | Source | Sorties |
| ---: | --- | ---: | ---: | ---: | ---: |
| 100 000 | mémoire | 0,3 s | 75 Mio | 5 Mio | 6 Mio |
| 1 000 000 | mémoire | 3,5 s | 210 Mio | 50 Mio | 68 Mio |
| 5 000 000 | disque | 34 s | 527 Mio | 264 Mio | 361 Mio |
| 10 000 000 | disque | 96 s | 596 Mio | 535 Mio | 733 Mio |

Des lignes plus larges coûtent plus par enregistrement : 10 millions d’enregistrements de 20
cellules (3,0 Gio) ont pris 3,5 minutes. La seconde lecture est la plus coûteuse pour les lignes
larges et les textes longs, car écrire trois fichiers CSV coûte plus que lire. Les durées
varient d’environ 40 % entre des exécutions identiques.

Le sort d’une source déjà traitée est décidé en une seconde environ, même si elle est grosse,
car seules sa taille et sa date de modification sont comparées. Avec `--verify-content`, la
source et les sorties sont lues et leur empreinte calculée, donc la durée croît avec leur
taille.

## `--verbose`

`--verbose` ajoute au résumé le mode de stockage, les lectures, les durées et le pic de mémoire.
Le pic de mémoire est mesuré en suivant chaque allocation de Python, ce qui rend la première
lecture deux à quatre fois plus lente et double la mémoire utilisée. Utilisez cette option pour
comprendre une exécution, pas pour la chronométrer. Le pic mesuré est dans
`run.memory_peak_bytes` du compte rendu, `null` sinon.

## Ce que ces chiffres ne sont pas

- Ils ne promettent pas une durée. Tabalyst décide avec des budgets d’octets et
  d’enregistrements, jamais avec une horloge, et une durée estimée ne sert qu’aux messages.
- Le budget de mémoire n’est pas une limite de la mémoire du processus : il ne compte ni
  l’interpréteur, ni les tampons, ni les deux tableaux de bits qui marquent les enregistrements
  (environ 2,5 Mo pour 10 millions d’enregistrements).
- Dedup ne lit que les fichiers CSV.
