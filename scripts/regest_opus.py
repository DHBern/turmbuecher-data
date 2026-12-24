"""Every regest compared with the best reading and corrected, by Claude Opus 5.6 (text only, no image).

    python scripts/regest_opus.py --sample 48     # a spread-out sample
    python scripts/regest_opus.py                 # every entry whose text has not been compared yet
    python scripts/entries.py build               # takes the answers over

The entries were first described by qwen3.8 from an older, poorer reading (entries/extract.jsonl).
Here the model gets that description and the same lines in the best reading, says what was wrong
and gives the whole description again, in the fields of scripts/entries.py. The cut into entries
stays as it is; ``schnitt`` notes where it looks wrong.

Pages with Ground Truth have no best reading and are never sent. An entry wholly on such pages
keeps its first description; of an entry partly on them the model gets the other pages and the
note that some are missing.

Output entries/revision.jsonl, one line per answer: {"id", "spans", "digest", "model", "partial",
"befund", "korrektur", "schnitt", "x"}; the latest line per entry wins.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from rapidfuzz import fuzz

import entries as E
from ner_entries import window
from ner_opus import digest

ROOT = E.ROOT
OUT = ROOT / "entries" / "revision.jsonl"
MODEL = "claude-opus-5-6"
BEFUND = ("richtig", "ergaenzt", "berichtigt", "falsch")
ROLLEN = ("beschuldigt", "opfer", "zeuge", "amtsperson", "andere")
SYS = """Du erschliesst Einträge aus den Berner Turmbüchern (Verhörprotokolle der Berner Obrigkeit, 16.–18. Jahrhundert, frühneuhochdeutsch).

Zu jedem Eintrag bekommst du ALT, eine frühere Erschliessung, und TEXT, die heute beste Lesung. ALT entstand aus einer viel schlechteren Lesung: Namen, Orte, Vorwürfe, Rollen und Ausgang sind darin oft falsch oder erfunden. Massgebend ist allein TEXT. Vergleiche ALT mit TEXT und erschliesse den Eintrag neu. Übernimm aus ALT nur, was TEXT belegt. Auch TEXT ist maschinell gelesen und kann einzelne Lesefehler enthalten; erfinde nichts. Was nicht im Text steht, bleibt leer (null oder []).

Ausnahme: Steht bei einem Eintrag UNVOLLSTÄNDIG, fehlen Seiten im TEXT (markiert mit [Seite fehlt]). Dann bleiben Angaben aus ALT stehen, die von den fehlenden Seiten stammen können und TEXT nicht widersprechen.

Die Einträge folgen im Band aufeinander. Verweist ein Eintrag zurück («obgemelter», «bemelter Hans», «wie sin eheman») und ist die Person im vorangehenden Eintrag eindeutig, nenne sie mit dem Namen von dort. Sonst fliesst nichts von einem Eintrag in einen anderen.

Antworte mit genau einer Zeile JSON je Eintrag, in der Reihenfolge der Einträge, ohne weiteren Text:
{"nr": Nummer des Eintrags,
 "befund": ALT im Vergleich mit TEXT: "richtig" (nichts Sachliches zu ändern) | "ergaenzt" (nichts falsch, aber Wichtiges fehlte) | "berichtigt" (einzelne Angaben falsch) | "falsch" (Person, Vorwurf oder Hergang im Kern falsch),
 "korrektur": bei "berichtigt" und "falsch": was in ALT falsch war, in einem kurzen Satz, sonst null,
 "schnitt": "ok" | "mehrere" (mehrere nicht zusammengehörige Fälle in einem Eintrag) | "bruchstueck" (Anfang oder Hauptteil des Falls fehlt),
 "art": "verhoer" | "urteil" | "urfehde" | "register" | "anderes",
 "datum_text": Datum des Verhörs oder Urteils, wie es im Text steht, oder null,
 "datum": dasselbe als "JJJJ-MM-TT", "JJJJ-MM" oder "JJJJ", oder null (nur, was dasteht; keine Umrechnung von Festtagen; ohne Jahr im Text null),
 "personen": [[Name in lesbarer, quellennaher Schreibung im Nominativ, Rolle: "beschuldigt" | "opfer" | "zeuge" | "amtsperson" | "andere", Herkunftsort oder null, "m" | "w" | "u", Beruf, Amt oder Stand oder null, Alter in Jahren als Zahl oder null], …] (alle namentlich genannten Menschen, jeder einmal; Ortsnamen, Gott und Teufel nicht; im Namen keine Klammern und keine Zusätze wie «Name unsicher»; bei einem Register leer),
 "delikte": [Kennungen aus der Liste; Vorwürfe gegen die beschuldigte Person, höchstens 4, der wichtigste zuerst; nur, was ihr wirklich vorgeworfen oder von ihr gestanden wird],
 "delikt_woertlich": der wichtigste Vorwurf als wörtliches Zitat aus TEXT, höchstens 15 Wörter, oder null,
 "delikt_vorschlag": nur wenn kein Delikt der Liste passt ("sonstiges"): eine kurze heutige Bezeichnung, sonst null,
 "verfahren": [Kennungen; "peinlich" nur, wenn Folter oder peinliche Befragung genannt ist],
 "sanktionen": [Kennungen; nur Urteil oder Ausgang dieses Falls, keine früheren Strafen und keine blossen Drohungen; "unbekannt", wenn keiner genannt ist],
 "orte": [Orte, an denen etwas geschah oder aus denen Personen stammen, in heutiger Schreibung, wo sie sicher erkennbar ist, sonst wie in der Quelle],
 "regest": zwei bis vier Sätze in heutigem Deutsch (Schweizer Rechtschreibung, ss statt ß): wer, was wird vorgeworfen oder gestanden, Ausgang. Namen wie in "personen". Unsicheres als unsicher kennzeichnen. Das Regest steht für sich: kein Kommentar zu ALT, zu einer «früheren Erschliessung» oder zur Textqualität. Bei einem Register: was es verzeichnet, in einem Satz.,
 "fortsetzung": true, wenn der Eintrag ein früheres Verhör derselben Person fortsetzt, sonst false}

""" + E.EXT_SYSTEM[E.EXT_SYSTEM.index("DELIKTE:"):]


def load() -> list[dict]:
    """The entries to compare: {"id", "volume", "text", "partial", "old", "spans"}."""
    best = {r["key"]: r["text"] for r in E.jsonl(ROOT / "readings" / "beste.jsonl") if r["text"].strip()}
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt = {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    gt |= {p["key"] for p in E.pages() if p["status"] == "GT"}
    assert not gt & set(best), "Ground Truth page in the best reading"
    lines = E.page_lines("transkribus-bestand,joint")
    out = []
    for e in E.jsonl(ROOT / "entries" / "entries.jsonl"):
        if e["kind"] in ("leer", "titel"):
            continue
        parts, partial, open_ = [], False, 0
        for key, a, b in e["spans"]:
            if key in best:
                s, t = window([x for x, _ in lines[key]], best[key], a, b)
                parts.append(best[key][s:t].strip("\n"))
                open_ += len(parts[-1])
            elif key in gt:
                parts.append("[Seite fehlt]")
                partial = True
        if open_ >= 40:
            out.append({"id": e["id"], "volume": e["volume"], "spans": e["spans"], "partial": partial, "old": e,
                        "text": "\n".join(p for p in parts if p)})
    return out


def message(batch: list[dict], docs: dict[str, str]) -> str:
    out = []
    for i, e in enumerate(batch, 1):
        o = e["old"]
        alt = {"regest": o.get("regest") or "", "datum": o.get("datum_text") or "", "delikte": o.get("delikte") or [],
               "sanktionen": o.get("sanktionen") or [],
               "personen": [f"{p['name']} ({p['rolle']}{', ' + p['herkunft'] if p['herkunft'] else ''})" for p in (o.get("personen") or [])[:25]]}
        out.append(f"### EINTRAG {i} (Band {docs[e['volume']]}){' UNVOLLSTÄNDIG' if e['partial'] else ''}\n"
                   f"ALT: {json.dumps(alt, ensure_ascii=False)}\nTEXT:\n{e['text']}")
    return "\n\n".join(out)


def quote(z, text: str) -> str | None:
    """The quotation in the words of the text; None if it does not stand there."""
    z = str(z or "").strip()
    flat = re.sub(r"[¬=-]\n", "", text).replace("\n", " ")
    if not z or re.sub(r"[\W_]+", "", z).lower() in re.sub(r"[\W_]+", "", text).lower():
        return z or None
    m = fuzz.partial_ratio_alignment(z.lower(), flat.lower())
    if not m or m.score < 85 or len(flat.lower()) != len(flat):
        return None
    a, b = m.dest_start, m.dest_end
    a = flat.rfind(" ", 0, a + 1) + 1
    b = b if b >= len(flat) or flat[b - 1] == " " else (flat.find(" ", b) if flat.find(" ", b) > 0 else len(flat))
    return flat[a:b].strip()


META = re.compile(r"\bALT\b|PLACEHOLDER|Lesefehler|frühere[nr]? (?:Erschliessung|Fassung)")


def parse(answer: str, batch: list[dict]) -> list[dict]:
    recs = {}
    for raw in answer.splitlines():
        raw = raw.strip().rstrip(",")
        if not raw.startswith("{"):
            continue
        try:
            x = json.loads(raw)
            e = batch[int(x.pop("nr")) - 1]
        except (ValueError, KeyError, IndexError, TypeError):
            continue
        if x.get("befund") not in BEFUND or not str(x.get("regest") or "").strip() or not isinstance(x.get("personen"), list):
            continue
        x["personen"] = [dict(zip(("name", "rolle", "herkunft", "geschlecht", "beruf", "alter"), p)) for p in x["personen"]
                         if isinstance(p, list) and len(p) >= 4 and p[1] in ROLLEN]
        x["delikt_woertlich"] = quote(x.get("delikt_woertlich"), e["text"])
        if META.search(x["regest"]):            # speaks of the comparison instead of the case: asked again
            continue
        for p in x["personen"]:
            p["name"] = re.sub(r"\s*\([^)]*\)", "", str(p["name"] or "")).strip()
        recs[e["id"]] = {"id": e["id"], "spans": e["spans"], "digest": e["digest"], "model": MODEL, "tax": E.VERSION,
                         "partial": e["partial"], "befund": x.pop("befund"), "korrektur": x.pop("korrektur", None),
                         "schnitt": x.pop("schnitt", None), "x": x}
    return list(recs.values())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--ids", help="file with entry ids: ask these again (the latest answer counts)")
    ap.add_argument("--chars", type=int, default=20000, help="text per call")
    ap.add_argument("--per-call", type=int, default=8)
    ap.add_argument("--parallel", type=int, default=8)
    a = ap.parse_args()
    docs = {p["volume"]: p["doc"] for p in E.pages()}
    todo = load()
    for e in todo:
        e["digest"] = digest(e["text"])
    done = {(r["id"], r["digest"]) for r in E.jsonl(OUT)}
    if a.sample:
        todo = todo[a.sample // 2::max(1, len(todo) // a.sample)][:a.sample]
    if a.ids:
        want = set(open(a.ids, encoding="utf-8").read().split())
        todo = [e for e in todo if e["id"] in want]
    else:
        todo = [e for e in todo if (e["id"], e["digest"]) not in done]
    batches, cur, size = [], [], 0
    for e in todo:
        if cur and (len(cur) == a.per_call or size + len(e["text"]) > a.chars):
            batches.append(cur)
            cur, size = [], 0
        cur.append(e)
        size += len(e["text"])
    if cur:
        batches.append(cur)
    print(f"{len(todo)} entries ({sum(e['partial'] for e in todo)} partly withheld) in {len(batches)} calls", flush=True)
    lock, st, use, t0 = threading.Lock(), Counter(), Counter(), time.time()

    def work(batch: list[dict]) -> None:
        if st["row"] >= 6:
            return
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run(["claude", "-p", "--model", MODEL, "--effort", "low", "--tools", "", "--strict-mcp-config",
                                    "--disable-slash-commands", "--setting-sources", "", "--system-prompt", SYS,
                                    "--output-format", "json"], input=message(batch, docs), capture_output=True, text=True, cwd=tmp, timeout=900)
                d = json.loads(r.stdout)
                ok = not d.get("is_error") and set(d["modelUsage"]) == {MODEL}
            except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError) as x:
                d, ok = {"result": repr(x)}, False
        with lock:
            if not ok:
                st["fail"] += 1
                st["row"] += 1
                print("  FAILED", batch[0]["id"], str(d.get("result"))[:200], flush=True)
                return
            st["row"] = 0
            recs = parse(d["result"], batch)
            with OUT.open("a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in recs)
            st["entries"] += len(recs)
            st["skipped"] += len(batch) - len(recs)
            for x in recs:
                st[x["befund"]] += 1
            use["out"] += d["usage"]["output_tokens"]
            use["usd"] += d["total_cost_usd"]
            st["calls"] += 1
            if st["calls"] % 10 == 0 or st["calls"] == len(batches):
                print(f"{time.strftime('%H:%M:%S')} {st['calls']}/{len(batches)} calls, {st['entries']} entries, "
                      + ", ".join(f"{b} {st[b]}" for b in BEFUND)
                      + f", skipped {st['skipped']}, out {use['out']} = {use['usd']:.2f} USD, {time.time() - t0:.0f} s", flush=True)

    with ThreadPoolExecutor(a.parallel) as ex:
        list(ex.map(work, batches))
    print(dict(st), dict(use))
    raise SystemExit(1 if st["fail"] or st["skipped"] else 0)


if __name__ == "__main__":
    main()
