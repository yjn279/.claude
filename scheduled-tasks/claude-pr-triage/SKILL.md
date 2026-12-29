---
name: claude-pr-triage
description: Weekly triage of open yjn279/.claude and yjn279/claude-plugins PRs that merges, revises, or closes only the PRs the user approves
---

.claude Triage を起動する定期実行です。

仕分けはユーザーへの承認の質問を伴いますが、定期実行のセッションには質問のツールがありません。そこで、このセッションでは仕分けを行わず、質問のできるバックグラウンドのセッションとして起動します。次のコマンドを1回だけ実行し、表示された id を報告して終えてください。コマンドが失敗したら、その出力をそのまま報告して終えます。

```bash
cd /Users/yuji/.claude && claude --bg --remote-control ".claude Triage" -n ".claude Triage" --model fable --effort high --permission-mode auto "$(cat /Users/yuji/.claude/scheduled-tasks/claude-pr-triage/triage.md)"
```