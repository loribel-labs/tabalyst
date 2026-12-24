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

from tabalyst.i18n import num, num_text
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
)
from tabalyst.report_labels import (
    FEATURE_WORDS,
    SIGNAL_CLASS_WORDS,
    SIGNAL_TITLES,
    _code,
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
        return f"less than {num_text('1%')}"
    return f"more than {num_text('99%')}" if percent > 99 else num_text(f"{percent}%")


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
    return f"{', '.join(parts[:-1])} and {parts[-1]}"


# Summary ----------------------------------------------------------------------

# The sentences of the summary under the question each group answers.
BRIEF_GROUPS = (
    ("What it holds", ("contents", "record_key", "families", "time_span")),
    (
        "How complete it is",
        (
            "complete",
            "completeness_concentrated",
            "completeness_spread",
            "duplicates",
            "repeated_information",
        ),
    ),
    ("What to look at first", ("quality", "start_with")),
)
_KEY_WORDS = {
    "raw_unique": "{} identifies each record: no two records share the same value.",
    "unique_after_row_deduplication": (
        "{} identifies each record, once exact copies of a record are set aside."
    ),
    "unique_among_present_ids": (
        "{} identifies the records that have one; some records have no value in it."
    ),
}
# The families as a reader names them.
_FAMILY_NOUNS = {
    "identifier": ("identifier", "identifiers"),
    "categorical": ("category", "categories"),
    "numeric": ("number", "numbers"),
    "temporal": ("date or time", "dates or times"),
    "contact": ("contact detail", "contact details"),
    "geographic": ("place", "places"),
    "web_network": ("web or network address", "web or network addresses"),
    "text": ("text", "texts"),
    "other": ("mixed or empty column", "mixed or empty columns"),
}


def _families_text(params: Params) -> str:
    parts = [
        plural(int(count), *_FAMILY_NOUNS.get(family, (family, family)))
        for family, count in zip(_list(params, "families"), _list(params, "counts"))
    ]
    more = _int(params, "more")
    if more:
        parts.append(plural(more, "other column", "other columns"))
    return f"By what they hold, the columns are {_join(parts)}."


def _time_text(first: Markup, p: Params) -> Markup:
    if "placeholder" in p:
        if p["placeholder"] == "last":
            return Markup(
                "The dates of {} run from {} to {}, apart from a far later date that "
                "probably stands for \u201cno end date\u201d."
            ).format(first, p["minimum"], p["next_year"])
        return Markup(
            "The dates of {} run from {} to {}, apart from a far earlier date that "
            "probably stands for \u201cunknown\u201d."
        ).format(first, p["next_year"], p["maximum"])
    years, days = _int(p, "years"), _int(p, "days")
    span = ""
    if years:
        span = f": {plural(years, 'full year', 'full years')}"
    elif days:
        span = f": {plural(days, 'day', 'days')}"
    return Markup("The dates of {} run from {} to {}{}.").format(
        first, p["minimum"], p["maximum"], span
    )


def _duplicates_text(p: Params) -> str:
    count = _int(p, "count")
    if p.get("status") == "limited":
        return (
            f"At least {plural(count, 'record is an exact copy', 'records are exact copies')}"
            " of another one; the count stopped at a limit."
            if count
            else "No exact copy of a record was found before the count stopped at a limit."
        )
    if not count:
        return "No record is an exact copy of another one."
    return f"{plural(count, 'record is an exact copy', 'records are exact copies')} of another one."


def _quality_text(p: Params) -> str:
    affected, of, errors = _int(p, "affected"), _int(p, "of"), _int(p, "with_errors")
    if not affected:
        text = "The checks that ran found nothing to report in the columns"
        return f"{text}, which does not prove every value right."
    text = f"The checks found something to look at in {num(affected)} of {plural(of, 'column', 'columns')}"
    if errors:
        verb = "holds" if errors == 1 else "hold"
        return (
            f"{text}; {num(errors)} of them {verb} values that are wrong for their type."
        )
    return f"{text}, and no value proven wrong."


def brief_text(item: BriefItem, names: Mapping[str, str]) -> Markup:
    """One sentence of the summary; ``names`` gives the name of each column id."""
    p, ids = item.params, item.column_ids
    first = _code(names.get(ids[0], ids[0])) if ids else Markup("")
    if item.code == "contents":
        return Markup("The data holds <b>{}</b>, each described by <b>{}</b>.").format(
            plural(_int(p, "records"), "record", "records"),
            plural(_int(p, "columns"), "column", "columns"),
        )
    if item.code == "record_key":
        words = _KEY_WORDS.get(str(p.get("interpretation")), _KEY_WORDS["raw_unique"])
        return Markup(words).format(first)
    if item.code == "families":
        return Markup("{}").format(_families_text(p))
    if item.code == "time_span":
        return _time_text(first, p)
    if item.code == "complete":
        return Markup("Every cell has a value.")
    if item.code == "completeness_concentrated":
        verb = "carries" if len(ids) == 1 else "carry"
        others = _int(p, "others")
        filled = about(_float(p, "others_filled"))
        rest = (
            "every other column is full"
            if _float(p, "others_filled") >= 1
            else f"each of the {num(others)} others is filled at {filled} or more"
        )
        return Markup(
            "<b>{}</b> of the cells have a value. {} {} {} of the blanks; {}."
        ).format(
            about(_float(p, "completeness")),
            _all_names(ids, names),
            verb,
            "all" if _float(p, "share") >= 1 else about(_float(p, "share")),
            rest,
        )
    if item.code == "completeness_spread":
        return Markup(
            "<b>{}</b> of the cells have a value; the blanks are spread over {} of {}."
        ).format(
            about(_float(p, "completeness")),
            num(_int(p, "columns")),
            plural(_int(p, "of"), "column", "columns"),
        )
    if item.code == "duplicates":
        return Markup("{}").format(_duplicates_text(p))
    if item.code == "repeated_information":
        count = _int(p, "count")
        if count == 1:
            return Markup(
                "{} hold the same information: one of them is enough."
            ).format(_names(ids, names))
        return Markup(
            "{} the information of another one, for example {}: one of them is enough."
        ).format(plural(count, "column repeats", "columns repeat"), _names(ids, names))
    if item.code == "quality":
        return Markup("{}").format(_quality_text(p))
    figure = priority_figure(
        str(p.get("finding")),
        _int(p, "total"),
        str(p.get("unit")),
        p.get("accuracy") == "lower_bound",
    )
    where = Markup(" in {}").format(_names(ids, names)) if ids else Markup("")
    return Markup("Start with {}{}.").format(figure, where)


def _all_names(ids: Sequence[str], names: Mapping[str, str]) -> Markup:
    parts = [_code(names.get(column_id, column_id)) for column_id in ids]
    if len(parts) == 1:
        return parts[0]
    return Markup(", ").join(parts[:-1]) + Markup(" and ") + parts[-1]


# Columns ----------------------------------------------------------------------

ROLE_WORDS = {
    "key": "Identifies each record: use it to find one or to join another file.",
    "reference": "A reference or a code, not a quantity: never add it up or average it.",
    "category": "A category: use it to group, count or filter the records.",
    "yes_no": "A yes or no: use it to split the records in two groups.",
    "constant": "The same value everywhere: it says nothing that tells two records apart.",
    "measure": "A number to compare, average or chart.",
    "whole_number": "A whole number: check whether it counts something or is only a code before adding it up.",
    "date": "A date: use it to sort the records, or to count them by month or year.",
    "time": "A time of day: use it to compare moments of the day.",
    "contact": "A way to reach someone: probably personal data, to share with care.",
    "place": "A place: use it to group the records by area.",
    "web": "A web or network address: a link to something, not a text to analyze.",
    "text": "Text that mostly differs from one record to the next: read it or search in it.",
    "mixed": "Values of several kinds: find out which one is expected before using it.",
    "empty": "No value at all: nothing can be learned from it.",
    "unknown": "No type stands out: look at its values before using it.",
}


def role_text(item: ColumnReading) -> str:
    """What a column is for, in one sentence."""
    if item.role == "key" and item.params.get("interpretation") != "raw_unique":
        rest = (
            "exact copies of a record aside"
            if item.params.get("interpretation") == "unique_after_row_deduplication"
            else "for the records that have one"
        )
        return f"Identifies each record, {rest}: use it to find one or to join another file."
    if item.role == "repeated_text":
        return (
            f"Text that repeats, {num(_int(item.params, 'distinct'))} different values in all: "
            "it can also group the records."
        )
    return ROLE_WORDS[item.role]


def reading_lines(guide: DatasetGuide | None, column_id: str) -> list[str | Markup]:
    """The reading of one column, a sentence per line; empty without a guide."""
    items = guide.columns if guide is not None else []
    item = next((item for item in items if item.column_id == column_id), None)
    if item is None:
        return []
    return [role_text(item), *(note_text(note) for note in item.notes)]


def _placeholder_text(p: Params) -> str:
    count, year = _int(p, "count"), _int(p, "year")
    last = p.get("end") == "last"
    verb = "is" if count == 1 else "are"
    return (
        f"{plural(count, 'date', 'dates')} {verb} in the year {year}, while the others "
        f"{'stop' if last else 'start'} in {_int(p, 'next_year')}"
    )


def note_text(note: ColumnNote) -> Markup:
    """One interpretation of the values of a column."""
    p = note.params
    if note.code == "mostly_empty":
        return Markup(
            "Only {} of its cells have a value: it may apply to some records only."
        ).format(about(1 - _float(p, "missing")))
    if note.code == "partly_empty":
        return Markup(
            "{} of its cells have no value, so any figure on this column leaves them out."
        ).format(_sentence(about(_float(p, "missing"))))
    if note.code == "dominant_value":
        return Markup(
            "Nearly always <b>{}</b> ({}): the other values are the exception."
        ).format(p.get("value", ""), about(_float(p, "share")))
    if note.code == "even_values":
        return Markup("The {} values are about equally frequent.").format(
            num(_int(p, "distinct"))
        )
    if note.code in ("average_above", "average_below"):
        way, side = (
            ("large", "above") if note.code == "average_above" else ("small", "below")
        )
        return Markup(
            "The average ({}) is well {} the middle value ({}): some {} values pull it, "
            "so the middle value describes a typical record better."
        ).format(plain_number(p["mean"]), side, plain_number(p["median"]), way)
    if note.code == "average_close":
        return Markup(
            "The average ({}) and the middle value ({}) are close: either describes a typical record."
        ).format(plain_number(p["mean"]), plain_number(p["median"]))
    if note.code == "placeholder_date":
        return Markup("{}: probably a stand-in for a missing date.").format(
            _placeholder_text(p)
        )
    return Markup("Its values are kept out of this report by its exposure setting.")


def _sentence(text: str) -> str:
    return f"{text[0].upper()}{text[1:]}"


# Priorities -------------------------------------------------------------------

LEVEL_WORDS = {
    "fix": ("Fix", "Values that are wrong for the type of their column"),
    "decide": ("Decide", "Needs an answer from someone who knows the source"),
    "clean": ("Clean", "A simple rule can tidy it without losing information"),
    "check": ("Check", "Unusual, and possibly right"),
}
DUPLICATES_CODE = "records.duplicates"
_DUPLICATES_TITLE = "Duplicate records"
# By finding code: why it matters to the reader, then what to do about it.
ADVICE = {
    "temporal.invalid_calendar": (
        "These dates do not exist, so any count over time leaves them out.",
        "Correct them at the source, or empty them if the real date is lost.",
    ),
    "semantic.invalid": (
        "These values cannot be used for what the column is for, such as sending a message or finding an address.",
        "Look at the examples in Column quality, then correct or empty them.",
    ),
    "type.outside_family": (
        "Text in a column of numbers is left out of totals and averages, or stops an import.",
        "Replace each one by a number, or by an empty cell.",
    ),
    "temporal.ambiguous_date": (
        "03/04/2024 is 3 April for some and March 4 for others: a wrong guess moves records by months.",
        "Ask how the source writes its dates, then rewrite them as year-month-day.",
    ),
    "number.ambiguous": (
        "1,234 can be one thousand or a little more than one: a wrong guess changes the amount a thousandfold.",
        "Ask which decimal separator the source uses, then write every number the same way.",
    ),
    "identifier.repetition": (
        "If two records share an identifier, counting or joining on it counts them twice.",
        "Compare the records that share one: is it a copy, or a mistake in the identifier?",
    ),
    DUPLICATES_CODE: (
        "The same record counted twice inflates every total.",
        "Keep one of each, unless the source really means two events. For a CSV file, the tabalyst dedup command does it.",
    ),
    "type.mixed": (
        "A column with several kinds of values cannot be sorted, added up or compared as a whole.",
        "Decide which kind is expected, then move or correct the others.",
    ),
    "categorical.case_variants": (
        "Each spelling is counted as a separate value, so groups come out split.",
        "Choose one spelling per value; the most frequent one is usually right.",
    ),
    "text.surrounding_whitespace": (
        "An invisible space makes two equal values look different to a computer.",
        "Remove the spaces before and after the text.",
    ),
    "text.repeated_whitespace": (
        "A double space makes two equal values look different to a computer.",
        "Replace repeated spaces by a single one.",
    ),
    "presence.empty_column": (
        "A column without any value may come from a failed export, or be of no use.",
        "Ask whether it should hold something; if not, it can be left out.",
    ),
    "values.constant_column": (
        "A column with a single value tells nothing about the difference between two records.",
        "Check that a filter did not remove the others; if not, it can be left out.",
    ),
    "pattern.minority": (
        "A value written unlike the others may be a typing slip, or a rare but correct case.",
        "Look at the examples before changing anything.",
    ),
    "length.minority": (
        "A value shorter or longer than nearly all the others may be cut or mistyped.",
        "Look at the examples before changing anything.",
    ),
}
_ADVICE_UNKNOWN = ("This deserves a look.", "See the detail in Column quality.")
# An identifier that repeats this much is rarely a mistake: it names something else.
_OFTEN_REPEATED = (
    "It repeats often, so it probably names something else, such as the customer of an "
    "order: then it is normal. Use another column to identify a record."
)
# What the dates that can be read only one way say about the ambiguous ones.
_DATE_EVIDENCE = {
    "DMY": " The dates that are clear in these columns all put the day first, which is a good hint.",
    "MDY": " The dates that are clear in these columns all put the month first, which is a good hint.",
    "both": " The clear dates of these columns use both orders, so the file alone cannot tell.",
    "none": "",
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
    return f"at least {text}" if lower_bound else text


def priority_view(item: Priority, names: Mapping[str, str]) -> PriorityView:
    """The words of one priority: what it is, why it matters and what to do."""
    word, title = LEVEL_WORDS[item.level]
    why, action = ADVICE.get(item.code, _ADVICE_UNKNOWN)
    said = Markup("{}").format(action)
    if item.code == "temporal.ambiguous_date":
        said += _DATE_EVIDENCE.get(str(item.params.get("order")), "")
    if item.params.get("often"):
        said = Markup("{}").format(_OFTEN_REPEATED)
    copies = _list(item.params, "from_copies")
    if copies:
        said += Markup(
            " In {} they come only from exact copies of a record: remove the copies first."
        ).format(_names(copies, names))
    return PriorityView(
        level_word=word,
        level_title=title,
        title=_DUPLICATES_TITLE
        if item.code == DUPLICATES_CODE
        else SIGNAL_TITLES.get(item.code, (item.code,))[0],
        class_word="Dataset"
        if item.code == DUPLICATES_CODE
        else SIGNAL_CLASS_WORDS.get(item.cls, item.cls),
        figure=priority_figure(item.code, item.total, item.unit, item.lower_bound),
        share=None
        if item.share is None
        else f"{about(item.share)} of the values checked"
        if item.code != DUPLICATES_CODE
        else f"{about(item.share)} of the records",
        why=why,
        action=said,
    )


# Clues ------------------------------------------------------------------------

CLUE_TITLES = {
    "placeholder_date": "A date that may mean \u201cnone\u201d",
    "rare_negative": "A few amounts below zero",
    "extreme_high": "A value far above the others",
    "near_miss_values": "Rare values close to a frequent one",
    "empty_together": "Columns probably filled together",
    "mostly_empty": "Columns filled for some records only",
}
CLUE_QUESTIONS = {
    "placeholder_date": "Does it stand for a date that is unknown or not reached yet?",
    "rare_negative": "Is it a refund or a correction, or a mistake in the sign?",
    "extreme_high": "Is it a real case, or a typing mistake such as a missing decimal point?",
    "near_miss_values": "Is it a real value of its own, or the frequent one mistyped?",
    "empty_together": "Do they describe an event that only some records have?",
    "mostly_empty": "Is a blank normal there, or was the value never collected?",
}


def clue_text(clue: Clue, names: Mapping[str, str]) -> Markup:
    """What was counted, in one sentence; the question comes after it."""
    p, ids = clue.params, clue.column_ids
    first = _code(names.get(ids[0], ids[0])) if ids else Markup("")
    if clue.code == "placeholder_date":
        return Markup("In {}, {}.").format(first, _placeholder_text(p))
    if clue.code == "rare_negative":
        count = _int(p, "count")
        return Markup("In {}, {} of {} numbers {} below zero, down to {}.").format(
            first,
            num(count),
            num(_int(p, "of")),
            "is" if count == 1 else "are",
            plain_number(p["minimum"]),
        )
    if clue.code == "extreme_high":
        return Markup(
            "In {}, the largest value ({}) is {} times the middle one ({})."
        ).format(
            first,
            plain_number(p["maximum"]),
            num(_int(p, "times")),
            plain_number(p["median"]),
        )
    if clue.code == "near_miss_values":
        pairs = [
            Markup("<code>{}</code> next to <code>{}</code>").format(value, near)
            for value, near in zip(_list(p, "values"), _list(p, "near"))
        ]
        more = _int(p, "distinct") - len(pairs)
        tail = f", and {num(more)} more" if more > 0 else ""
        return Markup("In {}: {}{} ({}).").format(
            first,
            Markup(", ").join(pairs),
            tail,
            plural(_int(p, "count"), "occurrence in all", "occurrences in all"),
        )
    if clue.code == "empty_together":
        return Markup("{} have the same number of cells without a value ({}).").format(
            _names(ids, names), num(_int(p, "count"))
        )
    return Markup("{} {} empty in at least half of their cells.").format(
        _all_names(ids, names) if len(ids) <= 6 else _names(ids, names),
        "is" if len(ids) == 1 else "are",
    )


# Sections ---------------------------------------------------------------------


def _roles_text(p: Params) -> str:
    parts = [
        plural(_int(p, name), one, many)
        for name, one, many in (
            ("group", "column can group the records", "columns can group the records"),
            ("measure", "holds numbers", "hold numbers"),
            ("date", "places them in time", "place them in time"),
            (
                "find",
                "identifies or refers to something",
                "identify or refer to something",
            ),
        )
        if _int(p, name)
    ]
    if not parts:
        return "No column has a use that its type alone can tell."
    return f"{_join(parts)}."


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
        return "No link between two columns stands out."
    return f"{_join(parts)}. A link never proves that one column causes the other."


def section_text(item: SectionReading, names: Mapping[str, str]) -> Markup:
    """The conclusion of a section for this dataset."""
    p, ids = item.params, item.column_ids
    count, of = _int(p, "count"), _int(p, "of")
    if item.code == "summary_roles":
        return Markup("{}").format(_roles_text(p))
    if item.code == "column_quality_clear":
        clear = _int(p, "clear")
        if clear == of:
            return Markup("No column has an Error or an Issue.")
        return Markup(
            "{} of {} have no Error and no Issue; only the others are listed at first."
        ).format(num(clear), plural(of, "column", "columns"))
    if item.code == "observations_mix":
        remarks = _int(p, "remarks")
        if remarks == of:
            return Markup("All of them are remarks, which ask for no action.")
        return Markup(
            "{} of {} are remarks, which ask for no action; start with the others."
        ).format(num(remarks), plural(of, "line", "lines"))
    if item.code == "structure_optional":
        optional = _int(p, "optional")
        if not optional:
            return Markup("Every field is present wherever it is expected.")
        return Markup(
            "{} of {} are sometimes absent: expect records of different shapes."
        ).format(num(optional), plural(of, "field", "fields"))
    if item.code == "transformations_effect":
        cells = _int(p, "cells")
        if not cells:
            return Markup("No cell holds a space too many.")
        return Markup(
            "Removing extra spaces makes {} in {}; your file itself is never modified."
        ).format(
            plural(cells, "change", "changes"),
            plural(_int(p, "columns"), "column", "columns"),
        )
    if item.code == "numeric_average":
        if not ids:
            return Markup("No average is far from its middle value (the median).")
        return Markup(
            "In {}, some large or small values pull the average: read the median, the middle value, instead."
        ).format(_names(ids, names))
    if item.code == "dates_clear":
        ambiguous = _int(p, "ambiguous")
        text = f"{_sentence(about(_float(p, 'clear')))} of the values are dates that can be read only one way"
        if not ambiguous:
            return Markup("{}.").format(text)
        return Markup("{}; {} could be day-month or month-day.").format(
            text, num(ambiguous)
        )
    if item.code == "strings_fixed":
        if not ids:
            return Markup("No column has values that all share one length.")
        return Markup("{} always {} the same length, as codes do.").format(
            _names(ids, names), "has" if count == 1 else "have"
        )
    if item.code == "detectors_kinds":
        if not count:
            return Markup(
                "No column holds a known kind of value such as an email or a date."
            )
        return Markup(
            "{} of {} {} a known kind of value, such as a date, an email or a postal code."
        ).format(
            num(count),
            plural(of, "column", "columns"),
            "holds" if count == 1 else "hold",
        )
    if item.code == "patterns_single":
        if not count:
            return Markup(
                "Every column described here mixes several ways of writing its values."
            )
        return Markup(
            "{} {} written in one single way; the others mix several."
        ).format(_names(ids, names), "is" if count == 1 else "are")
    if item.code == "relationships_found":
        return Markup("{}").format(_relations_text(p))
    if item.code == "insights_notable":
        notable = _int(p, "notable")
        if notable == of == 1:
            return Markup("The analysis below found something.")
        if notable == of:
            return Markup(
                "Every analysis below found something; the first ones matter most."
            )
        if not notable:
            return Markup("The analyses below ran and found nothing unusual.")
        return Markup(
            "{} of {} found something; the others ran and found nothing unusual."
        ).format(num(notable), plural(of, "analysis", "analyses"))
    if item.code == "second_pass_medians":
        return Markup(
            "For {}, the median below is estimated from ranges and can differ from the one in "
            "Column overview, which is exact: use that one."
        ).format(_names(ids, names))
    return Markup(
        "{} stopped at a safety limit, in {}: the figures marked \u201cat least\u201d are "
        "minimums, not errors."
    ).format(
        plural(count, "measure", "measures"),
        plural(_int(p, "columns"), "column", "columns"),
    )


# Relationships ----------------------------------------------------------------


def relation_text(
    item: CategoricalRelation | CategoricalRelationView, names: Mapping[str, str]
) -> Markup:
    """A relation between two columns in one sentence, from its stored shares."""
    first = _code(names.get(item.category_id, item.category_id))
    target = _code(names.get(item.column_id, item.column_id))
    what = (
        target
        if item.feature == "value"
        else Markup("the {} of {}").format(
            FEATURE_WORDS.get(item.feature, item.feature), target
        )
    )
    if item.purity_forward is None:
        return Markup("Knowing {} does not tell {}.").format(first, what)
    if item.purity_forward >= 1:
        return Markup("Knowing {} is enough to know {}, without exception.").format(
            first, what
        )
    text = Markup("Knowing {}, you guess {} right {} of the time").format(
        first, what, about(item.purity_forward)
    )
    if item.baseline is None:
        return text + "."
    if about(item.baseline) == about(item.purity_forward):
        return text + ", hardly better than without it."
    return text + Markup(", against {} without it.").format(about(item.baseline))


def correlation_text(item: NumericCorrelationView, names: Mapping[str, str]) -> Markup:
    """How two columns of numbers move together, in one sentence."""
    first = _code(names.get(item.field_id, item.field_id))
    second = _code(names.get(item.partner_id, item.partner_id))
    if item.coefficient is None or item.tier != "primary":
        return Markup("{} and {} do not move together.").format(first, second)
    way = "up" if item.coefficient > 0 else "down"
    word = {"strong": "nearly always", "moderate": "often"}.get(
        item.strength_code or "", "sometimes"
    )
    return Markup("When {} goes up, {} {} goes {}.").format(first, second, word, way)


# Glossary ---------------------------------------------------------------------

# The words of the report a newcomer meets, in alphabetical order.
GLOSSARY = (
    (
        "Accuracy",
        "How a figure was obtained. Exact: every value was counted. At least: a safety limit stopped the count, so the real figure may be higher. Estimated or sample: worked out from part of the values.",
    ),
    (
        "Ambiguous date",
        "A date such as 03/04/2024 that reads as 3 April or as March 4. It is not wrong, but the file alone does not say which.",
    ),
    (
        "Baseline and lift",
        "Baseline: how often you would guess right without any help. Lift: how many percentage points another column adds to that.",
    ),
    ("Completeness", "The share of cells that have a value."),
    (
        "Cram\u00e9r\u2019s V",
        "How strongly two categories go together, from 0 (not at all) to 1 (one gives the other).",
    ),
    (
        "Dataset, record, column",
        "A dataset is a table. A record is one of its rows, usually one person, contract or event. A column holds the same piece of information for every record.",
    ),
    (
        "Detector",
        "A test that recognizes a known kind of value by its shape: an email, a date, a postal code. It does not check that the address or the person exists.",
    ),
    ("Distinct values", "How many different values a column holds, each counted once."),
    (
        "Error and Issue",
        "Error: the value is wrong for the type of its column. Issue: the value is unusual or unclear and needs a look; it may be right.",
    ),
    (
        "Family and type",
        "What a column holds, first broadly (a number, a date, a category), then precisely (a currency, a postal code).",
    ),
    (
        "Functional dependency",
        "Knowing one column is enough to know the other, as a postal code gives a province.",
    ),
    (
        "Mean",
        "The usual average: the total divided by the number of values. A few extreme values can move it a lot.",
    ),
    (
        "Median",
        "The middle value: half of the values are below it, half above. Extreme values hardly move it.",
    ),
    (
        "Missing value",
        "A cell without information: empty, or holding a marker such as N/A.",
    ),
    (
        "Outlier",
        "A value far from most of the others. It may be a mistake or a real exceptional case.",
    ),
    (
        "Pattern",
        "The way a value is written, with 9 for a digit and A for a capital letter: K1A 0B1 is A9A 9A9.",
    ),
    ("Purity", "How often the most common match holds. 100%: no exception."),
    (
        "Quartiles",
        "Three values that cut the sorted numbers in four equal parts. Half of the values are between the first and the third.",
    ),
    (
        "Salience",
        "The rank given to an insight, from 0 (nothing unusual) to 1, to show the most telling ones first.",
    ),
    (
        "Scan and second pass",
        "The scan reads the whole file once. The second pass reads it again to compute what the first reading could only estimate.",
    ),
    (
        "Spelling variants",
        "Values that differ only by capitals, accents or spaces, such as Quebec and QUEBEC.",
    ),
    (
        "Standard deviation",
        "How far the values usually are from the average: small when they are alike, large when they are spread out.",
    ),
)
