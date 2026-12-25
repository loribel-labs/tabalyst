# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The codes a column page prints as they are stored read in the active language."""

from tabalyst.i18n import PSEUDO, use_language
from tabalyst.report_codes import CODE_TEXTS, code_text


def test_a_code_is_printed_as_it_is_in_english():
    assert code_text("Ip Address") == "Ip Address"
    assert code_text("not_applicable") == "not_applicable"


def test_a_code_is_translated_in_french():
    with use_language("fr"):
        assert code_text("Postal Code") == "Code postal"
        assert code_text("collapse whitespace") == "espaces fusionnés"


def test_a_family_and_its_type_are_read_one_after_the_other():
    with use_language("fr"):
        assert code_text("categorical/enum") == "catégorie/liste de valeurs"


def test_a_code_the_table_does_not_know_is_shown_as_it_is():
    with use_language("fr"):
        assert code_text("something new") == "something new"


def test_every_code_is_marked_in_the_test_language():
    opening, closing = "\u27e6", "\u27e7"
    with use_language(PSEUDO):
        assert all(code_text(code) == f"{opening}{code}{closing}" for code in CODE_TEXTS)
