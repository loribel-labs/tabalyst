# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The words of the Data highlights and the bars of the Key distributions (contract
understand.md 5 and 6)."""

from types import SimpleNamespace

from tabalyst.report_labels import highlight_text
from tabalyst.report_understand import _histogram, _periods, _span
from tabalyst.report_understand_models import (
    Distribution,
    Highlight,
    HighlightTarget,
    SkippedDistribution,
)
from tabalyst.scanner.secondpass.models import (
    BinnedHistogram,
    DenseHistogram,
    ValueCountNumber,
)

NAMES = {"c1": "customer_id", "c2": "province", "c3": "start_date", "c4": "a", "c5": "b"}


def _item(code: str, ids: list[str], **params: object) -> Highlight:
    return Highlight(
        code=code,  # type: ignore[arg-type]
        column_ids=ids,
        params=params,  # type: ignore[arg-type]
        target=HighlightTarget(section="summary"),
    )


def test_a_span_counts_whole_years_and_days() -> None:
    assert _span("2016-09-18", "2027-08-15") == (10, 3983)
    assert _span("2026-01-01", "2026-04-01") == (0, 90)
    assert _span("2026", "2027") is None


def test_a_short_time_span_is_worded_in_days() -> None:
    item = _item("temporal_coverage", ["c3"], minimum="2026-01-01", maximum="2026-04-01", years=0, days=90)
    assert str(highlight_text(item, NAMES)) == (
        "<code>start_date</code> runs from 2026-01-01 to 2026-04-01, spanning 90 days."
    )


def test_a_feature_relation_names_the_feature() -> None:
    item = _item("determined_by", ["c2", "c1"], feature="prefix", rows_examined=1200)
    assert str(highlight_text(item, NAMES)) == (
        "<code>province</code> determines the prefix of <code>customer_id</code>"
        " in each of the 1,200 records examined."
    )


def test_values_of_a_highlight_are_escaped() -> None:
    item = _item("category_concentration", ["c2"], values=["<b>", "x"], share=0.75)
    text = str(highlight_text(item, NAMES))
    assert "&lt;b&gt;" in text and "75.00%" in text


def test_a_further_measure_is_worded_like_the_main_one() -> None:
    item = _item("measure", ["c4"], minimum=1, median=5, maximum=9)
    assert str(highlight_text(item, NAMES)) == (
        "<code>a</code> ranges from 1 to 9, with a median of 5."
    )


def test_a_long_list_of_columns_ends_with_a_count() -> None:
    item = _item("constant_columns", ["c1", "c2", "c3", "c4", "c5"], count=5, of=9)
    assert str(highlight_text(item, NAMES)) == (
        "<code>customer_id</code>, <code>province</code>, <code>start_date</code>"
        " and 2 more each hold a single value."
    )


# Key distributions (contract understand.md 6) -----------------------------------


def _analyses(result: object) -> SimpleNamespace:
    item = SimpleNamespace(
        analyzer="numeric_histogram", dataset="rows", field="c", status="complete", result=result
    )
    return SimpleNamespace(deep=SimpleNamespace(analyses=[item]))


def test_dense_counts_are_grouped_into_at_most_twelve_equal_ranges() -> None:
    dense = DenseHistogram.model_construct(
        count=30,
        min=1,
        max=30,
        values=[ValueCountNumber(value=v, count=1) for v in range(1, 31)],
    )
    found = _histogram(SimpleNamespace(id="rows"), "c", _analyses(dense))  # type: ignore[arg-type]
    assert isinstance(found, Distribution)
    assert len(found.bars) <= 12
    assert [(b.start, b.end) for b in found.bars[:2]] == [(1, 3), (4, 6)]
    assert sum(b.count for b in found.bars) == 30


def test_linear_bins_are_grouped_by_a_divisor_of_their_number() -> None:
    bins = BinnedHistogram.model_construct(
        strategy="linear",
        count=100,
        edges=list(range(101)),
        counts=[1] * 100,
    )
    found = _histogram(SimpleNamespace(id="rows"), "c", _analyses(bins))  # type: ignore[arg-type]
    assert isinstance(found, Distribution)
    assert len(found.bars) == 10 and found.bars[0].end == 10
    assert all(b.relative == 1.0 for b in found.bars)


def _view(years: list[tuple[int, int]]) -> SimpleNamespace:
    kind = SimpleNamespace(years=[SimpleNamespace(year=y, count=n) for y, n in years])
    temporal = SimpleNamespace(status="complete", value=SimpleNamespace(kinds=[kind]))
    return SimpleNamespace(columns=[SimpleNamespace(id="c", field=SimpleNamespace(temporal=temporal))])


def test_more_than_thirty_years_are_grouped_by_five() -> None:
    found = _periods(_view([(1941, 2), (1990, 3), (2008, 1)]), "c")  # type: ignore[arg-type]
    assert isinstance(found, Distribution) and found.period == "5y"
    assert found.bars[0].label == "1940-1944" and found.bars[0].count == 2


def test_a_single_year_is_not_drawn() -> None:
    found = _periods(_view([(2025, 60)]), "c")  # type: ignore[arg-type]
    assert found == SkippedDistribution(kind="periods", column_id="c", reason="single_year")


def test_a_single_value_left_is_drawn_as_a_bar() -> None:
    from tabalyst.report_understand import _categories

    pairs = [(f"v{n}", 10 - n) for n in range(6)]
    column = SimpleNamespace(
        id="c",
        position=1,
        missing_count=0,
        exposure=None,
        classification=SimpleNamespace(family="categorical", type="enum"),
        summary=SimpleNamespace(values=SimpleNamespace(selection="complete", values=pairs)),
    )
    (item,) = _categories(SimpleNamespace(columns=[column]))  # type: ignore[arg-type]
    assert [bar.label for bar in item.bars] == [f"v{n}" for n in range(6)]
    assert item.other is None
