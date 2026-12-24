"""A reading of the page images by Claude Fable 5.2, through Claude Code (Max plan).

    python scripts/read_fable.py [--limit 300] [--parallel 3] [--keys FILE] [--image-only]
                                 [--model claude-opus-5-6]

**Other Claude models** (``--model``, since 23.12.2026: Claude Opus 5.5, since 24.12.2026
Opus 5.6, for the pages Fable had not read by then): the same correction, written to
``readings/<model>-korrektur.jsonl``. A page read by any Claude model is not read
again (``DONE``), so Fable's weekly run continues after the Opus pages. The exception is
``--reread`` with ``--keys``: these pages are read again by ``--model``, also where a
Claude reading exists (24.12.2026: Opus 5.6 for the 1702 pages Fable had read from the
image alone and the 29 corrections that came back too short). Pages of the list that
the model has already corrected in full are skipped, so the run can be continued.

**Since 22.12.2026 Fable corrects** (``readings/claude-fable-5-2-korrektur.jsonl``):
with the page image it gets the working text of the page and the other readings,
and returns the working text corrected against the image, line by line in the
working text's line division (``prompts/turmbuecher_page_v1.md`` followed by
``prompts/turmbuecher_korrektur_v1.md``). The working text is the Transkribus text
(``transkribus-bestand``); where a page has none, the first open reader of the
joint reading that has read it (scripts/joint_reading.py). The other readings are
the open readers of the joint reading, without truncated or looping readings.
This corrected text is the best reading of the page (scripts/joint_reading.py
--take); it is not an independent reading and never a vote. Not measured on the
test pages before the switch (decided 22.12.2026). A corrected text shorter than
``SHORT`` × the working text is kept with ``short: true`` and not taken over.

With ``--image-only`` Fable reads from the image alone, as up to 21.12.2026 (the
1,702 pages of ``readings/claude-fable-5-2.jsonl``, described below). A page read
either way is not read again.

Reads the next ``--limit`` pages **without Ground Truth**, in the order of
``readings/pages.tsv`` (volume by volume, page by page), that have no Fable
reading yet; with ``--keys`` only pages named in that file (one key per line).
Ground-Truth pages are never sent: their machine readings stay
under the embargo rule (scripts/vorbehalt.py), and they are the test set.

One call per page: ``claude -p --model claude-fable-5-2 --effort low`` with
``prompts/turmbuecher_page_v1.md`` (the prompt of the Gemini/Fable comparison,
agentic_historian prompts/, digest 0c0379f4) and the page image, which the
model opens with Claude Code's Read tool. The image is the original in
``_ingest/pages/<key>.jpg`` (copied once from the research share,
tei/datasets/turmbuecher-images/pages; not in git), the same images the test
pages were read from; where it is missing, the Transkribus IIIF server
(longest side ``SIDE`` px).

**Pages read only in part.** On the 100 test pages Fable gave less than 70 % of
the text on 7 pages (one whole image, dense hands). Where a reading is shorter
than ``SHORT`` × the Transkribus text of the page, the page is read again from
two overlapping halves and the longer reading is kept (``halves: true``). On the
test pages that brought Fable from 17.0 % to 14.3 % CER (normalised).

Appends to ``readings/claude-fable-5-2.jsonl``: ``key``, ``text``, ``model``,
``halves``, ``read_at``. A page is written only when the answer came from
``claude-fable-5-2`` itself (no other model under its name). Stops after
``MAX_FAILS`` failures in a row and the next run continues where this one
stopped. The exit code names the cause of the last failure: 2 no network,
3 usage limit, 1 any other error (scripts/weekly_fable.sh reports it).

Fable is a closed model: its readings are shown with that label
(readings/readers.json) and vote in the best reading (scripts/joint_reading.py
--out beste), never alone as a source of a published text.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "claude-fable-5-2"
READER = "claude-fable-5-2"
OUT = ROOT / "readings" / f"{READER}.jsonl"
OUT_K = ROOT / "readings" / f"{READER}-korrektur.jsonl"
# every Claude reading: a page in any of them is not read again, by any model
DONE = [OUT, OUT_K, ROOT / "readings" / "claude-opus-5-5-korrektur.jsonl",
        ROOT / "readings" / "claude-opus-5-6-korrektur.jsonl"]
EFFORT = "low"
PROMPT = (ROOT / "prompts" / "turmbuecher_page_v1.md").read_text(encoding="utf-8").strip()
PROMPT_K = (ROOT / "prompts" / "turmbuecher_korrektur_v1.md").read_text(encoding="utf-8").strip()
IIIF = "https://files.transkribus.eu/iiif/2/"
LOCAL = ROOT / "_ingest" / "pages"
SIDE = 3000
SHORT = 0.7
MAX_FAILS = 3
EXIT = {"network": 2, "usage limit": 3, "claude error": 1}
NETWORK = ("can't reach", "enotfound", "econnrefused", "econnreset", "etimedout",
           "network", "dns", "socket hang up", "fetch failed")
USAGE = ("usage limit", "rate limit", "limit reached", "limit will reset", "429", "overloaded")
last_cause = ["claude error"]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def cause(message: str) -> str:
    """Why a call failed: network, usage limit or claude error."""
    m = message.lower()
    if any(w in m for w in NETWORK):
        return "network"
    if any(w in m for w in USAGE):
        return "usage limit"
    return "claude error"
TAIL_K = ("Read it with the Read tool, then answer with the corrected text only, "
          "nothing before or after it.")
TAIL = ("Read it with the Read tool, then answer with the transcription only, "
        "nothing before or after it.")
TAIL_HALVES = ("Read both with the Read tool. Transcribe the whole page once, top to bottom; "
               "write the lines that appear in both images only once. Answer with the "
               "transcription only, nothing before or after it.")


def fetch(key: str, tk: str, dest: Path) -> None:
    local = LOCAL / f"{key}.jpg"
    if local.exists():
        shutil.copyfile(local, dest)
        return
    for attempt in range(4):
        try:
            data = urllib.request.urlopen(f"{IIIF}{tk}/full/!{SIDE},{SIDE}/0/default.jpg",
                                          timeout=120).read()
            if data[:2] == b"\xff\xd8":
                dest.write_bytes(data)
                return
        except Exception:  # noqa: BLE001
            pass
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"image {tk} not available")


def halves(src: Path, a: Path, b: Path) -> None:
    from PIL import Image

    im = Image.open(src)
    w, h = im.size
    if w > h:                       # a double page: left and right
        im.crop((0, 0, int(w * .53), h)).save(a, quality=92)
        im.crop((int(w * .47), 0, w, h)).save(b, quality=92)
    else:
        im.crop((0, 0, w, int(h * .53))).save(a, quality=92)
        im.crop((0, int(h * .47), w, h)).save(b, quality=92)


def ask(message: str, cwd: Path) -> str | None:
    """Fable's transcription, or None when the call failed or another model answered."""
    p = subprocess.run(
        ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--allowedTools", "Read",
         "--system-prompt", "You transcribe historical manuscript pages.", "--output-format", "json"],
        input=message, capture_output=True, text=True, timeout=1200, cwd=cwd)
    try:
        d = json.loads(p.stdout)
    except ValueError:
        last_cause[0] = cause(p.stderr + p.stdout)
        print(f"    no JSON from claude ({last_cause[0]}): {(p.stderr or p.stdout)[:200]}", file=sys.stderr)
        return None
    if d.get("is_error") or list(d.get("modelUsage", {})) != [MODEL]:
        last_cause[0] = cause(str(d.get("result") or "") + str(d.get("terminal_reason") or ""))
        print(f"    failed ({last_cause[0]}): {d.get('terminal_reason')} {list(d.get('modelUsage', {}))} "
              f"{(d.get('result') or '')[:160]}", file=sys.stderr)
        return None
    return (d.get("result") or "").strip()


def main() -> int:
    global MODEL, EFFORT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--keys", type=Path, help="read only these pages")
    ap.add_argument("--image-only", action="store_true", help="read from the image alone (as up to 21.12.2026)")
    ap.add_argument("--model", default=MODEL, help="the Claude model (default %(default)s)")
    ap.add_argument("--effort", default=EFFORT)
    ap.add_argument("--reread", action="store_true", help="with --keys: read these pages again (see above)")
    args = ap.parse_args()
    if args.reread and (not args.keys or args.image_only):
        ap.error("--reread needs --keys and is not for --image-only")
    MODEL, EFFORT = args.model, args.effort
    if args.image_only and MODEL != READER:
        ap.error("--image-only is Fable's old mode only")
    out = OUT if args.image_only else ROOT / "readings" / f"{MODEL}-korrektur.jsonl"

    with (ROOT / "readings" / "pages.tsv").open(encoding="utf-8") as fh:
        pages = [p for p in csv.DictReader(fh, delimiter="\t")]
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt = {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    done = {json.loads(x)["key"] for f in DONE if f.exists()
            for x in f.read_text(encoding="utf-8").splitlines()}
    if args.reread:                 # only the pages this model has already corrected in full
        own = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
        done = {r["key"] for r in own if not r.get("short")}
    sys.path.insert(0, str(ROOT / "scripts"))
    import joint_reading as jr
    others = {} if args.image_only else {r: jr.load(r) for r in jr.DEFAULT_READERS}
    backbone = {}
    for line in (ROOT / "readings" / "transkribus-bestand.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        backbone[r["key"]] = r.get("text") or ""
    todo = [p for p in pages if p["status"] != "GT" and p["key"] not in gt and p["key"] not in done]
    if args.keys:
        wanted = set(args.keys.read_text(encoding="utf-8").split())
        todo = [p for p in todo if p["key"] in wanted]
    total = len([p for p in pages if p["status"] != "GT" and p["key"] not in gt])
    todo = todo[:args.limit]
    print(f"{len(done)} of {total} pages without Ground Truth read so far; reading {len(todo)}", flush=True)
    if not todo:
        return 0

    lock = threading.Lock()
    state = {"fails": 0, "ok": 0, "halves": 0}
    work = Path(tempfile.mkdtemp(prefix="fable-"))

    def korrektur(key: str, img: Path) -> None:
        """Fable corrects the working text of the page against the image."""
        tpl, tpl_by = backbone.get(key, "").strip(), "transkribus-bestand"
        if not tpl:
            tpl_by = next((r for r in jr.DEFAULT_READERS if key in others[r]), "")
            tpl = others[tpl_by][key] if tpl_by else ""
        tpl = "\n".join(x.rstrip() for x in tpl.splitlines() if x.strip())
        hints = {r: others[r][key] for r in jr.DEFAULT_READERS if r != tpl_by and key in others[r]}
        msg = (PROMPT + "\n\n" + PROMPT_K + f"\n\nThe page image is the file {img.name} in the current "
               "directory. " + TAIL_K + "\n\n=== Working text ===\n" + (tpl or "(none)"))
        for i, (r, t) in enumerate(hints.items(), 1):
            msg += f"\n\n=== Other reading {i} ===\n" + t
        text = ask(msg, work)
        img.unlink(missing_ok=True)
        with lock:
            if text is None:
                state["fails"] += 1
                return
            state["fails"] = 0
            state["ok"] += 1
            n_in = len(tpl.splitlines())
            n_out = len([x for x in text.splitlines() if x.strip()])
            short = bool(tpl) and len("".join(text.split())) < SHORT * len("".join(tpl.split()))
            rec = {"key": key, "text": text, "model": MODEL, "via": "claude-code (Max plan)",
                   "prompt": f"turmbuecher_page_v1.md@{digest(PROMPT)}+turmbuecher_korrektur_v1.md@{digest(PROMPT_K)}",
                   "template": tpl_by or None, "hints": sorted(hints), "lines_in": n_in, "lines_out": n_out,
                   "short": short, "read_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {key}: {len(text)} chars, lines {n_in}→{n_out}{' SHORT' if short else ''} "
                  f"[{state['ok']}/{len(todo)}]", flush=True)

    def one(p: dict) -> None:
        with lock:
            if state["fails"] >= MAX_FAILS:
                return
        key = p["key"]
        img = work / f"{key}.jpg"
        try:
            fetch(key, p["tk"], img)
        except RuntimeError as exc:
            print(f"  {key}: {exc}", file=sys.stderr)
            return
        if not args.image_only:
            korrektur(key, img)
            return
        text = ask(PROMPT + f"\n\nThe page image is the file {img.name} in the current directory. " + TAIL, work)
        used_halves = False
        ref = len("".join(backbone.get(key, "").split()))
        if text is not None and ref and len("".join(text.split())) < SHORT * ref:
            a, b = work / f"{key}_a.jpg", work / f"{key}_b.jpg"
            halves(img, a, b)
            again = ask(PROMPT + f"\n\nThe page is given as two image files that overlap by a few lines: "
                        f"{a.name} (upper or left part) and {b.name} (lower or right part). " + TAIL_HALVES, work)
            if again is not None and len(again) > len(text):
                text, used_halves = again, True
        for f in work.glob(f"{key}*.jpg"):
            f.unlink()
        with lock:
            if text is None:
                state["fails"] += 1
                return
            state["fails"] = 0
            state["ok"] += 1
            state["halves"] += used_halves
            rec = {"key": key, "text": text, "model": MODEL, "via": "claude-code (Max plan)",
                   "prompt": "turmbuecher_page_v1.md@0c0379f4", "halves": used_halves,
                   "read_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {key}: {len(text)} chars{' (halves)' if used_halves else ''} "
                  f"[{state['ok']}/{len(todo)}]", flush=True)

    with ThreadPoolExecutor(args.parallel) as pool:
        list(pool.map(one, todo))
    print(f"read {state['ok']} pages ({state['halves']} from halves); "
          f"{len(done) + state['ok']} of {total} done (all Claude models)", flush=True)
    if state["fails"] >= MAX_FAILS:
        print(f"stopped after {MAX_FAILS} failures in a row ({last_cause[0]}) — the next run continues",
              file=sys.stderr)
        return EXIT[last_cause[0]]
    return 0


if __name__ == "__main__":
    sys.exit(main())
