# BOJ CGPI source vintage 2026-12-10 (ITEM-026, Jan-Sep reference only)

Immutable once written. **Read only by `src.analysis.jan_sep_2026_reference`.** The canonical full-year pipeline
stays on `../boj-cgpi-20261013/` (DEC-028).

| item | value |
|---|---|
| publisher | Bank of Japan, 企業物価指数 (CGPI) 2020年基準 |
| release | 2026-12-10 (2026年11月速報); data through 2026-11 |
| zip URL | https://www.stat-search.boj.or.jp/info/cgpi_m_jp.zip |
| zip Last-Modified | Thu, 10 Dec 2026 00:28:01 GMT |
| link CSV URL | https://www.stat-search.boj.or.jp/info/cgpilink1.csv |
| link CSV Last-Modified | Fri, 22 Apr 2022 01:11:26 GMT (same bytes as in the 2026-10-13 vintage) |
| retrieved | 2026-12-13 01:23 UTC (10:23 JST); copied byte-for-byte |
| response headers | `response-headers-*.txt` (verbatim) |

## SHA-256

Source (official, byte-exact):

| file | bytes | sha256 |
|---|---:|---|
| cgpi_m_jp.zip | 350574 | `dacd3b1209539f14caf222c21bcaf57df9498ca4e07494a75d32e212a065806d` |
| cgpilink1.csv | 333873 | `cf38d934941925c001fbdf55f6f659c03b10699155a1bf8ba89e29fd9400f4e1` |

Derived by this project (not BOJ files; do not hand-edit): `import_prices_extracted.csv` (selected import price
series) and `domestic_cgpi.csv` (domestic total average). Hashes in `SHA256SUMS`.

## Regeneration of derived files

Copy `cgpi_m_jp.zip` and `cgpilink1.csv` into an empty directory `<dir>`, then from the repo root:

```
CGPI_SOURCE_DIR=<dir> \
  .venv/bin/python -c "from src.data.fetch_import_prices import extract_import_prices, extract_domestic_cgpi as d; extract_import_prices(); d()"
```

The same code re-extracts the 2026-10-13 vintage byte-identically (checked 2026-12-13).

## Terms of use

Source: 「日本銀行時系列統計データ検索サイト」, サイトのご利用上の留意点等
(https://www.stat-search.boj.or.jp/info/notice.html, read 2026-12-13).

- 転載・複製 is permitted with 出所の明記, except: (i) commercial purposes, (ii) parts marked as no reproduction,
  (iii) photos, illustrations or image data. Those need prior consultation with the BOJ.
- 当サイトの内容は日本銀行に無断で改変できない.
- Here: non-commercial academic research; the two BOJ files are stored unmodified; the derived CSVs are this
  project's extracts, not BOJ publications.
- **Unconfirmed (user decision):** whether public redistribution of the two derived CSVs (series selected, relabelled
  and reshaped from the BOJ files) is permitted under the no-alteration clause has not been confirmed with the BOJ.
  This vintage follows the same form as the 2026-10-13 vintage already tracked on main. Fallback if not permitted:
  keep only the two unmodified BOJ files and regenerate the CSVs locally with the command above.

出所: 日本銀行「企業物価指数」(日本銀行時系列統計データ検索サイト).

## Differences from the 2026-10-13 vintage

- 2015-01..2025-12: identical for all 11 import price series and the domestic total average.
- 2026-01..06: identical (same series).
- 2026-07..09: revised by BOJ (23 import price cells across the 11 series, 2 domestic total average cells).
- 2026-10, 2026-11: added. No month removed.
