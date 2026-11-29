"""商品データ（JSON）と画像を検証し、画像を埋め込んだ1枚の HTML を書き出す。

使い方: python3 build.py DATA_JSON OUT_HTML
画像のパスは DATA_JSON のあるフォルダからの相対パスで解く。問題があれば OUT_HTML を作らずに止まる。
"""
import base64
import html
import json
import re
import struct
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / 'template.html'
MAX_BYTES = 16_000_000
MIME = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}
URL_RE = re.compile(r'https?://\S')

PAGE_KEYS = {'title': True, 'conditions': True, 'items': True}
ITEM_KEYS = {'name': True, 'shop': True, 'price': True, 'url': True, 'images': True, 'labels': True,
             'recommended': False}


def image_size(data, kind):
    """画像のバイト列から (幅, 高さ) を読む。読めなければ ValueError。"""
    if kind == 'image/png':
        if data[:8] == b'\x89PNG\r\n\x1a\n' and data[12:16] == b'IHDR':
            return struct.unpack('>II', data[16:24])
    elif kind == 'image/jpeg':
        if data[:2] == b'\xff\xd8':
            pos = 2
            while pos + 4 <= len(data):
                if data[pos] != 0xFF:
                    break
                marker = data[pos + 1]
                if marker == 0xFF:
                    pos += 1
                    continue
                if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
                    pos += 2
                    continue
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack('>HH', data[pos + 5:pos + 9])
                    return w, h
                pos += 2 + struct.unpack('>H', data[pos + 2:pos + 4])[0]
    elif kind == 'image/webp':
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            fourcc = data[12:16]
            if fourcc == b'VP8 ' and data[23:26] == b'\x9d\x01\x2a':
                w, h = struct.unpack('<HH', data[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if fourcc == b'VP8L' and data[20:21] == b'\x2f':
                bits = struct.unpack('<I', data[21:25])[0]
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if fourcc == b'VP8X':
                return (int.from_bytes(data[24:27], 'little') + 1, int.from_bytes(data[27:30], 'little') + 1)
    raise ValueError('画像の中身から縦横の大きさを読めない')


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def check_image(path, where, base, errs):
    suffix = Path(path).suffix.lower() if isinstance(path, str) else ''
    if suffix not in MIME:
        errs.append(f'{where}: 拡張子は {" ".join(MIME)} のどれかでなければならない（{path!r}）')
    elif not (base / path).is_file():
        errs.append(f'{where}: 画像ファイルがない（{base / path}）')
    else:
        try:
            image_size((base / path).read_bytes(), MIME[suffix])
        except (ValueError, struct.error) as err:
            errs.append(f'{where}: {err}（{base / path}）')


def check_item(item, where, conditions, base, errs):
    if not isinstance(item, dict):
        errs.append(f'{where}: オブジェクトでなければならない')
        return
    for key in item:
        if key not in ITEM_KEYS:
            errs.append(f'{where}: 表にないキー {key}')
    for key, required in ITEM_KEYS.items():
        if required and key not in item:
            errs.append(f'{where}: 必須のキー {key} がない')
    for key in ('name', 'shop'):
        if key in item and not is_text(item[key]):
            errs.append(f'{where}.{key}: 空でない文字列でなければならない')
    price = item.get('price')
    if 'price' in item and (not isinstance(price, int) or isinstance(price, bool) or price < 1):
        errs.append(f'{where}.price: 1 以上の整数（円）でなければならない（{price!r}）')
    if 'url' in item and not (isinstance(item['url'], str) and URL_RE.match(item['url'])):
        errs.append(f'{where}.url: https:// か http:// で始まる URL でなければならない（{item["url"]!r}）')
    images = item.get('images')
    if 'images' in item:
        if not isinstance(images, list) or not images:
            errs.append(f'{where}.images: 1つ以上のパスの配列でなければならない')
        else:
            for i, path in enumerate(images):
                check_image(path, f'{where}.images[{i}]', base, errs)
    labels = item.get('labels')
    if 'labels' in item:
        if not isinstance(labels, list):
            errs.append(f'{where}.labels: 文字列の配列でなければならない')
        else:
            for i, label in enumerate(labels):
                if label not in conditions:
                    errs.append(f'{where}.labels[{i}]: conditions にない条件 {label!r}')
                elif labels.index(label) != i:
                    errs.append(f'{where}.labels[{i}]: 同じ条件 {label!r} が重なっている')
    if 'recommended' in item and not isinstance(item['recommended'], bool):
        errs.append(f'{where}.recommended: true か false でなければならない（{item["recommended"]!r}）')


def validate(data, base):
    """問題の一覧を返す。問題がなければ空。"""
    if not isinstance(data, dict):
        return ['データ全体: オブジェクトでなければならない']
    errs = [f'データ全体: 表にないキー {key}' for key in data if key not in PAGE_KEYS]
    errs += [f'データ全体: 必須のキー {key} がない' for key in PAGE_KEYS if key not in data]
    if 'title' in data and not is_text(data['title']):
        errs.append('title: 空でない文字列でなければならない')
    conditions = data.get('conditions')
    if 'conditions' in data:
        if not isinstance(conditions, list) or not conditions or not all(is_text(c) for c in conditions):
            errs.append('conditions: 空でない文字列の配列（1つ以上）でなければならない')
            conditions = []
        elif len(set(conditions)) != len(conditions):
            errs.append('conditions: 同じ条件が重なっている')
    items = data.get('items')
    if 'items' in data:
        if not isinstance(items, list) or not items:
            errs.append('items: 1つ以上の配列でなければならない')
        else:
            for i, item in enumerate(items):
                check_item(item, f'items[{i}]', conditions or [], base, errs)
    return errs


def e(value):
    return html.escape(value, quote=True)


def render_card(item, conditions, base):
    n = len(item['images'])
    imgs = ''
    for i, path in enumerate(item['images'], 1):
        raw = (base / path).read_bytes()
        kind = MIME[Path(path).suffix.lower()]
        w, h = image_size(raw, kind)
        imgs += (f'<img src="data:{kind};base64,{base64.b64encode(raw).decode("ascii")}" width="{w}" height="{h}"'
                 f' alt="{e(item["name"])}（{i}/{n}）">')
    dots = '<span class="dots">' + '<span class="dot"></span>' * n + '</span>' if n >= 2 else ''
    buttons = ('<button type="button" class="nav prev" aria-label="前の画像">‹</button>'
               '<button type="button" class="nav next" aria-label="次の画像">›</button>') if n >= 2 else ''
    badge = '<span class="badge">おすすめ</span>' if item.get('recommended') else ''
    labels = ''.join(f'<li>{e(c)}</li>' for c in conditions if c in item['labels'])
    return (f'<article class="card"><a href="{e(item["url"])}" target="_blank" rel="noopener">'
            f'<div class="media"><div class="gallery" tabindex="-1">{imgs}</div>{dots}{badge}</div>'
            f'<div class="body"><p class="shop">{e(item["shop"])}</p><h3 class="name">{e(item["name"])}</h3>'
            f'<p class="price">{item["price"]:,}<small>円</small></p>'
            f'<ul class="labels">{labels}</ul></div></a>{buttons}</article>')


def render_page(data, base):
    conditions, items = data['conditions'], data['items']
    shops = list(dict.fromkeys(it['shop'] for it in items))
    tabs = ''
    if len(shops) >= 2:
        tabs = '<div class="tabs">' + ''.join(
            f'<button type="button" aria-pressed="false"><span class="t">{e(s)}</span> <span class="n"></span></button>'
            for s in ['すべて'] + shops) + '</div>'
    return (f'<h1><span>{e(data["title"])}</span></h1><ul class="conditions">'
            + ''.join(f'<li><button type="button" aria-pressed="false">{e(c)}</button></li>' for c in conditions)
            + f'</ul><div class="bar">{tabs}<div class="tools"><p class="count" aria-live="polite">{len(items)}件</p><div class="sort">'
            '<button type="button" aria-pressed="true">おすすめ順</button>'
            '<button type="button" aria-pressed="false">安い順</button></div></div></div>'
            '<div class="empty" hidden><p>条件に合う商品がありません。</p><button type="button">絞り込みを解除</button></div>'
            '<div class="cards">' + ''.join(render_card(it, conditions, base) for it in items) + '</div>')


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    base = src.resolve().parent
    try:
        data = json.loads(src.read_text(encoding='utf-8'))
    except (OSError, ValueError) as err:
        raise SystemExit(f'error: データを読めない（{src}）: {err}')
    errs = validate(data, base)
    if errs:
        raise SystemExit('データが不正なので書き出さない:\n' + '\n'.join(f'error: {m}' for m in errs))

    values = {'__TITLE__': e(data['title']), '__PAGE__': render_page(data, base)}
    template = TEMPLATE.read_text(encoding='utf-8')
    for mark in values:
        if template.count(mark) != 1:
            raise SystemExit(f'雛形の差し込み口 {mark} は1つでなければならない（{template.count(mark)} 個ある）')
    page = re.sub('__TITLE__|__PAGE__', lambda m: values[m.group()], template)

    size = len(page.encode('utf-8'))
    if size > MAX_BYTES:
        raise SystemExit(f'error: 書き出す HTML が {size:,} バイトで、上限 {MAX_BYTES:,} バイトを超える。画像を減らすか小さくする')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding='utf-8')
    print(f'{out} を書き出した（{size:,} バイト）')


if __name__ == '__main__':
    main()
