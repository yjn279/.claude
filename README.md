# personal `~/.claude/` config

このリポジトリは、そのまま `~/.claude/` の中身として動かす個人設定である。バージョン管理するのは設定・指示文・スクリプトだけで、Claude Code が実行時に作るデータは `.gitignore` で除外する。自作の Skill とフックは [yjn279/claude-plugins](https://github.com/yjn279/claude-plugins) で管理し、プラグインとして読み込む。

## Structure

追跡しているファイルの構成を以下に示す。

```shell
.
├── scheduled-tasks/            # Claude のアプリのスケジュールタスクの指示文。タスクごとに `<name>/SKILL.md` を置く
├── scripts/
│   ├── aac-login.mjs           # Bitwarden の認証情報で、ログイン画面にサインインするスクリプト
│   └── cloud-setup.sh          # 手元の `~/.claude/` をクラウドのセッションで再現するスクリプト
├── apm.lock.yaml               # 外部から取り込む Skill の、固定した版と中身のハッシュ
├── apm.yml                     # 外部から取り込む Skill と、その版の範囲の宣言
├── CLAUDE.md                   # すべてのプロジェクトに共通する指示
├── settings.json               # 権限や通知などの設定と、プラグインの宣言
└── README.md
```

## Plugins

プラグインは `settings.json` の `enabledPlugins` と `extraKnownMarketplaces` で宣言し、実体は Claude Code がバージョン管理の対象外の `plugins/` へ取得する。apm で取り込まないのは、apm が追跡中の `settings.json` へその PC の絶対パスを書き込み、ほかの環境で使えなくなるためである。

自作のプラグインは、yjn279/claude-plugins のマーケットプレイス `yjn279` が配る `yjn279` と `trinity` の 2 つである。Skill やコマンドは `/yjn279:shopping` や `/trinity:run` のように、プラグイン名を付けて呼び出す。 `yjn279` の Skill、フック、前提は [プラグインの README](https://github.com/yjn279/claude-plugins/blob/main/plugins/yjn279/README.md) にある。

自作の Skill やフックは yjn279/claude-plugins で直す。マージしたあと、次を実行して Claude Code を起動し直すと手元に反映される。起動中の会話では `/reload-plugins` で読み直す。

```shell
claude plugin marketplace update yjn279
claude plugin update yjn279@yjn279
```

## Skills

外部で配布されている Skill は、apm（Microsoft の Agent Package Manager）で `skills/` へ取り込む。対象は、AI が書いたような英語の文章を書き手の言葉へ直す `humanizer` （blader/humanizer）と、図解中心のページを作る `naruhodo` （nobunosuke/naruhodo）である。 `naruhodo` は、 `/naruhodo` のように名前を出して頼んだときだけ働く。 `skills/` には Claude のアプリや Orca・Ego などのツールが置く Skill も入り、いずれもバージョン管理しない。

外部の Skill は `apm.yml` に版の範囲で宣言し、 `apm.lock.yaml` がコミットと中身のハッシュで 1 つの版に固定する。固定した版は次のコマンドで取り込む。2 行目は、最初に clone したときと、 `apm.lock.yaml` が変わったときに実行する。

```shell
brew install apm
APM_HOME=~/.claude apm install -g --frozen
```

`APM_HOME` は `apm.yml` を読む場所を、 `--frozen` は `apm.lock.yaml` と食い違うときに版を選び直さず失敗することを指定する。

固定した版は、月次のスケジュールタスク `claude-config-inventory` が範囲の中の最新へ進め、Pull Request にまとめる。手動で進めるときも、このタスクの手順に従う。外部の Skill を足すときは、 `apm.yml` に宣言を加え、同じ手順で `apm.lock.yaml` を更新する。

## Login

AI が `scripts/aac-login.mjs` でサービスにサインインするには、次のものが必要である。

- Bitwarden CLI（`brew install bitwarden-cli`）
- Agent Access の `aac` （[Releases](https://github.com/bitwarden/agent-access/releases) から入れる。 `v0.11.0` で確認）
- Ego Lite

Bitwarden への登録は 1 つのホストに 1 件とし、URI はログイン画面の URL の、先頭の `https://` からホストまで（ポート番号があればそれも）と同じにする（例: `https://www.instagram.com`）。

ユーザーは次を行う。

1. `bw login` のあと `aac listen` を起動したままにし、 `/unlock` でロックを解除する。
2. AI の側とは、最初に 1 回 `aac connect` でつなぐ。
3. アカウントごとに、 `aac listen` の画面で承認する。 `a` を押すと、画面で選んだ時間が過ぎるか `aac listen` を終えるまで、同じアカウントは自動で承認される。

自動で承認される間は、同じ Mac のほかのプログラムも、つないだ接続を使ってそのアカウントの認証情報を取り出せる。失っても困らない検証用のアカウントだけを登録する。

## Cloud

クラウドで動く Claude Code のセッションは、手元の `~/.claude/` を読まない。クラウド環境の設定にある Setup script（Claude Code の起動前に走るスクリプト）に次の内容を登録すると、 `main` にある `scripts/cloud-setup.sh` が、このリポジトリをクラウドの `~/.claude/` へ置き、外部の Skill とプラグインを入れる。

```bash
#!/bin/bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/yjn279/.claude/main/scripts/cloud-setup.sh | bash
```

途中で失敗すると Setup script もエラーで終わり、セッションが起動しないことがある。成功した結果は約 `2` 日キャッシュされるため、このリポジトリや yjn279/claude-plugins の `main` の変更が新しいセッションに届くまで最大で約 `2` 日かかる。すぐに反映するには、登録した内容にコメントを足すなどして保存し直す。

次のものは、手元の PC やほかのサービスに頼るため、クラウドでは動かない。

| 対象 | 動かない理由 |
| :-- | :-- |
| プラグイン `yjn279` のフック `auto-resume` | macOS の `caffeinate` を使い、解除の時刻まで動き続ける PC が要る |
| `scheduled-tasks/` | 実行の予定は手元の Claude のアプリが持ち、手元の PC のフォルダを読み書きする |
| `yjn279:git-flow` のうち、 `gh pr` ・ `gh issue` とリモートのブランチの削除 | クラウドの GitHub 接続が許さない。Pull Request の作成とマージは `gh api` でできる |
| `yjn279:imagegen` | ログイン済みの Codex CLI が要る |
| `yjn279:ai-usage-report` | 手元の PC にたまった利用ログが要る |
| `yjn279:estimate` のうち、実績からの時間の換算 | 実績の記録 `~/.claude/estimates.jsonl` が手元の PC にしか無い |
| ブラウザの操作と、 `yjn279:shopping` の画像の縮小 | Ego Lite と、macOS の `sips` が要る |

## Runtime

`/trinity:run` は実行するプロジェクトのルートに `.trinity/<run>/` を作り、worktree とログをそこへ置き、`~/.claude/` 配下には実行時の成果物を作らない。

フック `auto-resume` は、判定と再開の記録を `~/.claude/resume-logs/` に、会話ごとの再開の状態を `~/.claude/auto-resume/` に置く。いずれもバージョン管理しない。

Skill `yjn279:estimate` は、見積もりと実時間の記録を `~/.claude/estimates.jsonl` に追記する。バージョン管理しない。

## References

- Claude Code: Explore the .claude directory — https://code.claude.com/docs/en/claude-directory
- Claude Code: Discover plugins — https://code.claude.com/docs/en/discover-plugins
- Claude Code: Configure cloud environments — https://code.claude.com/docs/en/cloud-environments.md
- Claude Code: Sub agents — https://code.claude.com/docs/en/sub-agents
- apm: Personal setup — https://microsoft.github.io/apm/consumer/personal-setup/
