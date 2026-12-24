#!/usr/bin/env python3
"""Sunday 20:30 (launchd): spend what is left of the week's Fable quota on the Turmbücher.

The plan's weekly quota resets early on Monday; what is unused by then is lost.
This run asks Claude Code for the state of the quota (``claude -p /usage``),
reads pages in batches (scripts/read_fable.py), asks again after every batch, and
stops when

* Fable's weekly quota is at ``FABLE_STOP`` %, or the quota shared by all models
  at ``ALL_STOP`` % (so that other work with Claude stays possible), or
* the reset is less than ``MARGIN`` away: the new week's quota is not touched.
  A run that starts late (the Mac was asleep until Monday) therefore does nothing.

If the quota cannot be read, no page is read. Then the best reading is rebuilt,
committed and pushed, as in scripts/weekly_fable.sh, whose lock file it shares.
It does NOT write that script's status file: a run ending after midnight would
look like Monday's run to scripts/check_fable.sh. The result is a notification
and the log, ~/Library/Logs/turmbuecher-fable.log.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "readings" / "claude-fable-5-2.jsonl"
OUT_K = ROOT / "readings" / "claude-fable-5-2-korrektur.jsonl"
LOCK = Path.home() / "Library/Logs/turmbuecher-fable.running"
FABLE_STOP, ALL_STOP = 99, 95      # percent used
COST = 0.08                        # percent of the Fable quota per page (250 pages = 19 %, 12.12.2026)
BATCH, MIN_BATCH = 60, 5
WINDOW = timedelta(hours=12)       # only spend a quota that is about to lapse
MARGIN = timedelta(minutes=30)     # a batch takes up to about 20 minutes
CAPS = {date(2026, 12, 13): 90}    # pages at most, for single evenings
LINE = re.compile(r"Current week \((?P<name>[^)]+)\): (?P<used>\d+)% used"
                  r"(?: · resets (?:(?P<day>[A-Z][a-z]{2} \d+) at )?"
                  r"(?P<h>\d+)(?::(?P<m>\d+))?(?P<ap>am|pm) \((?P<tz>[^)]+)\))?")


def parse_usage(text: str, now: datetime) -> tuple[int, int, datetime]:
    """(Fable % used, all models % used, reset of the Fable quota) from /usage."""
    found = {m["name"].lower(): m for m in LINE.finditer(text)}
    fable, every = found["fable"], found["all models"]
    if not fable["h"]:
        raise ValueError("no reset time for Fable")
    local = now.astimezone(ZoneInfo(fable["tz"]))
    hour = int(fable["h"]) % 12 + (12 if fable["ap"] == "pm" else 0)
    reset = local.replace(hour=hour, minute=int(fable["m"] or 0), second=0, microsecond=0)
    if fable["day"]:
        d = datetime.strptime(f"{fable['day']} {local.year}", "%b %d %Y")
        reset = reset.replace(month=d.month, day=d.day)
        if reset < local - timedelta(days=180):
            reset = reset.replace(year=local.year + 1)
    elif reset < local:
        reset += timedelta(days=1)
    return int(fable["used"]), int(every["used"]), reset


def usage() -> tuple[int, int, datetime]:
    p = subprocess.run(["claude", "-p", "/usage", "--output-format", "json"],
                       capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    return parse_usage(json.loads(p.stdout)["result"], datetime.now().astimezone())


def plan(fable: int, every: int, reset: datetime, now: datetime, left: int | None) -> tuple[int, str]:
    """Pages for the next batch, or 0 and the reason to stop."""
    if not now < reset <= now + WINDOW:
        return 0, f"Rücksetzung erst {reset:%d.%m. %H:%M}: nicht das Ende der Kontingentwoche"
    if reset - now < MARGIN:
        return 0, "Rücksetzung steht bevor"
    if every >= ALL_STOP:
        return 0, f"Kontingent aller Modelle bei {every} %"
    n = int((FABLE_STOP - fable) / COST)
    if n < MIN_BATCH:
        return 0, f"Fable-Kontingent bei {fable} %"
    if left is not None:
        if left <= 0:
            return 0, "vorgesehene Seitenzahl gelesen"
        n = min(n, left)
    return min(n, BATCH), ""


def count() -> int:
    """Pages Fable has read, from the image alone or as a correction."""
    return sum(sum(1 for _ in f.open(encoding="utf-8")) for f in (OUT, OUT_K) if f.exists())


def online() -> bool:
    for _ in range(30):
        try:
            urllib.request.urlopen("https://api.anthropic.com", timeout=10)
            return True
        except urllib.error.HTTPError:
            return True
        except OSError:
            time.sleep(30)
    return False


def locked() -> bool:
    try:
        os.kill(int(LOCK.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def run() -> str:
    if not online():
        return "kein Netz, nichts gelesen"
    subprocess.run(["git", "pull", "--ff-only", "-q"], cwd=ROOT, check=True)
    start, cap = count(), CAPS.get(date.today())
    while True:
        try:
            fable, every, reset = usage()
        except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
            why = f"Kontingent nicht lesbar ({type(exc).__name__}; Claude Code angemeldet?)"
            break
        left = None if cap is None else cap - (count() - start)
        n, why = plan(fable, every, reset, datetime.now().astimezone(), left)
        print(f"quota: Fable {fable} %, all models {every} %, reset {reset:%d.%m. %H:%M}; next batch {n}", flush=True)
        if not n:
            break
        before = count()
        rc = subprocess.run([sys.executable, "scripts/read_fable.py", "--limit", str(n)], cwd=ROOT).returncode
        if rc:
            why = {2: "kein Netz", 3: "Nutzungslimit erreicht"}.get(rc, "Fehler, siehe Protokoll")
            break
        if count() == before:
            why = "keine Seiten mehr zu lesen"
            break
    read, total = count() - start, count()
    if read:
        files = ["readings/claude-fable-5-2-korrektur.jsonl", "readings/beste.jsonl", "readings/STAND.md"]
        for cmd in (
            [sys.executable, "scripts/joint_reading.py", "--readers", "+claude-fable-5-2",
             "--take", "claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur", "--out", "beste",
             "--require", "claude-fable-5-2,claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur"],
            [sys.executable, "scripts/stand.py"],
            ["git", "add", *files],
            ["git", "commit", "-q", "-m", f"Claude Fable: Sunday reading with the rest of the week's quota "
             f"({total} pages without Ground Truth), best reading rebuilt", "--", *files],
            ["git", "push", "-q"],
        ):
            subprocess.run(cmd, cwd=ROOT, check=True)
    return f"{read} Seiten gelesen, {total} insgesamt. Ende: {why}"


def main() -> int:
    print(f"=== {datetime.now().astimezone():%Y-%m-%d %H:%M %Z} Sunday run ===", flush=True)
    if locked():
        print("another Fable run is active")
        return 0
    LOCK.write_text(str(os.getpid()))
    try:
        message, rc = run(), 0
    except subprocess.CalledProcessError as exc:
        message, rc = f"Fehler bei {' '.join(map(str, exc.cmd[:3]))}, siehe Protokoll", 1
    finally:
        LOCK.unlink(missing_ok=True)
    print(message, flush=True)
    subprocess.run(["osascript", "-e", "on run argv", "-e",
                    'display notification (item 1 of argv) with title "Turmbücher: Fable am Sonntag"',
                    "-e", "end run", message], check=False)
    return rc


if __name__ == "__main__":
    sys.exit(main())
