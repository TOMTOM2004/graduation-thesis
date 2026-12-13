"""ITEM-026 T8: accounting decomposition of the fixed-quantity import cost.

For group g and period p (calendar year, or January-September):

    cost_g,p = M_g(2020) * (months / 12) * (Y_p - Y_b) / 100

Y is the mean yen-basis import price index of the period, Y_b the 2015-19 mean of
the same months, M_g the 2020 IO import value (same definition as trade_loss and
jan_sep_2026_reference). This is accounting only; nothing here identifies causes.

Contract-currency price and conversion
--------------------------------------
C is the contract-currency-basis index and E = Y / C (period means; E is the BOJ
conversion effect on the basket, including the yen-invoiced part, not the dollar
rate). Exactly,

    Y - Y_b = (C - C_b) * E_b            price term at base conversion
            + (E - E_b) * C_b            conversion term at base price
            + (C - C_b) * (E - E_b)      interaction

Primary split: half of the interaction to each part (Shapley). Reported beside
it: the three terms, and both extremes (all interaction to price / to FX).

Items
-----
Item part = group quantity * w_i / W_g * (item index - item baseline), with BOJ
2020-base import weights. From 2020 the weighted item indices reproduce the group
index up to publication rounding. Before 2020 the linked indices are built series
by series and some items have none, so level costs carry an explicit residual
(group minus the sum of items). Changes between two periods need no baseline and
cover every item.

Changes
-------
direct_change splits the change between two periods itself, with the earlier
period as the base (same formula, C_b and E_b taken from the earlier period).
It is not the difference of two level splits, whose interaction terms are both
measured against 2015-19.

Run from the repo root:
    python -m src.analysis.import_cost_decomposition --group-import <csv> --out-dir <dir>
"""
from __future__ import annotations

import argparse
import io
import json
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd

from src.analysis import jan_sep_2026_reference as j
from src.analysis.import_content import GROUPS

INPUTS_MANIFEST = Path(__file__).with_name("import_cost_decomposition_inputs.json")
BULK_DIR = j.CGPI_DIR  # boj-cgpi-20261210: cgpi_m_jp.zip (2020-) and cgpilink1.csv (-2019)
ITEM_DIR = "boj-cgpi-items-weights-20261213"

TOTAL = "00000000"
CLASSES = {  # series suffix, class name in the weight workbook
    "food": ("00120001", "飲食料品・食料用農水産物"),
    "textiles": ("00220001", "繊維品"),
    "metals": ("00320001", "金属・同製品"),
    "wood": ("00420001", "木材・木製品・林産物"),
    "energy": ("00520001", "石油・石炭・天然ガス"),
    "chemicals": ("00620001", "化学製品"),
    "general_machinery": ("00720001", "はん用・生産用・業務用機器"),
    "electronics": ("00820001", "電気・電子機器"),
    "transport": ("00920001", "輸送用機器"),
    "other": ("01020001", "その他産品・製品"),
}
ITEM_DIGIT = {"food": "1", "metals": "3", "wood": "4", "energy": "5", "chemicals": "6"}
ENERGY_PARTS = {"crude_oil": ["原油"], "lng": ["液化天然ガス"], "coal": ["原料炭", "一般炭"]}

PERIODS = {str(y): (j.FULL_MONTHS, y) for y in range(2021, 2026)}
PERIODS.update({f"JS{y}": (j.REF_MONTHS, y) for y in (2025, 2026)})
CHANGES = [("2021", "2022"), ("2022", "2023"), ("2023", "2024"), ("2024", "2025"), ("JS2025", "JS2026")]


def _norm(text) -> str:
    return unicodedata.normalize("NFKC", str(text)).replace(" ", "").replace("\n", "")


# ---- loaders ------------------------------------------------------------------------------


def _read_boj(source) -> pd.DataFrame:
    return pd.read_csv(source, encoding="shift_jis", low_memory=False)


def _wide(frame: pd.DataFrame, first: int, last: int) -> pd.DataFrame:
    """Series code x yyyymm (int) within [first, last]."""
    frame = frame.set_index(frame.columns[0])
    columns = [c for c in frame.columns if str(c).isdigit() and first <= int(c) <= last]
    out = frame[columns].apply(pd.to_numeric, errors="coerce")
    out.columns = [int(c) for c in columns]
    return out


def load_indices(vintages: Path = j.VINTAGES) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(monthly index table: code x yyyymm for 2015-01.., item names by code)."""
    with zipfile.ZipFile(vintages / BULK_DIR / "cgpi_m_jp.zip") as archive:
        bulk = _read_boj(io.BytesIO(archive.read(archive.namelist()[0])))
    linked = pd.concat([
        _wide(_read_boj(vintages / BULK_DIR / "cgpilink1.csv"), 201501, 201912),
        _wide(_read_boj(vintages / ITEM_DIR / "cgpilink2.csv"), 201501, 201912),
    ])
    linked = linked[~linked.index.duplicated()]
    recent = _wide(bulk, 202001, 999912)
    table = linked.reindex(recent.index).join(recent)
    names = bulk.set_index(bulk.columns[0]).iloc[:, 1].map(lambda s: _norm(s.split("/")[-1].lstrip("_")))
    return table, names


def load_weights(path: Path) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    """(class weight, {class: {item name: weight}}) from the workbook's 輸入 sheet (per 1000)."""
    sheet = pd.read_excel(path, sheet_name="輸入", header=None)
    keys = {_norm(name): key for key, (_, name) in CLASSES.items()}
    class_weight, items, current = {}, {}, None
    for row in sheet.iloc[1:].itertuples(index=False):
        if isinstance(row[0], str):
            current = keys[_norm(row[0])]
            class_weight[current], items[current] = float(row[1]), {}
        if isinstance(row[6], str) and current:
            items[current][_norm(row[6])] = float(row[7])
    return class_weight, items


def item_codes(names: pd.Series, items: dict[str, dict[str, float]]) -> dict[str, dict[str, str]]:
    """{group: {item name: yen-basis code}}, one-to-one with the weight list."""
    out = {}
    for group, digit in ITEM_DIGIT.items():
        found = {name: code for code, name in names.items() if code.startswith(f"PRCG20_2600{digit}5")}
        if set(found) != set(items[group]):
            raise ValueError(f"{group}: items differ between series and weights: {set(found) ^ set(items[group])}")
        out[group] = {name: found[name] for name in items[group]}
    return out


def yen(suffix: str) -> str:
    return f"PRCG20_26{suffix}"


def contract(code: str) -> str:
    return code.replace("PRCG20_26", "PRCG20_25", 1)


# ---- calculation --------------------------------------------------------------------------


def period_values(table: pd.DataFrame, code: str, months, year) -> float:
    """Mean over the months of one year; NaN unless every month is present."""
    if code not in table.index:
        return float("nan")
    return float(table.loc[code].reindex([year * 100 + m for m in months]).mean(skipna=False))


def baseline(table: pd.DataFrame, code: str, months) -> float:
    values = [period_values(table, code, months, y) for y in j.BASELINE_YEARS]
    return float(pd.Series(values).mean(skipna=False))


def split(y: float, c: float, y_base: float, c_base: float) -> dict[str, float]:
    """Exact split of y - y_base into price / conversion / interaction."""
    e, e_base = y / c, y_base / c_base
    price_base = (c - c_base) * e_base
    fx_base = (e - e_base) * c_base
    interaction = (c - c_base) * (e - e_base)
    return {
        "total": y - y_base,
        "contract": price_base + interaction / 2,
        "fx": fx_base + interaction / 2,
        "price_at_base_fx": price_base,
        "fx_at_base_price": fx_base,
        "interaction": interaction,
        "contract_all_interaction": price_base + interaction,
        "fx_all_interaction": fx_base + interaction,
    }


def observed(table: pd.DataFrame, code: str, months, year) -> float:
    """period_values for a period that must be complete: a missing month is an error."""
    value = period_values(table, code, months, year)
    if pd.isna(value):
        raise ValueError(f"{code}: missing month in {year}")
    return value


def series_split(table: pd.DataFrame, code: str, months, year, scale: float = 1.0) -> dict[str, float]:
    """Level split against 2015-19. A missing baseline gives NaN; a missing period month raises."""
    parts = split(observed(table, code, months, year), observed(table, contract(code), months, year),
                  baseline(table, code, months), baseline(table, contract(code), months))
    return {k: v * scale for k, v in parts.items()}


def quantity(values: dict[str, float], group: str, months) -> float:
    """Bn yen per index point."""
    return values[group] * len(months) / 12 / 100


def group_costs(table: pd.DataFrame, values: dict[str, float]) -> pd.DataFrame:
    rows = []
    for label, (months, year) in PERIODS.items():
        for group in GROUPS:
            parts = series_split(table, yen(CLASSES[group][0]), months, year, quantity(values, group, months))
            rows.append({"period": label, "group": group, **parts})
    return pd.DataFrame(rows)


def item_costs(table, values, class_weight, items, codes, groups: pd.DataFrame) -> pd.DataFrame:
    """Level cost by item, plus one residual row per group and period that closes the sum."""
    rows = []
    for label, (months, year) in PERIODS.items():
        for group in GROUPS:
            part_rows = []
            for name, code in codes[group].items():
                scale = quantity(values, group, months) * items[group][name] / class_weight[group]
                part_rows.append({"period": label, "group": group, "item": name,
                                  **series_split(table, code, months, year, scale)})
            whole = groups[(groups["period"] == label) & (groups["group"] == group)].iloc[0]
            frame = pd.DataFrame(part_rows)
            columns = [c for c in frame.columns if c not in ("period", "group", "item")]
            residual = {c: whole[c] - frame[c].sum() for c in columns}  # NaN rows are skipped
            rows += part_rows + [{"period": label, "group": group, "item": "residual", **residual}]
    return pd.DataFrame(rows)


def level_summary(groups: pd.DataFrame) -> pd.DataFrame:
    """Energy and the five-group total for each period (every split column summed)."""
    columns = [c for c in groups.columns if c not in ("period", "group")]
    energy = groups[groups["group"] == "energy"].set_index("period")[columns].assign(scope="energy")
    total = groups.groupby("period", sort=False)[columns].sum().assign(scope="total")
    return pd.concat([energy, total]).reset_index()


def energy_parts(items_table: pd.DataFrame) -> pd.DataFrame:
    """Crude oil / LNG / coal / petroleum products / residual for each period."""
    energy = items_table[items_table["group"] == "energy"]
    lookup = {name: part for part, names in ENERGY_PARTS.items() for name in names}
    part = energy["item"].map(lambda n: lookup.get(n, "residual" if n == "residual" else "petroleum_products"))
    columns = [c for c in energy.columns if c not in ("period", "group", "item")]
    return energy.assign(part=part).groupby(["period", "part"], sort=False)[columns].sum(min_count=1).reset_index()


def item_changes(table, values, class_weight, items, codes) -> pd.DataFrame:
    """Change in cost between two periods for every item (no baseline needed)."""
    rows = []
    for start, end in CHANGES:
        months, year0 = PERIODS[start]
        _, year1 = PERIODS[end]
        for group in GROUPS:
            scale = quantity(values, group, months)
            whole = scale * (observed(table, yen(CLASSES[group][0]), months, year1)
                             - observed(table, yen(CLASSES[group][0]), months, year0))
            done = 0.0
            for name, code in codes[group].items():
                change = scale * items[group][name] / class_weight[group] * (
                    observed(table, code, months, year1) - observed(table, code, months, year0))
                done += change
                rows.append({"from": start, "to": end, "group": group, "item": name, "change": change})
            rows.append({"from": start, "to": end, "group": group, "item": "residual", "change": whole - done})
    return pd.DataFrame(rows)


def direct_changes(table, values) -> pd.DataFrame:
    """Change between two periods split with the earlier period as base, by group, energy and total."""
    rows = []
    for start, end in CHANGES:
        months, year0 = PERIODS[start]
        _, year1 = PERIODS[end]
        total = None
        for group in GROUPS:
            code = yen(CLASSES[group][0])
            parts = split(observed(table, code, months, year1), observed(table, contract(code), months, year1),
                          observed(table, code, months, year0), observed(table, contract(code), months, year0))
            parts = {k: v * quantity(values, group, months) for k, v in parts.items()}
            total = parts if total is None else {k: total[k] + parts[k] for k in total}
            rows.append({"from": start, "to": end, "scope": group, **parts})
        rows.append({"from": start, "to": end, "scope": "total", **total})
    return pd.DataFrame(rows)


def residual_terms(table, values, class_weight, items, codes) -> pd.DataFrame:
    """For groups whose items all have 2015-19 series, the two sources of the residual row.

    residual = q * (sum_i w_i B_i / W - B_g)      linked 2015-19 series do not add up
             + q * (Y_g - sum_i w_i Y_i / W)      publication rounding in the period
    """
    rows = []
    for label, (months, year) in PERIODS.items():
        for group in GROUPS:
            weights = pd.Series(items[group]) / class_weight[group]
            base = pd.Series({n: baseline(table, c, months) for n, c in codes[group].items()})
            if base.isna().any():
                continue
            now = pd.Series({n: observed(table, c, months, year) for n, c in codes[group].items()})
            code = yen(CLASSES[group][0])
            q = quantity(values, group, months)
            rows.append({"period": label, "group": group,
                         "baseline_term": q * ((weights * base).sum() - baseline(table, code, months)),
                         "period_term": q * (observed(table, code, months, year) - (weights * now).sum())})
    return pd.DataFrame(rows)


def monthly_costs(table, values, years_months, base_months) -> pd.DataFrame:
    """Month x group cost; summed over base_months of a year it equals that period's cost."""
    rows = []
    bases = {g: baseline(table, yen(CLASSES[g][0]), base_months) for g in GROUPS}
    for year, month in years_months:
        row = {"year": year, "month": month}
        for group in GROUPS:
            index = observed(table, yen(CLASSES[group][0]), (month,), year)
            row[group] = values[group] / 12 / 100 * (index - bases[group])
        row["total"] = sum(row[g] for g in GROUPS)
        rows.append(row)
    return pd.DataFrame(rows)


def coverage(table, class_weight) -> pd.DataFrame:
    """Total import price index beside its ten classes, in index points against 2015-19."""
    rows = []
    for label, (months, year) in PERIODS.items():
        total = series_split(table, yen(TOTAL), months, year)
        rows.append({"period": label, "class": "total_index", "weight": 1000.0, "in_cost": False, **total})
        sums = dict.fromkeys(total, 0.0)
        for key, (suffix, _) in CLASSES.items():
            parts = series_split(table, yen(suffix), months, year, class_weight[key] / 1000)
            sums = {k: sums[k] + parts[k] for k in sums}
            rows.append({"period": label, "class": key, "weight": class_weight[key], "in_cost": key in GROUPS, **parts})
        rows.append({"period": label, "class": "residual", "weight": float("nan"), "in_cost": False,
                     **{k: total[k] - sums[k] for k in sums}})
    return pd.DataFrame(rows)


def index_reproduction(table, class_weight, items, codes) -> pd.DataFrame:
    """Largest gap between the weighted item indices and the published group index (points)."""
    rows = []
    for group in GROUPS:
        for basis, convert in (("yen", lambda c: c), ("contract", contract)):
            for span, first, last in (("2015-19", 201501, 201912), ("2020-", 202001, 999912)):
                months = [m for m in table.columns if first <= m <= last]
                data = table.reindex([convert(c) for c in codes[group].values()])[months]
                usable = data.notna().all(axis=1).to_numpy()
                weights = pd.Series(list(items[group].values()), index=data.index)[usable]
                mean = data[usable].mul(weights, axis=0).sum() / weights.sum()
                gap = mean - table.loc[convert(yen(CLASSES[group][0])), months]
                rows.append({"group": group, "basis": basis, "span": span, "max_abs_gap": float(gap.abs().max()),
                             "items_without_series": int((~usable).sum())})
    return pd.DataFrame(rows)


def run(group_import: Path, out_dir: Path, vintages: Path = j.VINTAGES,
        inputs_manifest: Path = INPUTS_MANIFEST) -> dict:
    digests = j.verify_inputs({"group_import": group_import}, inputs_manifest)
    checked = {d: j.verify_vintage(vintages / d) for d in (BULK_DIR, ITEM_DIR)}
    values = j.load_import_values(group_import)
    table, names = load_indices(vintages)
    class_weight, items = load_weights(vintages / ITEM_DIR / "2020cp.xlsx")
    codes = item_codes(names, items)

    groups = group_costs(table, values)
    by_item = item_costs(table, values, class_weight, items, codes, groups)
    months = [(y, m) for y in range(2021, 2027) for m in range(1, 13) if (y, m) <= (2026, 9)]
    monthly_js = monthly_costs(table, values, [(y, m) for y in (2025, 2026) for m in j.REF_MONTHS], j.REF_MONTHS)
    result = {
        "group_cost": groups,
        "level_summary": level_summary(groups),
        "item_cost": by_item,
        "energy_parts": energy_parts(by_item),
        "item_change": item_changes(table, values, class_weight, items, codes),
        "direct_change": direct_changes(table, values),
        "residual_terms": residual_terms(table, values, class_weight, items, codes),
        "monthly_full_year_base": monthly_costs(table, values, months, j.FULL_MONTHS),
        "monthly_jan_sep_base": monthly_js,
        "coverage": coverage(table, class_weight),
        "index_reproduction": index_reproduction(table, class_weight, items, codes),
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in result.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False)
    meta = {"vintages": checked, "untracked_inputs": digests}
    (out_dir / "inputs.json").write_text(json.dumps(meta, indent=2) + "\n")
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--group-import", type=Path, required=True, help="group_import_content.csv")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(args.group_import, args.out_dir)
    pd.set_option("display.width", 200)
    for name in ("group_cost", "direct_change", "energy_parts", "index_reproduction"):
        print(f"\n=== {name} ===")
        print(result[name].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
