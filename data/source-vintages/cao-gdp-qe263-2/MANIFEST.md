# 内閣府 国民経済計算 四半期別GDP速報 2026年7-9月期2次速報 (ITEM-026 / DEC-029)

Immutable once written. `trade_loss.py` の `GDP_BN_BY_YEAR`（2022–2025 名目暦年GDP・国内総生産(支出側)）と、
`jan_sep_2026_reference.py` の四半期分母（名目原系列）の原本。前版 `../cao-gdp-qe262-2/` は保持。

| item | value |
|---|---|
| publisher | 内閣府 経済社会総合研究所 (ESRI), 2020年(令和2年)基準 |
| 公表 | 2026-12-08（1994年1-3月期〜2026年7-9月期 2次速報値。2025年度年次推計を反映） |
| 名目暦年 CSV | https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-mcy2632.csv |
| 名目原系列 CSV | https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/qe263_2/tables/gaku-mg2632.csv（季節調整系列 gaku-mk ではない） |
| Last-Modified | mcy: Mon, 07 Dec 2026 23:50:52 GMT／mg: Mon, 07 Dec 2026 23:50:50 GMT |
| retrieved | mcy: 2026-12-13 01:23 GMT／mg: 2026-12-13 02:16 GMT |
| 表 | 国内総生産(支出側)・単位 10億円・文字コード Shift_JIS(cp932)。原系列は年率換算していない四半期実額 |
| 整合確認 | 原系列 Q1–Q4 合計と暦年値の差は 2020–2025 で 0.1（丸め）以内 |
| 基準年の根拠 | `esri-toukei_2026-index.html`（https://www.esri.cao.go.jp/jp/sna/data/data_list/sokuhou/files/2026/toukei_2026.html）76行目「2020年（令和2年）基準」 |
| response headers | `response-headers-*.txt`（verbatim） |

## 利用条件・出典

内閣府ウェブサイトのコンテンツは、特記がない限り「公共データ利用規約（第1.0版）」が適用される
（https://www.cao.go.jp/notice/rule.html 。ESRI の利用案内 https://www.esri.cao.go.jp/jp/goriyou.html →「このホームページについて」
https://www.cao.go.jp/notice.html →利用規約、の順にたどって 2026-12-13 確認。同ページの適用外サイト一覧に ESRI はない）。
出典を明記して再配布する。CSV は無加工。

出典: 内閣府経済社会総合研究所「四半期別GDP速報」2026年7-9月期2次速報（上記URL）

## 採用値（コード登録は 2022–2025 のみ。他年は NaN）

| 年 | 名目GDP（10億円） |
|---|---:|
| 2022 | 584,458.2 |
| 2023 | 617,311.8 |
| 2024 | 641,025.2 |
| 2025 | 672,084.3 |

SHA-256 は `SHA256SUMS`。
