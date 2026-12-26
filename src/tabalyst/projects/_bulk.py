# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Column batches passed to DuckDB as one JSON text per column."""

from __future__ import annotations

import json
from collections.abc import Sequence

# DuckDB tries to load pandas again for every Python object it converts, and
# Python does not remember a failed import. Without pandas (a plain install),
# a list parameter costs two searches of sys.path per value: minutes for a few
# thousand rows. One text per column makes that cost independent of the rows.


def unnest_columns(types: Sequence[str]) -> str:
    """Return the select list that reads the parameters of ``encode_columns``."""
    return ",".join(
        "from_hex(unnest(from_json(?::JSON,'[\"VARCHAR\"]')))"
        if kind == "BLOB"
        else f"unnest(from_json(?::JSON,'[\"{kind}\"]'))"
        for kind in types
    )


def encode_columns(columns: Sequence[Sequence[object]]) -> list[str]:
    """Encode each column as a JSON array; bytes become hexadecimal text."""
    return [
        json.dumps(column, ensure_ascii=False, default=_hexadecimal)
        for column in columns
    ]


def _hexadecimal(value: object) -> str:
    if isinstance(value, bytes):
        return value.hex()
    raise TypeError(f"Unsupported batch value: {type(value).__name__}")
