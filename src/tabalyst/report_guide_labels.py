# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Words of the plain reading of a dataset (``DatasetProfile.guide``) and the glossary.

The document holds codes and figures; these are their sentences, written for a reader who
is not a data specialist (contract ``docs/dev/report/guide.md`` 5). A sentence states what
was counted, then what it may mean; it never decides for the reader.
"""

from collections.abc import Mapping, Sequence
from typing import NamedTuple

from markupsafe import Markup

from tabalyst.i18n import N_, NC_, NP_, gettext, ngettext, num, num_text, pgettext, word
from tabalyst.relations_models import CategoricalRelation
from tabalyst.report_guide_models import (
    BriefItem,
    Clue,
    ColumnNote,
    ColumnReading,
    DatasetGuide,
    GuideParam,
    Priority,
    SectionReading,
    ThemeFinding,
)
from tabalyst.report_labels import (
    SIGNAL_CLASS_WORDS,
    SIGNAL_TITLES,
    _code,
    _joined,
    _names,
    finding_label,
    plural,
)
from tabalyst.report_relations import CategoricalRelationView, NumericCorrelationView

Params = Mapping[str, GuideParam]


def _int(params: Params, name: str) -> int:
    value = params.get(name, 0)
    return int(value) if isinstance(value, int | float) else 0


def _float(params: Params, name: str) -> float:
    value = params.get(name, 0.0)
    return float(value) if isinstance(value, int | float) else 0.0


def _list(params: Params, name: str) -> list[str]:
    value = params.get(name)
    return value if isinstance(value, list) else []


def about(share: float) -> str:
    """A share as a round percentage for a sentence: ``86%``. Never 0% nor 100% when it
    is neither; the exact figure is in the tables."""
    if share <= 0:
        return num_text("0%")
    if share >= 1:
        return num_text("100%")
    percent = round(100 * share)
    if percent < 1:
        return gettext("less than {share}").format(share=num_text("1%"))
    if percent > 99:
        return gettext("more than {share}").format(share=num_text("99%"))
    return num_text(f"{percent}%")


def plain_number(value: GuideParam) -> str:
    """A number of a sentence: an integer in full, a decimal with two places at most."""
    if isinstance(value, int):
        return num(value)
    if not isinstance(value, float):
        return str(value)
    if value and abs(value) < 0.01:
        return num(value, ".3g")
    return num_text(f"{value:,.2f}".rstrip("0").rstrip("."))


def _join(parts: Sequence[str]) -> str:
    if len(parts) < 2:
        return "".join(parts)
    return gettext("{head} and {last}").format(head=", ".join(parts[:-1]), last=parts[-1])


# Summary ----------------------------------------------------------------------

# The sentences of the summary under the question each group answers.
BRIEF_GROUPS = (
    (N_("What it holds"), ("contents", "record_key", "families", "time_span")),
    (
        N_("How complete it is"),
        (
            "complete",
            "completeness_concentrated",
            "completeness_spread",
            "duplicates",
            "repeated_information",
        ),
    ),
    (N_("What to look at first"), ("quality", "start_with")),
)
_KEY_WORDS = {
    "raw_unique": N_("{column} identifies each record: no two records share the same value."),
    "unique_after_row_deduplication": N_(
        "{column} identifies each record, once exact copies of a record are set aside."
    ),
    "unique_among_present_ids": N_(
        "{column} identifies the records that have one; some records have no value in it."
    ),
}
# The families as a reader names them.
_FAMILY_NOUNS = {
    "identifier": NP_("identifier", "identifiers"),
    "categorical": NP_("category", "categories"),
    "numeric": NP_("number", "numbers"),
    "temporal": NP_("date or time", "dates or times"),
    "contact": NP_("contact detail", "contact details"),
    "geographic": NP_("place", "places"),
    "web_network": NP_("web or network address", "web or network addresses"),
    "text": NP_("text", "texts"),
    "other": NP_("mixed or empty column", "mixed or empty columns"),
}


def brief_groups() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The groups of the summary with their questions in the language of the page."""
    return tuple((gettext(title), codes) for title, codes in BRIEF_GROUPS)


def _families_text(params: Params) -> str:
    parts = [
        plural(int(count), *_FAMILY_NOUNS.get(family, (family, family)))
        for family, count in zip(_list(params, "families"), _list(params, "counts"))
    ]
    more = _int(params, "more")
    if more:
        parts.append(plural(more, "other column", "other columns"))
    return gettext("By what they hold, the columns are {list}.").format(list=_join(parts))


def _time_text(first: Markup, p: Params) -> Markup:
    if "placeholder" in p:
        if p["placeholder"] == "last":
            return Markup(
                gettext(
                    "The dates of {column} run from {first} to {last}, apart from a far later "
                    "date that probably stands for \u201cno end date\u201d."
                )
            ).format(column=first, first=p["minimum"], last=p["next_year"])
        return Markup(
            gettext(
                "The dates of {column} run from {first} to {last}, apart from a far earlier "
                "date that probably stands for \u201cunknown\u201d."
            )
        ).format(column=first, first=p["next_year"], last=p["maximum"])
    years, days = _int(p, "years"), _int(p, "days")
    figures = {"column": first, "first": p["minimum"], "last": p["maximum"]}
    if years:
        return Markup(
            gettext("The dates of {column} run from {first} to {last}: {span}.")
        ).format(span=plural(years, "full year", "full years"), **figures)
    if days:
        return Markup(
            gettext("The dates of {column} run from {first} to {last}: {span}.")
        ).format(span=plural(days, "day", "days"), **figures)
    return Markup(gettext("The dates of {column} run from {first} to {last}.")).format(**figures)


def _duplicates_text(p: Params) -> str:
    count = _int(p, "count")
    if p.get("status") == "limited":
        if not count:
            return gettext(
                "No exact copy of a record was found before the count stopped at a limit."
            )
        return ngettext(
            "At least {count} record is an exact copy of another one; the count stopped at "
            "a limit.",
            "At least {count} records are exact copies of another one; the count stopped at "
            "a limit.",
            count,
        ).format(count=num(count))
    if not count:
        return gettext("No record is an exact copy of another one.")
    return ngettext(
        "{count} record is an exact copy of another one.",
        "{count} records are exact copies of another one.",
        count,
    ).format(count=num(count))


def _quality_text(p: Params) -> str:
    affected, of, errors = _int(p, "affected"), _int(p, "of"), _int(p, "with_errors")
    if not affected:
        return gettext(
            "The checks that ran found nothing to report in the columns, which does not "
            "prove every value right."
        )
    figures = {"affected": num(affected), "columns": plural(of, "column", "columns")}
    if errors:
        return ngettext(
            "The checks found something to look at in {affected} of {columns}; {errors} of "
            "them holds values that are wrong for their type.",
            "The checks found something to look at in {affected} of {columns}; {errors} of "
            "them hold values that are wrong for their type.",
            errors,
        ).format(errors=num(errors), **figures)
    return gettext(
        "The checks found something to look at in {affected} of {columns}, and no value "
        "proven wrong."
    ).format(**figures)


def brief_text(item: BriefItem, names: Mapping[str, str]) -> Markup:
    """One sentence of the summary; ``names`` gives the name of each column id."""
    p, ids = item.params, item.column_ids
    first = _code(names.get(ids[0], ids[0])) if ids else Markup("")
    if item.code == "contents":
        return Markup(
            gettext("The data holds <b>{records}</b>, each described by <b>{columns}</b>.")
        ).format(
            records=plural(_int(p, "records"), "record", "records"),
            columns=plural(_int(p, "columns"), "column", "columns"),
        )
    if item.code == "record_key":
        words = _KEY_WORDS.get(str(p.get("interpretation")), _KEY_WORDS["raw_unique"])
        return Markup(gettext(words)).format(column=first)
    if item.code == "families":
        return Markup("{text}").format(text=_families_text(p))
    if item.code == "time_span":
        return _time_text(first, p)
    if item.code == "complete":
        return Markup(gettext("Every cell has a value."))
    if item.code == "completeness_concentrated":
        others = _int(p, "others")
        filled = about(_float(p, "others_filled"))
        every = _float(p, "others_filled") >= 1
        figures = {
            "completeness": about(_float(p, "completeness")),
            "names": _all_names(ids, names),
            "share": gettext("all") if _float(p, "share") >= 1 else about(_float(p, "share")),
        }
        if every:
            sentence = ngettext(
                "<b>{completeness}</b> of the cells have a value. {names} carries {share} of "
                "the blanks; every other column is full.",
                "<b>{completeness}</b> of the cells have a value. {names} carry {share} of "
                "the blanks; every other column is full.",
                len(ids),
            )
        else:
            sentence = ngettext(
                "<b>{completeness}</b> of the cells have a value. {names} carries {share} of "
                "the blanks; each of the {others} others is filled at {filled} or more.",
                "<b>{completeness}</b> of the cells have a value. {names} carry {share} of "
                "the blanks; each of the {others} others is filled at {filled} or more.",
                len(ids),
            )
            figures |= {"others": num(others), "filled": filled}
        return Markup(sentence).format(**figures)
    if item.code == "completeness_spread":
        return Markup(
            gettext(
                "<b>{completeness}</b> of the cells have a value; the blanks are spread over "
                "{columns} of {total}."
            )
        ).format(
            completeness=about(_float(p, "completeness")),
            columns=num(_int(p, "columns")),
            total=plural(_int(p, "of"), "column", "columns"),
        )
    if item.code == "duplicates":
        return Markup("{text}").format(text=_duplicates_text(p))
    if item.code == "repeated_information":
        count = _int(p, "count")
        if count == 1:
            return Markup(
                gettext("{names} hold the same information: one of them is enough.")
            ).format(names=_names(ids, names))
        return Markup(
            gettext(
                "{count} columns repeat the information of another one, for example "
                "{names}: one of them is enough."
            )
        ).format(count=num(count), names=_names(ids, names))
    if item.code == "quality":
        return Markup("{text}").format(text=_quality_text(p))
    figure = priority_figure(
        str(p.get("finding")),
        _int(p, "total"),
        str(p.get("unit")),
        p.get("accuracy") == "lower_bound",
    )
    if ids:
        return Markup(gettext("Start with {figure} in {names}.")).format(
            figure=figure, names=_names(ids, names)
        )
    return Markup(gettext("Start with {figure}.")).format(figure=figure)


def _all_names(ids: Sequence[str], names: Mapping[str, str]) -> Markup:
    return _joined([_code(names.get(column_id, column_id)) for column_id in ids])


# Columns ----------------------------------------------------------------------

ROLE_WORDS = {
    "key": N_("Identifies each record: use it to find one or to join another file."),
    "reference": N_("A reference or a code, not a quantity: never add it up or average it."),
    "category": N_("A category: use it to group, count or filter the records."),
    "yes_no": N_("A yes or no: use it to split the records in two groups."),
    "constant": N_("The same value everywhere: it says nothing that tells two records apart."),
    "measure": N_("A number to compare, average or chart."),
    "whole_number": N_("A whole number: check whether it counts something or is only a code before adding it up."),
    "date": N_("A date: use it to sort the records, or to count them by month or year."),
    "time": N_("A time of day: use it to compare moments of the day."),
    "contact": N_("A way to reach someone: probably personal data, to share with care."),
    "place": N_("A place: use it to group the records by area."),
    "web": N_("A web or network address: a link to something, not a text to analyze."),
    "text": N_("Text that mostly differs from one record to the next: read it or search in it."),
    "mixed": N_("Values of several kinds: find out which one is expected before using it."),
    "empty": N_("No value at all: nothing can be learned from it."),
    "unknown": N_("No type stands out: look at its values before using it."),
}


def role_text(item: ColumnReading) -> str:
    """What a column is for, in one sentence."""
    interpretation = item.params.get("interpretation")
    if item.role == "key" and interpretation != "raw_unique":
        if interpretation == "unique_after_row_deduplication":
            return gettext(
                "Identifies each record, exact copies of a record aside: use it to find one "
                "or to join another file."
            )
        return gettext(
            "Identifies each record, for the records that have one: use it to find one or "
            "to join another file."
        )
    if item.role == "repeated_text":
        return gettext(
            "Text that repeats, {count} different values in all: it can also group the records."
        ).format(count=num(_int(item.params, "distinct")))
    return gettext(ROLE_WORDS[item.role])


def reading_lines(guide: DatasetGuide | None, column_id: str) -> list[str | Markup]:
    """The reading of one column, a sentence per line; empty without a guide."""
    items = guide.columns if guide is not None else []
    item = next((item for item in items if item.column_id == column_id), None)
    if item is None:
        return []
    return [role_text(item), *(note_text(note) for note in item.notes)]


# A placeholder date said as a remark on a column and as a clue, each a whole sentence
# with its two forms.
_PLACEHOLDER_NOTES = {
    "last": NP_(
        "{count} date is in the year {year}, while the others stop in {next_year}: "
        "probably a stand-in for a missing date.",
        "{count} dates are in the year {year}, while the others stop in {next_year}: "
        "probably a stand-in for a missing date.",
    ),
    "first": NP_(
        "{count} date is in the year {year}, while the others start in {next_year}: "
        "probably a stand-in for a missing date.",
        "{count} dates are in the year {year}, while the others start in {next_year}: "
        "probably a stand-in for a missing date.",
    ),
}
_PLACEHOLDER_CLUES = {
    "last": NP_(
        "In {column}, {count} date is in the year {year}, while the others stop in {next_year}.",
        "In {column}, {count} dates are in the year {year}, while the others stop in {next_year}.",
    ),
    "first": NP_(
        "In {column}, {count} date is in the year {year}, while the others start in {next_year}.",
        "In {column}, {count} dates are in the year {year}, while the others start in {next_year}.",
    ),
}
_AVERAGE_FAR = {
    "average_above": N_(
        "The average ({mean}) is well above the middle value ({median}): some large values "
        "pull it, so the middle value describes a typical record better."
    ),
    "average_below": N_(
        "The average ({mean}) is well below the middle value ({median}): some small values "
        "pull it, so the middle value describes a typical record better."
    ),
}


def _placeholder(
    table: dict[str, tuple[str, str]], p: Params, column: Markup | None = None
) -> Markup:
    count = _int(p, "count")
    one, many = table["last" if p.get("end") == "last" else "first"]
    return Markup(ngettext(one, many, count)).format(
        column=column if column is not None else Markup(""),
        count=num(count),
        year=_int(p, "year"),
        next_year=_int(p, "next_year"),
    )


def note_text(note: ColumnNote) -> Markup:
    """One interpretation of the values of a column."""
    p = note.params
    if note.code == "mostly_empty":
        return Markup(
            gettext("Only {share} of its cells have a value: it may apply to some records only.")
        ).format(share=about(1 - _float(p, "missing")))
    if note.code == "partly_empty":
        return Markup(
            gettext("{share} of its cells have no value, so any figure on this column leaves them out.")
        ).format(share=_sentence(about(_float(p, "missing"))))
    if note.code == "dominant_value":
        return Markup(
            gettext("Nearly always <b>{value}</b> ({share}): the other values are the exception.")
        ).format(value=p.get("value", ""), share=about(_float(p, "share")))
    if note.code == "even_values":
        return Markup(gettext("The {count} values are about equally frequent.")).format(
            count=num(_int(p, "distinct"))
        )
    if note.code in ("average_above", "average_below"):
        return Markup(gettext(_AVERAGE_FAR[note.code])).format(
            mean=plain_number(p["mean"]), median=plain_number(p["median"])
        )
    if note.code == "average_close":
        return Markup(
            gettext(
                "The average ({mean}) and the middle value ({median}) are close: either "
                "describes a typical record."
            )
        ).format(mean=plain_number(p["mean"]), median=plain_number(p["median"]))
    if note.code == "placeholder_date":
        return _placeholder(_PLACEHOLDER_NOTES, p)
    return Markup(gettext("Its values are kept out of this report by its exposure setting."))


def _sentence(text: str) -> str:
    return f"{text[0].upper()}{text[1:]}"


# Priorities -------------------------------------------------------------------

LEVEL_WORDS = {
    "fix": (N_("Fix"), N_("Values that are wrong for the type of their column")),
    "decide": (N_("Decide"), N_("Needs an answer from someone who knows the source")),
    "clean": (N_("Clean"), N_("A simple rule can tidy it without losing information")),
    "check": (N_("Check"), N_("Unusual, and possibly right")),
}
DUPLICATES_CODE = "records.duplicates"
_DUPLICATES_TITLE = N_("Duplicate records")
# By finding code: why it matters to the reader, then what to do about it.
ADVICE = {
    "temporal.invalid_calendar": (
        N_("These dates do not exist, so any count over time leaves them out."),
        N_("Correct them at the source, or empty them if the real date is lost."),
    ),
    "semantic.invalid": (
        N_("These values cannot be used for what the column is for, such as sending a message or finding an address."),
        N_("Look at the examples in Column quality, then correct or empty them."),
    ),
    "type.outside_family": (
        N_("Text in a column of numbers is left out of totals and averages, or stops an import."),
        N_("Replace each one by a number, or by an empty cell."),
    ),
    "temporal.ambiguous_date": (
        N_("03/04/2024 is 3 April for some and March 4 for others: a wrong guess moves records by months."),
        N_("Ask how the source writes its dates, then rewrite them as year-month-day."),
    ),
    "number.ambiguous": (
        N_("1,234 can be one thousand or a little more than one: a wrong guess changes the amount a thousandfold."),
        N_("Ask which decimal separator the source uses, then write every number the same way."),
    ),
    "identifier.repetition": (
        N_("If two records share an identifier, counting or joining on it counts them twice."),
        N_("Compare the records that share one: is it a copy, or a mistake in the identifier?"),
    ),
    DUPLICATES_CODE: (
        N_("The same record counted twice inflates every total."),
        N_("Keep one of each, unless the source really means two events. For a CSV file, the tabalyst dedup command does it."),
    ),
    "type.mixed": (
        N_("A column with several kinds of values cannot be sorted, added up or compared as a whole."),
        N_("Decide which kind is expected, then move or correct the others."),
    ),
    "categorical.case_variants": (
        N_("Each spelling is counted as a separate value, so groups come out split."),
        N_("Choose one spelling per value; the most frequent one is usually right."),
    ),
    "text.surrounding_whitespace": (
        N_("An invisible space makes two equal values look different to a computer."),
        N_("Remove the spaces before and after the text."),
    ),
    "text.repeated_whitespace": (
        N_("A double space makes two equal values look different to a computer."),
        N_("Replace repeated spaces by a single one."),
    ),
    "presence.empty_column": (
        N_("A column without any value may come from a failed export, or be of no use."),
        N_("Ask whether it should hold something; if not, it can be left out."),
    ),
    "values.constant_column": (
        N_("A column with a single value tells nothing about the difference between two records."),
        N_("Check that a filter did not remove the others; if not, it can be left out."),
    ),
    "pattern.minority": (
        N_("A value written unlike the others may be a typing slip, or a rare but correct case."),
        N_("Look at the examples before changing anything."),
    ),
    "length.minority": (
        N_("A value shorter or longer than nearly all the others may be cut or mistyped."),
        N_("Look at the examples before changing anything."),
    ),
}
_ADVICE_UNKNOWN = (N_("This deserves a look."), N_("See the detail in Column quality."))
# An identifier that repeats this much is rarely a mistake: it names something else.
_OFTEN_REPEATED = (
    N_("It repeats often, so it probably names something else, such as the customer of an "
    "order: then it is normal. Use another column to identify a record.")
)
# What the dates that can be read only one way say about the ambiguous ones.
_DATE_EVIDENCE = {
    "DMY": N_("The dates that are clear in these columns all put the day first, which is a good hint."),
    "MDY": N_("The dates that are clear in these columns all put the month first, which is a good hint."),
    "both": N_("The clear dates of these columns use both orders, so the file alone cannot tell."),
}


class PriorityView(NamedTuple):
    """The words of a priority."""

    level_word: str
    level_title: str
    title: str
    class_word: str
    figure: str
    share: str | None
    why: str
    action: Markup


def priority_figure(code: str, total: int, unit: str, lower_bound: bool) -> str:
    """The count of a priority with its noun: ``49,408 ambiguous dates``."""
    if code == DUPLICATES_CODE:
        text = plural(total, "duplicate record", "duplicate records")
    else:
        text = finding_label(code, total, unit)
    return gettext("at least {phrase}").format(phrase=text) if lower_bound else text


def priority_view(item: Priority, names: Mapping[str, str]) -> PriorityView:
    """The words of one priority: what it is, why it matters and what to do."""
    level, level_title = LEVEL_WORDS[item.level]
    why, action = ADVICE.get(item.code, _ADVICE_UNKNOWN)
    said = Markup("{action}").format(action=gettext(action))
    if item.code == "temporal.ambiguous_date":
        evidence = _DATE_EVIDENCE.get(str(item.params.get("order")))
        if evidence is not None:
            said += " " + gettext(evidence)
    if item.params.get("often"):
        said = Markup("{action}").format(action=gettext(_OFTEN_REPEATED))
    copies = _list(item.params, "from_copies")
    if copies:
        said += " " + Markup(
            gettext(
                "In {names} they come only from exact copies of a record: remove the copies first."
            )
        ).format(names=_names(copies, names))
    if item.code == DUPLICATES_CODE:
        title = gettext(_DUPLICATES_TITLE)
        class_word = gettext("Dataset")
    else:
        titles = SIGNAL_TITLES.get(item.code)
        title = gettext(titles[0]) if titles else item.code
        class_word = word(SIGNAL_CLASS_WORDS, item.cls, item.cls)
    if item.share is None:
        share = None
    elif item.code != DUPLICATES_CODE:
        share = gettext("{share} of the values checked").format(share=about(item.share))
    else:
        share = gettext("{share} of the records").format(share=about(item.share))
    return PriorityView(
        level_word=gettext(level),
        level_title=gettext(level_title),
        title=title,
        class_word=class_word,
        figure=priority_figure(item.code, item.total, item.unit, item.lower_bound),
        share=share,
        why=gettext(why),
        action=said,
    )


# Clues ------------------------------------------------------------------------

CLUE_TITLES = {
    "placeholder_date": N_("A date that may mean \u201cnone\u201d"),
    "rare_negative": N_("A few amounts below zero"),
    "extreme_high": N_("A value far above the others"),
    "near_miss_values": N_("Rare values close to a frequent one"),
    "empty_together": N_("Columns probably filled together"),
    "mostly_empty": N_("Columns filled for some records only"),
}
CLUE_QUESTIONS = {
    "placeholder_date": N_("Does it stand for a date that is unknown or not reached yet?"),
    "rare_negative": N_("Is it a refund or a correction, or a mistake in the sign?"),
    "extreme_high": N_("Is it a real case, or a typing mistake such as a missing decimal point?"),
    "near_miss_values": N_("Is it a real value of its own, or the frequent one mistyped?"),
    "empty_together": N_("Do they describe an event that only some records have?"),
    "mostly_empty": N_("Is a blank normal there, or was the value never collected?"),
}


def clue_titles() -> dict[str, str]:
    """The titles of the clues in the language of the page."""
    return {code: gettext(title) for code, title in CLUE_TITLES.items()}


def clue_questions() -> dict[str, str]:
    """The questions of the clues in the language of the page."""
    return {code: gettext(question) for code, question in CLUE_QUESTIONS.items()}


def clue_text(clue: Clue, names: Mapping[str, str]) -> Markup:
    """What was counted, in one sentence; the question comes after it."""
    p, ids = clue.params, clue.column_ids
    first = _code(names.get(ids[0], ids[0])) if ids else Markup("")
    if clue.code == "placeholder_date":
        return _placeholder(_PLACEHOLDER_CLUES, p, first)
    if clue.code == "rare_negative":
        count = _int(p, "count")
        return Markup(
            ngettext(
                "In {column}, {count} of {total} numbers is below zero, down to {minimum}.",
                "In {column}, {count} of {total} numbers are below zero, down to {minimum}.",
                count,
            )
        ).format(
            column=first,
            count=num(count),
            total=num(_int(p, "of")),
            minimum=plain_number(p["minimum"]),
        )
    if clue.code == "extreme_high":
        return Markup(
            gettext("In {column}, the largest value ({maximum}) is {times} times the middle one ({median}).")
        ).format(
            column=first,
            maximum=plain_number(p["maximum"]),
            times=num(_int(p, "times")),
            median=plain_number(p["median"]),
        )
    if clue.code == "near_miss_values":
        pairs = [
            Markup(gettext("<code>{value}</code> next to <code>{near}</code>")).format(
                value=value, near=near
            )
            for value, near in zip(_list(p, "values"), _list(p, "near"))
        ]
        more = _int(p, "distinct") - len(pairs)
        count = _int(p, "count")
        if more > 0:
            sentence = ngettext(
                "In {column}: {pairs}, and {more} more ({count} occurrence in all).",
                "In {column}: {pairs}, and {more} more ({count} occurrences in all).",
                count,
            )
        else:
            sentence = ngettext(
                "In {column}: {pairs} ({count} occurrence in all).",
                "In {column}: {pairs} ({count} occurrences in all).",
                count,
            )
        return Markup(sentence).format(
            column=first,
            pairs=Markup(", ").join(pairs),
            more=num(max(more, 0)),
            count=num(count),
        )
    if clue.code == "empty_together":
        return Markup(
            gettext("{names} have the same number of cells without a value ({count}).")
        ).format(names=_names(ids, names), count=num(_int(p, "count")))
    return Markup(
        ngettext(
            "{names} is empty in at least half of their cells.",
            "{names} are empty in at least half of their cells.",
            len(ids),
        )
    ).format(names=_all_names(ids, names) if len(ids) <= 6 else _names(ids, names))


# Themes and uses --------------------------------------------------------------

# Read in a context of their own: the same English words name other things in the report.
THEME_TITLES = {
    "completeness": NC_("theme", "Completeness"),
    "uniqueness": NC_("theme", "Uniqueness"),
    "validity": NC_("theme", "Validity"),
    "consistency": NC_("theme", "Consistency"),
    "rare_values": NC_("theme", "Rare values"),
}
THEME_HINTS = {
    "completeness": N_("Is anything missing?"),
    "uniqueness": N_("Is anything counted twice?"),
    "validity": N_("Is any value wrong for its column?"),
    "consistency": N_("Is the same thing always written the same way?"),
    "rare_values": N_("Does any value look unlike the others?"),
}
USE_TITLES = {
    "identify": NC_("use", "Identify"),
    "group": NC_("use", "Group"),
    "measure": NC_("use", "Measure"),
    "time": NC_("use", "Place in time"),
    "describe": NC_("use", "Describe"),
}
_THEME_NOUNS = {
    "missing.values": NP_("missing value", "missing values"),
    "presence.empty_column": NP_("empty column", "empty columns"),
}


def theme_titles() -> dict[str, str]:
    """The names of the themes in the language of the page."""
    return {code: pgettext("theme", title) for code, title in THEME_TITLES.items()}


def use_titles() -> dict[str, str]:
    """The names of the uses in the language of the page."""
    return {code: pgettext("use", title) for code, title in USE_TITLES.items()}


def theme_figure(item: ThemeFinding) -> str:
    """The count of a finding of a theme with its noun: ``28 invalid values``."""
    if item.code in _THEME_NOUNS:
        return plural(item.total, *_THEME_NOUNS[item.code])
    return priority_figure(item.code, item.total, item.unit, item.lower_bound)


# Sections ---------------------------------------------------------------------

# What each kind of use a column can have says of the columns that have it, with its
# two forms.
_ROLE_PARTS = (
    ("group", NP_("column can group the records", "columns can group the records")),
    ("measure", NP_("holds numbers", "hold numbers")),
    ("date", NP_("places them in time", "place them in time")),
    (
        "find",
        NP_("identifies or refers to something", "identify or refer to something"),
    ),
)


def _roles_text(p: Params) -> str:
    parts = [
        plural(_int(p, name), one, many) for name, (one, many) in _ROLE_PARTS if _int(p, name)
    ]
    if not parts:
        return gettext("No column has a use that its type alone can tell.")
    return gettext("{list}.").format(list=_join(parts))


def _relations_text(p: Params) -> str:
    parts = []
    if same := _int(p, "same"):
        parts.append(
            plural(
                same,
                "group of columns says the same thing",
                "groups of columns say the same thing",
            )
        )
    if exact := _int(p, "exact"):
        parts.append(
            plural(
                exact,
                "column is enough to know another one",
                "columns are each enough to know another one",
            )
        )
    if tendencies := _int(p, "tendencies"):
        parts.append(
            plural(tendencies, "link is only a tendency", "links are only tendencies")
        )
    if correlations := _int(p, "correlations"):
        parts.append(
            plural(
                correlations,
                "pair of numbers moves together",
                "pairs of numbers move together",
            )
        )
    if not parts:
        return gettext("No link between two columns stands out.")
    return gettext("{list}. A link never proves that one column causes the other.").format(
        list=_join(parts)
    )


def section_text(item: SectionReading, names: Mapping[str, str]) -> Markup:
    """The conclusion of a section for this dataset."""
    p, ids = item.params, item.column_ids
    count, of = _int(p, "count"), _int(p, "of")
    if item.code == "summary_roles":
        return Markup("{text}").format(text=_roles_text(p))
    if item.code == "column_quality_clear":
        clear = _int(p, "clear")
        if clear == of:
            return Markup(gettext("No column has an Error or an Issue."))
        return Markup(
            gettext(
                "{clear} of {columns} have no Error and no Issue; only the others are listed "
                "at first."
            )
        ).format(clear=num(clear), columns=plural(of, "column", "columns"))
    if item.code == "observations_mix":
        remarks = _int(p, "remarks")
        if remarks == of:
            return Markup(gettext("All of them are remarks, which ask for no action."))
        return Markup(
            gettext(
                "{remarks} of {lines} are remarks, which ask for no action; start with the others."
            )
        ).format(remarks=num(remarks), lines=plural(of, "line", "lines"))
    if item.code == "structure_optional":
        optional = _int(p, "optional")
        if not optional:
            return Markup(gettext("Every field is present wherever it is expected."))
        return Markup(
            gettext("{optional} of {fields} are sometimes absent: expect records of different shapes.")
        ).format(optional=num(optional), fields=plural(of, "field", "fields"))
    if item.code == "transformations_effect":
        cells = _int(p, "cells")
        if not cells:
            return Markup(gettext("No cell holds a space too many."))
        return Markup(
            gettext(
                "Removing extra spaces makes {changes} in {columns}; your file itself is never "
                "modified."
            )
        ).format(
            changes=plural(cells, "change", "changes"),
            columns=plural(_int(p, "columns"), "column", "columns"),
        )
    if item.code == "numeric_average":
        if not ids:
            return Markup(gettext("No average is far from its middle value (the median)."))
        return Markup(
            gettext(
                "In {names}, some large or small values pull the average: read the median, the "
                "middle value, instead."
            )
        ).format(names=_names(ids, names))
    if item.code == "dates_clear":
        ambiguous = _int(p, "ambiguous")
        share = _sentence(about(_float(p, "clear")))
        if not ambiguous:
            return Markup(
                gettext("{share} of the values are dates that can be read only one way.")
            ).format(share=share)
        return Markup(
            gettext(
                "{share} of the values are dates that can be read only one way; {count} could "
                "be day-month or month-day."
            )
        ).format(share=share, count=num(ambiguous))
    if item.code == "strings_fixed":
        if not ids:
            return Markup(gettext("No column has values that all share one length."))
        return Markup(
            ngettext(
                "{names} always has the same length, as codes do.",
                "{names} always have the same length, as codes do.",
                count,
            )
        ).format(names=_names(ids, names))
    if item.code == "detectors_kinds":
        if not count:
            return Markup(
                gettext("No column holds a known kind of value such as an email or a date.")
            )
        return Markup(
            ngettext(
                "{count} of {columns} holds a known kind of value, such as a date, an email or "
                "a postal code.",
                "{count} of {columns} hold a known kind of value, such as a date, an email or "
                "a postal code.",
                count,
            )
        ).format(count=num(count), columns=plural(of, "column", "columns"))
    if item.code == "patterns_single":
        if not count:
            return Markup(
                gettext("Every column described here mixes several ways of writing its values.")
            )
        return Markup(
            ngettext(
                "{names} is written in one single way; the others mix several.",
                "{names} are written in one single way; the others mix several.",
                count,
            )
        ).format(names=_names(ids, names))
    if item.code == "relationships_found":
        return Markup("{text}").format(text=_relations_text(p))
    if item.code == "insights_notable":
        notable = _int(p, "notable")
        if notable == of == 1:
            return Markup(gettext("The analysis below found something."))
        if notable == of:
            return Markup(
                gettext("Every analysis below found something; the first ones matter most.")
            )
        if not notable:
            return Markup(gettext("The analyses below ran and found nothing unusual."))
        return Markup(
            gettext(
                "{notable} of {analyses} found something; the others ran and found nothing unusual."
            )
        ).format(notable=num(notable), analyses=plural(of, "analysis", "analyses"))
    if item.code == "second_pass_medians":
        return Markup(
            gettext(
                "For {names}, the median below is estimated from ranges and can differ from the "
                "one in Column overview, which is exact: use that one."
            )
        ).format(names=_names(ids, names))
    return Markup(
        gettext(
            "{measures} stopped at a safety limit, in {columns}: the figures marked "
            "\u201cat least\u201d are minimums, not errors."
        )
    ).format(
        measures=plural(count, "measure", "measures"),
        columns=plural(_int(p, "columns"), "column", "columns"),
    )


# Relationships ----------------------------------------------------------------


_FEATURE_OF = {
    "pattern": N_("the pattern of {column}"),
    "length": N_("the length of {column}"),
    "prefix": N_("the prefix of {column}"),
}
# How often a column moves with another, by strength of the correlation and direction.
_MOVES = {
    ("strong", "up"): N_("When {first} goes up, {second} nearly always goes up."),
    ("strong", "down"): N_("When {first} goes up, {second} nearly always goes down."),
    ("moderate", "up"): N_("When {first} goes up, {second} often goes up."),
    ("moderate", "down"): N_("When {first} goes up, {second} often goes down."),
    ("weak", "up"): N_("When {first} goes up, {second} sometimes goes up."),
    ("weak", "down"): N_("When {first} goes up, {second} sometimes goes down."),
}


def relation_text(
    item: CategoricalRelation | CategoricalRelationView, names: Mapping[str, str]
) -> Markup:
    """A relation between two columns in one sentence, from its stored shares."""
    first = _code(names.get(item.category_id, item.category_id))
    target = _code(names.get(item.column_id, item.column_id))
    if item.feature == "value":
        what = target
    elif item.feature in _FEATURE_OF:
        what = Markup(gettext(_FEATURE_OF[item.feature])).format(column=target)
    else:
        what = Markup(gettext("the {feature} of {column}")).format(
            feature=item.feature, column=target
        )
    if item.purity_forward is None:
        return Markup(gettext("Knowing {first} does not tell {what}.")).format(
            first=first, what=what
        )
    if item.purity_forward >= 1:
        return Markup(
            gettext("Knowing {first} is enough to know {what}, without exception.")
        ).format(first=first, what=what)
    figures = {"first": first, "what": what, "share": about(item.purity_forward)}
    if item.baseline is None:
        sentence = gettext("Knowing {first}, you guess {what} right {share} of the time.")
    elif about(item.baseline) == about(item.purity_forward):
        sentence = gettext(
            "Knowing {first}, you guess {what} right {share} of the time, hardly better "
            "than without it."
        )
    else:
        sentence = gettext(
            "Knowing {first}, you guess {what} right {share} of the time, against "
            "{baseline} without it."
        )
        figures["baseline"] = about(item.baseline)
    return Markup(sentence).format(**figures)


def correlation_text(item: NumericCorrelationView, names: Mapping[str, str]) -> Markup:
    """How two columns of numbers move together, in one sentence."""
    first = _code(names.get(item.field_id, item.field_id))
    second = _code(names.get(item.partner_id, item.partner_id))
    if item.coefficient is None or item.tier != "primary":
        return Markup(gettext("{first} and {second} do not move together.")).format(
            first=first, second=second
        )
    way = "up" if item.coefficient > 0 else "down"
    strength = item.strength_code if item.strength_code in ("strong", "moderate") else "weak"
    return Markup(gettext(_MOVES[(strength, way)])).format(first=first, second=second)


# Glossary ---------------------------------------------------------------------

# The words of the report a newcomer meets, in alphabetical order.
GLOSSARY = (
    (
        N_("Accuracy"),
        N_("How a figure was obtained. Exact: every value was counted. At least: a safety limit stopped the count, so the real figure may be higher. Estimated or sample: worked out from part of the values."),
    ),
    (
        N_("Ambiguous date"),
        N_("A date such as 03/04/2024 that reads as 3 April or as March 4. It is not wrong, but the file alone does not say which."),
    ),
    (
        N_("Baseline and lift"),
        N_("Baseline: how often you would guess right without any help. Lift: how many percentage points another column adds to that."),
    ),
    (N_("Completeness"), N_("The share of cells that have a value.")),
    (
        N_("Cram\u00e9r\u2019s V"),
        N_("How strongly two categories go together, from 0 (not at all) to 1 (one gives the other)."),
    ),
    (
        N_("Dataset, record, column"),
        N_("A dataset is a table. A record is one of its rows, usually one person, contract or event. A column holds the same piece of information for every record."),
    ),
    (
        N_("Detector"),
        N_("A test that recognizes a known kind of value by its shape: an email, a date, a postal code. It does not check that the address or the person exists."),
    ),
    (N_("Distinct values"), N_("How many different values a column holds, each counted once.")),
    (
        N_("Error and Issue"),
        N_("Error: the value is wrong for the type of its column. Issue: the value is unusual or unclear and needs a look; it may be right."),
    ),
    (
        N_("Family and type"),
        N_("What a column holds, first broadly (a number, a date, a category), then precisely (a currency, a postal code)."),
    ),
    (
        N_("Functional dependency"),
        N_("Knowing one column is enough to know the other, as a postal code gives a province."),
    ),
    (
        N_("Mean"),
        N_("The usual average: the total divided by the number of values. A few extreme values can move it a lot."),
    ),
    (
        N_("Median"),
        N_("The middle value: half of the values are below it, half above. Extreme values hardly move it."),
    ),
    (
        N_("Missing value"),
        N_("A cell without information: empty, or holding a marker such as N/A."),
    ),
    (
        N_("Outlier"),
        N_("A value far from most of the others. It may be a mistake or a real exceptional case."),
    ),
    (
        N_("Pattern"),
        N_("The way a value is written, with 9 for a digit and A for a capital letter: K1A 0B1 is A9A 9A9."),
    ),
    (N_("Purity"), N_("How often the most common match holds. 100%: no exception.")),
    (
        N_("Quartiles"),
        N_("Three values that cut the sorted numbers in four equal parts. Half of the values are between the first and the third."),
    ),
    (
        N_("Salience"),
        N_("The rank given to an insight, from 0 (nothing unusual) to 1, to show the most telling ones first."),
    ),
    (
        N_("Scan and second pass"),
        N_("The scan reads the whole file once. The second pass reads it again to compute what the first reading could only estimate."),
    ),
    (
        N_("Spelling variants"),
        N_("Values that differ only by capitals, accents or spaces, such as Quebec and QUEBEC."),
    ),
    (
        N_("Standard deviation"),
        N_("How far the values usually are from the average: small when they are alike, large when they are spread out."),
    ),
)


def glossary() -> list[tuple[str, str]]:
    """The glossary in the language of the page, its terms in alphabetical order."""
    terms = [(gettext(term), gettext(text)) for term, text in GLOSSARY]
    return sorted(terms, key=lambda entry: entry[0].casefold())
