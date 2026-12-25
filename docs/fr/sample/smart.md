---
title: "Échantillon intelligent"
description: "Créez un échantillon CSV qui couvre toutes les valeurs des petites colonnes, les extrêmes et les cas étranges d’un fichier avec tabalyst sample --smart, et lisez ce qu’il couvre."
---

`--smart` (forme courte de `--sample-method smart`) est la méthode recommandée. Elle garde la
diversité du fichier, pas ses proportions.

```console
tabalyst sample customers.csv --smart --rows 1000
```

Elle écrit trois fichiers à côté de la source :

| Fichier | Contenu |
| --- | --- |
| `customers.sample.csv` | L’échantillon : en-tête, ordre des colonnes, valeurs brutes des cellules et encodage de la source |
| `customers.sample.json` | Le [compte rendu](format.md) : ce que l’échantillon visait et ce qu’il couvre |
| `customers.sample.html` | Une page construite à partir du seul compte rendu, en anglais : couverture par famille et pondérée, cibles non couvertes avec la raison, nombres exacts du plan. `--no-html` la supprime |

## Ce qu’il garde

Un échantillon aléatoire peut manquer une valeur présente une fois sur un million de lignes. Un
échantillon intelligent garde :

- toutes les valeurs d’une colonne qui en a peu ;
- les textes les plus courts et les plus longs, les nombres les plus petits et les plus grands ;
- chaque forme et chaque format de date ;
- les cas que le scan a trouvés étranges.

Ses proportions ne sont pas celles du fichier : n’estimez jamais la population à partir de lui.

## Ce qu’il coûte

- Il a besoin du [scan](../scan/index.md) du fichier. Un scan conservé et à jour est réutilisé
  (1 lecture) ; sinon le fichier est d’abord scanné et la commande le dit (2 lectures au plus).
- Il ne lance jamais de [seconde lecture](../scan/deep.md) de lui-même. Si elle existe et
  qu’elle est à jour, elle sert à mieux connaître les nombres, les formes et les relations entre
  colonnes.
- Quand l’estimation atteint deux minutes, la commande la montre et demande confirmation avant
  de commencer. Hors d’un terminal, elle ne demande jamais : elle s’arrête avec le code de
  sortie 3, sauf si vous passez `--yes`.
- Il ne lit que les fichiers CSV.

## Comment les lignes sont choisies

1. **Les cibles.** Le scan liste ce qui mérite de figurer dans l’échantillon, avec un poids pour
   chaque cible. Une cible rare pèse plus qu’une fréquente, jusqu’à un plafond. Les valeurs
   d’une colonne dont toutes les valeurs sont connues sont **obligatoires**. Vous pouvez lire le
   [plan](../scan/plan.md#plan-dun-échantillon-intelligent) à l’avance.
2. **Les candidates.** Pendant la lecture du fichier, la commande garde quelques lignes
   candidates par cible dans une mémoire bornée, plus une réserve de lignes ordinaires choisies
   par un hachage de leur position avec une graine. Une ligne qui couvre plusieurs cibles n’est
   gardée qu’une fois.
3. **La couverture.** Elle choisit les lignes qui couvrent le plus de poids pas encore couvert,
   les cibles obligatoires d’abord, puis complète avec des lignes ordinaires. Les lignes sont
   écrites dans l’ordre du fichier, entières, sans colonne ajoutée.

Le choix est une heuristique sur un ensemble borné de candidates. Il mesure sa couverture et ne
promet pas d’optimum.

- **Réserve :** par défaut, un cinquième de la taille est gardé pour des lignes ordinaires
  (`smart.reserve_share`), et cède la place aux cibles obligatoires quand la taille est petite.
  La commande affiche sous `Reserve` les lignes ordinaires que l’échantillon contient au final.
  Elles remplissent aussi la place laissée par les cibles, donc leur nombre peut dépasser un
  cinquième. Sur le fichier de 3 000 lignes de l’exemple ci-dessous, il est de 0 pour 100
  lignes, 63 pour 200, 157 pour 300 et 447 pour 600 (graine 42).
- **Trop petit pour toutes les cibles :** les plus lourdes l’emportent, et le compte rendu liste
  les autres avec la raison.
- **Sortie de la commande :** cibles couvertes, cibles obligatoires couvertes, lignes ordinaires
  gardées et lectures du fichier.
- **Graine :** la même graine donne le même fichier. `--seed` change le choix entre candidates
  égales et les lignes ordinaires. Par défaut, c’est la graine du scan.

## Exemple

Dans le fichier `insurance-customers.csv` des exemples (3 000 lignes), 15 colonnes ont 50
valeurs ou moins : 146 valeurs distinctes en tout, une cellule vide comptant pour une valeur. Un
échantillon intelligent de 100 lignes les garde toutes. Un échantillon aléatoire de la même
taille et de la même graine en manque 49.

```console
tabalyst sample insurance-customers.csv --smart --rows 100 --seed 42
tabalyst sample insurance-customers.csv --sample-method random --rows 100 --seed 42
```

| Lignes | Valeurs manquées (intelligent) | Valeurs manquées (aléatoire) |
| --- | --- | --- |
| 100 | 0 | 49 |
| 40 | 9 | 69 |
| 20 | 40 | 81 |

La commande affiche les cibles obligatoires qu’elle a couvertes (`Mandatory: 137 of 146 covered`
pour 40 lignes) : comparez-les avec ce qu’il vous fallait. Les nombres dépendent de la graine :
à 100 lignes, un échantillon aléatoire manque 43 de ces valeurs avec la graine par défaut et 48
avec `--seed 1` ; à 40 lignes, un échantillon intelligent en manque 9 avec la graine par défaut
et 12 avec `--seed 18`.

## Des cibles au-delà des valeurs

| Cible | Couverte par |
| --- | --- |
| Cellules vides | Une ligne avec une cellule vide, pour garder une rare absence dans une colonne sinon remplie (un identifiant obligatoire) |
| Ligne répétée | Une ligne qui en répète une précédente. Au moins une ligne de ce genre, pas une par groupe de copies |
| Remarques du scan | Une cellule avec des espaces autour ou à l’intérieur, un texte d’une longueur rare, et chaque groupe de variantes d’une même valeur (même nom, autres majuscules ou accents). Un groupe est couvert par une variante autre que la plus courante. Au plus 20 cibles de ce genre par colonne, les plus grands groupes d’abord |
| Caractère inattendu | Un texte qui le contient, par colonne, seulement quand peu de textes l’ont |
| Valeurs présentes une seule fois | Une cible par colonne (la queue de la distribution, où se cachent les fautes de frappe) : l’échantillon garde l’une d’elles, pas toutes. Une colonne dont les valeurs sont presque toutes différentes, comme un identifiant, n’en a pas |
| Pires cas | Les lignes qui montrent le plus d’anomalies à la fois. Jusqu’à `smart.worst_rows` lignes (3 par défaut, au plus un vingtième de la taille), comptées dans `by_worst` |

Une ligne répétée est reconnue parce que la sélection calcule l’empreinte de chaque ligne comme
le scan. Comme le scan, elle cesse de retenir les empreintes à `limits.max_tracked_records`, et
la copie d’une ligne qu’elle ne retient plus passe inaperçue.

### Fautes de frappe d’une catégorie

Une valeur fréquente accompagnée de valeurs rares à une modification près (`Longueuuil` à côté
de `Longueuil`) reçoit une cible, couverte par une ligne qui contient l’une de ces valeurs
rares.

- **Condition :** le nombre exact de chaque valeur de la colonne de texte, venu du scan ou de la
  seconde lecture, pour au plus `smart.max_exact_values` valeurs.
- **Valeur fréquente :** au moins 10 lignes, et au moins dix fois les lignes de chaque valeur rare.
- **Valeur rare :** au plus 2 lignes et au moins 4 caractères. Aucun texte ne dépasse 64 caractères.
- **Pas une faute de frappe :** une différence de majuscules, d’accents ou d’espaces est une
  variante.
- **Budget :** au plus `smart.near_share` des lignes demandées (8 % par défaut), partagées à
  tour de rôle entre les colonnes. Aucune quand la taille est trop petite pour les cibles
  obligatoires.
- **Colonnes sautées :** une colonne de 100 valeurs ou moins a une cible obligatoire pour chaque
  valeur, donc aucune cible de ce genre. Le plan compte les groupes que ses limites écartent.

## Options

- Une taille est obligatoire (`--rows` ou `--percent`), comme pour les autres méthodes.
- `--smart` et `--sample-method smart` veulent dire la même chose. `--smart` ne se combine pas
  avec un autre `--sample-method`, et l’un des deux est obligatoire.
- `--yes` et `--no-html` n’appartiennent qu’à `smart`.
- `--field` et `--max-strata` n’appartiennent qu’à [`stratified`](stratified.md) : les cibles
  viennent du scan, pas des champs que vous nommez.
- Une option que la méthode choisie ne lit pas est une erreur (code de sortie 2), jamais ignorée
  en silence.
- Les réglages fins (candidates par cible, part de lignes ordinaires, mémoire) n’ont pas
  d’option en ligne de commande. Ils sont dans les
  [réglages `smart`](../reference/configuration.md#réglages-de-léchantillon-intelligent) du fichier de configuration,
  donné avec `--config`.

## Limites

- Le compte rendu nomme précisément ce qu’il couvre : le catalogue des cibles du plan, pas tous
  les phénomènes des données. Un phénomène rare pour lequel le scan n’a pas de cible peut
  manquer.
- Les pourcentages s’arrondissent à la ligne entière supérieure. Voir
  [Tabalyst Sample](index.md) pour les tailles, l’emplacement des sorties et les formats de CSV.
