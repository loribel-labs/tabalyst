---
title: "Glossaire"
description: "Les termes utilisés dans la documentation et le rapport de Tabalyst, avec leurs équivalents anglais, et les noms qui ne sont jamais traduits."
---

Ce glossaire fixe le vocabulaire de la documentation de Tabalyst. L’anglais est la langue
source ; les termes français ci-dessous sont ceux de la documentation et des rapports en
français.

## Jamais traduits

Gardez-les exactement tels quels dans toutes les langues :

- les noms de produits `Tabalyst`, `Tabalyst Report`, `Tabalyst CSV Report`, `Tabalyst Scan`,
  `Tabalyst Inspect`, `Tabalyst Dedup`, `Tabalyst Compare` et
  `Tabalyst Generate` ;
- les commandes et les options, comme `tabalyst report`, `-o`, `--output-dir` ou `--config` ;
- les clés et les valeurs JSON, comme `format_version`, `with_issues` ou `mixed` ;
- les noms de fichiers et les chemins, comme `report.json` ou `executions.json` ;
- les modules, fonctions et paramètres Python, comme `tabalyst.analyze()`.

## Termes

| Français | Anglais | Signification |
| --- | --- | --- |
| boîte à outils | toolkit | Ce qu’est Tabalyst : un ensemble d’outils pour des données qu’on ne connaît pas |
| rapport | report | Le fichier HTML interactif produit par `tabalyst report` |
| profil, profil JSON | profile, JSON profile | Le fichier `report.json` qui décrit un jeu de données |
| profil de colonne | column profile | La partie du profil qui décrit une colonne |
| jeu de données | dataset | Les données tabulaires analysées |
| fichier source | source file | Le fichier CSV donné à Tabalyst |
| vue d’ensemble | dataset overview | La section du rapport qui résume tout le jeu de données |
| constat | finding | Ce qu’une règle a trouvé dans une colonne : un nombre d’une seule unité, dans une population, avec sa précision. Une erreur, un point à vérifier ou une information |
| erreur | Error | Un constat dont une règle prouve qu’il est invalide, comme une date qui n’existe pas dans le calendrier |
| point à vérifier | Issue | Un constat d’ambiguïté ou d’écart qui mérite un coup d’œil, jamais la preuve d’une erreur. Le rapport n’a pas de classe Avertissement |
| signal | signal | Une tuile de la vue d’ensemble qui additionne une sorte de constat sur les colonnes concernées |
| classification | classification | La famille et le type d’une colonne (par exemple Identifiant, Texte / Texte court), décidés d’après les preuves du scan et précisés par la seconde lecture ; la colonne **Type** du rapport |
| identifiant unique | Unique ID | Une colonne d’identifiants sans valeur manquante et dont un nombre exact prouve que chaque valeur est distincte sur toutes les lignes (unicité brute) |
| unicité de l’identifiant | identifier uniqueness | La lecture que fait le rapport d’une colonne d’identifiants, qui sépare les répétitions expliquées par des copies exactes de lignes entières de celles qui restent entre des enregistrements distincts (`identifier_uniqueness` dans le profil JSON) |
| unicité brute | raw uniqueness | Chaque valeur de l’identifiant est distincte sur tous les enregistrements de la source, copies de lignes comprises ; l’identifiant unique du scan |
| unique après dédoublonnage des lignes | unique after row deduplication | Chaque valeur de l’identifiant est distincte parmi les lignes distinctes : les seules répétitions viennent de copies exactes de lignes entières. Ce n’est pas un identifiant unique, qui est la lecture brute |
| unique parmi les ID présents | unique among present IDs | La lecture d’un identifiant auquel il manque une valeur dans certains enregistrements : une fois écartées les copies exactes de lignes, aucun ID ne se répète entre les lignes distinctes qui en ont un. Ce n’est jamais un identifiant unique, car les enregistrements sans ID demeurent |
| presque unique | near-unique | Une lecture indicative d’un identifiant dont les répétitions restantes entre lignes distinctes sont peu nombreuses (au plus la plus petite valeur entre 1 % de ces lignes, leur racine carrée et 1 000). Ce n’est jamais une garantie et cela ne fait jamais de la colonne un identifiant unique |
| répétition expliquée | explained repetition | Une répétition d’un ID dont une copie exacte en trop d’une ligne entière rend compte ; celles qui ne sont pas expliquées sont des répétitions résiduelles, entre des enregistrements distincts |
| échantillon de données | data sample | Les lignes de l’échantillon de lignes montrées dans le rapport : le début, des lignes tirées et la fin |
| valeurs brutes | raw values | Les valeurs de la source avant normalisation |
| valeur manquante | missing value | Une valeur vide ou un marqueur de valeur manquante configuré |
| anomalie de qualité | quality issue | Une observation qui est un problème confirmé ou une anomalie possible ; une remarque n’en est pas une |
| avec anomalies de qualité | with quality issues | Une colonne avec un problème confirmé ou une anomalie possible, comme un type déduit `mixed` ou des dates ambiguës |
| observation | observation | Ce qu’un scan constate dans les données, avec un statut : information, anomalie possible ou problème confirmé |
| limite | limit | Ce qu’un scan n’a pas pu établir, comme un décompte arrêté par une limite ; jamais un défaut des données |
| normalisation des valeurs | value normalization | Le nettoyage appliqué avant l’analyse, comme le retrait des espaces autour |
| déduction du type | type inference | Comment Tabalyst décide du type d’une colonne |
| type natif | native type | Comment la source stockait une valeur : `string`, `integer`, `number`, `boolean`, `null`, `object` ou `array` ; chaque cellule CSV est une `string` |
| type déduit | inferred type | La famille à laquelle appartiennent la plupart des valeurs présentes (`integer`, `number`, `date`, `boolean`, `text`), ou `mixed` ou `empty` ; le type technique du scan |
| type de longueur | length type | Le type Texte de la classification, d’après la longueur médiane : Texte très court, court, moyen, long ou très long |
| classe de longueur | length class | La classe de la section Analyse des textes du rapport, d’après la longueur maximale : `very_short` à `very_long` |
| texte long | long text | Une valeur de la source plus longue que `scan.limits.max_stored_value_length` (1 000 caractères) : comptée et mesurée, jamais conservée, gardée sous forme d’aperçu et d’empreinte |
| analyse des dates | date analysis | La section du rapport sur les colonnes de dates |
| analyse des nombres | numeric analysis | La section du rapport sur les colonnes numériques |
| analyse des textes | string analysis | La section du rapport sur les colonnes de texte |
| réglages de l’analyse | analysis settings | La configuration effective utilisée pour un rapport |
| fichier de configuration | configuration file | Le fichier JSON passé avec `--config` |
| séparateur | delimiter | Le caractère qui sépare les champs CSV |
| encodage | encoding | L’encodage des caractères du fichier source |
| historique des exécutions | execution history | Le fichier cumulatif `executions.json` |
| révision du format | format revision | Le nombre `format_revision` du format du profil |
| lot | batch | Plusieurs fichiers source traités par une commande |
| dossier de sortie | output directory | Le dossier donné avec `-d` / `--output-dir` |
| alpha | alpha | Première étape, où les interfaces et les formats peuvent changer |
| bêta | beta | Étape avant la version 1.0, où les interfaces et les formats peuvent encore changer |
| scan | scan | La description complète d’une source écrite par `tabalyst scan` |
| document de scan | scan document | Le `scan.json` du projet ou une exportation `.scan.json` autonome écrite par `tabalyst scan` |
| scan périmé | stale scan | Un document de scan dont la source, les réglages ou la découverte des formes ont changé depuis son écriture |
| strate, strates | stratum, strata | Un groupe de lignes qui partagent la valeur du champ de stratification, ou la combinaison des valeurs de plusieurs champs |
| conseils de stratification | stratification advice | Ce que `tabalyst scan --plan --stratify` ajoute à un plan : quelles colonnes font de bonnes strates et à quel point une combinaison de colonnes est risquée |
| échantillon intelligent | smart sample | Un échantillon qui cherche à couvrir la diversité et les cas rares d’un fichier ; ses proportions n’estiment pas la population |
| cible | target | Ce qu’un échantillon intelligent cherche à couvrir : une valeur, une forme, un extrême, une période, un problème trouvé par le scan. Elle a un poids et est obligatoire ou facultative |
| plan de l’échantillon intelligent | smart sample plan | Ce que `tabalyst scan --plan --smart` ajoute à un plan : les cibles, leurs poids, les tailles, la réserve et les lectures de la source |
| couverture | coverage (of a smart sample) | Ce qu’un échantillon intelligent contient des cibles de son plan, par famille et pondéré par leurs poids. C’est la couverture du catalogue de cibles, pas de tous les phénomènes des données |
| réserve | reserve | Les lignes ordinaires d’un échantillon intelligent, choisies par un hachage de leur position avec une graine, pour qu’il ne contienne pas que des cas rares. Elle cède la place aux cibles obligatoires |
| échantillon de valeurs distinctes | distinct sample | Les valeurs d’origine distinctes d’un champ gardées dans `values.samples`, toutes ou celles de plus petite priorité, chacune avec son nombre exact dans tout le champ. Ce n’est pas un classement |
| échantillon de lignes | row sample | Des lignes entières d’un jeu de données gardées dans `records.sample` (le début, la fin et un choix reproductible de l’intérieur), pour pouvoir relier deux champs sur les mêmes lignes. Ce n’est pas un échantillon uniforme du fichier |
| chiffre estimé | estimated figure | Un chiffre avec `accuracy: "estimated"`, comme l’estimation KMV d’un nombre de valeurs distinctes, avec son erreur attendue. Il n’est jamais cité comme un décompte |
| résultat limité | limited result | Une mesure arrêtée par une limite configurée, écrite avec sa `reason` et une `lower_bound` prouvée, jamais avec une estimation à la place de la valeur |
| identité par empreinte | fingerprint-based identity | `identity_accuracy: "fingerprint_based"` : deux textes longs sont la même entrée quand leurs empreintes de 128 bits sont égales, et non parce que les textes complets ont été comparés |
| plan des analyses | analysis plan | Ce que montre `tabalyst scan --plan` : les analyses qu’un scan pourrait recevoir, leur coût et la décision prise pour chacune |
| plan forcé | forced plan | Un plan qui prend toutes les analyses applicables dans le budget de mémoire strict, quelles que soient les limites d’un choix automatique (`tabalyst scan --plan --deep`) |
| confirmation | confirmation | La question que pose une exécution coûteuse avant de commencer ; un plan dit si elle serait posée, et pourquoi |
| seconde lecture | second pass | La lecture d’une source après son scan, pour ajouter des analyses comme les histogrammes, les formes comptées sur toutes les valeurs et les dates par période (`tabalyst scan --deep`, et d’elle-même dans `tabalyst report`) ; son résultat est le document de la seconde lecture |
| forme validée | validated pattern | Une forme déduite dont la seconde lecture a compté les occurrences sur toutes les valeurs du fichier, et non sur un seul échantillon des valeurs distinctes |
| format | format | La forme exacte d’une valeur, un symbole par caractère (`AA-9999`) |
| forme | pattern | Les valeurs d’une même structure et d’un même ensemble de longueurs, avec leurs constantes (`'AK-'9999`) ; une forme découverte n’a jamais d’intervalle |
| forme découverte | discovered pattern | Une forme que le scan a trouvée dans les valeurs de texte échantillonnées, sans aucune règle donnée ; ce n’est pas un détecteur de forme personnalisée |
| famille | family | Les formes d’une même structure qui ne diffèrent que par leurs longueurs ou leurs constantes ; montrée comme la liste de ses formes avec leurs nombres |
| carte des caractères | character map | Les caractères les plus fréquents d’un champ, leurs écritures et leurs catégories Unicode, la casse des extrémités des valeurs et les émojis ; comptés sur les échantillons du scan, et sur toutes les valeurs par la seconde lecture |
| facette | facet | Une dimension selon laquelle une famille se précise : composition, longueurs, ou contenu d’un élément (début, fin, entier) |
| nœud | node | Une forme plus une contrainte sur une facette, avec ses nombres en valeurs distinctes et en occurrences |
| mode de la seconde lecture | `deep.mode` | Le réglage qui dit à `tabalyst report` s’il doit planifier de lui-même une seconde lecture (`auto`), jamais (`off`) ou toujours, comme `--deep` (`force`) |
| document de la seconde lecture | second pass document | Le `deep.json` ou `<stem>.deep.json` écrit par `tabalyst scan --deep`, à côté du scan, qu’il ne change jamais |
| paire de colonnes | pair of columns | Deux colonnes numériques d’un jeu de données analysées ensemble. Le planificateur note les paires sur l’échantillon de lignes, liste les meilleures, et la seconde lecture calcule leur corrélation sur toutes les lignes |
| lignes communes | common rows | Les lignes où les deux colonnes d’une paire ont un nombre ; les moyennes et le coefficient d’une paire portent sur ces lignes seulement (`pairwise_complete`) |
| coefficient non défini | undefined coefficient | Une corrélation qui ne peut pas être calculée, parce qu’il y a trop peu de lignes communes ou qu’une colonne ne varie pas ; le résultat dit pourquoi et n’écrit jamais `0` |
| catégorie | category | Une colonne de quelques valeurs répétées, comme une région, dont la valeur est la ligne d’un tableau ; ses fréquences exactes viennent du scan |
| rapport de corrélation | correlation ratio | La part de la variance d’un nombre qu’expliquent les catégories d’une autre colonne, de 0 à 1 (`eta_squared`). La seconde lecture la donne aussi corrigée du nombre de catégories (`epsilon_squared`), et le planificateur note une paire par sa racine carrée |
| asymétrie | skewness | Dit si la longue queue d’une colonne numérique est à droite (positive) ou à gauche (négative) ; le troisième moment standardisé. La seconde lecture la donne avec l’excès d’aplatissement, qui augmente avec le poids des queues |
| valeur extrême de Tukey | outlier of Tukey | Un nombre au-delà d’une borne à 1,5 (modérée) ou 3 (lointaine) écarts interquartiles sous le premier quartile ou au-dessus du troisième ; c’est une anomalie possible à regarder, pas une erreur |
| caractéristique | feature | Ce qu’un tableau lit d’une colonne pour former ses classes : la `pattern` qui lit la valeur, sa `length`, son `prefix` ou sa `value` (une autre catégorie) |
| tableau croisé | table of a category against a feature | Le nombre exact de lignes de chaque catégorie dans chaque classe d’une caractéristique d’une autre colonne, calculé par la seconde lecture sur toutes les lignes (`category_crosstab`) |
| classe | class | Une colonne d’un tableau : une forme, une longueur ou un préfixe ; la dernière est toujours `other`, ce que les autres ne prennent pas |
| pureté | purity | La part des lignes classées d’une catégorie qui sont dans sa classe dominante ; la pureté d’un tableau est celle de toutes ses catégories ensemble, et elle diffère selon qu’on va de la catégorie à la classe ou l’inverse |
| exception | exception | Une ligne hors de la classe dominante de sa catégorie, comptée exactement et montrée avec ses premières lignes |
| corrélation de rang | rank correlation | Le coefficient de Spearman d’une paire : le coefficient de Pearson des rangs, qui voit une relation toujours croissante même si elle n’est pas une droite. La seconde lecture l’estime d’après une grille d’intervalles et donne des bornes certaines |
| règle fournie | provided rule | Une règle que vous avez écrite pour un tableau, comme « la région est prend le forfait de base », vérifiée telle quelle avec ses contre-exemples ; elle n’est jamais proposée d’elle-même |
| règle candidate | candidate rule | Une relation apprise des données, comme « la région QC suit la forme XX9999 », que personne n’a validée ; ce n’est pas une règle des données |
| V de Cramér | Cramér’s V | La force de l’association de deux colonnes dans un tableau, de 0 à 1, calculée d’après les nombres ; la forme corrigée n’augmente pas avec le nombre de classes et c’est elle que Tabalyst utilise pour classer. Il n’est pas défini, et ne vaut jamais 0, quand une seule catégorie ou classe a des lignes |
| nombre exact de valeurs distinctes | exact distinct count | Le nombre de valeurs d’origine différentes d’un champ, compté exactement par la seconde lecture quand le scan ne faisait que l’estimer ; `redundant` compte les occurrences après la première de chaque valeur |
| carte d’analyse | insight card | Ce qu’affiche un rapport pour une analyse de la seconde lecture et une colonne : chiffres, distributions et tableaux, chacun avec son étiquette de précision (`exact`, `estimated`, `sample`, `at least`). Elle est tirée du document quand la page est construite, jamais conservée |
| tranche | slice | Un dixième des enregistrements d’un jeu de données, dans l’ordre du fichier, avec le même nombre d’enregistrements (à un près) : l’unité par laquelle la seconde lecture suit une colonne le long du fichier |
| dérive le long du fichier | drift along the file | Un changement des valeurs manquantes ou des valeurs d’une colonne d’une tranche du fichier à la suivante, compté exactement ; il montre que la colonne a été remplie ou exportée autrement, pas pourquoi |
| ensemble de clés | set of keys | Les clés d’un objet d’un fichier JSON ; les objets avec les mêmes clés forment un seul ensemble, compté exactement par la seconde lecture |
| empreinte | fingerprint | Un condensé de 128 bits qui distingue deux valeurs longues ; deux valeurs ne sont prises pour une seule que si leurs condensés sont identiques, ce qui a environ une chance sur 2^128 de se produire |
| masque | mask | Une valeur dont chaque lettre est montrée comme `a` ou `A` et chaque chiffre comme `9` ; la forme d’une valeur sensible que le document peut contenir |
| seuil | floor (forms) | Le nombre de valeurs (`deep.sensitive.min_count`) sous lequel un masque ou une classe est additionné avec d’autres, pour ne donner aucun chiffre sur si peu de valeurs |
| manquantes ensemble | missing together | Des colonnes auxquelles il manque une valeur dans les mêmes enregistrements, comptées exactement par la seconde lecture ; les paires sont classées par la part des enregistrements où les deux manquent parmi ceux où l’une ou l’autre manque |
| combinaison de valeurs manquantes | combination of missing values | L’ensemble exact des colonnes sans valeur dans un enregistrement ; chaque enregistrement est dans une seule combinaison, et la seconde lecture compte exactement les enregistrements de chacune (`missing_patterns`) |
| page de graphiques | chart page | Une page que `tabalyst report --details` écrit à côté du rapport, comme `charts-missing.html`, avec des graphiques interactifs de la seconde lecture et les tableaux des mêmes chiffres ; elle charge Apache ECharts depuis un CDN, le rapport non |
| histogramme | histogram | Le nombre de valeurs d’un champ numérique par entier ou par intervalle, exact, avec une médiane et des quantiles exacts ou estimés |
| déjà satisfaite | already satisfied | Une analyse dont le scan contient déjà la réponse, donc que le plan ne sélectionne pas |
| enregistrement en double | duplicate record | Un enregistrement égal à un enregistrement précédent de son jeu de données |
| identité de ligne | row identity | Dans Dedup, la liste des cellules décodées d’un enregistrement CSV, comparée sans aucune normalisation : la casse, les espaces et les zéros au début comptent |
| ligne distincte | distinct row | Une identité de ligne ; Dedup la compte une fois, et l’écrit une fois dans `unique.csv` |
| groupe de doublons | duplicate group | Toutes les occurrences d’une ligne présente au moins deux fois ; `records.duplicate_groups` compte les groupes |
| ligne répétée | repeated row | La ligne d’un groupe de doublons, écrite une fois dans `duplicates.csv` |
| copie en trop | extra copy | Une occurrence après la première de sa ligne, comptée par `records.extra_copies` ; une ligne présente trois fois en a deux |
| première occurrence | first occurrence | Le premier enregistrement d’une ligne dans l’ordre de la source ; celui que garde Dedup |
| ligne unique | singleton | Une ligne présente exactement une fois |
| fréquence maximale | maximum frequency | `records.max_occurrences`, le plus grand nombre d’occurrences d’une ligne ; à partir de trois, Dedup écrit `duplicates_all.csv` |
| occurrences des groupes | group occurrences | Toutes les occurrences des lignes des groupes de doublons, premières comprises ; les lignes de `duplicates_all.csv` |
| sortie gérée | managed output | Un fichier qui porte un nom de sortie de Dedup et dont un compte rendu prouve que Dedup l’a publié |
| sortie étrangère | foreign output | Un fichier qui porte un nom de sortie de Dedup sans qu’aucun compte rendu ne prouve que Dedup l’a publié ; Dedup ne le remplace qu’avec `--force` |
| compte rendu de reprise | recovery report | Le compte rendu au statut `in_progress` que Dedup écrit avant de changer les fichiers d’un résultat précédent |
| niveau de vérification | verification level | `metadata` (taille et date de modification) ou `digest` (SHA-256) : jusqu’où Dedup a vérifié qu’une source sautée n’a pas changé |
| mode de stockage | storage mode | `memory` ou `disk` : où Dedup a gardé les lignes déjà vues |
| passage sur disque | spill | Le passage automatique de Dedup de la mémoire au disque quand le budget de mémoire est atteint |
| enregistrement | record | Une ligne CSV, un élément d’une collection JSON, une ligne objet d’un fichier JSONL ou une ligne de données d’un tableau Excel |
| collection | collection | Un tableau JSON dont les éléments sont analysés comme des enregistrements ; un fichier JSONL est une seule collection, `$[]` |
| champ | field | Une colonne CSV ou un chemin dans des enregistrements JSON, comme `orders[].amount` |
| détecteur | detector | Une règle qui reconnaît une sorte de valeur, comme les adresses de courriel ou les dates |
| interprétation de détecteur | detector interpretation | Une forme connue qu’un détecteur a reconnue dans assez de valeurs d’un champ (`email`, `currency`...) ; `primary` quand un seul détecteur est retenu. Autrefois appelée type sémantique |
| détecteur de forme personnalisée | custom pattern detector | Un détecteur `pattern:<id>` qui compare les valeurs entières à une expression régulière réglée dans `scan.patterns` |
| valeur sensible | sensitive value | Une valeur qui identifie une personne, comme une adresse de courriel ; montrée par défaut, peut être masquée |
| masque | mask | Une valeur dont les lettres sont remplacées par `A` ou `a` et les chiffres par `9` |
| enveloppe de mesure | measure envelope | Le `status` qui entoure une mesure et dit si elle est complète ou limitée |
| diagnostic | diagnostic | Un événement technique d’un scan, comme un enregistrement exclu ou une limite atteinte |
| couche de configuration | configuration layer | Un niveau de réglages : les valeurs par défaut, chaque fichier de configuration, puis les options |
| JSONL | JSONL | Un fichier avec un objet JSON par ligne, terminé par `.jsonl` ou `.ndjson` |
| classeur | workbook | Un fichier Excel, `.xlsx` ou `.xlsm`, avec une ou plusieurs feuilles |
| feuille | sheet | Un onglet d’un classeur ; un tableau candidat à elle seule, sauf si elle contient des tableaux nommés |
| tableau nommé | named table | Un tableau Excel (objet de liste) défini dans une feuille, avec son propre en-tête et sa plage |
| ligne d’en-tête | header row | La ligne d’une feuille dont les cellules nomment les colonnes, détectée ou réglée par `excel.header_row` |
| inspection, Tabalyst Inspect | inspect, Tabalyst Inspect | L’étape qui lit une source JSON, JSONL ou Excel, trouve sa collection ou son tableau et écrit le fichier Inspect ; la commande est `tabalyst inspect` |
| fichier Inspect | Inspect file | Le fichier `<source>-inspect.json` à côté d’une source, avec la détection et le `config` que vous pouvez modifier |
| détection | detection | La section d’un fichier Inspect qui décrit ce qu’Inspect a trouvé |
| collection candidate | candidate collection | Un tableau JSON, ou pour un classeur une feuille ou un tableau nommé, qu’Inspect pourrait analyser comme le jeu de données d’une source |
| candidat éligible | eligible candidate | Une collection candidate qui a au moins un élément, tous étant des objets |
| sélection | selection | La collection que propose Inspect, ou aucune |
| sélection ambiguë, sélection non résolue | ambiguous selection, unresolved selection | Plusieurs collections sont aussi plausibles, ou aucune n’est utilisable, donc rien n’est sélectionné et `tabalyst scan` et `tabalyst report` s’arrêtent |
| aplatissement | flatten | Lire des objets imbriqués comme des champs nommés par leur chemin, comme `address.city` |
| valeur complexe | complex value | Un objet ou un tableau gardé entier au lieu d’être développé en champs |
| politique d’erreurs | error policy | `strict` ou `tolerant` : si un enregistrement mal formé arrête le scan ou est exclu |
| profil à scénarios | scenario profile | Un profil d’anomalies de l’assurance dont les opérations déclarent `scenario_id` : chaque défaut appartient à un cas de test nommé, avec un nombre exact, et l’exécution écrit sa vérité de référence |
| vérité de référence | ground truth | Les fichiers qu’un profil à scénarios écrit à côté du CSV altéré (`truth.csv`, `rules.json`, `metrics.json`, `manifest.json`) : ce qui a été injecté, ce qui diffère du fichier propre et quelles lignes enfreignent une règle |
| niveau de rareté | rarity level | La tranche où tombe le nombre de cas d’un scénario : `single`, `extremely_rare`, `very_rare`, `rare`, `uncommon` ou `frequent` |
| cas atypique valide | valid atypical case | Une valeur valide mais inhabituelle, comme un contrat qui se termine le jour où il commence : un scénario de la catégorie `valid_atypical` l’écrit et la vérité dit que ce n’est pas un défaut |
| valeur canonique | canonical value | Ce que veut dire une cellule propre, écrit d’une seule façon (une date en ISO 8601, un montant en décimal simple), gardé dans la vérité quand un défaut réécrit la cellule |
| scan partiel | partial scan | Un scan au statut `partial`, qui a exclu des enregistrements avec la politique `tolerant` |
| jeu de données relationnel | relational dataset | Un jeu de données à plusieurs tables avec des cardinalités de clés étrangères explicites (`clients.csv`, `contrats.csv`, `reclamations.csv`, `paiements.csv`), généré à partir d’un modèle de population en mémoire |
| mécanisme d’absence | missing mechanism | La classification de Rubin des processus de données manquantes (`mcar`, `mar`, `mnar`), suivie dans les métriques et la vérité de référence |
| dérive temporelle | temporal drift | Une évolution chronologique contrôlée des schémas, des systèmes (`source_system`) ou des seuils réglementaires sur des fenêtres de temps |
| fraude synthétique | synthetic fraud | Des motifs cibles pour l’apprentissage automatique supervisé, générés indépendamment des défauts techniques de qualité, avec un déséquilibre de classes réaliste et des distributions qui se chevauchent |
| fuite de données | data leakage | Une fuite d’information entre les contrats d’un client, entre des horizons temporels ou par des raccourcis artificiels, évaluée sur des partitions de test mises à part |
| partition | split, partition | Une répartition sans fuite entre entraînement, validation et test (`splits.csv`), qui groupe les clients ou impose des horizons chronologiques |
| variable latente | latent variable | Des notes et des probabilités de référence du générateur (`latent.csv`), strictement isolées hors des tables de variables pour éviter une prédiction triviale |
