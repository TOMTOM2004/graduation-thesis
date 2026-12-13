"""ITEM-026 T6: category decomposition of the Q1-Q5 fixed-basket gap.

The synthetic tests need only tracked files. The reproductions of the canonical
numbers need untracked inputs (pinned in gap_category_decomposition_inputs.json):
set GCD_HOUSEHOLD_CSV, GCD_CPI_CATEGORY_CSV, GCD_RICE_ITEMS_CSV and
GCD_CANONICAL_BURDEN_CSV.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import gap_category_decomposition as g
from src.analysis import jan_sep_2026_reference as j
from src.analysis.cost_push_id import HH_TO_CPI_CODE

CODES = list(HH_TO_CPI_CODE)
ENV = {
    "household": "GCD_HOUSEHOLD_CSV",
    "cpi_category": "GCD_CPI_CATEGORY_CSV",
    "rice_items": "GCD_RICE_ITEMS_CSV",
    "canonical_burden": "GCD_CANONICAL_BURDEN_CSV",
}


def _synthetic_household(path):
    pd.DataFrame(
        [
            {"time_code": 2019000000, "cat01_code": c, "cat02_code": 3, "cat03_code": q,
             "value": 1000.0 if c == 59 else float(q * (i + 1))}
            for i, c in enumerate([*CODES, 59])
            for q in (1, 5)
        ]
    ).to_csv(path, index=False)
    return path


@pytest.fixture
def parts(tmp_path):
    share = j.share_difference(_synthetic_household(tmp_path / "household.csv"))
    cpi = j.load_cpi(j.VINTAGES / j.CPI_DIR / j.CPI_FILE)
    return cpi, share


def test_parts_sum_to_the_total_in_every_year(parts):
    cpi, share = parts
    for months, years in ((j.FULL_MONTHS, range(2020, 2026)), (j.REF_MONTHS, (2025, 2026))):
        table = g.category_parts(cpi, share, months, list(years))
        total = j.quintile_gap(cpi, share, months, list(years))
        assert list(table.columns) == CODES
        assert (table.sum(axis=1) - total).abs().max() < 1e-12


def test_2026_parts_sum_to_the_reference_change(parts):
    cpi, share = parts
    table = g.category_parts(cpi, share, j.REF_MONTHS, [2025, 2026])
    total = j.quintile_gap(cpi, share, j.REF_MONTHS, [2025, 2026])
    change = table.loc[2026] - table.loc[2025]
    assert change.sum() == pytest.approx(total[2026] - total[2025], abs=1e-12)


def test_rice_split_sums_to_the_food_part():
    # food must be the CPI-weighted mean of its two parts, as in the published index
    food = (g.W_RICE * 50.0 + (g.W_FOOD - g.W_RICE) * 19.0) / g.W_FOOD
    deviation = pd.DataFrame({"food": [food], "rice": [50.0], "exrice": [19.0]}, index=[2025])
    split = g.split_food(deviation, food_share_diff=0.10, rice_share_diff=0.005)
    row = split.loc[2025]
    assert row["food"] == pytest.approx(0.10 * food)
    assert row["food_ex_rice"] == pytest.approx(0.095 * 19.0)
    assert row["rice"] + row["food_ex_rice"] == pytest.approx(row["food"], abs=1e-12)
    assert row["rice_direct"] == pytest.approx(0.10 * (g.W_RICE / g.W_FOOD) * 50.0)
    assert row["rice_direct"] + row["rice_reweight"] == pytest.approx(row["rice"])


def test_tracked_rice_extract_is_pinned_and_matches_the_cpi_vintage():
    assert g.RICE_CPI_2026.name in j.verify_vintage(j.VINTAGES / g.RICE_DIR)
    j.verify_inputs({"rice_cpi_2026": g.RICE_CPI_2026}, g.INPUTS_MANIFEST)
    pin = json.loads(g.INPUTS_MANIFEST.read_text())["rice_cpi_2026"]
    assert g.RICE_CPI_2026 == Path(__file__).resolve().parents[1] / pin["path"]

    monthly = g.food_rice_monthly(g.RICE_CPI_2026)
    cpi = j.load_cpi(j.VINTAGES / j.CPI_DIR / j.CPI_FILE)
    order = ["year", "month"]
    food = monthly[monthly["key"] == "food"].sort_values(order)["value"].to_numpy()
    published = cpi[cpi["key"] == g.FOOD].sort_values(order)["value"].to_numpy()
    assert len(food) == 141 and (food == published).all()
    assert (monthly["key"] == "rice").sum() == 141


@pytest.mark.parametrize("changed", ["household", "cpi_category", "rice_items", "rice_cpi_2026"])
def test_changed_input_is_rejected_before_any_calculation(tmp_path, monkeypatch, changed):
    names = ("household", "cpi_category", "rice_items", "rice_cpi_2026")
    paths = {name: tmp_path / f"{name}.csv" for name in names}
    for path in paths.values():
        path.write_text("a\n")
    manifest = tmp_path / "pins.json"
    manifest.write_text(json.dumps(
        {n: {"sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for n, p in paths.items()}
    ))
    paths[changed].write_text("b\n")

    def not_reached(*args, **kwargs):
        raise AssertionError("work started before the input check")

    monkeypatch.setattr(j, "load_cpi", not_reached)
    monkeypatch.setattr(j, "verify_vintage", not_reached)
    with pytest.raises(ValueError, match=f"input SHA-256 mismatch: {changed}"):
        g.run(out_dir=tmp_path / "out", inputs_manifest=manifest, **paths)
    assert not (tmp_path / "out").exists()


def test_committed_pins_have_no_absolute_paths():
    pins = json.loads(g.INPUTS_MANIFEST.read_text())
    assert set(pins) == {*ENV, "rice_cpi_2026"}
    for pin in pins.values():
        assert len(pin["sha256"]) == 64
        assert not Path(pin["path"]).is_absolute()


# ---- reproductions on the pinned untracked inputs ------------------------------------------


def _inputs(*names):
    paths = {}
    for name in names:
        value = os.environ.get(ENV[name])
        if not value:
            pytest.skip(f"{ENV[name]} not set (untracked input; see module docstring)")
        paths[name] = Path(value)
    j.verify_inputs(paths, g.INPUTS_MANIFEST)
    return paths


@pytest.fixture
def canonical(tmp_path):
    paths = _inputs("household", "cpi_category", "rice_items")
    return g.run(out_dir=tmp_path / "out", **paths)


def test_reproduces_canonical_gaps(canonical):
    total = canonical["categories"]["total"]
    assert {y: round(v, 2) for y, v in total.items()} == {
        2020: 0.88, 2021: 1.04, 2022: 2.01, 2023: 2.06, 2024: 2.45, 2025: 3.36}


def test_each_category_matches_the_canonical_burden_file(canonical):
    burden = pd.read_csv(_inputs("canonical_burden")["canonical_burden"])
    burden = burden.set_index(["year", "quintile"])
    for year in range(2020, 2026):
        for code in CODES:
            column = f"contrib_{code}"
            want = burden.loc[(year, 1), column] - burden.loc[(year, 5), column]
            # the stored columns are rounded to 4 dp
            assert canonical["categories"].loc[year, code] == pytest.approx(want, abs=1.01e-4)


def test_food_split_matches_rice_deduction_main(tmp_path, canonical):
    """Run the original method itself (into tmp) and compare every number it reports."""
    paths = _inputs("household", "cpi_category", "rice_items")
    data_raw = tmp_path / "raw"
    (data_raw / "household-survey").mkdir(parents=True)
    (data_raw / "household-survey" / "household_quintile_2015_2024.csv").write_bytes(
        paths["household"].read_bytes())
    with g.patched(g.quintile_impact, DATA_RAW=data_raw), g.patched(
        g.rice_deduction, CPI_CACHE=paths["cpi_category"], HH_ITEM_CACHE=paths["rice_items"],
        OUT_DIR=tmp_path / "rice",
    ), contextlib.redirect_stdout(io.StringIO()):
        g.rice_deduction.main()
    want = pd.read_csv(tmp_path / "rice" / "rice_gap_contribution.csv").set_index("year")
    split = canonical["food_split"]
    for year in range(2022, 2026):
        row, ref = split.loc[year], want.loc[year]
        assert round(row["rice"], 4) == ref["rice_contribution_pp"]
        assert round(row["rice_direct"], 4) == ref["contrib_direct_pp"]
        assert round(row["rice_reweight"], 4) == ref["contrib_reweight_pp"]
        total = canonical["categories"].loc[year, "total"]
        assert round(total - row["rice"], 4) == ref["gap_net_of_rice"]
        assert row["rice"] + row["food_ex_rice"] == pytest.approx(
            canonical["categories"].loc[year, 60], abs=1e-12)


def test_2026_rice_split_sums_to_food(tmp_path):
    paths = _inputs("household", "cpi_category", "rice_items")
    result = g.run(out_dir=tmp_path / "out", **paths)
    split, categories = result["food_split_jan_sep"], result["jan_sep"]
    for year in (2025, 2026):
        assert split.loc[year, "rice"] + split.loc[year, "food_ex_rice"] == pytest.approx(
            categories.loc[year, 60], abs=1e-9)
