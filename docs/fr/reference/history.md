---
title: "Historique des exécutions"
description: "Référence d’executions.json, l’historique cumulatif des performances écrit à côté de chaque rapport."
---

Chaque analyse réussie de Tabalyst met à jour `executions.json` dans le dossier de sortie du
rapport HTML. Ce fichier donne un historique léger des performances, pour comparer les rapports
à mesure que Tabalyst et sa configuration évoluent.

Avec cette commande :

```console
tabalyst report examples/datasets/basic.csv -o examples/showcase/basic/report.html --config examples/config.json
```

Tabalyst écrit `report.html`, `report.json` et `executions.json` dans `examples/showcase/basic`.
Un autre rapport nommé plus tard dans le même dossier ajoute une entrée à l’historique existant.
Seuls les noms de fichiers sont conservés, car tous les fichiers générés partagent un même
dossier.

## Format

```json
{
  "schema_version": "1.0",
  "executions": [
    {
      "timestamp": "2026-09-18T14:32:10Z",
      "tabalyst_version": "0.1.0",
      "source_file": "data.csv",
      "html_file": "report1.html",
      "json_file": "report1.json",
      "rows": 3000,
      "columns": 34,
      "analysis_seconds": 0.6527,
      "total_seconds": 0.9314,
      "git": {
        "available": true,
        "commit": "a1b2c3d4e5f6...",
        "dirty": true,
        "state": "a1b2c3d4+working"
      }
    }
  ]
}
```

`analysis_seconds` couvre la lecture et le profilage du CSV. `total_seconds` couvre aussi
l’écriture du JSON et la production du HTML. Pour un rapport construit à partir d’un document de
scan avec `--scan`, les deux comprennent la durée du scan inscrite dans le document. La version
du paquet Tabalyst est toujours consignée. Les métadonnées Git sont ajoutées quand la commande
s’exécute dans une copie de travail ; une exécution installée hors de Git utilise
`available: false` et des valeurs nulles.

L’historique complet est réécrit dans un fichier temporaire, puis remplacé de façon atomique
après chaque analyse réussie. Les analyses échouées n’ajoutent pas d’entrée. Les changements
incompatibles du schéma sont réservés à une future version mineure.
