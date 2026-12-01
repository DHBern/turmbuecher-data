#!/bin/zsh
# Weekly (launchd, Monday 07:00): Claude Fable reads the next 300 pages without
# Ground Truth, the best reading is rebuilt, both are committed and pushed; the
# Pages workflow builds the site. Log: ~/Library/Logs/turmbuecher-fable.log
set -u
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
cd "$HOME/Repos/turmbuecher-data" || exit 1
echo "=== $(date '+%Y-%m-%d %H:%M %Z') ==="
claude auth status | grep -q '"loggedIn": true' || { echo "Claude Code is not logged in — run: claude auth login"; exit 1; }
git pull --ff-only -q || { echo "git pull failed — checkout not on a clean main?"; exit 1; }
.venv/bin/python scripts/read_fable.py --limit 300
.venv/bin/python scripts/joint_reading.py --readers +claude-fable-5-2 --out beste --require claude-fable-5-2 || exit 1
git add readings/claude-fable-5-2.jsonl readings/beste.jsonl
if git diff --cached --quiet; then echo "nothing new"; exit 0; fi
n=$(wc -l < readings/claude-fable-5-2.jsonl | tr -d ' ')
git commit -q -m "Claude Fable: weekly reading (${n} pages without Ground Truth), best reading rebuilt" && git push -q && echo "pushed: ${n} pages read in all"
