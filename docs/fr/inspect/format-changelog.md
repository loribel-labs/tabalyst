---
title: "Journal des modifications du format d’Inspect"
description: "Version et révisions actuelles du format du fichier JSON écrit par tabalyst inspect."
---

Un fichier Inspect écrit par `tabalyst inspect` identifie son contrat expérimental par trois
champs :

```json
{
  "format": "tabalyst.inspect",
  "format_version": "0.2.0",
  "format_revision": 1
}
```

`format` identifie la sorte de document. `format_version` nomme la famille de compatibilité, et
`format_revision` augmente à chaque changement notable de structure ou de sens dans cette
famille. [Scan](../scan/format-changelog.md) et le [profil JSON](../report/profile-changelog.md)
ont leurs propres versions et journaux. Les révisions de la bêta peuvent être incompatibles ;
aucune migration automatique n’est fournie. Tabalyst refuse un fichier d’une autre version, et
`tabalyst inspect --force` en écrit un nouveau.

## Version 0.2.0, révision 1 (2026-10-06)

C’est le point de départ du [format d’Inspect](format.md) actuel. Il décrit les sortes `json` et
`excel`, l’identité de leur source, la détection, les avertissements et la configuration
modifiable.
