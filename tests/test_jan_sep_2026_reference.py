"""ITEM-026 T2: logic of the Jan-Sep reference computation (synthetic frames).

The two canonical full-year reproductions need untracked inputs; set
JSR_HOUSEHOLD_CSV and JSR_GROUP_IMPORT_CSV to run them.
"""
import hashlib
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.analysis import jan_sep_2026_reference as j
from src.data import fetch_import_prices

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


def test_duplicated_month_does_not_mask_a_missing_one():
    df = _monthly(lambda y, m, k: 100.0)
    august = df[(df.year == 2022) & (df.month == 8)]
    df = df[~((df.year == 2022) & (df.month == 9))]
    df = pd.concat([df, august])  # still nine rows for Jan-Sep 2022
    with pytest.raises(ValueError, match="incomplete months"):
        j.period_mean(df, JAN_SEP, [2022])


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_non_finite_month_is_an_error(bad):
    df = _monthly(lambda y, m, k: bad if (y, m) == (2022, 3) else 100.0)
    with pytest.raises(ValueError, match="incomplete months"):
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


def _synthetic_inputs(tmp_path):
    """Minimal household and group-import CSVs, plus a manifest pinning their bytes."""
    household = tmp_path / "household.csv"
    pd.DataFrame(
        [
            {"time_code": 2019000000, "cat01_code": c, "cat02_code": 3, "cat03_code": q,
             "value": 1000.0 if c == 59 else 10.0 * q}
            for c in [*j.HH_TO_CPI_CODE, 59]
            for q in (1, 5)
        ]
    ).to_csv(household, index=False)
    group_import = tmp_path / "group.csv"
    pd.DataFrame({"group": j.GROUPS, "import_value_total": 100.0}).to_csv(group_import, index=False)
    manifest = tmp_path / "inputs.json"
    manifest.write_text(json.dumps({
        name: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for name, path in (("household", household), ("group_import", group_import))
    }))
    return household, group_import, manifest


@pytest.mark.parametrize("changed", ["household", "group_import"])
def test_changed_input_is_rejected_before_any_calculation(tmp_path, monkeypatch, changed):
    household, group_import, manifest = _synthetic_inputs(tmp_path)
    with {"household": household, "group_import": group_import}[changed].open("a") as f:
        f.write("\n")

    def not_reached(*args, **kwargs):
        raise AssertionError("work started before the input check")

    monkeypatch.setattr(j, "verify_vintage", not_reached)
    monkeypatch.setattr(j, "load_cpi", not_reached)
    with pytest.raises(ValueError, match=f"input SHA-256 mismatch: {changed}"):
        j.run(household, group_import, tmp_path / "out", inputs_manifest=manifest)
    assert not (tmp_path / "out").exists()


def test_committed_manifest_is_the_default_pin(tmp_path):
    household, group_import, _ = _synthetic_inputs(tmp_path)
    with pytest.raises(ValueError, match="input SHA-256 mismatch: household"):
        j.run(household, group_import, tmp_path / "out")
    pins = json.loads(j.INPUTS_MANIFEST.read_text())
    for name in ("household", "group_import"):
        assert len(pins[name]["sha256"]) == 64
        assert not Path(pins[name]["path"]).is_absolute()


@pytest.mark.parametrize(
    "directory, filename, month_marker",
    [
        (j.CPI_DIR, j.CPI_FILE, "2026000909"),
        (j.CGPI_DIR, "import_prices_extracted.csv", "2026-09"),
    ],
)
def test_run_fails_when_a_2026_month_is_missing(tmp_path, directory, filename, month_marker):
    household, group_import, manifest = _synthetic_inputs(tmp_path)
    vintages = tmp_path / "vintages"
    for name in (j.CPI_DIR, j.CGPI_DIR, j.GDP_DIR):
        shutil.copytree(VINTAGES / name, vintages / name)
    j.run(household, group_import, tmp_path / "ok", vintages, manifest)  # control: complete data

    target = vintages / directory / filename
    old_digest = hashlib.sha256(target.read_bytes()).hexdigest()
    lines = target.read_bytes().splitlines(keepends=True)
    kept = [line for line in lines if month_marker.encode() not in line]
    assert len(kept) < len(lines)
    target.write_bytes(b"".join(kept))
    sums = vintages / directory / "SHA256SUMS"
    sums.write_text(sums.read_text().replace(old_digest, hashlib.sha256(target.read_bytes()).hexdigest()))

    with pytest.raises(ValueError, match="incomplete months"):
        j.run(household, group_import, tmp_path / "out", vintages, manifest)


def test_reference_reads_the_20261210_cgpi_vintage():
    assert j.CGPI_DIR == "boj-cgpi-20261210"
    assert "import_prices_extracted.csv" in j.verify_vintage(VINTAGES / j.CGPI_DIR)


def test_canonical_pipeline_stays_on_the_20261013_vintage():
    assert fetch_import_prices.VINTAGE_DIR.name == "boj-cgpi-20261013"


@pytest.mark.parametrize(
    "filename, keys, series",
    [("import_prices_extracted.csv", ["group", "date"], 11), ("domestic_cgpi.csv", ["date"], 1)],
)
def test_vintages_are_identical_through_2025(filename, keys, series):
    def through_2025(directory):
        frame = pd.read_csv(VINTAGES / directory / filename)
        frame = frame[frame["date"].between("2015-01-01", "2025-12-31")]
        return frame.set_index(keys)["value"].sort_index()

    old, new = through_2025("boj-cgpi-20261013"), through_2025(j.CGPI_DIR)
    assert len(old) == 132 * series and not old.isna().any()
    pd.testing.assert_series_equal(old, new, check_exact=True)


def test_months_after_september_2026_do_not_change_the_results(tmp_path):
    household, group_import, manifest = _synthetic_inputs(tmp_path)
    vintages = tmp_path / "vintages"
    for name in (j.CPI_DIR, j.CGPI_DIR, j.GDP_DIR):
        shutil.copytree(VINTAGES / name, vintages / name)
    full = j.run(household, group_import, tmp_path / "full", vintages, manifest)

    target = vintages / j.CGPI_DIR / "import_prices_extracted.csv"
    old_digest = hashlib.sha256(target.read_bytes()).hexdigest()
    lines = target.read_bytes().splitlines(keepends=True)
    kept = [line for line in lines if b"2026-10" not in line and b"2026-11" not in line]
    assert len(lines) - len(kept) == 22  # 11 groups x October and November
    target.write_bytes(b"".join(kept))
    sums = vintages / j.CGPI_DIR / "SHA256SUMS"
    sums.write_text(sums.read_text().replace(old_digest, hashlib.sha256(target.read_bytes()).hexdigest()))
    cut = j.run(household, group_import, tmp_path / "cut", vintages, manifest)

    for key in ("jan_sep", "checks"):
        pd.testing.assert_frame_equal(full[key], cut[key], check_exact=True)


def _env_file(name, pin):
    """Path of an untracked input; it must match the pinned hash."""
    value = os.environ.get(name)
    if not value:
        pytest.skip(f"{name} not set (untracked input; see module docstring)")
    assert j.sha256_file(value) == json.loads(j.INPUTS_MANIFEST.read_text())[pin]["sha256"]
    return Path(value)


def test_full_year_path_reproduces_canonical_2022_gap():
    household = _env_file("JSR_HOUSEHOLD_CSV", "household")
    cpi = j.load_cpi(VINTAGES / "estat-cpi2020-202609" / j.CPI_FILE)
    gap = j.quintile_gap(cpi, j.share_difference(household), tuple(range(1, 13)), [2022])
    assert gap.loc[2022] == pytest.approx(2.0135, abs=1e-3)


def test_full_year_path_reproduces_canonical_2022_import_cost():
    group_import = _env_file("JSR_GROUP_IMPORT_CSV", "group_import")
    prices = j.load_import_prices(VINTAGES / j.CGPI_DIR / "import_prices_extracted.csv")
    cost = j.import_cost(prices, j.load_import_values(group_import), tuple(range(1, 13)), [2022])
    assert cost.loc[2022] / 1000 == pytest.approx(35.275, abs=1e-3)
