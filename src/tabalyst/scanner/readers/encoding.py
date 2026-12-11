# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Detection of the text encoding of a CSV file when the settings say ``auto``.

Shared by the Scan reader and the strict records of ``sample`` and Dedup, so every
reading of one file decodes it the same way (PASS2-02).
"""

from __future__ import annotations

import codecs
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from tabalyst.config import AUTO_ENCODING

UTF8 = "utf-8-sig"
"""Detected for UTF-8, with or without a byte order mark: the former default."""
UTF16 = "utf-16"
"""Detected from a UTF-16 byte order mark, which the codec reads and drops."""
WINDOWS_1252 = "cp1252"
# A deterministic byte budget, never a time: the same file gives the same
# encoding on any machine. Reading 4 MiB costs a few milliseconds, and a file
# whose first non-ASCII byte comes later fails at that byte with a message that
# names the detection (``decode_error_message``).
DETECTION_BYTES = 4 * 1024 * 1024
_MIB = 1024 * 1024

# A well-formed UTF-8 sequence of two to four bytes (RFC 3629, table 3-7 of
# Unicode): no overlong form, no surrogate, nothing above U+10FFFF.
_UTF8_MULTIBYTE = re.compile(
    rb"[\xc2-\xdf][\x80-\xbf]"
    rb"|\xe0[\xa0-\xbf][\x80-\xbf]"
    rb"|[\xe1-\xec\xee\xef][\x80-\xbf]{2}"
    rb"|\xed[\x80-\x9f][\x80-\xbf]"
    rb"|\xf0[\x90-\xbf][\x80-\xbf]{2}"
    rb"|[\xf1-\xf3][\x80-\xbf]{3}"
    rb"|\xf4[\x80-\x8f][\x80-\xbf]{2}"
)

Verdict = Literal["bom", "utf16", "ascii", "utf8", "cp1252", "mixed", "unknown"]


@dataclass(frozen=True)
class Detection:
    """The codec chosen for a file, and why (``verdict``), for the error messages.

    ``mixed``: the head holds well-formed UTF-8 characters and at least as many
    bytes that are not UTF-8. ``unknown``: it is neither UTF-8 nor Windows-1252
    (NUL bytes, or bytes undefined in Windows-1252). Both give ``utf-8-sig``, so
    the reading stops at the first byte it cannot decode rather than decoding the
    whole file as Windows-1252.
    """

    encoding: str
    verdict: Verdict


def resolve_encoding(path: Path, encoding: str) -> str:
    """The codec to read ``path`` with: ``encoding`` itself, or the detected one for ``auto``."""
    return detect_encoding(path) if encoding == AUTO_ENCODING else encoding


def detect_encoding(path: Path) -> str:
    """The codec ``auto`` reads ``path`` with (``detect``)."""
    return detect(path).encoding


def detect(path: Path) -> Detection:
    """Choose the codec of ``path`` from its first ``DETECTION_BYTES``.

    A UTF-8 byte order mark, ASCII or UTF-8 give ``utf-8-sig``, a UTF-16 byte
    order mark ``utf-16``. Otherwise Windows-1252 is chosen only when the head
    decodes in it, holds no NUL byte, and has more bytes that are not UTF-8 than
    well-formed UTF-8 characters: a UTF-8 file with a few stray bytes stops on
    them instead of having every accent decoded wrongly. A file that cannot be
    opened gives ``utf-8-sig``: the reading reports the error.
    """
    try:
        with path.open("rb") as raw:
            head = raw.read(DETECTION_BYTES)
    except OSError:
        return Detection(UTF8, "unknown")
    if head.startswith(codecs.BOM_UTF8):
        return Detection(UTF8, "bom")
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return Detection(UTF16, "utf16")
    if head.isascii():
        return Detection(UTF8, "ascii")
    # Only a head cut by the budget may end inside a multibyte character; at
    # the end of the file, an unfinished sequence is a byte that is not UTF-8.
    truncated = len(head) == DETECTION_BYTES
    text = codecs.getincrementaldecoder("utf-8")(errors="replace").decode(
        head, final=not truncated
    )
    invalid = text.count("�")
    if not invalid:
        return Detection(UTF8, "utf8")
    if b"\x00" in head:
        return Detection(UTF8, "unknown")
    if len(_UTF8_MULTIBYTE.findall(head)) >= invalid:
        return Detection(UTF8, "mixed")
    try:
        head.decode(WINDOWS_1252)
    except UnicodeDecodeError:
        return Detection(UTF8, "unknown")
    return Detection(WINDOWS_1252, "cp1252")


def decode_error_message(path: Path, requested: str, used: str) -> str:
    """The sentence of a decoding error: what was tried, and how to choose an encoding.

    For ``auto`` the head of the file is read again, on this error path only, to
    say why the encoding was chosen.
    """
    if requested != AUTO_ENCODING:
        return (
            f"Cannot decode {path.name} as {used}. Specify the CSV encoding "
            "with --encoding."
        )
    budget = f"first {DETECTION_BYTES // _MIB} MiB"
    verdict = detect(path).verdict
    if verdict == "mixed":
        return (
            f"Cannot decode {path.name}: its {budget} mix UTF-8 with bytes of "
            "another encoding. Convert the file to a single encoding, or "
            "specify the CSV encoding with --encoding."
        )
    if verdict == "unknown":
        return (
            f"Cannot decode {path.name}: its {budget} are neither UTF-8 nor "
            "Windows-1252. Specify the CSV encoding with --encoding, for "
            "example --encoding latin-1."
        )
    # Every byte decodes in latin-1: the way out when Windows-1252 was chosen
    # and a later byte is undefined in it.
    other = "latin-1" if used == WINDOWS_1252 else WINDOWS_1252
    return (
        f"Cannot decode {path.name} as {used}, the encoding detected from its "
        f"{budget}. Specify the CSV encoding with --encoding, for example "
        f"--encoding {other}."
    )
