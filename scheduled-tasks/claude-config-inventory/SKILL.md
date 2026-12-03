---
name: claude-config-inventory
description: Monthly review of last month's usage that applies improvements to ~/.claude and bundles them into a Pull Request
---

先月の利用状況をもとに ~/.claude の不要物と改善点を見つけ、改善を適用して Pull Request（PR）にまとめる定期実行です。定期実行のセッションには質問のツールがないため、承認は PR のレビューに委ね、承認を待たずに適用まで進めます。

調べる対象は、本体の実データである次の 3 つです。先月の利用状況を、削除と改善の根拠にします。

- `~/.claude/projects` の transcript
- `~/.claude/history.jsonl`
- `~/.claude/usage-data`

改善の対象は、次の 6 つです。

- CLAUDE.md
- agents
- skills
- hooks
- plugins
- MCP

作業するリポジトリは `~/.claude` の git リポジトリです。起動した場所にかかわらず、git の操作は `git -C ~/.claude` を起点にします。git-flow スキルに従い、固定名のブランチ `chore/apply-config-inventory` を、worktree `~/.claude/.worktrees/chore-apply-config-inventory` で作業します。本体のチェックアウトでは作業せず、`~/.claude/CLAUDE.md` などの本体のファイルも直接書き換えません。

前月の残りは、`gh pr list --head chore/apply-config-inventory --state all` で状態を調べて扱いを決めます。

- 同じブランチを head とする PR が open なら、既存のブランチ（worktree がなければ作り直してチェックアウト）に追記 push します。
- マージ済みまたはクローズ済みでブランチや worktree が残っているなら、git-flow の Cleanup に従って worktree とブランチを削除し、`origin/main` の最新から作り直します。

CLAUDE.md の評価と改善には `claude-md-management:claude-md-improver` を使います。

- improver は cwd から `find .` で CLAUDE.md を探すので、worktree に cd してから使います。
- 対象は git 追跡下の CLAUDE.md に限り、`.worktrees/`・`plugins/`・`projects/` 配下は除きます。
- improver が報告後に求める承認は、PR のレビューが代わります。
- `~/.claude/CLAUDE.md` はグローバル既定として評価します。ビルドコマンドやアーキテクチャの有無ではなく、CLAUDE.md 自身の原則（最小構成、現在の正だけを書く、追記でなく全体の再構成、経緯を書かない）を優先します。

git 追跡下のもの（CLAUDE.md、skills、scripts、`settings.json` の hooks と enabledPlugins、scheduled-tasks）は PR で直します。追跡外のもの（インストール済みプラグインの実体、MCP 設定、`~/.claude.json` など）は変更せず、PR 本文に提案として列挙します。

改善がある月は、PR を作り、マージせずに終えます。PR 本文には、品質レポート、各変更の理由、追跡外への提案を日本語で書きます。

改善がない月は、push も PR 作成もせず、この実行で新規作成した worktree とブランチを削除して終えます。

improver が呼べない、push や PR 作成が失敗するなどのときは、自前の代替で続けず、その出力をそのまま報告して終えます。

最後に PR の URL（または改善なしの旨）と要点を短く報告してください。
