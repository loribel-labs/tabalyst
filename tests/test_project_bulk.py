# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Batches of project storage: exact values, and a cost free of pandas."""

import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

import tabalyst
from tabalyst.projects._bulk import encode_columns, unnest_columns


def test_every_column_type_is_stored_exactly() -> None:
    columns = [
        ["", "null", " a\t\n\r", 'q"\\', "nul\0x", "é😀\u2028", "\x01\x7f", None],
        [2**63 - 1, -(2**63), 0, 1, -1, 2**53 + 1, None, 7],
        [2**31 - 1, -(2**31), 0, 1, None, 2, 3, 4],
        [True, False, None, True, False, True, False, None],
        [b"", b"\0\xff", bytes(range(256)), None, b"a", b"null", b"\n", b'"'],
    ]
    types = ("VARCHAR", "BIGINT", "INTEGER", "BOOLEAN", "BLOB")
    with duckdb.connect(config={"enable_external_access": False}) as connection:
        cursor = connection.execute(
            "SELECT " + unnest_columns(types), encode_columns(columns)
        )
        assert [column[1] for column in cursor.description] == list(types)
        assert cursor.fetchall() == list(zip(*columns, strict=True))


def test_unsupported_batch_value_is_rejected() -> None:
    with pytest.raises(TypeError, match="Unsupported batch value: object"):
        encode_columns([[object()]])


# The code under test, whatever version the environment has installed.
SOURCES = str(Path(tabalyst.__file__).parents[1])

# A separate process: DuckDB keeps pandas for good once it has been imported.
WITHOUT_PANDAS = """
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[2])
attempts = 0


class Absent:
    def find_spec(self, name, path=None, target=None):
        global attempts
        if name == "pandas":
            attempts += 1
            raise ModuleNotFoundError(name, name=name)


sys.meta_path.insert(0, Absent())

from tabalyst.projects import StorageLocation
from tabalyst.projects._generation import open_generation
from tabalyst.projects._publication import publish_scan
from tabalyst.projects._queries import materialize_values
from tabalyst.scanner import ScanConfig

root = Path(sys.argv[1])
source = root / "source.csv"
source.write_text("v\\n" + "".join(f"v{i}\\n" for i in range(3000)), encoding="utf-8")
location = StorageLocation(root / "storage")
outcome = publish_scan(source, location, ScanConfig(), workers=1)
with (
    open_generation(location, outcome.project.project_id) as pinned,
    materialize_values(pinned, "rows", "column_1") as query,
):
    assert query.frequencies_page().total == 3000
print(attempts)
"""


def test_pandas_is_not_searched_for_each_value_when_it_is_absent(tmp_path) -> None:
    done = subprocess.run(
        [sys.executable, "-c", WITHOUT_PANDAS, str(tmp_path), SOURCES],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    # One search per value would exceed 50,000 for these 3,000 rows.
    assert int(done.stdout) < 2000
