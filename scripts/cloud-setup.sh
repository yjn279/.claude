#!/bin/bash
# Claude Code のクラウド環境の Setup script から呼び出し、このリポジトリの指示・Skill・フックの実行ファイルを ~/.claude/ へ置く。
# settings.json は、手元の PC に向けた設定を含むため置かない。
set -euo pipefail

src=$(mktemp -d)
git clone --depth 1 --recurse-submodules --shallow-submodules https://github.com/yjn279/.claude "$src"
mkdir -p ~/.claude
cp -r "$src"/{CLAUDE.md,scripts,skills} ~/.claude/
