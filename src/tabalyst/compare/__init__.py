# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tabalyst Compare: count the differences between CSV files and a reference of the same
structure, or the columns of files of a similar one."""

from tabalyst.compare.columns import compare_columns
from tabalyst.compare.columns_document import (
    ColumnsDocument,
    columns_document_text,
    columns_schema,
    columns_schema_text,
    load_columns_document,
)
from tabalyst.compare.columns_page import (
    render_columns_detail_pages,
    render_columns_page,
    render_columns_text,
)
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
from tabalyst.compare.rules import (
    DateOrderBy,
    Tolerances,
    parse_date_orders,
    parse_tolerances,
)
from tabalyst.compare.text_report import (
    ambiguous_dates_note,
    date_order_by_warnings,
    date_order_search_warning,
    mixed_dates_warning,
    probable_key_changes_warning,
    render_text,
    repeated_keys_warning,
)

__all__ = [
    "ColumnsDocument",
    "CompareDocument",
    "CompareResult",
    "DateOrderBy",
    "StructureMismatchError",
    "Tolerances",
    "ambiguous_dates_note",
    "build_document",
    "columns_document_text",
    "columns_schema",
    "columns_schema_text",
    "compare_columns",
    "compare_csv",
    "compare_files",
    "compare_page_path",
    "compare_schema",
    "compare_schema_text",
    "date_order_by_warnings",
    "date_order_search_warning",
    "default_labels",
    "detail_links",
    "details_directory",
    "document_text",
    "load_columns_document",
    "load_document",
    "mixed_dates_warning",
    "parse_date_orders",
    "parse_tolerances",
    "probable_key_changes_warning",
    "render_columns_detail_pages",
    "render_columns_page",
    "render_columns_text",
    "render_compare_page",
    "render_detail_pages",
    "render_text",
    "repeated_keys_warning",
]
