# personal `~/.claude/` config

このリポジトリは、そのまま `~/.claude/` の中身として動かす個人設定である。バージョン管理するのは設定・Skill・フックなどのスクリプト・スケジュールタスクの指示文だけで、Claude Code が実行時に作るデータは `.gitignore` で除外する。自作のフックと Skill は、プラグイン `yjn279` として公開する。

## Installation

マーケットプレイス `yjn279` は、次の 2 つのプラグインを配布する。片方だけでも、両方でも使える。

| プラグイン | 中身のリポジトリ | インストールするときの指定 | 呼び出し |
| :-- | :-- | :-- | :-- |
| `yjn279` | yjn279/.claude（このリポジトリ） | `yjn279@yjn279` | `/yjn279:<Skill 名>` （例 `/yjn279:shopping` ） |
| `trinity` | yjn279/trinity | `trinity@yjn279` | `/trinity:run` など |

使いたいプラグインの行をシェルで実行する。

```shell
claude plugin install yjn279 --marketplace yjn279/.claude
claude plugin install trinity --marketplace yjn279/.claude
```

このリポジトリを `~/.claude/` として使う環境では、 `yjn279@yjn279` をインストールしない。Skill とフックはそのまま読み込まれ、Skill は `yjn279:` を付けずに呼び出すためで、インストールすると同じ Skill が `/shopping` と `/yjn279:shopping` の 2 つになる。 `trinity` は `settings.json` の宣言で入る。

プラグイン `yjn279` には、次の前提がある。

- フックは `node` （ `20.11` 以降）で動き、PATH にあるログイン済みの `claude` を呼び出す。
- フックは依頼のたびに `1` 回、応答のたびに最大 `3` 回 Haiku を呼び、利用枠を消費する。Skill `manage` は、サブエージェントの報告のたびに Fable を呼ぶ。
- フック `auto-resume` は macOS 専用である。
- Skill のスクリプトは `python3` で動く。
- Skill `git-flow` はログイン済みの `gh` 、 `imagegen` はログイン済みの Codex CLI、 `ai-usage-report` は Grok CLI を使う。 `shopping` は Ego Lite で商品ページを開き、macOS の `sips` で画像を縮小する。

## Structure

追跡しているファイルの構成を以下に示す。

```shell
.
├── .claude-plugin/             # プラグイン `yjn279` と `trinity` を配布するマーケットプレイス `yjn279` の定義
├── scheduled-tasks/            # Claude のアプリのスケジュールタスクの指示文。タスクごとに `<name>/SKILL.md` を置く
├── skills/                     # Skill 群と、このリポジトリで作るプラグイン
├── scripts/
│   └── cloud-setup.sh          # 手元の `~/.claude/` をクラウドのセッションで再現するスクリプト
├── apm.lock.yaml               # 外部から取り込む Skill の、固定した版と中身のハッシュ
├── apm.yml                     # 外部から取り込む Skill と、その版の範囲の宣言
├── CLAUDE.md                   # すべてのプロジェクトに共通する指示
├── settings.json               # 権限や通知などの設定と、外部のプラグインの宣言
└── README.md
```

## Skills

`skills/` の各ディレクトリは、1 つの Skill か、Plugins 節で扱う自作のプラグインに対応する。外部で配布されている Skill は apm（Microsoft の Agent Package Manager）で取り込み、実体はバージョン管理しない。それ以外の Skill はこのリポジトリで直接管理する。Claude のアプリや Orca・Ego などのツールが自分で配置して更新する Skill は `.gitignore` で除外し、バージョン管理しない。

| Skill | 取得元 | 役割 |
| :-- | :-- | :-- |
| `humanizer` | blader/humanizer | AI が書いたような英語の文章を書き手の言葉へ直す |
| `ai-usage-report` | このリポジトリ | Claude・Codex・Grok の使用量を 1 枚の HTML レポートに集計する |
| `communication` | このリポジトリ | 自分の名前で送る日本語のメッセージ全般を、本人の書き方で下書き・推敲する |
| `eli-15` | このリポジトリ | 情報を、15 歳の高校生が読んで分かる HTML の図解にする |
| `estimate` | このリポジトリ | 作業をポイントで見積もり、実時間の記録から現実の時間へ換算する |
| `git-flow` | このリポジトリ | ブランチ・worktree・Pull Request の運用 |
| `imagegen` | このリポジトリ | 画像の生成と編集 |
| `manage` | このリポジトリ | メインエージェントを管理役に徹させ、実務をサブエージェントへ任せる |
| `markdown` | このリポジトリ | Markdown とそれに準じた記法 |
| `product-management` | このリポジトリ | 価値提供の指標と、作らずに済ませる判断 |
| `shopping` | このリポジトリ | 買うものを調べ、商品カードを並べた1枚のページにして公開する |
| `spec-tree` | このリポジトリ | リポジトリの要求から実装までを、文で書いた1枚のツリーに書き出す |

外部の Skill は `apm.yml` に版の範囲で宣言し、 `apm.lock.yaml` がコミットと中身のハッシュで 1 つの版に固定する。固定した版は次のコマンドで取り込む。2 行目は、最初に clone したときと、 `apm.lock.yaml` が変わったときに実行する。

```shell
brew install apm
APM_HOME=~/.claude apm install -g --frozen
```

`APM_HOME` は `apm.yml` を読む場所を、 `--frozen` は `apm.lock.yaml` と食い違うときに版を選び直さず失敗することを指定する。

固定した版は、月次のスケジュールタスク `claude-config-inventory` が範囲の中の最新へ進め、Pull Request にまとめる。手動で進めるときも、このタスクの手順に従う。外部の Skill を足すときは、 `apm.yml` に宣言を、 `.gitignore` に取り込み先の `skills/<name>/` を加え、同じ手順で `apm.lock.yaml` を更新する。

このリポジトリで管理する Skill のうち、プラグインで公開するのは `skills/yjn279/published/` にリンクを置いたものである。公開に加えるには、リポジトリのルートで次のコマンドを実行する。公開する Skill が自身のファイルを指すときは、 `${CLAUDE_SKILL_DIR}` か、Skill のフォルダからの相対パスで書く。

```shell
ln -s "../../<Skill 名>" "skills/yjn279/published/<Skill 名>"
```

## Plugins

外部のプラグインは `settings.json` の `enabledPlugins` と `extraKnownMarketplaces` で宣言し、実体は Claude Code がバージョン管理の対象外の `plugins/` へ取得する。apm で取り込まないのは、apm が追跡中の `settings.json` へその PC の絶対パスを書き込み、ほかの環境で使えなくなるためである。 `trinity` もその 1 つで、このリポジトリのマーケットプレイス `yjn279` から取得する。

このリポジトリで作るプラグインは `skills/<name>/` に `.claude-plugin/` を置いて管理する。Claude Code はこれを `settings.json` での宣言なしに読み込む。

| Plugin | 役割 |
| :-- | :-- |
| `yjn279` | どの会話でも働くフックで作業の進め方と応答の質を保ち、自作の Skill とあわせて公開する |
| `idle-compact` | 停止中。有効にすると、最後のターンから `54` 分（プロンプトキャッシュの有効期間 `1` 時間の `90%` ）が過ぎたとき、会話が `10` 万トークン以上あれば圧縮する |

`yjn279` は次のフックを持つ。呼び出しの設定は `skills/yjn279/hooks/hooks.json` にあり、実行ファイルはフックごとのフォルダに置く。

| フック | 働くとき | 役割 |
| :-- | :-- | :-- |
| `delegate-work` | 依頼を受けたとき | 作業が要る依頼かを Haiku が判断し、要るときは実行を Sonnet のサブエージェントへ任せるよう促す |
| `language-drift` | 応答を終えるとき | 応答の言語のずれを見つけて言い直させる |
| `report-gaps` | 応答を終えるとき | 報告に欠けた前提・結論を見つけて言い直させる |
| `keep-working` | 応答を終えるとき | 承認待ち・相談・早合点で止まった応答を見つけて作業へ戻す |
| `auto-resume` | 使用量の上限で止まったとき | 解除の時刻に、止まった会話を自動で再開する |

## Cloud

クラウドで動く Claude Code のセッションは、手元の `~/.claude/` を読まない。クラウド環境の設定にある Setup script（Claude Code の起動前に走るスクリプト）に次の内容を登録すると、 `main` にある `scripts/cloud-setup.sh` が、このリポジトリをクラウドの `~/.claude/` へ置き、外部の Skill とプラグインを入れる。

```bash
#!/bin/bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/yjn279/.claude/main/scripts/cloud-setup.sh | bash
```

途中で失敗すると Setup script もエラーで終わり、セッションが起動しないことがある。成功した結果は約 `2` 日キャッシュされるため、 `main` の変更が新しいセッションに届くまで最大で約 `2` 日かかる。すぐに反映するには、登録した内容にコメントを足すなどして保存し直す。

次のものは、手元の PC やほかのサービスに頼るため、クラウドでは動かない。

| 対象 | 動かない理由 |
| :-- | :-- |
| `yjn279` のフックのうち、 `auto-resume` | macOS の `caffeinate` を使い、解除の時刻まで動き続ける PC が要る |
| `scheduled-tasks/` | 実行の予定は手元の Claude のアプリが持ち、手元の PC のフォルダを読み書きする |
| `git-flow` のうち、 `gh pr` ・ `gh issue` とリモートのブランチの削除 | クラウドの GitHub 接続が許さない。Pull Request の作成とマージは `gh api` でできる |
| `imagegen` | ログイン済みの Codex CLI が要る |
| `ai-usage-report` | 手元の PC にたまった利用ログと Grok CLI が要る |
| `estimate` のうち、実績からの時間の換算 | 実績の記録 `~/.claude/estimates.jsonl` が手元の PC にしか無い |
| ブラウザの操作と、 `shopping` の画像の縮小 | Ego Lite と、macOS の `sips` が要る |

## Runtime

`/trinity:run` は実行するプロジェクトのルートに `.trinity/<run>/` を作り、worktree とログをそこへ置き、`~/.claude/` 配下には実行時の成果物を作らない。

フック `auto-resume` は、判定と再開の記録を `~/.claude/resume-logs/` に、会話ごとの再開の状態を `~/.claude/auto-resume/` に置く。いずれもバージョン管理しない。

Skill `estimate` は、見積もりと実時間の記録を `~/.claude/estimates.jsonl` に追記する。バージョン管理しない。

## References

- Claude Code: Explore the .claude directory — https://code.claude.com/docs/en/claude-directory
- Claude Code: Create plugins — https://code.claude.com/docs/en/plugins.md
- Claude Code: Host a plugin marketplace — https://code.claude.com/docs/en/plugins/host-marketplace.md
- Claude Code: Configure cloud environments — https://code.claude.com/docs/en/cloud-environments.md
- Claude Code: Sub agents — https://code.claude.com/docs/en/sub-agents
- apm: Personal setup — https://microsoft.github.io/apm/consumer/personal-setup/
