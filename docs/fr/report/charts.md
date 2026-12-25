---
title: "Pages de graphiques d’un rapport"
description: "Ce que montrent les pages de graphiques écrites par tabalyst report --details (graphique UpSet des valeurs manquantes et page complète des relations), comment les lire, et pourquoi elles chargent Apache ECharts depuis un CDN."
---

`--details` écrit, à côté du rapport, les pages de chaque colonne et les **pages de
graphiques** : des pages interactives de ce que la seconde lecture a compté et déduit sur toutes
les lignes (`charts-missing.html` pour les combinaisons de valeurs manquantes et
`charts-relationships.html` pour toutes les relations entre colonnes).

```console
tabalyst report customers.csv --details
```

```text
customers.html
customers/charts-missing.html
customers/charts-relationships.html
customers/col-01-id.html
...
```

`--details` lance la [seconde lecture](../scan/deep.md) comme `--deep` : la commande demande
d’abord confirmation quand elle est coûteuse, `--yes` saute la question, et hors d’un terminal
une lecture coûteuse s’arrête avec le code de sortie `3` sans `--yes`. Avec
`{"deep": {"mode": "off"}}` dans la configuration, `--details` est une erreur.

## Valeurs manquantes : `charts-missing.html`

Une section par jeu de données du rapport, avec l’ancre du jeu de données
(`charts-missing.html#rows` pour un fichier CSV). Chaque section montre :

- **Trois chiffres** : les enregistrements qui ont toutes leurs valeurs, ceux à qui il en manque
  au moins une, et les combinaisons vues.
- **Les blocs** : les plus grands groupes de colonnes manquantes ensemble, avec les mêmes
  phrases que la carte du rapport, par exemple (en anglais) :

```text
date_reclamation, montant_reclamation and reclamation_status go missing together: 85,760 records lack all three, at least 97.1% of the records that lack any one of them.
```

- **Un graphique UpSet.** Les barres du haut comptent les enregistrements de chaque
  combinaison ; les points en dessous nomment ses colonnes ; les barres de gauche comptent les
  enregistrements à qui il manque chaque colonne. Chaque enregistrement est dans une seule
  combinaison, donc la somme des barres du haut est le nombre d’enregistrements à qui il manque
  une valeur. Le graphique dessine les 20 premières combinaisons ; triez-les par nombre
  d’enregistrements ou de colonnes, et affichez toutes les combinaisons, celles de deux colonnes
  ou plus, ou celles qui contiennent une colonne donnée. Sur un écran étroit, il devient une
  barre par combinaison.
- **Les tableaux** : toutes les combinaisons listées par la seconde lecture, avec leurs
  colonnes, leurs enregistrements et leur part, puis les colonnes qui ont des valeurs
  manquantes, chacune avec un lien vers sa page. Les tableaux contiennent tous les chiffres du
  graphique.

Une combinaison est l’ensemble exact des colonnes sans valeur d’un enregistrement : un
enregistrement sans téléphone ni référence, et dont toutes les autres valeurs sont présentes,
est dans la combinaison *phone, ref*, pas dans *phone* ni dans *ref*. « Manquante » veut dire
une cellule vide, faite d’espaces, ou un marqueur de valeur nulle de la configuration, comme le
compte le scan. Les nombres sont exacts. Quand un fichier a plus de combinaisons que
`deep.missing.max_patterns`, les enregistrements des suivantes sont comptés ensemble et la page
le dit. Voir
[Combinaisons de valeurs manquantes](../scan/deep.md#combinaisons-de-valeurs-manquantes).

Le rapport mène à cette page depuis la carte des *colonnes manquantes ensemble* du jeu de
données et depuis sa navigation ; une page de colonne y mène quand la colonne a des valeurs
manquantes. Aucune page n’est écrite quand aucun jeu de données n’a deux colonnes avec des
valeurs manquantes ; la commande dit pourquoi :

```text
Warning [customers.csv]: no chart of the missing values for rows: fewer than two columns lack a value
```

## Relations : `charts-relationships.html`

Alors que la section **Relations** du rapport principal garde au plus cinq cartes principales et
résume les liens secondaires, `charts-relationships.html` montre toutes les relations déduites
de chaque jeu de données (`charts-relationships.html#rows` pour un fichier CSV), sans
troncature :

- **Bandeau de synthèse** : nombre d’équivalences `1-1`, de relations catégorielles `Primary`
  (principales) et `Secondary` (secondaires), de corrélations entre nombres
  (`Numeric correlations`) et d’analyses `Withheld` (masquées) quand des colonnes sont masquées
  ou cachées.
- **Graphe interactif des relations** : un graphe ECharts construit à partir des données déjà
  calculées du profil, qui relie les équivalences `1-1`, les relations catégorielles `primary`
  et `secondary`, et les corrélations entre nombres. Sur un écran de moins de 600 px, il devient
  des barres horizontales de synthèse.
- **Équivalences de valeurs `1-1`** : toutes les bijections exactes entre colonnes, avec leur
  représentant canonique et leur nombre de valeurs distinctes.
- **Barre de filtres et de tri dans le navigateur** : filtrez les cartes par rang (`All`,
  `Primary`, `Secondary`), sorte de relation, caractéristique (`value`, `pattern`, `prefix`,
  `length`) ou nom de colonne, et triez par ordre du JSON, V de Cramér, gain, pureté ou nombre
  d’exceptions. Les filtres et le tri portent sur des attributs déjà écrits dans la page, sans
  recalculer de statistiques.
- **Cartes principales et secondaires** : toutes les cartes `primary` dépliées avec leur tableau
  croisé complet, toutes les lignes d’exception listées, toutes les règles candidates et les
  règles contrôlées ; toutes les cartes `secondary` dans leur propre section, avec le motif de
  leur rang, un renvoi à la carte principale, et des tableaux, exceptions et règles repliés.
- **Corrélations entre nombres** : un tableau complet du `r` de Pearson, de `r²`, de la pente,
  de l’ordonnée à l’origine, de l’estimation du rang de Spearman quand elle existe, de la force,
  des paires communes et des notes.

Chaque nom de colonne mène à la page de la colonne (`col-NN-*.html`), et chaque page de colonne
concernée et non masquée renvoie à `charts-relationships.html`. Les colonnes dont `exposure`
vaut `mask` ou `hide` ne figurent jamais dans les tableaux, les cartes, les données des
graphiques ni les liens vers les pages de colonne. Quand aucun jeu de données n’a de relation
disponible, aucun fichier n’est écrit et la commande explique pourquoi :

```text
Warning [customers.csv]: no relationships chart for rows: no categorical relationship or numeric correlation met the reporting criteria
```

## Une bibliothèque depuis un CDN

Les pages de graphiques dessinent avec [Apache ECharts](https://echarts.apache.org/), chargé
depuis jsDelivr. L’adresse nomme une version précise et la page vérifie le fichier avec son
empreinte, donc il ne peut pas être remplacé ; aucune donnée du rapport n’est envoyée, et la
page demande au navigateur de ne pas envoyer son adresse. Le rapport lui-même et les pages de
colonne ne chargent rien de l’extérieur et se lisent sans réseau.

Sans réseau, ou derrière un proxy qui bloque le CDN, un message prend la place de chaque
graphique et les tableaux restent : ils contiennent les mêmes chiffres.
