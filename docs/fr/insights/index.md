---
title: "Tabalyst Insights"
description: "Ce que tabalyst insights écrit pour un fichier CSV, JSON, JSONL ou Excel - une page avec le tableau de toutes les colonnes et une page par colonne - et son lien avec tabalyst report."
---

Tabalyst Insights écrit un ensemble de pages web pour explorer les colonnes d’un fichier une par
une : une page principale avec le tableau de toutes les colonnes, et une page pour chaque
colonne. Il lit toujours le fichier deux fois : le scan, puis la
[seconde lecture](../scan/deep.md) qui compte exactement ce que le scan ne pouvait qu’estimer.

```console
tabalyst insights customers.csv
```

```text
Analyzed 3,000 rows and 34 columns.
Insights: D:\work\customers.insights.html
Second pass (forced): 160 analyses, 160 computed, 0 reused.
```

`--language fr` écrit les pages en français ; cette page cite leurs intitulés dans cette langue.
Voir [`tabalyst insights`](../reference/cli/insights.md#options).

La commande écrit, à côté de la source :

```text
customers.insights.html
customers.insights.json
customers.insights/col-01-filiale.html
customers.insights/col-02-id-client.html
...
executions.json
```

Ouvrez `customers.insights.html` dans un navigateur. Tout s’exécute sur votre ordinateur et les
pages se lisent sans connexion réseau ; seuls les graphiques interactifs en demandent une pour
charger leur bibliothèque (tous les chiffres restent dans un tableau accessible en dessous).

Tabalyst Insights donne un tableau de bord à chaque colonne de nombres, de dates, de catégories,
de textes et d’identifiants, avec des graphiques et des tableaux complets construits à partir du
profil JSON.

## La page principale

La page principale montre le tableau **Colonnes** du [rapport](../report/index.md), le même :
pour chaque colonne, ses valeurs manquantes, ses valeurs distinctes, son type déduit, son type,
ses erreurs de type, ses points à vérifier et des exemples. Filtrez les colonnes par nom,
n’affichez que celles qui ont des problèmes de qualité ou des observations, triez et filtrez
chaque en-tête. Chaque nom de colonne mène à sa page.

Un fichier JSON avec plusieurs jeux de données a un sélecteur de jeu de données, comme le rapport.

## La page d’une colonne

La page d’une colonne commence par son nom, sa position, son chemin et son type, lus en une
phrase, puis le nombre d’erreurs et de points à vérifier trouvés. Son **Résumé** donne :

- les valeurs analysables, les valeurs manquantes et le nombre exact de valeurs distinctes ;
- la médiane et l’étendue d’une colonne de nombres ;
- les constats, par sorte : erreurs, points à vérifier et remarques ;
- le type que lit Tabalyst, avec ses particularités et les types qu’il pourrait aussi être ;
- pour un identifiant, si chaque valeur est unique une fois les lignes copiées mises à part.

Une **colonne de nombres** ajoute cinq sections, chacune avec ses graphiques et, en dessous, les
tableaux qui contiennent tous les chiffres (les pages se lisent sans connexion réseau, mais les
graphiques en ont besoin, voir plus bas) :

- **Chiffres clés** : le total, la moyenne et la médiane, les quartiles, les valeurs extrêmes
  au-delà de 1,5 fois l’écart interquartile, le taux de remplissage et les valeurs distinctes.
- **Distribution** : l’histogramme à largeurs égales, à rapports égaux (logarithmique, pour les
  nombres positifs) et à effectifs égaux, avec la courbe cumulée et la médiane, la moyenne et
  les quartiles marqués. Les effectifs par classe sont exacts.
- **Par catégorie** : la moyenne, la médiane, le total ou le nombre des nombres pour chaque
  valeur des catégories qui les expliquent le mieux, et leur répartition à l’intérieur de chaque
  valeur. Jusqu’à 20 valeurs, chacune a une couleur, la même sur les deux graphiques ; au-delà,
  les barres sont d’une seule couleur et la répartition est dessinée pour les 20 plus grandes
  valeurs ([`insights.charts`](../reference/configuration.md#réglages-dinsights)). La légende
  reste affichée quand elle tient sur une ligne ; sinon **Légende** l’ouvre dans une boîte que
  vous pouvez déplacer. Le survol d’une barre ou d’une entrée de légende met sa courbe en
  avant ; un clic cache ou affiche la courbe, et les barres d’une courbe cachée s’estompent. Les
  titres nomment les colonnes et la mesure affichée. Une catégorie d’au plus 100 valeurs, comme
  une ville ou une probabilité de 0 à 100, a une barre par valeur, dans l’ordre pour une
  catégorie numérique ; une catégorie avec plus de valeurs montre ses 30 valeurs les plus
  fréquentes et `other`. Quand les noms des barres ne tiennent pas tous, ils sont cachés :
  resserrez le curseur sous le graphique jusqu’à ce qu’ils s’affichent, ou survolez une barre
  pour lire son nom. Les barres suivent l’ordre des noms ou des valeurs ; le bouton des plus
  grandes d’abord (« Largest first » en anglais) les trie selon la mesure affichée, la moyenne
  pour **Moyenne et médiane**. La répartition d’un nombre qui a peu de valeurs, comme une note
  de 3,0 à 5,0, est dessinée valeur par valeur. Elle montre une association, pas une cause.
- **Par date** : le total, la moyenne ou le nombre des nombres pour chaque mois, année, jour de
  la semaine et heure de chaque colonne de dates du fichier, avec un tableau pour chacun.
- **Tableaux détaillés** : toutes les classes de tous les histogrammes.

Une **colonne de catégories** (du texte, avec peu de valeurs distinctes) ajoute :

- **Par catégorie** (croisée avec des colonnes de nombres) : pour chaque colonne de nombres, la
  moyenne, la médiane, le total ou le nombre de ses nombres pour chaque valeur de la catégorie,
  et la part de sa variance que la catégorie explique. Une colonne de nombres avec peu de
  valeurs, comme une taille de mémoire, est les deux à la fois : sa page a les cinq sections des
  nombres, puis **Comme catégorie**.
- **Dans le temps** (croisée avec des colonnes de dates) : nombres exacts d’enregistrements par
  période pour chaque valeur de la catégorie, en lignes ou en barres empilées, avec le V de
  Cramér de l’association et un tableau par colonne de dates.

Une **colonne de dates** ajoute :

- **Dans le temps** : combien de dates tombent dans chaque jour, mois ou année, la première et
  la dernière date, un graphique qui peut aussi dessiner les autres colonnes de dates du
  fichier, et combien d’enregistrements ont à la fois la date et chaque colonne de nombres.
- **Nombres dans le temps** (croisée avec des colonnes de nombres) : le total, la moyenne ou le
  nombre de chaque colonne de nombres du fichier pour chaque mois, année, jour de la semaine et
  heure de la date, avec un tableau pour chacun.
- **Dans le temps par catégorie** (croisée avec des colonnes de catégories) : nombres exacts
  d’enregistrements par période pour chaque catégorie, en lignes ou en barres empilées, avec le
  V de Cramér de l’association et un tableau par colonne de catégories.
- **Durées écoulées** (associée à une autre colonne de dates de la même sorte) : la distribution
  de `second − first` en jours ou en secondes, les parts négative, nulle et positive, la
  moyenne, la médiane, l’étendue, les quantiles et l’histogramme.

Une **colonne de texte** (texte, contact, lieu, web et réseau, ou autre colonne non numérique
qui n’est pas seulement une catégorie) ajoute jusqu’à six sections :

- **Aperçu des textes** : valeurs totales et distinctes, longueurs des textes (min., max.,
  moyenne, médiane), et indicateurs de mots, de lignes, de chiffres ou d’unicité des empreintes
  quand ils sont calculés.
- **Longueurs et formes** : histogramme des longueurs (avec une échelle logarithmique quand elle
  est utile) et couverture des formes structurelles (occurrences et valeurs distinctes), appuyés
  par des tableaux complets.
- **Composition des textes** : classes de mots, de lignes et de part de chiffres pour les textes
  longs, avec les parts des écritures et des catégories Unicode et les caractères fréquents.
- **Valeurs et résidus** : valeurs les plus fréquentes, valeurs répétées ou empreintes de textes
  longs (`fingerprint_distinct`), et valeurs laissées de côté par les formes déduites ou les
  détecteurs fermés.
- **Formes sensibles** (seulement avec l’exposition `mask`) : masques de forme validés et
  classes de détecteurs fermées, sans montrer de valeur brute. Avec l’exposition `hide`, les
  sections de texte sont omises.
- **Tableaux croisés par catégorie** : tableaux croisés avec les colonnes de catégories non
  cachées, classés par V de Cramér corrigé.

Une **colonne d’identifiants** ajoute jusqu’à trois sections :

- **Unicité** : décomposition exacte des enregistrements et des identifiants (`Source records`,
  `Distinct IDs`, `Explained by duplicate rows`, `Residual repetitions`, `Missing IDs`, soit en
  français Enregistrements de la source, Identifiants distincts, Expliquées par les lignes en
  double, Répétitions résiduelles, Identifiants manquants), lecture « presque unique » et
  comparaison à la tolérance quand des répétitions existent entre des enregistrements distincts,
  et diagnostics de la preuve et de la source (`identifier_uniqueness`). Avec `mask` ou `hide`,
  seuls les nombres entiers et les codes de statut restent visibles.
- **Doublons** : copies de lignes entières du jeu de données (`duplicate_rows_count`) et valeurs
  d’identifiant répétées (valeurs masquées avec `mask` et omises avec `hide`).
- **Structure et formes** : distribution des longueurs, formes, résidus et tableaux croisés par
  catégorie quand les valeurs sont exposées, ou seulement les `sensitive_forms` validées avec
  `mask` (omises avec `hide`).

Un curseur sous un graphique en sélectionne une partie : un morceau de l’histogramme, de la
répartition dans les catégories, d’une liste de catégories trop longue pour leurs noms ou d’une
longue liste de périodes. La molette de la souris au-dessus du graphique zoome aussi. **Échelle
logarithmique** dessine les barres par catégorie ou par date sur un axe logarithmique, pour
qu’un total dix fois plus grand que les autres laisse le reste lisible ; un chiffre de 0 ou
moins n’y a pas de barre, et garde sa ligne dans le tableau. La répartition dans les catégories
suit les mêmes choix : la part de chaque catégorie (pour **Moyenne et médiane**), le nombre de
valeurs ou le total dans chaque classe, estimé à partir du milieu de la classe quand elle
contient plusieurs valeurs. Dans la vue par année, un clic sur une année ouvre la vue par mois
sur les douze mois de cette année.

Les graphiques chargent Apache ECharts depuis un CDN, dans une version précise vérifiée par son
empreinte ; aucune donnée du fichier ne quitte la page. Sans la bibliothèque, les tableaux
restent.

Des liens mènent à la colonne précédente, à la suivante et à la liste de toutes les colonnes.

## Le profil

`customers.insights.json` est le [profil JSON](../report/json-profile.md) que
`tabalyst report --deep` écrit pour le même fichier : le même format, avec les résultats de la
seconde lecture dans `analyses`. Les pages ne lisent que lui, jamais la source. Il peut contenir
plus de paires de colonnes que le rapport, car Insights en liste davantage (voir plus bas).

Insights et le rapport écrivent des fichiers de noms différents, donc les deux peuvent cohabiter
à côté de la même source : `customers.html` et `customers.json` appartiennent à
`tabalyst report`.

## La seconde lecture

Insights lance toujours la seconde lecture, comme `tabalyst report --deep`. Quand elle est
coûteuse (plusieurs minutes, ou plus de mémoire que le budget), Insights montre l’estimation et
demande d’abord ; `--yes` la lance sans demander, et hors d’un terminal une lecture coûteuse
s’arrête avec le code de sortie `3` sauf si `--yes` est donné. Une configuration qui règle
`deep.mode` à `off` est une erreur.

Insights liste jusqu’à 200 paires d’une catégorie et d’un nombre (le rapport en liste 20) et
jusqu’à 200 paires d’une date et d’un nombre (40), pour que chaque page montre les colonnes qui
l’expliquent. Il garde aussi, après les autres, les paires qui ne montrent aucun lien sur
l’échantillon que le plan lit d’abord : une colonne aux nombreuses valeurs, comme une ville,
peut n’en montrer aucun sur quelques centaines de lignes et expliquer quand même une part des
nombres du fichier entier. L’objet `insights` de la
[configuration](../reference/configuration.md#réglages-dinsights) change ces budgets. Le rapport
et Insights d’un même fichier partagent les résultats de la seconde lecture : celui qui passe en
second ne relit que les paires que le premier n’a pas calculées.

## Autres fichiers

```console
tabalyst insights orders.json
tabalyst insights shop.xlsx --collection Costs
tabalyst insights shop.xlsx --all-collections
tabalyst insights data/*.csv -d insights
```

Un fichier JSON, JSONL ou Excel écrit aussi `<name>.insights.html` ; `--all-collections` écrit
`<name>.<collection>.insights.html` pour chaque collection visible. Toutes les options sont dans
la [référence de la commande](../reference/cli/insights.md), et `tabalyst.generate_insights()`
fait la même chose depuis [Python](../reference/python-api/insights.md).
