---
name: shopping-research
description: Researches products to buy, builds one page of product cards with the top picks and reasons, and publishes it as an artifact. Use when the user wants to find, compare, or choose something to buy, see candidates side by side, or asks what to get, even if the user never says HTML or artifact.
---

# Shopping Research

買いたいものを調べ、商品ごとのカードを並べた1枚の HTML にまとめて Artifact として公開する。利用者は、毎回同じデザインと同じ情報の並びで候補を見比べ、買うものを決められる。見た目は固定の雛形が決めるので、毎回用意するのは商品データ（JSON 1つ）と画像だけである。

以下のコマンドは、この `SKILL.md` のあるフォルダで実行する。

| ファイル | 役割 |
| :-- | :-- |
| `template.html` | 固定の雛形。色・余白・書体・画像の前後送りをすべてここで決める |
| `build.py` | 商品データを検証し、画像を埋め込んだ1枚の HTML を書き出す。Python 標準ライブラリだけで動く |
| `sample/` | 架空の3商品のデータ `products.json` と画像。データの書き方の手本 |

## Workflow

次の手順を順に行う。

### 条件の確認

依頼から、何を、どんな条件（予算・寸法・色・用途・買う店など）で探すかを読み取る。読み取れない条件のうち、候補の選び方を大きく左右するものだけを利用者に確かめる。些細な条件は確かめずに進める。

### 調査

WebSearch で候補を探す。店の商品ページは、`ego-browser` スキルに従ってブラウザで開いて確かめる。

- 価格・寸法・在庫・送料は、ページで確かめた値だけを書く。推測で埋めない。確かめられなかった項目は「ページで確認」のように、確かめていないことが分かる言葉で書く。
- 価格は税込かどうかを添える。
- 確かめた日付を、データの `checked` に残す。

### 画像の取得

各商品の画像を、できれば複数枚、手元にダウンロードする。店の画像 URL をそのままページから参照しない。ダウンロードした画像は、長辺 800 画素以下に縮小して軽くする。

```shell
curl -L -o IMAGE_DIR/n01-1.jpg IMAGE_URL
sips -Z 800 --setProperty formatOptions 70 IMAGE_DIR/n01-1.jpg
```

`sips` は macOS の標準コマンドで、`-Z 800` は長辺を 800 画素に収め、`formatOptions 70` は JPEG の画質を 70 にする。画像の形式は `.jpg`・`.jpeg`・`.png`・`.webp` のいずれかにする。

### データ作成

商品データを JSON 1つにまとめる。形は `sample/products.json` に従う。キーは次の表のものだけで、表にないキーはエラーになる。「必須」のキーが無い・空文字・空配列・型違いのときもエラーになる。

ページ全体のキー。

| キー | 必須 | 内容 |
| :-- | :-- | :-- |
| `title` | 必須 | ページ名。短い名詞句の文字列 |
| `conditions` | 必須 | 探した条件。文字列の配列で、1つ以上 |
| `checked` | 必須 | 確かめた日付。実在する `YYYY-MM-DD` |
| `notes` | 任意 | 冒頭に添える補足（在庫を見た店舗など）。文字列の配列 |
| `picks` | 必須 | おすすめ。2〜3件。各要素は `{"id": 商品の番号, "reason": 理由}` で、`id` は `groups` にある商品の番号 |
| `groups` | 必須 | 商品のまとまり。1つ以上。各要素は `{"name": 見出し, "items": [商品, ...]}` で、`items` は1つ以上 |

商品（`items` の要素）のキー。

| キー | 必須 | 内容 |
| :-- | :-- | :-- |
| `id` | 必須 | 番号（例 `N01`）。ページ全体で重複せず、英数字・`-`・`_` だけを使う |
| `name` | 必須 | 商品名 |
| `shop` | 必須 | 店 |
| `price` | 必須 | 価格。税込かどうかを含める（例 `13,990円（税込）`） |
| `shipping` | 必須 | 送料の扱い（例 `送料550円`・`送料無料`・`ページで確認`） |
| `specs` | 任意 | 主な仕様。`[項目名, 値]` の組の配列。項目は商品の種類に応じて自由に決める |
| `tags` | 任意 | `{"text": 文, "kind": "good" または "warn"}` の配列。`good` は条件に合う点、`warn` は注意点 |
| `variants` | 任意 | サイズや色の違いの表。`{"columns": [列名, ...], "rows": [[セル, ...], ...]}`。`rows` は1行以上。セルは文字列か `{"label": 表示名, "url": 行き先}`。各行のセル数は列数と同じにする |
| `links` | 任意 | 商品ページへのリンク。`{"label": 表示名, "url": 行き先}` の配列。`links` と `variants` のリンクのセルを合わせて、1つ以上が要る |
| `images` | 必須 | 画像ファイルのパスの配列で、1つ以上。データの JSON ファイルのあるフォルダからの相対パス。拡張子は `.jpg`・`.jpeg`・`.png`・`.webp` だけ |

`url` はすべて `https://` か `http://` で始める。文字列は、書いたとおりの文字として表示される（HTML のタグとしては扱われない）。

### 書き出し

次のコマンドで HTML を書き出す。`DATA_JSON` は商品データ、`OUT_HTML` は書き出し先である。

```shell
python3 build.py DATA_JSON OUT_HTML
```

データの形の誤り、画像ファイルの欠落、書き出す HTML が 16MB（16,000,000 バイト）を超えるときは、`OUT_HTML` を作らずに止まり、問題の番号・キー名・パスを示す。示された箇所を直して再実行する。16MB を超えたら、画像を減らすか、さらに小さくする。

作業用のファイル（データ・画像・HTML）は、このリポジトリの外に置く。

### 公開

Artifact ツールで、書き出した HTML を公開し、URL を利用者に渡す。初回は Artifact ツールの `quickstart` を呼ぶ。`icon` には一般的な1語、`description` には1文を渡す。URL と一緒に、おすすめの理由を一言添える。

## Sample

`sample/products.json` は、架空の3商品を2つのグループに分けた例である。次のコマンドで、書き出しが通ることを確かめられる。

```shell
python3 build.py sample/products.json "${TMPDIR:-/tmp}/shopping-research-sample.html"
```
