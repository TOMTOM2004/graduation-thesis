"""ITEM-026 T9: MOF import quantities against 2020.

The illustration needs the untracked group import file: set JSR_GROUP_IMPORT_CSV.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import import_volume_check as v
from src.analysis import jan_sep_2026_reference as j


@pytest.fixture(scope="module")
def data():
    j.verify_vintage(j.VINTAGES / v.VINTAGE_DIR)
    return v.load_commodities(j.VINTAGES / v.VINTAGE_DIR / v.FILE)


def test_quantity_and_value_columns_are_not_swapped(data):
    """Crude oil, one year: 100-200 million kilolitres; 10-20 trillion yen (file unit: thousand yen)."""
    crude = data[(data["key"] == "crude_oil") & (data["year"] == 2022)]
    assert len(crude) == 12
    assert 1e8 < crude["quantity"].sum() < 2e8
    assert 1e10 < crude["value"].sum() < 2e10


def test_missing_month_gives_no_total():
    frame = pd.DataFrame({"year": 2020, "month": [1, 2], "key": "x", "quantity": [1.0, float("nan")]})
    assert pd.isna(v.total(frame, 2020, (1, 2), "quantity")["x"])


def test_ratios_against_2020(data):
    ratios = v.volume_ratios(data).set_index(["period", "commodity"])["quantity_vs_2020"]
    assert ratios[("JS2026", "crude_oil")] == pytest.approx(0.816, abs=0.001)
    assert ratios[("JS2026", "lng")] == pytest.approx(0.818, abs=0.001)
    for commodity in ("oil_products", "wood"):  # published without a quantity
        assert ratios.xs(commodity, level="commodity").isna().all()


@pytest.mark.parametrize("commodity, expected", [
    ("crude_oil", (1.088, 1.018, 0.936, 0.939)),
    ("lng", (0.967, 0.888, 0.885, 0.873)),
    ("coal", (1.053, 0.961, 0.954, 0.931)),
    ("nonferrous_ores", (1.031, 0.830, 0.814, 0.746)),
])
def test_calendar_year_ratios_quoted_in_the_record(data, commodity, expected):
    ratios = v.volume_ratios(data).set_index(["period", "commodity"])["quantity_vs_2020"]
    got = [round(float(ratios[(str(year), commodity)]), 3) for year in v.YEARS]
    assert got == list(expected)


def test_tampered_input_is_rejected(tmp_path):
    target = tmp_path / v.VINTAGE_DIR
    target.mkdir(parents=True)
    (target / v.FILE).write_bytes((j.VINTAGES / v.VINTAGE_DIR / v.FILE).read_bytes() + b"\n")
    with pytest.raises(ValueError, match="input SHA-256 mismatch: mof_commodities"):
        v.run(tmp_path / "out", vintages=tmp_path)
    assert not (tmp_path / "out").exists()


def test_illustration_scales_the_fixed_quantity_cost(tmp_path):
    value = os.environ.get("JSR_GROUP_IMPORT_CSV")
    if not value:
        pytest.skip("JSR_GROUP_IMPORT_CSV not set (untracked input; see module docstring)")
    result = v.run(tmp_path / "out", Path(value))
    table = result["illustration"].set_index(["period", "commodity"])
    row = table.loc[("JS2026", "crude_oil")]
    assert row["cost_fixed_quantity"] == pytest.approx(7206.0, abs=0.1)
    assert row["change_if_scaled"] == pytest.approx(row["cost_fixed_quantity"] * (row["quantity_vs_2020"] - 1))
