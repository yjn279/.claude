#!/usr/bin/env python3
"""Claude・Codex・Grok の利用ログを集計し、集計値の JSON を書く。"""

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tokyo")
HOME = Path.home()
CATEGORIES = ("input", "cacheWrite", "cacheRead", "output")
SYNTHETIC = "<synthetic>"


class CollectError(Exception):
    pass


def zero():
    return dict.fromkeys(CATEGORIES, 0)


def add(total, part):
    for c in CATEGORIES:
        total[c] += part[c]


def local_date(timestamp):
    return datetime.fromisoformat(timestamp).astimezone(TZ).date()


def periods(today):
    week = [today - timedelta(days=i) for i in range(6, -1, -1)]
    prev = [today - timedelta(days=i) for i in range(13, 6, -1)]
    return prev, week


def iter_files(root, pattern, since):
    """更新時刻が since（Asia/Tokyo の 0:00）より前のファイルを除いて返す。"""
    cutoff = datetime.combine(since, datetime.min.time(), TZ).timestamp()
    for path in sorted(root.glob(pattern)):
        if path.is_file() and path.stat().st_mtime >= cutoff:
            yield path


def iter_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                raise CollectError(f"{path}:{number}: JSON として読めない: {e}") from e


def find_keys(obj, key, path=""):
    """obj の中の key を持つ値を (経路, 値) で返す。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                yield f"{path}/{k}", v
            else:
                yield from find_keys(v, key, f"{path}/{k}")
    elif isinstance(obj, list):
        for v in obj:
            yield from find_keys(v, key, f"{path}[]")


def claude_tokens(usage, where):
    try:
        return {
            "input": usage["input_tokens"],
            "cacheWrite": usage["cache_creation_input_tokens"],
            "cacheRead": usage["cache_read_input_tokens"],
            "output": usage["output_tokens"],
        }
    except KeyError as e:
        raise CollectError(f"{where}: usage に {e} が無い") from e


def collect_claude(root, prev_days, week_days):
    first = prev_days[0]
    last = week_days[-1]
    days = {d.isoformat(): zero() for d in prev_days + week_days}
    models = {}
    messages = {}
    limit_uuids = set()
    limit_hits = {}
    week_set = set(week_days)
    lines = 0

    for path in iter_files(root, "**/*.jsonl", first):
        for row in iter_jsonl(path):
            where = f"{path}"
            for p, info in find_keys(row, "rate_limit_info"):
                if (
                    row.get("type") != "assistant"
                    or p != "/apiErrorParams/rate_limit_info"
                    or "rateLimitType" not in info
                ):
                    raise CollectError(f"{where}: 想定外の rate_limit_info の形: {p}")
                if row["uuid"] in limit_uuids:
                    continue
                limit_uuids.add(row["uuid"])
                if local_date(row["timestamp"]) in week_set:
                    kind = info["rateLimitType"]
                    limit_hits[kind] = limit_hits.get(kind, 0) + 1

            if row.get("type") != "assistant":
                continue
            message = row.get("message")
            if not isinstance(message, dict) or "usage" not in message:
                raise CollectError(f"{where}: assistant 行に message.usage が無い (uuid={row.get('uuid')})")
            model = message.get("model")
            if model == SYNTHETIC:
                continue
            message_id = message.get("id")
            request_id = row.get("requestId")
            if not model or not message_id or not request_id:
                raise CollectError(
                    f"{where}: model・message.id・requestId のいずれかが無い (uuid={row.get('uuid')})"
                )
            lines += 1
            tokens = claude_tokens(message["usage"], f"{where} (uuid={row.get('uuid')})")
            timestamp = datetime.fromisoformat(row["timestamp"])
            key = (message_id, request_id)
            seen = messages.get(key)
            if seen is None:
                messages[key] = {"model": model, "timestamp": timestamp, "tokens": tokens}
                continue
            if seen["model"] != model:
                raise CollectError(f"{where}: 同じ {key} で model が食い違う")
            seen["timestamp"] = min(seen["timestamp"], timestamp)
            for c in CATEGORIES:
                seen["tokens"][c] = max(seen["tokens"][c], tokens[c])

    in_range = 0
    for item in messages.values():
        day = item["timestamp"].astimezone(TZ).date()
        if not first <= day <= last:
            continue
        in_range += 1
        add(days[day.isoformat()], item["tokens"])
        period = "week" if day in week_set else "prev"
        entry = models.setdefault(item["model"], {"week": zero(), "prev": zero()})
        add(entry[period], item["tokens"])

    return {
        "daily": days,
        "models": models,
        "rateLimitHits": limit_hits,
        "counts": {
            "assistantLines": lines,
            "uniqueMessages": len(messages),
            "messagesInRange": in_range,
            "rateLimitEvents": len(limit_uuids),
        },
    }


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", type=date.fromisoformat, help="実行日 YYYY-MM-DD（既定は Asia/Tokyo の今日）")
    p.add_argument("--out-dir", type=Path, default=HOME / ".claude/usage-data/ai-usage")
    p.add_argument("--claude-dir", type=Path, default=HOME / ".claude/projects")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    now = datetime.now(TZ)
    today = args.date or now.date()
    prev_days, week_days = periods(today)
    result = {
        "date": today.isoformat(),
        "generatedAt": now.isoformat(timespec="seconds"),
        "week": {"start": week_days[0].isoformat(), "end": week_days[-1].isoformat()},
        "prevWeek": {"start": prev_days[0].isoformat(), "end": prev_days[-1].isoformat()},
        "claude": collect_claude(args.claude_dir, prev_days, week_days),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"{today.isoformat()}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    try:
        main()
    except CollectError as e:
        sys.exit(f"error: {e}")
