# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import csv
import json
import os
import stat
import sys
from collections import Counter

import pytest
from typer.testing import CliRunner

import tabalyst
from tabalyst.cli import app
from tabalyst.errors import InputError, ReportError

runner = CliRunner()


def _write_csv(path, rows, headers=("id", "region", "note")):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)


def _read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream))


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "data.csv"
    rows = [
        (str(index), "Quebec" if index < 60 else "Ontario", f"value {index}")
        for index in range(100)
    ]
    _write_csv(path, rows)
    return path


def test_first_and_last_with_rows_preserve_header_and_columns(source, tmp_path):
    first = tmp_path / "first.csv"
    last = tmp_path / "last.csv"

    tabalyst.sample_csv(source, method="first", rows=3, output=first)
    tabalyst.sample_csv(source, method="last", rows=3, output=last)

    assert _read_csv(first) == [
        ["id", "region", "note"],
        ["0", "Quebec", "value 0"],
        ["1", "Quebec", "value 1"],
        ["2", "Quebec", "value 2"],
    ]
    assert [row[0] for row in _read_csv(last)[1:]] == ["97", "98", "99"]


def test_random_supports_rows_percent_and_reproducible_seed(source, tmp_path):
    by_rows = tmp_path / "rows.csv"
    by_percent = tmp_path / "percent.csv"
    repeated = tmp_path / "repeated.csv"

    tabalyst.sample_csv(source, method="random", rows=10, seed=42, output=by_rows)
    result = tabalyst.sample_csv(
        source, method="random", percent=10, seed=42, output=by_percent
    )
    tabalyst.sample_csv(source, method="random", rows=10, seed=42, output=repeated)

    assert result.sample_rows == 10
    assert _read_csv(by_rows) == _read_csv(by_percent) == _read_csv(repeated)


def test_stratified_rows_percent_proportions_and_seed(source, tmp_path):
    by_rows = tmp_path / "rows.csv"
    by_percent = tmp_path / "percent.csv"
    repeated = tmp_path / "repeated.csv"

    tabalyst.sample_csv(
        source,
        method="stratified",
        field="region",
        rows=20,
        seed=7,
        output=by_rows,
    )
    tabalyst.sample_csv(
        source,
        method="stratified",
        field="region",
        percent=20,
        seed=7,
        output=by_percent,
    )
    tabalyst.sample_csv(
        source,
        method="stratified",
        field="region",
        rows=20,
        seed=7,
        output=repeated,
    )

    sampled = _read_csv(by_rows)
    assert _read_csv(by_percent) == sampled == _read_csv(repeated)
    assert Counter(row[1] for row in sampled[1:]) == {"Quebec": 12, "Ontario": 8}


def test_stratified_handles_small_strata_and_empty_values(tmp_path):
    source = tmp_path / "strata.csv"
    rows = [(str(i), "common", "") for i in range(8)]
    rows.extend([("8", "rare", ""), ("9", "", "")])
    _write_csv(source, rows)
    output = tmp_path / "sample.csv"

    tabalyst.sample_csv(
        source,
        method="stratified",
        field="region",
        percent=80,
        seed=9,
        output=output,
    )

    sampled = _read_csv(output)
    assert sampled[0] == ["id", "region", "note"]
    assert Counter(row[1] for row in sampled[1:]) == {
        "common": 6,
        "rare": 1,
        "": 1,
    }


def test_percent_rounds_up_and_hundred_percent_keeps_all_rows(source, tmp_path):
    tiny = tmp_path / "tiny.csv"
    full = tmp_path / "full.csv"

    tiny_result = tabalyst.sample_csv(
        source, method="first", percent=0.1, output=tiny
    )
    full_result = tabalyst.sample_csv(
        source, method="random", percent=100, seed=2, output=full
    )

    assert tiny_result.sample_rows == 1
    assert full_result.sample_rows == 100
    assert _read_csv(full)[1:] == _read_csv(source)[1:]


def test_output_preserves_utf8_bom_presence_and_configured_encoding(tmp_path):
    plain = tmp_path / "plain.csv"
    plain.write_text("name\nQuébec\n", encoding="utf-8")
    with_bom = tmp_path / "bom.csv"
    with_bom.write_text("name\nQuébec\n", encoding="utf-8-sig")
    legacy = tmp_path / "legacy.csv"
    legacy.write_text("name\nQuébec\n", encoding="cp1252")

    plain_result = tabalyst.sample_csv(plain, method="first", rows=1)
    bom_result = tabalyst.sample_csv(with_bom, method="first", rows=1)
    legacy_result = tabalyst.sample_csv(
        legacy, method="first", rows=1, encoding="cp1252"
    )

    assert not plain_result.output.read_bytes().startswith(b"\xef\xbb\xbf")
    assert bom_result.output.read_bytes().startswith(b"\xef\xbb\xbf")
    assert "Québec" in legacy_result.output.read_text(encoding="cp1252")


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"method": "first"}, "exactly one"),
        ({"method": "first", "rows": 1, "percent": 2}, "exactly one"),
        ({"method": "first", "rows": 0}, "greater than 0"),
        ({"method": "first", "percent": 0}, "greater than 0"),
        ({"method": "first", "percent": 101}, "at most 100"),
        ({"method": "stratified", "rows": 1}, "--field is required"),
        ({"method": "first", "rows": 101}, "exceeds available"),
        (
            {"method": "stratified", "field": "missing", "rows": 1},
            "does not exist",
        ),
        ({"method": "first", "rows": 1, "output": "sample.txt"}, "ending in .csv"),
    ],
)
def test_invalid_requests_are_rejected(source, kwargs, message):
    with pytest.raises(InputError, match=message):
        tabalyst.sample_csv(source, **kwargs)


def test_empty_and_header_only_files(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    header_only = tmp_path / "header.csv"
    header_only.write_text("id,name\n", encoding="utf-8")

    with pytest.raises(InputError, match="empty or has no header"):
        tabalyst.sample_csv(empty, method="first", rows=1)
    with pytest.raises(InputError, match="exceeds available"):
        tabalyst.sample_csv(header_only, method="first", rows=1)

    output = tmp_path / "header_sample.csv"
    result = tabalyst.sample_csv(
        header_only, method="random", percent=100, seed=1, output=output
    )
    assert result.sample_rows == 0
    assert _read_csv(output) == [["id", "name"]]


def test_output_defaults_and_never_overwrites_source_or_existing_file(source):
    result = tabalyst.sample_csv(source, method="first", rows=2)
    assert result.output == source.with_name("data.sample.csv")

    with pytest.raises(InputError, match="cannot overwrite"):
        tabalyst.sample_csv(
            source, method="first", rows=2, output=source, force=True
        )
    with pytest.raises(ReportError, match="already exists"):
        tabalyst.sample_csv(source, method="first", rows=2)


def test_cli_creates_sample_and_prints_summary(source, tmp_path):
    output = tmp_path / "chosen.csv"
    result = runner.invoke(
        app,
        [
            "sample",
            str(source),
            "--sample-method",
            "stratified",
            "--field",
            "region",
            "--rows",
            "10",
            "--seed",
            "42",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert "Sample created successfully." in result.stderr
    assert "Method:        stratified" in result.stderr
    assert "Field:         region" in result.stderr
    assert "Sample rows:   10" in result.stderr
    assert "Seed:          42" in result.stderr
    assert output.is_file()


def test_cli_rejects_unknown_method(source):
    result = runner.invoke(
        app,
        ["sample", str(source), "--sample-method", "unknown", "--rows", "2"],
    )
    assert result.exit_code == 2
    assert "Invalid value" in result.output


def test_cli_glob_uses_default_names_in_output_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _write_csv(tmp_path / "b.csv", [("2", "west", "b")])
    _write_csv(tmp_path / "a.csv", [("1", "east", "a")])

    result = runner.invoke(
        app,
        ["sample", "*.csv", "--sample-method", "first", "--rows", "1", "-d", "out"],
    )

    assert result.exit_code == 0, result.output
    assert (tmp_path / "out/a.sample.csv").is_file()
    assert (tmp_path / "out/b.sample.csv").is_file()
    assert "2 succeeded, 0 failed" in result.stderr


def test_cli_output_accepts_only_one_input(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _write_csv(tmp_path / "a.csv", [("1", "east", "a")])
    _write_csv(tmp_path / "b.csv", [("2", "west", "b")])

    result = runner.invoke(
        app,
        [
            "sample",
            "*.csv",
            "--sample-method",
            "first",
            "--rows",
            "1",
            "-o",
            "one.csv",
        ],
    )
    assert result.exit_code == 2
    assert "only be used with one input" in result.output
    assert not (tmp_path / "one.csv").exists()


def test_cli_output_and_output_dir_are_mutually_exclusive(source, tmp_path):
    result = runner.invoke(
        app,
        [
            "sample",
            str(source),
            "--sample-method",
            "first",
            "--rows",
            "1",
            "-o",
            str(tmp_path / "one.csv"),
            "-d",
            str(tmp_path / "out"),
        ],
    )
    assert result.exit_code == 2
    assert "cannot be used together" in result.output


def test_cli_uses_config_with_explicit_csv_overrides(tmp_path):
    source = tmp_path / "data.csv"
    source.write_text("id;name\n1;Québec\n", encoding="cp1252")
    config = tmp_path / "tabalyst.json"
    config.write_text(
        json.dumps({"csv": {"delimiter": ";", "encoding": "cp1252"}}),
        encoding="utf-8",
    )
    output = tmp_path / "sample.csv"

    result = runner.invoke(
        app,
        [
            "sample",
            str(source),
            "--sample-method",
            "first",
            "--rows",
            "1",
            "--config",
            str(config),
            "-o",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    with output.open("r", encoding="cp1252", newline="") as stream:
        assert list(csv.reader(stream, delimiter=";")) == [
            ["id", "name"],
            ["1", "Québec"],
        ]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes only")
@pytest.mark.parametrize("umask", [0o022, 0o077])
def test_sample_output_mode_follows_umask(source, tmp_path, umask):
    output = tmp_path / "sample.csv"
    previous = os.umask(umask)
    try:
        tabalyst.sample_csv(source, method="first", rows=3, output=output)
    finally:
        os.umask(previous)

    assert stat.S_IMODE(output.stat().st_mode) == 0o666 & ~umask


def test_cli_smart_flag_is_the_shortcut_of_the_smart_method(source, tmp_path):
    result = runner.invoke(
        app,
        ["sample", str(source), "--smart", "--rows", "10", "-o", str(tmp_path / "s.csv")],
    )

    assert result.exit_code == 0, result.output
    assert "Method:        smart" in result.stderr
    assert (tmp_path / "s.csv").is_file()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--rows", "2"], "Choose a method"),
        (["--smart", "--sample-method", "random", "--rows", "2"], "cannot be combined"),
        (["--smart", "--field", "region", "--rows", "2"], "--field only goes with"),
        (["--smart", "--max-strata", "5", "--rows", "2"], "--max-strata only goes with"),
        (["--sample-method", "random", "--max-strata", "5", "--rows", "2"], "--max-strata only"),
        (["--sample-method", "first", "--field", "region", "--rows", "2"], "--field only goes"),
        (["--sample-method", "first", "--seed", "1", "--rows", "2"], "--seed has no effect"),
        (["--sample-method", "random", "--yes", "--rows", "2"], "--yes only goes"),
        (["--sample-method", "random", "--no-html", "--rows", "2"], "--no-html only goes"),
    ],
)
def test_cli_rejects_an_option_the_method_does_not_read(source, args, message):
    result = runner.invoke(app, ["sample", str(source), *args])

    assert result.exit_code == 2
    assert message in result.output
    assert not source.with_suffix(".sample.csv").exists()


# The reading rules of sample are shared with Dedup through tabalyst.csv_records
# (design dedup 4.4): these tests pin what they have always done.


def _write_raw(path, text, encoding="utf-8"):
    path.write_bytes(text.encode(encoding))
    return path


def test_a_record_of_the_wrong_width_names_its_number_and_line(tmp_path):
    path = _write_raw(tmp_path / "ragged.csv", "id,name\r\n1,a\r\n2,b,c\r\n")

    with pytest.raises(InputError) as caught:
        tabalyst.sample_csv(path, method="first", rows=1)

    assert str(caught.value) == (
        "Data record 2 (ending at physical line 3): expected 2 fields, found 3. "
        "Verify the delimiter and quoting."
    )


def test_a_blank_line_is_a_record_of_width_zero(tmp_path):
    path = _write_raw(tmp_path / "blank.csv", "id,name\r\n1,a\r\n\r\n2,b\r\n")

    with pytest.raises(InputError, match=r"Data record 2 .*expected 2 fields, found 0"):
        tabalyst.sample_csv(path, method="first", rows=1)


def test_an_unterminated_quote_names_the_physical_line(tmp_path):
    path = _write_raw(tmp_path / "quote.csv", 'id,name\r\n1,"never closed\r\n')

    with pytest.raises(InputError, match="Invalid CSV near physical line 2"):
        tabalyst.sample_csv(path, method="first", rows=1)


def test_a_file_that_cannot_be_decoded_asks_for_an_encoding(tmp_path):
    path = _write_raw(tmp_path / "latin.csv", "id,name\r\n1,café\r\n", encoding="latin-1")

    with pytest.raises(InputError) as caught:
        tabalyst.sample_csv(path, method="first", rows=1, encoding="utf-8")

    assert str(caught.value) == (
        "Cannot decode latin.csv as utf-8. Specify the CSV encoding with --encoding."
    )


def test_a_windows_1252_file_is_sampled_in_its_detected_encoding(tmp_path):
    path = _write_raw(tmp_path / "latin.csv", "id,name\r\n1,café\r\n", encoding="cp1252")

    result = tabalyst.sample_csv(path, method="first", rows=1)

    assert result.encoding == "cp1252"
    assert result.output.read_bytes().decode("cp1252").endswith("1,café\r\n")


def test_a_multiline_cell_is_one_record_and_a_delimiter_option_is_honored(tmp_path):
    path = _write_raw(
        tmp_path / "multi.csv", 'id;note\r\n1;"two\r\nlines"\r\n2;plain\r\n3;plain\r\n'
    )

    result = tabalyst.sample_csv(path, method="first", rows=2, delimiter=";")

    assert result.source_rows == 3
    assert _read_csv_with(result.output, ";")[1:] == [["1", "two\r\nlines"], ["2", "plain"]]


def _read_csv_with(path, delimiter):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream, delimiter=delimiter))


def _mixed_ids(out):
    return [int(row[0]) for row in _read_csv(out)[1:]]


def test_mixed_keeps_first_random_and_last_rows_without_repeats(source, tmp_path):
    out = tmp_path / "mixed.csv"
    result = tabalyst.sample_csv(
        source, method="mixed", first_rows=5, random_rows=10, last_rows=3,
        seed=7, output=out,
    )
    ids = _mixed_ids(out)
    assert ids == sorted(ids) and len(set(ids)) == 18
    assert set(range(5)) <= set(ids) and {97, 98, 99} <= set(ids)
    assert result.parts == (5, 10, 3) and result.sample_rows == 18


def test_mixed_is_reproducible_with_a_seed(source, tmp_path):
    kwargs = {"method": "mixed", "first_rows": 2, "random_rows": 20, "last_rows": 2, "seed": 3}
    tabalyst.sample_csv(source, output=tmp_path / "a.csv", **kwargs)
    tabalyst.sample_csv(source, output=tmp_path / "b.csv", **kwargs)
    assert _mixed_ids(tmp_path / "a.csv") == _mixed_ids(tmp_path / "b.csv")


def test_mixed_returns_each_row_once_when_the_ends_ask_for_more_than_the_file(source, tmp_path):
    out = tmp_path / "all.csv"
    result = tabalyst.sample_csv(
        source, method="mixed", first_rows=75, random_rows=5, last_rows=75, output=out,
    )
    assert _mixed_ids(out) == list(range(100))
    assert result.parts == (75, 0, 25)


def test_mixed_caps_random_rows_to_the_rows_left(source, tmp_path):
    out = tmp_path / "capped.csv"
    tabalyst.sample_csv(
        source, method="mixed", first_rows=40, random_rows=500, last_rows=40, output=out,
    )
    assert _mixed_ids(out) == list(range(100))


@pytest.mark.parametrize(
    ("first", "drawn", "last", "expected"),
    [(3, 0, 0, [0, 1, 2]), (0, 0, 2, [98, 99]), (0, 4, 0, 4)],
)
def test_mixed_accepts_zero_for_any_part(source, tmp_path, first, drawn, last, expected):
    out = tmp_path / "part.csv"
    tabalyst.sample_csv(
        source, method="mixed", first_rows=first, random_rows=drawn, last_rows=last,
        seed=1, output=out,
    )
    ids = _mixed_ids(out)
    assert ids == expected if isinstance(expected, list) else len(ids) == expected


def test_mixed_needs_one_part_and_refuses_rows(source, tmp_path):
    with pytest.raises(InputError, match="at least one"):
        tabalyst.sample_csv(source, method="mixed", first_rows=0, output=tmp_path / "x.csv")
    with pytest.raises(InputError, match="do not go with mixed"):
        tabalyst.sample_csv(source, method="mixed", rows=5, first_rows=1, output=tmp_path / "x.csv")
    with pytest.raises(InputError, match="only be used with the mixed"):
        tabalyst.sample_csv(source, method="first", rows=5, last_rows=1, output=tmp_path / "x.csv")


def test_mixed_cli_prints_the_parts_and_rejects_a_useless_seed(source, tmp_path):
    out = tmp_path / "cli.csv"
    ok = runner.invoke(app, [
        "sample", str(source), "--sample-method", "mixed", "--first-rows", "2",
        "--random-rows", "3", "--last-rows", "2", "-o", str(out),
    ])
    assert ok.exit_code == 0 and "2 first, 3 random, 2 last" in ok.output
    bad = runner.invoke(app, [
        "sample", str(source), "--sample-method", "mixed", "--first-rows", "2",
        "--seed", "1", "-o", str(tmp_path / "bad.csv"),
    ])
    assert bad.exit_code != 0
