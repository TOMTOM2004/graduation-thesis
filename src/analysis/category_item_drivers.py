"""ITEM-026 T7: which items move the CPI 教育 and 交通・通信 indices away from 2015-19.

For a category with 2020-base weight W and an aggregate inside it with weight w_i:

    dev_t = I_t - mean_2015-19 I      (same months for the baseline)
    dev_t = sum_i (w_i / W) * dev_i,t + residual_t

The published indices before 2020 are linked series by series and keep items that
the 2020 base dropped (kindergarten fees), so the residual is not zero. From 2020
on the fixed-weight sum holds up to rounding, hence the residual is a constant
coming from the baseline.

The input is the tracked item extract in
data/source-vintages/estat-cpi2020-items-edu-comms-202609 (--items defaults to
it). Its SHA-256 is pinned in category_item_drivers_inputs.json; the pin and the
vintage's SHA256SUMS are checked before any calculation.
Weights: 総務省統計局「2020年基準消費者物価指数」付1 指数品目及びウエイト一覧（全国）,
https://www.stat.go.jp/data/cpi/2020/mikata/pdf/fu1.pdf (per 10,000).

Run from the repo root:
    python -m src.analysis.category_item_drivers --out-dir <dir>
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

from src.analysis import jan_sep_2026_reference as j

INPUTS_MANIFEST = Path(__file__).with_name("category_item_drivers_inputs.json")
ITEMS_DIR = j.VINTAGES / "estat-cpi2020-items-edu-comms-202609"
ITEMS_CSV = ITEMS_DIR / "cpi_items_edu_transport_201501_202609.csv"
YEARS = list(range(2020, 2026))
JAN_SEP_YEARS = [2025, 2026]

# parent code -> {child code: 2020-base weight}; the parent weight is in PARENT_WEIGHTS
PARENT_WEIGHTS = {"0118": 304, "0111": 1493, "0117": 441}
CHILDREN = {
    "0118": {"8001": 14, "8002": 12, "8010": 11, "8020": 19, "8030": 37, "8040": 12, "8060": 91,
             "8070": 5, "8077": 13, "8110": 3, "8100": 4, "8203": 24, "8201": 36, "8204": 23},
    "0111": {"0112": 167, "0113": 885, "0117": 441},
    "0117": {"7401": 2, "7402": 5, "7410": 55, "7430": 271, "7433": 18, "7446": 90},
}


def load_items(path: Path) -> pd.DataFrame:
    """Monthly indices as year / month / key (item code) / value, plus the item name."""
    raw = pd.read_csv(path, dtype={"cat01_code": str})
    code = raw["time_code"].astype(str)
    return pd.DataFrame({
        "year": code.str[:4].astype(int), "month": code.str[8:10].astype(int),
        "key": raw["cat01_code"], "value": raw["value"].astype(float),
        "name": [re.sub(r"^\d+\s*", "", n) for n in raw["cat01_name"]],
    })


def contributions(monthly: pd.DataFrame, parent: str, months, years) -> pd.DataFrame:
    """Year x (children..., residual, total): parts of the parent's deviation, index points."""
    children = CHILDREN[parent]
    part = monthly[monthly["key"].isin([parent, *children])]
    deviation = j.deviation_from_baseline(part, months, years)
    weights = pd.Series(children) / PARENT_WEIGHTS[parent]
    out = deviation[list(children)] * weights
    out["residual"] = deviation[parent] - out.sum(axis=1)
    out["total"] = deviation[parent]
    return out.rename_axis("year")


def run(items: Path, out_dir: Path, inputs_manifest: Path = INPUTS_MANIFEST) -> dict:
    j.verify_inputs({"items": items}, inputs_manifest)
    j.verify_vintage(ITEMS_DIR)
    monthly = load_items(items)
    names = dict(zip(monthly["key"], monthly["name"]))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for parent in CHILDREN:
        for label, months, years in (("calendar", j.FULL_MONTHS, YEARS),
                                     ("jan_sep", j.REF_MONTHS, JAN_SEP_YEARS)):
            table = contributions(monthly, parent, months, years)
            result[(parent, label)] = table
            table.rename(columns=names).to_csv(out_dir / f"contrib_{parent}_{label}.csv")
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--items", type=Path, default=ITEMS_CSV, help="default: tracked vintage")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    for key, table in run(args.items, args.out_dir).items():
        print(f"\n=== {key} ===")
        print(table.T.round(2).to_string())


if __name__ == "__main__":
    main()
