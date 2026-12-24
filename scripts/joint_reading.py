"""The joint reading: the independent readings of a page combined into one.

    python scripts/joint_reading.py [--readers a,b,c] [--out joint] [--require reader]

The **best reading** is the same rule with Claude Fable 5.2 as one more vote,
written only for the pages Fable has read (scripts/read_fable.py):

    python scripts/joint_reading.py --readers +claude-fable-5-2 \
        --out beste --require claude-fable-5-2

On the 100 Ground-Truth test pages Fable as a vote took the joint reading from
13.9 % to 13.4 % CER (normalised, 01.12.2026); as backbone it gave 13.7 %.

Since 22.12.2026 Fable corrects the working text with the other readings in
view (scripts/read_fable.py). Such a correction is not an independent reading:
it is taken over as the best reading of its page, without a vote:

    python scripts/joint_reading.py --readers +claude-fable-5-2 \
        --take claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur --out beste \
        --require claude-fable-5-2,claude-fable-5-2-korrektur,claude-opus-5-5-korrektur,claude-opus-5-6-korrektur

No reading is measured against ground truth here (that is not this project's
aim), so no reader gets a learned weight. The rule is plain and can be checked
by eye in the viewer:

* The **backbone** of a page is the text that stands in Transkribus
  (``transkribus-bestand``): it carries the line breaks the image is linked to.
  Where a page has no such text, the backbone is the first reader in
  ``--readers`` that has read the page.
* No page is taken over unchanged: until 1 July 2027 the Ground Truth is not
  published, and the backbone of a Ground-Truth page is its machine (HTR)
  version (``readings/vorbehalt.tsv``), voted on like any other.
* Elsewhere a word of the backbone is replaced only where **at least two other
  readers agree on the same different word** at that place. Only one-to-one
  word substitutions are voted on; insertions, deletions and line breaks stay
  as the backbone has them. One other reader alone never changes anything.

A reading that was cut off at the token limit or runs in a loop (one line, or
a handful of words, over and over) takes no part: not as backbone, not as vote.

Only pages where something was combined are written (two or more other
readers, or no Transkribus text): elsewhere the joint reading would be the
Transkribus text under another name.

**Reading corrections** (``taxonomy/lesekorrekturen.tsv``): misreadings that recur
and were checked by hand on the images, such as the Marzili (the place of the
tower) read as «Marckzili» or «Marhil», are corrected in every page written here,
also in a page taken over with ``--take``; each correction is one of the page's
``changes``, by ``manuell``. The readers' own files stay as the models read them.

Writes ``readings/joint.jsonl``: ``key``, ``text``, ``backbone``, ``readers``
(who else had read the page) and ``changes`` (line, from, to, by).
The method is the St. Gallen Missives' weighted backbone
(DHBern/sg-missiven-data, scripts/joint_reading.py) with equal weights.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKBONE = "transkribus-bestand"
# the first reader a page has is its backbone where Transkribus has no text: the
# Turmbücher TrOCR on the Transkribus lines, so that its lines link to the image
DEFAULT_READERS = ["trocr-towerbooks-tklines", "qwen3.5-4b-german-kurrent-xvi-xix-page-v1",
                   "olmocr2-7b-german-kurrent-xvi-xix-blb-page-px4m-native-v1", "trocr-kurrent-xvi-xvii-tklines"]
CORRECTED: set[str] = set()   # Ground Truth withheld until 1.7.2027 (scripts/vorbehalt.py)
TOKEN = re.compile(r"\S+")


def looping(text: str) -> bool:
    """A reading caught in a loop: few distinct words, or one line over and over
    (page models do this on blank or register pages, until the token limit)."""
    toks = text.split()
    if len(toks) < 30:
        return False
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    top = max(Counter(lines).values(), default=0)
    return len(set(toks)) / len(toks) < 0.25 or top >= max(8, len(lines) * 0.3)


def load(reader: str) -> dict[str, str]:
    """A reader's pages; truncated and looping readings are left out, as backbone
    and as vote."""
    path = ROOT / "readings" / f"{reader}.jsonl"
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        r = json.loads(line)
        text = "\n".join(x.rstrip() for x in (r.get("text") or "").splitlines() if x.strip())
        if text and not r.get("truncated") and (reader == BACKBONE or not looping(text)):
            out[r["key"]] = text
    return out


FIXES = [(re.compile(r["muster"]), r["ersatz"]) for r in csv.DictReader(
    (ROOT / "taxonomy" / "lesekorrekturen.tsv").open(encoding="utf-8"), delimiter="\t")]


def fix(text: str) -> tuple[str, list[dict]]:
    """The hand-checked reading corrections, and the list of them."""
    lines, changes = text.split("\n"), []
    for li, line in enumerate(lines):
        for rx, rep in FIXES:
            for m in rx.finditer(line):
                changes.append({"line": li, "from": m.group(), "to": m.expand(rep), "by": ["manuell"]})
            line = rx.sub(rep, line)
        lines[li] = line
    return "\n".join(lines), changes


def norm_tok(t: str) -> str:
    return re.sub(r"[^\w]", "", t.lower())


def combine(backbone: str, others: dict[str, str], need: int = 2) -> tuple[str, list[dict]]:
    """The backbone with every word replaced that ``need`` other readers agree
    to read differently, and the list of those changes."""
    lines = backbone.split("\n")
    btoks = [(li, m) for li, line in enumerate(lines) for m in TOKEN.finditer(line)]
    bnorm = [norm_tok(m.group()) for _, m in btoks]
    votes: list[dict[str, list[str]]] = [defaultdict(list) for _ in btoks]
    for reader, text in others.items():
        otoks = TOKEN.findall(text)
        onorm = [norm_tok(t) for t in otoks]
        sm = difflib.SequenceMatcher(None, bnorm, onorm, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal" or (tag == "replace" and (i2 - i1) == (j2 - j1)):
                for k in range(i2 - i1):
                    votes[i1 + k][otoks[j1 + k]].append(reader)
    changes, new_tokens = [], []
    for idx, (li, m) in enumerate(btoks):
        mine = m.group()
        by_norm: dict[str, set[str]] = defaultdict(set)
        forms: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for tok, readers in votes[idx].items():
            n = norm_tok(tok)
            by_norm[n].update(readers)
            forms[n][tok] += len(readers)
        best = max(by_norm, key=lambda n: len(by_norm[n]), default="")
        if best and best != norm_tok(mine) and len(by_norm[best]) >= need:
            pick = max(forms[best], key=forms[best].get)
            lead, trail = re.match(r"^\W*", mine).group(), re.search(r"\W*$", mine).group()
            new = lead + (re.sub(r"^\W+|\W+$", "", pick) or pick) + trail
            changes.append({"line": li, "from": mine, "to": new, "by": sorted(by_norm[best])})
            new_tokens.append((li, m, new))
        else:
            new_tokens.append((li, m, mine))
    out_lines = []
    for li, line in enumerate(lines):
        pieces, pos = [], 0
        for l2, m, new in new_tokens:
            if l2 == li:
                pieces += [line[pos:m.start()], new]
                pos = m.end()
        pieces.append(line[pos:])
        out_lines.append("".join(pieces))
    return "\n".join(out_lines), changes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--readers", default=",".join(DEFAULT_READERS))
    ap.add_argument("--out", default="joint", help="readings/<out>.jsonl")
    ap.add_argument("--require", default="", help="only pages one of these readers has read (a,b)")
    ap.add_argument("--take", default="", help="readers (comma list, first wins) whose text is taken over where they have read the page")
    args = ap.parse_args()
    require = {r for r in args.require.split(",") if r}
    take, tried = {}, set()
    for name in reversed([t for t in args.take.split(",") if t]):
        path = ROOT / "readings" / f"{name}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
            r = json.loads(line)
            tried.add(r["key"])
            text = "\n".join(x.rstrip() for x in (r.get("text") or "").splitlines() if x.strip())
            if text and not r.get("short") and not looping(text):
                take[r["key"]] = (text, r.get("template"), name)
    with (ROOT / "readings" / "pages.tsv").open(encoding="utf-8") as fh:
        pages = list(csv.DictReader(fh, delimiter="\t"))
    back = load(BACKBONE)
    names = args.readers.split(",")
    if args.readers.startswith("+"):          # "+x,y": the default readers and x, y
        names = DEFAULT_READERS + [n.lstrip("+") for n in names]
    readers = {r: load(r) for r in names if r}
    readers = {r: p for r, p in readers.items() if p}
    print(f"voting readers: {', '.join(f'{r} ({len(p)} pages)' for r, p in readers.items()) or 'none'}")
    out, stats = [], defaultdict(int)
    for p in pages:
        key = p["key"]
        have = {r: pg[key] for r, pg in readers.items() if key in pg}
        if key in take:
            text, tpl, by = take[key]
            text, fixed = fix(text)
            stats["corrected by hand"] += len(fixed)
            out.append({"key": key, "text": text, "backbone": by, "template": tpl,
                        "readers": sorted(have), "changes": fixed})
            stats[f"taken over from {by}"] += 1
            continue
        if key in tried:                      # corrected, but blank or too short: no best reading, rather than an invented one
            stats["blank or too short"] += 1
            continue
        if require and not require & set(have):
            continue
        if key in back:
            bb, text = BACKBONE, back[key]
        elif have:
            bb = next(iter(have))
            text = have.pop(bb)
        else:
            continue
        if p["status"] in CORRECTED and bb == BACKBONE:
            joint, changes = text, []
            stats["taken over (ground truth)"] += 1
        elif len(have) >= 2:
            joint, changes = combine(text, have)
            stats["voted"] += 1
        else:
            joint, changes = text, []
            stats["backbone alone (fewer than two other readers)"] += 1
        if bb == BACKBONE and len(have) < 2:
            continue        # nothing was combined: the page has its Transkribus text, shown as such
        joint, fixed = fix(joint)
        changes += fixed
        stats["corrected by hand"] += len(fixed)
        stats["words changed"] += len(changes)
        if bb != BACKBONE:
            stats["without Transkribus text"] += 1
        out.append({"key": key, "text": joint, "backbone": bb, "readers": sorted(have), "changes": changes})
    path = ROOT / "readings" / f"{args.out}.jsonl"
    tmp = path.with_suffix(".part")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    tmp.replace(path)
    print(f"{len(out)} pages; " + "; ".join(f"{k}: {v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
