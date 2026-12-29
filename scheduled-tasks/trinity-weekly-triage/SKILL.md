---
name: trinity-weekly-triage
description: Weekly triage of open yjn279/claude-plugins issues that launches Trinity only for the work units the user selects
---

Trinity Triage を起動する定期実行です。

トリアージはユーザーへの選択の質問を伴いますが、定期実行のセッションには質問のツールがありません。そこで、このセッションではトリアージを行わず、質問のできるバックグラウンドのセッションとして起動します。次のコマンドを1回だけ実行し、表示された id を報告して終えてください。コマンドが失敗したら、その出力をそのまま報告して終えます。

```bash
cd /Users/yuji/Documents/trinity && claude --bg --remote-control "Trinity Triage" -n "Trinity Triage" --model fable --effort high --permission-mode auto "$(cat /Users/yuji/.claude/scheduled-tasks/trinity-weekly-triage/triage.md)"
```