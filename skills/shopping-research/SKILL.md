---
name: shopping-research
description: Researches products to buy, lays the candidates out as cards on one page that can be filtered by condition, switched by shop, and sorted by recommendation or price, and publishes it as an artifact. Use when the user wants to find, compare, or choose something to buy, see candidates together, or asks what to get, even if the user never says HTML or artifact.
---

# Shopping Research

買いたいものを調べ、商品カードを並べた1枚の HTML にまとめて Artifact として公開する。利用者は、条件のラベルで絞り込み、店のタブで切り替え、おすすめ順と安い順で並べ替えながら候補を見比べ、買うものを決められる。毎回同じデザインになる。見た目と動きは固定の雛形が決めるので、毎回用意するのは商品データ（JSON 1つ）と画像だけである。

以下のコマンドは、この `SKILL.md` のあるフォルダで実行する。

| ファイル | 役割 |
| :-- | :-- |
| `template.html` | 固定の雛形。色・余白・書体と、絞り込み・タブ・並べ替え・画像の送りの動きをすべてここで決める |
| `build.py` | 商品データを検証し、画像を埋め込んだ1枚の HTML を書き出す。Python 標準ライブラリだけで動く |
| `sample/` | 架空の7商品のデータ `products.json` と画像。データの書き方の手本 |

## Workflow

次の手順を順に行う。

### 条件の確認

依頼から、何を、どんな条件（予算・寸法・色・用途・買う店など）で探すかを読み取る。読み取れない条件のうち、候補の選び方を大きく左右するものだけを利用者に確かめる。些細な条件は確かめずに進める。

条件は、ページのラベルになる短い言葉にまとめる（例：「白」「幅30cm以下」「1万円以下」）。

### 調査

WebSearch で候補を探す。店の商品ページは、`ego-browser` スキルに従ってブラウザで開いて確かめる。

- 価格は、ページで確かめた税込の値だけを書く。推測で埋めない。確かめられない商品は載せない。
- 各商品がどの条件のラベルを満たすかは、ページで確かめたことに基づいて決める。

### 画像の取得

各商品の画像を、できれば複数枚、手元にダウンロードする。店の画像 URL をそのままページから参照しない。ダウンロードした画像は、長辺 800 画素以下に縮小して軽くする。

```shell
curl -L -o IMAGE_DIR/item1-1.jpg IMAGE_URL
sips -Z 800 --setProperty formatOptions 70 IMAGE_DIR/item1-1.jpg
```

`sips` は macOS の標準コマンドで、`-Z 800` は長辺を 800 画素に収め、`formatOptions 70` は JPEG の画質を 70 にする。

### データ作成

商品データを JSON 1つにまとめる。形は `sample/products.json` に従う。キーは次の表のものだけで、表にないキーはエラーになる。「必須」のキーが無い・空・型違いのときもエラーになる。

ページ全体のキー。

| キー | 必須 | 内容 |
| :-- | :-- | :-- |
| `title` | 必須 | ページ名。短い名詞句の文字列 |
| `conditions` | 必須 | 条件のラベル。文字列の配列で、1つ以上。同じ文字列を重ねない |
| `items` | 必須 | 商品の配列で、1つ以上。並びがおすすめ順になる |

商品（`items` の要素）のキー。カード1枚は、ある店で売られている商品1つである。

| キー | 必須 | 内容 |
| :-- | :-- | :-- |
| `name` | 必須 | 商品名 |
| `shop` | 必須 | 買える店・サイト（例：ニトリ、Amazon、楽天市場）。2種類以上あるときだけ、ページに店のタブが出る |
| `price` | 必須 | 税込価格。1 以上の円の整数（例 `13990`）。表示は書き出し時に `13,990円` の形に整える |
| `url` | 必須 | 商品ページの URL。`https://` か `http://` で始める |
| `images` | 必須 | 画像ファイルのパスの配列で、1つ以上。データの JSON ファイルのあるフォルダからの相対パス。拡張子は `.jpg`・`.jpeg`・`.png`・`.webp` だけ |
| `labels` | 必須 | この商品が満たす条件のラベルの配列。空配列でもよい。各要素は `conditions` にあるものだけで、同じものを重ねない |
| `recommended` | 任意 | `true` のとき、カードにおすすめのバッジが出る |

商品はおすすめ順に並べ、特におすすめのものに `recommended` を付ける。文字列は、書いたとおりの文字として表示される（HTML のタグとしては扱われない）。

### 書き出し

次のコマンドで HTML を書き出す。`DATA_JSON` は商品データ、`OUT_HTML` は書き出し先である。

```shell
python3 build.py DATA_JSON OUT_HTML
```

データの形の誤り、画像ファイルの欠落、書き出す HTML が 16MB（16,000,000 バイト）を超えるときは、`OUT_HTML` を作らずに止まり、問題の場所・キー名・パスを示す。示された箇所を直して再実行する。16MB を超えたら、画像を減らすか、さらに小さくする。

作業用のファイル（データ・画像・HTML）は、このリポジトリの外に置く。

### 公開

Artifact ツールで、書き出した HTML を公開し、URL を利用者に渡す。初回は Artifact ツールの `quickstart` を呼ぶ。`icon` には一般的な1語、`description` には1文を渡す。おすすめの理由は、ページではなくチャットの返答に、URL と一緒に商品ごとに一言ずつ書く。

## Sample

`sample/products.json` は、架空の7商品の例である。次のコマンドで、書き出しが通ることを確かめられる。

```shell
python3 build.py sample/products.json "${TMPDIR:-/tmp}/shopping-research-sample.html"
```
