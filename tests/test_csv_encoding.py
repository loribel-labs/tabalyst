# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The detection of the encoding of a CSV file when the settings say ``auto``."""

import codecs

import pytest

from tabalyst.config import CsvConfig
from tabalyst.scanner.readers import encoding
from tabalyst.scanner.readers.encoding import (
    Detection,
    decode_error_message,
    detect,
    detect_encoding,
    resolve_encoding,
)


def _write(tmp_path, content: bytes, name: str = "data.csv"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_the_default_csv_encoding_is_auto():
    assert CsvConfig().encoding == "auto"


def test_an_unknown_encoding_is_still_rejected():
    with pytest.raises(ValueError, match="Unknown encoding"):
        CsvConfig(encoding="no-such-codec")


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"id,name\n1,a\n", "utf-8-sig"),
        (codecs.BOM_UTF8 + "id,nom\n1,é\n".encode(), "utf-8-sig"),
        ("id,nom\n1,é\n".encode(), "utf-8-sig"),
        ("id,nom\n1,é\n".encode("cp1252"), "cp1252"),
        # 0x81 is undefined in both: the reading fails as before.
        (b"id,nom\n1,\x81\n", "utf-8-sig"),
        (b"", "utf-8-sig"),
        ("id\tnom\r\n1\té\r\n".encode("utf-16"), "utf-16"),
        ("id\tnom\r\n1\té\r\n".encode("utf-16-be"), "utf-8-sig"),
        # The only accent is the last byte: an unfinished UTF-8 sequence at the
        # end of the file is not UTF-8.
        (b"id,nom\n1,caf" + "é".encode("cp1252"), "cp1252"),
    ],
    ids=[
        "ascii", "bom", "utf8", "cp1252", "neither", "empty", "utf16-bom",
        "utf16-without-bom", "cp1252-last-byte",
    ],
)
def test_detects_utf8_else_windows_1252(tmp_path, content, expected):
    assert detect_encoding(_write(tmp_path, content)) == expected


def test_a_multibyte_character_cut_by_the_budget_is_still_utf8(tmp_path, monkeypatch):
    monkeypatch.setattr(encoding, "DETECTION_BYTES", 5)
    # "é" is two bytes; the budget keeps only the first one.
    path = _write(tmp_path, "abcdé\n".encode())

    assert detect_encoding(path) == "utf-8-sig"


def test_only_the_first_bytes_decide(tmp_path, monkeypatch):
    monkeypatch.setattr(encoding, "DETECTION_BYTES", 8)
    path = _write(tmp_path, b"id,name\n1,caf" + "é".encode("cp1252") + b"\n")

    assert detect_encoding(path) == "utf-8-sig"


def test_a_utf8_file_with_a_stray_byte_is_not_read_as_windows_1252(tmp_path):
    content = ("id,nom\n" + "1,Montréal\n" * 20).encode() + "2,Lévis\n".encode("cp1252")

    detection = detect(_write(tmp_path, content))

    assert detection == Detection("utf-8-sig", "mixed")


def test_windows_1252_wins_when_most_non_utf8_bytes_are_not_utf8(tmp_path):
    # "É»" happens to be a well-formed UTF-8 pair; the other accents are not.
    text = "id,nom\n1,«ÉTÉ»\n2,été\n3,crème\n4,à côté\n"

    assert detect_encoding(_write(tmp_path, text.encode("cp1252"))) == "cp1252"


def test_a_head_with_nul_bytes_is_not_windows_1252(tmp_path):
    path = _write(tmp_path, b"id,nom\n1,\x00\xe9\n")

    assert detect(path) == Detection("utf-8-sig", "unknown")


def test_a_missing_file_is_left_to_the_reading(tmp_path):
    assert detect_encoding(tmp_path / "missing.csv") == "utf-8-sig"


def test_an_explicit_encoding_is_never_detected(tmp_path):
    path = _write(tmp_path, "id,nom\n1,é\n".encode("cp1252"))

    assert resolve_encoding(path, "utf-8") == "utf-8"
    assert resolve_encoding(path, "auto") == "cp1252"


def test_the_message_of_a_detected_encoding_suggests_another(tmp_path):
    path = _write(tmp_path, b"id\n1\n")

    message = decode_error_message(path, "auto", "utf-8-sig")

    assert "detected from its first 4 MiB" in message
    assert "--encoding cp1252" in message
    assert "--encoding latin-1." in decode_error_message(path, "auto", "cp1252")


def test_the_message_of_a_mixed_file_asks_for_a_single_encoding(tmp_path):
    path = _write(tmp_path, "id\n1,é\n".encode() + b"2,\xe9\n")

    message = decode_error_message(path, "auto", "utf-8-sig")

    assert "mix UTF-8 with bytes of another encoding" in message


def test_the_message_of_an_unknown_encoding_suggests_latin_1(tmp_path):
    path = _write(tmp_path, b"id\n1,\x81\n")

    message = decode_error_message(path, "auto", "utf-8-sig")

    assert "neither UTF-8 nor Windows-1252" in message
    assert "--encoding latin-1" in message
