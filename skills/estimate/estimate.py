#!/usr/bin/env python3
"""作業の見積もり（ポイント）と実時間を記録し、1 ポイントあたりの分数から予想の時間を出す。

記録先は 1 行 1 件の JSONL で、追記だけを行う。行の形は次の 3 種類。
  {"event": "start", "id", "task", "project", "points", "actor", "at"}
  {"event": "finish", "id", "at"}
  {"event": "cancel", "id", "at"}
at は ISO 8601（タイムゾーンのオフセットつき）。
"""

import argparse
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tokyo")
DEFAULT_FILE = Path.home() / ".claude/estimates.jsonl"
POINTS = (1, 2, 3, 5, 8, 13)
ACTORS = ("self", "subagent", "human")
EVENTS = ("start", "finish", "cancel")


class EstimateError(Exception):
    pass


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def load(path):
    """記録を読み、ID ごとの状態 {id: {"start": 行, "end": 行 or None}} を返す。ファイルがなければ空。"""
    tasks = {}
    if not path.exists():
        return tasks
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                event, task_id = row["event"], row["id"]
                if event not in EVENTS:
                    raise ValueError(f"未知の event: {event}")
                if event == "start":
                    tasks[task_id] = {"start": row, "end": None}
                else:
                    tasks[task_id]["end"] = row
            except (ValueError, KeyError, TypeError) as e:
                raise EstimateError(f"{path}:{number}: 記録として読めない: {e!r}") from e
    return tasks


def append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def minutes(start, end):
    delta = datetime.fromisoformat(end["at"]) - datetime.fromisoformat(start["at"])
    return delta.total_seconds() / 60


def open_task(tasks, task_id):
    """完了も取り消しもしていないタスクの着手行を返す。なければエラー。"""
    if task_id not in tasks:
        raise EstimateError(f"ID {task_id} の着手記録がない")
    if tasks[task_id]["end"]:
        raise EstimateError(f"ID {task_id} はすでに{'完了' if tasks[task_id]['end']['event'] == 'finish' else '取り消し'}済み")
    return tasks[task_id]["start"]


def cmd_start(args):
    if args.points not in POINTS:
        raise EstimateError(f"ポイントは {', '.join(map(str, POINTS))} のいずれか: {args.points}")
    if args.actor not in ACTORS:
        raise EstimateError(f"実行者は {', '.join(ACTORS)} のいずれか: {args.actor}")
    tasks = load(args.file)
    task_id = secrets.token_hex(3)
    while task_id in tasks:
        task_id = secrets.token_hex(3)
    append(args.file, {
        "event": "start", "id": task_id, "task": args.task, "project": args.project,
        "points": args.points, "actor": args.actor, "at": now(),
    })
    print(task_id)


def cmd_finish(args):
    start = open_task(load(args.file), args.id)
    row = {"event": "finish", "id": args.id, "at": now()}
    append(args.file, row)
    print(f"{minutes(start, row):.1f}")


def cmd_cancel(args):
    open_task(load(args.file), args.id)
    append(args.file, {"event": "cancel", "id": args.id, "at": now()})


def cmd_open(args):
    for task_id, t in load(args.file).items():
        if not t["end"]:
            s = t["start"]
            print("\t".join([task_id, s["task"], s["project"], str(s["points"]), s["actor"], s["at"]]))


def percentile(sorted_values, p):
    """両端を含めた線形補間（statistics.quantiles の method="inclusive" と同じ）。"""
    pos = (len(sorted_values) - 1) * p
    low = int(pos)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (pos - low)


def cmd_forecast(args):
    if args.points not in POINTS:
        raise EstimateError(f"ポイントは {', '.join(map(str, POINTS))} のいずれか: {args.points}")
    if not args.file.exists():
        raise EstimateError(f"実績がない（記録ファイルがない）: {args.file}")
    rates = sorted(
        minutes(t["start"], t["end"]) / t["start"]["points"]
        for t in load(args.file).values()
        if t["end"] and t["end"]["event"] == "finish"
    )
    if not rates:
        raise EstimateError(f"実績がない（完了記録が 0 件）: {args.file}")
    median, p85 = percentile(rates, 0.5), percentile(rates, 0.85)
    print(f"{args.points} ポイントの予想: 中央値 {median * args.points:.0f} 分、85 パーセンタイル {p85 * args.points:.0f} 分")
    print(f"1 ポイントあたり: 中央値 {median:.1f} 分、85 パーセンタイル {p85:.1f} 分（完了記録 {len(rates)} 件）")


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", type=Path, default=DEFAULT_FILE, help="記録先（既定は ~/.claude/estimates.jsonl）")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("start", help="着手を記録し、ID を出す")
    s.add_argument("--task", required=True, help="タスク名")
    s.add_argument("--project", required=True, help="プロジェクト名")
    s.add_argument("--points", required=True, type=int, help="ポイント（1・2・3・5・8・13）")
    s.add_argument("--actor", required=True, help="実行者（self・subagent・human）")
    s.set_defaults(run=cmd_start)

    for name, run, text in (("finish", cmd_finish, "完了を記録し、実時間（分）を出す"),
                            ("cancel", cmd_cancel, "取り消しを記録する")):
        s = sub.add_parser(name, help=text)
        s.add_argument("id")
        s.set_defaults(run=run)

    s = sub.add_parser("open", help="完了も取り消しもしていないタスクを一覧する")
    s.set_defaults(run=cmd_open)

    s = sub.add_parser("forecast", help="ポイントを実時間の予想へ換算する")
    s.add_argument("points", type=int)
    s.set_defaults(run=cmd_forecast)
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    try:
        main()
    except EstimateError as e:
        sys.exit(f"error: {e}")
