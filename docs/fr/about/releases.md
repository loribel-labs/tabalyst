---
title: "Notes de version"
description: "Un court résumé de ce qui a changé dans chaque version de Tabalyst, de 0.1.x à 0.8.13."
---

## 0.8.13

La page de [Tabalyst Report](../report/index.md) gagne deux raccourcis. En tête du Bilan de qualité,
[Par thème](../report/read-report.md#par-thème) range les constats en cinq questions : complétude,
unicité, validité, cohérence et valeurs rares. Un thème sans constat dit si tout a été contrôlé ou
seulement une partie.

Au-dessus de l’[Aperçu des colonnes](../report/read-report.md#aperçu-des-colonnes), des boutons
gardent les colonnes d’un seul usage : identifier, regrouper, mesurer, situer dans le temps ou
décrire.

Les deux existent en français et en anglais. Les constats et leurs nombres ne changent pas.

Le profil JSON passe à la [révision 13](../report/profile-changelog.md#version-020-révision-13). Cette
version ne lit pas un `report.json` écrit par une version précédente : relancez `tabalyst report`.

## 0.8.12

[Tabalyst Compare](../compare/index.md) peut maintenant trouver seul l’ordre du jour et du mois.
[`--date-order auto`](../compare/index.md#laisser-compare-chercher-lordre) lit la référence et le
fichier de départ avant la comparaison. Il garde un seul ordre quand toutes les dates concordent, ou
trouve la colonne qui explique les deux ordres, comme la source de la ligne. Les résultats montrent
les lignes qui prouvent chaque ordre, et les options qui donnent le même résultat sans recherche.
Sans preuve suffisante, les dates restent ambiguës et un avertissement dit pourquoi.

Rien n’est cherché sans votre demande, et les comptes des autres comparaisons ne changent pas.

Le document JSON des lignes change : la [révision 6](../compare/index.md#révisions-du-format) ne se lit
pas comme celle de la 0.8.11. Relancez les comparaisons précédentes. Le document de `--columns` ne
change pas.

## 0.8.11

[Tabalyst Compare](../compare/index.md) peut maintenant lire des fichiers qui mélangent des dates
avec le jour en premier et avec le mois en premier, comme un fichier assemblé à partir de plusieurs
sources. Avec [`--date-order-by`](../compare/index.md#un-ordre-pour-chaque-valeur-dune-colonne), une
colonne comme la source donne l’ordre des dates de chaque ligne. Les résultats comptent ce que chaque
ordre a tranché, et un avertissement dit quand il ne convient pas aux dates.

Avec `--key`, le terminal montre maintenant l’avancement de la recherche des
[clés modifiées](../compare/index.md#clés-probablement-modifiées), qui peut être longue sur de gros
fichiers.

Le document JSON des lignes change : la [révision 5](../compare/index.md#révisions-du-format) ne se lit
pas comme celle de la 0.8.10. Relancez les comparaisons précédentes. Le document de `--columns` ne
change pas.

## 0.8.10

[Tabalyst Compare](../compare/index.md) peut maintenant laisser de côté ce qui ne compte pas pour
vous. [`--ignore`](../compare/index.md#ignorer-une-colonne) saute une colonne, comme une date de mise
à jour, et [`--tolerance`](../compare/index.md#accepter-un-écart-entre-deux-nombres) accepte un écart
entre deux nombres, comme un centime. Les résultats nomment les colonnes ignorées et comptent à part
les écarts acceptés.

Avec `--key`, une ligne supprimée et une ligne ajoutée qui sont probablement la même ligne sous
[une autre clé](../compare/index.md#clés-probablement-modifiées), comme `00123` et `123`, sont
signalées. Les nombres de lignes ne changent pas. Avec `--details`, la page d’une colonne montre
[de combien ses nombres ou ses dates ont bougé](../compare/index.md#écarts-entre-les-nombres-et-entre-les-dates).

`--columns` accepte maintenant `--details` : une page par colonne dessine
[sa distribution dans chaque fichier](../compare/index.md#distributions-des-colonnes) et mesure de
combien elle s’écarte du fichier précédent.

Les documents JSON de Compare changent : [révision 4](../compare/index.md#révisions-du-format) pour
les lignes et [révision 2](../compare/index.md#le-document-de---columns) pour `--columns`. Ils ne se
lisent pas comme ceux de la 0.8.9. Relancez les comparaisons précédentes.

## 0.8.9

[Tabalyst Compare](../compare/index.md) peut maintenant
[comparer les colonnes de plusieurs fichiers](../compare/index.md#comparer-les-colonnes-de-plusieurs-fichiers)
au lieu de leurs lignes. `--columns` lit des fichiers au contenu de même nature, comme des exports
annuels, et dit ce qui a changé de l’un au suivant : colonnes ajoutées ou retirées, types, valeurs
manquantes, étendues et valeurs.

Ce que devient un fichier de départ (`--start`) se lit plus facilement. Une date seulement écrite
dans un autre format est comptée à part des nouvelles différences, et
[`--date-order`](../compare/index.md#dates-qui-se-lisent-de-deux-façons) tranche les dates qui se
lisent de deux façons, comme `03/04/2026`. Un avertissement dit quand une colonne mélange les deux
ordres. Les doublons supprimés et les valeurs vidées ont leurs
propres nombres. Le tableau des colonnes se trie et se filtre, les exemples se filtrent par statut,
et un graphique montre les nouvelles différences.

Le document JSON de Compare passe à la [révision 3](../compare/index.md#révisions-du-format), qui ne
se lit pas comme la révision 2. Relancez les comparaisons précédentes.

Les pages de colonne du rapport et d’[Insights](../insights/index.md) ont le même logo que les
autres pages.

## 0.8.8

[Tabalyst Compare](../compare/index.md) explique maintenant les différences entre des fichiers
CSV. La commande donne la
[nature de chaque différence](../compare/index.md#la-nature-dune-différence) (espaces, casse,
même nombre, autre date…) et regroupe les changements qui se répètent. Elle compare
[plusieurs fichiers à une référence](../compare/index.md#plusieurs-fichiers-face-à-une-référence),
côte à côte, et avec `--start` elle dit
[ce que devient un fichier de départ](../compare/index.md#ce-que-devient-un-fichier-de-départ) :
réparé, non touché, toujours différent ou nouveau. `--details` ajoute des
[pages avec des graphiques](../compare/index.md#graphiques-et-pages-de-détails), et
`--language fr` écrit les pages en français. Chaque page a une barre latérale, comme le rapport.

Deux comportements changent. Une clé répétée dans un fichier n’arrête plus la commande : la
première ligne de chaque clé est comparée et un avertissement compte les autres. Le document JSON
passe à la [révision 2](../compare/index.md#révisions-du-format), qui ne se lit pas comme la
révision 1 : les résultats sont dans la liste `compared`. Relancez les comparaisons précédentes.

`--force` ne remplace plus jamais l’un des fichiers à comparer. Jusqu’à la version 0.8.7, un
chemin de sortie qui menait à l’un d’eux le remplaçait.

Cette documentation est maintenant disponible en français.

## 0.8.7

[Tabalyst Report](../report/index.md) se lit maintenant sans connaître le vocabulaire de
l’analyse de données. Un résumé ouvre le rapport, chaque colonne reçoit une courte lecture de ce
à quoi elle peut servir, les constats sont listés dans l’ordre où les regarder, et les faits
inhabituels sont posés comme des questions. Un glossaire termine la page. Rien n’est retiré :
les chiffres techniques restent. Le profil JSON contient cette lecture dans
[`guide`](../report/json-profile.md#guide) (révision 12 de Report).

Le rapport et les pages [Insights](../insights/index.md) peuvent être écrits en français :
ajoutez `--language fr`, ou réglez `report.language`. L’anglais reste la langue par défaut, et
le profil JSON est le même dans les deux langues.

[Tabalyst Generate](../generate/insurance.md) corrige les fichiers Insurance écrits avec
`--locales en,fr` : les fichiers français étaient vides ou incomplets, et contiennent maintenant
les mêmes données qu’avec `--locales fr`. Les tables anglaises de `--relational` ne gardent plus
trois valeurs en français : on y lit `completed`, `online` et `partner`.

L’[exemple e-commerce](../generate/ecommerce.md) n’entasse plus 5 % de ses commandes dans les
quatre derniers jours : seules les commandes des cinq derniers jours sont encore `Shipped`, soit
environ 0,4 % du fichier par défaut. La même graine donne un autre fichier qu’avec 0.8.6. La
durée affichée par Report et Insights ne compte plus deux fois la lecture de la source.

## 0.8.6

[Tabalyst Report](../report/index.md) s’ouvre sur la compréhension des données. Le rapport se
lit en quatre groupes : Comprendre les données, Qualité des données, Analyse détaillée et
Référence technique. Le premier groupe montre les chiffres clés du jeu de données, la
composition de ses colonnes par famille et par type technique (un clic sur un type ne garde que
ses colonnes), jusqu’à seize faits marquants et douze distributions principales, puis l’Aperçu
des colonnes et l’Aperçu des données. L’ancien tableau Summary est séparé en Aperçu des colonnes
et [Qualité par colonne](../report/read-report.md#qualité-par-colonne). Chaque pourcentage a deux
décimales fixes. Le profil JSON contient ces chiffres dans
[`understand`](../report/json-profile.md#understand) (révision 11 de Report). La classification
établit un identifiant unique avec le nombre exact des valeurs analytiques de la seconde lecture
et ajoute la particularité `fixed_length` (catalogue 5) : un scan écrit avant est réutilisé avec
un avertissement.

## 0.8.5

Ajoute une première version de [Tabalyst Compare](../compare/index.md) : `tabalyst compare`
compte les lignes supprimées, modifiées et ajoutées entre deux fichiers CSV qui ont les mêmes
colonnes, selon l’ordre des lignes ou par une colonne de clé (`--key`), et écrit une page web et
un document JSON.

L’encodage d’un fichier CSV est détecté par défaut (`csv.encoding: auto`) : chaque fichier est
lu en UTF-8 (avec ou sans indicateur d’ordre des octets), en UTF-16 après son indicateur d’ordre
des octets, sinon en Windows-1252, d’après ses 4 premiers Mio. Un fichier UTF-8 avec quelques
octets égarés n’est jamais lu en Windows-1252 : la lecture s’arrête avec un message. Un
`--encoding` explicite n’est jamais remplacé. Un scan écrit avec l’ancienne valeur par défaut
`utf-8-sig` a un autre `config_sha256` et peut être considéré comme périmé.

## 0.8.4

[Tabalyst Generate](../generate/index.md) ajoute une période de génération : `--year`, ou
`--start-date` et `--end-date`, placent la date principale de chaque ligne de
[`crm`](../generate/crm.md), [`ecommerce`](../generate/ecommerce.md) et
[`insurance`](../generate/insurance.md) dans une période fermée, et les profils d’anomalies la
suivent. L’emplacement des fichiers change aussi : les fichiers CSV principaux sont au premier
niveau de la destination et tous les autres fichiers (original propre, journal des changements,
résumé, vérité de référence, fichiers de succursales, métadonnées) vont dans un dossier nommé
d’après leur fichier principal, avec `--metadata` et `--no-metadata` pour choisir les
métadonnées de génération. Les scripts qui lisent ces fichiers au premier niveau de la
destination doivent mettre leurs chemins à jour : voir
[Fichiers et dossiers de sortie de Generate](../generate/outputs.md).

## 0.8.3

Ajoute [Tabalyst Insights](../insights/index.md) (`tabalyst insights`,
`tabalyst.generate_insights()`), qui écrit une page d’index et une page de tableau de bord
autonome pour chaque colonne, textes et identifiants compris.
[Tabalyst Report](../report/index.md) refond les sections Relations et Analyses autour de
résumés JSON déterministes (`relations` et `insights_summary` dans la révision 10 de Report), et
`--details` ajoute la page [`charts-relationships.html`](../report/charts.md), avec un graphe
interactif et des filtres dans le navigateur. [Tabalyst Scan](../scan/deep.md) ajoute
`date_stats`, `date_delta` et `grouped_temporal_distribution` à la seconde lecture (révision 7
de Deep). [Tabalyst Generate](../generate/index.md) ajoute l’exemple
[`ecommerce`](../generate/ecommerce.md) (commandes des États-Unis et du Canada) et enrichit les
règles entre colonnes de [`crm`](../generate/crm.md).

## 0.8.1

[Tabalyst Generate](../generate/index.md) unifie le nom du fichier principal généré en
`insurance-main.csv` pour toutes les langues (et abandonne `insurance-principal.csv`), avec des
noms symétriques en mode multilingue (`insurance-main-en.csv`, `insurance-main-fr.csv`).
Enrichit la documentation d’une section `Locales and languages` et d’un tableau de
correspondance complet entre les en-têtes anglais et français. La démo publique
`insurance-customers` et son rapport interactif sont mis à jour en anglais.

## 0.8.0

[Tabalyst Generate](../generate/index.md) livre le moteur de référence complet **Insurance V2**,
qui fait de la génération de clients d’assurance un banc d’essai open source pour la qualité des
données, les stratégies d’échantillonnage et l’apprentissage automatique. Chaque profil de
scénarios produit automatiquement une vérité de référence (`truth.csv`, `rules.json`,
`metrics.json`, `manifest.json`). Ajoute des niveaux de rareté à nombre exact (`rare_events`),
la génération d’une base relationnelle normalisée de 4 tables (`--relational`), des biais
opérationnels dans l’ordre des lignes (`--row-order`), des mécanismes d’absence
(`missing_mechanisms`), une dérive temporelle et une évolution du schéma (`schema_drift`), des
cibles supervisées de détection de fraude et des partitions sans fuite (`splits.csv`), et des
cas limites techniques. La génération est maintenant en anglais par défaut (`--locales en`,
`insurance-main.csv`, données démographiques et titres anglais, démo en anglais), avec le
français en option (`--locales fr`). Comprend la prise en charge complète de l’API Python et des
mesures empiriques dans `tabalyst-lab`.

## 0.7.7

[Tabalyst Sample](../sample/index.md) reçoit la méthode [`mixed`](../sample/mixed.md) :
`--first-rows`, `--random-rows` et `--last-rows` gardent le début du fichier, un tirage
aléatoire des autres lignes et la fin, sans garder deux fois une même ligne.
[Tabalyst Generate](../generate/index.md) montre une progression par lignes pour `insurance` et
`crm`, comme pour `computer`.

## 0.7.6

[Tabalyst Report](../report/index.md) compte les combinaisons de valeurs manquantes d’un jeu de
données (`missing_patterns`, dans la seconde lecture), nomme dans le rapport les blocs de
colonnes manquantes ensemble, et `--details` écrit une première
[page de graphiques](../report/charts.md), `charts-missing.html`, avec un diagramme UpSet de ces
combinaisons. `--details` lance maintenant la seconde lecture, comme `--deep`, et les pages de
graphiques chargent Apache ECharts depuis un CDN (figé par son empreinte SRI) ; `report.html` ne
charge toujours rien de l’extérieur. Le document de seconde lecture est à la révision 5 et le
profil de Report à la révision 6.

## 0.7.5

[Tabalyst Generate](../generate/index.md) relie les colonnes de ses exemples entre elles, pour
que les fichiers puissent tester des analyses entre colonnes : montants, probabilités et étapes
des affaires CRM, dates dans l’ordre et territoires de vente ; contrats de voyage, sinistres et
primes selon l’âge pour Insurance ; avis qui viennent avec le temps pour Computer. Les fichiers
propres ne contiennent aucune exception à ces règles, et chaque exemple reçoit un profil
`rule_breaks` qui les enfreint exprès, chaque changement étant nommé dans le journal des
changements. La même graine donne d’autres fichiers qu’avec 0.7.4. Aucun format JSON ne change.

## 0.7.4

[Tabalyst Sample](../sample/index.md) reçoit une deuxième méthode stratifiée.
`stratified-balanced` garde jusqu’à `--per-value N` lignes aléatoires de chaque valeur d’un ou
de plusieurs champs, et toutes celles d’une valeur plus rare, pour que les valeurs rares soient
bien représentées ; sa taille découle des données. `stratified` garde maintenant au moins une
ligne de chaque valeur, et s’arrête avec une erreur claire quand la taille demandée est
inférieure au nombre de valeurs (avant, une valeur rare pouvait n’avoir aucune ligne, donc un
échantillon peut différer de celui fait avec 0.7.3). Aucun format JSON ne change.

## 0.7.3

[Tabalyst Generate](../generate/index.md) est bien plus rapide pour Computer (30 000 lignes avec
erreurs en deux langues en environ 17 secondes au lieu de 8 minutes, et plus vite encore avec
plusieurs processus) et plus simple à utiliser pour un seul jeu de données. `-o` écrit un seul
fichier CSV Computer, avec des erreurs quand vous donnez un profil d’anomalies
(`--anomaly-profile`) ; `--locales en` ou `--locales fr` écrit une seule langue ;
`--anomaly-profile` accepte plusieurs profils pour obtenir une variante de chacun ; `--workers`
fixe le nombre de processus. La commande montre sa progression, avec le temps restant, et se
termine par un relevé des durées. La même graine donne toujours les mêmes données, et aucun
format JSON ne change.

## 0.7.2

Report distingue les répétitions d’une colonne d’identifiant qu’expliquent des copies exactes de
lignes entières de celles entre des enregistrements distincts (`identifier_uniqueness`,
`report --dedup-report`), avec une lecture « presque unique » sans engagement. La seconde lecture
peut compter les copies de lignes et les valeurs distinctes après normalisation (`scan --deep`).
Report passe à la révision de format 5 et la seconde lecture à la révision 4, donc les documents
plus anciens doivent être refaits.

## 0.7.1

Ajoute [Tabalyst Dedup](../dedup/index.md) : `tabalyst dedup` trouve les lignes en double
exactes des fichiers CSV et écrit les lignes uniques, les lignes répétées et un compte rendu
JSON, avec des lots, des exécutions incrémentales et l’API Python (`dedup_csv`,
`generate_dedups`).

## 0.7.0

Refond Scan et les formats JSON : échantillons à la précision déclarée, formes déduites,
observations, page web du scan et seconde lecture (`scan --plan`, `scan --deep`) que Report
choisit automatiquement quand elle en vaut la peine. Ajoute les échantillons intelligents
(`sample --sample-method smart`). Scan et Report passent à la révision de format 4, donc les
documents plus anciens doivent être refaits. Generate lit maintenant des dossiers de paquet au
lieu des fichiers `definition_version: 1` et ajoute l’exemple Computer.

## 0.6.2

Ajoute [Tabalyst Generate](../generate/index.md) pour créer des jeux de données CSV synthétiques
à partir de définitions YAML, avec des exemples CRM et assurance fournis et des variantes avec
anomalies consignées en option.

## 0.6.1

Facilite le choix d’un tableau Excel ou d’une collection. Réorganise la documentation.

## 0.6.0

Ajoute la prise en charge des classeurs Excel.

## 0.5.1

Choisit une collection JSON depuis `report` et depuis la sortie même d’`inspect`.

## 0.5.0

Ajoute Tabalyst Inspect et la prise en charge de JSON Lines.

## 0.4.4

Scans CSV rapides par défaut.

## 0.4.3

Première version bêta.

## 0.4.2

Rend les scans plusieurs fois plus rapides sur les grands fichiers.

## 0.4.1

Ajoute la détection adaptative pour les colonnes aux nombreuses valeurs distinctes et une durée
de rapport qui inclut le scan.

## 0.4.0

Présente Tabalyst Scan, un moteur d’analyse en flux pour CSV et JSON.

## 0.3.0

Présente Tabalyst Sample.

## 0.2.0

Présente une boîte à outils organisée en commandes : `tabalyst report INPUT... [OPTIONS]`.

## 0.1.x

Premières versions empaquetées.
