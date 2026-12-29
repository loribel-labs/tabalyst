---
title: "Limites connues"
description: "Ce que Tabalyst ne fait pas encore pendant sa bêta, dont les limites des rapports JSON, le budget de détection des doublons et les formats JSON expérimentaux."
---

Tabalyst est en bêta. Cette page liste ce qu’il ne fait pas encore, pour que vous puissiez juger
s’il convient à vos données. Une limite est retirée de cette page quand une version publiée la
lève.

## Entrées

- **CSV, JSON, JSONL et Excel seulement.** `tabalyst report` et `tabalyst scan` lisent les
  fichiers CSV, JSON, JSONL (`.jsonl`, `.ndjson`) et Excel (`.xlsx`, `.xlsm`) ;
  `tabalyst inspect` lit les fichiers JSON, JSONL et Excel ; `tabalyst sample` ne lit que les
  fichiers CSV. Les anciens classeurs `.xls`, `.xlsb` et `.ods`, le XML, le GeoJSON, le JSON
  compressé, Parquet et les bases de données ne sont pas pris en charge ; exportez-les d’abord
  en CSV, ou enregistrez le classeur en `.xlsx`.
- **Un tableau par classeur Excel.** Tabalyst analyse la seule feuille ou le seul tableau nommé
  qu’[Inspect](../inspect/excel.md) sélectionne. Quand plusieurs sont également plausibles,
  `scan` et `report` s’arrêtent jusqu’à ce que vous en choisissiez un avec `--collection` ou
  dans le fichier Inspect. Les blocs d’une feuille séparés par des lignes vides ne sont pas
  découpés en plusieurs tableaux, et les lignes de total ou de note sous les données comptent
  comme des enregistrements. L’en-tête est cherché dans les 50 premières lignes d’une feuille,
  par une règle mesurée uniquement sur des classeurs synthétiques ; réglez `excel.header_row`
  quand elle choisit la mauvaise ligne.
- **Cellules Excel.** Excel n’a qu’un type de nombre, donc un nombre entier est lu comme un
  entier, même dans une colonne de décimaux. Les dates sont lues comme du texte ISO que le
  détecteur de dates reconnaît, et une formule comme sa dernière valeur calculée. Une vraie
  cellule d’erreur (`#DIV/0!`) et une formule jamais calculée se lisent comme des cellules vides
  et ne peuvent pas être comptées. Les cellules fusionnées gardent leur valeur dans la cellule
  en haut à gauche seulement, et un en-tête sur deux niveaux est lu par sa dernière ligne. Un
  classeur est lu en mémoire feuille par feuille, environ 0,9 octet par octet de XML de la
  feuille : une feuille de plus de 1 Gio de XML est refusée, et la lecture d’un million de
  lignes de huit colonnes demande environ 4 secondes et 360 Mo. Les classeurs protégés par un
  mot de passe sont refusés.
- **Une collection par source JSON par défaut.** Tabalyst analyse la seule collection
  d’enregistrements qu’[Inspect](../inspect/json.md) sélectionne. Quand plusieurs tableaux sont
  également plausibles, `scan` et `report` s’arrêtent jusqu’à ce que vous en choisissiez un avec
  `--collection` ou dans le fichier Inspect. Un fichier JSON qui est un objet seul, une valeur
  simple ou un tableau de valeurs simples n’a pas de collection et n’est pas transformé en jeu
  de données d’une ligne. Inspect ne cherche les tableaux qu’à travers les clés d’objets, à une
  profondeur d’au plus `scan.json.discovery_max_depth` (3), et quand il en trouve plus de 100 il
  n’en sélectionne aucun. Les relations entre collections ne sont pas analysées.
- **Inspect sélectionne par la taille, pas par le nom.** Une collection est sélectionnée
  d’office quand elle est le seul tableau d’objets, ou qu’elle a au moins 10 fois plus
  d’éléments que la suivante. Un grand tableau à côté d’un autre bien plus grand, comme dans un
  export relationnel, peut être sélectionné sans être celui que vous voulez : vérifiez
  `selection` dans le fichier Inspect.
- **Inspect observe les premiers enregistrements.** Ses champs, ses profondeurs et ses
  imbrications viennent des 1 000 premiers enregistrements de chaque collection ; un champ qui
  apparaît plus tard est trouvé par le scan, mais n’est pas listé dans le fichier Inspect.
  Inspect lit toute la source, donc sa durée augmente avec la taille du fichier ; sur des
  mesures synthétiques, environ un dixième de la durée d’un scan.
- **Pas d’éclatement des tableaux, pas de JSONPath.** Les tableaux n’ajoutent jamais
  d’enregistrements (`arrays.mode` vaut `preserve`), et les chemins de collection utilisent une
  syntaxe limitée : des clés depuis la racine, avec `[]` à la fin.
- **Inspect est pour JSON, JSONL et Excel.** `tabalyst inspect` refuse les fichiers CSV.
- **Les rapports JSON analysent les champs simples.** Les colonnes d’un rapport JSON sont les
  champs qui contiennent des chaînes, des nombres, des booléens ou des nuls. Les objets et les
  tableaux n’apparaissent que dans sa section [Structure du JSON](../report/json.md#structure).
  Un champ absent d’un objet compte comme manquant, comme un nul ou une valeur vide ; quand
  l’objet lui-même est absent, ses champs ne sont pas comptés comme manquants.
- **Entiers JSON.** Les entiers de plus de 4 300 chiffres, la limite de Python, rendent un
  fichier JSON invalide.
- **Un JSON invalide arrête tout.** Une erreur de syntaxe n’importe où dans un fichier `.json`,
  même après les enregistrements observés par Inspect, fait échouer l’inspection et le scan :
  Tabalyst ne récupère pas un document endommagé. Dans un fichier JSONL, seules les lignes
  touchées sont exclues.
- **Lignes JSONL.** Une ligne est lue en UTF-8 et analysée en entier, jusqu’à
  `scan.limits.max_line_bytes` (16 Mio, au plus 256 Mio) ; l’analyse d’une ligne demande environ
  7 à 13 fois sa taille en mémoire. Un fichier compressé ou dans un autre encodage que l’UTF-8
  n’est pas lu.
- **Une seule ligne d’en-tête.** Le premier enregistrement est toujours l’en-tête.
- **Structure stricte.** Un enregistrement avec trop ou trop peu de champs, ou une ligne vide au
  milieu des données, arrête l’analyse de ce fichier avec une erreur. `tabalyst scan` et
  `tabalyst report` peuvent plutôt exclure ces enregistrements avec la politique d’erreurs
  `tolerant` (`scan.errors.policy`) ; le rapport les liste alors dans son point
  `excluded_records`.
- **Pas de recherche récursive.** `tabalyst report *.csv` lit les fichiers correspondants d’un
  seul dossier ; il ne parcourt pas les sous-dossiers. Il en va de même pour `sample` et `scan`.

## Taille et performances

- **Les lignes en double ont un budget.** Les rapports et les scans lisent le fichier une fois
  en flux, avec une mémoire bornée par les limites du scan. La détection des lignes en double
  conserve environ 80 octets par ligne distincte, jusqu’à `scan.limits.max_tracked_records`
  (2 000 000 de lignes par défaut). Au-delà, les lignes suivantes ne sont comparées qu’aux
  lignes conservées, donc le rapport montre une borne inférieure comme `≥ 12`. Relevez la limite
  pour un nombre exact, ou réglez `scan.records.duplicates` à `false` pour sauter la détection.
  Le nombre est exact sous la limite ; pour obtenir le nombre exact de lignes en double d’un
  fichier plus grand, ou les lignes elles-mêmes, utilisez [`tabalyst dedup`](../dedup/index.md).
- **Dedup compare des lignes entières, exactement.** [`tabalyst dedup`](../dedup/index.md) ne
  lit que les fichiers CSV et trouve les lignes dont toutes les cellules sont identiques : il ne
  cherche pas les quasi-doublons, ni les doublons sur certaines colonnes seulement ou après une
  normalisation, et il ne retire pas de lignes de la source. Une source contient au plus
  10 000 000 d’enregistrements par défaut. Au-delà du budget de mémoire (512 Mio par défaut), il
  continue sur le disque, ce qui prend environ deux fois plus de temps. Il ne vérifie pas
  l’espace disponible pour ses sorties avant de commencer et ne les verrouille pas : ne lancez
  pas deux commandes à la fois sur les mêmes sorties.
- **La portée de Compare est limitée.** [`tabalyst compare`](../compare/index.md) lit des
  fichiers CSV qui ont les mêmes colonnes dans le même ordre (jusqu’à 20 fichiers
  face à une référence, avec un fichier de départ facultatif), apparie les lignes selon leur ordre
  ou par une colonne de clé, dont il compare la première ligne de chaque valeur, et compare les
  valeurs comme du texte, sans les colonnes données à `--ignore` et en comptant à part les nombres qui
  respectent une `--tolerance` absolue. Il donne la nature de chaque différence, valeur par valeur, sans le reste
  de la colonne : des nombres restent ambigus, et des dates aussi, sauf si
  `--date-order` donne leur ordre, un seul pour tous les fichiers ou, avec `--date-order-by`, un pour
  chaque valeur d’une colonne, ou si `--date-order auto` en trouve assez de preuves. Avec `--columns`,
  il compare plutôt les mesures de chaque colonne, avec les graphiques des distributions quand
  `--details` est donné ; les nombres qui ont plus de 100 000 valeurs distinctes demandent alors une
  seconde lecture du fichier. Son résumé et
  ses messages sont en anglais seulement, et il n’a pas
  encore de fonction Python.
- **Fichiers dérivés dans les motifs de noms.** `tabalyst dedup` ignore les fichiers qu’il a
  écrits quand un motif les trouve, mais `report`, `scan` et `sample` ne le font pas encore : un
  motif comme `*.csv` lit aussi `customers.unique.csv`. Nommez les sources, ou écrivez les
  sorties de Dedup dans un autre dossier avec `-d`.
- **Pas de progression par ligne.** La progression du rapport et du scan montre la part du
  fichier déjà lue, pas un nombre de lignes.
- **Un seul lecteur par fichier.** Les fichiers de 16 Mio ou plus sont analysés par plusieurs
  processus, mais chaque fichier est lu par un seul, ce qui limite la vitesse sur les très
  grands fichiers. Plusieurs fichiers sont traités l’un après l’autre, pas en parallèle.

## Analyse

- **Les types sont des indications.** Les types détectés décrivent les valeurs ; Tabalyst ne
  convertit et ne valide jamais les données selon des règles métier.
- **Les preuves des détecteurs ne sont pas dans les rapports.** Le rapport montre ce que chaque
  détecteur a reconnu, avec ses formats, et les groupes de variantes de normalisation de chaque
  colonne. Les exemples et les détails qui servent de preuves à chaque détecteur ne sont que
  dans les documents de `tabalyst scan`.
- **Les dates ambiguës restent ambiguës dans un scan.** Il ne tranche jamais des valeurs comme
  `02/03/2025` d’après les autres valeurs de la colonne ; réglez
  `scan.detectors.date.ambiguous_order` pour les lire d’une seule façon. La seconde lecture les
  lit dans l’ordre que prouvent les autres dates de la colonne, quand elles concordent toutes
  ([`deep.datetime.infer_order`](../reference/configuration.md)).
- **La syntaxe seulement.** Les détecteurs vérifient la forme des valeurs, jamais si une
  adresse, un numéro ou un code existe.
- **Valeurs rares et tardives dans les grandes colonnes.** Dans une colonne de plus de
  `scan.detection.warmup_values` valeurs distinctes (10 000 par défaut), un détecteur qui n’a
  reconnu aucune des premières, ou seulement quelques-unes au début
  (`scan.detection.rare_share`), cesse de tester les autres, sauf environ une valeur sur 100.
  Une adresse courriel, un numéro de téléphone ou un code rare qui n’apparaît que plus tard peut
  passer inaperçu, et une valeur sensible n’est alors pas masquée. Réglez
  `scan.detection.warmup_values` à `0` pour tester toutes les valeurs.
- **Valeurs manquantes.** Par défaut, seules les cellules vides ou faites d’espaces sont
  manquantes. `NA`, `NULL` ou `NaN` restent du texte, sauf si vous les déclarez dans
  `scan.values.null_markers` dans un [fichier de configuration](../reference/configuration.md).

## Sorties et interfaces

- **Formats JSON expérimentaux.** Le [profil JSON](../report/json-profile.md), le
  [format du scan](../scan/format.md) et le [format d’Inspect](../inspect/format.md) peuvent
  changer de façon incompatible d’une version à l’autre. Aucun outil de migration n’est fourni :
  un fichier Inspect d’une autre version est refusé, et `tabalyst inspect --force` en écrit un
  nouveau. Vérifiez `format_version` et `format_revision` avant de lire un profil, un scan ou un
  fichier Inspect.
- **Les fichiers Inspect vous appartiennent.** `tabalyst scan` et `tabalyst report` n’écrivent
  et ne modifient jamais le fichier Inspect à côté d’une source ; seul `tabalyst inspect` le
  fait. Une source dont le nom se termine par `-inspect.json` ne peut pas être utilisée sans
  être renommée.
- **Commandes susceptibles de changer.** Les commandes et les options peuvent changer de façon
  incompatible tant que Tabalyst est en bêta. Mettez à jour souvent avec
  `pip install --upgrade tabalyst` : cette documentation décrit la dernière version.
- **Langues des pages.** Le rapport HTML et les pages Insights existent en anglais et en
  français (`--language fr`), comme les pages de Compare. Les pages de Scan
  et de Sample n’existent qu’en anglais.
- **Données brutes dans les sorties.** Le rapport, le profil JSON et les documents de scan
  contiennent des valeurs du fichier source, dont un échantillon de lignes dans les rapports.
  Les colonnes sensibles, comme les adresses courriel et les numéros de téléphone, ne sont pas
  encore traitées : toutes les valeurs sont listées par défaut, et
  `scan.exposure.sensitive_values` peut masquer ou cacher celles des colonnes où un détecteur
  sensible trouve une correspondance. Partagez les sorties comme vous partageriez les données.
- **Les expressions régulières sont exécutées telles quelles.** Celles des formes du scan
  s’exécutent sans délai maximal.
