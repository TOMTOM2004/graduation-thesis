"""ITEM-026 T2: Jan-Sep reference values, 2020-2026 (reference only, not canonical).

Every source is cut at September 2026, and Jan-Sep is compared with Jan-Sep only.

Import prices come from the BOJ 2026-12-10 vintage (boj-cgpi-20261210). This applies
to this reference only; the canonical full-year pipeline stays on boj-cgpi-20261013.
The later vintage carries October and November 2026, which the cutoff leaves out.

- Q1-Q5 fixed-basket gap: 2019 quintile shares, 2020-base CPI, deviation of the
  Jan-Sep mean from the 2015-19 mean of the same months (pp).
- Fixed-quantity import cost: M_g(2020) x 9/12 x (Jan-Sep price - 2015-19 Jan-Sep
  price) / 100, summed over the five groups (bn yen).
- GDP ratio: that cost / nominal GDP of Q1-Q3 (original series, not annualised).

Differences from trade_loss.py, which has no partial-year definition: it drops
years with fewer than 12 months, and it rounds each group to 2 dp (bn yen)
before summing. Here months are aggregated directly and nothing is rounded.

The past-year table compares each year's Jan-Sep value with the full-year value
of the same calculation (all 12 months, calendar-year GDP).

The household and group-import CSVs are not tracked in git. Their SHA-256 and
provenance are pinned in jan_sep_2026_reference_inputs.json; a file with other
bytes is rejected before any calculation.

Run from the repo root:
    python -m src.analysis.jan_sep_2026_reference --household <csv> --group-import <csv> --out-dir <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis.cost_push_id import HH_TO_CPI_CODE
from src.analysis.import_content import GROUPS

VINTAGES = Path(__file__).resolve().parents[2] / "data" / "source-vintages"
CPI_DIR = "estat-cpi2020-202609"
CPI_FILE = "cpi_major_201501_202609.csv"
CGPI_DIR = "boj-cgpi-20261210"
GDP_DIR = "cao-gdp-qe263-2"
GDP_ANNUAL_FILE = "gaku-mcy2632.csv"
GDP_QUARTERLY_FILE = "gaku-mg2632.csv"
INPUTS_MANIFEST = Path(__file__).with_name("jan_sep_2026_reference_inputs.json")

REF_MONTHS = tuple(range(1, 10))
FULL_MONTHS = tuple(range(1, 13))
BASELINE_YEARS = tuple(range(2015, 2020))
CHECK_YEARS = tuple(range(2021, 2026))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_vintage(directory: Path) -> dict[str, str]:
    """Check every file listed in SHA256SUMS; return {name: digest}."""
    directory = Path(directory)
    digests = {}
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if sha256_file(directory / name) != digest:
            raise ValueError(f"SHA-256 mismatch: {directory.name}/{name}")
        digests[name] = digest
    return digests


def verify_inputs(paths: dict[str, Path], manifest: Path = INPUTS_MANIFEST) -> dict[str, str]:
    """Check the untracked inputs against the pinned hashes; return {name: digest}."""
    pins = json.loads(Path(manifest).read_text())
    digests = {}
    for name, path in paths.items():
        digests[name] = sha256_file(path)
        if digests[name] != pins[name]["sha256"]:
            raise ValueError(f"input SHA-256 mismatch: {name} ({path})")
    return digests


# ---- loaders ------------------------------------------------------------------------------


def load_cpi(path: Path) -> pd.DataFrame:
    """Monthly CPI as year / month / key (household category code) / value."""
    raw = pd.read_csv(path)
    code = raw["time_code"].astype(str)
    name_to_code = {name: hh for hh, name in HH_TO_CPI_CODE.items()}
    out = pd.DataFrame(
        {
            "year": code.str[:4].astype(int),
            "month": code.str[8:10].astype(int),
            "key": raw["cat01_name"].str.replace(r"^\d+\s*", "", regex=True).map(name_to_code),
            "value": raw["value"].astype(float),
        }
    )
    if out["key"].isna().any() or set(out["key"]) != set(HH_TO_CPI_CODE):
        raise ValueError("CPI categories do not match the ten major categories")
    return out.astype({"key": int})


def load_import_prices(path: Path) -> pd.DataFrame:
    """Monthly import price index of the five groups as year / month / key / value."""
    raw = pd.read_csv(path, parse_dates=["date"])
    raw = raw[raw["group"].isin(GROUPS)]
    return pd.DataFrame(
        {
            "year": raw["date"].dt.year,
            "month": raw["date"].dt.month,
            "key": raw["group"],
            "value": raw["value"].astype(float),
        }
    )


def load_import_values(path: Path) -> dict[str, float]:
    """2020 IO import value by group (bn yen), as written by import_content."""
    frame = pd.read_csv(path)
    values = dict(zip(frame["group"], frame["import_value_total"].astype(float)))
    if set(GROUPS) - set(values):
        raise ValueError("group import file lacks some of the five groups")
    return {g: values[g] for g in GROUPS}


def share_difference(household_csv: Path, year: int = 2019, household_type: int = 3) -> pd.Series:
    """Q1 minus Q5 expenditure share by category (same filters as quintile_impact)."""
    hh = pd.read_csv(household_csv)
    hh = hh[(hh["time_code"] == year * 1_000_000) & (hh["cat02_code"] == household_type)]

    def value(category: int, quintile: int) -> float:
        rows = hh[(hh["cat01_code"] == category) & (hh["cat03_code"] == quintile)]["value"]
        if len(rows) != 1:
            raise ValueError(f"expected one row for category {category}, quintile {quintile}")
        return float(rows.iloc[0])

    total = {q: value(59, q) for q in (1, 5)}  # 59 = total consumption expenditure
    return pd.Series({c: value(c, 1) / total[1] - value(c, 5) / total[5] for c in HH_TO_CPI_CODE})


def _number(text: str) -> float:
    return float(text.replace(",", "").strip())


def load_annual_gdp(path: Path) -> dict[int, float]:
    """Calendar-year nominal GDP (bn yen) from the ESRI CSV."""
    out = {}
    for row in csv.reader(io.StringIO(Path(path).read_bytes().decode("cp932"))):
        match = re.match(r"^(\d{4})/1-12\.", row[0]) if row else None
        if match:
            out[int(match.group(1))] = _number(row[1])
    return out


def load_quarterly_gdp(path: Path) -> dict[tuple[int, int], float]:
    """Quarterly nominal GDP (bn yen, original series) keyed by (year, quarter)."""
    out: dict[tuple[int, int], float] = {}
    year = None
    for row in csv.reader(io.StringIO(Path(path).read_bytes().decode("cp932"))):
        match = re.match(r"^\s*(?:(\d{4})/)?\s*(\d{1,2})\s*-\s*(\d{1,2})\.", row[0]) if row else None
        if not match:
            continue
        if match.group(1):
            year = int(match.group(1))
        out[(year, (int(match.group(2)) - 1) // 3 + 1)] = _number(row[1])
    return out


def same_period_gdp(quarterly: dict[tuple[int, int], float], year: int) -> float:
    """Q1-Q3 sum."""
    missing = [q for q in (1, 2, 3) if (year, q) not in quarterly]
    if missing:
        raise ValueError(f"GDP {year}: missing quarters {missing}")
    return sum(quarterly[(year, q)] for q in (1, 2, 3))


# ---- calculation --------------------------------------------------------------------------


def period_mean(monthly: pd.DataFrame, months, years) -> pd.DataFrame:
    """Mean over `months` per year and key; needs one finite value per (year, month, key)."""
    part = monthly[monthly["month"].isin(months) & monthly["year"].isin(years)]
    cells = ["year", "month", "key"]
    expected = pd.MultiIndex.from_product([years, months, monthly["key"].unique()], names=cells)
    found = pd.MultiIndex.from_frame(part[cells])
    if found.has_duplicates or len(expected.difference(found)) or not np.isfinite(part["value"]).all():
        raise ValueError(f"incomplete months for years {list(years)}: "
                         "need one finite value per (year, month, key)")
    return part.groupby(["year", "key"])["value"].mean().unstack()


def deviation_from_baseline(monthly: pd.DataFrame, months, years) -> pd.DataFrame:
    """Period mean minus the mean of the 2015-19 period means over the same months."""
    baseline = period_mean(monthly, months, BASELINE_YEARS).mean()  # a missing year raises
    return period_mean(monthly, months, years) - baseline


def quintile_gap(cpi: pd.DataFrame, share_diff: pd.Series, months, years) -> pd.Series:
    deviation = deviation_from_baseline(cpi, months, years)
    return (deviation[list(share_diff.index)] * share_diff).sum(axis=1)


def import_cost(prices: pd.DataFrame, import_values: dict, months, years) -> pd.Series:
    """Fixed-quantity cost (bn yen): annual quantity x len(months)/12 x price difference."""
    deviation = deviation_from_baseline(prices, months, years)
    quantity = pd.Series(import_values) * len(months) / 12
    return (deviation[list(quantity.index)] * quantity / 100).sum(axis=1)


def past_year_table(part: pd.Series, full: pd.Series, years) -> pd.DataFrame:
    """Jan-Sep vs full-year values and whether the year-on-year direction agrees."""
    rows = []
    for year in years:
        change_part = part[year] - part[year - 1]
        change_full = full[year] - full[year - 1]
        rows.append(
            {
                "year": year,
                "jan_sep": part[year],
                "full_year": full[year],
                "difference": part[year] - full[year],
                "jan_sep_change": change_part,
                "full_year_change": change_full,
                "same_direction": bool(np.sign(change_part) == np.sign(change_full)),
            }
        )
    return pd.DataFrame(rows)


def run(household: Path, group_import: Path, out_dir: Path, vintages: Path = VINTAGES,
        inputs_manifest: Path = INPUTS_MANIFEST) -> dict:
    input_digests = verify_inputs(
        {"household": household, "group_import": group_import}, inputs_manifest
    )
    digests = {d: verify_vintage(vintages / d) for d in (CPI_DIR, CGPI_DIR, GDP_DIR)}
    cpi = load_cpi(vintages / CPI_DIR / CPI_FILE)
    prices = load_import_prices(vintages / CGPI_DIR / "import_prices_extracted.csv")
    annual_gdp = load_annual_gdp(vintages / GDP_DIR / GDP_ANNUAL_FILE)
    quarterly_gdp = load_quarterly_gdp(vintages / GDP_DIR / GDP_QUARTERLY_FILE)
    share_diff = share_difference(household)
    values = load_import_values(group_import)

    part_years = list(range(2020, 2027))
    full_years = list(range(2020, 2026))  # 2026 is partial and never annualised
    gap_part = quintile_gap(cpi, share_diff, REF_MONTHS, part_years)
    gap_full = quintile_gap(cpi, share_diff, FULL_MONTHS, full_years)
    cost_part = import_cost(prices, values, REF_MONTHS, part_years)
    cost_full = import_cost(prices, values, FULL_MONTHS, full_years)
    gdp_part = pd.Series({y: same_period_gdp(quarterly_gdp, y) for y in part_years})
    gdp_full = pd.Series({y: annual_gdp[y] for y in full_years})
    ratio_part = cost_part / gdp_part * 100
    ratio_full = cost_full / gdp_full * 100

    jan_sep = pd.DataFrame(
        {
            "gap_q1_q5_pp": gap_part,
            "import_cost_bn_jpy": cost_part,
            "gdp_q1_q3_bn_jpy": gdp_part,
            "import_cost_gdp_pct": ratio_part,
        }
    ).rename_axis("year")
    checks = pd.concat(
        [
            past_year_table(part, full, CHECK_YEARS).assign(measure=name)
            for name, part, full in (
                ("gap_q1_q5_pp", gap_part, gap_full),
                ("import_cost_bn_jpy", cost_part, cost_full),
                ("import_cost_gdp_pct", ratio_part, ratio_full),
            )
        ],
        ignore_index=True,
    )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jan_sep.to_csv(out_dir / "jan_sep_values.csv")
    checks.to_csv(out_dir / "past_year_check.csv", index=False)
    meta = {
        "months": list(REF_MONTHS),
        "vintages": digests,
        "untracked_inputs": input_digests,
    }
    (out_dir / "inputs.json").write_text(json.dumps(meta, indent=2) + "\n")
    return {"jan_sep": jan_sep, "checks": checks}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--household", type=Path, required=True, help="household_quintile_2015_2024.csv")
    parser.add_argument("--group-import", type=Path, required=True, help="group_import_content.csv")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--vintages", type=Path, default=VINTAGES)
    args = parser.parse_args(argv)
    result = run(args.household, args.group_import, args.out_dir, args.vintages)
    print("=== past-year check: Jan-Sep vs full year ===")
    print(result["checks"].to_string(index=False))
    print("\n=== Jan-Sep values (reference) ===")
    print(result["jan_sep"].to_string())


if __name__ == "__main__":
    main()
