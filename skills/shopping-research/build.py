"""商品データ（JSON）と画像を検証し、画像を埋め込んだ1枚の HTML を書き出す。

使い方: python3 build.py DATA_JSON OUT_HTML
画像のパスは DATA_JSON のあるフォルダからの相対パスで解く。問題があれば OUT_HTML を作らずに止まる。
"""
import base64
import datetime
import html
import json
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / 'template.html'
MAX_BYTES = 16_000_000
MIME = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}
ID_RE = re.compile(r'[A-Za-z0-9_-]+')
DATE_RE = re.compile(r'\d{4}-\d{2}-\d{2}')
URL_RE = re.compile(r'https?://')

PAGE_KEYS = {'title': True, 'conditions': True, 'checked': True, 'notes': False, 'picks': True, 'groups': True}
GROUP_KEYS = {'name': True, 'items': True}
ITEM_KEYS = {'id': True, 'name': True, 'shop': True, 'price': True, 'shipping': True, 'specs': False,
             'tags': False, 'variants': False, 'links': False, 'images': True}


def check_keys(obj, spec, where, errs):
    """obj が辞書で、spec にないキーも必須の欠落もないことを確かめる。"""
    if not isinstance(obj, dict):
        errs.append(f'{where}: オブジェクトでなければならない')
        return False
    for key in obj:
        if key not in spec:
            errs.append(f'{where}: 表にないキー {key}')
    for key, required in spec.items():
        if required and key not in obj:
            errs.append(f'{where}: 必須のキー {key} がない')
    return True


def text(value, where, errs):
    if not isinstance(value, str) or not value.strip():
        errs.append(f'{where}: 空でない文字列でなければならない')


def text_list(value, where, errs, required):
    if not isinstance(value, list) or (required and not value):
        errs.append(f'{where}: {"1つ以上の" if required else ""}文字列の配列でなければならない')
        return
    for i, v in enumerate(value):
        text(v, f'{where}[{i}]', errs)


def url(value, where, errs):
    if not isinstance(value, str) or not URL_RE.match(value):
        errs.append(f'{where}: https:// か http:// で始まる URL でなければならない')


def link(value, where, errs):
    if check_keys(value, {'label': True, 'url': True}, where, errs):
        if 'label' in value:
            text(value['label'], f'{where}.label', errs)
        if 'url' in value:
            url(value['url'], f'{where}.url', errs)


def check_item(item, where, base, errs):
    if isinstance(item, dict) and isinstance(item.get('id'), str):
        where += f'（{item["id"]}）'
    if not check_keys(item, ITEM_KEYS, where, errs):
        return
    for key in ('id', 'name', 'shop', 'price', 'shipping'):
        if key in item:
            text(item[key], f'{where}.{key}', errs)
    if isinstance(item.get('id'), str) and not ID_RE.fullmatch(item['id']):
        errs.append(f'{where}.id: 英数字・-・_ だけでなければならない（{item["id"]!r}）')
    link_count = 0
    if 'specs' in item:
        specs = item['specs']
        if not isinstance(specs, list):
            errs.append(f'{where}.specs: [項目名, 値] の配列でなければならない')
        else:
            for i, s in enumerate(specs):
                if not (isinstance(s, list) and len(s) == 2 and all(isinstance(x, str) and x.strip() for x in s)):
                    errs.append(f'{where}.specs[{i}]: 空でない文字列2つの組でなければならない')
    if 'tags' in item:
        if not isinstance(item['tags'], list):
            errs.append(f'{where}.tags: 配列でなければならない')
        else:
            for i, t in enumerate(item['tags']):
                w = f'{where}.tags[{i}]'
                if check_keys(t, {'text': True, 'kind': True}, w, errs):
                    if 'text' in t:
                        text(t['text'], f'{w}.text', errs)
                    if t.get('kind') not in ('good', 'warn'):
                        errs.append(f'{w}.kind: good か warn でなければならない')
    if 'links' in item:
        if not isinstance(item['links'], list):
            errs.append(f'{where}.links: 配列でなければならない')
        else:
            link_count += len(item['links'])
            for i, l in enumerate(item['links']):
                link(l, f'{where}.links[{i}]', errs)
    if 'variants' in item:
        v, w = item['variants'], f'{where}.variants'
        if check_keys(v, {'columns': True, 'rows': True}, w, errs):
            cols, rows = v.get('columns'), v.get('rows')
            if 'columns' in v:
                text_list(cols, f'{w}.columns', errs, True)
            if 'rows' in v and (not isinstance(rows, list) or not rows):
                errs.append(f'{w}.rows: 1つ以上の行の配列でなければならない')
            elif isinstance(rows, list):
                for r, row in enumerate(rows):
                    if not isinstance(row, list):
                        errs.append(f'{w}.rows[{r}]: セルの配列でなければならない')
                        continue
                    if isinstance(cols, list) and len(row) != len(cols):
                        errs.append(f'{w}.rows[{r}]: セル数 {len(row)} が列数 {len(cols)} と違う')
                    for c, cell in enumerate(row):
                        if isinstance(cell, str):
                            continue
                        link(cell, f'{w}.rows[{r}][{c}]', errs)
                        link_count += 1
    if link_count == 0 and isinstance(item.get('links', []), list):
        errs.append(f'{where}: links か variants のリンクのセルが1つ以上ない')
    images = item.get('images')
    if 'images' in item:
        if not isinstance(images, list) or not images:
            errs.append(f'{where}.images: 1つ以上のパスの配列でなければならない')
            return
        for i, p in enumerate(images):
            w = f'{where}.images[{i}]'
            if not isinstance(p, str) or not p.strip():
                errs.append(f'{w}: 空でない文字列でなければならない')
            elif Path(p).suffix.lower() not in MIME:
                errs.append(f'{w}: 拡張子は {" ".join(MIME)} だけ（{p}）')
            elif not (base / p).is_file():
                errs.append(f'{w}: 画像ファイルがない（{base / p}）')


def validate(data, base):
    errs = []
    if not check_keys(data, PAGE_KEYS, 'データ全体', errs):
        return errs
    if 'title' in data:
        text(data['title'], 'title', errs)
    if 'conditions' in data:
        text_list(data['conditions'], 'conditions', errs, True)
    if 'notes' in data:
        text_list(data['notes'], 'notes', errs, False)
    if 'checked' in data:
        c = data['checked']
        try:
            if not (isinstance(c, str) and DATE_RE.fullmatch(c)):
                raise ValueError
            datetime.date.fromisoformat(c)
        except ValueError:
            errs.append(f'checked: 実在する YYYY-MM-DD の日付でなければならない（{c!r}）')
    ids = []
    groups = data.get('groups')
    if 'groups' in data:
        if not isinstance(groups, list) or not groups:
            errs.append('groups: 1つ以上の配列でなければならない')
        else:
            for g, group in enumerate(groups):
                w = f'groups[{g}]'
                if not check_keys(group, GROUP_KEYS, w, errs):
                    continue
                if 'name' in group:
                    text(group['name'], f'{w}.name', errs)
                items = group.get('items')
                if 'items' in group and (not isinstance(items, list) or not items):
                    errs.append(f'{w}.items: 1つ以上の配列でなければならない')
                    continue
                for i, item in enumerate(items or []):
                    check_item(item, f'{w}.items[{i}]', base, errs)
                    if isinstance(item, dict) and isinstance(item.get('id'), str):
                        if item['id'] in ids:
                            errs.append(f'{w}.items[{i}].id: 番号 {item["id"]} が重複している')
                        ids.append(item['id'])
    if 'picks' in data:
        picks = data['picks']
        if not isinstance(picks, list) or not 2 <= len(picks) <= 3:
            errs.append('picks: 2〜3件の配列でなければならない')
        else:
            for i, p in enumerate(picks):
                w = f'picks[{i}]'
                if check_keys(p, {'id': True, 'reason': True}, w, errs):
                    if 'reason' in p:
                        text(p['reason'], f'{w}.reason', errs)
                    if 'id' in p and p['id'] not in ids:
                        errs.append(f'{w}.id: 商品の番号 {p["id"]!r} が存在しない')
    return errs


def e(value):
    return html.escape(value, quote=True)


def anchor(l):
    return f'<a href="{e(l["url"])}" target="_blank" rel="noopener">{e(l["label"])}</a>'


def render_card(item, base, picked):
    n = len(item['images'])
    imgs = ''
    for i, p in enumerate(item['images'], 1):
        path = base / p
        data = base64.b64encode(path.read_bytes()).decode('ascii')
        imgs += f'<img src="data:{MIME[path.suffix.lower()]};base64,{data}" alt="{e(item["name"])}（{i}/{n}）">'
    controls = ''
    if n >= 2:
        controls = ('<button type="button" class="nav prev" aria-label="前の画像">‹</button>'
                    '<button type="button" class="nav next" aria-label="次の画像">›</button>'
                    f'<span class="count">1 / {n}</span>')
    out = [f'<article class="card" id="item-{e(item["id"])}">',
           f'<div class="media"><div class="gallery">{imgs}</div>{controls}</div>', '<div class="card-body">',
           f'<p class="item-id">{e(item["id"])}' + ('<span class="pick-mark">おすすめ</span>' if picked else '') + '</p>',
           f'<h3>{e(item["name"])}</h3>', f'<p class="shop">{e(item["shop"])}</p>',
           f'<p class="price">{e(item["price"])}</p>', f'<p class="shipping">{e(item["shipping"])}</p>']
    if item.get('specs'):
        out.append('<dl class="specs">' + ''.join(f'<dt>{e(k)}</dt><dd>{e(v)}</dd>' for k, v in item['specs']) + '</dl>')
    if item.get('tags'):
        out.append('<ul class="tags">' + ''.join(f'<li class="tag tag-{t["kind"]}">{e(t["text"])}</li>' for t in item['tags']) + '</ul>')
    if 'variants' in item:
        v = item['variants']
        head = ''.join(f'<th>{e(c)}</th>' for c in v['columns'])
        body = ''.join('<tr>' + ''.join(f'<td>{e(c) if isinstance(c, str) else anchor(c)}</td>' for c in row) + '</tr>'
                       for row in v['rows'])
        out.append(f'<div class="table-wrap"><table class="variants"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
    if item.get('links'):
        out.append('<ul class="links">' + ''.join(f'<li>{anchor(l)}</li>' for l in item['links']) + '</ul>')
    out.append('</div></article>')
    return ''.join(out)


def render_page(data, base):
    items = {it['id']: it for g in data['groups'] for it in g['items']}
    picked = {p['id'] for p in data['picks']}
    out = [f'<h1>{e(data["title"])}</h1>',
           '<ul class="conditions">' + ''.join(f'<li>{e(c)}</li>' for c in data['conditions']) + '</ul>',
           f'<p class="checked">確認日：{e(data["checked"])}</p>']
    if data.get('notes'):
        out.append('<ul class="notes">' + ''.join(f'<li>{e(n)}</li>' for n in data['notes']) + '</ul>')
    out.append('<section class="picks"><h2>おすすめ</h2><ul>' + ''.join(
        f'<li><span class="pick-no">{e(p["id"])}</span><a href="#item-{e(p["id"])}">{e(items[p["id"]]["name"])}</a>'
        f'<span class="reason">{e(p["reason"])}</span></li>'
        for p in data['picks']) + '</ul></section>')
    if len(data['groups']) >= 2:
        out.append('<nav class="group-nav">' + ''.join(
            f'<a href="#group-{g}">{e(group["name"])}</a>' for g, group in enumerate(data['groups'], 1)) + '</nav>')
    for g, group in enumerate(data['groups'], 1):
        out.append(f'<div class="group"><h2 id="group-{g}">{e(group["name"])}</h2><div class="cards">'
                   + ''.join(render_card(it, base, it['id'] in picked) for it in group['items']) + '</div></div>')
    return ''.join(out)


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(src.read_text(encoding='utf-8'))
    errs = validate(data, src.resolve().parent)
    if errs:
        raise SystemExit('データが不正なので書き出さない:\n' + '\n'.join(f'error: {m}' for m in errs))

    values = {'__TITLE__': e(data['title']), '__PAGE__': render_page(data, src.resolve().parent)}
    template = TEMPLATE.read_text(encoding='utf-8')
    for mark in values:
        if template.count(mark) != 1:
            raise SystemExit(f'雛形の差し込み口 {mark} は1つでなければならない（{template.count(mark)} 個ある）')
    page = re.sub('__TITLE__|__PAGE__', lambda m: values[m.group()], template)

    size = len(page.encode('utf-8'))
    if size > MAX_BYTES:
        raise SystemExit(f'error: 書き出す HTML が {size:,} バイトで、上限 {MAX_BYTES:,} バイトを超える。画像を減らすか小さくする')
    out.write_text(page, encoding='utf-8')
    print(f'{out} を書き出した（{size:,} バイト）')


if __name__ == '__main__':
    main()
