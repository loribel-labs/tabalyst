# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Contract checks for the packaged e-commerce orders example."""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from datetime import date, timedelta
from importlib.resources import files
from pathlib import Path

from generate_outputs import produced
from typer.testing import CliRunner

from tabalyst import list_available_anomaly_profiles
from tabalyst.cli.app import app
from tabalyst.generate_service import (
    build_generate_plan,
    generate_datasets,
    validate_generate_package,
)

PACKAGE = Path(str(files("tabalyst").joinpath("generate_examples", "ecommerce")))

CA_PROVINCES = {"ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB", "NL", "PE", "NT", "YT", "NU"}
US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC",
}


def _ecommerce_rows(tmp_path: Path, rows: int) -> list[dict[str, str]]:
    generate_datasets(build_generate_plan(example="ecommerce", rows=rows, output_dir=tmp_path))
    with (produced(tmp_path, "ecommerce-orders.csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_ecommerce_cli_and_validation(tmp_path: Path) -> None:
    """Validate package metadata, CLI output, and profile catalog registration."""
    runner = CliRunner()
    assert runner.invoke(app, ["generate", str(PACKAGE), "--validate-only"]).exit_code == 0
    assert validate_generate_package(PACKAGE).package_id == "ecommerce"

    profiles = list_available_anomaly_profiles(example="ecommerce")
    assert {item["id"] for item in profiles["ecommerce"]} == {"dirty_realistic", "rule_breaks"}

    single = tmp_path / "orders.csv"
    res = runner.invoke(app, ["generate", "--example", "ecommerce", "--rows", "10", "-o", str(single)])
    assert res.exit_code == 0, res.output
    with single.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 10
    assert len(rows[0]) == 15


def test_ecommerce_geography_shares_and_customer_consistency(tmp_path: Path) -> None:
    """US holds ~80%, CA ~20%, with realistic state/province hierarchy and customer reuse."""
    rows = _ecommerce_rows(tmp_path, 20000)
    assert len(rows) == 20000
    assert len({row["order_id"] for row in rows}) == 20000

    customers: dict[str, tuple[str, ...]] = {}
    for row in rows:
        profile = tuple(
            row[field] for field in ("customer_segment", "country", "state_province", "city")
        )
        assert customers.setdefault(row["customer_id"], profile) == profile
        assert row["currency"] == ("USD" if row["country"] == "US" else "CAD")
        if row["country"] == "US":
            assert row["state_province"] in US_STATES
        else:
            assert row["country"] == "CA"
            assert row["state_province"] in CA_PROVINCES

    assert len(customers) == 2000
    us_share = sum(1 for row in rows if row["country"] == "US") / len(rows)
    assert 0.77 <= us_share <= 0.83

    ca_by_prov = Counter(
        profile[2] for profile in customers.values() if profile[1] == "CA"
    )
    assert ca_by_prov["ON"] > ca_by_prov["QC"] > ca_by_prov["BC"] > ca_by_prov["MB"]

    us_by_state = Counter(
        profile[2] for profile in customers.values() if profile[1] == "US"
    )
    assert us_by_state["CA"] > us_by_state["TX"] > us_by_state["FL"] > us_by_state["WY"]


def test_ecommerce_cross_column_rules_and_seasonality(tmp_path: Path) -> None:
    """Dates, payment methods, categories, and amounts obey all domain rules."""
    rows = _ecommerce_rows(tmp_path, 20000)
    for row in rows:
        status = row["order_status"]
        order_dt = date.fromisoformat(row["order_date"])
        assert order_dt <= date(2026, 9, 30)
        if row["channel"] == "Web":
            assert row["payment_method"] != "Apple Pay"

        if status == "Cancelled":
            assert not row["ship_date"]
            assert not row["delivery_date"]
        elif status == "Shipped":
            assert date(2026, 9, 26) <= order_dt <= date(2026, 9, 30)
            assert date.fromisoformat(row["ship_date"]) == order_dt + timedelta(days=1)
            assert not row["delivery_date"]
        else:
            assert status in {"Delivered", "Returned"}
            assert order_dt <= date(2026, 9, 25)
            ship_dt = date.fromisoformat(row["ship_date"])
            deliv_dt = date.fromisoformat(row["delivery_date"])
            assert ship_dt == order_dt + timedelta(days=1)
            assert deliv_dt == ship_dt + timedelta(days=4)

    electronics_median = statistics.median(
        float(row["order_amount"]) for row in rows if row["category"] == "Electronics"
    )
    books_median = statistics.median(
        float(row["order_amount"]) for row in rows if row["category"] == "Books & Media"
    )
    assert electronics_median > 3 * books_median

    dec_median = statistics.median(
        float(row["order_amount"]) for row in rows if row["order_date"][5:7] == "12"
    )
    feb_median = statistics.median(
        float(row["order_amount"]) for row in rows if row["order_date"][5:7] == "02"
    )
    assert dec_median > 1.3 * feb_median

    apparel_ret = sum(
        row["order_status"] == "Returned" for row in rows if row["category"] == "Apparel"
    ) / sum(row["category"] == "Apparel" for row in rows)
    books_ret = sum(
        row["order_status"] == "Returned" for row in rows if row["category"] == "Books & Media"
    ) / sum(row["category"] == "Books & Media" for row in rows)
    assert apparel_ret > 3 * books_ret


def test_ecommerce_orders_do_not_pile_up_at_the_end_of_the_period(tmp_path: Path) -> None:
    """The last days hold as many orders as the days before, and only they are in transit."""
    rows = _ecommerce_rows(tmp_path, 50000)
    days = Counter(date.fromisoformat(row["order_date"]) for row in rows)
    last_days = [days[date(2026, 9, 26) + timedelta(days=offset)] for offset in range(4)]
    before = [days[date(2026, 8, 27) + timedelta(days=offset)] for offset in range(30)]
    assert 0.7 < statistics.mean(last_days) / statistics.mean(before) < 1.3

    months = Counter(row["order_date"][:7] for row in rows)
    assert 0.8 < months["2026-09"] / months["2026-08"] < 1.2

    shipped = sum(row["order_status"] == "Shipped" for row in rows)
    assert 0.8 * sum(last_days) < shipped < sum(last_days)


def test_ecommerce_dirty_realistic_and_rule_breaks(tmp_path: Path) -> None:
    """Both anomaly profiles log every changed cell and break only expected rules."""
    dirty_dir = tmp_path / "dirty"
    generate_datasets(build_generate_plan(
        example="ecommerce", rows=5000, anomaly_profile="dirty_realistic", output_dir=dirty_dir,
    ))
    dirty_summary = json.loads(
        (produced(dirty_dir, "ecommerce-orders.dirty_realistic.summary.json")).read_text(encoding="utf-8")
    )
    assert dirty_summary["total_rows"] == 5000
    assert dirty_summary["events"] > 0

    rules_dir = tmp_path / "rules"
    generate_datasets(build_generate_plan(
        example="ecommerce", rows=5000, anomaly_profile="rule_breaks", output_dir=rules_dir,
    ))
    with (produced(rules_dir, "ecommerce-orders.rule_breaks.changes.csv")).open(
        encoding="utf-8", newline=""
    ) as stream:
        changes = list(csv.DictReader(stream))
    classes = Counter(change["class"] for change in changes)
    assert set(classes) == {
        "delivery_before_order",
        "delivered_when_cancelled",
        "currency_vs_country",
        "state_vs_country",
        "apple_pay_on_web",
        "negative_amount",
    }
    assert all(count > 0 for count in classes.values())
