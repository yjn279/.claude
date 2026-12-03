---
name: claude-config-inventory
description: Monthly review of last month's usage that applies improvements to ~/.claude and bundles them into a Pull Request
---

先月の利用状況をもとに ~/.claude の不要物と改善点を見つけ、改善を適用して Pull Request（PR）にまとめる定期実行です。定期実行のセッションには質問のツールがないため、承認は PR のレビューに委ね、承認を待たずに適用まで進めます。

## 調査

先月の利用状況を本体の実データから調べ、削除と改善の根拠にします。

- `~/.claude/projects` の transcript
- `~/.claude/history.jsonl`
- `~/.claude/usage-data`

対象は次のとおりです。

- CLAUDE.md
- agents
- skills
- hooks
- plugins
- MCPs

## 適用

1. git-flow スキルに従い、`chore/apply-config-inventory` の固定名ブランチと worktree で作業します。同名の PR が open なら、そのブランチへ追記 push します。ブランチや worktree がマージ済みで残っているなら、git-flow に沿って片付け、`origin/main` の最新から作り直します。
2. 編集は worktree 内の複製だけで行います。`~/.claude/CLAUDE.md` などの本体のファイルは直接書き換えません。
3. CLAUDE.md の評価と改善には `claude-md-management:claude-md-improver` を使います。対象は git 追跡下の CLAUDE.md に限り、`.worktrees/`・`plugins/`・`projects/` 配下は除きます。improver が報告後に求める承認は、PR のレビューが代わります。
4. `~/.claude/CLAUDE.md` はグローバル既定として評価します。ビルドコマンドやアーキテクチャの有無ではなく、CLAUDE.md 自身の原則（最小構成、現在の正だけを書く、追記でなく全体の再構成、経緯を書かない）を優先します。
5. git 追跡下のもの（CLAUDE.md、skills、scripts、`settings.json` の hooks と enabledPlugins、scheduled-tasks）は PR で直します。追跡外のもの（インストール済みプラグインの実体、MCP 設定、`~/.claude.json` など）は変更せず、PR 本文に提案として列挙します。

## 報告

- 改善がある月は、PR を作り、マージせずに終えます。PR 本文には、品質レポート、各変更の理由、追跡外への提案を日本語で書きます。
- 改善がない月は、PR を作らず、その旨だけを報告して終えます。
- improver が呼べない、push や PR 作成が失敗するなどのときは、自前の代替で続けず、その出力をそのまま報告して終えます。

最後に PR の URL（または改善なしの旨）と要点を短く報告してください。
