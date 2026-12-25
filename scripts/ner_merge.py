"""Opus and our own tagger brought together → entities/beste.jsonl and entities/joint.jsonl.

    python scripts/ner_merge.py cases     # what the two disagree on → _ingest/ner/cases.jsonl
    python scripts/ner_merge.py ask       # second look by Opus 5.6, with the lines around → ner/zweiter_blick.jsonl
    python scripts/ner_merge.py build     # → entities/*.jsonl

On pages with a best reading Opus (ner/opus.jsonl) is the basis. ``by`` says who found a name:
``beide`` (same words, same class), ``opus`` (the tagger has nothing there or cuts or
classes it otherwise), ``tagger`` (only the tagger, confirmed in the second look).
The second look is asked where only the tagger has a name (score ≥ MIN) and where the classes
differ. Pages with Ground Truth are never sent to Claude: there the tagger alone marks
the published joint reading (``by``: tagger, no second look).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dittlingerturm
from ner_repair import repair

ROOT = Path(__file__).resolve().parent.parent
CASES, SECOND = ROOT / "_ingest" / "ner" / "cases.jsonl", ROOT / "ner" / "zweiter_blick.jsonl"
MIN = 0.8
TYPE = {"PER": "per", "LOC": "place", "ORG": "org", "DATE": "date"}
# «Mannenkefi», «Frauenkefi»: the men's and the women's prison, not a place (Tobias Hodel, 24.12.2026).
# A bare «keffi» is just the prison too; the Käfigturm stays where the text names the tower.
PRISON_NORM = re.compile(r"(?:frauen- und )?(?:mann?en|männer|frauw?en|frouwen|weiber|wyber)[\s-]*(?:k[eä]f\w*|gefängnis\w*)", re.I)
PRISON_TEXT = re.compile(r"(?:m[ae]r?n+(?:e?n*|s)|fr[oaů]?[uüůw]*w?e?n+|w[iyÿ]+ber)kh?[eäü][fv]+(?:[iyÿjt]|ien|in)?", re.I)
BARE_TEXT = re.compile(r"kh?[eä][fb]+(?:[iyÿj]|ien|in|en)?", re.I)
PROMPT = """Berner Turmbücher (court records, 1545-1799, Early New High German; the text has reading errors).
For each numbered passage decide what the words in [[ ]] are in this context:
PER (a person's given name, family name or byname; not a bare office, trade or kinship word, not God), LOC (a named settlement, region, river, alp, tower or house), ORG (a named monastery, court, council or corporation), NONE (none of these, or the words are only part of a common phrase).
Answer one line per passage: number<tab>class<tab>normalised form (modern spelling; empty for NONE or if unsure). No other text."""


def jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.open(encoding="utf-8")] if p.exists() else []


def digest(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()[:12]


def readings() -> tuple[dict[str, str], dict[str, str]]:
    best = {r["key"]: r["text"] for r in jsonl(ROOT / "readings" / "beste.jsonl")}
    joint = {r["key"]: r["text"] for r in jsonl(ROOT / "readings" / "joint.jsonl")}
    return best, {k: t for k, t in joint.items() if k not in best}


def spans(rec: dict | None, text: str) -> list[dict]:
    """Entities with character offsets in the page text, in order, without overlaps (the longer wins)."""
    if not rec or rec["digest"] != digest(text):
        return []
    at = [0]
    for x in text.split("\n"):
        at.append(at[-1] + len(x) + 1)
    es = [{"start": at[e["a"][0]] + e["a"][1], "end": at[e["b"][0]] + e["b"][1], "t": e["t"], "n": e.get("n", ""), "s": e.get("s")}
          for e in rec["entities"]]
    out: list[dict] = []
    for e in sorted(es, key=lambda e: e["start"] - e["end"]):
        if e["end"] > e["start"] and all(e["end"] <= o["start"] or o["end"] <= e["start"] for o in out):
            out.append(e)
    return sorted(out, key=lambda e: e["start"])


def words(text: str, e: dict) -> str:
    """The words of a name, without line breaks and marks around it: 'Lang¬\\nnouw' = 'Langnouw'."""
    return re.sub(r"[\W_]+", "", text[e["start"]:e["end"]]).lower()


def prison(e: dict, text: str) -> bool:
    w, n = words(text, e), (e["n"] or "").strip()
    bare = BARE_TEXT.fullmatch(w) or (n in ("Käfigturm", "Käfig", "Kefi") and not re.search(r"t[hu]+r|schnegg", w))
    return e["t"] == "LOC" and bool(PRISON_NORM.fullmatch(n) or PRISON_TEXT.fullmatch(w) or bare)


def load() -> tuple[dict, dict, dict, dict]:
    best, joint = readings()
    opus, n = {}, [0, 0]
    for r in jsonl(ROOT / "ner" / "opus.jsonl"):
        if r["key"] in best and r["digest"] == digest(best[r["key"]]):
            r, got, left = repair(r, best[r["key"]])
            k = (r["key"], r["digest"])          # asked twice (ner_opus.py --keys): the fuller answer counts
            if k not in opus or len(r["entities"]) >= len(opus[k]["entities"]):
                opus[k] = r
            n = [n[0] + got, n[1] + left]
    print(f"not found at first: {sum(n)}, of these found by scripts/ner_repair.py {n[0]}, left out {n[1]}")
    flair = {(r["key"], r["digest"]): r for r in jsonl(ROOT / "ner" / "flair.jsonl")}
    return best, joint, opus, flair


def ident(key: str, e: dict, text: str) -> str:
    return f"{key}:{digest(text)}:{e['start']}-{e['end']}"


def cases() -> list[dict]:
    best, _, opus, flair = load()
    out = []
    for key, text in best.items():
        o, f = (spans(d.get((key, digest(text))), text) for d in (opus, flair))
        if (key, digest(text)) not in opus:
            continue
        for x in f:
            ov = [y for y in o if x["start"] < y["end"] and y["start"] < x["end"]]
            if (not ov and x["s"] >= MIN) or (len(ov) == 1 and ov[0]["t"] not in (x["t"], "DATE")):
                e = ov[0] if ov else x
                a, b = max(0, text.rfind("\n", 0, max(0, e["start"] - 90)) + 1), text.find("\n", e["end"] + 70)
                b = len(text) if b < 0 else b
                out.append({"id": ident(key, e, text), "tagger": x["t"], "opus": ov[0]["t"] if ov else None,
                            "text": (text[a:e["start"]] + "[[" + text[e["start"]:e["end"]] + "]]" + text[e["end"]:b]).replace("\n", " / ")})
    seen: dict[str, dict] = {c["id"]: c for c in out}
    CASES.parent.mkdir(parents=True, exist_ok=True)
    CASES.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in seen.values()), encoding="utf-8")
    print(len(seen), "cases:", dict(Counter("class differs" if c["opus"] else "tagger only" for c in seen.values())))
    return list(seen.values())


def ask(parallel: int, limit: int) -> None:
    done = {r["id"] for r in jsonl(SECOND)}
    todo = [c for c in jsonl(CASES) if c["id"] not in done][: limit or None]
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt = {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    assert not any(c["id"].split(":")[0] in gt for c in todo)
    lock, st = threading.Lock(), Counter()

    def work(batch: list[dict]) -> None:
        msg = PROMPT + "\n\n" + "\n".join(f"{i} {c['text']}" for i, c in enumerate(batch, 1))
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run(["claude", "-p", "--model", "claude-opus-5-6", "--effort", "low", "--tools", "", "--strict-mcp-config",
                                    "--disable-slash-commands", "--setting-sources", "", "--system-prompt",
                                    "You annotate named entities in historical court records.", "--output-format", "json"],
                                   input=msg, capture_output=True, text=True, cwd=tmp, timeout=600)
                d = json.loads(r.stdout)
                assert not d.get("is_error")
            except Exception as e:  # noqa: BLE001
                st["failed"] += 1
                print("  FAILED", repr(e)[:120], flush=True)
                return
        with lock, SECOND.open("a", encoding="utf-8") as fh:
            st["usd*100"] += round(100 * d["total_cost_usd"])
            for x in d["result"].splitlines():
                w = x.split("\t")
                if len(w) >= 2 and w[0].strip().isdigit() and 1 <= int(w[0]) <= len(batch) and w[1].strip() in ("PER", "LOC", "ORG", "NONE"):
                    c = batch[int(w[0]) - 1]
                    fh.write(json.dumps({"id": c["id"], "tagger": c["tagger"], "opus": c["opus"], "t": w[1].strip(),
                                         "n": w[2].strip() if len(w) > 2 else ""}, ensure_ascii=False) + "\n")
                    st["answered"] += 1

    with ThreadPoolExecutor(parallel) as ex:
        list(ex.map(work, [todo[i:i + 120] for i in range(0, len(todo), 120)]))
    print(len(todo), "asked", dict(st))


def build() -> None:
    best, joint, opus, flair = load()
    second = {r["id"]: r for r in jsonl(SECOND)}
    st, by = Counter(), Counter()
    for name, texts in (("beste", best), ("joint", joint)):
        rows = []
        for key, text in texts.items():
            k = (key, digest(text))
            f = spans(flair.get(k), text)
            if name == "beste":
                if k not in opus:
                    st["page without Opus"] += 1
                    continue
                ents = []
                for e in spans(opus[k], text):
                    v = second.get(ident(key, e, text))
                    if v and v["t"] not in ("NONE", e["t"]):
                        st[f"second look: {e['t']}→{v['t']}"] += 1
                        e = {**e, "t": v["t"], "n": v["n"] or e["n"]}
                    e["by"] = "beide" if any(x["t"] == e["t"] and words(text, x) == words(text, e) and x["start"] < e["end"]
                                             and e["start"] < x["end"] for x in f) else "opus"
                    ents.append(e)
                for e in f:
                    v = second.get(ident(key, e, text))
                    if v and v["opus"] is None and v["t"] != "NONE" and all(e["end"] <= o["start"] or o["end"] <= e["start"] for o in ents):
                        ents.append({**e, "t": v["t"], "n": v["n"], "by": "tagger"})
                ents.sort(key=lambda e: e["start"])
            else:
                ents = [{**e, "by": "tagger"} for e in f]
            st["men's or women's prison, not a place"] += sum(prison(e, text) for e in ents)
            ents = [e for e in ents if not prison(e, text)]
            ents = [{**e, "n": dittlingerturm.NAME} if e["t"] == "LOC" and dittlingerturm.on_page(words(text, e), e["n"] or "") else e
                    for e in ents]
            rows.append({"key": key, "entities": [
                {"start": e["start"], "end": e["end"], "type": TYPE[e["t"]], "text": text[e["start"]:e["end"]],
                 **({"norm": e["n"]} if e["n"] else {}), "by": e["by"]} for e in ents]})
            by.update((name, e["by"], TYPE[e["t"]]) for e in ents)
        path = ROOT / "entities" / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
        print(f"{path.name}: {len(rows)} pages, {sum(len(r['entities']) for r in rows)} names")
    for k, v in sorted(by.items()):
        print("  ", *k, v)
    print(dict(st))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["cases", "ask", "build"])
    ap.add_argument("--parallel", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"cases": cases, "ask": lambda: ask(a.parallel, a.limit), "build": build}[a.step]()
