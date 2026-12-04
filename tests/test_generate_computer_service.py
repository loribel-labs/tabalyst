# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Check Computer planning, CLI access, and safe multi-file publication."""

import csv
import hashlib
import json
import re
import shutil
from collections.abc import Iterable
from importlib.resources import files
from pathlib import Path

import pytest
from generate_outputs import produced
from typer.testing import CliRunner

from tabalyst.batch import validate_outputs
from tabalyst.cli.app import app
from tabalyst.cli.generate import (
    GenerateProgressPrinter,
    format_duration,
    timing_report,
)
from tabalyst.errors import ConfigurationError, InputError, ReportError
from tabalyst.generate_computer_output import UNIT_COLUMNS
from tabalyst.generate_package import load_generate_package
from tabalyst.generate_service import (
    ComputerPlan,
    GenerateProgress,
    GenerateResult,
    build_generate_plan,
    generate_datasets,
    validate_generate_package,
)

PACKAGE = Path(str(files("tabalyst").joinpath("generate_examples", "computer")))


def test_packaged_computer_example_generates_three_artifacts(tmp_path: Path) -> None:
    """Load the Computer resources and create both locales through --example."""
    runner = CliRunner()
    validated = runner.invoke(app, ["generate", "--example", "computer", "--validate-only"])
    assert validated.exit_code == 0, validated.output
    destination = tmp_path / "computer"
    created = runner.invoke(app, ["generate", "--example", "computer", "-d",
                                  str(destination), "--rows", "5", "--seed", "42",
                                  "--output-profile", "extended"])
    assert created.exit_code == 0, created.output
    assert sorted(path.name for path in destination.iterdir()) == [
        "computers-en.csv", "computers-fr.csv",
    ]
    for locale in ("en", "fr"):
        with (produced(destination, f"computers-{locale}.csv")).open(encoding="utf-8", newline="") as stream:
            assert len(list(csv.DictReader(stream))) == 5


@pytest.mark.parametrize("profile", ["dirty_realistic", "dirty_stress"])
def test_computer_anomalies_preserve_clean_locales_and_audit_cells(
    tmp_path: Path, profile: str,
) -> None:
    """Every journal entry reconstructs one change in the altered locale CSV."""
    clean_dir = tmp_path / "clean"
    dirty_dir = tmp_path / "dirty"
    generate_datasets(build_generate_plan(
        PACKAGE, output_dir=clean_dir, rows=500, seed=42, output_profile="extended",
    ))
    plan = build_generate_plan(
        PACKAGE, output_dir=dirty_dir, rows=500, seed=42,
        output_profile="extended", anomaly_profile=profile,
    )
    assert isinstance(plan, ComputerPlan)
    assert len(plan.artifacts) == 8
    result = generate_datasets(plan)
    assert len(result.paths) == 8
    summaries = {}
    journals = {}
    for locale in ("en", "fr"):
        assert (produced(clean_dir, f"computers-{locale}.csv")).read_bytes() == (
            produced(dirty_dir, f"computers-{locale}.csv")).read_bytes()
        with (produced(dirty_dir, f"computers-{locale}.csv")).open(encoding="utf-8", newline="") as stream:
            originals = list(csv.DictReader(stream))
        with (produced(dirty_dir, f"computers-{locale}.{profile}.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            altered = list(csv.DictReader(stream))
        with (produced(dirty_dir, f"computers-{locale}.{profile}.changes.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            changes = list(csv.DictReader(stream))
        summary = json.loads((produced(dirty_dir, f"computers-{locale}.{profile}.summary.json")).read_text(
            encoding="utf-8",
        ))
        assert summary["changed_cells"] == len(changes) == result.anomaly_counts[locale]
        assert summary["events"] > 0
        assert summary["seed"] == 42
        assert summary["locale"] == locale
        assert summary["affected_row_rate"] > 0
        assert {entry["kind"] for entry in changes} == {"set_missing", "format", "replace"}
        assert {entry["column"] for entry in changes} >= {
            "memory_gb", "cpu_model", "release_date", "current_price",
            "stock_status", "gpu_vram_gb", "stock_quantity",
        }
        for change in changes:
            row_index = int(change["row_number"]) - 2
            column = change["column"]
            assert change["dataset"] == "computers"
            assert change["profile"] == profile
            assert change["cause"] == f"{profile}.operations[{int(change['operation_index']) - 1}]"
            assert change["before"] == originals[row_index][column]
            assert change["after"] == altered[row_index][column]
            if column == "gpu_vram_gb" and change["kind"] == "replace":
                assert originals[row_index]["gpu_type"] == "dedicated"
                assert int(originals[row_index][column]) > 0
            if column == "stock_quantity":
                assert originals[row_index]["stock_status"] == "in_stock"
                assert int(originals[row_index][column]) > 0
        summaries[locale] = summary
        journals[locale] = changes
    # The unit suffix is the only localized part of a journal: GB in English, Go in French.
    def unlocalized(entries: list[dict[str, str]]) -> list[dict[str, str]]:
        return [{**entry, "after": entry["after"].replace(" Go", " GB")} for entry in entries]

    assert unlocalized(journals["en"]) == unlocalized(journals["fr"])
    assert summaries["en"]["operations"] == summaries["fr"]["operations"]
    metadata = summaries["en"]["metadata"]
    assert metadata["request"]["anomaly_profile"] == profile
    assert metadata["request"]["locales"] == ["en"]
    assert metadata["resource_sha256"]["dataset.yaml"] == hashlib.sha256(
        (PACKAGE / "dataset.yaml").read_bytes(),
    ).hexdigest()
    repeated = tmp_path / "repeated"
    generate_datasets(build_generate_plan(
        PACKAGE, output_dir=repeated, rows=500, seed=42,
        output_profile="extended", anomaly_profile=profile,
    ))
    for artifact in plan.artifacts:
        assert artifact.path.read_bytes() == (
            repeated / artifact.path.relative_to(dirty_dir)).read_bytes()


def test_computer_anomaly_profile_in_request_and_invalid_rules_fail_before_writing(
    tmp_path: Path,
) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 5, "anomaly_profile": "dirty_realistic"}),
                       encoding="utf-8")
    planned = build_generate_plan(PACKAGE, request=request, output_dir=tmp_path / "requested")
    assert isinstance(planned, ComputerPlan)
    assert planned.anomaly_profile == "dirty_realistic"
    assert len(planned.artifacts) == 8
    overridden = build_generate_plan(PACKAGE, request=request, output_dir=tmp_path / "override",
                                     anomaly_profile="dirty_stress")
    assert isinstance(overridden, ComputerPlan)
    assert overridden.anomaly_profile == "dirty_stress"
    with pytest.raises(ConfigurationError, match="Unknown anomaly profile"):
        build_generate_plan(PACKAGE, output_dir=tmp_path / "unknown",
                            anomaly_profile="missing")
    assert not (tmp_path / "unknown").exists()


def test_unit_variant_profile_changes_only_altered_csv_and_logs_localized_values(
    tmp_path: Path,
) -> None:
    """The unit anomaly selects matching cells in both locales and records their values."""
    plan = build_generate_plan(PACKAGE, output_dir=tmp_path / "units", rows=1000,
                               seed=42, anomaly_profile="unit_variants")
    assert isinstance(plan, ComputerPlan)
    result = generate_datasets(plan)
    assert len(result.paths) == 8
    journals = {}
    for locale, suffix in (("en", "GB"), ("fr", "Go")):
        with produced(tmp_path / "units", f"computers-{locale}.csv").open(encoding="utf-8", newline="") as stream:
            clean = list(csv.DictReader(stream))
        with (produced(tmp_path / "units", f"computers-{locale}.unit_variants.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            altered = list(csv.DictReader(stream))
        with (produced(tmp_path / "units", f"computers-{locale}.unit_variants.changes.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            journal = list(csv.DictReader(stream))
        summary = json.loads((produced(tmp_path / "units", f"computers-{locale}.unit_variants.summary.json")).read_text(
            encoding="utf-8",
        ))
        assert journal
        assert summary["changed_cells"] == len(journal) == result.anomaly_counts[locale]
        assert [operation["requested_rows"] for operation in summary["operations"]] == [80, 50, 30]
        assert {change["column"] for change in journal} == {
            "memory_gb", "storage_gb", "gpu_vram_gb",
        }
        for change in journal:
            index = int(change["row_number"]) - 2
            assert change["kind"] == "format"
            assert clean[index][change["column"]] == change["before"]
            assert altered[index][change["column"]] == change["after"]
            assert change["after"] == f"{change['before']} {suffix}"
        journals[locale] = journal
    assert [(entry["row_number"], entry["column"], entry["operation_index"])
            for entry in journals["en"]] == [
                (entry["row_number"], entry["column"], entry["operation_index"])
                for entry in journals["fr"]
            ]
    repeated = build_generate_plan(PACKAGE, output_dir=tmp_path / "repeat", rows=1000,
                                   seed=42, anomaly_profile="unit_variants")
    assert isinstance(repeated, ComputerPlan)
    generate_datasets(repeated)
    for artifact in plan.artifacts:
        assert artifact.path.read_bytes() == tmp_path.joinpath("repeat", *artifact.path.relative_to(tmp_path).parts[1:]).read_bytes()


def test_unit_style_request_can_be_overridden_by_cli_and_rejects_invalid_value(
    tmp_path: Path,
) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 4, "unit_style": "localized"}), encoding="utf-8")
    plan = build_generate_plan(PACKAGE, request=request, output_dir=tmp_path / "api")
    assert isinstance(plan, ComputerPlan)
    assert plan.unit_style == "localized"
    generate_datasets(plan)
    with (produced(tmp_path / "api", "computers-fr.csv")).open(encoding="utf-8", newline="") as stream:
        assert next(csv.DictReader(stream))["memory_gb"].endswith(" Go")
    runner = CliRunner()
    created = runner.invoke(app, ["generate", "--example", "computer", "--request",
                                  str(request), "-d", str(tmp_path / "cli"),
                                  "--unit-style", "numeric"])
    assert created.exit_code == 0, created.output
    with (produced(tmp_path / "cli", "computers-fr.csv")).open(encoding="utf-8", newline="") as stream:
        assert next(csv.DictReader(stream))["memory_gb"].isdigit()
    with pytest.raises(ConfigurationError, match="Unsupported Computer unit style"):
        build_generate_plan(PACKAGE, output_dir=tmp_path / "bad", unit_style="other")
    assert not (tmp_path / "bad").exists()


def test_unit_columns_select_multiple_measures_and_record_metadata(tmp_path: Path) -> None:
    """A request can format selected measures while other numeric fields stay numeric."""
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 20, "output_profile": "extended",
                                   "unit_columns": ["memory_gb", "display_size_in", "weight_kg"]}),
                       encoding="utf-8")
    plan = build_generate_plan(PACKAGE, request=request, output_dir=tmp_path / "units",
                               metadata=True)
    assert isinstance(plan, ComputerPlan)
    assert plan.unit_style == "localized"
    assert set(plan.unit_columns) == {"memory_gb", "display_size_in", "weight_kg"}
    generate_datasets(plan)
    metadata = json.loads((tmp_path / "units" / "computers-fr" / "computers.meta.json").read_text(
        encoding="utf-8"))
    assert set(metadata["request"]["unit_columns"]) == set(plan.unit_columns)
    assert set(metadata["unit_columns"]) == set(plan.unit_columns)
    for locale, size_suffix, memory_suffix in (("en", "in", "GB"), ("fr", "po", "Go")):
        with (produced(tmp_path / "units", f"computers-{locale}.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            rows = list(csv.DictReader(stream))
        assert all(row["memory_gb"].endswith(f" {memory_suffix}") for row in rows)
        assert all(row["display_size_in"].endswith(f" {size_suffix}")
                   for row in rows if row["display_size_in"])
        assert any(row["display_size_in"].endswith(f" {size_suffix}") for row in rows)
        assert all(row["weight_kg"].endswith(" kg") for row in rows if row["weight_kg"])
        assert all(not row["storage_gb"].endswith((" GB", " Go")) for row in rows)
    runner = CliRunner()
    created = runner.invoke(app, ["generate", "--example", "computer", "-d",
                                  str(tmp_path / "cli"), "--rows", "2",
                                  "--unit-columns", "memory_gb,storage_gb"])
    assert created.exit_code == 0, created.output
    with (produced(tmp_path / "cli", "computers-fr.csv")).open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["memory_gb"].endswith(" Go")
    assert row["storage_gb"].endswith(" Go")
    assert not row["display_size_in"].endswith(" po")


@pytest.mark.parametrize("columns,style,profile", [
    ("memory_gb,unknown", None, "extended"),
    ("memory_gb,memory_gb", None, "extended"),
    ("battery_wh", None, "compact"),
    ("memory_gb", "numeric", "compact"),
])
def test_unit_columns_reject_invalid_selection(
    tmp_path: Path, columns: str, style: str | None, profile: str,
) -> None:
    with pytest.raises(ConfigurationError, match="unit_columns"):
        build_generate_plan(PACKAGE, output_dir=tmp_path / "bad", unit_columns=columns,
                            unit_style=style, output_profile=profile)
    assert not (tmp_path / "bad").exists()


def test_extended_unit_anomalies_are_localized_auditable_and_reproducible(
    tmp_path: Path,
) -> None:
    """Every configured measure has a traceable mutation in both locales."""
    plan = build_generate_plan(PACKAGE, output_dir=tmp_path / "first", rows=2000,
                               seed=42, output_profile="extended",
                               anomaly_profile="unit_variants_extended")
    assert isinstance(plan, ComputerPlan)
    generate_datasets(plan)
    journals = {}
    for locale in ("en", "fr"):
        root = tmp_path / "first"
        with (produced(root, f"computers-{locale}.csv")).open(encoding="utf-8", newline="") as stream:
            clean = list(csv.DictReader(stream))
        with (produced(root, f"computers-{locale}.unit_variants_extended.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            altered = list(csv.DictReader(stream))
        with (produced(root, f"computers-{locale}.unit_variants_extended.changes.csv")).open(
            encoding="utf-8", newline="",
        ) as stream:
            journal = list(csv.DictReader(stream))
        summary = json.loads((produced(root, f"computers-{locale}.unit_variants_extended.summary.json")).read_text(
            encoding="utf-8",
        ))
        assert len(summary["operations"]) == 14
        assert summary["changed_cells"] == len(journal)
        assert {entry["column"] for entry in journal} == set(UNIT_COLUMNS)
        for entry in journal:
            row_index = int(entry["row_number"]) - 2
            column = entry["column"]
            assert clean[row_index][column] == entry["before"]
            assert altered[row_index][column] == entry["after"]
            assert entry["after"] == f"{entry['before']} {UNIT_COLUMNS[column][0 if locale == 'en' else 1]}"
        journals[locale] = [(entry["row_number"], entry["column"], entry["operation_index"])
                            for entry in journal]
    assert journals["en"] == journals["fr"]
    repeat = build_generate_plan(PACKAGE, output_dir=tmp_path / "repeat", rows=2000,
                                 seed=42, output_profile="extended",
                                 anomaly_profile="unit_variants_extended")
    assert isinstance(repeat, ComputerPlan)
    generate_datasets(repeat)
    for artifact in plan.artifacts:
        assert artifact.path.read_bytes() == tmp_path.joinpath("repeat", *artifact.path.relative_to(tmp_path).parts[1:]).read_bytes()


def test_unit_anomalies_reject_already_formatted_target_columns(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="require numeric values"):
        build_generate_plan(PACKAGE, output_dir=tmp_path / "bad", unit_style="localized",
                            anomaly_profile="unit_variants")


@pytest.mark.parametrize("replacement", ["column: brand", "column: missing_column"])
def test_computer_anomaly_rules_reject_unaligned_or_missing_columns(
    tmp_path: Path, replacement: str,
) -> None:
    copied = tmp_path / "package"
    shutil.copytree(PACKAGE, copied)
    manifest = copied / "dataset.yaml"
    source = manifest.read_text(encoding="utf-8")
    assert "column: memory_gb" in source
    manifest.write_text(source.replace("column: memory_gb", replacement, 1), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="PACKAGE_ANOMALY"):
        validate_generate_package(copied)
    with pytest.raises(ConfigurationError, match="PACKAGE_ANOMALY"):
        build_generate_plan(copied, output_dir=tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_api_plans_three_files_and_applies_request_overrides(tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 3, "seed": 7, "market": "us"}), encoding="utf-8")
    plan = build_generate_plan(package_path=PACKAGE, request=request, output_dir=tmp_path / "out",
                               rows=4, seed=42, metadata=True)
    assert isinstance(plan, ComputerPlan)
    assert plan.rows == {"computers": 4}
    assert plan.seed == 42
    assert plan.market == "us"
    assert [item.path.relative_to(tmp_path / "out").as_posix() for item in plan.artifacts] == [
        "computers-en.csv", "computers-fr.csv", "computers-en/computers.meta.json",
        "computers-fr/computers.meta.json",
    ]
    result = generate_datasets(plan)
    assert result.paths == tuple(item.path for item in plan.artifacts)
    assert result.row_counts == {"computers": 4}
    with result.paths[0].open(encoding="utf-8", newline="") as stream:
        english = list(csv.DictReader(stream))
    with result.paths[1].open(encoding="utf-8", newline="") as stream:
        french = list(csv.DictReader(stream))
    assert len(english) == len(french) == 4
    assert [row["product_id"] for row in english] == [row["product_id"] for row in french]
    metadata = json.loads(result.paths[2].read_text(encoding="utf-8"))
    assert metadata["request"]["market"] == "us"


def test_standard_profile_is_selectable_through_request_and_cli(tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 2, "output_profile": "standard"}), encoding="utf-8")
    plan = build_generate_plan(PACKAGE, request=request, output_dir=tmp_path / "api")
    assert isinstance(plan, ComputerPlan)
    assert plan.output_profile == "standard"
    result = generate_datasets(plan)
    with result.paths[0].open(encoding="utf-8", newline="") as stream:
        assert len(next(csv.reader(stream))) == 70
    runner = CliRunner()
    created = runner.invoke(app, ["generate", str(PACKAGE), "-d", str(tmp_path / "cli"),
                                  "--output-profile", "standard", "--rows", "2"])
    assert created.exit_code == 0, created.output
    with (produced(tmp_path / "cli", "computers-fr.csv")).open(encoding="utf-8", newline="") as stream:
        assert len(next(csv.reader(stream))) == 70


def test_cli_validates_without_destination_and_generates(tmp_path: Path) -> None:
    runner = CliRunner()
    validated = runner.invoke(app, ["generate", str(PACKAGE), "--validate-only"])
    assert validated.exit_code == 0, validated.output
    assert validate_generate_package(PACKAGE).package_id == "mini_computer"
    destination = tmp_path / "out"
    created = runner.invoke(app, ["generate", str(PACKAGE), "-d", str(destination),
                                  "--rows", "2", "--seed", "42"])
    assert created.exit_code == 0, created.output
    assert len(list(destination.iterdir())) == 2
    repeated = runner.invoke(app, ["generate", str(PACKAGE), "-d", str(destination)])
    assert repeated.exit_code != 0
    forced = runner.invoke(app, ["generate", str(PACKAGE), "-d", str(destination),
                                 "--rows", "2", "--force"])
    assert forced.exit_code == 0, forced.output


def test_every_package_input_is_protected_even_with_force(tmp_path: Path) -> None:
    copied = tmp_path / "package"
    shutil.copytree(PACKAGE, copied)
    package = validate_generate_package(copied)
    assert len(package.input_paths) > 10
    for source in package.input_paths:
        with pytest.raises(InputError, match="overwrite an input"):
            validate_outputs(((source, source),), sources=package.input_paths,
                             force=True, label="Generate")
    target_dir = tmp_path / "outputs"
    target_dir.mkdir()
    target = produced(target_dir, "computers-en.csv")
    target.write_text("{}", encoding="utf-8")
    with pytest.raises(InputError, match="overwrite an input"):
        build_generate_plan(copied, output_dir=target_dir, request=target, force=True)
    with pytest.raises(InputError, match="inside its source package"):
        build_generate_plan(copied, output_dir=copied, force=True)


def test_plan_passes_all_package_sources_to_collision_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import tabalyst.generate_service as service

    checked: list[set[Path]] = []
    original = service.validate_outputs

    def capture(artifacts: Iterable[tuple[Path, Path]], *, sources: Iterable[Path], force: bool,
                label: str) -> None:
        paths = set(sources)
        checked.append(paths)
        original(artifacts, sources=paths, force=force, label=label)

    monkeypatch.setattr(service, "validate_outputs", capture)
    plan = build_generate_plan(PACKAGE, output_dir=tmp_path / "out")
    assert isinstance(plan, ComputerPlan)
    assert checked == [set(plan.package.input_paths)]
    generate_datasets(plan)
    assert checked[-2:] == [set(plan.package.input_paths)] * 2


def test_staging_failure_preserves_existing_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    destination = tmp_path / "out"
    destination.mkdir()
    old = produced(destination, "computers-en.csv")
    old.write_bytes(b"old")
    plan = build_generate_plan(PACKAGE, output_dir=destination, force=True)
    assert isinstance(plan, ComputerPlan)

    def fail(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("deliberate generation failure")

    monkeypatch.setattr("tabalyst.generate_service.write_computer_csvs", fail)
    with pytest.raises(ReportError, match="Generate failed"):
        generate_datasets(plan)
    assert old.read_bytes() == b"old"
    assert sorted(path.name for path in destination.iterdir()) == ["computers-en.csv"]


def test_publication_failure_restores_previous_files(tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    destination = tmp_path / "out"
    destination.mkdir()
    for name in ("computers-en.csv", "computers-fr.csv", "computers.meta.json"):
        (destination / name).write_bytes(b"old")
    plan = build_generate_plan(PACKAGE, output_dir=destination, force=True)
    assert isinstance(plan, ComputerPlan)
    import tabalyst.generate_service as service

    original_replace = service.os.replace
    calls = 0

    def fail_second(source: Path, target: Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("deliberate publication failure")
        original_replace(source, target)

    monkeypatch.setattr(service.os, "replace", fail_second)
    with pytest.raises(ReportError, match="publication failed"):
        generate_datasets(plan)
    assert all((destination / name).read_bytes() == b"old" for name in (
        "computers-en.csv", "computers-fr.csv", "computers.meta.json",
    ))


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_output_file_writes_one_english_csv_by_default(tmp_path: Path) -> None:
    """-o gives the single CSV asked for, in English, and nothing else."""
    target = tmp_path / "pcs.csv"
    result = CliRunner().invoke(app, ["generate", "--example", "computer", "-o",
                                      str(target), "--rows", "7", "--seed", "42"])
    assert result.exit_code == 0, result.output
    assert [path.name for path in tmp_path.iterdir()] == ["pcs.csv"]
    assert len(_read_rows(target)) == 7


def test_output_file_matches_the_english_csv_of_directory_mode(tmp_path: Path) -> None:
    """The same seed gives the same rows whichever destination is used."""
    generate_datasets(build_generate_plan(
        PACKAGE, output_dir=tmp_path / "dir", rows=50, seed=7, locales="en,fr"))
    generate_datasets(build_generate_plan(PACKAGE, output=tmp_path / "one.csv", rows=50, seed=7))
    assert (tmp_path / "one.csv").read_bytes() == (produced(tmp_path / "dir", "computers-en.csv")).read_bytes()


def test_output_file_with_anomaly_profile_writes_errors_and_a_journal(tmp_path: Path) -> None:
    """-o holds the CSV with errors; its folder holds the clean CSV, the journal, the summary."""
    dirty_dir = tmp_path / "dir"
    generate_datasets(build_generate_plan(
        PACKAGE, output_dir=dirty_dir, rows=300, seed=42, anomaly_profile="dirty_realistic"))
    target = tmp_path / "out" / "pcs.csv"
    result = generate_datasets(build_generate_plan(
        PACKAGE, output=target, rows=300, seed=42, anomaly_profile="dirty_realistic"))
    folder = target.with_name("pcs")
    assert sorted(path.name for path in target.parent.iterdir()) == ["pcs", "pcs.csv"]
    assert sorted(path.name for path in folder.iterdir()) == [
        "computers-en.csv", "pcs.changes.csv", "pcs.summary.json"]
    assert result.main_paths == (target,)
    assert target.read_bytes() == (produced(dirty_dir, "computers-en.dirty_realistic.csv")).read_bytes()
    assert (folder / "pcs.changes.csv").read_bytes() == (
        produced(dirty_dir, "computers-en.dirty_realistic.changes.csv")).read_bytes()
    assert result.anomaly_counts["en"] > 0


def test_french_locale_alone_writes_only_the_french_csv(tmp_path: Path) -> None:
    """--locales fr skips the English files and records the locale in the metadata."""
    result = CliRunner().invoke(app, ["generate", "--example", "computer", "-d",
                                      str(tmp_path), "--rows", "5", "--locales", "fr",
                                      "--metadata"])
    assert result.exit_code == 0, result.output
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "computers-fr", "computers-fr.csv"]
    metadata = json.loads((tmp_path / "computers-fr" / "computers.meta.json").read_text(
        encoding="utf-8"))
    assert metadata["request"]["locales"] == ["fr"]
    assert list(metadata["outputs"]) == ["fr"]


def test_locales_with_anomaly_profile_limit_every_artifact_to_that_locale(tmp_path: Path) -> None:
    """Altered CSV, journal and summary exist for the requested locale only."""
    plan = build_generate_plan(PACKAGE, output_dir=tmp_path, rows=100, seed=1,
                               locales="en", anomaly_profile="dirty_realistic")
    assert isinstance(plan, ComputerPlan)
    assert sorted(path.name for path in (artifact.path for artifact in plan.artifacts)) == [
        "computers-en.csv", "computers-en.dirty_realistic.changes.csv",
        "computers-en.dirty_realistic.csv", "computers-en.dirty_realistic.summary.json",
    ]


@pytest.mark.parametrize(("options", "message"), [
    ({"output": "x.csv", "locales": "en,fr"}, "-o writes one locale"),
    ({"output": "x.csv", "locales": "de"}, "locales must be en, fr or en,fr"),
    ({"output_dir": "d", "locales": "en,en"}, "locales must be en, fr or en,fr"),
    ({"output": "x.txt"}, "-o must name a .csv file"),
    ({"output": "x.csv", "output_dir": "d"}, "exactly one destination"),
])
def test_invalid_destination_or_locales_fail_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    options: dict[str, str], message: str,
) -> None:
    """Bad -o, -d and --locales combinations stop with a clear message."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigurationError, match=message):
        build_generate_plan(PACKAGE, rows=5, **options)
    assert list(tmp_path.iterdir()) == []


def test_unknown_profiles_list_the_available_names(tmp_path: Path) -> None:
    """A mistyped profile name tells which names exist."""
    with pytest.raises(ConfigurationError, match="Available: dirty_realistic, dirty_stress"):
        build_generate_plan(PACKAGE, output=tmp_path / "x.csv", anomaly_profile="dirty")
    with pytest.raises(ConfigurationError, match="Available: balanced, consumer"):
        build_generate_plan(PACKAGE, output=tmp_path / "x.csv", generation_profile="home")


def test_generate_help_names_every_computer_anomaly_profile() -> None:
    """The option help stays in step with the profiles the package defines."""
    package = load_generate_package(PACKAGE)
    profiles = package.manifest["anomaly_profiles"]
    assert isinstance(profiles, dict)
    output = CliRunner().invoke(app, ["generate", "--help"], terminal_width=400).output
    for name in profiles:
        assert name in output


def test_progress_reports_rows_then_errors_and_the_result_splits_the_time(tmp_path: Path) -> None:
    """Events end at 100 % for each stage and the timings add up to the total."""
    events: list[GenerateProgress] = []
    result = generate_datasets(
        build_generate_plan(PACKAGE, output=tmp_path / "pcs.csv", rows=400, seed=3,
                            anomaly_profile="dirty_realistic"),
        on_progress=events.append,
    )
    stages = list(dict.fromkeys(event.stage for event in events))
    assert stages == ["Generating rows", "Injecting errors (en)"]
    for stage in stages:
        done = [event.done for event in events if event.stage == stage]
        assert done == sorted(done) and done[0] == 0 and done[-1] == 400
        assert {event.total for event in events if event.stage == stage} == {400}
    elapsed = [event.elapsed_seconds for event in events]
    assert elapsed == sorted(elapsed)
    assert result.seconds > 0
    assert set(result.timings) == {"rows", "errors", "publish"}
    assert sum(result.timings.values()) == pytest.approx(result.seconds)


def test_progress_is_optional_and_a_clean_run_reports_no_error_time(tmp_path: Path) -> None:
    """Without a callback nothing changes; without anomalies the errors phase is empty."""
    result = generate_datasets(build_generate_plan(PACKAGE, output=tmp_path / "pcs.csv", rows=20))
    assert result.timings["errors"] == 0.0
    assert result.seconds >= result.timings["rows"]


def test_other_packages_report_rows_written_per_file_and_only_the_total_time(tmp_path: Path) -> None:
    """CRM reports the rows of the file it writes; its result has no phase split."""
    events: list[GenerateProgress] = []
    result = generate_datasets(
        build_generate_plan(example="crm", output=tmp_path / "crm.csv", rows=30),
        on_progress=events.append,
    )
    steps = [(event.stage, event.done, event.total) for event in events]
    assert steps[0] == ("Writing crm.csv", 0, 30)
    assert steps[-1] == ("Writing crm.csv", 30, 30)
    assert [done for _, done, _ in steps] == sorted(done for _, done, _ in steps)
    assert result.seconds > 0 and result.timings == {}


def test_cli_prints_a_timing_report_and_no_progress_line_outside_a_terminal(tmp_path: Path) -> None:
    """The report always closes the run; the rewritten line needs a terminal."""
    result = CliRunner().invoke(app, ["generate", "--example", "computer", "-o",
                                      str(tmp_path / "pcs.csv"), "--rows", "300",
                                      "--anomaly-profile", "dirty_realistic"])
    assert result.exit_code == 0, result.output
    assert "\r" not in result.output and "Generating rows" not in result.output
    last = result.output.strip().splitlines()[-1]
    assert re.fullmatch(r"300 rows in [\d.]+s \([\d,]+ rows/s\), [\d,]+ cells changed(: .*)?", last)


def test_progress_printer_rewrites_one_line_per_stage_with_time_left(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A stage shows its count, then its time left, and ends with its duration."""
    printer = GenerateProgressPrinter(enabled=True)
    for done, elapsed in ((0, 0.0), (250, 2.0), (1000, 8.0)):
        printer(GenerateProgress("Generating rows", done, 1000, elapsed))
    err = capsys.readouterr().err
    assert "Generating rows 250/1,000 (25%) - 2.0s, about 6.0s left" in err
    # The last line is padded with spaces to wipe the longer line it replaces.
    assert err.rstrip().endswith("Generating rows 1,000/1,000 (100%) - 8.0s")
    silent = GenerateProgressPrinter(enabled=False)
    silent(GenerateProgress("Generating rows", 5, 10, 1.0))
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize(("seconds", "text"), [
    (0.04, "0.0s"), (9.46, "9.5s"), (59.9, "59.9s"), (60.0, "1m 00s"),
    (125.0, "2m 05s"), (3725.0, "1h 02m"),
])
def test_durations_are_written_for_people(seconds: float, text: str) -> None:
    assert format_duration(seconds) == text


def test_timing_report_names_the_phases_that_took_time() -> None:
    """Rows, total, rate, changed cells and the split, leaving out phases under 50 ms."""
    result = GenerateResult(
        (), {"computers": 30000}, {"en": 8506}, seconds=31.4,
        timings={"rows": 22.1, "errors": 8.9, "publish": 0.4},
    )
    assert timing_report(result) == (
        "30,000 rows in 31.4s (955 rows/s), 8,506 cells changed: "
        "generating rows 22.1s, injecting errors 8.9s, writing files 0.4s")
    brief = GenerateResult((), {"computers": 10}, {}, seconds=0.2,
                           timings={"rows": 0.19, "errors": 0.0, "publish": 0.01})
    assert timing_report(brief) == "10 rows in 0.2s (50 rows/s)"


def test_several_anomaly_profiles_share_one_clean_csv_and_match_single_runs(tmp_path: Path) -> None:
    """Each profile gives the files a run of its own would, from one generation."""
    events: list[GenerateProgress] = []
    result = generate_datasets(
        build_generate_plan(PACKAGE, output_dir=tmp_path / "both", rows=600, seed=5, locales="en",
                            anomaly_profile="dirty_realistic,dirty_stress"),
        on_progress=events.append,
    )
    both = tmp_path / "both"
    assert sorted(path.relative_to(both).as_posix() for path in both.rglob("*")) == [
        "computers-en.dirty_realistic", "computers-en.dirty_realistic.csv",
        "computers-en.dirty_realistic/computers-en.csv",
        "computers-en.dirty_realistic/computers-en.dirty_realistic.changes.csv",
        "computers-en.dirty_realistic/computers-en.dirty_realistic.summary.json",
        "computers-en.dirty_stress", "computers-en.dirty_stress.csv",
        "computers-en.dirty_stress/computers-en.csv",
        "computers-en.dirty_stress/computers-en.dirty_stress.changes.csv",
        "computers-en.dirty_stress/computers-en.dirty_stress.summary.json",
    ]
    for profile in ("dirty_realistic", "dirty_stress"):
        generate_datasets(build_generate_plan(
            PACKAGE, output_dir=tmp_path / profile, rows=600, seed=5, locales="en",
            anomaly_profile=profile))
        for name in (f"computers-en.{profile}.csv", f"computers-en.{profile}.changes.csv",
                     f"computers-en.{profile}.summary.json", "computers-en.csv"):
            assert (both / f"computers-en.{profile}" / name if name != f"computers-en.{profile}.csv"
                    else both / name).read_bytes() == produced(tmp_path / profile, name).read_bytes()
    assert set(result.anomaly_counts) == {"en/dirty_realistic", "en/dirty_stress"}
    assert {event.stage for event in events if event.stage.startswith("Injecting")} == {
        "Injecting errors (en, dirty_realistic)", "Injecting errors (en, dirty_stress)"}
    for profile in ("dirty_realistic", "dirty_stress"):
        summary = json.loads((both / f"computers-en.{profile}"
                              / f"computers-en.{profile}.summary.json").read_text(encoding="utf-8"))
        assert summary["metadata"]["request"]["anomaly_profile"] == profile


def test_a_request_may_list_several_anomaly_profiles(tmp_path: Path) -> None:
    """The request file takes a list as well as a comma separated name."""
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 300, "locales": ["en"],
                                   "anomaly_profile": ["dirty_realistic", "unit_variants"]}),
                       encoding="utf-8")
    plan = build_generate_plan(PACKAGE, output_dir=tmp_path / "out", request=request)
    assert isinstance(plan, ComputerPlan)
    assert plan.anomaly_profiles == ("dirty_realistic", "unit_variants")
    assert plan.anomaly_profile == "dirty_realistic"
    assert len(plan.artifacts) == 2 + 2 * 3


@pytest.mark.parametrize(("options", "message"), [
    ({"output": "x.csv", "anomaly_profile": "dirty_realistic,dirty_stress"}, "-o writes one file"),
    ({"output_dir": "d", "anomaly_profile": "dirty_realistic,dirty_realistic"}, "each profile once"),
    ({"output_dir": "d", "anomaly_profile": "dirty_realistic,"}, "no empty name"),
    ({"output_dir": "d", "anomaly_profile": "dirty_realistic,nope"}, "Unknown anomaly profile: nope"),
])
def test_invalid_lists_of_anomaly_profiles_fail_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, options: dict[str, str], message: str,
) -> None:
    """A bad list stops with a clear message and writes nothing."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigurationError, match=message):
        build_generate_plan(PACKAGE, rows=50, **options)
    assert list(tmp_path.iterdir()) == []


def test_timing_report_counts_profiles_when_several_were_applied() -> None:
    """Changed cells are totalled, with the number of profiles."""
    result = GenerateResult((), {"computers": 100}, {"en/dirty_realistic": 10, "en/dirty_stress": 90},
                            seconds=1.0)
    assert timing_report(result) == "100 rows in 1.0s (100 rows/s), 100 cells changed in 2 profiles"


def test_new_products_often_have_no_reviews_and_reviews_grow_with_age(tmp_path: Path) -> None:
    """A product under a year old is often unrated; an older one almost never is."""
    from datetime import date
    output = tmp_path / "pcs.csv"
    generate_datasets(build_generate_plan(PACKAGE, output=output, rows=6000, seed=5, locales="en"))
    with output.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))

    def age(row: dict[str, str]) -> int:
        return (date(2026, 9, 30) - date.fromisoformat(row["release_date"])).days

    new = [row for row in rows if age(row) < 365]
    old = [row for row in rows if age(row) >= 365]
    assert sum(not row["rating"] for row in new) / len(new) > 0.2
    assert sum(not row["rating"] for row in old) / len(old) < 0.02
    assert all(int(row["review_count"]) <= age(row) // 2 for row in rows)
    assert all((row["rating"] == "") == (row["review_count"] == "0") for row in rows)


def test_rule_breaks_logs_each_broken_rule_with_its_class(tmp_path: Path) -> None:
    from collections import Counter
    generate_datasets(build_generate_plan(
        PACKAGE, output_dir=tmp_path, rows=20000, seed=5, locales="en", anomaly_profile="rule_breaks",
    ))
    with (produced(tmp_path, "computers-en.rule_breaks.changes.csv")).open(encoding="utf-8", newline="") as stream:
        changes = list(csv.DictReader(stream))
    classes = Counter(change["class"] for change in changes)
    assert set(classes) == {
        "current_above_list", "threads_below_cores", "vram_vs_gpu_type", "stock_status_vs_quantity",
        "release_after_as_of", "rating_without_reviews", "display_without_size",
    }
    with (produced(tmp_path, "computers-en.rule_breaks.csv")).open(encoding="utf-8", newline="") as stream:
        dirty = list(csv.DictReader(stream))
    # row_number counts the header as line 1.
    swapped = {int(change["row_number"]) - 2 for change in changes if change["class"] == "current_above_list"}
    assert swapped and all(float(dirty[index]["current_price"]) > float(dirty[index]["list_price"])
                           for index in swapped)
