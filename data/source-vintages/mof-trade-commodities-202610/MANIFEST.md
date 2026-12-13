# 財務省貿易統計 主要商品別輸入（世界・月次）(ITEM-026)

Immutable once written. `src.analysis.import_volume_check` の入力。

| item | value |
|---|---|
| publisher | 財務省「貿易統計」 |
| file | `d61ma.csv`（世界・月別・輸入、主要商品別の数量と金額。金額は千円、数量の単位は商品ごとに異なる） |
| URL | https://www.customs.go.jp/toukei/suii/html/data/d61ma.csv |
| Last-Modified | Thu, 26 Nov 2026 23:30:30 GMT |
| retrieved | 2026-12-13。公開ファイルをバイト単位でそのまま保存（文字コード CP932） |
| 収録 | 1988-01〜2026-10（2026-11以降の行は値なし） |
| 応答ヘッダ | `response-headers-d61ma.csv.txt`（`Set-Cookie` 行は除いて保存） |

## 速報・確定の区分

2025年分は2026年11月12日に確定値が公表された（https://www.customs.go.jp/toukei/shinbun/happyou.htm ）。確定以降は数値を変更しない（同サイト「よくある質問」）。このファイルが2025年の確定値を含むことは、更新日（2026-11-26）が公表日より後であることからの**推論**で、個々の値を確定値の公表資料と照合してはいない。本研究では2025年以前を確定値と扱う。2026年の各月は確定前で、後で改定され得る。

## 利用条件・出典

税関ホームページの利用規約（https://www.customs.go.jp/kyotsu/rules.htm 、2026-12-13 確認）: 権利表記のないコンテンツには「公共データ利用規約（第1.0版）」(PDL1.0) が適用される。出典の記載を条件に複製・公衆送信・翻案等ができ、商用利用も可。加工した場合はその旨を記載する。別ルールの対象はロゴとキャラクターのみ。

出典: 財務省貿易統計（https://www.customs.go.jp/toukei/ ）。分析上の集計・比は本研究が加工して作成したもので、財務省の公表値ではない。
