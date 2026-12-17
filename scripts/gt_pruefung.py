"""Which pages marked as Ground Truth really carry a hand-corrected text.

    python scripts/gt_pruefung.py [--src _ingest/vorbehalt]

Found on 17.12.2026: most pages that Transkribus marks as GT somewhere are the
unchanged output of a recognition model. Nearly all of them are marked only
through one training set of collection 89729 («TRAINING_VALIDATION_SET_test»,
1,239 pages). The mark alone is therefore no evidence. This script compares the
text with every recognition run of the same image, in all four collections.

Distance = share of characters that differ, lines matched without regard to their
order, capitals and punctuation ignored. A recognition run = a version with the
name of a recognition model, not GT, outside the training sets.

Per marked page (column ``befund`` of ``ground-truth/pruefung.tsv``):

* ``echt``       marked GT/DONE/FINAL in 187323 and at least 1 % away from every
                 run; or marked elsewhere and at least 3 % away. ``fassung`` names
                 the collection whose GT version is the text (empty = the text of
                 187323 is already it);
* ``modelllauf`` the marked text is a recognition run or nearly one;
* ``ohne text``  no marked version has text;

and, for pages NOT marked, ``korrigiert``: the latest text in 187323 is at least
3 % away from every run. Somebody worked on it, but nobody called it finished; it
is withheld like Ground Truth (``scripts/vorbehalt.py``) and not counted as such.

Inputs in ``--src`` (fetched on tei, not in git, no user names): ``survey3.jsonl``
(every page of the four collections with all its versions) and
``versions_text.jsonl`` (the text lines of those versions, by URL). Also writes
``--src``/gt_fassungen.jsonl (key, url, lines): the text of the GT version where it
is not the text of 187323, for ``scripts/personen.py`` (withheld, not in git).
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import sys
from multiprocessing import Pool
from pathlib import Path

from rapidfuzz.distance import Levenshtein

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import vorbehalt as V  # noqa: E402

NO_RUN = re.compile(r"Synced|_LA|Transkribus LA|P2PaLA|TranskribusLite|App_")     # layout tools and imports
MIN_FLOW, MIN_ELSEWHERE = 0.01, 0.03
# marked and edited, but read by eye (17.12.2026) and still unreadable: not a transcription
BY_EYE = {"B_IX_466_p0002", "B_IX_466_p0003"}

PAGES: dict[str, list[dict]] = collections.defaultdict(list)
TEXT: dict[str, tuple[str, ...]] = {}
LINES: dict[str, list[str]] = {}


def bag(lines) -> tuple[str, ...]:
    return tuple(sorted(x for x in (re.sub(r"[^\w]", "", l.lower()) for l in lines) if x))


def distance(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    ca, cb = collections.Counter(a), collections.Counter(b)
    ra, rb = sorted((ca - cb).elements()), sorted((cb - ca).elements())
    total = 0
    for x in ra:
        if not rb:
            total += len(x)
            continue
        j = min(range(len(rb)), key=lambda j: Levenshtein.distance(x, rb[j]))
        d = Levenshtein.distance(x, rb[j])
        if d < max(len(x), len(rb[j])):
            total += d
            rb.pop(j)
        else:
            total += len(x)
    return min(1.0, (total + sum(map(len, rb))) / max(sum(map(len, a)), sum(map(len, b)), 1))


def check(job: tuple[str, str, bool]) -> dict | None:
    key, tk, marked = job
    runs, gt = set(), []
    flow = False
    for r in PAGES[tk]:
        training = r["doc"].startswith("TRAINING")
        if r["col"] == "187323" and r["versions"] and r["versions"][0]["status"] in V.GT:
            flow = True
        for v in r["versions"]:
            t = TEXT.get(v["url"])
            if not t:
                continue
            if v["status"] in V.GT:
                gt.append((not training, v["ts"] or 0, r["col"], v["url"], t))
            elif v["tool"] and not NO_RUN.search(v["tool"]) and not training:
                runs.add(t)
    own = bag(V.text_of(ROOT / "_ingest" / "pagexml" / f"{key}.xml").split("\n"))
    near = lambda t: min((distance(t, u) for u in runs), default=1.0)     # noqa: E731
    row = {"key": key, "befund": "", "abstand": "", "fassung": "", "url": ""}
    if not marked:
        d = near(own) if own else 0
        return {**row, "befund": "korrigiert", "abstand": f"{d:.3f}"} if d >= MIN_ELSEWHERE else None
    if flow:
        d = near(own)
        return {**row, "befund": "echt" if d >= MIN_FLOW else "modelllauf", "abstand": f"{d:.3f}"}
    if not gt:
        return {**row, "befund": "ohne text"}
    _, _, col, url, t = max(gt)                       # a working document before a training set, then the newest
    d = near(t)
    if d < MIN_ELSEWHERE or key in BY_EYE:
        return {**row, "befund": "modelllauf", "abstand": f"{d:.3f}"}
    return {**row, "befund": "echt", "abstand": f"{d:.3f}", **({} if t == own else {"fassung": col, "url": url})}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=ROOT / "_ingest" / "vorbehalt")
    args = ap.parse_args()
    for x in (args.src / "survey3.jsonl").open(encoding="utf-8"):
        r = json.loads(x)
        PAGES[r["tk"]].append(r)
    for x in (args.src / "versions_text.jsonl").open(encoding="utf-8"):
        r = json.loads(x)
        LINES[r["url"]] = r["lines"]
        TEXT[r["url"]] = bag(r["lines"])
    with (ROOT / "readings" / "pages.tsv").open(encoding="utf-8") as fh:
        tk = {r["key"]: r["tk"] for r in csv.DictReader(fh, delimiter="\t")}
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        jobs = [(r["key"], tk[r["key"]], bool(r["gt_in"])) for r in csv.DictReader(fh, delimiter="\t")
                if r["gt_in"] or r["text"] in ("htr", "keiner")]
    with Pool(6) as pool:           # fork: the workers share PAGES and TEXT
        rows = [r for r in pool.map(check, jobs, chunksize=20) if r]
    with (ROOT / "ground-truth" / "pruefung.tsv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["key", "befund", "abstand", "fassung"], delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    with (args.src / "gt_fassungen.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            if r["url"]:
                fh.write(json.dumps({"key": r["key"], "url": r["url"], "lines": LINES[r["url"]]}, ensure_ascii=False) + "\n")
    print(collections.Counter(r["befund"] for r in rows), "; other version:", sum(bool(r["url"]) for r in rows))


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.set_start_method("fork")
    main()
