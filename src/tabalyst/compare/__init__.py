# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Compare: count the differences between CSV files and a reference of the same
structure."""

from tabalyst.compare.details import (
    detail_links,
    details_directory,
    render_detail_pages,
)
from tabalyst.compare.document import (
    CompareDocument,
    build_document,
    compare_schema,
    compare_schema_text,
    default_labels,
    document_text,
    load_document,
)
from tabalyst.compare.engine import (
    CompareResult,
    StructureMismatchError,
    compare_csv,
    compare_files,
)
from tabalyst.compare.page import compare_page_path, render_compare_page
from tabalyst.compare.text_report import render_text, repeated_keys_warning

__all__ = [
    "CompareDocument",
    "CompareResult",
    "StructureMismatchError",
    "build_document",
    "compare_csv",
    "compare_files",
    "compare_page_path",
    "compare_schema",
    "compare_schema_text",
    "default_labels",
    "detail_links",
    "details_directory",
    "document_text",
    "load_document",
    "render_compare_page",
    "render_detail_pages",
    "render_text",
    "repeated_keys_warning",
]
