#!/bin/sh
# SessionStart hook：如果 Claude Code 存設定時把 ~/.claude/settings.json 的連結換成了一般檔案，
# 把這份新內容複製回 dotfiles，再把連結接回去。不會 commit。
REPO="$HOME/claude-dotfiles"
DST="$HOME/.claude/settings.json"
SRC="$REPO/settings.json"

[ -L "$DST" ] && exit 0                        # 連結完好 → 什麼都不做
[ -f "$DST" ] && [ -d "$REPO" ] || exit 0      # 找不到檔案或 repo → 不處理

jq -e . "$DST" >/dev/null 2>&1 || exit 0       # 不是合法 JSON → 不碰

cp "$DST" "$DST.relink-backup"                 # 備份（只留最新一份）
cp "$DST" "$SRC"                               # 新內容複製回 repo
ln -sfn "$SRC" "$DST"                          # 接回連結

msg="settings.json 的連結被蓋掉了，已把目前內容複製回 ~/claude-dotfiles 並重新連結；記得到 repo 看 git diff 後 commit。"
printf '{"systemMessage":"%s","hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' "$msg" "$msg"
