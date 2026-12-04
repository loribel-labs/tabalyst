---
title: "Python API: Generate"
description: Generate synthetic datasets, build reproducible benchmark populations and list available anomaly profiles with the Tabalyst Generate Python API.
---

`tabalyst.build_generate_plan()` and `tabalyst.generate_datasets()` plan and
produce synthetic datasets from Generate packages or packaged examples.
`tabalyst.list_available_anomaly_profiles()` inspects the catalog of anomaly
profiles.

```python
import tabalyst

# Plan and generate the insurance reference dataset with ground truth
plan = tabalyst.build_generate_plan(
    example="insurance",
    anomaly_profile="rare_events",
    rows=100_000,
    seed=42,
    output_dir="artifacts/insurance_run",
)
result = tabalyst.generate_datasets(plan)
print(f"Created {len(result.paths)} files.")
```

## Functions

### `tabalyst.build_generate_plan()`

Validate a Generate definition or package and plan every artifact before
writing.

```python
plan = tabalyst.build_generate_plan(
    definition_path=None,
    example="insurance",
    output=None,
    output_dir="out",
    rows=10000,
    seed=42,
    as_of_date="2026-09-16",
    year=None,
    start_date=None,
    end_date=None,
    anomaly_profile="format_vs_business",
    force=False,
    output_profile="default",
    relational=False,
    row_order="default",
    english=False,
    metadata=None,
)
```

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `definition_path` | `str \| Path \| None` | `None` | Path to a package directory or its `dataset.yaml`. |
| `example` | `str \| None` | `None` | Packaged example: `"crm"`, `"ecommerce"`, `"insurance"`, or `"computer"`. |
| `output` | `str \| Path \| None` | `None` | The main CSV file. Its other files go to the folder of the same name without `.csv`. Needs one locale, at most one anomaly profile and a package with one dataset. |
| `output_dir` | `str \| Path \| None` | `None` | Directory of the main CSV files; the other files of each go to a folder named after it. |
| `rows` | `int \| None` | `None` | Number of generated rows. |
| `seed` | `int \| None` | `None` | Root random seed for deterministic reproducibility. |
| `as_of_date` | `str \| None` | `None` | Reference date in `YYYY-MM-DD` format. |
| `year` | `int \| None` | `None` | Shorthand for 1 January to 31 December of that year. Cannot be combined with `start_date` or `end_date`. Needs 0.8.4 or later. |
| `start_date` | `str \| None` | `None` | First day of the period, `YYYY-MM-DD`, included. Needs `end_date`. |
| `end_date` | `str \| None` | `None` | Last day of the period, included, not before `start_date`. Needs `start_date`. |
| `anomaly_profile` | `str \| tuple[str, ...] \| None` | `None` | Profile name or comma-separated list of profiles to inject. |
| `force` | `bool` | `False` | Overwrite existing files. |
| `output_profile` | `str \| None` | `None` | Output column profile. Computer: `"compact"`, `"standard"`, `"extended"`. Insurance: `"default"` (34 cols), `"extended"` (44 cols), `"complete"` (51 cols), or flattened profiles (`"flattened"`, `"flattened-extended"`, `"flattened-complete"`). |
| `relational` | `bool` | `False` | Insurance: generate 4 relational tables (`clients`, `contrats`, `reclamations`, `paiements`) with ground truth. |
| `row_order` | `str` | `"default"` | Insurance row ordering: `"default"`, `"branch"`, `"chronological"`, `"agency"`, `"shuffled"`. |
| `english` | `bool` | `False` | Insurance: translate column names to English and localize categorical values. |
| `validate_only` | `bool` | `False` | Validate configuration without creating artifacts. |
| `metadata` | `bool \| None` | `None` | `None` writes the generation metadata only for a dataset that has a folder of other files anyway; `True` always; `False` never. Needs 0.8.4 or later. |

Returns a `GeneratePlan` (or `ComputerPlan` for the Computer example). When a
period is requested, `plan.period` is a `tabalyst.GenerationPeriod` with the
ISO strings `start_date` and `end_date`, both included; it is `None` otherwise.
A `year` is already expanded into these two bounds. The period can also come
from the `defaults` of a package, and the arguments win over it. Passing any
period argument for the Computer example raises `ConfigurationError` with the
code `GENERATION_PERIOD`, and a Computer plan never carries a period. See
[Choose the period of the data](../../generate/index.md#choose-the-period-of-the-data).

Every path is planned before anything is written, with the same layout as the
command line ([Generate output files and folders](../../generate/outputs.md)).
Each `plan.artifacts` item has a `role` (`main`, `original`, `supplementary`,
`changes`, `summary`, `truth`, `manifest` or `metadata`), a `group` naming its
dataset set, and `carries_metadata` on the one document that holds the
metadata of its set. With `force=True`, `plan.obsolete` lists the metadata
files of an earlier run of the same package that this run will delete.

### `tabalyst.generate_datasets()`

Execute a validated generation plan, writing CSV files and ground-truth
artifacts atomically.

```python
result = tabalyst.generate_datasets(plan, on_progress=None)
```

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `plan` | `GeneratePlan \| ComputerPlan` | required | Plan created by `build_generate_plan()`. |
| `on_progress` | `Callable[[GenerateProgress], None] \| None` | `None` | Optional callback reporting generation stage and row progress. |

Returns a `GenerateResult` object:
- `result.paths`: tuple of `Path` objects written, where they really are.
- `result.main_paths`: the main files, at the top of the destination.
- `result.folders`: each folder of supplementary files, with the files written in it.
- `result.removed`: the stale metadata files deleted with `force=True`.
- `result.row_counts`: dictionary mapping dataset identifiers to written row counts.
- `result.anomaly_counts`: dictionary mapping dataset/profile keys to changed cells count.
- `result.artifacts`: tuple of planned `GenerateArtifact` instances with their roles.

### `tabalyst.list_available_anomaly_profiles()`

List available anomaly profiles, target datasets, and minimum row thresholds.

```python
# List profiles for the Insurance example
profiles = tabalyst.list_available_anomaly_profiles(example="insurance")
for p in profiles["insurance"]:
    print(p["id"], p.get("min_rows"))

# List profiles across all built-in examples
all_profiles = tabalyst.list_available_anomaly_profiles()
```

Returns a dictionary mapping package identifiers to lists of profile descriptors.

### `tabalyst.validate_generate_package()`

Validate that a Generate package directory or `dataset.yaml` complies with package
specifications without planning outputs.

```python
validation = tabalyst.validate_generate_package("path/to/package")
if not validation.valid:
    print(validation.errors)
```

## Related pages

- [CLI: tabalyst generate](../cli/generate.md), for the command line interface.
- [Insurance customers overview](../../generate/insurance.md).
- [Insurance ground truth files](../../generate/insurance-ground-truth.md).
- [Insurance rare events](../../generate/insurance-rare-events.md).
