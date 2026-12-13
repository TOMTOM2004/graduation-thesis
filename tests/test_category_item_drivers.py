"""ITEM-026 T7: item contributions to the 教育 and 交通・通信 indices."""
import json
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import category_item_drivers as d
from src.analysis import jan_sep_2026_reference as j


def test_child_weights_add_up_to_the_parent():
    # published weights are rounded per line, so allow one point per ten children
    for parent, children in d.CHILDREN.items():
        assert abs(sum(children.values()) - d.PARENT_WEIGHTS[parent]) <= 1


def test_contributions_and_residual_add_to_the_parent_deviation():
    codes = ["0117", *d.CHILDREN["0117"]]
    monthly = pd.DataFrame([
        {"year": y, "month": m, "key": c, "value": 100.0 + (i if y == 2022 else 0)}
        for y in range(2015, 2023) for m in range(1, 13) for i, c in enumerate(codes)
    ])
    table = d.contributions(monthly, "0117", j.FULL_MONTHS, [2022])
    row = table.loc[2022]
    assert row["total"] == 0.0  # the parent is code index 0
    assert row["7430"] == pytest.approx(271 / 441 * codes.index("7430"))
    assert row.drop("total").sum() == pytest.approx(row["total"], abs=1e-12)


def test_changed_input_is_rejected_before_any_calculation(tmp_path, monkeypatch):
    items = tmp_path / "items.csv"
    items.write_text("a\n")

    def not_reached(*args, **kwargs):
        raise AssertionError("work started before the input check")

    monkeypatch.setattr(d, "load_items", not_reached)
    with pytest.raises(ValueError, match="input SHA-256 mismatch: items"):
        d.run(items, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_tracked_extract_is_pinned_and_matches_the_cpi_vintage():
    assert d.ITEMS_CSV.name in j.verify_vintage(d.ITEMS_DIR)
    j.verify_inputs({"items": d.ITEMS_CSV}, d.INPUTS_MANIFEST)
    pin = json.loads(d.INPUTS_MANIFEST.read_text())["items"]
    assert d.ITEMS_CSV == Path(__file__).resolve().parents[1] / pin["path"]

    items = d.load_items(d.ITEMS_CSV)
    assert len(items) == 10032 and items["key"].nunique() == 72
    cpi = j.load_cpi(j.VINTAGES / j.CPI_DIR / j.CPI_FILE)
    for code, household_code in (("0111", 145), ("0118", 152)):
        ours = items[items["key"] == code].sort_values(["year", "month"])["value"].to_numpy()
        published = cpi[cpi["key"] == household_code].sort_values(["year", "month"])["value"].to_numpy()
        assert len(ours) == 141 and (ours == published).all()


def test_residual_is_a_baseline_constant(tmp_path):
    result = d.run(d.ITEMS_CSV, tmp_path / "out")
    for parent in d.CHILDREN:
        residual = result[(parent, "calendar")]["residual"]
        assert residual.max() - residual.min() < 0.15  # published indices have one decimal
