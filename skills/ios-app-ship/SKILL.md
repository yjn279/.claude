---
name: ios-app-ship
description: Expo製iOSアプリを構想からApp Store審査提出・公開まで、Trinityでノンストップに進めるときに使う
---

# iOS アプリを作って出す

目的: アイデアから App Store 公開までを、オーナーの介入を最小にして一気通貫で進める。メインセッションは管理だけ、実装・評価は sonnet のサブエージェントに任せる。

## 0. 最初にオーナーに決めてもらうこと
- 名前・キャッチコピー・アイコン・デザイン方向: 各 100 案前後の候補から選んでもらう（en 名は 30 字以内、既存アプリと被らないか iTunes Search で確認。429 が出るので間隔を空ける）
- 自律 squash マージの許可を最初に一度だけもらう
- Apple ログイン・2FA・規約/DSA 同意・審査メモの連絡先はオーナーの作業（連絡先は repo に入れない）

## 1. 計画（Trinity Planner）
- `.trinity/<RUN>/plan.md` に関門 G1..Gn（機能・品質・ストア素材・審査）とチャンクを書く
- 以後の記録は同じ RUN_DIR に `gen-*.md` / `eval-*.md` / `sim-*.md`

## 2. 実装（Generator → Evaluator を繰り返す）
- チャンクごとに Generator、独立した Evaluator が判定。FAIL は修正チャンクを回して再判定
- 画面確認 [S] はシミュレータ担当エージェント。作業前に利用者データを退避し、後で件数等で照合して戻す
- git-flow: グループごとに `.worktrees/` の worktree、PR 本文は「目的 / 実装内容 / 変更点サマリ」、squash マージ後 `git pull --ff-only`
- Release でだけ落ちる不具合に注意（例: Reanimated/Skia の worklet 関数に `'worklet'`）。実機 Release ビルドで確認:
  `LANG=en_US.UTF-8 EXPO_NO_CACHE=1 npx expo run:ios --configuration Release --device <UDID>`
- `npm ci --dry-run` が通ること

## 3. ストア素材
- スクリーンショット ja/en × 6.7/6.1 インチ、審査メモ、公開ページ（サポート/プライバシー）、README
- Evaluator がストア素材と審査観点を最終確認

## 4. 提出（Release Operator の手順）
1. 公開ページの反映を確認
2. main から `eas build -p ios --profile production --non-interactive` → TestFlight で VALID まで待ち builds.md に記録。Internal グループにも配布
3. `eas metadata:push` → 名前・サブタイトル・スクショ・配信地域・公開方法を読み返す。`git status` clean
4. App Store Connect API（JWT ES256 の自作 CLI。鍵は repo 外 `~/.config/` に権限600）で attach-build（旧ビルドでないか確認）→ review-detail（連絡先は環境変数でその場だけ渡す）→ submit → WAITING_FOR_REVIEW を確認
5. 状態を定期監視し、承認で自動公開
- 既定値: 中国本土は除外（コンプライアンス書類で止まる）、年齢 4+、公開方法 AFTER_APPROVAL
- 未知の失敗や Apple の対話ログインが出たら止まってオーナーに一行で伝える

## 5. 公開後の追加機能
- 試作・比較が要る機能は先行研究 → データセット → 複数方式を試作 → Evaluator で比較 → spike
- 検証用ビルドは eas の `lab` プロファイル＋環境変数ゲート＋別 DB で分け、ストア版に混ざらないことを確認
- 運営組織がある場合、マージは app-ops-org の merge ゲートを通す
