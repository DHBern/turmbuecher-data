#!/bin/zsh
# Weekly (launchd, Monday 07:00): Claude Fable reads the next 300 pages without
# Ground Truth (since 22.12.2026 as corrections of the working text, scripts/read_fable.py), the best reading is rebuilt, both are committed and pushed; the
# Pages workflow builds the site. Log: ~/Library/Logs/turmbuecher-fable.log
#
# It leaves a one-line status for scripts/check_fable.sh (Monday 09:00):
#   ~/Library/Logs/turmbuecher-fable.status   "<date> <ok|partial|failed> <text>"
# and holds ~/Library/Logs/turmbuecher-fable.running (its PID) while it runs.
set -u
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
LOGS="$HOME/Library/Logs"
STATUS="$LOGS/turmbuecher-fable.status"
RUNNING="$LOGS/turmbuecher-fable.running"
status() { echo "$(date '+%Y-%m-%d') $1 ${2:-}" > "$STATUS"; echo "status: $1 ${2:-}"; }

if [[ -f "$RUNNING" ]] && kill -0 "$(cat "$RUNNING")" 2>/dev/null; then
  echo "already running (PID $(cat "$RUNNING"))"; exit 0
fi
echo $$ > "$RUNNING"
trap 'rm -f "$RUNNING"' EXIT

cd "$HOME/Repos/turmbuecher-data" || { status failed "checkout ~/Repos/turmbuecher-data missing"; exit 1; }
echo "=== $(date '+%Y-%m-%d %H:%M %Z') ==="
# A Mac woken at 07:00 may have no network for a while: wait up to 15 minutes.
for i in {1..30}; do
  curl -s -o /dev/null --max-time 10 https://api.anthropic.com && break
  (( i == 30 )) && { status failed "no network for 15 minutes (api.anthropic.com unreachable)"; exit 1; }
  echo "no network yet, waiting 30 s"; sleep 30
done
claude auth status | grep -q '"loggedIn": true' || { status failed "Claude Code is not logged in (claude auth login)"; exit 1; }
git pull --ff-only -q || { status failed "git pull failed (checkout not on a clean main?)"; exit 1; }
count() { cat readings/claude-fable-5-2.jsonl readings/claude-fable-5-2-korrektur.jsonl 2>/dev/null | wc -l | tr -d ' '; }
before=$(count)
.venv/bin/python scripts/read_fable.py --limit 300
read_rc=$?
case $read_rc in    # read_fable.py's exit code names the cause of its last failure
  2) why="no network" ;;
  3) why="usage limit" ;;
  *) why="claude error, see log" ;;
esac
after=$(count)
.venv/bin/python scripts/joint_reading.py --readers +claude-fable-5-2 --take claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur \
  --out beste --require claude-fable-5-2,claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur \
  || { status failed "joint_reading.py failed after reading $((after - before)) pages"; exit 1; }
.venv/bin/python scripts/stand.py >/dev/null || { status failed "stand.py failed"; exit 1; }
touch readings/claude-fable-5-2-korrektur.jsonl
git add readings/claude-fable-5-2-korrektur.jsonl readings/beste.jsonl readings/STAND.md
if git diff --cached --quiet; then
  if (( read_rc != 0 )); then status failed "no page read ($why)"; exit 1; fi
  status ok "nothing left to read"; exit 0
fi
git commit -q -m "Claude Fable: weekly reading (${after} pages without Ground Truth), best reading rebuilt" \
  && git push -q || { status failed "commit/push failed after reading $((after - before)) pages"; exit 1; }
if (( read_rc != 0 )); then
  status partial "$((after - before)) of 300 pages read (stopped early: $why); ${after} in all; pushed"
else
  status ok "$((after - before)) pages read; ${after} in all; pushed"
fi
