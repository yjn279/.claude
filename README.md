# personal `~/.claude/` config

このリポジトリは、そのまま `~/.claude/` の中身として動かす個人設定である。バージョン管理するのは設定・Skill・フックなどのスクリプト・スケジュールタスクの指示文だけで、Claude Code が実行時に作るデータは `.gitignore` で除外する。

## Structure

追跡しているファイルの構成を以下に示す。

```shell
.
├── scheduled-tasks/            # Claude のアプリのスケジュールタスクの指示文。タスクごとに `<name>/SKILL.md` を置く
├── skills/                     # Skill 群と、このリポジトリで作るプラグイン
├── scripts/
│   ├── auto-resume/            # 使用量の上限で止まった会話を、解除の時刻に自動で再開するフックの実行ファイル
│   ├── delegate-work/          # 作業が要る依頼かを Haiku が判断し、要るときは実行を Sonnet のサブエージェントへ任せるよう促すフックの実行ファイル
│   ├── fable-advice/           # manage Skill でサブエージェントが報告を返した後に Fable へ問いかけを求めるフックの実行ファイル
│   ├── keep-working/           # 承認待ち・相談・早合点で止まった応答を見つけて作業へ戻すフックの実行ファイル
│   ├── language-drift/         # 応答の言語のずれを見つけて言い直させるフックの実行ファイル
│   ├── report-gaps/            # 報告に欠けた前提・結論を見つけて言い直させるフックの実行ファイル
│   ├── cloud-setup.sh          # 手元の `~/.claude/` をクラウドのセッションで再現するスクリプト
│   └── reply-verdict.mjs       # language-drift・report-gaps・keep-working が使う、応答への判定を Haiku から受け取る処理
├── apm.lock.yaml               # 外部から取り込む Skill の、固定した版と中身のハッシュ
├── apm.yml                     # 外部から取り込む Skill と、その版の範囲の宣言
├── CLAUDE.md                   # すべてのプロジェクトに共通する指示
├── settings.json               # フック・権限・利用するプラグインの宣言
└── README.md
```

## Skills

`skills/` の各ディレクトリは、1 つの Skill か、このリポジトリで作るプラグインに対応する。プラグインは Plugins 節で扱う。外部で配布されている Skill は `apm.yml` に宣言し、apm（Microsoft の Agent Package Manager）で `skills/` へ取り込む。取り込んだ実体はバージョン管理しない。それ以外の Skill はこのリポジトリで直接管理する。Claude のアプリや Orca・Ego などのツールが自分で配置して更新する Skill は `.gitignore` で除外し、バージョン管理しない。

| Skill | 取得元 | 役割 |
| :-- | :-- | :-- |
| `humanizer` | blader/humanizer | AI が書いたような文章を書き手の言葉へ直す |
| `communication` | このリポジトリ | 自分の名前で送る日本語のメッセージ全般を、本人の書き方で下書き・推敲する |
| `estimate` | このリポジトリ | 作業をポイントで見積もり、実時間の記録から現実の時間へ換算する |
| `git-flow` | このリポジトリ | ブランチ・worktree・Pull Request の運用 |
| `imagegen` | このリポジトリ | 画像の生成と編集 |
| `manage` | このリポジトリ | メインエージェントを管理役に徹させ、実務をサブエージェントへ任せる |
| `markdown` | このリポジトリ | Markdown とそれに準じた記法 |
| `product-management` | このリポジトリ | 価値提供の指標と、作らずに済ませる判断 |
| `shopping` | このリポジトリ | 買うものを調べ、商品カードを並べた1枚のページにして公開する |
| `spec-tree` | このリポジトリ | リポジトリの要求から実装までを、文で書いた1枚のツリーに書き出す |

取り込む版は `apm.lock.yaml` にコミットと中身のハッシュで固定する。次のコマンドで apm を入れ、固定した版を取り込む。2 行目は、最初に clone したときと、 `apm.lock.yaml` が変わったときに実行する。

```shell
brew install apm
APM_HOME=~/.claude apm install -g --frozen
```

`APM_HOME` は、apm が `apm.yml` を読む場所をこのリポジトリに定める。 `--frozen` は、 `apm.lock.yaml` と食い違うときに、版を選び直さずに失敗させる。

`apm.yml` には版の範囲を書く。範囲の中の最新の版へは、月次のスケジュールタスク `claude-config-inventory` が `apm.lock.yaml` を進め、Pull Request にまとめる。手動で進めるときは、作業用の worktree のルートで次のコマンドを実行し、 `apm.lock.yaml` をコミットする。 `HOME` を一時ディレクトリにするのは、apm が Skill の実体をホームの `.claude/skills/` へ書くためである。

```shell
HOME="$(mktemp -d)" APM_HOME="$PWD" apm update -g --yes
```

## Plugins

プラグインは取得元によって管理の仕方が分かれる。外部のプラグインは `settings.json` の `enabledPlugins` と `extraKnownMarketplaces` で宣言し、実体は Claude Code が `plugins/` へ取得する。したがって `plugins/` はバージョン管理しない。

このリポジトリで作るプラグインは `skills/<name>/` に `.claude-plugin/` を置いて管理する。Claude Code はこれを `settings.json` での宣言なしに読み込む。

| Plugin | 役割 |
| :-- | :-- |
| `idle-compact` | 停止中。有効にすると、最後のターンから `54` 分（プロンプトキャッシュの有効期間 `1` 時間の `90%` ）が過ぎたとき、会話が `10` 万トークン以上あれば圧縮する |

## Cloud

クラウドで動く Claude Code のセッションは、手元の `~/.claude/` を読まない。クラウド環境の設定にある Setup script（Claude Code の起動前に走るスクリプト）に次の内容を登録すると、 `main` にある `scripts/cloud-setup.sh` が、このリポジトリをクラウドの `~/.claude/` へ置き、 `settings.json` で宣言したプラグインを入れる。

```bash
#!/bin/bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/yjn279/.claude/main/scripts/cloud-setup.sh | bash
```

途中で失敗すると Setup script もエラーで終わり、セッションが起動しないことがある。成功した結果は約 `2` 日キャッシュされるため、 `main` の変更が新しいセッションに届くまで最大で約 `2` 日かかる。すぐに反映するには、登録した内容にコメントを足すなどして保存し直す。

次のものは、手元の PC やほかのサービスに頼るため、クラウドでは動かない。

| 対象 | 動かない理由 |
| :-- | :-- |
| `scripts/auto-resume/` | macOS の `caffeinate` を使い、解除の時刻まで動き続ける PC が要る |
| `scheduled-tasks/` | 実行の予定は手元の Claude のアプリが持ち、手元の PC のフォルダを読み書きする |
| `git-flow` のうち、 `gh pr` ・ `gh issue` とリモートのブランチの削除 | クラウドの GitHub 接続が許さない。Pull Request の作成とマージは `gh api` でできる |
| `imagegen` | ログイン済みの Codex CLI が要る |
| `ai-usage-report` | 手元の PC にたまった利用ログと Grok CLI が要る |
| `estimate` のうち、実績からの時間の換算 | 実績の記録 `~/.claude/estimates.jsonl` が手元の PC にしか無い |
| ブラウザの操作と、 `shopping` の画像の縮小 | Ego Lite と、macOS の `sips` が要る |

## Runtime

`/trinity:run` は実行するプロジェクトのルートに `.trinity/<run>/` を作り、worktree とログをそこへ置き、`~/.claude/` 配下には実行時の成果物を作らない。

`scripts/auto-resume/` は、判定と再開の記録を `~/.claude/resume-logs/` に、会話ごとの再開の状態を `~/.claude/auto-resume/` に置く。いずれもバージョン管理しない。

`skills/estimate/` は、見積もりと実時間の記録を `~/.claude/estimates.jsonl` に追記する。バージョン管理しない。

## References

- Claude Code: Explore the .claude directory — https://code.claude.com/docs/en/claude-directory
- Claude Code: Create plugins — https://code.claude.com/docs/en/plugins.md
- Claude Code: Configure cloud environments — https://code.claude.com/docs/en/cloud-environments.md
- Claude Code: Sub agents — https://code.claude.com/docs/en/sub-agents
- apm: Personal setup — https://microsoft.github.io/apm/consumer/personal-setup/
