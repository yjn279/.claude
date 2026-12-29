#!/bin/bash
# Claude Code のクラウド環境の Setup script から呼び出し、このリポジトリを ~/.claude/ へ置いて、settings.json で宣言したプラグインを入れる。
set -euo pipefail

src=$(mktemp -d)
git clone --depth 1 --recurse-submodules https://github.com/yjn279/.claude "$src"
mkdir -p ~/.claude
cp -r "$src/." ~/.claude/

# 宣言したマーケットプレイスとプラグインを取得する。標準入力を閉じるのは、このスクリプト自体が標準入力から渡されるため。
CLAUDE_CODE_SYNC_PLUGIN_INSTALL=1 claude --setting-sources user -p /usage < /dev/null
# 上の取得は失敗しても終了コードが 0 になる。プラグインを 1 つずつ入れ、入らないものがあれば失敗させる。
jq -r '.enabledPlugins | to_entries[] | select(.value).key' ~/.claude/settings.json | xargs -n 1 claude plugin install
