# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Detection of the text encoding of a CSV file when the settings say ``auto``.

Shared by the Scan reader and the strict records of ``sample`` and Dedup, so every
reading of one file decodes it the same way (PASS2-02).
"""

from __future__ import annotations

import codecs
from pathlib import Path

from tabalyst.config import AUTO_ENCODING

UTF8 = "utf-8-sig"
"""Detected for UTF-8, with or without a byte order mark: the former default."""
WINDOWS_1252 = "cp1252"
# A deterministic byte budget, never a time: the same file gives the same
# encoding on any machine. Reading 4 MiB costs a few milliseconds, and a file
# whose first non-ASCII byte comes later fails at that byte with a message that
# names the detection (``decode_error_message``).
DETECTION_BYTES = 4 * 1024 * 1024


def resolve_encoding(path: Path, encoding: str) -> str:
    """The codec to read ``path`` with: ``encoding`` itself, or the detected one for ``auto``."""
    return detect_encoding(path) if encoding == AUTO_ENCODING else encoding


def detect_encoding(path: Path) -> str:
    """``utf-8-sig`` when the first ``DETECTION_BYTES`` are UTF-8, else ``cp1252`` if they decode.

    A byte order mark means UTF-8. Text that is neither (bytes undefined in
    Windows-1252) gives ``utf-8-sig``, so the reading fails with a decoding error
    as before. A file that cannot be opened gives ``utf-8-sig`` too: the reading
    reports the error.
    """
    try:
        with path.open("rb") as raw:
            head = raw.read(DETECTION_BYTES)
    except OSError:
        return UTF8
    if head.startswith(codecs.BOM_UTF8) or head.isascii():
        return UTF8
    try:
        # final=False: the budget may cut a multibyte character in two.
        codecs.getincrementaldecoder("utf-8")().decode(head, final=False)
    except UnicodeDecodeError:
        pass
    else:
        return UTF8
    try:
        head.decode(WINDOWS_1252)
    except UnicodeDecodeError:
        return UTF8
    return WINDOWS_1252


def decode_error_message(path: Path, requested: str, used: str) -> str:
    """The sentence of a decoding error: what was tried, and how to choose an encoding."""
    if requested != AUTO_ENCODING:
        return (
            f"Cannot decode {path.name} as {used}. Specify the CSV encoding "
            "with --encoding."
        )
    other = "utf-8" if used == WINDOWS_1252 else WINDOWS_1252
    return (
        f"Cannot decode {path.name} as {used}, the encoding detected from its "
        f"first {DETECTION_BYTES // (1024 * 1024)} MiB. Specify the CSV encoding "
        f"with --encoding, for example --encoding {other}."
    )
