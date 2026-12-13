# BOJ CGPI item-level linked indices and item weights (ITEM-026, import-cost decomposition)

Immutable once written. Read only by `src.analysis.import_cost_decomposition`.

| item | value |
|---|---|
| publisher | Bank of Japan, 企業物価指数 (CGPI) 2020年基準 |
| `cgpilink2.csv` | 接続指数（品目指数）。https://www.stat-search.boj.or.jp/info/cgpilink2.csv 、Last-Modified Fri, 01 Jul 2022 06:42:34 GMT。円ベースと契約通貨ベース、本件では2015-01〜2019-12を使用 |
| `2020cp.xlsx` | 2020年基準 基本分類指数 品目分類編成・ウエイト一覧（国内・輸出・輸入）。https://www.boj.or.jp/statistics/outline/exp/pi/cgpi_expref/2020cp.xlsx 、Last-Modified Mon, 28 Nov 2022 13:14:38 GMT。本件では「輸入」シートを使用（ウエイトは千分比） |
| retrieved | 2026-12-13 |
| files | 公開ファイルをバイト単位でそのまま保存。応答ヘッダは `response-headers-*.txt` |

## SHA-256

`SHA256SUMS` を参照。

## 利用条件

- `cgpilink2.csv`: 日本銀行時系列統計データ検索サイト「サイトのご利用上の留意点等」 https://www.stat-search.boj.or.jp/info/notice.html （2026-12-13 確認）。
- `2020cp.xlsx`: 日本銀行ウェブサイト「著作権・免責事項」 https://www.boj.or.jp/about/copyright.htm （2026-12-13 確認）。
- いずれも、出所の明記を条件に転載・複製が可能。ただし商用目的、無断転載禁止の注記がある部分、写真・イラスト・画像は事前相談が必要。無断の改変は不可。
- 本件は非商用の学術研究で、2ファイルは無改変で保存している。転載禁止の注記は、両ファイルの中身と、リンク元の2ページ（`https://www.boj.or.jp/statistics/outline/exp/pi/cgpi_2020/index.htm`、`https://www.stat-search.boj.or.jp/info/dload.html`）の本文を「無断・転載・禁じ」で検索して見当たらなかった。
- **未確認（ユーザー判断）**: 加工した抽出データ（系列の選択・並べ替え等）の公開再配布が改変禁止の条項に当たらないかは、日本銀行に確認していない。このディレクトリは加工ファイルを持たない。分解の結果は本研究による計算で、日本銀行の公表値ではない。

出所: 日本銀行「企業物価指数」。
