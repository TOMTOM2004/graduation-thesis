"""ITEM-026 T9: import volumes against the 2020 quantities the cost calculation holds fixed.

The fixed-quantity import cost uses 2020 import values. This compares MOF trade
statistics quantities of principal commodities with 2020: calendar years
2022-2025 (final figures) and January-September 2025 / 2026 against 9/12 of 2020.

With --group-import it also gives an ILLUSTRATION for crude oil, LNG and coal:
item cost (import_cost_decomposition) x (quantity ratio - 1). It is not an
estimate: BOJ item apportioning and MOF commodity definitions differ, and prices
are index-based, not the unit values actually paid.

Run from the repo root:
    python -m src.analysis.import_volume_check [--group-import <csv>] --out-dir <dir>
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

import pandas as pd

from src.analysis import import_cost_decomposition as d
from src.analysis import jan_sep_2026_reference as j

VINTAGE_DIR = "mof-trade-commodities-202610"
FILE = "d61ma.csv"
INPUTS_MANIFEST = Path(__file__).with_name("import_volume_check_inputs.json")
YEARS = [2022, 2023, 2024, 2025]
JAN_SEP_YEARS = [2025, 2026]
COMMODITIES = {  # key: published column label (after the section number)
    "crude_oil": "原油及び粗油", "lng": "液化天然ガス", "coal": "石炭", "steam_coal": "(一般炭)",
    "oil_products": "石油製品", "lpg": "液化石油ガス", "nonferrous_ores": "非鉄金属鉱", "iron_ore": "鉄鉱石",
    "nonferrous_metals": "非鉄金属", "steel": "鉄鋼", "cereals": "穀物類", "meat": "肉類", "soybeans": "大豆",
    "wood": "木材", "pharmaceuticals": "医薬品",
}
# decomposition items matched to a MOF commodity for the illustration
ILLUSTRATION = {"crude_oil": ["原油"], "lng": ["液化天然ガス"], "coal": ["原料炭", "一般炭"]}


def load_commodities(path: Path) -> pd.DataFrame:
    """Monthly quantity and value by commodity as year / month / key / quantity / value.

    Each commodity occupies (quantity, value) starting at its name column.
    """
    rows = list(csv.reader(io.StringIO(Path(path).read_bytes().decode("cp932"))))
    names, kinds = rows[2], rows[5]
    columns = {}
    for key, label in COMMODITIES.items():
        hits = [i for i, name in enumerate(names) if name.split("．")[-1] == label]
        if len(hits) != 1 or (kinds[hits[0]], kinds[hits[0] + 1]) != ("数量", "金額"):
            raise ValueError(f"unexpected layout for {label}")
        columns[key] = hits[0]

    def number(text: str) -> float:
        text = text.strip()
        return float(text) if text not in ("", "-") else float("nan")

    out = []
    for row in rows[7:]:
        if not row or "/" not in row[0]:
            continue
        year, month = (int(part) for part in row[0].split("/"))
        for key, i in columns.items():
            out.append({"year": year, "month": month, "key": key,
                        "quantity": number(row[i]), "value": number(row[i + 1])})
    return pd.DataFrame(out)


def total(data: pd.DataFrame, year: int, months, field: str) -> pd.Series:
    """Sum by commodity over complete months; NaN if any month is missing."""
    part = data[(data["year"] == year) & data["month"].isin(months)]
    grouped = part.groupby("key", sort=False)[field]
    return grouped.sum(min_count=len(months)).where(grouped.count() == len(months))


def volume_ratios(data: pd.DataFrame) -> pd.DataFrame:
    base_year = total(data, 2020, j.FULL_MONTHS, "quantity")
    rows = []
    periods = [(str(y), y, j.FULL_MONTHS) for y in YEARS]
    periods += [(f"JS{y}", y, j.REF_MONTHS) for y in JAN_SEP_YEARS]
    for label, year, months in periods:
        quantity = total(data, year, months, "quantity")
        value = total(data, year, months, "value")
        for key in COMMODITIES:
            rows.append({
                "period": label, "commodity": key,
                "quantity_vs_2020": quantity[key] / (base_year[key] * len(months) / 12),
                "value_thousand_yen": value[key],
            })
    return pd.DataFrame(rows)


def illustration(ratios: pd.DataFrame, item_costs: pd.DataFrame) -> pd.DataFrame:
    """Cost at 2020 quantities and its change if scaled by the MOF quantity ratio (bn yen)."""
    ratio = ratios.set_index(["period", "commodity"])["quantity_vs_2020"]
    cost = item_costs[item_costs["group"] == "energy"].set_index(["period", "item"])["total"]
    rows = []
    for period in ratios["period"].unique():
        for key, items in ILLUSTRATION.items():
            fixed = sum(cost[(period, item)] for item in items)
            rows.append({"period": period, "commodity": key, "cost_fixed_quantity": fixed,
                         "quantity_vs_2020": ratio[(period, key)],
                         "change_if_scaled": fixed * (ratio[(period, key)] - 1)})
    return pd.DataFrame(rows)


def run(out_dir: Path, group_import: Path | None = None, vintages: Path = j.VINTAGES,
        inputs_manifest: Path = INPUTS_MANIFEST) -> dict:
    path = vintages / VINTAGE_DIR / FILE
    # every input is checked before anything is computed
    j.verify_inputs({"mof_commodities": path}, inputs_manifest)
    j.verify_vintage(vintages / VINTAGE_DIR)
    if group_import is not None:
        j.verify_inputs({"group_import": group_import}, d.INPUTS_MANIFEST)
        for name in (d.BULK_DIR, d.ITEM_DIR):
            j.verify_vintage(vintages / name)
    result = {"volume_ratios": volume_ratios(load_commodities(path))}
    if group_import is not None:
        values = j.load_import_values(group_import)
        table, names = d.load_indices(vintages)
        class_weight, items = d.load_weights(vintages / d.ITEM_DIR / "2020cp.xlsx")
        codes = d.item_codes(names, items)
        costs = d.item_costs(table, values, class_weight, items, codes, d.group_costs(table, values))
        periods = set(result["volume_ratios"]["period"])
        result["illustration"] = illustration(result["volume_ratios"], costs[costs["period"].isin(periods)])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in result.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False)
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--group-import", type=Path, help="group_import_content.csv (adds the illustration)")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(args.out_dir, args.group_import)
    for name, frame in result.items():
        print(f"\n=== {name} ===")
        index = "commodity" if name == "volume_ratios" else ["period", "commodity"]
        if name == "volume_ratios":
            print(frame.pivot(index=index, columns="period", values="quantity_vs_2020").round(3).to_string())
        else:
            print(frame.set_index(index).round(3).to_string())


if __name__ == "__main__":
    main()
