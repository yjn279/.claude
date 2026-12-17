"""実行日の前日までの 7 暦日（ローカル時刻）に、人が打った依頼文を ~/.claude/projects/ の記録から取り出し、Markdown で標準出力へ書く。
サブエージェントの記録、ツールの結果、システムの差し込み、スキルの展開本文は含めない。
同じ書き出しの長い依頼が 5 セッション以上で繰り返されるもの（定期タスクの自動実行など）は、件数と例を 1 つにまとめる。

Usage: python3 extract.py
"""
import glob, json, os, re, sys
from collections import defaultdict
from datetime import datetime, time, timedelta

MAX_CHARS = 400      # 1 件の依頼文の上限（長い貼り付けは切る）
REPEAT_SESSIONS = 5  # 長い依頼文の書き出しがこの数のセッションで繰り返されたら、自動実行とみなす
REPEAT_MIN_CHARS = 30  # 「お願いします」のような短い返事は、繰り返されても人の発言として残す

end = datetime.combine(datetime.now().date(), time.min).astimezone()
start = end - timedelta(days=7)
root = os.path.expanduser("~/.claude/projects")
if not os.path.isdir(root): sys.exit(f"{root} がない")

def prompt_of(d):
    """人が打った依頼文（コマンドは '/名前 引数'、中断は '[中断]'）を返す。それ以外は None"""
    if d.get("type") != "user" or d.get("isSidechain") or d.get("isMeta") or "toolUseResult" in d: return None
    m = d["message"]["content"]
    text = m if isinstance(m, str) else "\n".join(b["text"] for b in m if b.get("type") == "text")
    if text.startswith("[Request interrupted"): return "[中断]"
    name = re.search(r"<command-name>(.*?)</command-name>", text, re.S)
    if name:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        return f"{name.group(1).strip()} {args.group(1).strip() if args else ''}".strip()
    if (d.get("origin") or {}).get("kind") != "human" or text.startswith("<bash-input>"): return None
    text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
    return text or None

sessions = []  # (開始時刻, プロジェクト, セッション ID, [依頼文])
for f in glob.glob(f"{root}/*/*.jsonl"):
    if os.path.getmtime(f) < start.timestamp(): continue
    prompts, first = [], None
    for line in open(f, encoding="utf-8"):
        d = json.loads(line)
        t = d.get("timestamp")
        if not t: continue
        at = datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone()
        if not start <= at < end: continue
        p = prompt_of(d)
        if p:
            first = first or at
            prompts.append(" ".join(p.split())[:MAX_CHARS])
    if prompts: sessions.append((first, os.path.basename(os.path.dirname(f)), os.path.basename(f)[:8], prompts))
if not sessions: sys.exit(f"{start:%Y-%m-%d} から {end:%Y-%m-%d} の依頼文が 0 件")
sessions.sort()

def key(p): return re.sub(r"\d+", "#", p)[:REPEAT_MIN_CHARS]
spread = defaultdict(set)
for _, _, sid, ps in sessions:
    for k in {key(p) for p in ps}: spread[k].add(sid)
auto = {k for k, s in spread.items() if len(s) >= REPEAT_SESSIONS and len(k) >= REPEAT_MIN_CHARS}

out, counts, example = [], defaultdict(int), {}
for first, proj, sid, ps in sessions:
    kept = []
    for p in ps:
        if key(p) in auto:
            counts[key(p)] += 1; example.setdefault(key(p), p)
        else: kept.append(p)
    if kept:
        out.append(f"## {first:%m-%d %H:%M} {proj} {sid}")
        out += [f"{i}. {p}" for i, p in enumerate(kept, 1)]
print(f"# 依頼文 {start:%Y-%m-%d} 〜 {(end - timedelta(days=1)):%Y-%m-%d}（セッション {len(sessions)} 件）\n")
print("## 同じ書き出しの繰り返し（件数・例）。定期タスクの自動実行を含む")
for k, n in sorted(counts.items(), key=lambda x: -x[1]): print(f"- {n} 件: {example[k]}")
print()
print("\n".join(out))
