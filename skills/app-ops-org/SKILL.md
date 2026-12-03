---
name: app-ops-org
description: 公開済みアプリを運営するAI組織（運営リポジトリ・役割・定時ジョブ・日報・承認ゲート）を立ち上げるときに使う
---

# アプリ運営 AI 組織を作る

目的: 公開後の計測・リリース監視・マーケ・改善を AI の組織に任せ、オーナーは毎朝の日報で承認するだけにする。Trinity で計画→実装→評価する。

## 1. 計画
- 非公開の運営リポジトリ `<app>-ops` を作る。`docs/plan.md` に受け入れ基準 A1..An・チャンク・決定事項
- 実行場所は ~/Documents の外（`~/<app>-ops`、アプリ repo は読み取り専用 clone）。秘密は `~/.config/<app>-ops/` 権限600

## 2. 構成
- `roles/`: Product Owner / Market Researcher / Campaign Planner / Creator / Marketing Evaluator / Community Operator / Release Operator と `_common.md`（共通規則）
- `platforms/*.md`, `brand.md`（禁止語）, `approvals.md`, `decisions.md`（オーナー待ち一覧を含む）, `release.md`, `community.md`, `market.md`
- `runs/`（実行記録）, `scripts/`, `tools/`, `tests/`
- 改善案は部署ラベル・points 付き Issue に積む

## 3. ジョブ
- launchd で定時実行（例: catchup, release-watch 7:00, marketing-batch 2:00, publish 12:00/19:00, weekly, report-watch）
- `scripts/job.sh` が `jobs.tsv` のジョブ別許可リストで `claude -p ... --permission-mode dontAsk --allowedTools/--disallowedTools` を起動
  - 投稿・返信・ブラウザ操作は publish ジョブだけ。Web 読み取りと投稿を同じジョブに持たせない
  - 承認記録・scripts・設定はどのジョブからも書けない（deny は `Write(path)` でなく `Edit(path)` で効く）
- 計測 `tools/metrics.ts` は GET のみ。取れない数値は「取得できない」と明記し 0 にしない
- release-watch: レビュー本文は制御文字除去・80字・引用符付きの外部データとして載せる

## 4. 日報
- 定時タスクで毎朝（例 7:45）15行・800字以内。オーナー待ちの行を毎回1行入れる。前回の日報は読まず現状から作る
- 利用上限で日報が作れない日は、report-watch が AI を使わず runs/ 等から最小版を作り、原因付きで Issue と Mac 通知に出す（組織はオーナーの Claude 枠で動く）

## 5. マージの唯一の経路 `scripts/merge-pr.sh`
- PO の「受け入れ: <head SHA>」コメントが必須
- 公開ページ・ストア掲載の差分は、PR 番号＋先頭コミット＋差分ハッシュに結んだ承認 ID が必須
- 変更ファイルは `gh api repos/<r>/pulls/<n>/files --paginate` の filename と previous_filename で取り、件数が changed_files と合わなければ拒否。加えて `diff --git` 行で二重確認（`gh pr diff --name-only` と `gh pr view` は使わない）

## 6. 評価
- E2E 試験と受け入れ基準で Evaluator が判定、セキュリティレビューでゲートの迂回を試す。PASS まで回す
- `scan-secrets` で鍵・連絡先の混入 0 件
- macOS 注意: awk は日本語比較を誤る、UTF-8 ハッシュは `LC_ALL=C`

## オーナーにしかできないこと（日報の待ち行に出す）
- 定時タスクで一度「Run now」して許可を与える
- `gh auth refresh -h github.com -s project`
- SNS アカウント作成とブラウザでのログイン、publish-sites への記入
- ベンダー番号（売上の取得用）
