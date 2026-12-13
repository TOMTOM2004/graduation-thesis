"""DEC-029: GDP_BN_BY_YEAR is pinned to the tracked QE263-2 vintage."""
import csv
import hashlib
import io
import re
from pathlib import Path

import pandas as pd

from src.analysis.trade_loss import GDP_BN_BY_YEAR, add_gdp_pct

VINTAGE = Path(__file__).resolve().parents[1] / "data" / "source-vintages" / "cao-gdp-qe263-2"


def _calendar_year_gdp() -> dict[int, float]:
    text = (VINTAGE / "gaku-mcy2632.csv").read_bytes().decode("cp932")
    out = {}
    for row in csv.reader(io.StringIO(text)):
        m = re.match(r"^(\d{4})/1-12\.", row[0]) if row else None
        if m:
            out[int(m.group(1))] = float(row[1].replace(",", ""))
    return out


def test_vintage_files_match_sha256sums():
    for line in (VINTAGE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((VINTAGE / name).read_bytes()).hexdigest() == digest, name


def test_registered_years_are_2022_to_2025_only():
    assert sorted(GDP_BN_BY_YEAR) == [2022, 2023, 2024, 2025]


def test_constants_equal_vintage_csv():
    csv_values = _calendar_year_gdp()
    for year, value in GDP_BN_BY_YEAR.items():
        assert value == csv_values[year], year


def test_unregistered_years_are_nan():
    out = add_gdp_pct(
        pd.DataFrame({"year": [2021, 2026], "total_corrected_bn_jpy": [1.0, 1.0]})
    )
    assert out["gdp_pct"].isna().all()
