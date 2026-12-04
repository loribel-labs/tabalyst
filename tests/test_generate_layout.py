# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The layout of Generate outputs: main files at the top, the rest in a folder beside them.

These tests follow the validation matrix of the output layout (SRS generate-simple 22):
one test per row, plus the checks on metadata, references, collisions and cleanup.
"""

from __future__ import annotations

import hashlib
import json
from importlib.resources import files
from pathlib import Path

import pytest
from generate_package_fixture import write_columns_package
from typer.testing import CliRunner

from tabalyst.cli.app import app
from tabalyst.errors import ConfigurationError, InputError, ReportError
from tabalyst.generate_layout import folder_beside, is_owned_metadata
from tabalyst.generate_service import build_generate_plan, generate_datasets

EXAMPLES = Path(str(files("tabalyst").joinpath("generate_examples")))

TWO_DATASETS = """\
id: shop
defaults: {seed: 3}
datasets:
  - id: people
    rows: 40
    columns:
      - {name: id, type: string, generate: {kind: sequence, prefix: P, width: 4}}
      - {name: city, type: string, generate: {kind: choice, weights: {Paris: 1, Rome: 1}}}
  - id: shops
    rows: 30
    columns:
      - {name: id, type: string, generate: {kind: sequence, prefix: S, width: 4}}
anomaly_profiles:
  - id: dirty
    targets: [people]
    operations:
      - {kind: set_missing, column: city, rate: 0.2}
"""

ONE_DATASET = """\
id: people_only
defaults: {seed: 3}
datasets:
  - id: people
    rows: 40
    columns:
      - {name: id, type: string, generate: {kind: sequence, prefix: P, width: 4}}
      - {name: city, type: string, generate: {kind: choice, weights: {Paris: 1, Rome: 1}}}
anomaly_profiles:
  - id: dirty
    targets: [people]
    operations:
      - {kind: set_missing, column: city, rate: 0.2}
"""


def tree(root: Path) -> set[str]:
    """Every file and folder under ``root``, as POSIX paths relative to it."""
    found: set[str] = set()
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        found.add(name + "/" if path.is_dir() else name)
    return found


def run(source: str | Path, out: Path, **options: object) -> None:
    """Plan and generate an example (by name) or a package (by path) into ``out``."""
    if isinstance(source, str):
        options["example"] = source
        source = None  # type: ignore[assignment]
    if "output" not in options:
        options["output_dir"] = out
    generate_datasets(build_generate_plan(source, **options))  # type: ignore[arg-type]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


# --- Simple generations (SRS 5) ---


@pytest.mark.parametrize(("example", "name"), [
    ("crm", "crm-contacts.csv"),
    ("ecommerce", "ecommerce-orders.csv"),
])
def test_simple_generation_writes_the_main_csv_only(example: str, name: str,
                                                     tmp_path: Path) -> None:
    run(example, tmp_path / "out", rows=60, seed=1)
    assert tree(tmp_path / "out") == {name}


def test_simple_computer_writes_one_main_csv_per_locale_and_nothing_else(tmp_path: Path) -> None:
    run("computer", tmp_path / "out", rows=20, seed=42, locales="en,fr")
    assert tree(tmp_path / "out") == {"computers-en.csv", "computers-fr.csv"}


def test_simple_insurance_puts_the_branches_and_its_metadata_beside_the_combined_file(
        tmp_path: Path) -> None:
    run("insurance", tmp_path / "out", rows=120, locales="en")
    assert tree(tmp_path / "out") == {
        "insurance-combined.csv", "insurance-combined/",
        "insurance-combined/insurance-main.csv", "insurance-combined/insurance-ontario.csv",
        "insurance-combined/insurance-quebec.csv",
        "insurance-combined/insurance-combined.meta.json",
    }
    meta = read_json(tmp_path / "out" / "insurance-combined" / "insurance-combined.meta.json")
    assert meta["format"] == "tabalyst.generate.metadata"
    assert meta["package_id"] == "insurance"
    assert meta["request"]["locale"] == "en"  # type: ignore[index]


def test_simple_generation_with_metadata_adds_a_folder_with_the_metadata_file(
        tmp_path: Path) -> None:
    run("computer", tmp_path / "out", rows=20, seed=42, locales="fr", metadata=True)
    assert tree(tmp_path / "out") == {"computers-fr.csv", "computers-fr/",
                                      "computers-fr/computers.meta.json"}
    meta = read_json(tmp_path / "out" / "computers-fr" / "computers.meta.json")
    assert meta["format"] == "tabalyst.generate.computer.metadata"
    assert meta["request"]["locales"] == ["fr"]  # type: ignore[index]
    assert "anomalies" not in meta


def test_declarative_simple_generation_with_metadata_writes_a_dataset_metadata_file(
        tmp_path: Path) -> None:
    run("crm", tmp_path / "out", rows=60, metadata=True)
    assert tree(tmp_path / "out") == {"crm-contacts.csv", "crm-contacts/",
                                      "crm-contacts/crm-contacts.meta.json"}
    meta = read_json(tmp_path / "out" / "crm-contacts" / "crm-contacts.meta.json")
    assert meta["request"]["rows"] == {"crm-contacts": 60}  # type: ignore[index]
    assert "resource_sha256" in meta and "engine_version" in meta
    # Options without meaning for CRM are not recorded (SRS 13).
    assert not {"locale", "output_profile", "row_order"} & set(meta["request"])  # type: ignore[arg-type]


def test_simple_generation_without_metadata_writes_no_metadata_file(tmp_path: Path) -> None:
    run("insurance", tmp_path / "out", rows=120, locales="en", metadata=False)
    assert "insurance-combined/insurance-combined.meta.json" not in tree(tmp_path / "out")
    assert "insurance-combined/insurance-main.csv" in tree(tmp_path / "out")


# --- Anomalies, locales, profiles (SRS 6 to 8) ---


def test_anomalies_make_the_altered_file_main_and_embed_the_metadata_in_the_summary(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", out, rows=30, seed=42, locales="fr", anomaly_profile="dirty_realistic")
    assert tree(out) == {
        "computers-fr.dirty_realistic.csv", "computers-fr.dirty_realistic/",
        "computers-fr.dirty_realistic/computers-fr.csv",
        "computers-fr.dirty_realistic/computers-fr.dirty_realistic.changes.csv",
        "computers-fr.dirty_realistic/computers-fr.dirty_realistic.summary.json",
    }
    summary = read_json(out / "computers-fr.dirty_realistic"
                        / "computers-fr.dirty_realistic.summary.json")
    metadata = summary["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["request"]["anomaly_profile"] == "dirty_realistic"
    assert "resource_sha256" in metadata
    # What the summary states already is not repeated in its metadata.
    assert "package_version" not in metadata and "format" not in metadata


def test_anomalies_without_metadata_keep_every_supplementary_file(tmp_path: Path) -> None:
    on, off = tmp_path / "on", tmp_path / "off"
    run("computer", on, rows=30, seed=42, locales="fr", anomaly_profile="dirty_realistic")
    run("computer", off, rows=30, seed=42, locales="fr", anomaly_profile="dirty_realistic",
        metadata=False)
    assert tree(on) == tree(off)
    folder = "computers-fr.dirty_realistic"
    summary = read_json(off / folder / f"{folder}.summary.json")
    assert "metadata" not in summary
    # The metadata changes no data byte (SRS 19).
    for name in (f"{folder}.csv", f"{folder}/computers-fr.csv", f"{folder}/{folder}.changes.csv"):
        assert digest(on / name) == digest(off / name)


def test_locales_and_profiles_make_independent_sets_with_identical_originals(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", out, rows=30, seed=42, locales="en,fr",
        anomaly_profile="dirty_realistic,dirty_stress")
    expected: set[str] = set()
    for locale in ("en", "fr"):
        for profile in ("dirty_realistic", "dirty_stress"):
            stem = f"computers-{locale}.{profile}"
            expected |= {f"{stem}.csv", f"{stem}/", f"{stem}/computers-{locale}.csv",
                         f"{stem}/{stem}.changes.csv", f"{stem}/{stem}.summary.json"}
    assert tree(out) == expected
    for locale in ("en", "fr"):
        assert (digest(out / f"computers-{locale}.dirty_realistic" / f"computers-{locale}.csv")
                == digest(out / f"computers-{locale}.dirty_stress" / f"computers-{locale}.csv"))
    # The original of a set is the clean file of a simple run with the same parameters.
    run("computer", tmp_path / "clean", rows=30, seed=42, locales="fr")
    assert (digest(tmp_path / "clean" / "computers-fr.csv")
            == digest(out / "computers-fr.dirty_stress" / "computers-fr.csv"))


def test_declarative_profiles_copy_the_original_and_its_branches_into_each_set(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("insurance", out, rows=3000, locales="en",
        anomaly_profile="dirty_realistic,dirty_stress")
    for profile in ("dirty_realistic", "dirty_stress"):
        stem = f"insurance-combined.{profile}"
        assert {f"{stem}/insurance-combined.csv", f"{stem}/insurance-main.csv",
                f"{stem}/insurance-ontario.csv", f"{stem}/insurance-quebec.csv",
                f"{stem}/{stem}.changes.csv", f"{stem}/{stem}.summary.json"} <= tree(out)
    assert {path for path in tree(out) if "/" not in path.rstrip("/")} == {
        "insurance-combined.dirty_realistic.csv", "insurance-combined.dirty_realistic/",
        "insurance-combined.dirty_stress.csv", "insurance-combined.dirty_stress/"}
    for name in ("insurance-combined.csv", "insurance-main.csv"):
        assert (digest(out / "insurance-combined.dirty_realistic" / name)
                == digest(out / "insurance-combined.dirty_stress" / name))


def test_insurance_locales_keep_their_sets_apart(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("insurance", out, rows=300, locales="en,fr", anomaly_profile="dirty_realistic")
    top = {path for path in tree(out) if "/" not in path.rstrip("/")}
    assert top == {"insurance-combined-en.dirty_realistic.csv",
                   "insurance-combined-en.dirty_realistic/",
                   "insurance-combined-fr.dirty_realistic.csv",
                   "insurance-combined-fr.dirty_realistic/"}
    assert ("insurance-combined-fr.dirty_realistic/insurance-main-fr.csv" in tree(out))


def test_insurance_ground_truth_files_go_to_the_set_with_valid_relative_references(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("insurance", out, rows=10000, seed=42, anomaly_profile="ml_fraud_imbalanced")
    stem = "insurance-combined.ml_fraud_imbalanced"
    folder = out / stem
    assert {path for path in tree(out) if "/" not in path.rstrip("/")} == {f"{stem}.csv",
                                                                         f"{stem}/"}
    for suffix in ("truth.csv", "rules.json", "metrics.json", "manifest.json",
                   "ml_labels.csv", "splits.csv", "latent.csv", "changes.csv", "summary.json"):
        assert (folder / f"{stem}.{suffix}").is_file(), suffix
    manifest = read_json(folder / f"{stem}.manifest.json")
    assert manifest["format_revision"] == 2
    entries = manifest["files"]
    assert isinstance(entries, list)
    for entry in entries:
        target = folder / entry["path"]
        assert target.is_file(), entry["path"]
        assert digest(target) == entry["sha256"]
    assert any(entry["path"] == f"../{stem}.csv" for entry in entries)
    # The manifest hosts the metadata, so the summary does not repeat it (SRS 13).
    assert "metadata" in manifest
    assert "metadata" not in read_json(folder / f"{stem}.summary.json")
    assert not any(path.endswith(".meta.json") for path in tree(out))


def test_relational_tables_stay_at_the_top_and_their_truth_in_one_folder_per_locale(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("insurance", out, rows=200, locales="en,fr", relational=True)
    top = {path for path in tree(out) if "/" not in path.rstrip("/")}
    assert top == {"customers.csv", "contracts.csv", "claims.csv", "payments.csv",
                   "clients.csv", "contrats.csv", "reclamations.csv", "paiements.csv",
                   "insurance-relational-en/", "insurance-relational-fr/"}
    manifest = read_json(out / "insurance-relational-fr" / "clients.manifest.json")
    entries = manifest["files"]
    assert isinstance(entries, list)
    assert {entry["path"] for entry in entries} >= {"../clients.csv", "clients.truth.csv"}
    for entry in entries:
        assert digest(out / "insurance-relational-fr" / entry["path"]) == entry["sha256"]


def test_relational_with_one_locale_uses_one_shared_folder(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("insurance", out, rows=200, locales="en", relational=True)
    assert "insurance-relational/customers.truth.csv" in tree(out)
    assert "customers.csv" in tree(out)


# --- Packages of the user (SRS 11) ---


def test_package_with_two_datasets_lays_out_each_dataset_by_its_role(tmp_path: Path) -> None:
    package = write_columns_package(tmp_path, TWO_DATASETS)
    out = tmp_path / "out"
    run(package, out, anomaly_profile="dirty")
    assert tree(out) == {
        "shops.csv", "people.dirty.csv", "people.dirty/", "people.dirty/people.csv",
        "people.dirty/people.dirty.changes.csv", "people.dirty/people.dirty.summary.json",
    }


def test_package_with_two_datasets_and_metadata_gives_each_dataset_its_metadata(
        tmp_path: Path) -> None:
    package = write_columns_package(tmp_path, TWO_DATASETS)
    out = tmp_path / "out"
    run(package, out, metadata=True)
    assert tree(out) == {"people.csv", "people/", "people/people.meta.json",
                         "shops.csv", "shops/", "shops/shops.meta.json"}


# --- -o (SRS 14) ---


def test_output_file_keeps_its_name_and_writes_nothing_else(tmp_path: Path) -> None:
    run("computer", tmp_path, output=tmp_path / "out" / "pcs.csv", rows=20, locales="fr")
    assert tree(tmp_path / "out") == {"pcs.csv"}


def test_output_file_with_metadata_names_its_folder_after_the_file(tmp_path: Path) -> None:
    run("computer", tmp_path, output=tmp_path / "out" / "pcs.csv", rows=20, locales="fr",
        metadata=True)
    assert tree(tmp_path / "out") == {"pcs.csv", "pcs/", "pcs/computers.meta.json"}


def test_output_file_with_anomalies_writes_every_supplementary_file(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", tmp_path, output=out / "pcs.csv", rows=30, seed=42, locales="fr",
        anomaly_profile="dirty_realistic")
    assert tree(out) == {"pcs.csv", "pcs/", "pcs/computers-fr.csv", "pcs/pcs.changes.csv",
                         "pcs/pcs.summary.json"}
    run("computer", tmp_path / "d", rows=30, seed=42, locales="fr",
        anomaly_profile="dirty_realistic")
    stem = "computers-fr.dirty_realistic"
    assert digest(out / "pcs.csv") == digest(tmp_path / "d" / f"{stem}.csv")
    assert digest(out / "pcs" / "computers-fr.csv") == digest(tmp_path / "d" / stem / "computers-fr.csv")


def test_output_file_accepts_one_profile_for_a_package_with_one_dataset(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("crm", tmp_path, output=out / "contacts.csv", rows=200, anomaly_profile="dirty_realistic")
    assert tree(out) == {"contacts.csv", "contacts/", "contacts/crm-contacts.csv",
                         "contacts/contacts.changes.csv", "contacts/contacts.summary.json"}


def test_output_file_with_spaces_and_several_dots_drops_only_the_csv_suffix(
        tmp_path: Path) -> None:
    out = tmp_path / "my data"
    package = write_columns_package(tmp_path, ONE_DATASET)
    run(package, tmp_path, output=out / "people.v2.final.csv", anomaly_profile="dirty")
    assert tree(out) == {"people.v2.final.csv", "people.v2.final/",
                         "people.v2.final/people.csv",
                         "people.v2.final/people.v2.final.changes.csv",
                         "people.v2.final/people.v2.final.summary.json"}
    assert folder_beside(Path("a.b.c.csv")) == Path("a.b.c")


@pytest.mark.parametrize(("options", "message"), [
    ({"example": "insurance"}, "one dataset"),
    ({"example": "computer", "anomaly_profile": "dirty_realistic,dirty_stress",
      "locales": "fr"}, "one anomaly profile"),
    ({"example": "insurance", "relational": True}, "use -d"),
])
def test_output_file_keeps_refusing_runs_without_one_main_file(
        options: dict[str, object], message: str, tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match=message):
        build_generate_plan(output=tmp_path / "x.csv", **options)  # type: ignore[arg-type]
    assert not (tmp_path / "x.csv").exists()


# --- Collisions, force and cleanup (SRS 16) ---


def test_existing_supplementary_file_is_refused_before_any_write(tmp_path: Path) -> None:
    out = tmp_path / "out"
    folder = out / "computers-fr.dirty_realistic"
    folder.mkdir(parents=True)
    (folder / "computers-fr.csv").write_text("mine\n", encoding="utf-8")
    with pytest.raises(ReportError, match="already exists"):
        run("computer", out, rows=20, locales="fr", anomaly_profile="dirty_realistic")
    assert tree(out) == {"computers-fr.dirty_realistic/",
                         "computers-fr.dirty_realistic/computers-fr.csv"}


def test_folder_path_held_by_a_file_is_refused_before_any_write(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "computers-fr.dirty_realistic").write_text("mine\n", encoding="utf-8")
    with pytest.raises(InputError, match="folder path is a file"):
        build_generate_plan(example="computer", output_dir=out, rows=20, locales="fr",
                            anomaly_profile="dirty_realistic", force=True)
    assert tree(out) == {"computers-fr.dirty_realistic"}


def test_force_replaces_the_files_of_the_same_run(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", out, rows=20, seed=1, locales="fr", anomaly_profile="dirty_realistic")
    first = digest(out / "computers-fr.dirty_realistic.csv")
    run("computer", out, rows=20, seed=2, locales="fr", anomaly_profile="dirty_realistic",
        force=True)
    assert digest(out / "computers-fr.dirty_realistic.csv") != first
    assert len(tree(out)) == 5


def test_no_metadata_with_force_removes_the_earlier_metadata_and_its_empty_folder(
        tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", out, rows=20, locales="fr", metadata=True)
    assert "computers-fr/computers.meta.json" in tree(out)
    plan = build_generate_plan(example="computer", output_dir=out, rows=20, locales="fr",
                               metadata=False, force=True)
    assert plan.obsolete == (out / "computers-fr" / "computers.meta.json",)
    result = generate_datasets(plan)
    assert result.removed == (out / "computers-fr" / "computers.meta.json",)
    assert tree(out) == {"computers-fr.csv"}


def test_cleanup_keeps_the_files_of_the_user_and_their_folder(tmp_path: Path) -> None:
    out = tmp_path / "out"
    run("computer", out, rows=20, locales="fr", metadata=True)
    (out / "computers-fr" / "notes.txt").write_text("mine\n", encoding="utf-8")
    (out / "computers-fr" / "report").mkdir()
    run("computer", out, rows=20, locales="fr", force=True)
    assert tree(out) == {"computers-fr.csv", "computers-fr/", "computers-fr/notes.txt",
                         "computers-fr/report/"}


def test_cleanup_keeps_a_metadata_file_it_cannot_prove_is_its_own(tmp_path: Path) -> None:
    out = tmp_path / "out"
    folder = out / "computers-fr"
    folder.mkdir(parents=True)
    foreign = {"format": "tabalyst.generate.computer.metadata", "package_id": "another"}
    (folder / "computers.meta.json").write_text(json.dumps(foreign), encoding="utf-8")
    run("computer", out, rows=20, locales="fr", force=True)
    assert (folder / "computers.meta.json").is_file()
    (folder / "computers.meta.json").write_text("not json", encoding="utf-8")
    assert not is_owned_metadata(folder / "computers.meta.json", "mini_computer")


def test_earlier_flat_layout_files_are_left_where_they_are(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    old = out / "computers.meta.json"
    old.write_text(json.dumps({"format": "tabalyst.generate.computer.metadata",
                               "package_id": "mini_computer"}), encoding="utf-8")
    run("computer", out, rows=20, locales="fr", force=True)
    assert old.is_file()


def test_failed_generation_leaves_no_file_and_no_empty_folder(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import tabalyst.generate_anomalies as anomalies

    def broken(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("disk full")

    monkeypatch.setattr(anomalies, "inject_anomalies", broken)
    out = tmp_path / "out"
    with pytest.raises(ReportError, match="disk full"):
        run("crm", out, rows=60, anomaly_profile="dirty_realistic")
    assert not out.exists() or tree(out) == set()


# --- Commands without generation, CLI and requests (SRS 12, 21) ---


@pytest.mark.parametrize("arguments", [
    ["--example", "computer", "--validate-only", "--metadata"],
    ["--example", "insurance", "--list-profiles"],
])
def test_commands_without_generation_create_nothing(arguments: list[str], tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["generate", *arguments])
    assert result.exit_code == 0, result.output
    assert tree(tmp_path) == set()


def test_metadata_and_no_metadata_cannot_be_combined(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["generate", "--example", "crm", "--rows", "10", "-d",
                                      str(tmp_path / "out"), "--metadata", "--no-metadata"])
    assert result.exit_code != 0
    assert "cannot be combined" in result.output
    assert not (tmp_path / "out").exists()


def test_command_line_and_python_api_write_the_same_layout(tmp_path: Path) -> None:
    run("computer", tmp_path / "api", rows=20, seed=42, locales="fr",
        anomaly_profile="dirty_realistic")
    result = CliRunner().invoke(app, [
        "generate", "--example", "computer", "--rows", "20", "--seed", "42", "--locales",
        "fr", "--anomaly-profile", "dirty_realistic", "-d", str(tmp_path / "cli")])
    assert result.exit_code == 0, result.output
    assert tree(tmp_path / "api") == tree(tmp_path / "cli")
    assert f"Created: {tmp_path / 'cli' / 'computers-fr.dirty_realistic.csv'}" in result.output
    assert "Other files:" in result.output and "(3 files)" in result.output


@pytest.mark.parametrize(("value", "flag", "written"), [
    (True, None, True),
    (False, None, False),
    (None, None, False),
    (False, "--metadata", True),
    (True, "--no-metadata", False),
])
def test_request_metadata_has_three_states_and_the_command_line_wins(
        value: bool | None, flag: str | None, written: bool, tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 10, "seed": 4, "locales": ["fr"],
                                   "metadata": value}), encoding="utf-8")
    out = tmp_path / "out"
    arguments = ["generate", str(EXAMPLES / "computer"), "--request", str(request),
                 "-d", str(out)]
    result = CliRunner().invoke(app, arguments + ([flag] if flag else []))
    assert result.exit_code == 0, result.output
    assert ("computers-fr/computers.meta.json" in tree(out)) is written


def test_request_refuses_a_metadata_value_that_is_not_a_boolean(tmp_path: Path) -> None:
    request = tmp_path / "request.json"
    request.write_text(json.dumps({"rows": 10, "metadata": "yes"}), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="metadata must be true, false or null"):
        build_generate_plan(EXAMPLES / "computer", request=request, output_dir=tmp_path / "o")


def test_api_refuses_a_metadata_value_that_is_not_a_boolean(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="metadata must be True, False or None"):
        build_generate_plan(example="crm", output_dir=tmp_path, metadata="yes")  # type: ignore[arg-type]


def test_result_names_the_main_files_and_the_folders(tmp_path: Path) -> None:
    plan = build_generate_plan(example="computer", output_dir=tmp_path, rows=20, locales="fr",
                               anomaly_profile="dirty_realistic")
    result = generate_datasets(plan)
    assert result.main_paths == (tmp_path / "computers-fr.dirty_realistic.csv",)
    folder = tmp_path / "computers-fr.dirty_realistic"
    assert set(result.folders) == {folder}
    assert all(path.is_file() for path in result.paths)
    assert {artifact.role for artifact in result.artifacts} == {
        "main", "original", "changes", "summary"}
