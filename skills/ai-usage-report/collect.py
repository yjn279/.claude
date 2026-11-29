#!/usr/bin/env python3
"""Claude・Codex・Grok の利用ログを集計し、集計値の JSON を書く。"""

import argparse
import json
import subprocess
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


def codex_tokens(usage, where):
    try:
        cached = usage["cached_input_tokens"]
        written = usage["cache_write_input_tokens"]
        fresh = usage["input_tokens"] - cached - written
        tokens = {
            "input": fresh,
            "cacheWrite": written,
            "cacheRead": cached,
            "output": usage["output_tokens"],
        }
    except KeyError as e:
        raise CollectError(f"{where}: usage に {e} が無い") from e
    if fresh < 0:
        raise CollectError(f"{where}: input_tokens がキャッシュ分より小さい")
    return tokens


def codex_window(window, minutes, where):
    if window["window_minutes"] != minutes:
        raise CollectError(f"{where}: window_minutes が {minutes} ではない: {window['window_minutes']}")
    return {
        "usedPercent": window["used_percent"],
        "resetsAt": datetime.fromtimestamp(window["resets_at"], TZ).isoformat(timespec="seconds"),
    }


def collect_codex(root, prev_days, week_days):
    first = prev_days[0]
    last = week_days[-1]
    for path in sorted((root / "archived_sessions").glob("rollout-*.jsonl.zst")):
        if first <= date.fromisoformat(path.name[len("rollout-"):][:10]) <= last:
            raise CollectError(f"{path}: zstd のアーカイブは読めない（対象期間に掛かる）")

    days = {d.isoformat(): zero() for d in prev_days + week_days}
    models = {}
    response_ids = set()
    week_set = set(week_days)
    in_range = 0
    week_responses = 0
    token_count_events = 0
    token_count_sum = zero()
    last_limit = None
    plan_type = None
    weekly_by_day = {}

    for path in iter_files(root / "sessions", "**/rollout-*.jsonl", first):
        turn_models = {}
        records = []
        file_events = 0
        last_total = None
        for row in iter_jsonl(path):
            kind = row.get("type")
            payload = row.get("payload") or {}
            if kind == "turn_context":
                turn_models[payload["turn_id"]] = payload["model"]
            elif kind == "token_usage_record":
                records.append(row)
            elif kind == "event_msg" and payload.get("type") == "token_count":
                limits = payload.get("rate_limits")
                if limits and limits.get("limit_id") == "codex":
                    if limits.get("primary") is None or limits.get("secondary") is None:
                        raise CollectError(f"{path}: codex の rate_limits に窓が無い")
                    observed = datetime.fromisoformat(row["timestamp"])
                    if limits.get("plan_type") is not None:
                        plan_type = limits["plan_type"]
                    snapshot = {
                        "observedAt": observed.astimezone(TZ).isoformat(timespec="seconds"),
                        "primary": codex_window(limits["primary"], 300, path),
                        "secondary": codex_window(limits["secondary"], 10080, path),
                    }
                    if last_limit is None or observed >= last_limit[0]:
                        last_limit = (observed, snapshot)
                    day = observed.astimezone(TZ).date()
                    if day in week_set:
                        kept = weekly_by_day.get(day)
                        if kept is None or observed >= kept[0]:
                            weekly_by_day[day] = (observed, snapshot["secondary"]["usedPercent"])
                info = payload.get("info")
                if info is not None:
                    file_events += 1
                    total = info["total_token_usage"]
                    if total != last_total:
                        last_total = total
                        if local_date(row["timestamp"]) in week_set:
                            token_count_events += 1
                            add(token_count_sum, codex_tokens(info["last_token_usage"], path))

        if file_events and not records:
            raise CollectError(f"{path}: token_count に info があるが token_usage_record が無い")

        for row in records:
            payload = row["payload"]
            response_id = payload["response_id"]
            if response_id in response_ids:
                continue
            response_ids.add(response_id)
            day = local_date(row["timestamp"])
            if not first <= day <= last:
                continue
            model = turn_models.get(payload["turn_id"])
            if model is None:
                raise CollectError(f"{path}: turn_id {payload['turn_id']} のモデルが turn_context に無い")
            tokens = codex_tokens(payload["usage"], f"{path} (response_id={response_id})")
            in_range += 1
            add(days[day.isoformat()], tokens)
            period = "week" if day in week_set else "prev"
            week_responses += period == "week"
            entry = models.setdefault(model, {"week": zero(), "prev": zero()})
            add(entry[period], tokens)

    limits = {"status": "unavailable", "reason": "対象期間に rate_limits の観測が無い"}
    if last_limit is not None:
        _, snapshot = last_limit
        now = datetime.now(TZ)
        for window in (snapshot["primary"], snapshot["secondary"]):
            window["resetPassed"] = now >= datetime.fromisoformat(window["resetsAt"])
        limits = {
            "status": "ok",
            "planType": plan_type,
            **snapshot,
            "weeklyUsedPercentByDay": {
                d.isoformat(): weekly_by_day[d][1] for d in week_days if d in weekly_by_day
            },
        }

    return {
        "daily": days,
        "models": models,
        "limits": limits,
        "counts": {
            "responseIds": len(response_ids),
            "responsesInRange": in_range,
            "responsesWeek": week_responses,
            "tokenCountEventsWeek": token_count_events,
            "tokenCountSumWeek": token_count_sum,
        },
    }


def grok_tokens(usage, where):
    try:
        cached = usage["cachedReadTokens"]
        written = usage["cacheCreationTokens"]
        fresh = usage["inputTokens"] - cached - written
        tokens = {
            "input": fresh,
            "cacheWrite": written,
            "cacheRead": cached,
            "output": usage["outputTokens"],
        }
        total = usage["totalTokens"]
    except KeyError as e:
        raise CollectError(f"{where}: usage に {e} が無い") from e
    if fresh < 0:
        raise CollectError(f"{where}: inputTokens がキャッシュ分より小さい")
    if total != usage["inputTokens"] + usage["outputTokens"]:
        raise CollectError(f"{where}: totalTokens が inputTokens + outputTokens と一致しない")
    return tokens


def grok_limits(grok_bin):
    """`grok usage --json` を実行し、結果を利用枠にする。サービスは起動しない。"""
    command = [str(grok_bin), "usage", "--json"]
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CollectError(f"{' '.join(command)} を実行できない: {e}") from e
    if run.returncode != 0:
        reason = (run.stderr.strip() or run.stdout.strip() or f"終了コード {run.returncode}").removeprefix("Error: ")
        return {"status": "unavailable", "reason": reason}
    try:
        windows = json.loads(run.stdout)["windows"]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise CollectError(f"grok usage --json の出力が想定の形ではない: {run.stdout[:300]!r}") from e
    return {"status": "ok", "windows": checked_windows(windows, "grok usage --json", "usedPercent")}


def checked_windows(windows, where, percent_key):
    """[{"label", percent_key, "resetsAt"}] の形を検証し、利用枠の窓にそろえる。"""
    if not isinstance(windows, list) or not windows:
        raise CollectError(f"{where}: windows が空、または配列ではない")
    result = []
    for window in windows:
        if (
            not isinstance(window, dict)
            or set(window) != {"label", percent_key, "resetsAt"}
            or not isinstance(window["label"], str)
            or isinstance(window[percent_key], bool)
            or not isinstance(window[percent_key], (int, float))
        ):
            raise CollectError(f"{where}: 窓の形が想定と違う: {window!r}")
        try:
            resets = datetime.fromisoformat(window["resetsAt"])
        except (TypeError, ValueError) as e:
            raise CollectError(f"{where}: resetsAt が ISO 形式ではない: {window['resetsAt']!r}") from e
        if resets.tzinfo is None:
            raise CollectError(f"{where}: resetsAt にタイムゾーンが無い: {window['resetsAt']!r}")
        result.append(
            {
                "label": window["label"],
                "usedPercent": window[percent_key],
                "resetsAt": resets.astimezone(TZ).isoformat(timespec="seconds"),
            }
        )
    return result


def collect_grok(root, grok_bin, prev_days, week_days):
    first = prev_days[0]
    last = week_days[-1]
    days = {d.isoformat(): zero() for d in prev_days + week_days}
    models = {}
    week_set = set(week_days)
    sessions = set()
    turns = in_range = week_turns = 0
    cost = {"week": 0, "prev": 0}

    for path in sorted(root.glob("*/*/usage.json")):
        if path.stat().st_mtime < datetime.combine(first, datetime.min.time(), TZ).timestamp():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        session_id = data["sessionId"]
        if session_id in sessions:
            raise CollectError(f"{path}: セッション ID {session_id} が重複している")
        sessions.add(session_id)
        sums = zero()
        sum_cost = 0
        for turn in data["turns"]:
            where = f"{path} (turn {turn['turnNumber']})"
            tokens = grok_tokens(turn, where)
            add(sums, tokens)
            sum_cost += turn["costUsdTicks"]
            turns += 1
            day = local_date(turn["endedAt"])
            if not first <= day <= last:
                continue
            model_sum = zero()
            for model, usage in turn["modelUsage"].items():
                part = grok_tokens(usage, f"{where} {model}")
                add(model_sum, part)
                period = "week" if day in week_set else "prev"
                add(models.setdefault(model, {"week": zero(), "prev": zero()})[period], part)
            if model_sum != tokens:
                raise CollectError(f"{where}: modelUsage の合計がターンの値と一致しない")
            in_range += 1
            period = "week" if day in week_set else "prev"
            week_turns += period == "week"
            cost[period] += turn["costUsdTicks"]
            add(days[day.isoformat()], tokens)
        if sums != grok_tokens(data["session"], f"{path} session") or sum_cost != data["session"]["costUsdTicks"]:
            raise CollectError(f"{path}: turns の合計が session の値と一致しない")

    for path in sorted(root.glob("*/*/")):
        if (path / "usage.json").exists():
            continue
        updates = path / "updates.jsonl"
        if updates.exists() and any(
            row.get("params", {}).get("update", {}).get("sessionUpdate") == "turn_completed"
            for row in iter_jsonl(updates)
        ):
            raise CollectError(f"{path}: turn_completed があるが usage.json が無い")

    return {
        "daily": days,
        "models": models,
        "costUsdTicks": cost,
        "limits": grok_limits(grok_bin),
        "counts": {
            "sessions": len(sessions),
            "turns": turns,
            "turnsInRange": in_range,
            "turnsWeek": week_turns,
        },
    }


def collect_claude_limits(path):
    if path is None:
        return {"status": "unavailable", "reason": "--claude-usage が指定されていない"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise CollectError(f"{path}: 読めない: {e}") from e
    if not isinstance(data, dict):
        raise CollectError(f"{path}: オブジェクトではない")
    if set(data) == {"unavailable"}:
        if not isinstance(data["unavailable"], str) or not data["unavailable"].strip():
            raise CollectError(f"{path}: unavailable は理由の文字列でなければならない")
        return {"status": "unavailable", "reason": data["unavailable"]}
    if set(data) != {"windows"}:
        raise CollectError(f"{path}: windows か unavailable のどちらか 1 つだけを持つ必要がある")
    return {"status": "ok", "windows": checked_windows(data["windows"], str(path), "percent")}


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--date", type=date.fromisoformat, help="実行日 YYYY-MM-DD（既定は Asia/Tokyo の今日）")
    p.add_argument("--out-dir", type=Path, default=HOME / ".claude/usage-data/ai-usage")
    p.add_argument("--claude-dir", type=Path, default=HOME / ".claude/projects")
    p.add_argument("--codex-dir", type=Path, default=HOME / ".codex")
    p.add_argument("--grok-dir", type=Path, default=HOME / ".grok")
    p.add_argument("--grok-bin", type=Path, default=HOME / ".grok/bin/grok")
    p.add_argument("--claude-usage", type=Path, help="Claude の利用枠を書いたファイル（SKILL.md の形）")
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
        "claude": {
            **collect_claude(args.claude_dir, prev_days, week_days),
            "limits": collect_claude_limits(args.claude_usage),
        },
        "codex": collect_codex(args.codex_dir, prev_days, week_days),
        "grok": collect_grok(args.grok_dir / "sessions", args.grok_bin, prev_days, week_days),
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
