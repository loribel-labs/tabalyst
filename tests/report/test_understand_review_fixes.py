# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""The fixes of the review of the Understand group (lot U7b, bugs 1 to 8): one test
for each bug, numbered as the review numbers them."""

import csv
import re
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace

import pytest

from tabalyst import generate_reports
from tabalyst.report_understand import (
    _Candidates,
    _histogram,
    _main_measure,
    _numeric_order,
    _periods,
    _share,
    build_overview,
)
from tabalyst.report_understand_models import Distribution
from tabalyst.reporting import (
    format_compact,
    load_profile,
    percent_width,
    render_report,
    share_text,
)
from tabalyst.scanner.secondpass.models import (
    BinnedHistogram,
    DenseHistogram,
    ValueCountNumber,
)

TEMPLATES = Path(str(files("tabalyst").joinpath("templates")))


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str]:
    from tests.report.test_understand_contract import HEADER, _rows

    root = tmp_path_factory.mktemp("review")
    source = root / "r.csv"
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(HEADER)
        writer.writerows(_rows())
    generate_reports([source], output_dir=root / "out")
    out = root / "out"
    return out, (out / "r.html").read_text(encoding="utf-8")


def _section(html: str, anchor: str) -> str:
    match = re.search(rf'<section class="panel" id="{anchor}".*?</section>', html, flags=re.DOTALL)
    assert match, f"no section {anchor}"
    return match.group(0)


def _column(type_: str, column_id: str = "c", **facts: tuple[object, str]) -> SimpleNamespace:
    return SimpleNamespace(
        id=column_id,
        position=1,
        missing_count=0,
        exposure=None,
        classification=SimpleNamespace(family="numeric", type=type_),
        summary=SimpleNamespace(
            overview=SimpleNamespace(
                facts=[SimpleNamespace(name=n, value=v, accuracy=a) for n, (v, a) in facts.items()]
            )
        ),
    )


# Bug 1 ------------------------------------------------------------------------------


def test_a_completeness_below_one_is_never_printed_as_one_hundred_percent() -> None:
    summary = SimpleNamespace(
        row_count=25_000,
        column_count=4,
        cell_count=100_000,
        missing_count=4,
        duplicate_row_status="complete",
        duplicate_row_count=0,
        empty_row_count=0,
    )
    source = SimpleNamespace(format="csv", size_bytes=10)
    overview = build_overview(SimpleNamespace(summary=summary), source, 1)  # type: ignore[arg-type]
    assert overview.completeness is not None and overview.completeness < 1
    assert share_text(overview.completeness) == ">99.99%"
    assert share_text(_share(4, 100_000)) == "<0.01%"
    assert _share(1, 10_000_000) > 0 and _share(9_999_999, 10_000_000) < 1
    assert share_text(_share(5, 5)) == "100.00%"


# Bug 2 ------------------------------------------------------------------------------


def test_an_estimated_median_makes_the_measure_approximate_never_at_least(built) -> None:
    column = _column(
        "currency", minimum=(1, "exact"), median=(5, "lower_bound"), maximum=(9, "exact")
    )
    out = _Candidates()
    _main_measure(SimpleNamespace(columns=[column]), out)  # type: ignore[arg-type]
    (item,) = out.items
    assert item.code == "main_measure" and item.accuracy == "approximate"

    folder, _ = built
    profile = load_profile(folder / "r.json")
    understand = profile.report.datasets[0].understand
    assert understand is not None
    measure = next(h for h in understand.highlights.items if h.code == "main_measure")
    measure.accuracy = "approximate"
    html = render_report(profile)
    highlights = _section(html, "highlights")
    assert 'class="acc acc-estimated"' in highlights and ">est.</span>" in highlights
    assert "acc-at_least" not in highlights


# Bug 3 ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("number", "text"),
    [
        (999, "999"),
        (1_000, "1.0K"),
        (99_940, "99.9K"),
        (99_960, "100K"),
        (100_000, "100K"),
        (999_400, "999K"),
        (999_960, "1.0M"),
        (1_234_567, "1.2M"),
        (999_960_000, "1.0B"),
    ],
)
def test_a_compact_count_never_passes_five_characters_nor_reads_a_thousand_units(
    number: int, text: str
) -> None:
    assert format_compact(number) == text
    assert len(format_compact(number)) <= 5


# Bug 4 ------------------------------------------------------------------------------


def test_a_plain_integer_draws_no_key_distribution() -> None:
    columns = [
        _column("integer", "street_number"),
        _column("currency", "premium"),
        _column("number", "rate"),
    ]
    found = _numeric_order(SimpleNamespace(columns=columns))  # type: ignore[arg-type]
    assert [column.id for column in found] == ["premium", "rate"]


# Bug 5 ------------------------------------------------------------------------------


def _analyses(result: object) -> SimpleNamespace:
    item = SimpleNamespace(
        analyzer="numeric_histogram", dataset="rows", field="c", status="complete", result=result
    )
    return SimpleNamespace(deep=SimpleNamespace(analyses=[item]))


def _drawn(result: object) -> Distribution:
    found = _histogram(SimpleNamespace(id="rows"), "c", _analyses(result))  # type: ignore[arg-type]
    assert isinstance(found, Distribution)
    return found


def test_a_narrower_last_bar_is_never_called_an_equal_range(built) -> None:
    def dense(top: int) -> DenseHistogram:
        return DenseHistogram.model_construct(
            count=top, min=1, max=top, values=[ValueCountNumber(value=v, count=1) for v in range(1, top + 1)]
        )

    def binned(bins: int) -> BinnedHistogram:
        return BinnedHistogram.model_construct(
            strategy="linear", count=bins, edges=list(range(bins + 1)), counts=[1] * bins
        )

    assert _drawn(dense(30)).equal_ranges is True
    last = _drawn(dense(31))
    assert last.equal_ranges is False and last.bars[-1].end == 31
    assert _drawn(binned(100)).equal_ranges is True
    assert _drawn(binned(97)).equal_ranges is False
    source = (TEMPLATES / "report.html").read_text(encoding="utf-8")
    assert "{% if d.equal_ranges %}{{ _('Values in %(count)s equal ranges'" in source
    assert "{% else %}{{ _('Values in %(count)s ranges'" in source


# Bug 6 ------------------------------------------------------------------------------


def test_the_last_five_year_period_stops_at_the_last_year_observed() -> None:
    kind = SimpleNamespace(years=[SimpleNamespace(year=y, count=1) for y in range(1990, 2028)])
    temporal = SimpleNamespace(status="complete", value=SimpleNamespace(kinds=[kind]))
    view = SimpleNamespace(columns=[SimpleNamespace(id="c", field=SimpleNamespace(temporal=temporal))])
    found = _periods(view, "c")  # type: ignore[arg-type]
    assert isinstance(found, Distribution) and found.period == "5y"
    assert found.bars[0].label == "1990-1994"
    assert (found.bars[-1].label, found.bars[-1].end, found.bars[-1].count) == ("2025-2027", 2027, 3)


# Bug 7 ------------------------------------------------------------------------------


def test_a_css_length_never_takes_the_words_of_a_percentage(built) -> None:
    assert percent_width(0.004) == "0.00" and percent_width(None) == "0.00"
    assert percent_width(120) == "100.00"
    for template in TEMPLATES.glob("*.html"):
        text = template.read_text(encoding="utf-8")
        for style in re.findall(r'style="[^"]*"', text):
            assert not re.search(r"\|\s*pct\s*}}", style), (template.name, style)
    _, html = built
    assert not re.search(r"(width|height):\s*[<>]", html)


# Bug 8 ------------------------------------------------------------------------------


def test_the_data_preview_and_its_filter_menu_never_colour_a_mixed_type(built) -> None:
    _, html = built
    preview = _section(html, "sample")
    assert "var(--orange)" not in preview and "Mixed-type column" not in preview
    script = (Path(str(files("tabalyst").joinpath("static"))) / "report.js").read_text(encoding="utf-8")
    assert "v === 'mixed'" not in script
    # The menu copies the colour of the pills of the table, value by value.
    assert "querySelector('.pill.attn')" in script
