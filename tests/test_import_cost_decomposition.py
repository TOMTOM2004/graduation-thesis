"""ITEM-026 T8: accounting decomposition of the fixed-quantity import cost.

Cost reconciliations need the untracked group import file: set JSR_GROUP_IMPORT_CSV.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import import_cost_decomposition as d
from src.analysis import jan_sep_2026_reference as j
from src.analysis.import_content import GROUPS

# published full-year totals (bn yen); each group was rounded to 2 dp before summing
PUBLISHED_FULL_YEAR = {"2022": 35275.27, "2023": 28350.05, "2024": 29125.49, "2025": 24712.33}


def test_split_is_exact_under_every_allocation():
    parts = d.split(y=150.0, c=120.0, y_base=90.0, c_base=100.0)
    assert parts["total"] == pytest.approx(60.0)
    for price, fx in (("contract", "fx"), ("contract_all_interaction", "fx_at_base_price"),
                      ("price_at_base_fx", "fx_all_interaction")):
        assert parts[price] + parts[fx] == pytest.approx(parts["total"], abs=1e-12)
    three = parts["price_at_base_fx"] + parts["fx_at_base_price"] + parts["interaction"]
    assert three == pytest.approx(parts["total"], abs=1e-12)


def test_missing_month_is_not_averaged_over():
    table = pd.DataFrame([[1.0, float("nan"), 3.0]], index=["x"], columns=[202001, 202002, 202003])
    assert pd.isna(d.period_values(table, "x", (1, 2, 3), 2020))


def test_changed_input_is_rejected_before_any_calculation(tmp_path, monkeypatch):
    path = tmp_path / "group.csv"
    path.write_text("group,import_value_total\n")

    def not_reached(*args, **kwargs):
        raise AssertionError("work started before the input check")

    monkeypatch.setattr(d, "load_indices", not_reached)
    monkeypatch.setattr(j, "verify_vintage", not_reached)
    with pytest.raises(ValueError, match="input SHA-256 mismatch: group_import"):
        d.run(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.fixture(scope="module")
def tracked():
    for directory in (d.BULK_DIR, d.ITEM_DIR):
        j.verify_vintage(j.VINTAGES / directory)
    table, names = d.load_indices()
    class_weight, items = d.load_weights(j.VINTAGES / d.ITEM_DIR / "2020cp.xlsx")
    return table, class_weight, items, d.item_codes(names, items)


def test_item_weights_add_up_to_their_group(tracked):
    _, class_weight, items, _ = tracked
    assert sum(class_weight.values()) == pytest.approx(1000.0)
    for group in GROUPS:
        assert sum(items[group].values()) == pytest.approx(class_weight[group])


def test_items_reproduce_each_group_index_from_2020(tracked):
    table, class_weight, items, codes = tracked
    result = d.index_reproduction(table, class_weight, items, codes)
    recent = result[result["span"] == "2020-"]
    # indices are published to one decimal: at most 0.05 on the items plus 0.05 on the group
    assert recent["max_abs_gap"].max() <= 0.1
    assert (recent["items_without_series"] == 0).all()


def test_contract_code_points_at_the_contract_currency_series():
    _, names = d.load_indices()
    bulk_codes = set(names.index)
    for suffix, _ in d.CLASSES.values():
        code = d.contract(d.yen(suffix))
        assert code.startswith("PRCG20_25") and code in bulk_codes


def test_item_rows_match_the_group_up_to_the_baseline_gap(tracked):
    """Can fail on wrong weights or codes: needs no untracked input (unit import values)."""
    table, class_weight, items, codes = tracked
    values = {group: 1200.0 for group in GROUPS}  # q = 12 bn per point for a full year, 9 for Jan-Sep
    groups = d.group_costs(table, values)
    residual = d.item_costs(table, values, class_weight, items, codes, groups)
    residual = residual[residual["item"] == "residual"].set_index(["period", "group"])["total"]
    terms = d.residual_terms(table, values, class_weight, items, codes).set_index(["period", "group"])
    assert {group for _, group in terms.index} == {"energy", "wood"}
    for (period, group), row in terms.iterrows():
        q = d.quantity(values, group, d.PERIODS[period][0])
        assert residual[(period, group)] == pytest.approx(row["baseline_term"] + row["period_term"], abs=1e-9)
        # what is not the 2015-19 gap is rounding: at most 0.1 index point
        assert abs(residual[(period, group)] - row["baseline_term"]) <= q * 0.1


def test_a_missing_month_fails_loudly(tracked):
    table, class_weight, items, codes = tracked
    broken = table.copy()
    broken.loc[codes["energy"]["原油"], 202603] = float("nan")
    values = {group: 1200.0 for group in GROUPS}
    with pytest.raises(ValueError, match="missing month"):
        d.item_changes(broken, values, class_weight, items, codes)
    with pytest.raises(ValueError, match="missing month"):
        d.item_costs(broken, values, class_weight, items, codes, d.group_costs(broken, values))


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    value = os.environ.get("JSR_GROUP_IMPORT_CSV")
    if not value:
        pytest.skip("JSR_GROUP_IMPORT_CSV not set (untracked input; see module docstring)")
    return d.run(Path(value), tmp_path_factory.mktemp("out")), j.load_import_values(Path(value))


def test_group_costs_sum_to_the_published_totals(result):
    frames, values = result
    total = frames["group_cost"].groupby("period")["total"].sum()
    for period, published in PUBLISHED_FULL_YEAR.items():
        assert total[period] == pytest.approx(published, abs=5 * 0.005)
    prices = j.load_import_prices(j.VINTAGES / d.BULK_DIR / "import_prices_extracted.csv")
    for months, labels in ((j.FULL_MONTHS, range(2021, 2026)), (j.REF_MONTHS, (2025, 2026))):
        reference = j.import_cost(prices, values, months, list(labels))
        prefix = "JS" if months == j.REF_MONTHS else ""
        for year in labels:
            assert total[f"{prefix}{year}"] == pytest.approx(reference[year], abs=1e-6)


def test_headline_split_values(result):
    """Regression values: a mis-mapped contract series would change them."""
    frames, _ = result
    level = frames["group_cost"].set_index(["period", "group"]).loc[("JS2026", "energy")]
    assert level["contract"] == pytest.approx(8385.8, abs=0.1)
    assert level["fx"] == pytest.approx(6588.6, abs=0.1)
    change = frames["direct_change"].set_index(["from", "to", "scope"]).loc[("JS2025", "JS2026", "total")]
    assert change["contract"] == pytest.approx(6200, abs=10)
    assert change["fx"] == pytest.approx(3550, abs=10)


def test_direct_change_adds_up_to_the_cost_difference(result):
    frames, _ = result
    totals = frames["group_cost"].groupby("period")["total"].sum()
    direct = frames["direct_change"]
    for _, row in direct[direct["scope"] == "total"].iterrows():
        assert row["total"] == pytest.approx(totals[row["to"]] - totals[row["from"]], abs=1e-6)
    three = direct["price_at_base_fx"] + direct["fx_at_base_price"] + direct["interaction"]
    assert (three - direct["total"]).abs().max() < 1e-6


def test_level_summary_is_energy_and_the_five_group_total(result):
    frames, _ = result
    summary = frames["level_summary"].set_index(["scope", "period"])
    groups = frames["group_cost"]
    for column in ("total", "contract", "fx", "interaction"):
        want = groups.groupby("period")[column].sum()
        assert (summary.loc["total", column] - want.reindex(summary.loc["total"].index)).abs().max() < 1e-6
        energy = groups[groups["group"] == "energy"].set_index("period")[column]
        assert (summary.loc["energy", column] - energy).abs().max() < 1e-6


# (price column, conversion column) for each way of allocating the interaction
ALLOCATIONS = {
    "half_each": ("contract", "fx"),
    "all_to_price": ("contract_all_interaction", "fx_at_base_price"),
    "all_to_conversion": ("price_at_base_fx", "fx_all_interaction"),
}


def test_energy_is_the_largest_group_in_each_full_year(result):
    frames, _ = result
    costs = frames["group_cost"].pivot(index="period", columns="group", values="total")
    for year in range(2021, 2026):
        assert costs.loc[str(year)].idxmax() == "energy"


@pytest.mark.parametrize("scope, period, conversion_larger_under", [
    ("total", "2022", set()),
    ("energy", "2022", set()),
    ("total", "2024", {"all_to_conversion"}),
    ("total", "2025", {"half_each", "all_to_conversion"}),  # price larger only if it takes all
])
def test_which_part_is_larger_under_each_allocation(result, scope, period, conversion_larger_under):
    frames, _ = result
    row = frames["level_summary"].set_index(["scope", "period"]).loc[(scope, period)]
    found = {name for name, (price, fx) in ALLOCATIONS.items() if row[fx] > row[price]}
    assert found == conversion_larger_under


def test_every_level_of_parts_sums_exactly(result):
    frames, _ = result
    groups = frames["group_cost"].set_index(["period", "group"])
    items = frames["item_cost"].groupby(["period", "group"])[["total", "contract", "fx"]].sum()
    for column in ("total", "contract", "fx"):
        assert (items[column] - groups[column].reindex(items.index)).abs().max() < 1e-6
    assert (groups["contract"] + groups["fx"] - groups["total"]).abs().max() < 1e-6

    energy = frames["energy_parts"].groupby("period")["total"].sum()
    assert (energy - groups.xs("energy", level="group")["total"]).abs().max() < 1e-6

    period_total = groups["total"].groupby("period").sum()
    full = frames["monthly_full_year_base"].groupby("year")["total"].sum()
    for year in range(2021, 2026):
        assert full[year] == pytest.approx(period_total[str(year)], abs=1e-6)
    jan_sep = frames["monthly_jan_sep_base"].groupby("year")["total"].sum()
    for year in (2025, 2026):
        assert jan_sep[year] == pytest.approx(period_total[f"JS{year}"], abs=1e-6)

    changes = frames["item_change"].groupby(["from", "to"])["change"].sum()
    for (start, end), change in changes.items():
        assert change == pytest.approx(period_total[end] - period_total[start], abs=1e-6)

    cover = frames["coverage"]
    for period, frame in cover.groupby("period"):
        rows = frame.set_index("class")
        assert rows.drop("total_index")["total"].sum() == pytest.approx(rows.loc["total_index", "total"], abs=1e-9)
