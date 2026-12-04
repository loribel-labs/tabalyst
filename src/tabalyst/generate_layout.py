# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Where Generate puts each file: main data at the top, the rest in a folder beside it.

Every generator plans its files by name and role; this module alone decides their
folders, whether the run's metadata is written and which document holds it, so the
layout is the same for every package, for ``-o`` and ``-d``, and for the CLI and the API.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from tabalyst.errors import InputError

# The roles of a planned file (contract generate layout, SRS 11).
MAIN: Final = "main"
ORIGINAL: Final = "original"
SUPPLEMENTARY: Final = "supplementary"
CHANGES: Final = "changes"
SUMMARY: Final = "summary"
TRUTH: Final = "truth"
MANIFEST: Final = "manifest"
METADATA: Final = "metadata"
ROLES: Final = frozenset({MAIN, ORIGINAL, SUPPLEMENTARY, CHANGES, SUMMARY, TRUTH, MANIFEST,
                          METADATA})

# The formats of the metadata documents Generate writes on its own; a file of another
# format, or of another package, is never taken for one of ours (SRS 16.3).
METADATA_FORMATS: Final = frozenset({"tabalyst.generate.metadata",
                                     "tabalyst.generate.computer.metadata"})
# Members of a metadata document a host states already under its own name: embedding
# them again would only duplicate the host (SRS 13).
_HOST_EQUIVALENTS: Final = {"package_id": "definition_id", "engine_version": "tabalyst_version",
                            "package_version": "package_version"}


@dataclass(frozen=True)
class OutputSet:
    """One independent dataset: its main files and the folder of everything else.

    ``folder`` is ``<main file name without .csv>/`` beside the main file, or a name the
    generator gives when several main files share one folder (the relational tables).
    ``metadata_name``, ``dataset_id`` and ``locale`` describe the metadata file the set
    gets when no summary or manifest of its own can hold the metadata.
    """

    key: str
    root: Path
    folder: Path
    metadata_name: str
    dataset_id: str
    locale: str | None = None
    profile: str | None = None


@dataclass(frozen=True)
class Draft:
    """A planned file before it has a folder: its name, role and set."""

    dataset_id: str
    kind: str
    name: str
    role: str
    group: str
    profile: str | None = None
    locale: str | None = None


def folder_beside(main: Path) -> Path:
    """The folder of a main file's supplementary files: its name without the final ``.csv``.

    Only the last suffix goes, so ``dataset.profile.csv`` gives ``dataset.profile/``.
    """
    return main.with_name(main.stem)


def metadata_wanted(requested: bool | None, has_supplementary: bool) -> bool:
    """Whether a set writes its metadata: as asked, or when it has a folder anyway (SRS 12.2).

    The metadata file itself never counts as a supplementary file here, or every set would
    need one.
    """
    return has_supplementary if requested is None else requested


def embedded_metadata(metadata: dict[str, object], host: dict[str, object]) -> dict[str, object]:
    """The members of a metadata document a summary or a manifest holds as its ``metadata``.

    The format members name the standalone document only, and a member the host already
    states under its own name (the package, the version of Tabalyst) is left out.
    """
    block: dict[str, object] = {}
    for key, value in metadata.items():
        if key in {"format", "format_version"}:
            continue
        equivalent = _HOST_EQUIVALENTS.get(key)
        if equivalent is not None and host.get(equivalent) == value:
            continue
        block[key] = value
    return block


@dataclass(frozen=True)
class Layout:
    """The final place of every planned file and what publishing it leaves behind."""

    placed: tuple[tuple[Draft, Path, bool], ...]
    folders: tuple[Path, ...]
    obsolete: tuple[Path, ...]


def arrange(sets: dict[str, OutputSet], drafts: list[Draft], metadata: bool | None,
            *, force: bool, package_id: str) -> Layout:
    """Give every draft its path, add the metadata files, and find stale ones.

    Returns, in the order of ``drafts`` and then the metadata files, each draft with its
    path and whether it carries the metadata of its set. A manifest carries it before a
    summary (SRS 13); a set with neither gets a metadata file of its own.

    Raises InputError when a folder to create is an existing file.
    """
    placed: list[tuple[Draft, Path, bool]] = []
    hosts: dict[str, str] = {}
    members: dict[str, list[Draft]] = {}
    for draft in drafts:
        members.setdefault(draft.group, []).append(draft)
    extra: list[Draft] = []
    wanted: dict[str, bool] = {}
    for key, output in sets.items():
        found = members.get(key, [])
        wanted[key] = metadata_wanted(metadata, any(d.role != MAIN for d in found))
        if not wanted[key]:
            continue
        roles = {draft.role for draft in found}
        if MANIFEST in roles:
            hosts[key] = MANIFEST
        elif SUMMARY in roles:
            hosts[key] = SUMMARY
        else:
            extra.append(Draft(output.dataset_id, f"{output.locale}_metadata"
                               if output.locale else "metadata", output.metadata_name,
                               METADATA, key, output.profile, output.locale))
    folders: list[Path] = []
    for draft in [*drafts, *extra]:
        output = sets[draft.group]
        if draft.role == MAIN:
            path = output.root / draft.name
        else:
            path = output.folder / draft.name
            if output.folder not in folders:
                folders.append(output.folder)
        placed.append((draft, path, draft.role in {METADATA, hosts.get(draft.group, "")}))
    for folder in folders:
        if folder.exists() and not folder.is_dir():
            raise InputError(f"Generate folder path is a file: {folder}")
    obsolete: list[Path] = []
    if force:
        planned = {os.path.normcase(str(path.resolve())) for _, path, _ in placed}
        for key, output in sets.items():
            stale = output.folder / output.metadata_name
            if (os.path.normcase(str(stale.resolve())) not in planned
                    and is_owned_metadata(stale, package_id)):
                obsolete.append(stale)
    return Layout(tuple(placed), tuple(folders), tuple(obsolete))


def is_owned_metadata(path: Path, package_id: str) -> bool:
    """Whether ``path`` is a metadata file Generate wrote for this package (SRS 16.2).

    Anything else, a file of the user, a document of another tool or of another package,
    is not ours to delete, and a file that cannot be read is kept in doubt.
    """
    if not path.is_file() or path.is_symlink():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return False
    return (isinstance(data, dict) and data.get("format") in METADATA_FORMATS
            and data.get("package_id") == package_id)


def remove_obsolete(paths: tuple[Path, ...], package_id: str) -> tuple[Path, ...]:
    """Delete the stale metadata files of a run, then their folders if nothing else is left.

    Each file is checked again just before it goes, and a folder is only removed empty,
    never with what it still holds (SRS 16.3).
    """
    removed: list[Path] = []
    for path in paths:
        if not is_owned_metadata(path, package_id):
            continue
        try:
            path.unlink()
        except OSError:
            continue
        removed.append(path)
        try:
            path.parent.rmdir()
        except OSError:
            pass  # not empty, or held: the folder stays with what it holds
    return tuple(removed)


def created_directories(paths: list[Path]) -> list[Path]:
    """The directories that writing ``paths`` would create, deepest last."""
    missing: list[Path] = []
    for path in paths:
        parent = path.parent
        chain: list[Path] = []
        while not parent.exists() and parent != parent.parent:
            chain.append(parent)
            parent = parent.parent
        for directory in reversed(chain):
            if directory not in missing:
                missing.append(directory)
    return missing


def remove_empty_directories(directories: list[Path]) -> None:
    """Remove the directories a failed run created, deepest first, if they are empty."""
    for directory in reversed(directories):
        try:
            directory.rmdir()
        except OSError:
            pass  # holds something: never removed with its content


def relative_reference(target: Path, document: Path) -> str:
    """The path of ``target`` from the folder of ``document``, with forward slashes.

    Relative, so a dataset moved with its folder keeps valid references (SRS 18).
    """
    return Path(os.path.relpath(target, document.parent)).as_posix()
