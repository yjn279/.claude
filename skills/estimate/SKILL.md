---
name: estimate
description: Estimate work in relative points, record actual elapsed time, and convert points into real time from past records. Use before starting any request that involves work, when delegating work to a subagent or a human, when finishing a task, and when asked how long something will take.
---

# Estimate

作業を相対ポイントで見積もり、実時間を記録し、たまった実績から現実の時間へ換算する。スクリプトは `~/.claude/skills/estimate/estimate.py` にあり、標準ライブラリだけで動く。記録は `~/.claude/estimates.jsonl` に追記され、バージョン管理しない。

ポイントは `1` ・ `2` ・ `3` ・ `5` ・ `8` ・ `13` のいずれかで付ける。実時間は考えず、次の基準タスクとの相対的な大きさだけで決める。 `13` を超えると思うタスクは、分けてから見積もる。

## Baselines

基準タスクを以下に固定する。 `2` ・ `5` ・ `13` は、近い基準との間の大きさで付ける。

| ポイント | 基準タスク |
| :-- | :-- |
| `1` | 1 ファイルの文言や設定値を直す。設定ファイルの 1 項目を変える |
| `3` | 既存の仕組みに沿って数ファイルを変更し、動作を確かめる。既存の Skill に手順を 1 つ足して試す |
| `8` | スクリプト付きの新しい Skill を作り、 README まで整える |

## Procedure

`--file` はサブコマンドの前に置く引数で、省略すると `~/.claude/estimates.jsonl` を使う。

1. **着手前に見積もる。** 基準と比べてポイントを決め、着手を記録する。標準出力に ID が出るので控える。プロジェクト名はリポジトリ名とし、リポジトリの外の作業では作業ディレクトリ名とする。実行者は `self` ・ `subagent` ・ `human` のいずれかで、自分で行うなら `self` 、サブエージェントへ任せるなら `subagent` 、人へ任せるなら `human` とする。
   ```
   python3 ~/.claude/skills/estimate/estimate.py start --task "<タスク名>" --project "<プロジェクト名>" --points <ポイント> --actor self
   ```
2. **予想の時間を示す。** ポイントを実績から分へ換算し、ユーザーへ予想として伝える。中央値と 85 パーセンタイルが出る。実績がなくエラー終了したときは、そのエラーをそのまま伝え、作業は続ける。
   ```
   python3 ~/.claude/skills/estimate/estimate.py forecast <ポイント>
   ```
3. **完了を記録する。** 待ち時間も含めた実時間（分）が出る。
   ```
   python3 ~/.claude/skills/estimate/estimate.py finish <ID>
   ```
4. **セッションをまたいだタスクは、一覧から ID を探す。** 完了も取り消しもしていないタスクが、 ID ・タスク名・プロジェクト名・ポイント・実行者・着手時刻の順にタブ区切りで出る。該当がなければ何も出ない。見つけた ID で手順 3 の `finish` を行う。
   ```
   python3 ~/.claude/skills/estimate/estimate.py open
   ```
5. **やめたタスクは取り消す。** 取り消したタスクは換算に使われない。
   ```
   python3 ~/.claude/skills/estimate/estimate.py cancel <ID>
   ```

## Record

記録は 1 行 1 件の JSONL で、追記だけを行い、既存の行は書き換えない。 `at` はタイムゾーンのオフセットつきの ISO 8601 で、 `id` は 6 桁の 16 進数である。検証用の記録を手で書くときは、この形にそろえる。

```
{"event": "start", "id": "a1b2c3", "task": "<タスク名>", "project": "<プロジェクト名>", "points": 3, "actor": "self", "at": "2026-01-01T10:00:00+09:00"}
{"event": "finish", "id": "a1b2c3", "at": "2026-01-01T10:30:00+09:00"}
{"event": "cancel", "id": "d4e5f6", "at": "2026-01-01T11:00:00+09:00"}
```

## Rules

- 見積もりは着手前に確定し、後から付け直さない。
- 1 つの依頼につき記録は 1 件とし、依頼を受けたエージェントが付ける。サブエージェントへ任せた作業は、任せた側が `subagent` として記録し、任された側は重ねて記録しない。
- どのコマンドもエラー終了したら、 `error:` の内容をそのまま伝える。値を補ってやり直さない。 `forecast` が実績なしで失敗しても、作業は続ける。
- 検証や試験では `--file` に一時ファイルを指定し、 `~/.claude/estimates.jsonl` を作ったり変えたりしない。
