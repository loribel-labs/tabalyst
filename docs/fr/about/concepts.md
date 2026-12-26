---
title: "Concepts"
description: "Comment fonctionne Tabalyst : ses outils, le parcours d’un fichier à un rapport, le traitement local, les valeurs sensibles, les formats et la bêta."
---

## La boîte à outils et ses outils

**Tabalyst** est une boîte à outils open source, locale d’abord, pour comprendre des données
structurées inconnues. Vous installez Tabalyst, jamais un outil seul, et il vous donne :

| Outil | Commande | Rôle |
| --- | --- | --- |
| [Tabalyst Report](../report/index.md) | `tabalyst report` | Rapport HTML et profil JSON |
| [Tabalyst Insights](../insights/index.md) | `tabalyst insights` | Une page avec toutes les colonnes et une page par colonne |
| [Tabalyst Scan](../scan/index.md) | `tabalyst scan` | Description JSON complète de chaque champ |
| [Tabalyst Inspect](../inspect/json.md) | `tabalyst inspect` | Trouve comment lire un fichier JSON, JSONL ou Excel |
| [Tabalyst Sample](../sample/index.md) | `tabalyst sample` | Fichiers CSV plus petits |
| [Tabalyst Dedup](../dedup/index.md) | `tabalyst dedup` | Lignes en double exactes des fichiers CSV, dans de nouveaux fichiers CSV |
| [Tabalyst Compare](../compare/index.md) | `tabalyst compare` | Lignes et valeurs qui diffèrent entre deux fichiers CSV |
| [Tabalyst Generate](../generate/index.md) | `tabalyst generate` | Jeux de données CSV synthétiques |

## Le parcours des données

```text
CSV, JSON, JSONL ou Excel
  -> Scan -> document de scan -> Report -> rapport HTML et profil JSON
        ^
        Inspect (sources JSON, JSONL et Excel seulement) :
        quelle collection ou quel tableau, comment aplatir
```

- **Scan** lit le fichier une fois, en flux, et consigne ce qu’il trouve sur chaque champ.
- **Report** construit le profil à partir du scan, puis produit le HTML à partir du profil seul.
  Le profil est le résultat de référence, pour les scripts et les autres outils.
- **Inspect** décide comment lire un fichier JSON, JSONL ou Excel : quel tableau JSON, quelle
  feuille ou quel tableau Excel contient les enregistrements et, pour le JSON, comment les
  objets imbriqués deviennent des colonnes nommées par leur chemin, comme `address.city`. Scan
  et Report le lancent d’eux-mêmes au besoin, et tiennent compte de vos modifications de son
  fichier si vous en avez fait.
- **Sample** est indépendant : il réduit un fichier CSV à une taille maniable.
- **Dedup** est indépendant lui aussi : il lit un fichier CSV par lui-même, ne lance jamais de
  scan, et écrit les lignes uniques, les lignes répétées et toutes les copies d’une ligne
  répétée dans de nouveaux fichiers CSV.
- **Compare** est indépendant aussi : il lit une référence et un ou plusieurs fichiers CSV qui ont
  les mêmes colonnes, et écrit ce qui diffère, sans scan. Avec `--columns`, il scanne chaque
  fichier et compare les mesures de leurs colonnes.
- **Insights** part du même scan que Report, et lance toujours la seconde lecture.
- **Generate** ne lit aucun fichier de données : il en crée de synthétiques.

Un scan est réutilisé quand le contenu de la source, la configuration effective et la version de
Tabalyst n’ont pas changé ; sinon il est remplacé.

## Local d’abord

Tabalyst analyse les fichiers sur votre ordinateur, sans télémétrie ni traitement à distance. Le
rapport HTML fonctionne sans connexion réseau. Les fichiers sources ne sont jamais modifiés :
Tabalyst n’écrit que de nouveaux fichiers, et refuse de remplacer les fichiers existants sans
`--force`.

## Valeurs sensibles

Les fichiers JSON et HTML générés contiennent des valeurs de votre source, dont un échantillon
des premières lignes. Les colonnes sensibles, comme les adresses courriel et les numéros de
téléphone, ne sont pas encore traitées : toutes les valeurs sont listées par défaut
(`scan.exposure.sensitive_values` peut les masquer ou les cacher), donc partagez les sorties
comme vous partageriez les données.

## Décrire, pas corriger

Les types, les formats et les sens détectés sont des indications qui décrivent les valeurs.
Tabalyst ne convertit pas, ne répare pas et ne valide pas vos données selon des règles métier,
et les valeurs ambiguës, comme la date `02/03/2025`, restent ambiguës tant que vous ne
configurez pas la façon de les lire.

## Mémoire bornée

Les rapports, les scans, les échantillons et Inspect lisent les fichiers en flux. La mémoire est
bornée par des limites configurables, pas par la taille du fichier. Quand une limite est
atteinte, les résultats montrent des bornes inférieures prouvées au lieu d’échouer. Le détail se
trouve dans [Limites connues](limitations.md) et dans la
[référence de la configuration](../reference/configuration.md).

## Bêta et formats expérimentaux

Tabalyst est en bêta jusqu’à sa première version stable 1.0. Les commandes et les options
peuvent changer, et les formats JSON sont expérimentaux : le
[profil JSON](../report/json-profile.md), le [format du scan](../scan/format.md) et le
[format d’Inspect](../inspect/format.md) peuvent changer de façon incompatible d’une version à
l’autre, sans aide à la migration. Chacun a son journal des modifications et porte un
`format_version` et un `format_revision` toujours croissant ; vérifiez-les avant de lire un
fichier. Mettez à jour avec `pip install --upgrade tabalyst` : cette documentation décrit la
dernière version.
