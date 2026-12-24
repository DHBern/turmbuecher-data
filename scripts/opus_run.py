#!/usr/bin/env python3
"""23.–24.12.2026: Claude Opus corrects every page no Claude model has read yet.

    python scripts/opus_run.py          # launchd ch.unibe.dh.turmbuecher-opus, under caffeinate

Asked for on 23.12.2026: the pages without Ground Truth that Fable had not read
are read by Opus in Fable's correction mode (image + working text + the open
readings, scripts/read_fable.py --model claude-opus-5-6; Opus 5.5
for the first 4302 pages, Opus 5.6 since the morning of 24.12.2026), until all are read or
``DEADLINE`` (end of 24.12.2026, Europe/Zurich).

Batches of up to ``BATCH`` pages, ``PARALLEL`` calls at a time. Before every
batch it asks for the quota (scripts/sunday_fable.py, ``claude -p /usage``) and
pauses when the quota shared by all models is at ``ALL_STOP`` %: it sends a
notification and asks again every 15 minutes, so that a reset of the quota
(planned for some time on 24.12.2026) lets it go on until ``DEADLINE``. A batch stopped by the
usage limit or the network waits and tries again. Every ``COMMIT_EVERY`` batches
and at the end the best reading and readings/STAND.md are rebuilt, committed and
pushed (only the Opus file, beste.jsonl and STAND.md). Shares the lock file of
scripts/weekly_fable.sh. Log: ~/Library/Logs/turmbuecher-opus.log.
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sunday_fable as sf  # noqa: E402

TZ = ZoneInfo("Europe/Zurich")
DEADLINE = datetime(2026, 12, 25, 0, 0, tzinfo=TZ)
MODEL = "claude-opus-5-6"
OUT = ROOT / "readings" / f"{MODEL}-korrektur.jsonl"
BATCH, PARALLEL, COMMIT_EVERY = 160, 8, 4
ALL_STOP = 98                      # 98 % (decided 23.12.2026); then wait for a reset of the quota
PY = str(ROOT / ".venv" / "bin" / "python")


def log(msg: str) -> None:
    print(f"[{datetime.now(TZ):%d.%m. %H:%M}] {msg}", flush=True)


def notify(text: str) -> None:
    subprocess.run(["osascript", "-e", f'display notification "{text}" with title "Turmbücher"'])


def count() -> int:
    return sum(1 for _ in OUT.open(encoding="utf-8")) if OUT.exists() else 0


def publish(note: str) -> None:
    for cmd in ([PY, "scripts/joint_reading.py", "--readers", "+claude-fable-5-2",
                 "--take", "claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur", "--out", "beste",
                 "--require", "claude-fable-5-2,claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur"],
                [PY, "scripts/stand.py"]):
        if subprocess.run(cmd, cwd=ROOT).returncode:
            log(f"failed: {' '.join(cmd[1:3])}")
            return
    files = [str(OUT.relative_to(ROOT)), "readings/beste.jsonl", "readings/STAND.md"]
    subprocess.run(["git", "add", *files], cwd=ROOT)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
        return
    msg = (f"Claude Opus 5.6: corrections ({count()} pages, {note}), best reading rebuilt\n\n"
           "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
    ok = (subprocess.run(["git", "commit", "-q", "-m", msg], cwd=ROOT).returncode == 0
          and subprocess.run(["git", "pull", "--rebase", "-q"], cwd=ROOT).returncode == 0
          and subprocess.run(["git", "push", "-q"], cwd=ROOT).returncode == 0)
    log(f"{'pushed' if ok else 'commit/push FAILED'} ({count()} Opus pages)")


def main() -> int:
    lock = sf.LOCK
    if lock.exists():
        try:
            import os
            os.kill(int(lock.read_text().strip()), 0)
            log(f"another Fable/Opus run holds {lock}; stop")
            return 0
        except (OSError, ValueError):
            pass
    import os
    lock.write_text(str(os.getpid()))
    batches, paused = 0, False
    try:
        while datetime.now(TZ) < DEADLINE:
            try:
                _, every, _ = sf.usage()
            except Exception as exc:  # noqa: BLE001
                log(f"quota not readable ({exc}); waiting 10 min")
                time.sleep(600)
                continue
            if every >= ALL_STOP:
                if not paused:
                    log(f"quota of all models at {every} %: paused until it is reset")
                    publish("paused at the quota")
                    notify(f"Opus pausiert: Kontingent aller Modelle bei {every} %")
                    paused = True
                time.sleep(900)
                continue
            if paused:
                log(f"quota at {every} % again: going on")
                paused = False
            before = count()
            log(f"batch {batches + 1}: quota all models {every} %, {before} Opus pages so far")
            rc = subprocess.run([PY, "scripts/read_fable.py", "--model", MODEL, "--limit", str(BATCH),
                                 "--parallel", str(PARALLEL)], cwd=ROOT).returncode
            got = count() - before
            batches += 1
            log(f"batch {batches}: {got} pages, exit {rc}")
            if got and batches % COMMIT_EVERY == 0:
                publish("in progress")
            if rc == 0 and got == 0:
                log("nothing left to read")
                break
            if rc in (2, 3) and got < BATCH:
                wait = 300 if rc == 2 else 1200
                log(f"{'network' if rc == 2 else 'usage limit'}: waiting {wait // 60} min")
                time.sleep(wait)
            elif rc == 1 and got == 0:
                log("claude errors without a page: waiting 10 min")
                time.sleep(600)
        else:
            log("deadline reached")
    finally:
        publish("end of run")
        lock.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
