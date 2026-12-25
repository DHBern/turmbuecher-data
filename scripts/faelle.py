"""Entries joined to cases: which entries belong to the same proceeding.

    python scripts/faelle.py split     # entries that hold several proceedings taken apart (Claude Opus 5.6)
    python scripts/faelle.py ask       # which parts belong together (Claude Opus 5.6), volume by volume
    python scripts/faelle.py build     # entries/faelle.jsonl
    python scripts/faelle.py compare   # the model beside the rule

A person interrogated five times has five entries but one case; one entry can hold several cases
(``schnitt`` "mehrere", scripts/regest_opus.py). So first those entries are taken apart from their text:
who, accused of what, with what outcome. The entries themselves stay as they are. Without this step they
chained unrelated cases together: a fifth of all entries stood in such chains.

Then the model gets the descriptions in the order of the volume (never page text) and names for each part
the latest earlier one of the same proceeding, or none. Pages with Ground Truth are never sent. Entries wholly
on such pages (those without ``revision``) are not shown to the model: for them, and for what follows them, a rule
decides: a person accused in both, the same name after levelling the spelling, at most 12 parts and one year apart.

Cases do not cross volumes: a judgement copied into another series is a case of its own there.

entries/teile.jsonl: {"id", "digest", "model", "teile": [{"personen", "delikte", "sanktionen", "verfahren", "datum",
"fortsetzung", "kurz"}]}; entries/faelle_antworten.jsonl: {"id", "digest", "prev", "model"}; the latest line per id wins.
A part is called <entry>#1, #2 …; an entry of one proceeding keeps its id.
entries/faelle.jsonl: one case per line, {"id": its first part, "parts", "by": {part: "opus"|"regel"}, "year",
"delikte", "sanktionen", "verfahren", "accused": [{"name", "geschlecht", "herkunft", "beruf", "alter", "delikte"}]}:
each accused person once, with the offences of the parts in which the person is accused.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from rapidfuzz.distance import Levenshtein

import dittlingerturm
import entries as E
from ner_opus import digest

ROOT = E.ROOT
ANSWERS = ROOT / "entries" / "faelle_antworten.jsonl"
PARTS = ROOT / "entries" / "teile.jsonl"
OUT = ROOT / "entries" / "faelle.jsonl"
MODEL = "claude-opus-5-6"
NEW, CONTEXT = 50, 40
SYS = """Du verbindest Einträge aus den Berner Turmbüchern (Verhörprotokolle und Urteile der Berner Obrigkeit, 16.–18. Jahrhundert) zu Fällen.

Du bekommst Einträge eines Bandes in ihrer Reihenfolge, je eine Zeile: Nummer | Datum | Art | Beschuldigte | Delikte | Ausgang | Vermerke | Regest. Ein Eintrag mit mehreren Verfahren ist schon in Teile zerlegt; jeder Teil hat seine Zeile. Alles ist maschinell erschlossen; derselbe Name kann verschieden geschrieben oder verlesen sein (Lochgenouwer / Lochgnower, Elssbeth / Elsli vor dem Wald).

Ein Fall ist ein Verfahren. Zusammen gehören:
- mehrere Verhöre derselben Person in derselben Sache, auch wenn weitere Delikte dazukommen, und das Urteil oder die Urfehde dazu;
- Verhöre von Mitbeschuldigten in derselben Sache (Bande, Paar, Schlägerei) und die Zeugenaussagen dazu;
- eine Fortsetzung oder ein Bruchstück, das an einen früheren Eintrag anschliesst;
- dasselbe Protokoll in zweiter Abschrift.
Nicht zusammen gehören:
- verschiedene Leute mit ähnlichem Vorwurf ohne Verbindung in der Sache;
- dieselbe Person in einem späteren, neuen Verfahren (nach Urteil oder Entlassung, neue Tat; auch Bruch einer Urfehde);
- blosse Gleichnamigkeit, wenn Sache oder Herkunft nicht passen.
Die Nachbarschaft allein ist kein Beleg. Im Zweifel: keine Verbindung.

Nenne zu jedem Eintrag unter NEU den letzten früheren Eintrag desselben Falls (auch aus VORHER), sonst null. Antworte nur mit einer Zeile JSON: [[Nummer, Nummer des früheren Eintrags oder null], …], alle Nummern unter NEU der Reihe nach."""


SPLIT = """Du bekommst Einträge aus den Berner Turmbüchern (Verhörprotokolle und Urteile der Berner Obrigkeit, 16.–18. Jahrhundert), die vermutlich mehrere Verfahren enthalten, etwa Verhöre verschiedener, nicht zusammengehöriger Gefangener hintereinander. Zu jedem: die Liste der genannten PERSONEN mit Nummern, das REGEST und der TEXT (maschinell gelesen, mit Lesefehlern). Zerlege jeden Eintrag in seine Verfahren.

Ein Verfahren ist eine Sache: Mitbeschuldigte derselben Tat (Bande, Paar, Schlägerei) gehören zusammen, auch mehrere Verhöre derselben Person in derselben Sache mit ihrem Urteil. Leute ohne Verbindung in der Sache sind getrennte Verfahren. Ist alles eine Sache, gib einen einzigen Teil.

Antworte mit genau einer Zeile JSON je Eintrag, ohne weiteren Text:
{"nr": Nummer des Eintrags, "teile": [{"personen": [Nummern der in diesem Verfahren Beschuldigten aus PERSONEN], "delikte": [Kennungen; Vorwürfe gegen sie, der wichtigste zuerst, höchstens 4], "sanktionen": [Kennungen; Urteil oder Ausgang dieses Verfahrens; "unbekannt", wenn keiner genannt ist], "verfahren": [Kennungen; "peinlich" nur, wenn Folter oder peinliche Befragung genannt ist], "datum": "JJJJ-MM-TT", "JJJJ-MM", "JJJJ" oder null, "fortsetzung": true, wenn dieses Verfahren an ein früheres Verhör anschliesst, sonst false, "kurz": wer, was, Ausgang in einem Satz in heutigem Deutsch}, …] in der Reihenfolge des Textes}

""" + E.EXT_SYSTEM[E.EXT_SYSTEM.index("DELIKTE:"):]


def claude(system: str, text: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["claude", "-p", "--model", MODEL, "--effort", "low", "--tools", "", "--strict-mcp-config",
                            "--disable-slash-commands", "--setting-sources", "", "--system-prompt", system,
                            "--output-format", "json"], input=text, capture_output=True, text=True, cwd=tmp, timeout=600)
    d = json.loads(r.stdout)
    assert not d.get("is_error") and set(d["modelUsage"]) == {MODEL}, str(d.get("result"))[:200]
    return d


def run(jobs: list, work, parallel: int) -> None:
    """work(job) -> (lines to append, file, USD); failures are counted and asked again by the next run"""
    lock, st, t0 = threading.Lock(), Counter(), time.time()

    def one(job) -> None:
        if st["row"] >= 6:
            return
        try:
            recs, path, usd = work(job)
        except Exception as x:  # noqa: BLE001
            with lock:
                st["fail"] += 1
                st["row"] += 1
                print("  FAILED", repr(x)[:200], flush=True)
            return
        with lock:
            st["row"] = 0
            with path.open("a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in recs)
            st["calls"] += 1
            st["usd"] += usd
            if st["calls"] % 20 == 0 or st["calls"] == len(jobs):
                print(f"{st['calls']}/{len(jobs)} calls, {st['usd']:.2f} USD, {time.time() - t0:.0f} s", flush=True)

    with ThreadPoolExecutor(parallel) as ex:
        list(ex.map(one, jobs))
    print(dict(st))
    raise SystemExit(1 if st["fail"] else 0)


def split(parallel: int, limit: int) -> None:
    import regest_opus as R
    done = {(r["id"], r["digest"]) for r in E.jsonl(PARTS)} if PARTS.exists() else set()
    todo = []
    for e in R.load():
        if (e["old"].get("revision") or {}).get("schnitt") == "mehrere":
            o = e["old"]
            who = "; ".join(f"{i} {p['name']} ({p['rolle']})" for i, p in enumerate(o["personen"], 1))
            e["msg"] = f"PERSONEN: {who or '–'}\nREGEST: {o['regest']}\nTEXT:\n{e['text']}"
            e["digest"] = digest(e["msg"])
            if (e["id"], e["digest"]) not in done:
                todo.append(e)
    jobs, size = [[]], 0
    for e in todo:
        if jobs[-1] and (len(jobs[-1]) == 6 or size + len(e["msg"]) > 24000):
            jobs.append([])
            size = 0
        jobs[-1].append(e)
        size += len(e["msg"])
    jobs = [j for j in jobs if j][:limit or None]
    print(f"{len(todo)} entries in {len(jobs)} calls", flush=True)
    known = {k: {x["id"] for x in json.loads((ROOT / "taxonomy" / "delikte.json").read_text(encoding="utf-8"))[k]}
             for k in ("delikte", "sanktionen", "verfahren")}

    def work(job):
        d = claude(SPLIT, "\n\n".join(f"### EINTRAG {i}\n{e['msg']}" for i, e in enumerate(job, 1)))
        recs = {}
        for raw in d["result"].splitlines():
            if raw.strip().startswith("{"):
                x = json.loads(raw.strip().rstrip(","))
                e = job[int(x["nr"]) - 1]
                for z in x["teile"]:
                    z["personen"] = [int(n) for n in z["personen"] if 1 <= int(n) <= len(e["old"]["personen"])]
                    for k in known:
                        z[k] = [v for v in z[k] if v in known[k]]
                assert x["teile"], "no parts"
                recs[e["id"]] = {"id": e["id"], "digest": e["digest"], "model": MODEL, "teile": x["teile"]}
        assert len(recs) == len(job), f"{len(recs)} of {len(job)} answers"
        return list(recs.values()), PARTS, d["total_cost_usd"]

    run(jobs, work, parallel)


def entries() -> dict[str, list[dict]]:
    """The parts of the entries per volume: an entry of one proceeding is one part."""
    parts = {r["id"]: r["teile"] for r in E.jsonl(PARTS)} if PARTS.exists() else {}
    new = E.latest(E.ENT / "nachlabel.jsonl", "id")
    vols = defaultdict(list)
    for e in E.jsonl(ROOT / "entries" / "entries.jsonl"):
        if not e.get("regest") or e["kind"] in ("register", "leer", "titel"):
            continue
        ts = parts.get(e["id"], [])
        if len(ts) < 2:
            vols[e["volume"]].append(e | {"entry": e["id"], "parted": bool(ts)})
            continue
        for k, z in enumerate(ts, 1):
            year = int(z["datum"][:4]) if re.match(r"1[5-7]\d\d", str(z.get("datum") or "")) and abs(int(z["datum"][:4]) - (e["year"] or 0)) <= 3 else e["year"]
            vols[e["volume"]].append(e | {
                "id": f"{e['id']}#{k}", "entry": e["id"], "parted": True, "year": year, "datum": z.get("datum"), "delikte": z["delikte"], "sanktionen": z["sanktionen"],
                "verfahren": z["verfahren"], "fortsetzung": z.get("fortsetzung"), "regest": dittlingerturm.text(z["kurz"]),
                "personen": [e["personen"][n - 1] | {"rolle": "beschuldigt"} for n in dict.fromkeys(z["personen"])]})
    for es in vols.values():
        for e in es:                    # an entry has its new labels from entries.py, a part gets them here
            r = new.get(e["id"])
            if r and r["digest"] == E.sha(e["regest"]):
                e["vorher"], e["delikte"] = r["vorher"], r["delikte"]
    return vols


def before(e: dict) -> list[str]:
    """The offences as they stood before categories were added (scripts/nachlabeln.py): the links rest on them,
    so a larger vocabulary does not ask for the links again."""
    return e["vorher"] if "vorher" in e else e["delikte"]


def accused(e: dict) -> list[dict]:
    return [p for p in e["personen"] if p["rolle"] == "beschuldigt" and p["name"]]


def line(e: dict) -> str:
    who = "; ".join(p["name"] + (f" von {p['herkunft']}" if p.get("herkunft") else "") for p in accused(e)[:6]) or "–"
    cut = (e.get("revision") or {}).get("schnitt")
    note = ", ".join(x for x in ("Fortsetzung" if e.get("fortsetzung") else "",
                                 {"bruchstueck": "Bruchstück", "mehrere": "" if e["parted"] else "enthält mehrere Fälle"}.get(cut, "")) if x) or "–"
    when = e.get("datum") or (f"{e['year']}?" if e.get("year") else "–")
    return " | ".join([when, e["kind"], who, ", ".join(before(e)) or "–", ", ".join(e["sanktionen"]) or "–", note,
                       e["regest"][:330].replace("\n", " ")])


def fold(s: str) -> str:
    s = s.lower().translate(str.maketrans("äöüÿyůúûéèv", "aouiiuuueef"))
    s = re.sub(r"\b(von|vonn|genannt|der|die|vor|dem|im|zu)\b", " ", s)
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[^a-z ]", "", s.replace("th", "t").replace("ck", "k").replace("tz", "z").replace("dt", "t"))).strip()


def same(a: str, b: str) -> bool:
    a, b = fold(a).split(), fold(b).split()
    if len(a) < 2 or len(b) < 2:
        return False
    return Levenshtein.normalized_similarity(a[-1], b[-1]) >= 0.75 and Levenshtein.normalized_similarity(a[0], b[0]) >= 0.6


def rule(es: list[dict], i: int) -> str | None:
    e = es[i]
    for f in reversed(es[max(0, i - 12):i]):
        if e.get("year") and f.get("year") and abs(e["year"] - f["year"]) > 1:
            continue
        if any(same(p["name"], q["name"]) for p in accused(e) for q in accused(f)):
            return f["id"]
    return None


def ask(parallel: int, limit: int) -> None:
    done = {(r["id"], r["digest"]) for r in E.jsonl(ANSWERS)} if ANSWERS.exists() else set()
    jobs = []
    for es in entries().values():
        es = [e for e in es if e.get("revision")]
        for i in range(0, len(es), NEW):
            if any((e["id"], digest(line(e))) not in done for e in es[i:i + NEW]):
                jobs.append((es, i))
    if limit:
        jobs = jobs[::max(1, len(jobs) // limit)][:limit]
    print(f"{len(jobs)} calls", flush=True)

    def work(job):                      # the parts are numbered through the volume, from 1
        es, i = job
        a = max(0, i - CONTEXT)
        num = [f"{n} | {line(e)}" for n, e in enumerate(es[a:i + NEW], a + 1)]
        d = claude(SYS, "VORHER\n" + ("\n".join(num[:i - a]) or "–") + "\n\nNEU\n" + "\n".join(num[i - a:]))
        pairs = {int(x): (None if y is None else int(y)) for x, y in json.loads(re.search(r"\[\s*\[.*\]\s*\]", d["result"], re.S).group(0))}
        new = es[i:i + NEW]
        assert set(pairs) == set(range(i + 1, i + len(new) + 1)), "numbers do not match"
        assert all(y is None or a < y < x for x, y in pairs.items()), "link to a later or unknown part"
        return [{"id": e["id"], "digest": digest(line(e)), "prev": es[pairs[n] - 1]["id"] if pairs[n] else None, "model": MODEL}
                for n, e in enumerate(new, i + 1)], ANSWERS, d["total_cost_usd"]

    run(jobs, work, parallel)


def links() -> dict[str, tuple[str | None, str]]:
    """entry -> (latest earlier entry of its case, who says so)"""
    said = {r["id"]: r["prev"] for r in E.jsonl(ANSWERS)}
    out = {}
    for es in entries().values():
        at = {e["id"]: i for i, e in enumerate(es)}
        for i, e in enumerate(es):
            if e.get("revision"):
                assert e["id"] in said, f"not asked yet: {e['id']}"
                prev, by = said[e["id"]], "opus"
                if prev is None and any(not f.get("revision") for f in es[max(0, i - 12):i]):
                    r = rule(es, i)            # the model did not see the entry with Ground Truth in between
                    if r and not es[at[r]].get("revision"):
                        prev, by = r, "regel"
            else:
                prev, by = rule(es, i), "regel"
            out[e["id"]] = (prev if prev in at else None, by)
    return out


def people(es: list[dict]) -> list[dict]:
    """The accused of a case, each once: same name after levelling, or one name contained in the other."""
    out = []
    for e in es:
        for p in accused(e):
            a = set(fold(p["name"]).split())
            for q in out:
                b = set(fold(q["name"]).split())
                if {p["geschlecht"], q["geschlecht"]} != {"m", "w"} and (same(p["name"], q["name"]) or (a and b and (a <= b or b <= a))):
                    q["delikte"] += [o for o in e["delikte"] if o not in q["delikte"]]
                    for k in ("herkunft", "beruf", "alter"):
                        if not q.get(k) and p.get(k):
                            q[k] = p[k]
                    if q["geschlecht"] == "u":
                        q["geschlecht"] = p["geschlecht"]
                    break
            else:
                out.append({k: p[k] for k in ("name", "geschlecht", "herkunft", "beruf", "alter") if p.get(k)} | {"geschlecht": p["geschlecht"], "delikte": list(e["delikte"])})
    return out


def summary(es: list[dict]) -> dict:
    """What the parts of one case say together: year, offences (the most frequent first), outcomes, procedure, accused."""
    offences = [o for o, _ in Counter(o for e in es for o in e["delikte"]).most_common()]
    ends = sorted({x for e in es for x in e["sanktionen"]} - {"unbekannt"})
    who = people(es)
    for p in who:
        p["delikte"] = [o for o in p["delikte"] if o != "unklar"] or ["unklar"]
    return {"year": next((e["year"] for e in es if e["year"]), None), "delikte": [o for o in offences if o != "unklar"] or ["unklar"],
            "sanktionen": ends or ["unbekannt"], "verfahren": sorted({x for e in es for x in e["verfahren"]}), "accused": who}


def build() -> None:
    at = {e["id"]: e for es in entries().values() for e in es}
    root, cases, by = {}, defaultdict(list), {}
    for i, (prev, who) in links().items():
        root[i] = root[prev] if prev else i
        cases[root[i]].append(i)
        by[i] = who
    with OUT.open("w", encoding="utf-8") as fh:
        for k, v in cases.items():
            fh.write(json.dumps({"id": k, "parts": v, "by": {i: by[i] for i in v[1:]}} | summary([at[i] for i in v]), ensure_ascii=False) + "\n")
    print(f"{len(root)} parts of {len({e["entry"] for e in at.values()})} entries in {len(cases)} cases; size:", sorted(Counter(min(len(v), 10) for v in cases.values()).items()),
          "; links:", Counter(by[i] for v in cases.values() for i in v[1:]))


def compare() -> None:
    n = Counter()
    for es in entries().values():
        said = links_cache
        for i, e in enumerate(es):
            if e.get("revision"):
                a, b = said[e["id"]][0], rule(es, i)
                n["both" if a and b else "opus only" if a else "rule only" if b else "neither"] += 1
    print(dict(n))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("split", "ask", "build", "compare"))
    ap.add_argument("--parallel", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0, help="only this many calls, spread over the volumes")
    a = ap.parse_args()
    if a.step == "split":
        split(a.parallel, a.limit)
    elif a.step == "ask":
        ask(a.parallel, a.limit)
    elif a.step == "build":
        build()
    else:
        links_cache = links()
        compare()
