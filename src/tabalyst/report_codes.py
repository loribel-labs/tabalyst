# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The words of the codes a column page prints as they are stored (a detector, a stage of the
cleaning, a kind of character), in the active language."""

from tabalyst.i18n import NC_, pgettext

# Each text is what the page printed before the languages, so English does not move: a code
# written with spaces, a detector in title case. A code that is not here prints as it is.
CODE_TEXTS = frozenset(
    {
        # Detectors.
        NC_("code", "Boolean"),
        NC_("code", "Currency"),
        NC_("code", "Date"),
        NC_("code", "Email"),
        NC_("code", "Enumeration"),
        NC_("code", "Ip Address"),
        NC_("code", "Number"),
        NC_("code", "Percentage"),
        NC_("code", "Phone"),
        NC_("code", "Postal Code"),
        NC_("code", "Quantity"),
        NC_("code", "Url"),
        NC_("code", "Uuid"),
        # States of a detector, of a classification and of a column.
        NC_("code", "complete"),
        NC_("code", "detected"),
        NC_("code", "limited"),
        NC_("code", "not_applicable"),
        NC_("code", "partial"),
        NC_("code", "empty"),
        NC_("code", "candidate"),
        NC_("code", "failed"),
        NC_("code", "disabled"),
        NC_("code", "not_matched"),
        NC_("code", "matched"),
        NC_("code", "ambiguous"),
        NC_("code", "invalid"),
        NC_("code", "established"),
        NC_("code", "selected"),
        NC_("code", "rejected"),
        NC_("code", "applicable"),
        NC_("code", "exact"),
        NC_("code", "fallback"),
        NC_("code", "inferred"),
        NC_("code", "sample"),
        NC_("code", "principal"),
        NC_("code", "secondary"),
        # Traits of a column.
        NC_("code", "first column"),
        NC_("code", "fixed length"),
        NC_("code", "multiple patterns"),
        NC_("code", "observed unique"),
        NC_("code", "single pattern"),
        # Stages of the cleaning.
        NC_("code", "raw"),
        NC_("code", "nfc"),
        NC_("code", "trim"),
        NC_("code", "collapse whitespace"),
        NC_("code", "casefold"),
        NC_("code", "strip accents"),
        # Types of a value, as the source stores them and as the report classes them.
        NC_("code", "string"),
        NC_("code", "integer"),
        NC_("code", "number"),
        NC_("code", "boolean"),
        NC_("code", "null"),
        NC_("code", "object"),
        NC_("code", "array"),
        NC_("code", "date"),
        NC_("code", "datetime"),
        NC_("code", "datetime naive"),
        NC_("code", "datetime aware"),
        NC_("code", "time"),
        NC_("code", "text"),
        NC_("code", "text short"),
        NC_("code", "text very short"),
        NC_("code", "categorical"),
        NC_("code", "numeric"),
        NC_("code", "temporal"),
        NC_("code", "identifier"),
        NC_("code", "id"),
        NC_("code", "currency"),
        NC_("code", "enumeration"),
        NC_("code", "ip address"),
        NC_("code", "percentage"),
        NC_("code", "quantity"),
        NC_("code", "url"),
        NC_("code", "uuid"),
        NC_("code", "unique id"),
        NC_("code", "contact"),
        NC_("code", "email"),
        NC_("code", "phone"),
        NC_("code", "geographic"),
        NC_("code", "postal code"),
        NC_("code", "enum"),
        NC_("code", "constant"),
        NC_("code", "mixed"),
        NC_("code", "other"),
        # The reasons a detector gives for an invalid value.
        NC_("code", "detector error"),
        NC_("code", "invalid area code"),
        NC_("code", "invalid character"),
        NC_("code", "invalid compression"),
        NC_("code", "invalid domain"),
        NC_("code", "invalid exchange code"),
        NC_("code", "invalid first letter"),
        NC_("code", "invalid group"),
        NC_("code", "invalid group count"),
        NC_("code", "invalid hex digit"),
        NC_("code", "invalid host"),
        NC_("code", "invalid leading digit"),
        NC_("code", "invalid leading zero"),
        NC_("code", "invalid letter"),
        NC_("code", "invalid local part"),
        NC_("code", "invalid octet"),
        NC_("code", "invalid percent encoding"),
        NC_("code", "invalid port"),
        NC_("code", "invalid trunk prefix"),
        NC_("code", "local part too long"),
        NC_("code", "no values"),
        # What a cell can lack.
        NC_("code", "absent"),
        NC_("code", "blank"),
        NC_("code", "marker"),
        NC_("code", "content"),
        NC_("code", "count"),
        # Lengths of a text.
        NC_("code", "very short"),
        NC_("code", "short"),
        NC_("code", "medium"),
        NC_("code", "long"),
        NC_("code", "very long"),
        # The characters of a text.
        NC_("code", "non ascii"),
        NC_("code", "with line breaks"),
        NC_("code", "with control characters"),
        NC_("code", "with surrounding whitespace"),
        NC_("code", "with repeated whitespace"),
        NC_("code", "uppercase"),
        NC_("code", "lowercase"),
        NC_("code", "mixed case"),
        NC_("code", "no letters"),
        NC_("code", "with ascii lowercase"),
        NC_("code", "with ascii uppercase"),
        NC_("code", "with other latin letters"),
        NC_("code", "with non latin letters"),
        NC_("code", "with ascii digits"),
        NC_("code", "with other digits"),
        NC_("code", "starts uppercase"),
        NC_("code", "starts lowercase"),
        NC_("code", "with tabs"),
        NC_("code", "with non breaking spaces"),
        NC_("code", "ascii only"),
        NC_("code", "letters only"),
        NC_("code", "digits only"),
        NC_("code", "alphanumeric only"),
        NC_("code", "letters and digits"),
        NC_("code", "with invisible characters"),
        NC_("code", "with replacement character"),
        NC_("code", "characters"),
        NC_("code", "distinct characters"),
        NC_("code", "special characters"),
        # Levels of a diagnostic.
        NC_("code", "fatal"),
        NC_("code", "error"),
        NC_("code", "warning"),
    }
)


def code_text(printed: str) -> str:
    """``printed`` in the active language when it is a code of ``CODE_TEXTS``, else as it is.

    A family and its type (``categorical/enum``) are read one after the other."""
    if printed in CODE_TEXTS:
        return pgettext("code", printed)
    if "/" in printed:
        return "/".join(code_text(part) for part in printed.split("/"))
    return printed
