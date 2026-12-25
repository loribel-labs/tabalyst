---
title: "Exemples et démos"
description: "Des jeux de données synthétiques avec leurs rapports, profils JSON et pages de colonne, pour essayer Tabalyst avant d’utiliser vos propres données."
---

Le dépôt de Tabalyst contient de petits jeux de données synthétiques avec les sorties générées.
Aucun ne contient de vraies données personnelles. Servez-vous-en pour voir ce que Tabalyst
produit avant de le lancer sur vos propres fichiers.

## Démo en ligne

- [Rapport d’exemple](https://tabalyst.com/examples/fr/report.html) : le rapport HTML interactif
  du jeu de données des clients d’assurance, en français.
- [Profil JSON d’exemple](https://tabalyst.com/examples/report.json) : le profil à partir duquel
  le rapport est produit.

## Jeux de données

| Entrée | Contenu | Ce qu’elle montre |
| --- | --- | --- |
| `basic.csv` | Cinq lignes | Un test rapide de tout le parcours |
| `insurance-customers-100k.json` | La demande de 100 000 clients et contrats fictifs, 34 colonnes, avec 45 sortes de défauts (845 lignes en tout) | Un rapport CSV réaliste sur un seul fichier, à partir d’un fichier généré hors du dépôt |
| `insurance-customers.csv` | 3 000 clients et contrats fictifs, 34 colonnes | Un petit fichier pour les visites guidées et les commandes d’échantillonnage |
| `orders.json` | 60 clients avec des adresses, des étiquettes et des commandes imbriquées | Un rapport JSON sur la seule collection `$.customers[]` que trouve Inspect |
| `web-events.jsonl` | 300 événements avec des objets `user` et `device` imbriqués, plus trois lignes incorrectes | Un rapport JSONL partiel : les lignes incorrectes sont exclues et comptées |
| `sales.xlsx` | Un classeur de 120 commandes fictives sous deux lignes de titre, une feuille `Regions` de cinq lignes et une note | Un rapport Excel sur la feuille `$.Orders`, qu’Inspect préfère à `$.Regions` |

Les adresses courriel utilisent des domaines réservés en `.example`, et toutes les personnes et
tous les identifiants sont fictifs.

## Régénérer les sorties

Clonez le dépôt [github.com/loribel-labs/tabalyst](https://github.com/loribel-labs/tabalyst),
installez Tabalyst et lancez, depuis la racine du dépôt :

```console
tabalyst report examples/datasets/basic.csv -o examples/showcase/basic/report.html --config examples/config.json --force
tabalyst report examples/datasets/orders.json -o examples/showcase/orders/report.html --config examples/config.json --force
tabalyst report examples/datasets/web-events.jsonl -o examples/showcase/web-events/report.html --config examples/config.json --force
tabalyst report examples/datasets/sales.xlsx -o examples/showcase/sales/report.html --config examples/config.json --force
```

Le rapport d’assurance lit un fichier de 27 Mo que le dépôt ne contient pas : il est généré,
avec une graine fixe et un SHA-256 vérifié, par `python examples/tools/make_datasets.py`. Depuis
un clone, `python examples/tools/regenerate.py` le construit au besoin et lance les étapes de
chaque démo, telles que les liste le `demo.json` de chaque dossier sous `examples/showcase/`.

Chaque dossier de sortie contient un rapport HTML, un profil JSON et un `executions.json`
cumulatif. L’exemple d’assurance a aussi une page HTML par colonne sous `report/`.

## Étapes suivantes

- [Créer votre premier rapport](first-report.md) avec votre propre fichier.
- [Rapports de fichiers JSON et JSONL](../report/json.md) pour comprendre les exemples
  `orders.json` et `web-events.jsonl`, et [Rapports de classeurs Excel](../report/excel.md) pour
  `sales.xlsx`.
