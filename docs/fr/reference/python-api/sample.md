---
title: "API Python : échantillonnage"
description: "Les fonctions Python qui écrivent un fichier CSV plus petit - sample_csv, generate_samples et les deux étapes d’un échantillon intelligent - avec leurs paramètres, leurs valeurs de retour et des exemples."
---

`tabalyst.sample_csv()` échantillonne un fichier CSV et `tabalyst.generate_samples()` plusieurs.
L’échantillonnage ne lit que les fichiers CSV. La commande est
[`tabalyst sample`](../cli/sample.md).

```python
import tabalyst

sample = tabalyst.sample_csv(
    "customers.csv", method="random", rows=1000, seed=42
)
print(sample.output, sample.sample_rows)
batch = tabalyst.generate_samples(
    ["*.csv"], method="first", rows=100, output_dir="samples"
)
```

## tabalyst.sample_csv()

```python
tabalyst.sample_csv(
    source,
    *,
    method,
    rows=None,
    percent=None,
    field=None,
    seed=None,
    output=None,
    delimiter=",",
    encoding="auto",
    force=False,
    max_strata=100_000,
    per_value=None,
    first_rows=None,
    random_rows=None,
    last_rows=None,
)
```

Renvoie un `tabalyst.SampleResult` avec `source`, `output`, `method`, `source_rows`,
`sample_rows`, `sample_rate`, `field`, `seed`, `encoding` et `delimiter`. Un échantillon
stratifié donne aussi `fields` (les colonnes, dans un tuple) et le bilan de ses strates :
`strata_known`, `strata_selected` et `strata_uncovered` (les strates qui n’ont reçu aucune
ligne). Un échantillon `"stratified-balanced"` donne aussi `per_value` (le quota demandé) et
`strata_capped` (les strates qui avaient plus de lignes que le quota et où un tirage a été
fait). Ces membres valent `None` pour les autres méthodes.

- `source` : le fichier CSV.
- `method` : `"first"`, `"last"`, `"random"`, `"mixed"`, `"stratified"` ou `"stratified-balanced"`, ou un
  `tabalyst.SampleMethod`.
- `rows`, `percent` : la taille de l’échantillon, en nombre de lignes de données ou en
  pourcentage arrondi à la ligne entière supérieure. Donnez exactement l’un des deux, sauf avec
  `"mixed"` et `"stratified-balanced"`, qui refusent les deux. Une taille `"stratified"` inférieure au nombre
  de strates lève `tabalyst.InputError`.
- `per_value` : avec `"stratified-balanced"`, obligatoire : le plus grand nombre de lignes
  gardées de chaque strate, un nombre entier d’au moins 1. `sample_rows` est alors le nombre de
  lignes réellement écrites. `tabalyst.InputError` avec toute autre méthode.
- `first_rows`, `random_rows`, `last_rows` : avec `"mixed"`, les lignes gardées au début, tirées
  au hasard parmi les autres et gardées à la fin ; aucune ligne n’est gardée deux fois.
- `field` : le champ qui définit les strates, ou une liste de champs dont les combinaisons les
  définissent ; obligatoire pour `"stratified"` et `"stratified-balanced"`.
- `max_strata` : le plus grand nombre de strates que peut contenir un échantillon stratifié,
  100 000 par défaut. Au-delà, `tabalyst.InputError` est levée.
- `seed` : rend reproductible une sélection random, stratified ou stratified-balanced.
- `output` : le nom du fichier de sortie ; par défaut `<stem>.sample.csv` à côté de la source.
- `delimiter`, `encoding` : comment le fichier CSV est lu et écrit. `"auto"` détecte UTF-8,
  UTF-16 après son indicateur d’ordre des octets, ou sinon `cp1252`, d’après les 4 premiers
  Mio ; l’`encoding` du résultat nomme celui qui a été utilisé.
- `force` : remplacer un fichier d’échantillon qui existe déjà. Une source n’est jamais remplacée.

## tabalyst.generate_samples()

```python
tabalyst.generate_samples(
    input_specs,
    *,
    method,
    rows=None,
    percent=None,
    field=None,
    seed=None,
    output=None,
    output_dir=None,
    delimiter=None,
    encoding=None,
    config_path=None,
    force=False,
    max_strata=None,
    confirmed=False,
    on_progress=None,
)
```

Renvoie un [résultat de lot](index.md#fonctions-de-lot) dont chaque réussite contient un
`SampleResult`. `input_specs` sont des fichiers CSV ou des motifs non récursifs, `output` nomme
le fichier d’une seule source et `output_dir` le dossier des échantillons, nommés
`<stem>.sample.csv`. `delimiter` et `encoding` prennent par défaut les fichiers de configuration
de `config_path`, puis les valeurs par défaut de Tabalyst. Les autres paramètres sont ceux de
`sample_csv()`.

`per_value=None` comme dans `sample_csv()`. `max_strata=None` est la limite par défaut de
100 000 ; donnez un nombre pour la changer et pour permettre un échantillon stratifié dont un
scan conservé montre qu’il peut faire trop de strates.

## Échantillons intelligents

`method="smart"` dans `generate_samples()` écrit un échantillon intelligent et son
[compte rendu](../../sample/format.md), ainsi que la page web du compte rendu sauf avec
`html=False`. `field` n’est pas utilisé. L’échantillon a besoin du scan du fichier : celui qui
est conservé est réutilisé, et sinon le fichier est d’abord scanné. La fonction ne demande
jamais rien. Quand la sélection est coûteuse, elle lève `tabalyst.SelectionConfirmationRequired`
avant de relire une source, avec l’estimation dans `.confirmation` ; appelez-la de nouveau avec
`confirmed=True` pour la lancer.

```python
import tabalyst

try:
    batch = tabalyst.generate_samples(
        ["customers.csv"], method="smart", rows=1000
    )
except tabalyst.SelectionConfirmationRequired as asked:
    print(asked.confirmation.estimate)
    batch = tabalyst.generate_samples(
        ["customers.csv"], method="smart", rows=1000, confirmed=True
    )
result = batch.successes[0].result
print(result.report, result.smart.covered, result.smart.evaluable)
```

Le `SampleResult` d’un échantillon intelligent a aussi `report` (le chemin du compte rendu),
`page` (le chemin de sa page web, `None` avec `html=False`) et `smart`, un résumé avec
`targets`, `evaluable`, `covered`, `weighted_share`, `mandatory`, `mandatory_covered`,
`reserve_rows`, `passes`, `scan_ran` et `duration_seconds`. `tabalyst.prepare_smart_samples()`
fait la première moitié (scan, plan, estimation ; elle renvoie une préparation dont vous pouvez
lire `requires_confirmation` et `confirmation`) et
`tabalyst.execute_smart_samples(preparation, confirmed=False)` la seconde.
`tabalyst.plan_sampling()` donne le [plan](../../scan/plan.md#plan-dun-échantillon-intelligent) seul.
