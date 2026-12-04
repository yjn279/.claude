---
name: slide-editing
description: Rules for editing an existing slide deck (.pptx, including .pptx files on Google Drive, or Google Slides) without touching the original. Edit a copy of the file, and when changing a slide, duplicate it right after itself, edit the duplicate and hide the original. Leave questions for people and values still to fill as yellow sticky notes on the slide (top right, or the middle for a note about the whole slide). Also holds the visual rules for edited slides: read the deck's template skill before the first edit, and follow the shared rules for shapes, alignment and text size. Use whenever editing, fixing, rewriting or updating slides in an existing deck (「スライドを修正して」「この資料を直して」「◯枚目を変えて」), alongside any other slide skill, such as the deck's template skill or a skill for .pptx files or Google Slides.
---

# Slide Editing

既存のスライド資料を編集するときは、ファイルとスライドの両方で元の姿を残し、まだ決まっていないことは資料の中に付箋で残す。利用者が変更前と変更後を見比べていつでも元に戻せ、資料を開いた人が残りの作業と確認先をその場でつかめるようにするためである。編集した見た目は、資料のテンプレート用 Skill の決まりと、どの資料にも共通する図形・配置・文字の決まりにそろえる。ほかのスライド系スキルで作業するときも、このルールを先に適用する。

## File Copy

スライドを編集する際は必ずファイルをコピーし、そのコピーを編集する。原本には、利用者の明示的な許可があるまで一切手を入れない。編集を終えたら、コピーの場所（パスまたは URL）を利用者に伝える。

コピーは、資料を最終的に格納するフォルダに、そのフォルダの命名に合わせた正式な名前で作り、 `[WIP]` などの作業中を示す付記は付けない。たとえば定例資料は、前回の資料を同じ種類の資料のフォルダへ、 `<取引先名>_定例会議資料_YYMMDD.pptx` のような命名でコピーして作る。格納先が原本と同じになる既存資料の編集版だけは、原本と取り違えないよう自分の作業フォルダに置く。

形式ごとのコピー方法を以下に示す。

| 形式 | コピーの方法 |
| :-- | :-- |
| .pptx | ファイルを複製し、複製を開いて編集する |
| Google ドライブ上の .pptx | Google Drive for desktop の同期フォルダ経由でコピーを編集する（Google Drive 節） |
| Google スライド | Google ドライブでファイルをコピーし、コピーを編集する |

### Google Drive

Google ドライブ上の .pptx は、Google Drive for desktop の同期フォルダで読み書きする。Drive MCP の `download_file_content` は `10` MB を超えるファイルを取得できず、Slides MCP は .pptx を編集できず、ブラウザからのダウンロードは組織のポリシーで止まるためである。

1. Drive MCP の `copy_file` で、原本を File Copy 節で決めた置き場所へ、決めた名前でコピーする（ `parentId` と `title` を指定する）。
2. 同期フォルダでコピーを探す。共有ドライブや共有アイテムは `~/Library/CloudStorage/GoogleDrive-<アカウント>/.shortcut-targets-by-id/<ID>/` の下にある。日本語のファイル名は NFD で保存されるため、 `find -name` は英数字の部分で探す。
3. 手元の作業ディレクトリへ `cp` して編集する。コピーの直後は中身の取得が終わっておらず `0` バイトのことがあるので、サイズを確かめてから使う。
4. 編集した .pptx を同じパスへ `cp` で上書きする。ファイル ID は変わらず、新しい版としてアップロードされる。 `get_file_metadata` でサイズと更新日時が変わったことを確かめる。

## Slide Revision

既存のスライドを改変する際は、元のスライドを複製して `1` 枚後ろに挿入し、複製のほうを編集する。元のスライドは削除せず、非表示にして残す。新しく追加するスライドは元がないため、複製せずにそのまま作る。

```mermaid
flowchart LR
  original[元スライド] --> duplicate[複製挿入]
  duplicate --> edit[複製編集]
  edit --> hide[元を非表示]
```

形式ごとの複製と非表示の方法を以下に示す。

| 形式 | 複製 | 非表示 |
| :-- | :-- | :-- |
| .pptx | スライドを複製し、元のスライドの直後へ移す | スライドの XML（ `<p:sld>` ）に `show="0"` を付ける |
| Google スライド | `duplicateObject` を使う（複製は元の直後に入る） | `updateSlideProperties` で `slideProperties.isSkipped` を `true` にする |

## Visual Rules

編集したスライドの見た目は、資料のテンプレートの決まりに従い、そのうえでどの資料にも共通する決まりにそろえる。利用者が見た目を直さずに受け取れるようにするためである。

### Template

資料にテンプレート用の Skill があれば、最初の編集の前にそれを読み込む。

- 色・書体・コンテンツ領域・見出しは、その Skill の決まりに従う。
- 色の名前（「カラー1」「グレー1」など）は、その Skill が定める値で解釈する。
- そのテンプレートに preview や位置の検査のスクリプトがあれば、画像を渡す前に必ず実行する。
- .pptx の見た目は、確かめたいスライドだけを残した .pptx を `qlmanage -t` で画像にして確かめる。LibreOffice は日本語の文字が抜けるため使わない。

### Common Rules

どのテンプレートでも守る見た目の決まりを以下に示す。

| 項目 | 決まり |
| :-- | :-- |
| キーメッセージ | タイトル下のメッセージを「キーメッセージ」と呼ぶ。 `2` 行になるときは、意味の切れ目で読みやすい位置で改行する |
| コンテンツの上端・下端 | 同じ種類のスライドと同じ位置にそろえる |
| 文字の大きさ | 並列の要素（番号付きの項目、同じ列の見出しなど）は同じ大きさにそろえる。枠に入らないときは、文を削る |
| マイルストーン | ひし形は縦横同じ長さの正方形にする |
| 向きと流れ | 矢印は使わず、三角で示す |
| 線 | `1` 枚の中の太さをそろえる。補助の線や点線は、本文より薄い色にする |
| 影 | 図形や線に影を付けない |
| 文字量 | 見づらいときは文や要素を減らす |
| 注釈 | スライドの下に注釈を置いたり、小さい文字で補足したりしない |
| 再掲 | 以前の資料のスライドを再び載せるときは、右上に白地・赤枠で「再掲」のラベルを貼る。内容に手を加えたときは「再掲・一部改変」とする |

## Sticky Notes

人に確かめることと、後で埋める値は、チャットや別のメモではなく、該当するスライドの中に黄色の付箋として置く。開いた人は、どのスライドで誰に何を確かめるかを一目でつかめる。

付箋の決まりを以下に示す。

| 項目 | 決まり |
| :-- | :-- |
| 位置 | スライドの中の右上に置く。再掲のラベルは右上の端に置き、付箋はその下から縦に並べる。スライド全体への追記、差し替え、Appendix への移動など、 `1` 枚まるごとに関わるものは中央に置く |
| 見た目 | 塗り `FFF2CC` 、黒の細い枠線、黒の `9` pt の文字 |
| 1 行目 | 人に確かめることは「■要確認（確認先）」、後で埋める値は「■記入待ち」と書く |
| 2 行目以降 | 確かめることか埋める内容を、いつまでに何を受けて埋めるかとあわせて `1`〜`2` 文で書く |

付箋は、確認が済んで反映したものから消す。付箋はスライドショーや PDF にも映るため、先方へ出す前に、塗りが `FFF2CC` の図形が残っていないことを確かめる。
