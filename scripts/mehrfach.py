"""Persons and proceedings that occur more than once in the Turmbücher.

    python scripts/mehrfach.py pairs     # how many pairs there are to judge, by kind
    python scripts/mehrfach.py ask       # the pairs judged (Claude Opus 5.6) → register/mehrfach_antworten.jsonl
    python scripts/mehrfach.py build     # → register/mehrfach.json

Several volumes run side by side (B IX 473 and 474 both hold 1650–1653), so one trial can stand in two of them, and a
person can come back years later. entries/faelle.jsonl joins entries only within a volume. Here every accused person of a
case is compared with the persons of all other cases at most ``YEARS`` years away.

**Pairs** (:func:`pairs`) are wide on purpose: given name and family name alike after levelling the spelling; or, within a
year, in two volumes and with the same origin, given name alike and the family name only roughly. The other person is accused
too, or a named victim, witness or accomplice of the same origin or in the same years. Offices are left out: councillors
and bailiffs recur on every page.

**Judgement.** The model gets the two descriptions (date, persons, offences, outcome, regest; never page text) and says
``fall`` (the same proceeding: second record, continuation, judgement of an interrogation), ``person`` (the same person in
another matter), ``offen`` or ``verschieden``, and whether it is sure. Entries wholly on pages with Ground Truth (without
``revision``) are compared too, by the same published description (decided 25.12.2026); their page text is never sent.

**Result.** Persons are joined over sure answers only; a group in which a pair was judged ``verschieden`` is marked
``widerspruch``. Everything is a machine's proposal, unchecked. The cases themselves stay as they are;
register/verfahren.jsonl names those that are one proceeding, which the charts count once.

**Review.** All joined proceedings were read through once more, regest by regest, in doubt with the page text
(26.12.2026, by Claude, not by a person): register/verfahren_pruefung.jsonl, one line per proceeding {"faelle",
"getrennt": {case: {"urteil": "offen" | "eigenes", "grund"}}}. A case named under ``getrennt`` is not joined with the
others of its line: ``offen`` = perhaps the same proceeding, ``eigenes`` = a proceeding of its own. When in doubt, apart.

register/mehrfach_antworten.jsonl: {"id": pair, "digest", "model", "urteil", "sicher", "grund"}; the latest per id wins.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from rapidfuzz.distance import Levenshtein

import entries as E
import faelle as F
import register as R
from ner_opus import digest

ROOT = Path(__file__).resolve().parent.parent
ANSWERS, OUT = ROOT / "register" / "mehrfach_antworten.jsonl", ROOT / "register" / "mehrfach.json"
JOINED = ROOT / "register" / "verfahren.jsonl"
REVIEW = ROOT / "register" / "verfahren_pruefung.jsonl"
YEARS, BATCH = 40, 12
URTEILE = ("fall", "person", "offen", "verschieden")
sim = Levenshtein.normalized_similarity

SYS = """Du prüfst, ob in den Berner Turmbüchern (Verhörprotokolle und Urteile der Berner Obrigkeit, 16.–18. Jahrhundert) dieselbe Person oder dasselbe Verfahren mehrfach vorkommt.

Du bekommst nummerierte Paare. Jedes Paar hat zwei Seiten, A und B: Band | Datum | die fragliche PERSON (Rolle, Herkunft, Beruf, Alter) | weitere Beschuldigte | Delikte | Ausgang | Regest. Alles ist maschinell erschlossen. Namen und Orte können verschieden geschrieben oder verlesen sein, auch Jahreszahlen können um ein paar Jahre falsch sein. Mehrere Bände laufen zeitlich nebeneinander: Dasselbe Verfahren kann in zwei Bänden stehen, etwa Verhör und Urteil oder zwei Abschriften.

Urteile über die PERSON von A und die PERSON von B:
- "fall": dieselbe Person im selben Verfahren (zweite Überlieferung, Fortsetzung, Urteil zum Verhör). Die Sache selbst muss übereinstimmen, nicht nur die Deliktart.
- "person": dieselbe Person, aber ein anderes Verfahren (spätere oder frühere Tat, Bruch der Urfehde, Opfer oder Zeuge in anderer Sache).
- "offen": kann dieselbe sein, die Angaben reichen nicht.
- "verschieden": verschiedene Leute, oder es spricht mehr dagegen als dafür.

Gleicher Name allein genügt nie: Hans Müller gibt es viele. Je häufiger der Name, desto mehr muss sonst übereinstimmen (Herkunft, Beruf, Übername, Angehörige, Mitbeschuldigte, Tat). Wer hingerichtet wurde, kann später nicht wieder vorkommen. "sicher": true nur, wenn Einzelheiten beider Seiten es belegen und ein vorsichtiger Historiker die Verbindung ohne Vorbehalt machen würde.

Antworte mit genau einer Zeile JSON je Paar, ohne weiteren Text:
{"nr": Nummer, "urteil": "fall" | "person" | "offen" | "verschieden", "sicher": true | false, "grund": das Entscheidende in höchstens 15 Wörtern, heutiges Deutsch}"""


def origin_same(a: str, b: str, place: dict[str, int]) -> bool | None:
    if not a or not b:
        return None
    if a in place and place.get(a) == place.get(b):
        return True
    x, y = F.fold(a).split(), F.fold(b).split()
    return bool(x and y and sim(x[0], y[0]) >= 0.75)


def persons() -> list[dict]:
    """Every person of every case that could come back, once per case: the accused, and named others without an office."""
    at = {e["id"]: e for es in F.entries().values() for e in es}
    out = []
    for line in (ROOT / "entries" / "faelle.jsonl").open(encoding="utf-8"):
        c = json.loads(line)
        parts = [at[i] for i in c["parts"]]
        seen = []

        def add(p: dict, role: str) -> None:
            key, n = R.name_key(p["name"])
            given = R.given_names(p["name"])
            if n < 2 or not given or len(key.split(" ", 1)[1]) < 3:
                return
            q = {"given": given[0], "family": key.split(" ", 1)[1]}
            if any(sim(q["given"], s["given"]) >= 0.7 and sim(q["family"], s["family"]) >= 0.75 for s in seen):
                return
            seen.append(q)
            home = [e for e in parts if any(x["name"] == p["name"] for x in e["personen"])] or parts
            out.append(q | {"case": c, "parts": parts, "name": p["name"], "role": role, "sex": p.get("geschlecht") or "u",
                            "from": p.get("herkunft") or "", "beruf": p.get("beruf") or "", "alter": p.get("alter"), "home": home,
                            "year": home[0]["year"] or c["year"], "open": all(e.get("revision") for e in parts)})

        for a in c["accused"]:
            add(a, "beschuldigt")
        for e in parts:
            for p in e["personen"]:
                if p["rolle"] in ("opfer", "zeuge", "andere"):
                    add(p, p["rolle"])
    return out


def pairs() -> list[dict]:
    place = {n: i for i, p in enumerate(json.loads((ROOT / "register" / "orte.json").read_text(encoding="utf-8"))["places"]) for n in p["names"]}
    ps = sorted((p for p in persons() if p["year"]), key=lambda p: (p["year"], p["case"]["id"], p["name"]))
    common = Counter(p["family"] for p in ps)
    blocks = defaultdict(list)
    for i, p in enumerate(ps):
        blocks[p["given"][:1]].append(i)
    out = []
    for ix in blocks.values():
        for n, i in enumerate(ix):
            a = ps[i]
            for j in ix[n + 1:]:
                b = ps[j]
                d = b["year"] - a["year"]
                if d > YEARS:
                    break
                both = a["role"] == b["role"] == "beschuldigt"
                if a["case"] is b["case"] or {a["sex"], b["sex"]} == {"m", "w"} or "beschuldigt" not in (a["role"], b["role"]):
                    continue
                f = sim(a["family"], b["family"])
                if f < 0.5 or sim(a["given"], b["given"]) < 0.7:
                    continue
                o = origin_same(a["from"], b["from"], place)
                rare = max(common[a["family"]], common[b["family"]]) <= 12
                same = bool(set(a["case"]["delikte"]) & set(b["case"]["delikte"]) - {"unklar", "sonstiges"})
                if f >= 0.75:
                    ok = (o or d <= 1 or (d <= 5 and (o is None or rare or same)) or (o is None and rare) or (f == 1 and rare and same)) if both \
                        else ((o and d <= 25) or (d <= 2 and o is None and f >= 0.85 and rare))
                else:
                    ok = both and o and d <= 1 and a["parts"][0]["volume"] != b["parts"][0]["volume"]
                if ok:
                    out.append({"a": a, "b": b, "id": f"{a['case']['id']}|{a['name']}|{b['case']['id']}|{b['name']}",
                                "family": f, "origin": o, "years": d, "same": same})
    return out


def side(p: dict) -> str:
    e, c = p["home"][0], p["case"]
    who = ", ".join(x for x in (p["role"], f"von {p['from']}" if p["from"] else "", p["beruf"], f"{p['alter']} Jahre" if p["alter"] else "") if x)
    more = "; ".join(x["name"] + (f" von {x['herkunft']}" if x.get("herkunft") else "") for x in c["accused"] if x["name"] != p["name"])[:200] or "–"
    regest = " … ".join(dict.fromkeys(x["regest"].replace("\n", " ")[:600] for x in p["home"][:3]))
    return " | ".join([e["volume"], str(e.get("datum") or f"{p['year']}?"), f"{p['name']} ({who})", f"weitere: {more}",
                       ", ".join(c["delikte"]) or "–", ", ".join(c["sanktionen"]) or "–", regest])


def message(x: dict) -> str:
    return f"A: {side(x['a'])}\nB: {side(x['b'])}"


def ask(parallel: int, limit: int) -> None:
    done = {r["id"]: r["digest"] for r in E.jsonl(ANSWERS)} if ANSWERS.exists() else {}
    todo = [x | {"msg": message(x)} for x in pairs()]
    todo = [x for x in todo if done.get(x["id"]) != digest(x["msg"])]
    jobs = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    if limit:
        jobs = jobs[::max(1, len(jobs) // limit)][:limit]
    print(f"{len(todo)} pairs, {len(jobs)} calls", flush=True)

    def work(xs: list[dict]):
        d = F.claude(SYS, "\n\n".join(f"PAAR {n}\n{x['msg']}" for n, x in enumerate(xs, 1)))
        got = {int(r["nr"]): r for r in (json.loads(s) for s in re.findall(r"^\s*\{.*\}\s*$", d["result"], re.M))}
        assert set(got) == set(range(1, len(xs) + 1)), "numbers do not match"
        assert all(r["urteil"] in URTEILE for r in got.values()), "unknown judgement"
        return [{"id": x["id"], "digest": digest(x["msg"]), "model": F.MODEL, "urteil": got[n]["urteil"], "sicher": bool(got[n]["sicher"]),
                 "grund": str(got[n]["grund"]).strip()} for n, x in enumerate(xs, 1)], ANSWERS, d["total_cost_usd"]

    F.run(jobs, work, parallel)


def one(a: dict, b: dict, known: list[tuple[str, str]]) -> bool:
    """Are two cases with a surely common accused one proceeding? An accomplice named in passing, or an entry that collects
    several matters, is not enough: every accused of the smaller case stands in the other one too (half of them, if the cases
    are of one year in two volumes), and an offence is common, unless the cases differ by one accused at most."""
    def alike(x: str, y: str) -> bool:
        return (x, y) in known or (y, x) in known or F.same(x, y) or sim(R.name_key(x)[0], R.name_key(y)[0]) >= 0.7
    s, l = sorted((a, b), key=lambda c: len(c["accused"]))
    hit = sum(any(alike(p["name"], q["name"]) for q in l["accused"]) for p in s["accused"])
    parallel = a["year"] == b["year"] and a["id"].split("_e")[0] != b["id"].split("_e")[0]
    if hit < len(s["accused"]) * (0.5 if parallel else 1):
        return False
    x, y = set(a["delikte"]) - {"unklar"}, set(b["delikte"]) - {"unklar"}
    return bool(x & y) or not x or not y or len(l["accused"]) - len(s["accused"]) <= 1


def proceedings(same: list[tuple[dict, dict]]) -> list[list[str]]:
    """Cases that are one proceeding (:func:`one`) → register/verfahren.jsonl, each with what its cases say together.
    The charts count these once (build_site.py); entries/faelle.jsonl stays as it is."""
    met, case, parts = defaultdict(list), {}, {}
    for p, q in same:
        for x in (p, q):
            case[x["case"]["id"]], parts[x["case"]["id"]] = x["case"], x["parts"]
        if p["role"] == q["role"] == "beschuldigt":
            met[p["case"]["id"], q["case"]["id"]].append((p["name"], q["name"]))
    root = {c: c for c in case}

    def top(c: str) -> str:
        while root[c] != c:
            c = root[c]
        return c

    names = defaultdict(list)
    for (i, j), known in met.items():
        if one(case[i], case[j], known):
            root[top(j)] = top(i)
            for x, y in known:
                names[j].append((y, x))
    sets = defaultdict(list)
    for c in sorted(case, key=lambda c: (case[c]["year"] or 0, c)):
        sets[top(c)].append(c)
    out = [v for v in sets.values() if len(v) > 1]
    with JOINED.open("w", encoding="utf-8") as fh:
        for v in out:
            es = []
            for c in v:         # one spelling per person, so that nobody is counted twice
                to = dict(names[c])
                es += [e | {"personen": [x | {"name": to.get(x["name"], x["name"])} for x in e["personen"]]} for e in parts[c]]
            fh.write(json.dumps({"id": v[0], "faelle": v, "parts": [e["id"] for e in es]} | F.summary(es), ensure_ascii=False) + "\n")
    return out


def reviewed() -> dict[frozenset, dict]:
    """Pairs of cases that the review took apart, with its judgement."""
    out = {}
    for v in E.jsonl(REVIEW) if REVIEW.exists() else []:
        for c, x in v["getrennt"].items():
            for d in v["faelle"]:
                if d != c:
                    out[frozenset((c, d))] = x
    return out


def build() -> None:
    said = {r["id"]: r for r in E.jsonl(ANSWERS)} if ANSWERS.exists() else {}
    register = json.loads((ROOT / "register" / "personen_register.json").read_text(encoding="utf-8"))["persons"]
    tb = {(i, f): k for k, p in register.items() for i in p["entries"] for f in p["forms"]}
    node, root, links, apart = {}, {}, [], reviewed()

    def find(k):
        while root[k] != k:
            root[k] = root[root[k]]
            k = root[k]
        return k

    for x in pairs():
        ks = []
        for p in (x["a"], x["b"]):
            k = (p["case"]["id"], p["name"])
            node.setdefault(k, p)
            root.setdefault(k, k)
            ks.append(k)
        r = said.get(x["id"])
        assert r and r["digest"] == digest(message(x)), f"not asked yet: {x['id']}"
        x = apart.get(frozenset((ks[0][0], ks[1][0])))
        if x and r["urteil"] == "fall":     # the same person, but not (surely) the same proceeding
            r = r | {"urteil": "person", "grund": x["grund"], "offen": x["urteil"] == "offen"}
        links.append((ks[0], ks[1], r))
    for a, b, r in links:
        if r["sicher"] and r["urteil"] in ("fall", "person"):
            root[find(a)] = find(b)
    groups = defaultdict(list)
    for k in node:
        groups[find(k)].append(k)

    def stop(k) -> dict:
        p = node[k]
        ids = list(dict.fromkeys(e["entry"] for e in p["home"]))
        return {"fall": k[0], "eintraege": ids, "name": p["name"], "rolle": p["role"], "herkunft": p["from"], "jahr": p["year"],
                "datum": p["home"][0].get("datum") or "", "band": p["parts"][0]["volume"], "delikte": p["case"]["delikte"],
                "sanktionen": p["case"]["sanktionen"], "person": next((tb[(i, p["name"])] for i in ids if (i, p["name"]) in tb), None)}

    out = []
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(key=lambda k: (node[k]["year"], str(node[k]["home"][0].get("datum") or ""), k))
        at = {k: i for i, k in enumerate(g)}
        ls = [{"a": at[a], "b": at[b], "urteil": r["urteil"], "sicher": r["sicher"], "grund": r["grund"]} | ({"offen": True} if r.get("offen") else {})
              for a, b, r in links if a in at and b in at]
        out.append({"grad": "sicher", "auftritte": [stop(k) for k in g], "belege": [x for x in ls if x["urteil"] in ("fall", "person")],
                    "widerspruch": [x["grund"] for x in ls if x["urteil"] == "verschieden"]})
    for a, b, r in links:          # probable: one pair each, unless both are joined already
        if r["urteil"] in ("fall", "person") and not r["sicher"] and find(a) != find(b):
            x, y = sorted((a, b), key=lambda k: (node[k]["year"], str(node[k]["home"][0].get("datum") or ""), k))
            out.append({"grad": "wahrscheinlich", "auftritte": [stop(x), stop(y)],
                        "belege": [{"a": 0, "b": 1, "urteil": r["urteil"], "sicher": False, "grund": r["grund"]} | ({"offen": True} if r.get("offen") else {})], "widerspruch": []})
    for p in out:           # proceedings: appearances joined by «fall»
        def joined(open_too: bool) -> list[int]:
            f = list(range(len(p["auftritte"])))
            for x in p["belege"]:
                if x["urteil"] == "fall" or (open_too and x.get("offen")):
                    old, new = f[x["b"]], f[x["a"]]
                    f = [new if y == old else y for y in f]
            return [sorted(set(f)).index(y) for y in f]

        p["verfahren"], loose = joined(False), joined(True)
        if loose != p["verfahren"]:
            p["vielleicht"] = loose         # with the open ones joined: so many proceedings at least
        p["angeklagt"] = len({v for v, x in zip(loose, p["auftritte"]) if x["rolle"] == "beschuldigt"})
        p["jahre"] = [p["auftritte"][0]["jahr"], max(x["jahr"] for x in p["auftritte"])]
        p["name"] = Counter(x["name"] for x in p["auftritte"]).most_common(1)[0][0]
    out.sort(key=lambda p: (p["grad"] != "sicher", R.name_key(p["name"])[0].split(" ")[-1], p["name"], p["jahre"]))
    for n, p in enumerate(out, 1):
        p["id"] = f"m-{digest('|'.join(x['fall'] + x['name'] for x in p['auftritte']))[:8]}"
    double = proceedings([(node[a], node[b]) for a, b, r in links if r["sicher"] and r["urteil"] == "fall"])
    n = Counter(r["urteil"] + (" sicher" if r["sicher"] else "") for *_, r in links)
    sure = [p for p in out if p["grad"] == "sicher"]
    z = {"paare": len(links), "sicher": len(sure), "wahrscheinlich": len(out) - len(sure),
         "wieder_vor_gericht": sum(p["angeklagt"] > 1 for p in sure), "doppelt": len(double), "doppelt_faelle": sum(map(len, double)),
         "geprueft": sum(1 for _ in E.jsonl(REVIEW)) if REVIEW.exists() else 0,
         "offen": sum(any(x["urteil"] == "offen" for x in v["getrennt"].values()) for v in E.jsonl(REVIEW)) if REVIEW.exists() else 0}
    OUT.write_text(json.dumps({"zaehlung": z, "personen": out, "gleiche_faelle": double}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(z, dict(n), "Widerspruch:", sum(bool(p["widerspruch"]) for p in out))


def count() -> None:
    xs = pairs()
    c = Counter(("mit GT-Eintrag" if not (x["a"]["open"] and x["b"]["open"]) else "übrige", "beide beschuldigt" if x["a"]["role"] == x["b"]["role"] else "andere Rolle",
                 "bis 1 Jahr" if x["years"] <= 1 else "bis 5" if x["years"] <= 5 else "später") for x in xs)
    print(len(xs), "pairs")
    for k, v in sorted(c.items()):
        print("  ", *k, v)
    print("characters to send:", sum(len(message(x)) for x in xs))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("pairs", "ask", "build"))
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"pairs": count, "ask": lambda: ask(a.parallel, a.limit), "build": lambda: build()}[a.step]()
