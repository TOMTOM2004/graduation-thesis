# e-Stat 消費者物価指数（2020年基準）交通・通信と教育の品目抜粋 2015-01〜2026-09 (ITEM-026 T7)

Immutable once written. `src/analysis/category_item_drivers.py` の入力。

| item | value |
|---|---|
| publisher | 総務省統計局「消費者物価指数（2020年基準）」／政府統計の総合窓口(e-Stat) |
| 表 | statsDataId 0003427113（全国・指数）。公開日 2026-11-20 |
| retrieved | 2026-12-13 01:24–01:25 UTC（e-Stat API getStatsData。`../estat-cpi2020-202609/` と同じ応答） |
| 抽出 | 72系列・10,032行。月次 2015-01〜2026-09（`0181` と `7315` は81か月分のみ収録）。値は無加工 |
| 照合 | `0111`（交通・通信）と `0118`（教育）は `../estat-cpi2020-202609/` と全一致（テストで確認） |
| ファイル | `cpi_items_edu_transport_201501_202609.csv`（UTF-8） |

APIキー・リクエストURLは保存していない。

## 抽出方法

API 応答 JSON（7ページ）の値を結合し、次の条件で抽出した。

1. 表章項目 `tab_code` = 1（指数）、地域 `area_code` = 00000（全国）。
2. 品目 `cat01_code`: 品目一覧の掲載順で `0111`（交通・通信）から `0121`（補習教育）に属する3品目の末尾まで（中分類・小分類を含む）と、`0001`（総合）。
3. 時間コードの月の2つの桁（7–8桁目と9–10桁目）が同じ 01–12 の行（月次）。2015000101 〜 2026000909。
4. 列 `tab_code, cat01_code, cat01_name, time_code, value`。`cat01_code`、`time_code` の順に並べ替え。

ウエイトはこのファイルに含まない（`category_item_drivers.py` 内の定数。出典はそのモジュールの説明）。

## 抽出元（API 応答 JSON・PARAMETER 要素を除去して保存・repo 外）

| 取得物 | SHA-256 |
|---|---|
| page1 | `8e1986b35309513942c9d97c8c045c608c4620f2429265e0251d264d4feff656` |
| page2 | `825dac54cf8a3bb9e50a3895c59d7e965d506d7d35b67146940c8529ee9ebb89` |
| page3 | `ffa85bdd0540403e25a861a6e53bef8d1b5888d366286a27008ad4b6250fd3a0` |
| page4 | `7766330efbc7e0e6b4426be22990872e88553bd0c93adcfd9e393748caac22c7` |
| page5 | `616b6434d3d201b3ea74c466e82399d54b9418b1a57d0af763d8def76157fa20` |
| page6 | `26146aab0c86dba9bf5ccc5c5f653ed3d93a7f29d5d340b2ac9ba723e5fb77cb` |
| page7 | `0022468127148abe1a57684fef057f189daa117f2d4adf34e1ce3aa8ed8ca3b5` |

## 利用条件・出典

e-Stat 利用規約（https://www.e-stat.go.jp/terms-of-use 、政府標準利用規約2.0準拠・CC BY 4.0 互換。2026-12-13 確認）。
出典記載と加工の明示を条件に再配布可。

出典: 政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）「消費者物価指数（2020年基準）」総務省統計局。
本ファイルは上記を抽出・加工して作成。

このサービスは、政府統計総合窓口(e-Stat)のAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。
