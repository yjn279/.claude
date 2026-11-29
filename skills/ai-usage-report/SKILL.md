---
name: ai-usage-report
description: Claude・Codex・Grok の実行日の前日までの 7 暦日の利用ログと利用枠を集計し、1 枚の HTML レポート（ゲージ、日別トークン、モデル別、前週比、トークンの中身）を ~/.claude/usage-data/ai-usage/ に書く。定期実行でも手動でも使う。AI ツールの使用量、利用枠の残り、トークン消費を確認したいときに使う。
---

# AI Usage Report

Claude・Codex・Grok の使用量を、実行日の前日までの 7 暦日（日付の区切りは Asia/Tokyo）で集計し、HTML と JSON を書く。スクリプトは `~/.claude/skills/ai-usage-report/` にあり、標準ライブラリだけで動く。

出力（`<今日>` は `TZ=Asia/Tokyo date +%F` で求める `YYYY-MM-DD`）：

- `~/.claude/usage-data/ai-usage/<今日>.html`（レポート）
- `~/.claude/usage-data/ai-usage/<今日>.json`（集計値）

## Procedure

定期実行（人がいない）では、途中で質問せず最後まで進める。手動実行も同じ手順で、①だけは `get_usage` が呼べる場合に行う。

1. **Claude の利用枠を保存する。** `mcp__ccd_session_mgmt__get_usage` を呼び、戻りの `plan`（`context` などほかのキーは使わない）を次のとおり `~/.claude/usage-data/ai-usage/claude-usage-<今日>.json` に書く。フォルダが無ければ作る。
   - `plan.status` が `ok` のとき、`plan.windows[]` の各要素の `label`・`percentUsed`・`resetsAt` を、それぞれ `label`・`percent`・`resetsAt` として写す。値は変えない。
     ```json
     {"windows": [{"label": "5-hour limit", "percent": 99, "resetsAt": "2026-11-29T12:40:00.248Z"}]}
     ```
   - `plan.status` が `ok` 以外（`not_applicable`・`unavailable`）のとき、`status` と `note` を 1 つの文字列にして書く。
     ```json
     {"unavailable": "not_applicable: <note>"}
     ```
   - ツールが使えない、またはエラーになったときも、その理由を `{"unavailable": "<理由>"}` に書く。
   - `get_usage` を呼べない手動実行では、この手順を飛ばしてよい。②で `--claude-usage` を付けず、レポートには Claude の利用枠が「取得できず」と出る。
2. **集計する。**
   ```
   python3 ~/.claude/skills/ai-usage-report/collect.py --claude-usage ~/.claude/usage-data/ai-usage/claude-usage-<今日>.json
   ```
   ①を飛ばしたときは `--claude-usage` を付けない。標準出力に JSON のパスが出る。
3. **HTML を書く。** ②が出力した JSON のパスを渡す。
   ```
   python3 ~/.claude/skills/ai-usage-report/render.py ~/.claude/usage-data/ai-usage/<今日>.json
   ```
   標準出力に HTML のパスが出る。
4. **HTML ができたことを確かめる。** `~/.claude/usage-data/ai-usage/<今日>.html` が存在することを確認する。
5. **報告する。** 次の 3 つだけを書く。前置きや図の解説は書かない。
   - HTML のパス
   - 取得できなかった利用枠と、その理由（Grok は取得できない。理由は JSON の `grok.limits` にある）
   - 集計の注意（Claude の重複記録を排除して数えたことなど、あれば 1 行。無ければ書かない）

## Rules

- どのコマンドもエラー終了したら、エラー全文をそのまま報告して止める。値を補ったり、やり直しで取り繕ったりしない。
- Grok のバックグラウンドサービスを起動しない。`~/.grok`・`~/.codex` のファイルを書き換えない。
- 検証や試験で書き出し先を変えるときは、`collect.py` の `--out-dir` を使う。入力の読み取り先は `--claude-dir`・`--codex-dir`・`--grok-dir`、集計日は `--date` で変えられる。
