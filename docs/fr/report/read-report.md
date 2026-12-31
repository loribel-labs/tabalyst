---
title: "Lire un rapport de Tabalyst"
description: "Lire chaque tableau et chaque indicateur d’un rapport de Tabalyst, avec son rôle, ses colonnes et ses limites."
---

**Tabalyst Report** analyse un jeu de données et crée un rapport HTML interactif et un
[profil JSON](json-profile.md). Ce guide suit les sections du HTML dans leur ordre d’affichage.
Consultez [Types et formes](../reference/types-and-patterns/index.md) pour la liste complète des
types déduits, des types de classification et des détecteurs.

```console
tabalyst report customers.csv
```

Cette page donne les noms des sections et des colonnes tels qu’ils apparaissent dans un rapport
en français, créé avec `--language fr`. Un jeu de données est l’ensemble des lignes d’un fichier
CSV, une collection JSON sélectionnée, les lignes d’un fichier JSONL qui sont des objets, ou une
feuille ou un tableau nommé d’un classeur Excel. En JSON, une colonne est en général le chemin
d’un champ simple, comme `address.city`. Les compteurs des sections portent sur ce jeu de
données. Les sections facultatives sur les nombres, les dates, les textes, les détecteurs, les
formes et les limites n’apparaissent que si elles ont des résultats à montrer.

## Comment les nombres sont qualifiés

Chaque chiffre qui pourrait être mal lu dit ce qu’il compte. Chaque étiquette est un mot précédé
d’un symbole, jamais seulement une couleur :

| Étiquette | Signification |
| --- | --- |
| exact | Compté sur toutes les valeurs du fichier. |
| `≥` ou au moins | Une limite du scan a arrêté le décompte : le vrai chiffre est au moins celui-là. |
| `≈` ou estimé | Estimé à partir d’un échantillon des valeurs, affiché avec son erreur. |
| échantillon | Compté sur un échantillon des valeurs distinctes, pas sur le fichier entier. |
| non calculé | Le scan ne l’a pas calculé, par exemple quand `scan.observations.enabled` vaut `false`, ou la seconde lecture n’a pas exécuté l’analyse. |

Un chiffre sans étiquette est exact. Un entier est toujours écrit avec tous ses chiffres, aussi
grand soit-il.

## Comment le rapport est organisé

Le rapport se lit en quatre groupes, chacun plié ou déplié depuis la navigation :

| Groupe | Sections | Question à laquelle il répond |
| --- | --- | --- |
| Comprendre les données | Vue d’ensemble, Composition du jeu de données, Faits marquants, Distributions principales, Aperçu des colonnes, Aperçu des données | Que contiennent les données ? |
| Qualité des données | Bilan de qualité, Qualité par colonne, Observations | Qu’est-ce qui demande de l’attention ? |
| Analyse détaillée | Colonnes, Structure du JSON, Transformations, Nombres, Dates, Textes, Détecteurs, Formes, Relations, Analyses | Que peut-on apprendre d’autre ? |
| Référence technique | Seconde lecture, Limites et diagnostics, Réglages de l’analyse, Glossaire | Comment l’analyse a-t-elle été faite ? |

Au-dessus du titre de chaque section, une ligne nomme son groupe et sa place parmi les sections
affichées, comme `Comprendre / 01`. La navigation abrège les compteurs (`100.0K` pour 100 000,
`1.2M` pour 1 200 000 en anglais) ; survoler un compteur donne le chiffre complet.

## Lire le rapport sans être spécialiste

Le rapport explique ses chiffres au fur et à mesure, en phrases simples. Rien n’est retiré pour
cela : chaque tableau et chaque chiffre exact reste à sa place.

| Que chercher | Où | Ce que cela donne |
| --- | --- | --- |
| Résumé | En haut de la Vue d’ensemble | Ce que contiennent les données, à quel point elles sont remplies et ce qu’il faut regarder d’abord, en quelques phrases. |
| Lecture d’une colonne | [Aperçu des colonnes](#aperçu-des-colonnes), sous la phrase factuelle, et pages de colonnes | À quoi peut servir la colonne, et ce que ses cellules vides ou ses valeurs peuvent vouloir dire. |
| Par thème | [Bilan de qualité](#par-thème) | Les constats en cinq questions, et ce qui n’a pas été contrôlé. |
| Par où commencer | [Bilan de qualité](#par-où-commencer) | Les constats dans l’ordre où les regarder, pourquoi chacun compte et quoi faire. |
| À clarifier | [Bilan de qualité](#à-clarifier) | Des faits inhabituels à vérifier avec une personne qui connaît la source. |
| Dans ce fichier | En haut des sections détaillées | La conclusion de la section pour ce jeu de données. |
| Petits mots sous un en-tête de tableau | Nombres, Relations, Analyses | Le sens courant d’un terme technique, comme *valeur du milieu* pour la médiane. |
| Glossaire | À la fin du rapport | Les mots du rapport en langage simple. |

Les pourcentages de ces phrases sont arrondis (« 88 % », « moins de 1 % ») ; les tableaux
donnent les valeurs exactes. Une phrase avec « peut » ou « probablement » est une
interprétation : seule une personne qui connaît la source peut la confirmer. Les phrases
viennent du membre `guide` du [profil JSON](json-profile.md#guide).

L’en-tête nomme le fichier, son format, sa taille et son encodage. À droite, il donne le temps
d’analyse, la date du rapport et la version de Tabalyst qui l’a écrit, pour comparer deux
rapports en connaissance de cause.

## Vue d’ensemble

**Rôle :** établir la taille du jeu de données et son taux de remplissage avant d’examiner
chaque champ. Les chiffres décrivent le fichier ; aucun n’est coloré comme un problème. Sous les
chiffres, trois cartes partagent le premier écran : **Faits clés** (les premiers Faits
marquants), puis les deux cartes de la [Composition du jeu de données](#composition-du-jeu-de-données). Un
lien mène au [Bilan de qualité](#bilan-de-qualité).

| Indicateur | Ce qu’il mesure | À vérifier |
| --- | --- | --- |
| Enregistrements | Enregistrements analysés, sans l’en-tête d’un CSV ou d’un classeur Excel. La note compte les enregistrements vides. | Comparez avec la taille attendue de la source. Les enregistrements mal formés et exclus apparaissent dans une observation de qualité à part. |
| Colonnes | Champs analysés. La note compte les familles de types. | Vérifiez que les champs attendus ont été trouvés. |
| Points de données | Positions de cellules analysées : enregistrements × colonnes pour un tableau ; occurrences des champs plus positions absentes sous les objets parents pour JSON. | L’ampleur de l’analyse. |
| Taille du fichier | Taille du fichier source, avec son format et son encodage, affichée seulement quand le jeu de données est le fichier entier (CSV, JSON Lines). | Comparez avec le fichier que vous attendiez. |
| Taux de remplissage | Cellules présentes divisées par toutes les positions de cellules analysées, avec les nombres de cellules présentes et manquantes en dessous. Les valeurs vides ou faites seulement d’espaces, les marqueurs configurés et les membres JSON absents comptent comme manquants. | Regardez les colonnes concernées dans [Qualité par colonne](#qualité-par-colonne) et les règles effectives des valeurs manquantes. |
| Enregistrements en double exacts | Enregistrements égaux à un enregistrement précédent d’après les valeurs brutes exactes de toutes les colonnes, sans la première occurrence. | `≥` est une borne inférieure après la limite de suivi ; `–` signifie que le contrôle était désactivé. |

Les chiffres viennent du membre `understand.overview` du [profil JSON](json-profile.md#understand).

## Composition du jeu de données

**Rôle :** voir ce que sont les colonnes avant de regarder leurs valeurs. Cette partie de la Vue
d’ensemble (ancre `#composition`) compte des colonnes, pas des cellules, dans deux cartes :

- **Familles** : une ligne par famille de la classification, la plus grande d’abord, avec ses
  types, son nombre de colonnes et sa part. Ouvrez une famille pour lister ses colonnes ;
  chacune renvoie à sa ligne dans l’[Aperçu des colonnes](#aperçu-des-colonnes). Cliquez sur un
  type, comme Liste de valeurs, pour ne lister que les colonnes de ce type ; cliquez de nouveau
  dessus pour refermer la famille.
- **Types techniques** : de quoi sont faites les valeurs (texte, entier, nombre décimal,
  date...), les plus grands d’abord, chacun avec les types de ses colonnes : par exemple Texte
  sous forme de Liste de valeurs, de Texte court et d’Identifiant. Les types ne sont affichés
  que s’ils ajoutent quelque chose : Entier seul n’est pas répété sous Entier. Ouvrez un type
  technique pour voir ses colonnes, ou cliquez sur un de ses types pour ne voir que ces
  colonnes.

## Faits marquants

**Rôle :** quelques faits utiles à connaître avant de lire les colonnes. Seize cartes au plus :
huit sont affichées, et **Afficher N autres faits marquants** ouvre les autres. Elles viennent toujours dans le même ordre,
choisies par des règles fixes à partir des nombres du scan et de la seconde lecture, jamais par
une note :

| Carte | Quand elle apparaît |
| --- | --- |
| Identifiant de l’enregistrement | Une colonne identifie chaque enregistrement, au besoin une fois les enregistrements exactement en double mis de côté. |
| Période couverte | La colonne de dates qui a le plus de valeurs : sa première et sa dernière date. |
| Valeurs dominantes | Deux valeurs forment au moins la moitié d’une catégorie de 3 à 50 valeurs. |
| Colonnes équivalentes | Deux colonnes contiennent la même information, valeur pour valeur (deux cartes au plus). |
| Déterminée par une autre colonne | Une colonne en fixe une autre, ou son préfixe, sa longueur ou sa forme, sur tous les enregistrements examinés. |
| Mesure principale | La colonne numérique principale : son étendue et sa médiane, avec la marque *est.* quand un de ces chiffres est estimé (jamais *au moins* : une médiane estimée n’est pas un minimum). |
| Colonnes complètes, Colonnes constantes, Colonnes vides | Combien de colonnes ont une valeur dans chaque enregistrement, une seule valeur ou aucune valeur. |

Après la première carte de chaque sorte, les suivantes reprennent une sorte pour d’autres
colonnes : d’autres identifiants, d’autres colonnes de dates, d’autres valeurs dominantes,
d’autres relations et d’autres mesures (une carte **Mesure** pour une colonne de montants, de
quantités, de pourcentages ou de nombres).

Chaque carte renvoie à sa ligne dans l’[Aperçu des colonnes](#aperçu-des-colonnes) ou à la section
qui la montre en entier. Une colonne cachée ne donne jamais de valeur à une carte. La section
est laissée de côté quand aucune règle ne s’applique. Les faits viennent du membre
`understand.highlights` du [profil JSON](json-profile.md#understand).

## Distributions principales

**Rôle :** voir comment se répartissent les valeurs de quelques colonnes principales, sans
ouvrir chaque colonne. Douze graphiques au plus, dessinés sans aucun script ; les six premiers
sont affichés, et **Afficher N autres graphiques** ouvre les autres. Les premiers graphiques sont :

- **Catégories** (deux au plus) : les cinq valeurs les plus fréquentes d’une catégorie de 3 à 50
  valeurs, puis les autres valeurs ensemble (s’il n’en reste qu’une, elle est montrée telle
  quelle). Les colonnes masquées et cachées ne sont jamais dessinées.
- **Mesure principale** : la colonne du fait marquant Mesure principale, en 12 intervalles de
  même largeur au plus, d’après l’histogramme exact de la seconde lecture. Quand le dernier
  intervalle doit être plus étroit, le graphique dit « intervalles » au lieu de « intervalles
  égaux ».
- **Colonne de dates principale** : la colonne du fait marquant Période couverte, par année (par
  tranches de cinq ans au-delà de 30 ans, la dernière période s’arrêtant à la dernière année
  observée). Une colonne dont les dates tombent dans une seule année n’est pas dessinée.

Les graphiques suivants prennent à tour de rôle les autres catégories, les colonnes numériques
d’un type de mesure (un montant, une quantité, un pourcentage, un nombre décimal ; jamais un
entier simple, qui est aussi souvent un code) et les colonnes de dates. Chaque graphique prend
la couleur de la famille de sa colonne.

Survolez une barre pour voir son intervalle et son nombre. Les nombres sont exacts ; chaque
graphique nomme sa source (scan ou seconde lecture). Les barres viennent du membre
`understand.distributions` du [profil JSON](json-profile.md#understand).

## Aperçu des colonnes

**Rôle :** lire ce qu’est chaque champ, en une ligne : sa classification, une phrase factuelle à
son sujet et quelques-unes de ses valeurs. Ses valeurs manquantes et ses constats sont dans
[Qualité par colonne](#qualité-par-colonne) ; le tableau classique **Colonnes**, avec le type
technique, est dans l’Analyse détaillée. Chaque ligne est un champ, identifié par son jeu de
données et son `id` de champ, jamais par son seul nom.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Colonne | Nom et position dans la source. Les chemins JSON identifient les champs imbriqués ; dans un tableau, les noms peuvent être vides ou répétés. | Utilisez la position, le chemin sous le nom ou l’`id` stable du profil JSON quand un nom est ambigu. |
| Famille de type | La famille de la [classification](../scan/format.md#classification) : `Identifiant`, `Catégorie`, `Nombres`, `Date et heure`, `Contact`, `Lieu`, `Web et réseau`, `Texte` ou `Autre`. | Filtrez et triez ici pour voir tous les champs d’une famille ; le filtre est indépendant de **Type**. |
| Type | Le type dans la famille, comme `Identifiant unique`, `Liste de valeurs`, `Courriel` ou `Texte court` (un [type de longueur](../reference/types-and-patterns/types.md#longueurs-et-textes-longs)). | Un type d’identifiant est une proposition qui repose sur un nom et sur les valeurs ; le profil JSON donne l’état (`state`) et les preuves (`evidence`) de chaque type. Voir [Types](../reference/types-and-patterns/types.md#classification). |
| Aperçu | Une phrase factuelle sur le champ : valeurs distinctes, étendue, formats reconnus, longueur médiane. | La phrase n’énonce aucun sens métier et ne répète jamais une erreur ni un point à vérifier. `au moins` signale un chiffre qui est une borne inférieure. En dessous, un second texte dit à quoi peut servir la colonne et ce que ses cellules vides ou ses valeurs peuvent vouloir dire. |
| Détails | Quelques valeurs du champ, sur deux lignes au plus. Le survol (ou le focus, ou un toucher) donne tout : les valeurs avec leurs nombres et leurs parts, les groupes de variantes avec leurs graphies (la plus fréquente d’abord) et les mesures complémentaires. | Une liste peut être complète ou bornée. Les valeurs sensibles peuvent être masquées ou cachées. |

Les boutons au-dessus du tableau gardent les colonnes d’un seul usage : **Identifier**,
**Regrouper**, **Mesurer**, **Situer dans le temps** ou **Décrire**. Un usage sans colonne n’a pas
de bouton. Une colonne constante, mélangée ou vide n’a pas d’usage et n’apparaît que sous
**Tout**. Un nombre entier est sous Mesurer, même s’il peut être un code : son texte invite à le
vérifier.

Le type technique du champ (`inferred_type`) n’est pas une colonne de ce tableau ; il reste dans
le tableau **Colonnes**, dans le profil JSON et sur la page de la colonne.

## Aperçu des données

**Rôle :** voir tôt de vraies lignes : les cinq premières sont affichées, et **Afficher plus**
ou les boutons des parties ouvrent les autres. Les lignes viennent en trois parties étiquetées :
les premiers enregistrements (**Début**), des enregistrements tirés au hasard à l’intérieur
(**Échantillonné**) et les derniers (**Fin**). Le rapport en montre 10 de chaque par défaut
(`report.row_sample`). Les lignes échantillonnées ne sont pas uniformes sur tout le fichier :
les premiers et les derniers enregistrements sont gardés à part. L’échantillon ne limite pas
l’analyse complète, et trier ou filtrer le tableau ne change que l’affichage.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Ligne, Partie | Numéro de l’enregistrement dans le jeu de données, à partir de 1, et partie d’où vient la ligne. | L’en-tête d’un CSV ou d’un classeur Excel est exclu. |
| Chaque champ | Valeur brute de la source sous le nom de sa colonne et son type déduit. | Les valeurs sensibles peuvent être masquées ou cachées ; en JSON, `absent` est différent d’un `null` explicite ; `… coupé` signale une cellule que le scan a coupée à `scan.records.sample.cell_chars` caractères. |

## Bilan de qualité

**Rôle :** voir ce qui demande de l’attention : les sortes de constats, les colonnes qu’ils
touchent et jusqu’où sont allés les contrôles. Il ouvre le groupe Qualité des données.

Deux cartes résument ce que les contrôles ont trouvé et jusqu’où ils sont allés. Elles
additionnent les constats de [Qualité par colonne](#qualité-par-colonne), colonne par colonne, sans
jamais deviner : une somme ne réunit que des constats d’une même sorte comptés dans une même
unité, donc aucune carte n’additionne des erreurs de sortes différentes. Chaque chiffre qui
représente des colonnes ouvre une bulle (clic, Entrée ou Espace ; Échap la ferme et rend le
focus) avec les colonnes concernées.

- **Types de constats** (la carte au coin coupé) donne deux chiffres : les **Types d’erreurs**
  et les **Types de points à vérifier**. Un type est une sorte de constat dans une colonne (une
  valeur de courriel invalide dans `email` est un type d’erreur), donc les chiffres comptent des
  sortes de problèmes, jamais des valeurs ; chaque chiffre est dans un cadre, avec le nombre de
  colonnes en dessous (« 21 colonnes sur 34 » ; une colonne qui a les deux compte dans les
  deux). En dessous, chaque **colonne touchée** avec son constat le plus étendu : la part des
  valeurs de la colonne que touche ce constat, en chiffres et sous forme de barre à échelle
  logarithmique (pour que 0,01 % et 10 % restent lisibles), la classe et le nom de ce constat,
  et combien d’autres types a la colonne (survoler la ligne les liste tous, avec leurs nombres).
  Une ligne sous les barres dit ce qu’est la barre, et son bouton `i` précise que l’échelle est
  logarithmique. Les colonnes sont ordonnées par cette part ; une colonne qui n’a que des
  constats sans part (variantes d’écriture) vient en dernier. Les parts de deux constats ne sont
  jamais additionnées. Les noms renvoient à la ligne de la colonne dans Qualité par colonne. Au
  moins huit colonnes sont listées, davantage quand la carte Erreurs et points à vérifier est
  plus haute, et le bouton « + N autres » les ouvre toutes. Les chiffres ouvrent les colonnes
  avec leurs constats.
- **Erreurs et points à vérifier** liste les sortes de constats présentes, les erreurs d’abord
  puis les points à vérifier, chaque classe étant ordonnée par nombre de colonnes touchées. Une
  ligne a un point de la couleur de sa classe avant le titre, le titre, la somme du constat sur
  les colonnes qui l’ont, une fine barre de cette part à la même échelle logarithmique que les
  colonnes de la première carte, et une ligne avec la classe en toutes lettres (la couleur n’est
  donc jamais le seul indice), son unité, sa part quand elle est connue (deux décimales, trois
  pour une très petite part, `<0.001%` en dessous) et le nombre de colonnes. La part est la
  somme rapportée à toutes les valeurs examinées par le contrôle, dans toutes les colonnes qu’il
  a couvertes ; elle est laissée de côté quand le constat n’a pas de population (groupes de
  variantes d’écriture). `≥` signale une somme avec une borne inférieure. Une ligne ouvre une
  courte phrase sur ce qu’est le constat, puis les colonnes avec leur chiffre et, selon le cas,
  leurs détails : le plus grand groupe de variantes d’écriture de chaque colonne, ou la note que
  Tabalyst ne devine pas l’ordre d’une date ambiguë. Au moins huit sortes sont affichées,
  davantage quand la première carte est plus haute, pour que les deux blocs finissent ensemble ;
  les autres sont dans la section Constats (la ligne « + N autres »). Un défaut de la structure
  de la source (enregistrements exclus, noms de colonnes vides ou répétés) est listé après elles
  dans une ligne *Jeu de données*. Une ligne dit combien de colonnes les contrôles n’ont pas
  entièrement couvertes, pour qu’un zéro ne soit pas lu comme une garantie. Sans aucun constat,
  la carte dit qu’aucune erreur ni aucun point à vérifier n’a été détecté.

### Par thème

Les constats en cinq lignes, en tête du Bilan de qualité. Une ligne donne chaque sorte de constat
avec son nombre, les colonnes concernées et un lien vers les détails :

| Thème | Ce qu’il regroupe |
| --- | --- |
| Complétude | Les valeurs manquantes et les colonnes vides. |
| Unicité | Les enregistrements exactement en double et les identifiants répétés. |
| Validité | Les dates qui n’existent pas, les valeurs invalides, les valeurs hors du type de la colonne, les types mélangés. |
| Cohérence | Les variantes d’écriture, les espaces en trop, les dates et nombres ambigus. |
| Valeurs rares | Les formes et les longueurs différentes des autres. |

Les cinq lignes sont toujours là. Sans constat, une ligne dit **Rien détecté** seulement quand
chaque contrôle applicable a examiné toutes les valeurs ; sinon elle dit **Évalué en partie**,
**Non évalué** ou **Sans objet**. Les nombres de deux sortes de constats ne sont jamais
additionnés. Une valeur manquante a un point neutre : ce n’est ni une erreur ni un point à
vérifier.

### Par où commencer

Les constats des deux cartes, sous forme de liste à parcourir. Chaque entrée a un niveau, son
nombre, pourquoi elle compte, quoi faire et les colonnes concernées :

| Niveau | Signification |
| --- | --- |
| Corriger | Des valeurs fausses pour le type de leur colonne (les erreurs). |
| Décider | Demande une réponse d’une personne qui connaît la source, comme l’ordre du jour et du mois dans une date. |
| Nettoyer | Une règle simple peut y remédier sans perdre d’information, comme retirer des espaces en trop. |
| Vérifier | Inhabituel, et peut-être juste. |

Dans un niveau, le constat qui touche la plus grande part des valeurs vient en premier. Les
enregistrements exactement en double sont dans la liste, même s’ils ne sont ni une erreur ni un
point à vérifier. Un identifiant qui se répète souvent est sous Vérifier, parce qu’il nomme
probablement autre chose, comme le client d’une commande. Les quatre premières entrées sont
affichées ; un bouton ouvre les autres.

### À clarifier

Des faits inhabituels qu’aucun contrôle n’appelle erreur ou point à vérifier, chacun avec la
question à poser. Ils peuvent être justes et ne changent aucun nombre du rapport :

| Indice | Quand il apparaît |
| --- | --- |
| Une date qui peut vouloir dire « aucune » | Une année comme 9999 ou 1900, loin de toutes les autres dates de la colonne. |
| Quelques montants négatifs | Au plus 1 % des nombres d’une colonne sont négatifs. |
| Une valeur bien au-dessus des autres | La plus grande valeur vaut au moins 100 fois la médiane. |
| Des valeurs rares proches d’une valeur fréquente | Une valeur au moins 100 fois plus rare qu’une autre à laquelle elle est presque égale, comme `autos` à côté de `auto`. |
| Des colonnes probablement remplies ensemble | Plusieurs colonnes ont le même nombre de cellules sans valeur. |
| Des colonnes remplies pour certains enregistrements seulement | Au moins la moitié des cellules de la colonne n’ont pas de valeur. |

Une colonne masquée ou cachée ne donne aucune valeur à un indice.

### Sortes de constats du bilan de qualité

Douze sortes de constats ont une ligne. Voici le titre de chacune et ce qu’elle compte ; le
chiffre est la somme du constat sur les colonnes qui l’ont, comptée dans une seule unité.

| Sorte | Classe | Ce qu’elle compte | Comptée en | D’où elle vient |
| --- | --- | --- | --- | --- |
| Dates invalides | Erreur | Dates qui n’existent pas dans le calendrier | valeurs | Le détecteur de dates, sur une colonne établie comme des dates |
| Valeurs invalides | Erreur | Valeurs qui échouent à un contrôle de validité | valeurs | Les détecteurs de courriels, de téléphones, de codes postaux, d’URL, d’adresses IP et d’UUID |
| Valeurs hors du type | Erreur | Valeurs en dehors du type déduit de la colonne | valeurs | Une colonne typée Entier ou Nombre décimal |
| Dates ambiguës | Point à vérifier | Valeurs qui conviennent à plusieurs ordres de date | valeurs | Les dates qui se lisent jour-mois ou mois-jour ; l’ordre n’est jamais deviné |
| Nombres ambigus | Point à vérifier | Valeurs qui se lisent de plusieurs façons | valeurs | Le détecteur de nombres (virgule ou point décimal) |
| Variantes d’écriture | Point à vérifier | Groupes de graphies différentes | groupes | Les valeurs qui ne diffèrent que par la casse, les accents ou les espaces |
| Formes rares | Point à vérifier | Valeurs distinctes dans des formes moins courantes | valeurs distinctes | Les formes d’une colonne |
| Longueurs rares | Point à vérifier | Valeurs aux longueurs moins courantes | valeurs | Les longueurs des textes d’une colonne |
| Types mélangés | Point à vérifier | Valeurs en dehors du type le plus proche | valeurs | Une colonne dont les valeurs conviennent à plus d’un type |
| Répétitions de l’identifiant | Point à vérifier | Répétitions après la première occurrence | valeurs | Un identifiant dont le nombre de valeurs distinctes est exact. Le nombre est brut ; la [page de colonne](#page-de-colonne) sépare les répétitions qu’expliquent des lignes copiées |
| Espaces avant ou après le texte | Point à vérifier | Valeurs avec des espaces au début ou à la fin | valeurs | L’observation du scan sur les cellules aux espaces retirées |
| Espaces répétés | Point à vérifier | Valeurs avec des espaces répétées | valeurs | L’observation du scan sur les espaces réduites |

La classe est écrite avant le titre : la couleur n’est jamais le seul indice. Tabalyst a deux
classes de constats sur lesquels agir, l’erreur et le point à vérifier ; il n’a pas de classe
Avertissement.

Deux constats d’information, une colonne vide et une colonne constante, n’ont pas de ligne : un
constat montre ce qu’il faut regarder, et ceux-là disent ce qu’est une colonne. Ils sont dans
l’Aperçu de la colonne.

Le bilan de qualité, Qualité par colonne et les constats répondent à des questions différentes :
combien et jusqu’où, quelle colonne, et quoi exactement. Voir
[Constats](json-profile.md#constats) et le [Catalogue des constats](findings.md), qui liste tous
les codes de constats.

## Qualité par colonne

**Rôle :** voir, pour chaque champ, ses valeurs manquantes et ses constats. Le tableau s’ouvre
sur **Problèmes de qualité**, les champs avec une erreur ou un point à vérifier ; **Avec des
erreurs** garde les champs avec une erreur, **Avec des observations** ceux sur lesquels le scan
a une observation, remarques comprises, et **Tout** montre tous les champs. **Réinitialiser**
revient à **Problèmes de qualité**. Les noms du Bilan de qualité renvoient à ces lignes.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Colonne | Nom et position dans la source. Les chemins JSON identifient les champs imbriqués ; dans un tableau, les noms peuvent être vides ou répétés. | Utilisez la position, le chemin sous le nom ou l’`id` stable du profil JSON quand un nom est ambigu. |
| Manquantes | Positions manquantes, en nombre et en pourcentage des positions du champ. Les membres JSON absents comptent dans le dénominateur. | Une valeur manquante n’est jamais à elle seule une erreur ni un point à vérifier. Vérifiez les marqueurs de valeur manquante dans **Réglages de l’analyse**. |
| Erreurs | Valeurs qu’une règle déterministe prouve invalides, comme une date impossible ou un courriel mal formé, dans un champ dont le type est établi. | Chaque étiquette donne son nombre dans son unité et ouvre son aperçu. `Rien détecté` signifie que les contrôles se sont exécutés partout ; un tiret (`-`) signifie `Sans objet` : aucune règle n’existe pour ce type. |
| Points à vérifier | Ambiguïtés et écarts à examiner, comme des dates ambiguës, des variantes d’écriture ou une longueur rare. | Une valeur rare n’est pas une valeur invalide. Sous une liste, un bouton comme `1 contrôle évalué en partie` ouvre les contrôles qui n’ont pas couvert toutes les valeurs. |

Les états des erreurs et des points à vérifier sont écrits : `Rien détecté`, `Non évalué`,
`Évalué en partie`, `Sans objet` et `Évaluation échouée`. Le seul tiret est le `Sans objet`
d’une cellule Erreurs, qui garde son mot dans le filtre et pour un lecteur d’écran. Une cellule
montre deux étiquettes, puis `+N autres`.

### Aperçus des erreurs et des points à vérifier

Chaque étiquette des cellules Erreurs et Points à vérifier est un bouton. Cliquez dessus, ou
donnez-lui le focus et appuyez sur `Entrée` ou `Espace`, pour ouvrir l’aperçu de ce constat ;
`+N autres` ouvre les aperçus des autres constats de la cellule. Un état sans constat, comme
`Évalué en partie`, ouvre la liste des contrôles concernés, avec ce que chacun a couvert ou la
raison pour laquelle il ne s’est pas exécuté. L’aperçu est aussi la façon de lire un constat sur
un écran tactile : rien ne dépend du survol.

Un aperçu énonce, quand le Scan le sait :

| Ligne | Signification |
| --- | --- |
| Ce que c’est | La sorte de valeur que compte le constat, comme un fait et jamais comme un verdict. |
| Compté dans | L’unité du nombre : occurrences, groupes, valeurs distinctes, positions. |
| Nombre | Le nombre, précédé de `au moins` quand c’est une borne inférieure. |
| Sur | La population d’où vient le nombre, comme 100 000 valeurs éligibles. |
| Part | Le pourcentage avec son numérateur et son dénominateur. Une part inférieure à 0,01 % est écrite comme telle, jamais `0 %`. |
| Précision | `Exact`, `Au moins` (une limite ou un contrôle partiel a arrêté le décompte), `Échantillon` ou `Estimation`. |
| Exemples | Au plus deux valeurs sur lesquelles repose le constat. Elles passent par l’exposition de la colonne : les valeurs masquées sont signalées, les valeurs cachées ne sont pas listées. Les constats pour lesquels le Scan ne garde aucune valeur (valeurs hors d’un type numérique, longueurs rares, espaces) n’en listent aucune. |
| Limite | Ce que la lecture ne dit pas, par exemple qu’une date ambiguë n’est pas fausse. Une erreur comptée comme un point à vérifier parce que le type de la colonne n’est pas établi le dit. |

`Échap`, le bouton **Fermer**, un clic ou un toucher en dehors, ou `Tab` au-delà d’une extrémité
de l’aperçu le ferme et rend le focus au bouton qui l’a ouvert. Sur un écran de moins de 640 px
de large, l’aperçu s’ouvre comme un panneau en bas de l’écran. Les erreurs et les points à
vérifier portent des marques différentes (un losange et un triangle) en plus de couleurs
différentes, et le texte caché de chaque étiquette commence par la classe. Tabalyst vise le
niveau AA des WCAG 2.2 pour ces commandes, sans revendiquer de certification.

## Observations

**Rôle :** lister ce que le scan a trouvé, règle par règle, avec son statut, la colonne
concernée, le nombre et ce sur quoi il porte. Un nombre est exact, sauf si sa précision dit
autre chose : *au moins* quand une limite l’a arrêté, *échantillon* quand il a été établi sur un
échantillon des valeurs distinctes.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Statut | Problème confirmé, anomalie possible ou remarque. | Les valeurs manquantes et les colonnes constantes sont des remarques, pas des problèmes. |
| Constat, Colonne | La règle et la colonne concernée ; un constat sur le jeu de données n’a pas de colonne. | Filtrez par statut pour commencer par les problèmes. |
| Nombre, Sur | Ce qui a été trouvé, et sur quoi : valeurs, enregistrements, valeurs distinctes ou colonnes. | Ne comparez pas des nombres de populations différentes. |
| Précision | exact, au moins ou échantillon. | Un nombre *au moins* est un minimum prouvé, pas une estimation. |
| Détail | Les premiers numéros d’enregistrement, les formes et les limites qui fondent le constat. Pour les variantes d’écriture, les plus grands groupes avec leurs graphies et leurs nombres, la plus fréquente d’abord. Pour les dates ambiguës, les paires de formats qui conviennent aux mêmes valeurs (par exemple `DD/MM/YYYY` ou `MM/DD/YYYY`) avec leurs nombres, les valeurs sans ambiguïté de la colonne par ordre jour-mois et les formats qu’elle contient sans aucun doute. Pour les formes rares, la forme dominante et les formes rares avec leurs valeurs distinctes et jusqu’à trois valeurs d’exemple chacune, prises dans un échantillon. Pour les longueurs rares, la longueur dominante et les autres avec leurs nombres et leurs parts et jusqu’à trois textes d’exemple chacune, lus dans les cas que le scan a gardés pour chaque longueur (les longueurs comptent les caractères du texte après normalisation, donc un exemple est montré sans espaces autour et avec ses espaces réduites). Pour les espaces autour du texte et les espaces répétées, le nombre de cellules de chaque sorte (avant le texte, après, répétées à l’intérieur) et jusqu’à trois textes d’exemple de chacune, lus dans les cas que le scan a gardés, avec les espaces rendues visibles par des marques (un point pour une espace, une flèche pour une tabulation, une marque de retour pour un saut de ligne). Pour les types mélangés, la part de chaque type technique que le scan a reconnu dans la colonne et le type dont elle est le plus proche ; aucun exemple n’est listé. | Utilisez les numéros d’enregistrement pour trouver les lignes dans la source. Dans un groupe de variantes, la graphie la plus fréquente est la cible probable d’une correction ; les autres sont les candidates à revoir. Pour les dates, les valeurs sans ambiguïté par ordre montrent vers quelle lecture penche la colonne ; Tabalyst n’en choisit jamais une, donc réglez `scan.detectors.date.ambiguous_order` une fois que vous savez. Les exemples d’une forme sont un échantillon : une forme peut n’en montrer aucun, ce qui ne dit rien des autres. Une colonne masquée montre des masques fusionnés, une colonne cachée rien ; les formats des dates sont des formes, pas des valeurs, et restent. Une colonne masquée ou cachée n’a aucun détail de forme, et ses exemples de longueurs et d’espaces sont masqués ou absents. Les exemples d’espaces et de longueurs ne dépendent pas de l’échantillon des valeurs distinctes : le scan garde quelques textes de chaque cas avec leurs nombres exacts, donc deux cellules sur 100 000 sont listées. Le survol dit s’il liste tous les textes distincts d’un cas ou une sélection. |

Le tableau montre 25 constats à la fois et jusqu’à 500 ; le profil JSON les liste tous. Sans
observations (`scan.observations.enabled` vaut `false`), la section dit qu’elles ne sont pas
calculées.

## Colonnes

**Rôle :** repérer les champs à examiner et comparer la forme de leurs valeurs, le sens détecté
et leur remplissage. Chaque ligne est un champ. **Problèmes de qualité** ne garde que les champs
avec un problème confirmé ou une anomalie possible, comme un type déduit `mixed` ou des dates
ambiguës ; **Avec des observations** ajoute les champs qui n’ont que des remarques, comme des
valeurs manquantes.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Colonne | Nom et position dans la source. Les chemins JSON identifient les champs imbriqués ; dans un tableau, les noms peuvent être vides ou répétés. | Utilisez la position ou l’`id` stable du profil JSON quand un nom est ambigu. |
| Manquantes | Positions manquantes, en nombre et en pourcentage des positions du champ. Les membres JSON absents comptent dans le dénominateur. | Vérifiez que les marqueurs de valeur manquante de **Réglages de l’analyse** correspondent à vos données. |
| Distinctes | Valeurs présentes différentes après la normalisation d’analyse (composition Unicode, retrait des espaces autour et réduction des espaces quand ces étapes sont actives). | Exact sauf indication contraire. `≥ 51` est un minimum prouvé après une limite du scan, avec son estimation en dessous quand le scan en a fait une (`≈ 2,031 est.` en anglais) ; `limité` signifie que le décompte s’est arrêté sans rien prouver. |
| Type déduit | Famille de valeurs déduite des valeurs présentes, comme `number`, `date` ou `mixed`. | Un champ `mixed` n’a pas atteint le seuil de confiance configuré. Voir [tous les types déduits](../reference/types-and-patterns/types.md#types-déduits). |
| Type | Le type de la colonne dans la [classification](../scan/format.md#classification), comme `Identifiant unique`, `Liste de valeurs`, `Courriel` ou `Texte / Texte court`. | Un type d’identifiant est une proposition qui repose sur un nom et sur les valeurs, et le profil JSON donne l’état (`state`) et les preuves (`evidence`) de chaque type. Voir [Types](../reference/types-and-patterns/types.md#classification). |
| Erreur | Nombre et pourcentage de valeurs présentes en dehors du type déduit. | C’est un désaccord de type, pas des enregistrements mal formés ni des échecs de détecteur. Indisponible pour `mixed`. |
| Points à vérifier | Problèmes confirmés et anomalies possibles de ce champ, avec le nombre de remarques en dessous. | Ouvrez la page de la colonne ou **Observations** pour le détail. |
| Exemples | Quelques valeurs conservées ; l’infobulle en donne davantage, avec leurs nombres. | Une distribution peut être complète ou un échantillon borné. Les valeurs sensibles peuvent être masquées ou cachées. |

Les valeurs manquantes ne baissent pas la confiance du type. Par exemple, `not available` peut
contredire un type numérique si ce texte n’a pas été configuré comme marqueur de valeur
manquante. Un champ de courriels peut avoir le type déduit `text` et le type `Courriel` : les
deux répondent à des questions différentes. Ajoutez `--details` pour relier chaque colonne à sa
propre page, avec les preuves du scan et le nombre de chaque valeur :

```console
tabalyst report customers.csv --details
```

## Page de colonne

**Rôle :** lire tout ce que le rapport sait d’une colonne, dans l’ordre de lecture du rapport :
ce que contient la colonne et à quoi ressemblent ses valeurs, puis ce qui ne va pas, puis la
référence technique. La page est écrite pour chaque colonne quand vous ajoutez `--details`, et
les cellules Colonne et Détails de l’[Aperçu des colonnes](#aperçu-des-colonnes) y renvoient. Une
colonne à laquelle il manque des valeurs renvoie aussi au
[graphique des valeurs manquantes](charts.md). La page lit le document du rapport et ne calcule
rien d’elle-même : un chiffre y est le même que dans les tableaux.

L’en-tête nomme la colonne, sa position et son chemin, et renvoie aux pages des colonnes
**précédente** et **suivante**. Un bandeau sous le titre donne la famille et le type, une phrase
qui décrit la colonne, et le nombre de sortes d’erreurs et de points à vérifier (chacun ouvre le
bloc Constats). Une colonne dont les valeurs sont masquées ou cachées le dit à cet endroit. La
barre latérale renvoie aussi à la ligne de la colonne dans l’Aperçu des colonnes et, quand elle
a une erreur ou un point à vérifier, dans [Qualité par colonne](#qualité-par-colonne).

| Bloc | Ce qu’il montre | À vérifier |
| --- | --- | --- |
| Comprendre / Résumé | Valeurs analysables, Manquantes (avec ce qui compte comme manquant), Distinctes et le nombre de constats ; l’interprétation du type (état, base, particularités, autres possibilités, preuves, type technique et sa confiance) et les types comptés. Une colonne d’identifiants a aussi la carte *Unicité de l’identifiant* (voir ci-dessous). | Le type est une lecture des valeurs, pas une promesse : regardez l’**état** et la **base**. |
| Comprendre / Valeurs | Les valeurs conservées, les plus fréquentes d’abord, avec leurs nombres exacts et une barre qui les compare. | Une liste peut contenir toutes les valeurs distinctes ou un échantillon ; la première ligne le dit. |
| Comprendre / la distribution | Le bloc prend le nom du type : Nombres (étendue, moyenne, médiane), Dates (valides, ambiguës, invalides), Texte (longueurs, carte des caractères) ou Distribution. Il contient les cartes d’analyse de la seconde lecture. | Absent quand il n’y a rien à montrer. |
| Comprendre / Formats et formes | Chaque format reconnu une seule fois, avec la façon dont il est lu et sa part. Les détecteurs et les familles de formes sont pliés en dessous. | Ouvrez **Détecteurs** pour voir les exemples par résultat. |
| Comprendre / Échantillon de données | Les lignes de l’échantillon, pour cette colonne seulement, avec leurs numéros de ligne d’origine. | L’échantillon n’est pas uniforme sur le fichier. |
| Qualité / Constats | Une carte par erreur, puis par point à vérifier : ce que c’est, ce qui est compté, le degré de certitude du nombre, sa limite, des exemples, et le détail à côté (voir ci-dessous). Les remarques suivent, et une liste pliée dit quels contrôles se sont exécutés sans rien trouver. | Un nombre marqué *au moins* ou *échantillon* n’est pas exact ; voir [Comment les nombres sont qualifiés](#comment-les-nombres-sont-qualifiés). |
| Qualité / Nettoyage | Les étapes de normalisation, avec le nombre de valeurs que chacune a changées. | Une étape qui a changé des valeurs est mise en évidence. Les variantes d’écriture sont dans les Constats. |
| Référence / Limites | Les mesures que le scan n’a pas pu établir pour cette colonne, ses diagnostics et le sens de chaque marque de précision. | Lisez-le avant de vous fier à un chiffre marqué *au moins*. |
| Référence / Données du Scan | Les faits du champ tels que le Scan les a écrits, dans des groupes pliés. | De la matière brute, pour vérifier un chiffre. |

Les blocs sont numérotés dans leur groupe, parmi les blocs affichés.

**Unicité de l’identifiant.** Une colonne que le Scan classe comme identifiant peut répéter un
ID parce que des lignes entières sont copiées, et non parce que deux enregistrements différents
le partagent. La carte *Unicité de l’identifiant* du bloc Résumé sépare les deux, à partir de
chiffres que contient déjà le rapport et, quand vous en donnez un, d’un compte rendu de
[Dedup](../dedup/index.md). Elle ne relit jamais la source et ne lance jamais Dedup. Elle montre
une de cinq lectures :

| Titre | Quand | Ce qu’il dit |
| --- | --- | --- |
| Identifiant unique | Chaque ID est distinct sur tous les enregistrements de la source, aucun ne manque et les nombres sont exacts. | L’ID est unique avant tout dédoublonnage. |
| Unique après dédoublonnage des lignes | Les répétitions sont exactement les copies en trop de lignes entières. | L’ID ne se répète que parce que des lignes sont copiées ; aucun conflit d’ID ne reste parmi les lignes distinctes. Il n’est pas appelé *Identifiant unique*, parce que le nombre brut montre encore les répétitions. |
| Répétitions de l’identifiant | Des répétitions restent entre des lignes distinctes. | Les chiffres donnent les répétitions qu’expliquent des copies et celles qui restent. |
| Unicité pas entièrement évaluée | Un nombre nécessaire est estimé, limité, désactivé ou manquant, ou le scan n’a pas couvert tous les enregistrements. | Aucune conclusion ; la raison est donnée. |
| Identifiants manquants | Certains enregistrements n’ont pas d’ID. | L’unicité après dédoublonnage ne peut pas être établie. Quand les copies des lignes sans ID ont été comptées, la carte donne aussi les répétitions qu’expliquent des copies et celles qui restent entre les lignes distinctes qui ont un ID. |

Sous *Identifiants manquants*, un enregistrement sans ID reste parmi les lignes distinctes, donc
l’ID n’est jamais appelé unique. La seconde lecture peut quand même compter les copies des
lignes qui n’ont pas d’ID
([`missing_id_copies`](../scan/deep.md#copies-en-trop-des-lignes-sans-id)) ; la carte dit
alors combien de lignes avec un ID sont des copies exactes d’une autre ligne, et soit qu’aucun
ID ne se répète entre les lignes distinctes qui en ont un, soit combien de répétitions restent.

Sous *Répétitions de l’identifiant*, la carte ajoute une lecture **Presque unique**, qui dit si
les répétitions restantes sont peu nombreuses pour le nombre de lignes distinctes. La tolérance
est le plus petit de ces trois nombres : une ligne distincte sur cent, la racine carrée du
nombre de lignes distinctes et 1 000. Une part fixe ne décide donc pas : 10 répétitions parmi
1 000 lignes distinctes donnent *Presque unique*, 11 donnent *Pas presque unique*, et sous 100
lignes distinctes la carte dit qu’elle ne peut pas trancher. C’est une lecture statistique, pas
une garantie : la colonne reste un identifiant, les répétitions restent listées et le constat
*Répétitions de l’identifiant* reste. Le modèle est provisoire ; voir `near_unique` dans le
[profil JSON](profile-changelog.md#version-020-révision-5).

La carte donne la preuve de chaque chiffre (le Scan, la seconde lecture ou un compte rendu de
Dedup avec son nom de fichier) et les preuves qu’elle a refusées, avec la raison. Une répétition
est une observation de qualité, pas une erreur : le constat *Répétitions de l’identifiant* reste
brut et renvoie à cette carte. Seul un compte rendu de Dedup qui correspond au SHA-256 de la
source scannée, qui est complet et qui compte les mêmes enregistrements est utilisé ; donnez-le
avec `--dedup-report`, ou gardez `<name>.dedup.json` à côté d’une source CSV. L’entrée *Unicité
de l’identifiant* des [Réglages de l’analyse](#réglages-de-lanalyse) donne la version des règles et
les sources réellement utilisées. Quand le scan ne pouvait que borner les copies de lignes, le
rapport les compte de lui-même avec
[`duplicate_rows_count`](../scan/deep.md#copies-en-trop-de-lignes-entières) si le tableau est assez
petit pour être compté en mémoire et si le nombre d’ID distincts est connu ; un fichier plus
grand demande `--deep` ou un compte rendu de Dedup. Il en va de même pour le nombre d’ID
distincts quand le scan a cessé de les compter et que les étapes de normalisation (retrait et
réduction des espaces) ont changé certaines valeurs :
[`analytical_distinct`](../scan/deep.md#nombre-exact-de-valeurs-distinctes-après-normalisation) les compte
après la normalisation, et le rapport le lance de lui-même pour un identifiant.

**Une carte de constat.** Le côté gauche dit ce qu’est le constat et jusqu’où s’y fier. Le côté
droit contient le détail qui l’explique : les groupes de variantes d’écriture, les formats qui
conviennent aux mêmes dates ambiguës avec les valeurs sans ambiguïté par ordre jour-mois, la
longueur dominante et les longueurs rares, les formes rares, les sortes d’espaces rendues
visibles, ou la composition d’une colonne mélangée. Ce sont les détails du
[tableau des constats](#observations), écrits en entier au lieu d’être dans un survol. Un
constat pour lequel le Scan ne garde aucune valeur (valeurs hors d’un type numérique) le dit.
Les exemples sont un échantillon et peuvent manquer pour un cas rare ; une colonne masquée
montre des masques fusionnés et une colonne cachée rien.

La page s’utilise au clavier et au toucher, se lit dans les deux thèmes et s’imprime avec ses
groupes pliés ouverts.

## Structure du JSON

**Rôle :** montrer les chemins et les conteneurs derrière les colonnes aplaties. Ce tableau
apparaît pour JSON et JSONL et comprend les objets et les tableaux qui ne sont pas eux-mêmes des
colonnes simples.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Chemin, Profondeur, Rôle | Place dans chaque enregistrement, nombre de segments du chemin et rôle dans la structure. | Suivez des chemins comme `orders[].total` jusqu’à leur tableau parent. |
| Types natifs | Types JSON rencontrés à ce chemin, conteneurs et `null` compris. | Trouvez les champs dont la forme varie d’un enregistrement à l’autre. |
| Présent, Absent | Occurrences et membres manquants par rapport au parent du chemin. | Distinguez un champ absent d’un `null` JSON explicite. |
| Longueur des tableaux, Tableaux vides | Tailles des tableaux quand le chemin est un tableau. | Vérifiez si des tableaux vides ou de taille inhabituelle touchent les données que vous attendez. |

**Enregistrements**, **Chemins** et **Profondeur maximale** résument la structure au-dessus du
tableau. Les limites de champs et de profondeur apparaissent dans **Limites et diagnostics**.

## Transformations et groupes de variantes

**Rôle :** révéler les valeurs écrites de plusieurs façons sans changer la source ni
l’**Échantillon de données** brut. Les étapes s’exécutent dans l’ordre : composition Unicode
(`nfc`), retrait des espaces autour, réduction des espaces internes, casse ignorée et retrait
des accents.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Composition Unicode, Espaces retirés aux extrémités, Espaces réduits | Nombre et pourcentage d’occurrences changées par chaque étape d’analyse active. | Comparez avec les valeurs brutes quand une étape change beaucoup de cellules. |
| Casse ignorée, Accents retirés | Occurrences changées par les étapes de comparaison. | Ces étapes peuvent regrouper des graphies sans changer les valeurs d’analyse. |
| Distinctes | Valeurs présentes distinctes après les étapes d’analyse. | Comparez avec **Distinctes comparées** pour voir l’effet de la comparaison. |
| Distinctes comparées | Clés distinctes après toutes les étapes de comparaison actives. | Un nombre plus petit suggère des variantes de casse ou d’accents. |
| Groupes de variantes | Groupes d’au moins deux graphies brutes qui partagent une clé de comparaison. | Ouvrez le tableau des groupes pour examiner les graphies réelles. |

Dans le tableau **Groupes de variantes**, **Clé de comparaison** est la valeur utilisée pour
comparer, **Occurrences** donne le total de ses apparitions, **Écritures** compte les graphies
brutes et **Variantes** liste des graphies avec leurs nombres, en nombre borné. Par exemple,
`Montréal`, `montreal` et `MONTREAL` peuvent se regrouper quand les étapes concernées sont
actives. Un groupe est une équivalence pour l’analyse, pas la preuve d’un même sens. Les nombres
ou les listes peuvent être limités ; les
[champs de normalisation](json-profile.md#normalization) consignent leurs états.

## Analyse des nombres

**Rôle :** résumer les valeurs numériques acceptées des colonnes de type déduit `integer` ou
`number`. Le tableau apparaît quand des statistiques numériques sont disponibles.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Étendue | Maximum moins minimum. | Une grande étendue peut suggérer une valeur extrême ou des unités mélangées. |
| Minimum, Maximum | Plus petit et plus grand nombre acceptés. | Comparez avec les bornes attendues. |
| Moyenne, Médiane | Moyenne arithmétique et valeur du milieu des nombres acceptés. | Une médiane vide signifie que sa mesure a atteint une limite du scan. Quand la seconde lecture l’a calculée, elle est affichée avec `exact` (comptée entier par entier) ou `est.` (estimée à partir d’intervalles, avec ses bornes dans l’infobulle). |
| Distinctes, Exemples | Nombre de valeurs normalisées et exemples de valeurs conservées. | Ils décrivent l’écriture des valeurs, pas le calcul des statistiques numériques. |

Les conventions de nombres configurées peuvent accepter la virgule décimale, comme `12,5`.
Regardez les erreurs de type dans **Colonnes** avant de considérer que ces statistiques
représentent toutes les valeurs présentes.

## Analyse des dates

**Rôle :** séparer les valeurs de date et d’heure reconnues, les lectures ambiguës, les valeurs
invalides en forme de date et les autres valeurs présentes.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Statut | Résumé des résultats de dates du champ : valide, ambigu, invalide, mélangé ou à plusieurs formats, par exemple. | Regardez les nombres avant de supposer que tout le champ est une date. |
| Ventilation | Nombres par format valide et par catégorie ambiguë, invalide ou autre qu’une date. | Voyez quelle forme crée l’incertitude. |
| Valides | Valeurs reconnues sans ambiguïté comme une date, une date avec heure ou une heure. | Les pourcentages portent sur les valeurs présentes éligibles, pas sur toutes les lignes. |
| Ambiguës | Valeurs comme `02/03/2026` qui conviennent à la fois à DMY et à MDY. | Les autres valeurs de la colonne ne résolvent pas leur ordre automatiquement. |
| Invalides | Valeurs en forme de date au contenu impossible, comme `2026-02-30`. | Vérifiez la valeur source et les règles configurées. |
| Autre | Valeurs présentes qui n’ont pas été reconnues comme des dates ou qui n’ont pas été testées. | Voyez si un marqueur de valeur manquante ou un autre format était attendu. |
| Distinctes, Formats | Valeurs distinctes normalisées et formats de date reconnus. | Ouvrez l’infobulle des formats pour les nombres ; les indices d’ambiguïté sont dans les détails de la colonne. |

Seul un réglage explicite de `scan.detectors.date.ambiguous_order` résout un ordre ambigu. Le
rapport montre les indices DMY et MDY sans ambiguïté, mais ne les applique pas aux valeurs
ambiguës.

Sous le tableau, **Distribution dans le temps** compte exactement les dates valides d’une
colonne par jour, par mois ou par année, quand la seconde lecture les a calculées. Une date est
placée selon la date avec laquelle elle est écrite ; les dates ambiguës sont comptées à part et
jamais placées, sauf si les dates sans ambiguïté de la colonne prouvent un seul ordre
jour-mois : la seconde lecture les lit alors dans cet ordre et la ligne le dit. Ouvrez une
colonne pour voir ses périodes ; le tableau est l’équivalent du graphique.

## Analyse des textes

**Rôle :** examiner les longueurs des colonnes de type déduit `text`. Les valeurs manquantes ne
comptent pas dans les longueurs.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Classe | La classe de longueur : `very_short`, `short`, `medium`, `long` ou `very_long`, d’après la longueur maximale observée et les bornes de `scan.classification`. | Ce n’est pas le type de longueur de la colonne : la colonne **Type** applique les mêmes bornes à la longueur médiane, donc les deux peuvent différer. Ni l’une ni l’autre ne dit que la colonne contient des [textes longs](../reference/types-and-patterns/types.md#longueurs-et-textes-longs). |
| Fixe | Une seule longueur, quand le minimum et le maximum sont égaux. | Une largeur fixe ne prouve pas à elle seule qu’un champ est un identifiant. |
| Min., Max., Moyenne, Médiane | Statistiques de longueur des textes présents. | Ces cellules sont vides pour un champ de longueur fixe, parce que **Fixe** donne déjà sa longueur. |
| Longueurs | Fréquence de chaque longueur, quand le maximum tient dans la limite de distribution configurée. | L’infobulle comprend des exemples pour chaque longueur, en nombre borné. |
| Distinctes, Exemples | Nombre de valeurs et exemples conservés. | Ils concernent les valeurs, pas le nombre de longueurs distinctes. |

### Carte des caractères

Le panneau de texte d’une page de colonne se termine par la carte des caractères. Elle dit si
les chiffres comptent toutes les valeurs de la colonne (la seconde lecture, ou un scan qui a
gardé toutes les valeurs distinctes) ou l’échantillon de valeurs distinctes que le scan a
conservé.

| Bloc | Ce qu’il montre |
| --- | --- |
| Caractères les plus fréquents | Les 20 caractères les plus fréquents, lettres et chiffres compris, avec leur point de code et leur part de tous les caractères. Une espace, une tabulation ou un caractère invisible est représenté par une marque ou par son point de code. |
| Écritures des lettres | La part des caractères de chaque écriture (latine, cyrillique, CJC...). |
| Sortes de caractères | La part de chaque catégorie Unicode : lettres minuscules et majuscules, chiffres, ponctuation, espaces... |
| Casse des valeurs | La part des valeurs qui finissent par une majuscule, qui finissent par une minuscule ou dont chaque mot commence par une majuscule. Ces parts portent sur les valeurs, pas sur les caractères. |
| Emoji | Les valeurs avec un emoji et les suites d’emoji les plus fréquentes. |

Une colonne masquée ou cachée n’a pas de carte des caractères. Une carte qui a dépassé ses
bornes le dit et ne liste rien.

## Détecteurs et formats

**Rôle :** examiner les preuves derrière le type d’une colonne. Chaque ligne associe une colonne
à un détecteur qui a trouvé des indices ou qui a échoué. Voir
[Formes reconnues](../reference/types-and-patterns/patterns.md#détecteurs-intégrés) pour le
catalogue complet des détecteurs.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Colonne, Détecteur | Champ et identifiant du détecteur. `Principale` signale l’interprétation dont part la classification. | Plusieurs détecteurs peuvent apparaître pour un même champ. |
| Reconnues | Valeurs reconnues, en nombre et en pourcentage des valeurs éligibles. | Une reconnaissance vérifie les règles du détecteur, pas l’existence réelle de la valeur. |
| Ambiguës, Invalides | Valeurs à plusieurs lectures, ou de forme reconnue mais au contenu invalide. | Elles sont séparées de **Reconnues** et des erreurs de type de la colonne. |
| Formats | Formes reconnues, avec leurs nombres et leurs pourcentages dans l’infobulle. | Les formats décrivent la syntaxe ; leur liste varie selon le détecteur et la configuration. |

Un détecteur en `échec` n’a pas de couverture utilisable pour ce champ. La détection adaptative
peut sauter des valeurs après une phase d’essai ; examinez les nombres de valeurs testées et non
testées dans le [profil JSON](json-profile.md#detectors) ou sur une page de colonne autonome
avant de lire un faible taux de reconnaissance comme valable pour tout le champ.

## Formes

**Rôle :** montrer les formes structurelles des colonnes de texte, déduites des valeurs
distinctes que le scan a échantillonnées et regroupées par famille. Une famille réunit les
valeurs d’une même structure (des majuscules, un trait d’union, des chiffres) ; elle est
présentée par ses formes, chacune de longueur fixe. Une forme écrit `9` pour un chiffre, `A`
pour une majuscule, `a` pour une minuscule, `@` pour une lettre de n’importe quelle casse ou
écriture, `X` pour une majuscule ou un chiffre, `x` pour une minuscule ou un chiffre et `#` pour
une lettre ASCII ou un chiffre. Le texte entre apostrophes est une constante que partagent
toutes les valeurs de la forme : `'AK-'9999`.

Le tableau du jeu de données a une ligne par forme. Chaque page de colonne montre toute la
hiérarchie, lisible sans JavaScript :

- un bloc **famille** avec sa structure (`UP-D`), ses valeurs distinctes et ses occurrences et,
  quand la seconde lecture s’est exécutée, le nombre de valeurs du fichier entier qu’elle lit ;
- ses **formes** (`'INV-'999`, `'INV-'9999`), avec le format le plus courant, les longueurs de
  leurs éléments, des exemples et des nombres ;
- des **nœuds** en retrait sous une forme : un nœud fixe le début ou la fin d’un élément, ou un
  élément court (`'AK-'9999` sous `AA-9999`), et sa ligne montre les bits qu’économise ce choix.
  Un nœud qui a des enfants peut être plié ;
- des **tableaux** d’une famille, pour une facette qu’aucun nœud ne lit : leurs cellules et une
  ligne *autres* totalisent la famille.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Colonne, Famille, Forme | Champ, famille (structure et identifiant) et forme, avec son rôle : `principale` pour la plus courante. | Une forme secondaire peut être un second format en usage, ou une erreur rare. |
| Valeurs distinctes, Part | Valeurs distinctes que prend la forme, et leur part des valeurs distinctes lues. | Une part compte des valeurs distinctes, jamais des occurrences dans le fichier. |
| Base | exact quand le scan contenait toutes les valeurs distinctes du champ, échantillon quand il en contenait un échantillon. | La part porte sur des valeurs distinctes, pas sur le fichier. |
| Validé sur chaque valeur | Quand la seconde lecture s’est exécutée : combien de valeurs du fichier entier la forme lit, et leur part des valeurs de la colonne. | Exact. Une valeur est comptée pour une seule forme, celle de sa famille qui a ses longueurs. |
| Longueur, Exemples | Longueur de la forme en caractères, et exemples parmi les valeurs que garde le rapport. | Un exemple que le rapport ne garde pas n’est pas montré. |

Une valeur compte pour une seule forme, celle de sa famille qui a ses longueurs. La ligne *Sans
correspondance avec une forme* compte les valeurs qu’aucune forme ne prend ; avec la seconde
lecture, son chiffre validé est le nombre de valeurs du fichier entier qu’aucune forme ne lit.
Une page de colonne liste aussi les *nouvelles variantes* que la seconde lecture a trouvées dans
une famille connue : une valeur dont l’échantillon n’a jamais montré les longueurs, ou un
segment. Ce sont des observations sur la structure, pas des erreurs. Une colonne sans forme,
comme une colonne de nombres ou une colonne masquée, dit pourquoi sur sa page.

## Relations

**Rôle :** montrer comment une colonne se rapporte à une autre, d’après des décomptes de la
seconde lecture sur toutes les lignes. La section lit les déductions calculées d’avance dans
`report.datasets[].relations` et se place avant la section Analyses.

| Partie du rapport | Signification | À vérifier |
| --- | --- | --- |
| Bandeau de résumé | Nombres d’équivalences un à un, de `Relations principales` (et de relations secondaires), de `Corrélations entre nombres`, et `Masqué` quand des colonnes sont masquées ou cachées. | Voyez si des colonnes masquées ou cachées ont fait retenir des analyses. |
| Équivalences de valeurs un à un | Bijections exactes de valeurs `1-1` qui relient des colonnes (`eq:01`...), avec leur représentante canonique et leur nombre de valeurs distinctes. | Vérifiez si deux colonnes codent exactement la même entité ou la même table de référence. |
| Relations principales | Tableau d’ensemble (`Paire`, `Sorte`, `Caractéristique`, `Pureté`, `Référence`, `Gain`, `V de Cramér`, `Exceptions`) suivi de cinq cartes détaillées au plus. | Comparez `Pureté` à `Référence` : `Gain` est ce que l’on gagne par rapport à prédire toujours la classe la plus fréquente. |
| Cartes principales | Pour chacun des premiers tableaux principaux : lignes classées, pureté et gain, V de Cramér corrigé du biais, tableau de contingence calculé d’avance (les parts d’abord, la classe dominante mise en évidence, `other` omis s’il est vide), jusqu’à 5 cellules d’exception affichées (les autres se déplient), jusqu’à 3 règles candidates (les autres se déplient) et les règles vérifiées quand vous en avez donné. | Regardez les lignes d’exception pour décider si une forme est une règle des données ou cache des erreurs de qualité. Les autres tableaux principaux restent résumés dans le tableau d’ensemble et dans le profil JSON. |
| Relations secondaires, redondantes et peu parlantes | Un seul bloc plié qui liste les directions miroirs, les liens entre membres équivalents, les liens transitifs directs, les caractéristiques éclipsées, les paires `low_lift` (`< 2 pp`), les tableaux instables sans règle candidate et les tableaux sans score défini. | Ouvrez-le pour voir pourquoi une paire a été reléguée (étiquettes de raison et note de référence) sans répéter des dizaines de matrices de contingence complètes. |
| Corrélations entre colonnes de nombres | Association linéaire de paires numériques sur les lignes communes : `Signal` (`Principale` ou `Secondaire`), `Coefficient`, `Force`, `Lignes communes`, `Note` et `Précision` (`exact`). | Une corrélation est une association linéaire, pas une cause. |
| Exploration et note de méthode | Ce que le planificateur a exploré sur l’échantillon de lignes du scan, et le rappel que les associations et les règles candidates ne font que décrire. | Une relation absente de l’échantillon peut quand même exister dans le fichier ; le sens de la cause et la validité dans le domaine relèvent d’un jugement extérieur. |

Le score d’association est le V de Cramér, corrigé du nombre de lignes et de classes, avec un
mot : négligeable, faible, modérée ou forte. Quand les effectifs attendus sont trop faibles pour
s’y fier, le rapport dit *Instable : effectifs faibles*. Une catégorie ou une classe de moins de
5 lignes ne rend pas à elle seule un tableau instable. Un tableau qui n’a qu’une seule catégorie
ou classe effective n’a pas de score et dit pourquoi. Tous les nombres sont exacts. Les colonnes
dont `exposure` vaut `mask` ou `hide` n’apparaissent jamais dans Relations.

Avec `--details`, quand au moins une relation est disponible, l’en-tête de la section et le
groupe **Graphiques** de la barre latérale renvoient à la
[page de graphiques des relations](charts.md#relations-charts-relationshipshtml)
(`charts-relationships.html#<dataset>`), et les [pages des colonnes](#page-de-colonne) concernées et
non retenues y renvoient aussi. Cette page montre toutes les cartes `primary` et `secondary`
avec les matrices de contingence complètes, toutes les exceptions et règles listées, des vues
ECharts interactives des relations, et un filtrage et un tri dans le navigateur.

## Analyses

**Rôle :** faire ressortir les constats les plus forts des dernières analyses de la seconde
lecture dans une vue compacte, avec la précision de chaque chiffre. La section lit
`report.datasets[].insights_summary`, apparaît quand la seconde lecture a calculé au moins une
analyse admissible au rapport, et se place avant la section Seconde lecture.

Le rapport principal garde sa section `Analyses` bornée, pour que les grands jeux de données
restent faciles à parcourir :

- **Bandeau de résumé** : le nombre total d’`Analyses` (cartes du jeu de données et des
  colonnes), `Familles couvertes` (sur 11 familles du rapport), `Colonnes couvertes`, les cartes
  `À la une` et les éléments `Masqué` quand des colonnes masquées ou cachées sont concernées.
- **Analyses du jeu de données** : les cartes qui portent sur le jeu de données
  (`Manquantes ensemble` et `Structure du JSON` à la racine) sont affichées en entier. Avec
  `--details`, `Manquantes ensemble` renvoie à `charts-missing.html`.
- **Analyses de colonnes les plus parlantes** : 5 cartes de colonnes mises à la une au plus (2
  au plus par famille), choisies de façon déterministe par une note d’intérêt normalisée dans
  `[0, 1]`. Avec `--details`, chaque carte à la une renvoie directement à sa carte sur la page
  de la colonne.
- **Toutes les analyses de colonnes par intérêt** : un tableau résumé avec recherche et filtre
  (`Tout` / `À la une`) qui liste toutes les analyses de colonnes par rang (`#`, `Famille`,
  `Colonne(s)`, `Indicateur clé`, `Intérêt`, `Précision`, `À la une`), avec des liens vers les
  pages de colonnes quand `--details` est présent.
- **Repli autonome sans `--details`** : quand `--details` est omis, un seul bloc plié contient
  jusqu’à 25 cartes restantes par ordre d’intérêt, avec une note qui renvoie à `--details`, à
  `tabalyst insights` ou au profil JSON quand il y en a davantage. Avec `--details` et dans
  `tabalyst insights`, chaque page de colonne montre toutes ses cartes en entier, avec
  `Lu dans le Scan`.

| Famille | Ce que dit une carte | À vérifier |
| --- | --- | --- |
| Valeurs avec une unité | Les nombres lus dans des montants, des pourcentages et des quantités : combien, combien étaient ambigus, invalides ou non lus, les nombres de chaque unité (minimum, médiane, moyenne, maximum) et leur distribution. | Les unités ne sont jamais converties. Quand une colonne mélange des unités, les chiffres globaux ne sont pas affichés et chaque unité se lit seule. Un pourcentage au-dessus de 100 est compté, pas corrigé. |
| Forme des nombres | Asymétrie, aplatissement en excès, quartiles, valeurs extrêmes de Tukey (modérées au-delà de 1,5 et lointaines au-delà de 3 écarts interquartiles), décimales avec lesquelles les nombres sont écrits, et deux vues de leur dispersion : des intervalles de même rapport et des intervalles d’effectifs à peu près égaux. | Les valeurs extrêmes suivent une règle empirique ; ce ne sont pas des erreurs. Avec beaucoup de nombres distincts, les quartiles sont des estimations et les valeurs extrêmes sont données par une fourchette. |
| Parties des dates | Le jour de la semaine, l’heure, le mois ou l’année, les dates après une date limite quand il y en a une de configurée, les dates invalides par raison et, pour les dates ambiguës, ce que changerait chaque lecture. | Les dates sont comptées telles qu’elles sont écrites ; un décalage horaire n’est jamais converti. La simulation ne change rien. |
| Valeurs laissées de côté | Les valeurs qu’aucune forme ne lit et celles qu’un détecteur trouve invalides ou ne reconnaît pas, avec leurs nombres exacts et leur premier enregistrement, et chaque forme sur toutes les occurrences. | Une liste est bornée quand elle le dit ; les nombres des valeurs qu’elle contient restent exacts. |
| Valeurs répétées | Les valeurs trouvées plus d’une fois, leurs occurrences et leur premier enregistrement, et les combinaisons de deux colonnes quand vous les demandez. | Sans la source, le premier enregistrement est absent. |
| Nombres par catégorie | Pour chaque valeur d’une catégorie, ses lignes, combien ont un nombre, et le minimum, la médiane, la moyenne et le maximum, avec la part de la variance qu’expliquent les catégories. | Elle montre une association entre deux colonnes, pas une cause. |
| Évolution le long du fichier | Les enregistrements, les valeurs et les valeurs manquantes de chaque dixième du fichier, à quel point la position les distingue (V de Cramér) et, pour une colonne qui a peu de valeurs, leur part dans chaque dixième et le dixième où chacune apparaît d’abord. | Un changement le long du fichier montre que la colonne a été remplie ou exportée autrement, pas pourquoi. Les dixièmes ont le même nombre d’enregistrements, donc une barre plus longue est une partie du fichier où il manque davantage de valeurs. |
| Manquantes ensemble | Pour le jeu de données, les blocs de colonnes qui manquent ensemble, les combinaisons de colonnes où il manque une valeur aux enregistrements et les paires de colonnes sans valeur dans les mêmes enregistrements ; sur une page de colonne, les autres colonnes sans valeur là où elle n’en a pas, avec leurs nombres et la part où les deux manquent. | Tous les nombres sont exacts. La carte montre que des valeurs manquent ensemble, pas pourquoi. Deux colonnes où il manque souvent des valeurs peuvent se recouper par hasard : comparez *Les deux* avec ce que donneraient les deux nombres s’ils étaient indépendants. Un bloc a besoin des combinaisons (`missing_patterns`) : voir [Combinaisons de valeurs manquantes](../scan/deep.md#combinaisons-de-valeurs-manquantes). |
| Structure du JSON | Les longueurs des tableaux d’un champ (chaque longueur, les quantiles) et les ensembles de clés qu’ont les objets, avec les clés qui manquent à chacun ; les ensembles de clés des enregistrements eux-mêmes sont seulement dans le panneau du jeu de données. | Les nombres sont exacts. Une liste d’ensembles qui se dit incomplète compte au moins ce nombre d’ensembles. La carte montre que des objets diffèrent, pas pourquoi. |
| Textes longs | Les mots, les lignes et les chiffres des textes par puissances de deux et par dixième des caractères, et les textes distincts distingués par une empreinte de 128 bits, avec les plus fréquents, désignés par leur empreinte. | Le nombre par empreinte porte sa propre étiquette : deux textes différents ne sont pris pour un seul que si leurs empreintes sont identiques. Les textes eux-mêmes ne sont jamais gardés. |
| Colonnes sensibles sans valeur | Les masques d’une colonne masquée et leurs nombres exacts et, pour les adresses et les numéros de téléphone, le nombre par classe. | Aucune valeur n’est listée, ni aucun nombre sous le plancher de `deep.sensitive.min_count` : les masques et les classes qui ont moins de valeurs sont regroupés. La carte n’est pas affichée pour une colonne qui cache ses valeurs, et l’analyse est désactivée tant que `deep.sensitive.enabled` n’est pas réglé. |
| Lu dans le Scan | Sur une page de colonne seulement : les quartiles des longueurs, les valeurs en dehors des fréquences listées, l’unité dominante, les dates par décennie et les périodes vides. | Calculé à partir du document, sans lire la source. |

Chaque chiffre porte sa propre étiquette (voir
[Comment les nombres sont qualifiés](#comment-les-nombres-sont-qualifiés)), parce qu’une même carte peut
contenir des nombres exacts à côté d’une médiane estimée : quand les nombres distincts dépassent
`deep.measures.max_values`, les nombres, les sommes et les extrêmes restent exacts et les
quantiles sont des estimations entre des bornes certaines. Une carte d’un rapport construit à
partir d’un document de scan dit quels chiffres viennent des valeurs que le Scan a gardées.

Quand les valeurs sans ambiguïté d’une colonne prouvent la façon d’écrire ses valeurs ambiguës,
la carte le dit : par exemple, 150 dates lues comme DMY, prouvé par 150 dates sans ambiguïté, ou
75 nombres lus avec la virgule décimale, prouvé par 150 valeurs sans ambiguïté. Les valeurs
ambiguës sont alors comptées avec les autres. Les valeurs d’une colonne dont l’exposition est
`mask` ou `hide` ne sont jamais listées.

## Seconde lecture

**Rôle :** dire ce que la seconde lecture a ajouté au rapport et ce qu’elle a laissé de côté. Le
rapport la lance de lui-même pour les analyses utiles et peu coûteuses ;
`tabalyst report --deep` la force. La section est absente d’un rapport créé avant l’existence de
la seconde lecture.

| Partie du rapport | Signification | À vérifier |
| --- | --- | --- |
| Introduction | Qui a décidé (automatique, forcée ou désactivée) et comment la seconde lecture s’est terminée. | Un rapport construit à partir d’un document de scan ne lit aucune source et le dit. |
| Calculées, Non calculées | Analyses avec un résultat, et analyses sautées ou en échec. | Une analyse sautée dit pourquoi dans sa ligne. |
| Déjà connu, Non choisies | Analyses auxquelles le scan répond déjà, et analyses que le planificateur a laissées de côté. | Les raisons sont listées sous le tableau : trop peu d’intérêt, un type mélangé, une valeur trop longue pour un ensemble exact. |
| Tableau | Chaque analyse avec son statut, ce qu’elle a trouvé et sa précision. | Les nombres exacts sont marqués exact ; un décompte de valeurs distinctes arrêté est une borne inférieure. |
| Note de bas de tableau | Si la source a été relue et comparée à l’empreinte du scan. | La source est vérifiée, donc aucun résultat ne mélange deux versions du fichier. |

Les résultats des dernières analyses sont présentés dans [Analyses](#analyses). La seconde
lecture complète aussi des chiffres ailleurs : le nombre exact de valeurs distinctes d’une
colonne que le scan a cessé de compter (marqué *2e lecture*), la médiane d’une colonne
numérique, les occurrences validées de chaque forme et la distribution des dates dans le temps.

## Limites et diagnostics

**Rôle :** rendre visibles les mesures incomplètes et les événements techniques du scan.

| Colonne du rapport | Signification | À vérifier |
| --- | --- | --- |
| Champ, Mesure | Où et quelle mesure s’est arrêtée. Une mesure du jeu de données n’a pas de champ. | Voyez si la mesure touchée est nécessaire à votre conclusion. |
| Raison, Limite | Pourquoi elle s’est arrêtée et la borne configurée. | Changez au besoin la [limite du scan](../reference/configuration.md#limites) concernée. |
| Au moins | Une borne inférieure prouvée, quand il y en a une. | Ne la lisez pas comme une estimation du nombre final. |

La section liste aussi les **Diagnostics** (code, niveau, nombre et emplacements
d’enregistrements, en nombre borné), les **Observations non suivies** au-delà de la limite de
champs et les observations **Coupées par la profondeur**, au-delà de la limite de profondeur du
lecteur.

## Réglages de l’analyse

**Rôle :** reproduire et interpréter le rapport. Cette section finale donne la portée effective,
les marqueurs de valeur manquante, la normalisation, les règles des types et des dates, les
seuils des détecteurs, la politique d’exposition, la représentation des valeurs, l’échantillon
de lignes et le SHA-256 de la source et, pour les colonnes d’identifiants, la version des
règles, les sources des copies de lignes réellement utilisées et les comptes rendus de Dedup lus
ou refusés. Consultez-la chaque fois qu’un nombre ou une reconnaissance diffère de ce que vous
attendiez ; la [référence de la configuration](../reference/configuration.md) explique comment
changer les réglages.

## Glossaire

La dernière section du rapport explique ses mots en langage simple : précision, médiane, pureté,
intérêt, dépendance fonctionnelle et d’autres. Elle est la même dans tous les rapports et
fonctionne sans connexion.
