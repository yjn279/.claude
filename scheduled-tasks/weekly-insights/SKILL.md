---
name: weekly-insights
description: Run Claude Code insights and summarize the usage report
---

Bash で `claude -p "/insights"` を実行する。

生成された `~/.claude/usage-data/report.html` を日本語に訳し、構成と見た目を保ったまま `~/.claude/usage-data/report-ja.html` として保存する。そのパスとレポートの要点を日本語で 3〜5 行にまとめて報告する。