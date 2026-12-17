---
name: weekly-session-review
description: 毎週月曜に先週のセッションから、Skill・Hook・定期タスク・ルールにできる改善候補を根拠つきで洗い出す
---

先週の Claude Code のセッションの振り返りです。人はいないので、途中で質問せずに最後まで進めてください。出力は ~/.claude/usage-data/ 配下のレポートだけです。リポジトリの追跡ファイルの編集やコミット、外部サービス（Linear・Slack・GitHub など）への書き込みはしません。

## Extraction

次を実行し、標準出力を読みます。実行日の前日までの 7 暦日に利用者が打った依頼文が、セッションごとに順番つきで出ます。同じ依頼を繰り返す定期タスクの自動実行は、件数と例だけになります。

```shell
python3 ~/.claude/scheduled-tasks/weekly-session-review/extract.py
```

記録が読めない、対象が 0 件などでスクリプトが失敗したら、代替値で続けず、その出力をそのまま報告して止めます。

## Inventory

次を読み、すでにあるものを把握します。

- `~/.claude/skills/` の各 SKILL.md の name と description
- `~/.claude/settings.json` の hooks と有効なプラグイン（有効なプラグインの Skill も含む）
- `~/.claude/scheduled-tasks/` の各 SKILL.md の description
- `~/.claude/CLAUDE.md` と、各プロジェクトの CLAUDE.md・ルール

## Candidates

依頼文から、次の兆しを探します。重点は 1 と 2 です。

1. 自己改善: Claude が繰り返す失敗。利用者の訂正・やり直し・中断（「違う」「そうじゃなく」「[中断]」など）と、その直前の依頼
2. 業務プロセスの改善: 複数のセッションで繰り返す手作業や定型の流れ
3. 同じ依頼文の繰り返し、自動実行の件数が多いもの

候補は次のいずれかに分類します。作らずに済む解決（既存機能の活用・運用の変更）も候補にしてよいです。

- Skill
- Hook
- 定期タスク
- CLAUDE.md（またはルール・設定）

Inventory で見つけたものと照合します。すでにあるものは新規候補にしません。既存のものを直す価値があるときは、改善候補として出します。

## Report

日本語の Markdown を `~/.claude/usage-data/weekly-session-review-YYYY-MM-DD.md`（実行日）に保存します。冒頭に対象期間とセッション数を書き、候補を価値の高い順に並べます。各候補には次を添えます。

- 種類（Skill・Hook・定期タスク・CLAUDE.md）と、新規か既存の改善か
- 内容（何を作る・直すか）
- 根拠（どのセッションで何回起きたか。依頼文を短く引用する）
- 期待する効果

根拠のない候補は書きません。

## Summary

レポートのパスと、価値の高い候補の要点を日本語で 3〜5 行にまとめて報告します。