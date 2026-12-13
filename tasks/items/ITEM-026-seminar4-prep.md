---
id: ITEM-026
title: 第4回ゼミ発表（最終発表・2027-01予定）の準備 — データ鮮度再確認・デッキ同期・監査ブリーフ
status: in_progress
priority: P1
source: self
context: personal
created: 2026-12-13
updated: 2026-12-13
links: [slides/20270115-seminar4-final.html, slides/20270115-seminar4-script.md, docs/DESIGN.md, docs/decision-log.md, docs/data-sources/ITEM-025-data-freshness-20261022.md]
---

## 背景

第4回 = **最終発表**（[[project_seminar_schedule]]）。デッキ/原稿は既存（`slides/20270115-seminar4-final.html`・`slides/20270115-seminar4-script.md`）。日付はデッキ上「2027-01」で確定日・持ち時間は未確認（原稿見積り 14〜16分）。

ユーザー要求（2026-12-13）:
1. 最新状態の把握・ブランチ整理・現状を main へ載せる
2. 最新のデータを再収集し、進んだ点を確認する（「最新のデータ、情報」はデータ公表のみと解釈。文献・政策の再調査はしない。ユーザーが広げてよい）
3. 必要なら再計算し、第4回スライドを更新する。**結論は変わらない前提**
4. 監査（advisor による発表スライドの監査）の直前で止める

関連: [[ITEM-025]]（第3回準備・10月データ鮮度ゲートとDEC-028）／[[ITEM-024]]（第4回 戦争ニュース比較スライド）

## 現状 / next action

- [x] S1+S2 記録とブランチ状態: todo.md の古い行（マージ状態・DEC-028 正準値）を修正、ITEM-025 は証拠のある範囲だけ更新（通し練習・フィードバックは未完のまま）、本 ITEM を作成 → PR を stg へ → stg→main PR（**ユーザーがマージ**）。`tasks/todo-triage-20261203` は origin/stg への祖先確認後に削除
- [x] S3 データ鮮度ゲート（10月ゲートの再実施・8ソース）: 基準 = 現在採用中の入力（DEC-028 の BOJ 2026-10-13 vintage・GDP QE2026Q2 2次速報、2020基準CPI、2019家計調査ウェイト、2020 IO表固定、既存推定窓）を manifest＋SHA で固定。A なし／B 新期間のみ／C 既存期間改訂／D 方法論 に分類。2026年は部分年のまま（年平均化しない）。記録 = `docs/data-sources/` に新規
- [x] S4 影響確認: 依存窓内の C/D のみ最小の下流再計算（オフライン・scratch 出力）。重要性は丸める前の値・符号・順位・推論判断で判定し、次に表示精度。**結論・ヘッドライン数値・順位・推論判断が変わる場合は即停止しユーザーへエスカレーション**。小差は記録のみ、新 vintage 採用はユーザー判断
- [x] S5 第4回 HTML＋MD 原稿を同時に更新（単一の書き手）。先に claim ledger（主張→CSV/行/仕様・単位・vintage・DEC）。編集範囲 = 数値・vintage 参照・スライド/原稿の不一致・DEC-026〜028 との矛盾のみ。言い回しの懸念は監査ブリーフに候補として列挙し、編集しない。s11（第3回フィードバックへの応答）は実フィードバックまで placeholder のまま
- [x] S6 検証: `check_slides.py` エラー0、DESIGN.md Final Check、1280×720 実レンダ（実ナビゲーション・全フラグメント・カウントアップ着地値・getBoundingClientRect の棒比率）、Codex 受入レビュー、/code-review ゲート → PR を stg へ
- [x] S7 監査ブリーフのみ作成（`tasks/seminar4-audit-brief.md`・検証済みデッキの正確なコミットを明記・非公開情報なし）→ デッキと一緒にコミット → 2本目の stg→main PR（ユーザーがマージ）。**監査は実施しない**

未確定のユーザー入力（ブロックしない）: 第3回は実施済みか・実際のフィードバック／第4回の日時・持ち時間／Codex 用ツール（AGENTS.md・.agents/・.codex/）の公開可否／第3回原稿の未コミット編集の扱い。

## Decision log

- 2026-12-13: 計画 v2＋修正 A1〜A11（Codex 計画レビュー APPROVE-WITH-CHANGES・advisor レビュー反映）を採用。役割 = orchestrator（ユーザー対応・stg→main の引き渡し）／manager（S1〜S7 の割当・検証・統合・stg への PR）／データ担当（S3〜S4）／スライド担当（S5〜S6）／Codex（S4 差分・S5 デッキ差分の独立受入確認）。
- 2026-12-13: main チェックアウト（`codex/20260725-ic-claims`・未コミット変更あり）には触れない。`slides/20261101-seminar3-*`、`AGENTS.md`、`.agents/`、`.codex/`、`.review/code-review-uncommitted.md` はユーザー判断までコミットしない（公開リポジトリのため）。作業は origin/stg からの新規 worktree で行い、`git add -A` は使わず許可リストで stage する。
- 2026-12-13: stg→main PR は2本に分ける（Codex は1本を推奨したが、ユーザーがデータ・スライド作業の前に現状を main に載せることを明示要求したため）。
- 2026-12-13: 生データ保護 — 作業者は main チェックアウトの `data/raw` を絶対パスで読み取りのみ。計算は必要な入力を repo 外の scratch へコピー（SHA manifest）して行い、派生物も scratch へ。`data/raw` の SHA 一覧を作業前後で照合。`.env` は誰も読まない（既存コードがプロセス内で読む経路のみ可。不可なら e-Stat ソースは「未再検証」）。
- 2026-12-13: 2025年基準CPI は D（方法論変更）。10月記録の「gap への影響 <0.01pp」は未検証のため、scratch で時間を区切った感度分析を行う（採用ではない）。S3 が A/B のみなら正準出力は再計算せず、claim ledger は「DEC-028 出力へ追跡」と書く。
- 2026-12-13（S1〜S7 実施）: 記録 PR #17 を stg へ、stg→main PR #18 はユーザーがマージ。データ鮮度監査（`docs/data-sources/ITEM-026-data-freshness-20261213.md`）で表示値に効く改訂なし。GDP の QE2026Q3 2次速報は候補で、ユーザー判断まで DEC-028 の QE262-2 を維持（採用時に変わるのは非表示の2024年比 4.6→4.5% のみ）。正準出力は再計算せず（A5）。第4回原稿の枚数・出典表記・Shapiro 値・原油 LP の標本限定と b1 の棒を修正。監査ブリーフ = `tasks/seminar4-audit-brief.md`（対象コミット a90972e）。残り = 監査（別途）・s11・日時と持ち時間・通し練習
- 2026-12-13（追加タスク・ユーザー承認）: GDP を QE2026Q3 2次速報へ更新（DEC-029。表示値は不変、2024年比 4.6→4.5%）。2026年1–9月の参考計算スクリプト `src/analysis/jan_sep_2026_reference.py`（全ソース 2026-09 で揃え、1–9月どうしのみ比較・スライド未掲載・β/LP/戦争ニュース/Shapiro/政策は延長しない）と、データの公表段階一覧 `docs/data-sources/ITEM-026-data-stages.md` を追加。参考計算の数値はユーザーが先に確認し、デッキ・原稿へは未反映
- 2026-12-13（task 3・ユーザー決定）: 2026年1–9月の参考スライド s12b を結論 s12 の直後・参考文献の前に、使用データの付録 b2 を末尾に追加（本編16＋補足2＝全18枚）。比較は2025年1–9月とのみ、結論に含めない旨・2019年固定バスケット・公表段階を明記。数値は `src/analysis/jan_sep_2026_reference.py` の出力。監査ブリーフの対象コミットを更新。監査は未実施
