# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Find a file a Generate run wrote, wherever the layout of 0.8.4 put it."""

from __future__ import annotations

from pathlib import Path


def produced(directory: Path, name: str) -> Path:
    """The file ``name`` of a run into ``directory``: at the top, or in the folder of its set.

    A main file sits at the top; every other file is in the folder of its main file
    (``tests/test_generate_layout.py`` checks which). When several sets hold a copy of
    the same clean file, the copies are identical, so the first folder in name order
    serves. A file found nowhere gives the top path, so a test can still check that it
    does not exist.
    """
    top = directory / name
    if top.exists():
        return top
    found = sorted(directory.glob(f"*/{name}"))
    return found[0] if found else top
