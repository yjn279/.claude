#!/usr/bin/env python3
"""collect.py が書いた集計値の JSON から、自己完結の HTML を 1 枚書く。

外部ファイル・CDN・JavaScript は使わない。入力の JSON が唯一の情報源で、
欠けているキーや想定外の値は例外のまま表に出す（代替値で埋めない）。
"""

import argparse
import html
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

TOOLS = [("claude", "Claude"), ("codex", "Codex"), ("grok", "Grok")]
WEEKDAYS = "月火水木金土日"
HIT_NAMES = {"five_hour": "5 時間枠", "seven_day": "週間枠", "seven_day_opus": "週間枠（Opus）", "seven_day_sonnet": "週間枠（Sonnet）"}
WARN_PERCENT = 80

CSS = """
:root {
  color-scheme: light dark;
  --bg: #f7f6f2; --card: #ffffff; --text: #1d1d22; --muted: #62626c;
  --line: #d9d8d0; --track: #e9e8e2; --warn: #c8281c;
  --claude: #d4622a; --codex: #2563eb; --grok: #c026a3;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #131318; --card: #1d1d25; --text: #f1f0ec; --muted: #a6a6b2;
    --line: #3a3a46; --track: #2d2d38; --warn: #ff7468;
    --claude: #ff9a62; --codex: #6ea2ff; --grok: #f07ad8;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Noto Sans JP", sans-serif;
}
main { max-width: 760px; margin: 0 auto; padding: 24px 16px 48px; }
h1 { margin: 0 0 4px; font-size: 26px; letter-spacing: -0.01em; }
.range { margin: 0 0 24px; color: var(--muted); font-size: 14px; }
section { margin-bottom: 28px; }
h2 { margin: 0 0 10px; font-size: 17px; }
h2 small { margin-left: 8px; font-size: 12px; font-weight: 400; color: var(--muted); }
.cards { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
.card {
  background: var(--card); border: 1px solid var(--line); border-radius: 14px;
  padding: 14px 16px; border-top: 4px solid var(--tool);
}
.card h3 { margin: 0 0 10px; font-size: 16px; display: flex; gap: 8px; align-items: baseline; }
.card h3 small { font-size: 12px; font-weight: 400; color: var(--muted); }
.claude { --tool: var(--claude); } .codex { --tool: var(--codex); } .grok { --tool: var(--grok); }
.gauge { margin-bottom: 12px; }
.gauge:last-child { margin-bottom: 0; }
.gauge .row { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; font-size: 14px; }
.gauge .pct { font-weight: 700; font-variant-numeric: tabular-nums; }
.gauge .pct.hot { color: var(--warn); }
.gauge .sub { color: var(--muted); font-size: 12px; }
.badge { font-size: 11px; font-weight: 700; border: 1px solid var(--warn); border-radius: 6px; padding: 0 5px; margin-right: 6px; color: var(--warn); }
.none { color: var(--muted); font-size: 13px; margin: 6px 0 0; }
.hits { margin: 10px 0 0; font-size: 12px; color: var(--muted); }
svg { display: block; width: 100%; height: auto; }
.wide { display: none; }
@media (min-width: 600px) { .wide { display: block; } .narrow { display: none; } }
svg text { fill: var(--text); font-family: inherit; }
svg .muted { fill: var(--muted); }
svg .axis { stroke: var(--line); stroke-width: 1; }
svg .track { fill: var(--track); }
svg .claude-f { fill: var(--claude); } svg .codex-f { fill: var(--codex); } svg .grok-f { fill: var(--grok); }
svg .warn-f { fill: var(--warn); }
svg .bar-claude { fill: var(--claude); } svg .bar-codex { fill: var(--codex); } svg .bar-grok { fill: var(--grok); } svg .bar-other { fill: var(--muted); }
svg .dim { opacity: .45; }
svg .tick { stroke: var(--text); stroke-width: 1.5; stroke-dasharray: 2 2; }
svg .spark { fill: none; stroke: var(--codex); stroke-width: 2; stroke-linejoin: round; }
svg .dot { fill: var(--codex); }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 0 0 8px; font-size: 13px; }
.legend i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; background: var(--tool); }
.hrows { display: grid; gap: 8px; font-size: 12px; font-variant-numeric: tabular-nums; }
.hrow { display: grid; grid-template-columns: minmax(84px, 150px) 1fr 52px; gap: 8px; align-items: center; }
.hrow .name { overflow-wrap: anywhere; }
.hrow .val { text-align: right; }
.hrow svg { height: 14px; border-radius: 4px; background: var(--track); }
.hrow svg.stack { height: 18px; border-radius: 6px; }
.hrow svg.stack rect { stroke: var(--card); stroke-width: 1; vector-effect: non-scaling-stroke; }
.cmp { display: grid; grid-template-columns: 56px 1fr; gap: 6px 10px; align-items: center; padding-bottom: 10px; }
.cmp + .cmp { border-top: 1px solid var(--line); padding-top: 10px; }
.cmp .tool { font-weight: 700; font-size: 13px; color: var(--tool); }
.cmp .bars { display: grid; gap: 4px; }
.cmp .line { display: grid; grid-template-columns: 28px 1fr 52px; gap: 8px; align-items: center; font-size: 12px; font-variant-numeric: tabular-nums; }
.cmp .line .val { text-align: right; }
.cmp svg { height: 12px; border-radius: 4px; background: var(--track); }
.delta { grid-column: 2; font-size: 13px; font-weight: 700; }
.delta.none { font-weight: 400; color: var(--muted); font-size: 12px; margin: 0; }
.mix { padding-bottom: 8px; }
.mix .detail { grid-column: 1 / -1; margin: -2px 0 6px; color: var(--muted); font-size: 12px; }
.legend .sw { --tool: var(--muted); }
.legend .sw svg { display: inline-block; width: 12px; height: 12px; margin-right: 6px; vertical-align: -1px; border-radius: 3px; }
svg .s0 { fill: var(--tool); } svg .s1 { fill: var(--tool); opacity: .7; } svg .s2 { fill: var(--tool); opacity: .4; }
svg .s3 { fill: var(--text); }
.other { --tool: var(--muted); }
.panel { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px 12px 8px; }
"""


def esc(value):
    return html.escape(str(value), quote=True)


def tokens(n):
    """表示用に丸める（JSON の値は元の整数のまま）。"""
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)


def pct(p):
    return f"{p:.0f}%"


def new_tokens(row):
    """新規トークン = キャッシュ以外の入力 + キャッシュ書き込み + 出力。"""
    return row["input"] + row["cacheWrite"] + row["output"]


def week_days(data):
    start = date.fromisoformat(data["week"]["start"])
    end = date.fromisoformat(data["week"]["end"])
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    if len(days) != 7:
        raise ValueError(f"対象週が 7 日ではない: {data['week']}")
    return days


def jst_label(iso):
    t = datetime.fromisoformat(iso)
    return f"{t.month}/{t.day}（{WEEKDAYS[t.weekday()]}）{t:%H:%M}"


def legend(other=False):
    items = "".join(f'<span class="{k}"><i></i>{n}</span>' for k, n in TOOLS)
    if other:
        items += '<span class="other"><i></i>その他</span>'
    return f'<div class="legend">{items}</div>'


# ---- 図 1：利用枠のゲージ ----------------------------------------------

def gauge(label, percent, resets_at, tool, extra=""):
    hot = percent >= WARN_PERCENT
    fill = "warn-f" if hot else f"{tool}-f"
    width = max(0.0, min(percent, 100)) * 3
    badge = f'<span class="badge">{WARN_PERCENT}%+</span>' if hot else ""
    title = f"{label} {pct(percent)} 使用、リセット {jst_label(resets_at)}"
    return f"""
<div class="gauge">
  <div class="row"><span>{esc(label)}</span><span class="pct{' hot' if hot else ''}">{badge}{pct(percent)}</span></div>
  <svg viewBox="0 0 300 14" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>
    <rect class="track" width="300" height="14" rx="7"/>
    <rect class="{fill}" width="{width:.1f}" height="14" rx="7"/>
    <line class="tick" x1="{WARN_PERCENT * 3}" x2="{WARN_PERCENT * 3}" y1="0" y2="14"/>
  </svg>
  <div class="sub">リセット {esc(jst_label(resets_at))}{extra}</div>
</div>"""


def empty_gauge(text):
    return f"""
<div class="gauge">
  <svg viewBox="0 0 300 14" role="img" aria-label="{esc(text)}"><title>{esc(text)}</title>
    <rect class="track" width="300" height="14" rx="7" opacity=".45"/>
  </svg>
  <p class="none">{esc(text)}</p>
</div>"""


def unavailable(reason):
    return empty_gauge(f"取得できず：{reason}")


def sparkline(by_day, days):
    """観測のあった日だけを結ぶ。観測の無い日は点を打たず、曜日だけ並べる。"""
    xs = [16 + i * 31.33 for i in range(7)]
    seen = [(x, d, by_day[d.isoformat()]) for x, d in zip(xs, days) if d.isoformat() in by_day]
    if not seen:
        raise ValueError("Codex 週枠の日別使用率の観測が 0 日")
    ys = [16 + (100 - v) * 0.24 for _, _, v in seen]
    points = " ".join(f"{x:.1f},{y:.1f}" for (x, _, _), y in zip(seen, ys))
    dots = "".join(f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="3"/>' for (x, _, _), y in zip(seen, ys))
    labels = "".join(
        f'<text class="muted" x="{x:.1f}" y="56" font-size="11" text-anchor="middle">{WEEKDAYS[d.weekday()]}</text>'
        for x, d in zip(xs, days)
    )
    nums = "".join(
        f'<text x="{x:.1f}" y="{y - 6:.1f}" font-size="11" text-anchor="middle">{v:.0f}</text>'
        for (x, _, v), y in zip(seen, ys)
    )
    title = "Codex 週枠の日別使用率（最終観測）：" + "、".join(
        f"{d.month}/{d.day} {v:.0f}%" for _, d, v in seen
    )
    return f"""
<div class="gauge">
  <div class="row"><span class="sub">週枠の日別</span></div>
  <svg class="fixed" viewBox="0 0 220 62" style="max-width:220px" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>
    <line class="axis" x1="4" x2="216" y1="42" y2="42"/>
    <polyline class="spark" points="{points}"/>{dots}{nums}{labels}
  </svg>
</div>"""


def claude_card(data):
    limits = data["claude"]["limits"]
    if limits["status"] == "ok":
        body = "".join(gauge(w["label"], w["usedPercent"], w["resetsAt"], "claude") for w in limits["windows"])
    else:
        body = unavailable(limits["reason"])
    hits = data["claude"]["rateLimitHits"]
    if hits:
        text = "、".join(f"{esc(HIT_NAMES.get(k, k))} ×{v}" for k, v in hits.items())
        body += f'<p class="hits">上限到達（今週）：{text}</p>'
    return card("claude", "Claude", "", body)


def codex_card(data, days):
    limits = data["codex"]["limits"]
    if limits["status"] != "ok":
        return card("codex", "Codex", "", unavailable(limits["reason"]))
    body = ""
    for key, label in (("primary", "5-hour limit"), ("secondary", "Weekly")):
        w = limits[key]
        if w["resetPassed"]:
            body += empty_gauge(f"{label}：リセット済み（最終観測 {pct(w['usedPercent'])}）")
        else:
            body += gauge(label, w["usedPercent"], w["resetsAt"], "codex")
    body += sparkline(limits["weeklyUsedPercentByDay"], days)
    return card("codex", "Codex", limits["planType"], body)


def grok_card(data):
    limits = data["grok"]["limits"]
    if limits["status"] == "ok":
        body = "".join(gauge(w["label"], w["usedPercent"], w["resetsAt"], "grok") for w in limits["windows"])
    else:
        body = unavailable(limits["reason"])
    return card("grok", "Grok", "", body)


def card(tool, name, note, body):
    small = f"<small>{esc(note)}</small>" if note else ""
    return f'<div class="card {tool}"><h3>{name}{small}</h3>{body}</div>'


def fig_gauges(data, days):
    cards = claude_card(data) + codex_card(data, days) + grok_card(data)
    return f'<section><h2>利用枠<small>使用 % ・ 点線は {WARN_PERCENT}%</small></h2><div class="cards">{cards}</div></section>'


# ---- 図 2：日別トークンの積み上げ棒 -------------------------------------

def nice_step(max_value):
    for exp in range(0, 15):
        for m in (1, 2, 5):
            step = m * 10**exp
            if max_value / step <= 4:
                return step
    raise ValueError(max_value)


def fig_daily(data, days):
    totals = []
    for d in days:
        key = d.isoformat()
        parts = [(k, new_tokens(data[k]["daily"][key])) for k, _ in TOOLS]
        totals.append((d, parts, sum(v for _, v in parts)))
    top = max(t for _, _, t in totals)
    if top == 0:
        raise ValueError("対象週の新規トークンが 0 件")
    step = nice_step(top)
    ymax = step * -(-top // step)
    summary = "、".join(
        f"{d.month}/{d.day} 合計 {tokens(t)}（" + "・".join(f"{n} {tokens(v)}" for (k, n), (_, v) in zip(TOOLS, parts)) + "）"
        for d, parts, t in totals
    )
    title = "日別の新規トークン（ツール別の積み上げ）：" + summary
    # 画面幅に合わせて文字の縮尺が変わらないよう、狭い画面用と広い画面用の 2 枚を出し、CSS で切り替える
    svgs = daily_svg(totals, ymax, step, title, 356, "narrow") + daily_svg(totals, ymax, step, title, 716, "wide")
    return f'<section><h2>日別トークン<small>新規 = 入力 + キャッシュ書込 + 出力</small></h2>{legend()}<div class="panel">{svgs}</div></section>'


def daily_svg(totals, ymax, step, title, right, cls):
    left, y0, y1 = 44, 232, 20
    scale = (y0 - y1) / ymax
    slot = (right - left) / 7
    bar_w = slot * 0.62

    grid = ""
    for i in range(0, int(ymax // step) + 1):
        v = i * step
        y = y0 - v * scale
        grid += f'<line class="axis" x1="{left}" x2="{right}" y1="{y:.1f}" y2="{y:.1f}"/>'
        grid += f'<text class="muted" x="{left - 6}" y="{y + 4:.1f}" font-size="12" text-anchor="end">{tokens(v)}</text>'

    bars = ""
    for i, (d, parts, total) in enumerate(totals):
        x = left + slot * i + (slot - bar_w) / 2
        cx = x + bar_w / 2
        y = y0
        for tool, value in parts:
            h = value * scale
            if h > 0:
                y -= h
                bars += f'<rect class="{tool}-f" x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}"/>'
        bars += f'<text x="{cx:.1f}" y="{y - 5:.1f}" font-size="12" font-weight="700" text-anchor="middle">{tokens(total)}</text>'
        bars += f'<text class="muted" x="{cx:.1f}" y="{y0 + 15}" font-size="12" text-anchor="middle">{d.month}/{d.day}</text>'
        bars += f'<text class="muted" x="{cx:.1f}" y="{y0 + 28}" font-size="12" text-anchor="middle">{WEEKDAYS[d.weekday()]}</text>'

    return f"""<svg class="{cls}" viewBox="0 0 {right + 4} 266" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>
    <desc>新規トークンは、キャッシュ以外の入力、キャッシュ書き込み、出力の合計。</desc>
    {grid}{bars}
  </svg>"""


# ---- 図 3〜5 の共通部品 ---------------------------------------------------

def tool_week(data, tool, which):
    """ツールの対象週（week）または前週（prev）の 4 分類の合計。"""
    keys = ("input", "cacheWrite", "cacheRead", "output")
    return {k: sum(m[which][k] for m in data[tool]["models"].values()) for k in keys}


def share(part, whole):
    p = part / whole * 100
    return f"{p:.0f}%" if p >= 10 else f"{p:.1f}%"


def bar_svg(ratio, cls, title, extra=""):
    """横棒 1 本。文字は持たず、数値は HTML 側に置く（図ごとに文字の大きさが揃う）。"""
    return (
        f'<svg viewBox="0 0 100 10" preserveAspectRatio="none" role="img" aria-label="{esc(title)}"{extra}>'
        f'<title>{esc(title)}</title><rect class="{cls}" width="{max(0.0, min(ratio, 1)) * 100:.2f}" height="10"/></svg>'
    )


# ---- 図 3：モデル別 -------------------------------------------------------

MODEL_LIMIT = 8


def fig_models(data):
    rows = [
        (tool, name, new_tokens(m["week"]))
        for tool, _ in TOOLS
        for name, m in data[tool]["models"].items()
    ]
    rows = sorted((r for r in rows if r[2] > 0), key=lambda r: -r[2])
    shown, rest = rows[:MODEL_LIMIT], rows[MODEL_LIMIT:]
    other = sum(v for _, _, v in rest)
    if other:
        shown.append(("other", f"その他（{len(rest)} 件）", other))
    top = max(v for _, _, v in shown)
    body = ""
    for tool, name, v in shown:
        title = f"{name} 新規 {tokens(v)}"
        body += (
            f'<div class="hrow {tool}"><span class="name">{esc(name)}</span>'
            f'{bar_svg(v / top, "bar-" + tool, title)}<span class="val">{tokens(v)}</span></div>'
        )
    return (
        f'<section><h2>モデル別<small>新規トークン・上位 {MODEL_LIMIT} 件</small></h2>{legend(bool(other))}'
        f'<div class="panel"><div class="hrows">{body}</div></div></section>'
    )


# ---- 図 4：前週比 ---------------------------------------------------------

def fig_compare(data):
    totals = {
        k: (new_tokens(tool_week(data, k, "week")), new_tokens(tool_week(data, k, "prev")))
        for k, _ in TOOLS
    }
    top = max(max(pair) for pair in totals.values())
    if top == 0:
        raise ValueError("今週・前週とも新規トークンが 0 件")
    body = ""
    for k, name in TOOLS:
        now, prev = totals[k]
        if prev == 0:
            delta = '<p class="delta none">前週データなし</p>'
        else:
            rate = (now - prev) / prev * 100
            arrow = "▲" if rate > 0 else "▼" if rate < 0 else "▶"
            delta = f'<div class="delta">{arrow} {rate:+.0f}%</div>'
        lines = ""
        for label, v, cls in (("今週", now, f"bar-{k}"), ("前週", prev, f"bar-{k} dim")):
            lines += (
                f'<div class="line"><span>{label}</span>'
                f'{bar_svg(v / top, cls, f"{name} {label} 新規 {tokens(v)}")}<span class="val">{tokens(v)}</span></div>'
            )
        body += f'<div class="cmp {k}"><span class="tool">{name}</span><div class="bars">{lines}</div>{delta}</div>'
    return f'<section><h2>前週比<small>新規トークン</small></h2><div class="panel">{body}</div></section>'


# ---- 図 5：トークンの中身（4 分類） ----------------------------------------

MIX = [("input", "入力"), ("cacheWrite", "キャッシュ書込"), ("cacheRead", "キャッシュ読取"), ("output", "出力")]


def fig_mix(data):
    swatches = "".join(
        f'<span class="sw"><svg viewBox="0 0 10 10" aria-hidden="true"><rect class="s{i}" width="10" height="10"/></svg>{n}</span>'
        for i, (_, n) in enumerate(MIX)
    )
    body = ""
    for k, name in TOOLS:
        t = tool_week(data, k, "week")
        whole = sum(t.values())
        if whole == 0:
            body += f'<div class="hrow mix {k}"><span class="name">{name}</span><span class="none">0 件</span></div>'
            continue
        x, rects = 0.0, ""
        for i, (key, label) in enumerate(MIX):
            w = t[key] / whole * 100
            rects += f'<rect class="s{i}" x="{x:.2f}" width="{w:.2f}" height="10"/>'
            x += w
        title = f"{name} " + "、".join(f"{n} {share(t[key], whole)}" for key, n in MIX)
        detail = " ・ ".join(f"{n} {share(t[key], whole)}" for key, n in MIX)
        body += (
            f'<div class="hrow mix {k}"><span class="name">{name}</span>'
            f'<svg class="stack" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>{rects}</svg>'
            f'<span class="val">{tokens(whole)}</span><span class="detail">{detail}</span></div>'
        )
    return f'<section><h2>トークンの中身<small>対象週の合計に占める割合</small></h2><div class="legend">{swatches}</div><div class="panel"><div class="hrows">{body}</div></div></section>'


# ---- ページ ---------------------------------------------------------------

def render(data):
    days = week_days(data)
    figures = [fig_gauges(data, days), fig_daily(data, days), fig_models(data), fig_compare(data), fig_mix(data)]
    w, p = data["week"], data["prevWeek"]
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>AI 利用状況 {esc(w['start'])} 〜 {esc(w['end'])}</title>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>AI 利用状況</h1>
<p class="range">{esc(w['start'])} 〜 {esc(w['end'])}（前週 {esc(p['start'])} 〜 {esc(p['end'])}）</p>
{''.join(figures)}
</main>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="集計値の JSON から HTML を書く。")
    ap.add_argument("json_path", type=Path, help="collect.py が書いた JSON")
    ap.add_argument("--out", type=Path, help="HTML の出力先（既定は JSON と同名の .html）")
    args = ap.parse_args()
    data = json.loads(args.json_path.read_text(encoding="utf-8"))
    out = args.out or args.json_path.with_suffix(".html")
    out.write_text(render(data), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    sys.exit(main())
