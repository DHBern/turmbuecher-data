#!/bin/zsh
# Monday 09:00 (launchd): did this week's Fable run (Monday 07:00) happen?
#  - it ran today          → notification with its result
#  - it is still running   → notification, nothing else
#  - it did not run        → start it now (scripts/weekly_fable.sh), then report
# A run that failed or could not be started is reported as a GitHub issue in
# DHBern/turmbuecher-data (label "fable-lauf") and as a notification.
set -u
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
LOGS="$HOME/Library/Logs"
STATUS="$LOGS/turmbuecher-fable.status"
RUNNING="$LOGS/turmbuecher-fable.running"
LOG="$LOGS/turmbuecher-fable.log"
REPO="DHBern/turmbuecher-data"
SCRIPT="${FABLE_WEEKLY_SCRIPT:-$HOME/Repos/turmbuecher-data/scripts/weekly_fable.sh}"   # override for tests
today=$(date '+%Y-%m-%d')

notify() { osascript -e "display notification \"$2\" with title \"Turmbücher Fable\" subtitle \"$1\"" >/dev/null 2>&1; echo "[check $today] $1: $2"; }
issue() {
  local body
  body=$(printf 'Der wöchentliche Fable-Lauf vom %s ist nicht gelungen.\n\n**Status:** %s\n\nLetzte Zeilen des Protokolls (`~/Library/Logs/turmbuecher-fable.log`):\n\n```\n%s\n```\n\nNächster Versuch: kommender Montag 07:00, oder von Hand `zsh scripts/weekly_fable.sh` auf dem Mac.\n' \
    "$today" "$1" "$(tail -15 "$LOG" 2>/dev/null)")
  if [[ -n "${FABLE_CHECK_DRY:-}" ]]; then echo "[dry] issue: Fable-Lauf ${today}: ${2}"; echo "$body"; return; fi
  gh label create fable-lauf -R "$REPO" --color D93F0B --description "Wöchentlicher Claude-Fable-Lauf" >/dev/null 2>&1
  gh issue create -R "$REPO" --label fable-lauf --title "Fable-Lauf ${today}: ${2}" --body "$body" 2>&1 | tail -1
}

if [[ -f "$RUNNING" ]] && kill -0 "$(cat "$RUNNING")" 2>/dev/null; then
  notify "läuft noch" "Der Lauf von heute ist noch nicht fertig."; exit 0
fi

st=$(cat "$STATUS" 2>/dev/null || true)
if [[ "$st" != "$today "* ]]; then
  echo "[check $today] no run today — starting it now" >> "$LOG"
  zsh "$SCRIPT" >> "$LOG" 2>&1
  st=$(cat "$STATUS" 2>/dev/null || true)
  started="nachgestartet um 09:00"
else
  started="lief um 07:00"
fi

if [[ "$st" != "$today "* ]]; then
  notify "Start nicht möglich" "Der Lauf liess sich nicht starten; Issue in $REPO."
  issue "Start um 09:00 nicht möglich (kein Status geschrieben)" "Start nicht möglich"
  exit 1
fi
result=${${st#* }%% *}
text=${st#* * }
case $result in
  ok)      notify "$started" "$text" ;;
  partial) notify "$started, unvollständig" "$text"; issue "$st" "unvollständig" ;;
  *)       notify "$started, fehlgeschlagen" "$text"; issue "$st" "fehlgeschlagen" ;;
esac
