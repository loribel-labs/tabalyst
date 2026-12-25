---
title: "CLI : tabalyst cache"
description: "Les commandes tabalyst cache info et tabalyst cache clean, qui montrent et retirent les caches de requêtes jetables des projets Tabalyst."
---

```console
tabalyst cache info [SOURCE]
tabalyst cache clean [SOURCE]
```

`info` montre le nombre et la taille des caches de requêtes jetables des projets Tabalyst, et
`clean` les retire. Un cache ne contient jamais rien qui ne puisse être reconstruit, et `clean`
ne retire jamais un scan ni une base de données. Voir
[Gérer les caches de requêtes](../../scan/cache.md).

## Arguments et options

| Argument | Description |
| --- | --- |
| `SOURCE` | Fichier CSV facultatif dont le projet est sélectionné. Sans lui, tous les projets le sont |
| `--help` | Afficher les options et quitter |

`cache` n’a pas d’autre option et n’accepte pas de motif.

## Exemples

```console
tabalyst cache info
tabalyst cache info customers.csv
tabalyst cache clean
tabalyst cache clean customers.csv
```

```text
Cache: 0 directories in 0 projects (0 bytes).
Cleaned 0 cache directories in 0 projects (0 bytes).
```

## Codes de sortie

| Code | Quand |
| --- | --- |
| `0` | Réussite, même quand il n’y avait rien à retirer |
| `4` | Le fichier source nommé dans la commande n’a pas de projet Tabalyst |
