---
title: "Créer votre premier rapport"
description: "Tutoriel qui profile un fichier CSV de cinq lignes avec tabalyst report, ouvre le rapport HTML et lit les problèmes trouvés par Tabalyst."
---

Dans ce tutoriel, vous créez un petit fichier CSV, vous lancez `tabalyst report` dessus, vous
ouvrez le rapport HTML et vous lisez les problèmes que Tabalyst détecte. Comptez environ cinq
minutes. Tabalyst doit être installé et à jour : voir [Installer Tabalyst](install.md). S’il est
déjà installé, mettez-le d’abord à jour, car la sortie montrée ici vient de la dernière
version :

```console
pip install --upgrade tabalyst
```

## 1. Créer un fichier CSV

Dans votre dossier de travail, créez un fichier nommé `orders.csv` avec ce contenu :

```text
id,name,amount,joined,active,notes
001,Alice,12.50,2026-01-01,true,First order
002,Bob,,2026-02-01,false,
003,Charlie,25.00,2026-03-01,true,"Two items, one order"
003,Charlie,25.00,2026-03-01,true,"Two items, one order"
004,Dana,not available,2026-04-01,true,Pending review
```

Ce fichier contient des problèmes volontaires : une ligne répétée, des cellules vides et un
texte dans une colonne de nombres.

## 2. Lancer le rapport

```console
tabalyst report orders.csv --language fr
```

L’option `--language fr` écrit le rapport en français ; sans elle, il est en anglais. Les
messages du terminal restent en anglais. Tabalyst affiche un résumé et l’emplacement du
rapport :

```text
Analyzed 5 rows and 6 columns.
Report: C:\work\orders.html
Second pass (automatic): 7 analyses, 7 computed, 0 reused.
```

La seconde lecture (« Second pass ») est une étape supplémentaire que Tabalyst lance de lui-même
quand il juge une analyse utile et peu coûteuse. La ligne dit ce qu’elle a fait.

Trois fichiers se trouvent maintenant à côté de `orders.csv` :

```text
orders.csv
orders.html        le rapport interactif
orders.json        le profil JSON, pour les scripts et les autres outils
executions.json    l'historique des exécutions dans ce dossier
```

## 3. Ouvrir le rapport

Ouvrez `orders.html` dans votre navigateur web, par un double-clic ou depuis le terminal :

```console
start orders.html      # Windows
open orders.html       # macOS
xdg-open orders.html   # Linux
```

Le rapport fonctionne hors ligne. Ajoutez `--details` à la commande pour créer une page HTML
indépendante par colonne sous `orders/`. Le tableau **Colonnes** mène alors à ces pages. Dans
chaque page de colonne, **Aperçu** montre directement les valeurs conservées avec leurs nombres
et tous les formats détectés. Les fichiers contiennent des valeurs de vos données : partagez-les
en conséquence.

## 4. Lire ce que Tabalyst a trouvé

Le rapport se lit en quatre groupes, listés dans la navigation, que vous pouvez replier :
**Comprendre les données** (Vue d’ensemble, Composition du jeu de données, Aperçu des colonnes,
Aperçu des données), **Qualité des données** (Bilan de qualité, Qualité par colonne,
Observations), **Analyse détaillée** (Colonnes, Transformations, Dates, Textes, Détecteurs,
Formes, Analyses...) et **Référence technique** (Seconde lecture, Limites, Réglages de
l’analyse). Une section n’apparaît que si les données ont quelque chose à montrer : un fichier
avec une colonne de nombres reçoit aussi **Nombres**, et une section **Limites** apparaît quand
le scan a arrêté une mesure à une limite.

### Comprendre les données

La **Vue d’ensemble** résume le fichier : 5 lignes, 6 colonnes, 2 cellules manquantes (6,67 %)
et 1 ligne en double. La **Composition du jeu de données** compte les colonnes par famille et
par type, et l’**Aperçu des données** montre les premières lignes.

### Qualité des données

Le **Bilan de qualité** dit ce qui demande votre attention :

- **Types de constats** donne deux chiffres : aucun type d’erreur et **1 type de point à
  vérifier** dans 1 colonne, avec dessous la colonne la plus touchée (`amount`, un constat).
- **Erreurs et points à vérifier** liste les sortes de constats. Il y a ici un point à
  vérifier : **Types mélangés** (1 valeur hors du type le plus proche, dans `amount`). Le
  [catalogue des sortes de
  constats](../report/read-report.md#sortes-de-constats-du-bilan-de-qualité) donne les autres.

Une **erreur** est une valeur qu’une règle prouve invalide, comme une date qui n’existe pas. Un
**point à vérifier** est une ambiguïté ou un écart qui mérite un coup d’œil. Rien ici n’est une
erreur : aucune règle ne prouve qu’une valeur de ce fichier est invalide.

### Aperçu des colonnes et Qualité par colonne

L’**Aperçu des colonnes** a une ligne par colonne, avec son type et une phrase sur ses valeurs ;
la **Qualité par colonne** donne la part de valeurs manquantes, et les **erreurs** et les
**points à vérifier** des colonnes qui en ont. Ensemble, pour `orders.csv` :

| Colonne | Type | Ce que dit la ligne |
| --- | --- | --- |
| `id` | Identifiant, ID | 4 valeurs distinctes ; un point à vérifier : 1 répétition après la première (`003`) |
| `name` | Texte, très court | Longueur médiane de 5 caractères, aucun constat |
| `amount` | Autre, mélangé | Des nombres et du texte ensemble ; un point à vérifier : 1 valeur hors du type le plus proche (`not available`) ; 1 valeur manquante |
| `joined` | Date et heure, date | Des dates du 2026-01-01 au 2026-04-01, dans un seul format |
| `active` | Catégorie, oui/non | `true` représente 80 % des valeurs |
| `notes` | Texte, texte court | Longueur médiane de 17 caractères ; 1 valeur manquante |

Cliquez sur un point à vérifier pour voir ce qu’il compte, sur combien de valeurs, avec quelle
précision, et quelques exemples.

### Observations

La section **Observations** liste ce que le scan a trouvé à partir de ses faits : la ligne
répétée (l’enregistrement 4 répète exactement l’enregistrement 3), la colonne mélangée `amount`
et les deux cellules vides (`amount` et `notes`, enregistrement 2), qui sont des remarques et
non des problèmes.

Regardez aussi les types :

- `id` est un **identifiant**, pas un entier : des valeurs comme `001` ont des zéros en tête,
  donc Tabalyst les garde sous forme de texte et lit la colonne comme un ID.
- `joined` est une **date** au format `YYYY-MM-DD`.
- `active` est un **booléen** (`true` / `false`).

Les types sont des indications descriptives : Tabalyst ne modifie jamais votre fichier CSV.

## 5. Relancer la commande

Lancez la même commande une deuxième fois :

```console
tabalyst report orders.csv --language fr
```

Tabalyst refuse de remplacer le rapport existant :

```text
Error: Report output already exists. Use --force to replace it:
  orders.html
  orders.json
```

Ajoutez `--force` quand vous voulez vraiment remplacer le rapport :

```console
tabalyst report orders.csv --language fr --force
```

`executions.json` n’est pas remplacé : chaque exécution y ajoute une entrée.

## Ce que vous avez appris

- `tabalyst report FILE.csv` crée un rapport HTML et un profil JSON à côté du fichier source.
- Le rapport montre les types détectés, les valeurs manquantes, les doublons et d’autres
  problèmes, sans changer vos données.
- Les rapports existants sont protégés, sauf si vous passez `--force`.

## Étapes suivantes

- Choisissez le nom de la sortie avec `-o`, ou traitez plusieurs fichiers à la fois avec
  `tabalyst report *.csv -d reports/`. Lancez `tabalyst report --help` pour voir toutes les
  options.
- Utilisez le [profil JSON](../report/json-profile.md) dans vos propres scripts.
- Adaptez l’analyse avec un [fichier de configuration](../reference/configuration.md).
