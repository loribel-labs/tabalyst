---
title: "Scanner des fichiers CSV et JSON"
description: "Décrivez chaque champ d’un fichier CSV, JSON, JSONL ou Excel dans un document de scan JSON complet avec tabalyst scan, en une seule lecture en flux."
---

Utilisez `tabalyst scan` pour décrire un fichier CSV, JSON, JSONL ou Excel dans un document
JSON : chaque champ, sa présence, ses valeurs, ses statistiques, ses formats et les sens
détectés, comme des adresses courriel, des dates ou des montants.

```console
tabalyst scan customers.csv
```

Sans `-o` ni `-d`, quel que soit le format, la commande conserve un `scan.json` réutilisable
dans le dossier de stockage local de Tabalyst, sous `workspaces/local/scans/`, dans un dossier
propre au chemin de la source. Elle ne construit pas de base DuckDB. Définissez `TABALYST_HOME`
pour choisir la racine du stockage. Le fichier source n’est jamais modifié. **Tabalyst Scan**
lit tout le fichier en une seule lecture en flux, donc la mémoire dépend des limites
configurées, pas du nombre d’enregistrements. La structure du résultat est décrite dans la
[référence du format du scan](format.md).

## La page web d’un scan

`tabalyst scan` écrit aussi la page web du scan, pour que vous puissiez lire ce qu’il a trouvé
sans créer de rapport :

```console
tabalyst scan customers.csv
```

Cette commande écrit `customers.scan.html` à côté de la source. Avec `-o`, la page est à côté du
document de scan, sous le même nom (`scans/customers.scan.json` donne
`scans/customers.scan.html`), et avec `-d` dans ce dossier. C’est la page que donne
[`tabalyst report --scan`](#créer-un-rapport-à-partir-dun-scan), construite à partir du scan seul et sans lire
la source : les analyses d’une [seconde lecture](../scan/deep.md) s’affichent quand vous scannez
avec `--deep`, et sont sinon marquées comme non lancées. Passez `--no-html` pour ne pas
l’écrire. La page d’un scan du stockage local est remplacée à chaque scan ; celle d’un scan
autonome (`-o` ou `-d`) demande `--force`, comme son document. Cette page n’existe qu’en
anglais.

Seul un `tabalyst scan` explicite écrit une page. Un scan qu’une autre commande fait
d’elle-même, comme un rapport, un échantillon ou un plan, n’en écrit pas.

L’écriture de la page ajoute une ou deux secondes après le scan (1,9 s pour un million de lignes
et 34 colonnes, 1,3 s pour 90 000 lignes) ; le scan lui-même n’est pas plus lent. Une page qui
ne peut pas être écrite donne un avertissement : le document de scan est déjà écrit.

## Scanner des fichiers JSON

Les fichiers en `.json` sont lus comme du JSON, les fichiers en `.jsonl` ou `.ndjson` (en
majuscules ou en minuscules) comme du JSONL, les fichiers en `.xlsx` ou `.xlsm` comme des
classeurs Excel, et tous les autres comme du CSV.

```console
tabalyst scan orders.json
```

Un scan analyse une seule **collection** d’enregistrements : un tableau à la racine, ou un
tableau dans un objet à la racine, comme `customers` dans `{"customers": [...]}`. Les tableaux à
l’intérieur des enregistrements, comme les `orders` de chaque client, restent des champs de
leurs enregistrements. Tabalyst trouve la collection avec [Inspect](../inspect/json.md), qui se
lance de lui-même quand la source n’a pas de fichier Inspect, et garde le choix dans le fichier
Inspect à côté de la source quand vous avez lancé `tabalyst inspect`. Quand plusieurs tableaux
sont également plausibles, le scan s’arrête avec le code de sortie `2` et les liste ;
choisissez-en un dans le fichier Inspect, ou passez `--collection` :

```console
tabalyst scan orders.json --collection "$.customers[]"
```

Répétez `--collection` pour analyser plusieurs collections en un seul scan, avec un jeu de
données chacune :

```console
tabalyst scan orders.json --collection customers --collection products
```

Un chemin de collection commence par `$`, la racine du document, et se termine par `[]`, les
éléments d’un tableau. La forme courte liste les clés qui mènent au tableau : `customers` est
`$.customers[]` et `data.items` est `$.data.items[]` ; `.` est le tableau à la racine, `$[]`, et
une clé faite de chiffres, comme `groups.121`, est acceptée telle quelle. Les champs imbriqués
s’écrivent avec des points, comme `orders[].amount`. `--collection` l’emporte sur le fichier
Inspect. Une collection réglée dans un fichier Inspect et qui n’existe plus dans la source
arrête le scan avec le code de sortie `2` ; une collection de `--collection` ou de `--config`
introuvable donne un avertissement, avec un jeu de données vide.

Une source JSONL a un seul jeu de données, `$[]` : ses enregistrements sont les lignes. Une
ligne invalide, ou qui n’est pas un objet, est exclue et comptée selon la politique `tolerant`
par défaut, et le scan est `partial`.

## Scanner des classeurs Excel

```console
tabalyst scan sales.xlsx
tabalyst scan shop.xlsx --collection Costs
```

Un scan analyse **un seul tableau** d’un classeur : une feuille, ou un tableau Excel nommé. Le
tableau est choisi comme pour les collections JSON, avec [Inspect](../inspect/excel.md), qui se
lance de lui-même quand la source n’a pas de fichier Inspect, ou avec `--collection`, une fois
(`Costs`, `'$.Costs'` ou `'$.Sales.Orders'`). Quand plusieurs tableaux sont également
plausibles, le scan s’arrête avec le code de sortie `2` et les liste. La ligne d’en-tête est
détectée, et `excel.header_row` de la
[configuration](../reference/configuration.md#réglages-du-scan) ou du fichier Inspect la fixe. Le
scan a un seul jeu de données, `rows`, de sorte `table`, dont les champs sont les colonnes de
l’en-tête. Les cellules gardent leur type Excel, et les dates sont lues comme du texte ISO que
le détecteur de dates reconnaît. Le [format du scan](format.md#sources-excel) consigne le
tableau lu.

## Choisir l’emplacement des sorties

Utilisez `-o` pour exporter un document de scan autonome, avec le nom complet du fichier de
sortie, quand vous scannez une seule source. Le nom doit se terminer par `.json` :

```console
tabalyst scan customers.csv -o scans/customers.json
```

Tabalyst développe les caractères génériques, même dans les interpréteurs de commandes qui ne le
font pas. Utilisez `-d` pour exporter dans un dossier les scans d’une ou de plusieurs sources :

```console
tabalyst scan data/*.csv data/*.json -d scans/
```

Les sorties se nomment `customers.scan.json`, `orders.scan.json`, et ainsi de suite. `-o`
n’accepte qu’une seule entrée une fois les motifs développés ; `-o` et `-d` ne se combinent pas.
Les motifs récursifs `**` ne sont pas pris en charge.

## Les protections des lots

Avant d’écrire des scans autonomes, Tabalyst détermine toutes les entrées et toutes les sorties
et refuse tout le lot quand :

- deux sources mènent à la même sortie, comme `data.csv` et `data.json` ;
- une sortie remplacerait une entrée ou un fichier de configuration ;
- une sortie existe déjà et `--force` n’est pas donné.

Chaque résultat est écrit dans un fichier temporaire du dossier de destination, puis mis en
place : un scan interrompu ne laisse jamais de résultat partiel. Quand une source échoue, par
exemple à cause d’un JSON invalide, Tabalyst signale l’erreur, continue avec les autres sources
et renvoie à la fin un code de sortie différent de zéro.

Un motif comme `data/*.json` trouve aussi des résultats autonomes précédents comme
`data/orders.scan.json`. Écrivez les scans dans un autre dossier avec `-d` pour les séparer des
sources. Les motifs sautent les fichiers Inspect, nommés `*-inspect.json`, et un fichier Inspect
donné en entrée est refusé. Tabalyst développe lui-même les caractères génériques, y compris
sous Windows, donc le même motif les y saute aussi.

## Configurer le scan

Les réglages du scan sont dans la section `scan` d’un
[fichier de configuration](../reference/configuration.md#réglages-du-scan) JSON :

```json
{
  "scan": {
    "values": {"null_markers": ["N/A", "NULL"]},
    "errors": {"policy": "tolerant"},
    "exposure": {"sensitive_values": "hide"}
  }
}
```

```console
tabalyst scan customers.csv --config tabalyst.json
```

Répétez `--config` pour combiner plusieurs fichiers : les derniers l’emportent sur les premiers.
`--delimiter`, `--encoding` et `--collection` l’emportent sur tous les fichiers. Un réglage
inconnu est une erreur, donc un nom mal orthographié ne passe jamais en silence.

Le séparateur CSV est la virgule par défaut. L’encodage est détecté d’après les 4 premiers Mio
du fichier : UTF-8, avec ou sans indicateur d’ordre des octets, UTF-16 après son indicateur
d’ordre des octets, ou sinon Windows-1252 (`cp1252`), sauf si le fichier mélange de l’UTF-8 et
d’autres octets. `source.encoding` nomme celui qui est utilisé. Imposez l’un ou l’autre au
besoin :

```console
tabalyst scan data.csv --delimiter ";" --encoding cp1252
```

## Ajouter des histogrammes avec une seconde lecture

```console
tabalyst scan customers.csv --deep
```

`--deep` lit le fichier une deuxième fois et écrit `deep.json` à côté du scan, avec
l’histogramme, la médiane exacte ou estimée et les quantiles des champs numériques, le nombre
exact de valeurs distinctes des champs qui ressemblent à des identifiants et le nombre exact de
chaque valeur de certains petits champs. Le scan n’est pas modifié. La commande demande d’abord
confirmation quand l’exécution est coûteuse. Voir
[Ajouter des histogrammes et des médianes exactes](deep.md).

## Erreurs et scans partiels

Par défaut, un enregistrement CSV avec un mauvais nombre de champs, ou un objet JSON avec une
clé en double, arrête le scan de ce fichier avec une erreur. Un fichier JSONL est tolérant par
défaut : une ligne qui n’est pas du JSON valide ou pas un objet est exclue. Avec
`"errors": {"policy": "tolerant"}`, ces enregistrements sont exclus et comptés, et le scan se
termine avec le statut `partial` ; `"strict"` s’arrête au premier. La commande réussit alors et
affiche un avertissement :

```text
Warning [data.csv]: partial scan, 2 records excluded (width_mismatch: 2).
```

Codes de sortie : `0` pour une réussite, scans partiels compris ; `2` pour une erreur de
configuration ; `4` pour une entrée illisible ou invalide ; `1` pour les autres échecs, comme
une sortie existante sans `--force`.

## Valeurs sensibles

Les champs qui contiennent des adresses courriel, des numéros de téléphone ou des adresses IP
sont sensibles. Par défaut (`show`), leurs valeurs sont affichées comme celles des autres
champs. Réglez `exposure.sensitive_values` à `mask` pour les masquer dans le résultat : les
lettres deviennent `A` ou `a` et les chiffres `9`, donc `jane@example.com` est listé comme
`aaaa@aaaaaaa.aaa`. Les nombres et les formats restent exacts. Réglez-le à `hide` pour retirer
ces valeurs. Les valeurs des autres champs sont toujours affichées : partagez un scan comme vous
partageriez les données.

## Grands fichiers

Les fichiers de 16 Mio ou plus sont analysés par plusieurs processus : Tabalyst lit le fichier
une fois et confie les valeurs de chaque champ à un processus de travail, un par processeur
libre, 6 au plus. Le document de scan est le même quel que soit le nombre de processus.
Choisissez ce nombre avec `--workers`, ou gardez le scan dans un seul processus avec
`--workers 1`, par exemple sur une machine partagée :

```console
tabalyst scan big.csv --workers 4
```

La mémoire reste bornée par les limites du scan dans chaque processus. `tabalyst report` accepte
aussi `--workers`, sauf avec `--scan`, qui ne lit pas la source.

## Progression et messages

Un terminal interactif montre le fichier et la part déjà lue :

```text
[2/8] orders.json - Reading 42%
```

La progression et les messages utilisent la sortie d’erreur. La progression est désactivée hors
d’un terminal et avec `--no-progress` ou `--quiet`. `--verbose` ajoute le format détecté,
l’encodage, le séparateur, le statut et le nombre de diagnostics.

## Créer un rapport à partir d’un scan

`tabalyst report customers.csv` utilise le scan conservé, tout comme un rapport sur un fichier
JSON ou JSONL. S’il n’en existe pas, il en crée un. Un scan est réutilisé quand le contenu de la
source n’a pas changé, que ses réglages effectifs correspondent et que la même version de
Tabalyst l’a écrit. Pour un fichier JSON, les réglages comprennent la collection, donc modifier
`config.structure.dataset_path` dans le [fichier Inspect](../inspect/json.md) relance un scan.
Une source modifiée entraîne le remplacement atomique de `scan.json`. Les projets DuckDB de
0.4.3 ne sont pas touchés. Avant de réutiliser un scan, Report vérifie le SHA-256 de la source,
quelles que soient sa taille et sa date de modification. Quand aucun réglage de scan n’est
demandé, Report garde les réglages inscrits dans le scan existant.

Construisez le rapport HTML à partir d’un document de scan autonome au lieu de relire la source :

```console
tabalyst report --scan customers.scan.json
```

Cette commande écrit `customers.html` et `customers.json` à côté du document de scan, nommés
d’après la source qu’il consigne ; une source JSON `orders.json` donne `orders.report.html`. Le
rapport est celui que `tabalyst report customers.csv` écrit avec les mêmes réglages de scan,
puisque le document de scan contient tout ce qu’il lui faut, y compris les lignes en double et
l’échantillon de lignes. `-o`, `-d`, `--force` et les caractères génériques fonctionnent comme
pour les sources :

```console
tabalyst report --scan scans/*.scan.json -d reports/
```

Tabalyst refuse un scan qui ne décrit plus sa source. Il cherche la source à côté du document de
scan, sous le nom consigné par le scan :

- une source d’une autre taille, ou dont le contenu a changé (comparé par SHA-256, quelle que
  soit sa date de modification), est une erreur : scannez-la de nouveau ;
- une source absente à côté du document de scan est acceptée, puisque le scan se suffit à
  lui-même, avec un avertissement disant qu’elle n’a pas été vérifiée. C’est le cas des scans
  écrits avec `-d` dans un autre dossier ;
- un scan écrit par une autre version de Tabalyst est accepté, avec un avertissement ;
- pour une source JSON ou JSONL, un fichier Inspect à côté de la source qui demande d’autres
  réglages que ceux du scan, ou qui est illisible, est signalé par un avertissement. Le rapport
  suit quand même le document de scan.

Le rapport utilise les réglages de scan inscrits dans le document. Les fichiers de configuration
passés avec `--config` donnent les réglages de présentation ; les réglages de leur objet `scan`
doivent avoir les valeurs inscrites dans le document, sinon le rapport s’arrête avec le code de
sortie `2`. Les réglages qu’ils ne donnent pas, comme un `--delimiter` passé à `tabalyst scan`,
sont pris dans le document. `--delimiter` et `--encoding` ne s’utilisent pas avec `--scan`. Un
document illisible, ou écrit dans une autre révision du format, échoue sans arrêter les autres
rapports du lot ; scannez de nouveau sa source.

## API Python

```python
import tabalyst

result = tabalyst.scan("orders.json")
print(result.scope.records_analyzed)

batch = tabalyst.generate_scans(["data/*.csv"], output_dir="scans")
reports = tabalyst.generate_reports(["scans/*.scan.json"], from_scan=True)
```

`tabalyst.scan()` lit une source et renvoie le résultat sans rien écrire ;
`result.model_dump(mode="json")` donne le document. La fonction travaille au niveau du moteur :
elle ne lit pas de fichier Inspect et, pour un fichier JSON sans réglage `json.collections`,
elle découvre comme collection chaque tableau accessible à travers des objets, plus le document
lui-même comme jeu de données `$`. Utilisez `tabalyst.generate_scans()` ou
`tabalyst.generate_reports()` pour appliquer Inspect. Passez `config=tabalyst.ScanConfig(...)`
pour changer les réglages, et `workers=` pour choisir le nombre de processus, comme `--workers`.
`tabalyst.generate_scans()` écrit par défaut des documents de scan autonomes et renvoie le plan,
les réussites et les échecs. Passez `project_storage=True` pour utiliser le stockage par défaut
de la commande pour les fichiers CSV. `tabalyst.generate_reports(..., from_scan=True)` construit
des rapports à partir de documents de scan, comme `tabalyst report --scan`.

## Caches de requêtes

`tabalyst cache` examine et nettoie les caches de requêtes jetables des projets DuckDB
existants. Voir [Gérer les caches de requêtes](cache.md).
