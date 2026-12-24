"""Named entities on the best reading with Claude Opus 5.6 (text only, no image).

    python scripts/ner_opus.py --limit 40      # a sample
    python scripts/ner_opus.py                 # every page whose text has not been tagged yet

About ten consecutive pages go into one ``claude -p`` call without tools, settings or
Claude Code's own instructions. The model names page, line, class, the exact text and a
normalised form; a name counts only where this text stands in that line (or the one next to
it), the rest is kept in ``lost``. Pages with Ground Truth have no best reading and are
never sent (checked again here).

Output ner/opus.jsonl, one line per page and text digest: {"key", "digest", "entities":
[{"t", "a": [line, column], "b": [line, column], "n"}], "lost"}. scripts/ner_merge.py makes
entities/beste.jsonl of it.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ner" / "opus.jsonl"
MODEL = "claude-opus-5-6"
SYS = "You annotate named entities in Bernese court records (Berner Turmbücher, 1545-1799, Early New High German)."
RULE = """Below are pages with numbered lines.
Give all named entities of each page.
Classes: PER (person: given name, family name, byname; without title or office; not a bare office), LOC (settlement, region, river, alp, tower, house name), ORG (monastery, court, council, corporation as an institution), DATE (full or partial date).
One line per entity, tab-separated, no header: page number, line number, class, exact text as in the line (for a name running over a line break: both parts joined with "|"), normalised form (modern spelling of given names and Swiss place names; empty if unsure). List every occurrence, in the order of the text.
For a page without any entity give one line: page number, 0.
No other text."""
CLASSES = {"PER": "PER", "LOC": "LOC", "ORG": "ORG", "DATE": "DATE", "DAT": "DATE"}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def locate(lines: list[str], li: int, parts: list[str], pos: dict) -> tuple[list[int], list[int]] | None:
    for i in (li, li + 1, li - 1):
        if not 0 <= i < len(lines):
            continue
        c = lines[i].find(parts[0], pos.get((i, parts[0]), 0))
        if c < 0:
            continue
        end = c + len(parts[0])
        j = i
        for q in parts[1:]:
            j += 1
            if j >= len(lines) or lines[j].find(q) < 0:
                break
            end = lines[j].find(q) + len(q)
        else:
            pos[(i, parts[0])] = c + 1
            return [i, c], [j, end]
    return None


def parse(answer: str, batch: list[dict]) -> dict[str, dict]:
    ents, lost, seen, pos = defaultdict(list), defaultdict(list), set(), defaultdict(dict)
    for raw in answer.splitlines():
        w = raw.strip("\n").split("\t")
        if not w[0].strip().isdigit() or not 1 <= int(w[0]) <= len(batch):
            continue
        p = batch[int(w[0]) - 1]
        seen.add(p["key"])
        if len(w) < 4 or not w[1].strip().isdigit():
            continue
        t = CLASSES.get(w[2].strip())
        parts = [q.strip() for q in w[3].split("|") if q.strip()]
        hit = locate(p["lines"], int(w[1]) - 1, parts, pos[p["key"]]) if t and parts else None
        if hit:
            ents[p["key"]].append({"t": t, "a": hit[0], "b": hit[1], "n": w[4].strip() if len(w) > 4 else ""})
        else:
            lost[p["key"]].append(w[1:])
    return {p["key"]: {"key": p["key"], "digest": p["digest"], "model": MODEL, "entities": ents[p["key"]],
                       **({"lost": lost[p["key"]]} if lost[p["key"]] else {})}
            for p in batch if p["key"] in seen}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keys", help="file with page keys: ask these again (ner_merge.py takes the fuller answer)")
    ap.add_argument("--per-call", type=int, default=10)
    ap.add_argument("--parallel", type=int, default=8)
    a = ap.parse_args()
    with (ROOT / "readings" / "pages.tsv").open(encoding="utf-8") as fh:
        pages = list(csv.DictReader(fh, delimiter="\t"))
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt = {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    gt |= {p["key"] for p in pages if p["status"] == "GT"}
    best = {(r := json.loads(x))["key"]: r["text"] for x in (ROOT / "readings" / "beste.jsonl").open(encoding="utf-8")}
    assert not gt & set(best), "Ground Truth page in the best reading"
    done = {(r["key"], r["digest"]) for x in (OUT.open(encoding="utf-8") if OUT.exists() else []) for r in [json.loads(x)]}
    todo = [{"key": p["key"], "vol": p["volume"], "lines": best[p["key"]].split("\n"), "digest": digest(best[p["key"]])}
            for p in pages if p["key"] in best]
    if a.keys:
        want = set(Path(a.keys).read_text().split())
        todo = [p for p in todo if p["key"] in want]
    else:
        todo = [p for p in todo if (p["key"], p["digest"]) not in done]
    todo = todo[: a.limit or None]
    batches, cur, size = [], [], 0
    for p in todo:
        n = sum(map(len, p["lines"]))
        if cur and (len(cur) == a.per_call or size + n > 24000 or cur[-1]["vol"] != p["vol"]):
            batches.append(cur)
            cur, size = [], 0
        cur.append(p)
        size += n
    if cur:
        batches.append(cur)
    print(f"{len(todo)} pages in {len(batches)} calls", flush=True)
    lock, st, use, t0 = threading.Lock(), Counter(), Counter(), time.time()

    def work(batch: list[dict]) -> None:
        if st["row"] >= 6:
            return
        msg = RULE + "".join(f"\n\n## Page {i} ({p['vol']})\n" + "\n".join(f"{j} {x}" for j, x in enumerate(p["lines"], 1))
                             for i, p in enumerate(batch, 1))
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run(["claude", "-p", "--model", MODEL, "--effort", "low", "--tools", "", "--strict-mcp-config",
                                    "--disable-slash-commands", "--setting-sources", "", "--system-prompt", SYS,
                                    "--output-format", "json"], input=msg, capture_output=True, text=True, cwd=tmp, timeout=600)
                d = json.loads(r.stdout)
                ok = not d.get("is_error") and set(d["modelUsage"]) == {MODEL}
            except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError) as e:
                d, ok = {"result": repr(e)}, False
        with lock:
            if not ok:
                st["fail"] += 1
                st["row"] += 1
                print("  FAILED", batch[0]["key"], str(d.get("result"))[:200], flush=True)
                return
            st["row"] = 0
            recs = parse(d["result"], batch)
            with OUT.open("a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in recs.values())
            st["pages"] += len(recs)
            st["skipped"] += len(batch) - len(recs)
            st["ents"] += sum(len(x["entities"]) for x in recs.values())
            st["lost"] += sum(len(x.get("lost", [])) for x in recs.values())
            use["out"] += d["usage"]["output_tokens"]
            use["in"] += d["usage"]["input_tokens"] + d["usage"]["cache_creation_input_tokens"]
            use["usd"] += d["total_cost_usd"]
            st["calls"] += 1
            if st["calls"] % 10 == 0 or st["calls"] == len(batches):
                print(f"{time.strftime('%H:%M:%S')} {st['calls']}/{len(batches)} calls, {st['pages']} pages, {st['ents']} names, "
                      f"{st['lost']} lost, {st['skipped']} skipped, in {use['in']} out {use['out']} = {use['usd']:.2f} USD, "
                      f"{time.time() - t0:.0f} s", flush=True)

    with ThreadPoolExecutor(a.parallel) as ex:
        list(ex.map(work, batches))
    print(dict(st), dict(use))
    raise SystemExit(1 if st["fail"] or st["skipped"] else 0)


if __name__ == "__main__":
    main()
