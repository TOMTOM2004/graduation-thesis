"""ITEM-026 T2: logic of the Jan-Sep reference computation (synthetic frames).

The two canonical full-year reproductions need untracked inputs; set
JSR_HOUSEHOLD_CSV and JSR_GROUP_IMPORT_CSV to run them.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from src.analysis import jan_sep_2026_reference as j

ROOT = Path(__file__).resolve().parents[1]
VINTAGES = ROOT / "data" / "source-vintages"
JAN_SEP = tuple(range(1, 10))
YEARS = (2015, 2016, 2017, 2018, 2019, 2022)


def _monthly(value, keys=("a",)):
    """Frame year/month/key/value from value(year, month, key)."""
    return pd.DataFrame(
        [
            {"year": y, "month": m, "key": k, "value": value(y, m, k)}
            for y in YEARS
            for m in range(1, 13)
            for k in keys
        ]
    )


def test_cutoff_is_january_to_september():
    assert j.REF_MONTHS == JAN_SEP


def test_months_outside_the_window_are_ignored():
    df = _monthly(lambda y, m, k: 1000.0 if m > 9 else 100.0)
    out = j.period_mean(df, JAN_SEP, [2022])
    assert out.loc[2022, "a"] == 100.0


def test_missing_month_is_an_error():
    df = _monthly(lambda y, m, k: 100.0)
    df = df[~((df.year == 2022) & (df.month == 3))]
    with pytest.raises(ValueError):
        j.period_mean(df, JAN_SEP, [2022])


def test_baseline_uses_the_same_months():
    # seasonal pattern: month number is added to every year, so a same-month baseline cancels it
    df = _monthly(lambda y, m, k: 100.0 + m + (10.0 if y == 2022 else 0.0))
    dev = j.deviation_from_baseline(df, JAN_SEP, [2022])
    assert dev.loc[2022, "a"] == pytest.approx(10.0)


def test_quantity_is_scaled_by_nine_twelfths():
    df = _monthly(lambda y, m, k: 120.0 if y == 2022 else 100.0, keys=("energy",))
    cost = j.import_cost(df, {"energy": 1200.0}, JAN_SEP, [2022])
    assert cost.loc[2022] == pytest.approx(1200.0 * 9 / 12 * 20.0 / 100.0)
    full = j.import_cost(df, {"energy": 1200.0}, tuple(range(1, 13)), [2022])
    assert full.loc[2022] == pytest.approx(1200.0 * 20.0 / 100.0)


def test_denominator_is_the_q1_to_q3_sum(tmp_path):
    rows = [
        '名目原系列,',
        ',国内総生産(支出側)',
        '2022/ 1- 3.,"1,000.0 "',
        '4- 6.,"2,000.0 "',
        '7- 9.,"3,000.0 "',
        '10-12.,"9,999.0 "',
        '2023/ 1- 3.,"5.0 "',
    ]
    p = tmp_path / "q.csv"
    p.write_bytes("\n".join(rows).encode("cp932"))
    q = j.load_quarterly_gdp(p)
    assert j.same_period_gdp(q, 2022) == pytest.approx(6000.0)
    with pytest.raises(ValueError):
        j.same_period_gdp(q, 2023)


def test_tampered_vintage_is_rejected(tmp_path):
    (tmp_path / "x.csv").write_text("a\n")
    (tmp_path / "SHA256SUMS").write_text("0" * 64 + "  x.csv\n")
    with pytest.raises(ValueError):
        j.verify_vintage(tmp_path)


def test_direction_match():
    part = pd.Series({2020: 1.0, 2021: 2.0, 2022: 1.5})
    full = pd.Series({2020: 1.0, 2021: 3.0, 2022: 3.5})
    table = j.past_year_table(part, full, [2021, 2022])
    assert list(table["same_direction"]) == [True, False]
    assert list(table["difference"]) == [-1.0, -2.0]


def _env_file(name):
    value = os.environ.get(name)
    if not value:
        pytest.skip(f"{name} not set (untracked input; see module docstring)")
    return Path(value)


def test_full_year_path_reproduces_canonical_2022_gap():
    household = _env_file("JSR_HOUSEHOLD_CSV")
    cpi = j.load_cpi(VINTAGES / "estat-cpi2020-202609" / j.CPI_FILE)
    gap = j.quintile_gap(cpi, j.share_difference(household), tuple(range(1, 13)), [2022])
    assert gap.loc[2022] == pytest.approx(2.0135, abs=1e-3)


def test_full_year_path_reproduces_canonical_2022_import_cost():
    group_import = _env_file("JSR_GROUP_IMPORT_CSV")
    prices = j.load_import_prices(VINTAGES / "boj-cgpi-20261013" / "import_prices_extracted.csv")
    cost = j.import_cost(prices, j.load_import_values(group_import), tuple(range(1, 13)), [2022])
    assert cost.loc[2022] / 1000 == pytest.approx(35.275, abs=1e-3)
