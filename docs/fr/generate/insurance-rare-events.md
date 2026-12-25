---
title: "Événements rares de l’assurance"
description: "Comment le profil rare_events de l’exemple de l’assurance injecte quelques cas exacts et très rares (une clé réutilisée, cinq dates de naissance futures, 500 agences étrangères), refuse un fichier trop court et dit quelle probabilité a un échantillon de manquer chaque cas."
---

Le profil `rare_events` de l’exemple de l’assurance injecte des défauts volontairement rares :
d’un seul cas à 500, quelle que soit la taille du fichier. Il sert à vérifier si une méthode,
comme un échantillonnage, un contrôle de la qualité des données ou un détecteur, trouve encore
les cas qui forment de 0,001 à 0,5 pour cent des lignes. C’est un
[profil à scénarios](insurance-ground-truth.md) : chaque cas appartient à un scénario nommé et
l’exécution écrit sa vérité de référence.

```console
tabalyst generate --example insurance --rows 100000 -d out/ --anomaly-profile rare_events
```

```text
Created: out/insurance-combined.rare_events.csv
Other files: out/insurance-combined.rare_events/ (10 files)
Done in 35.0s, 1,251 cells changed
```

La vérité de référence, les fichiers propres, le journal des modifications et le résumé sont
dans le dossier `insurance-combined.rare_events/` à côté du fichier principal.

Le profil garde les 34 colonnes du fichier par défaut. Il demande au moins **100 000 lignes** :
avec moins, la commande s’arrête avant d’écrire quoi que ce soit, car 500 cas dans un fichier
court ne sont plus rares.

```text
Error: Profile rare_events needs at least 100,000 rows on insurance-combined (below that its rare cases are not rare); 99,999 requested.
```

## Les scénarios

Les nombres sont absolus : ils ne croissent pas avec le fichier. Chaque scénario a un niveau de
rareté, qui est l’intervalle où tombe son total.

| Scénario | Cas | Niveau | Le cas |
| --- | ---: | --- | --- |
| `R01` | 1 (sur 2 lignes) | `single` | Un identifiant de contrat réutilisé sur un second contrat |
| `R02` | 5 | `extremely_rare` | Une date de naissance un siècle plus tard, donc dans le futur (pour une date de référence avant 2040) |
| `R05` | 20 | `very_rare` | Une prime annuelle multipliée par 100 |
| `R06` | 25 | `very_rare` | Une date de début écrite dans la convention d’une autre succursale |
| `R07` | 50 | `very_rare` | Un code postal d’une autre province que celle du client |
| `R08` | 50 | `very_rare` | Un contrat qui finit avant de commencer |
| `R10` | 100 | `rare` | Une prime annuelle remplacée par du texte (`N/A`, `inconnu`, `à venir`) |
| `R11` | 250 | `uncommon` | Un statut de contrat qui n’est pas l’un des quatre statuts |
| `R12` | 500 | `uncommon` | Un code d’agence qui appartient à une autre succursale |
| `B01` | 100 | `rare` | Un contrat qui finit le jour où il commence (valide) |
| `B02` | 100 | `rare` | Une fiche modifiée le jour de sa création (valide) |

| Niveau | Cas d’un scénario |
| --- | --- |
| `single` | 1 |
| `extremely_rare` | 2 à 9 |
| `very_rare` | 10 à 74 |
| `rare` | 75 à 199 |
| `uncommon` | 200 à 999 |
| `frequent` | 1 000 ou plus |

Le nombre est une promesse : le profil applique exactement ce nombre de cas, ou la commande
échoue et ne publie rien. Si un scénario demande plus de cas que le fichier n’a de lignes qui
peuvent les recevoir, le message nomme l’opération et les lignes disponibles.

## Un cas sur deux lignes

`R01` copie l’identifiant de contrat d’une des 1 000 lignes précédentes, comme le ferait une
double saisie. Le cas est unique, sur deux lignes, donc la vérité le raconte avec deux lignes
`relational` qui partagent un `group_id`, `R01-<première ligne>`, une pour chacune. Chaque ligne
garde son propre identifiant comme `canonical_value` : l’identifiant que le second contrat
devrait avoir. `M21` signale aussi les deux lignes par des lignes `rule_violation`.

```text
kind,scenario_id,rule_id,group_id,event_id,row_number,column,canonical_value
relational,R01,M21,R01-32669,,32669,id_contrat,CTR-1000032668
relational,R01,M21,R01-32669,370,33555,id_contrat,CTR-1000033554
```

## Des cas valides qui ressemblent à des défauts

`B01` et `B02` ne sont pas des défauts. Ils se trouvent sur la limite que permet une règle, donc
un contrôle qui les signale a tort. Leurs lignes de vérité ont la sorte `valid_atypical`, la
gravité `info` et la détection attendue `none`, et les règles `M01` et `M02` ne les signalent
pas. Utilisez-les pour mesurer les faux positifs. Le fichier propre ne contient aucun cas de ce
genre : ils sont écrits par le profil, donc ils apparaissent aussi dans `changes.csv`.

## Probabilité qu’un échantillon manque un cas

`metrics.json` contient, pour chaque scénario, la probabilité exacte qu’un échantillon uniforme
sans remise ne contienne aucun de ses cas, pour des échantillons de 500, 1 000, 5 000, 10 000 et
50 000 lignes. Elle est calculée pour les lignes de votre fichier, pas copiée d’une table :

```json
"R02": {
  "cases": 5,
  "probability": {
    "500": 0.9752482630325081,
    "1000": 0.9509890892755107,
    "5000": 0.7737768648540725,
    "10000": 0.5904834388286798,
    "50000": 0.031246875015626563
  },
  "reason": null
}
```

Ici, un échantillon de 5 000 lignes sur 100 000 manque les cinq dates de naissance futures 77
fois sur 100. Un échantillon plus grand que le fichier n’a pas de probabilité (`null`). `R01`
n’en a pas non plus : son cas s’étend sur deux lignes, donc la formule pour une ligne ne
s’applique pas, et l’entrée dit `"reason": "multi_row_case"`.

Pour 275 000 lignes et un échantillon de 5 000, un scénario de 500 cas est manqué 0,01 pour cent
du temps, un de 100 cas 16 pour cent, 50 cas 40 pour cent, 5 cas 91 pour cent et un seul cas 98
pour cent.

## Étapes suivantes

- [Fichiers de vérité de référence de l’assurance](insurance-ground-truth.md) explique les
  fichiers de vérité, de règles, de métriques et de manifeste et comment déclarer un scénario.
- [Générer des clients d’assurance](insurance.md) décrit les colonnes et les autres profils.
- La [référence de la ligne de commande](../reference/cli/generate.md) liste toutes les options.
