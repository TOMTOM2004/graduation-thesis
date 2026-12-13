"""ITEM-026 T6: which categories make up the Q1-Q5 fixed-basket gap.

    gap_t = sum_c (s_Q1,c - s_Q5,c) * (I_c,t - mean_2015-19 I_c)

- 2020-2025: calendar-year means; 2025 and 2026: January-September means. Both
  use the same function, the 2019 shares and the tracked 2020-base CPI vintage
  of jan_sep_2026_reference (its 2015-2025 values equal the canonical data/raw
  file). Parts are levels against 2015-19, not year-on-year changes.
- Food is split into rice and food excluding rice with the counterfactual
  replacement of rice_deduction.py: CPI weights W_FOOD / W_RICE, 2019 rice share
  from the household item table, and rice = gap - gap net of rice. The rice part
  therefore has a direct term (rice prices) and a reweighting term (share effect).
  rice_deduction.main() computes this inline, so split_food() restates those
  lines; a test runs main() and compares.

The January-September rice split uses the tracked food / rice CPI extract in
data/source-vintages/estat-cpi2020-food-rice-202609 (--rice-cpi-2026 defaults to
it). The household, CPI-category and rice-item CSVs are not tracked in git. The
SHA-256 and provenance of all four files are pinned in
gap_category_decomposition_inputs.json and checked before any calculation.

Run from the repo root:
    python -m src.analysis.gap_category_decomposition --household <csv> \\
        --cpi-category <csv> --rice-items <csv> --out-dir <dir>
"""
from __future__ import annotations

import argparse
import contextlib
import json
from pathlib import Path

import pandas as pd

from src.analysis import jan_sep_2026_reference as j
from src.analysis import quintile_impact, rice_deduction
from src.analysis.cost_push_id import HH_TO_CPI_CODE

W_FOOD = rice_deduction.W_FOOD
W_RICE = rice_deduction.W_RICE
FOOD = 60  # household-survey category code of food

INPUTS_MANIFEST = Path(__file__).with_name("gap_category_decomposition_inputs.json")
RICE_DIR = "estat-cpi2020-food-rice-202609"
RICE_FILE = "cpi_food_rice_201501_202609.csv"
RICE_CPI_2026 = j.VINTAGES / RICE_DIR / RICE_FILE
YEARS = list(range(2020, 2026))
RICE_YEARS = list(rice_deduction.YEARS)
JAN_SEP_YEARS = [2025, 2026]
# published two-decimal values of the canonical gap
CANONICAL_GAPS = {2020: 0.88, 2021: 1.04, 2022: 2.01, 2023: 2.06, 2024: 2.45, 2025: 3.36}


@contextlib.contextmanager
def patched(module, **values):
    """Temporarily point a module's path constants at verified files."""
    old = {name: getattr(module, name) for name in values}
    for name, value in values.items():
        setattr(module, name, value)
    try:
        yield
    finally:
        for name, value in old.items():
            setattr(module, name, value)


def category_parts(cpi: pd.DataFrame, share_diff: pd.Series, months, years) -> pd.DataFrame:
    """Year x category parts of the gap (pp); the row sum is j.quintile_gap."""
    deviation = j.deviation_from_baseline(cpi, months, years)
    return deviation[list(share_diff.index)] * share_diff


def split_food(deviation: pd.DataFrame, food_share_diff: float, rice_share_diff: float) -> pd.DataFrame:
    """Food part into rice / food excluding rice (deviation columns: food, rice, exrice)."""
    exrice_share_diff = food_share_diff - rice_share_diff
    weight_ratio = W_RICE / W_FOOD
    out = pd.DataFrame(index=deviation.index)
    out["food"] = food_share_diff * deviation["food"]
    out["food_ex_rice"] = exrice_share_diff * deviation["exrice"]
    out["rice"] = out["food"] - out["food_ex_rice"]
    out["rice_direct"] = food_share_diff * weight_ratio * deviation["rice"]
    out["rice_reweight"] = (rice_share_diff - weight_ratio * food_share_diff) * deviation["exrice"]
    return out


def food_rice_monthly(path: Path) -> pd.DataFrame:
    """Monthly food, rice and food-excluding-rice CPI as year / month / key / value."""
    with patched(rice_deduction, CPI_CACHE=Path(path)):
        food = rice_deduction.load_cpi_monthly(rice_deduction.CPI_CODE_FOOD)
        rice = rice_deduction.load_cpi_monthly(rice_deduction.CPI_CODE_RICE)
    exrice = (W_FOOD * food - W_RICE * rice) / (W_FOOD - W_RICE)
    frames = [
        pd.DataFrame({"year": s.index.year, "month": s.index.month, "key": key, "value": s.to_numpy()})
        for key, s in (("food", food), ("rice", rice), ("exrice", exrice))
    ]
    return pd.concat(frames, ignore_index=True)


def rice_share_difference(rice_items: Path) -> float:
    """Q1 - Q5 rice share of consumption in 2019, from rice_deduction."""
    if not Path(rice_items).is_file():  # rice_shares_2019 would otherwise call the API
        raise FileNotFoundError(rice_items)
    with patched(rice_deduction, HH_ITEM_CACHE=Path(rice_items)):
        rice_share, _ = rice_deduction.rice_shares_2019([])
    return float(rice_share[1] - rice_share[5])


def _food_split(path: Path, share_diff: pd.Series, rice_diff: float, months, years,
                food_parts: pd.Series) -> pd.DataFrame:
    deviation = j.deviation_from_baseline(food_rice_monthly(path), months, years)
    split = split_food(deviation, float(share_diff[FOOD]), rice_diff)
    if (split["food"] - food_parts).abs().max() > 1e-9:
        raise ValueError("food in the rice input differs from food in the CPI vintage")
    if (split["rice"] - split["rice_direct"] - split["rice_reweight"]).abs().max() > 1e-9:
        raise ValueError("rice direct + reweighting terms do not add up")
    return split


def _with_total(parts: pd.DataFrame, total: pd.Series) -> pd.DataFrame:
    if (parts.sum(axis=1) - total).abs().max() > 1e-12:
        raise ValueError("category parts do not sum to the gap")
    return parts.assign(total=total).rename_axis("year")


def run(household: Path, cpi_category: Path, rice_items: Path, out_dir: Path,
        rice_cpi_2026: Path = RICE_CPI_2026, vintages: Path = j.VINTAGES,
        inputs_manifest: Path = INPUTS_MANIFEST) -> dict:
    paths = {"household": household, "cpi_category": cpi_category, "rice_items": rice_items,
             "rice_cpi_2026": rice_cpi_2026}
    digests = j.verify_inputs(paths, inputs_manifest)
    digests.pop("rice_cpi_2026")  # tracked; reported with the vintages
    checked = {d: j.verify_vintage(vintages / d) for d in (j.CPI_DIR, RICE_DIR)}

    cpi = j.load_cpi(vintages / j.CPI_DIR / j.CPI_FILE)
    share_diff = j.share_difference(household)
    rice_diff = rice_share_difference(rice_items)

    total = j.quintile_gap(cpi, share_diff, j.FULL_MONTHS, YEARS)
    categories = _with_total(category_parts(cpi, share_diff, j.FULL_MONTHS, YEARS), total)
    if {y: round(float(v), 2) for y, v in total.items()} != CANONICAL_GAPS:
        raise ValueError(f"canonical gaps not reproduced: {total.to_dict()}")
    jan_sep = _with_total(
        category_parts(cpi, share_diff, j.REF_MONTHS, JAN_SEP_YEARS),
        j.quintile_gap(cpi, share_diff, j.REF_MONTHS, JAN_SEP_YEARS),
    )
    factors = pd.concat(
        {
            "calendar": j.deviation_from_baseline(cpi, j.FULL_MONTHS, YEARS),
            "jan_sep": j.deviation_from_baseline(cpi, j.REF_MONTHS, JAN_SEP_YEARS),
        },
        names=["period", "year"],
    )

    result = {
        "categories": categories,
        "jan_sep": jan_sep,
        "food_split": _food_split(cpi_category, share_diff, rice_diff, j.FULL_MONTHS,
                                  RICE_YEARS, categories.loc[RICE_YEARS, FOOD]),
    }
    result["food_split_jan_sep"] = _food_split(
        rice_cpi_2026, share_diff, rice_diff, j.REF_MONTHS, JAN_SEP_YEARS, jan_sep[FOOD])

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = {code: name for code, name in HH_TO_CPI_CODE.items()}
    result["categories"].rename(columns=names).to_csv(out_dir / "gap_by_category_calendar.csv")
    result["jan_sep"].rename(columns=names).to_csv(out_dir / "gap_by_category_jan_sep.csv")
    factors.rename(columns=names).to_csv(out_dir / "index_deviation.csv")
    (share_diff.rename(index=names) * 100).rename_axis("category").rename("q1_minus_q5_share_pp").to_csv(
        out_dir / "share_difference.csv")
    for key in ("food_split", "food_split_jan_sep"):
        result[key].rename_axis("year").to_csv(out_dir / f"{key}.csv")
    meta = {"vintage": checked, "untracked_inputs": digests,
            "rice_share_difference_pp": rice_diff * 100}
    (out_dir / "inputs.json").write_text(json.dumps(meta, indent=2) + "\n")
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--household", type=Path, required=True, help="household_quintile_2015_2024.csv")
    parser.add_argument("--cpi-category", type=Path, required=True, help="cpi_category_2015_2025.csv")
    parser.add_argument("--rice-items", type=Path, required=True, help="household_quintile_items_rice_2019.csv")
    parser.add_argument("--rice-cpi-2026", type=Path, default=RICE_CPI_2026,
                        help="food and rice CPI extract 2015-01..2026-09 (default: tracked vintage)")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(args.household, args.cpi_category, args.rice_items, args.out_dir, args.rice_cpi_2026)
    for name, table in result.items():
        print(f"\n=== {name} ===")
        print(table.rename(columns=HH_TO_CPI_CODE).to_string())


if __name__ == "__main__":
    main()
