"""The drawings beside the sentences, and what the text says there.

    python scripts/zeichnungen.py place finds.json    # finds -> zeichnungen/zeichnungen.jsonl (entry, line), crops
    python scripts/zeichnungen.py ask                 # the punishments named beside each drawing (Claude Opus 5.6, text only)
    python scripts/zeichnungen.py build               # site/data/zeichen.json, CSV, ZIP (called by build_site.py)

How the drawings were found: zeichnungen/README.md. ``place`` needs the page images in _ingest/pages, numpy and Pillow.

zeichnungen/zeichnungen.jsonl: {"id", "key", "box": [x0, y0, x1, y1] in ten-thousandths of the image width, "arten",
"entry", "line", "doppel": id of the same drawing on another photograph of the opening}.
zeichnungen/pruefung.jsonl: {"id": entry, "digest", "model", "urteile": [{"zeichen": [ids], "person", "strafen", "beleg",
"urteil"}]}; the latest line per entry wins. The model is told where a mark stands, never what it shows. Pages with
Ground Truth are never sent; ``bild.jsonl`` {"zeichen": [ids], "strafen", "person", "entry", "befund"} holds what was seen on the
image itself, one record per sentence, and goes before the answer ("entry" where the mark belongs to a neighbouring entry). "beleg": false drops the words quoted by the model.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "zeichnungen"
FINDS, ANSWERS, SEEN, VOC = DIR / "zeichnungen.jsonl", DIR / "pruefung.jsonl", DIR / "bild.jsonl", DIR / "vokabular.json"
CLOSEUP = {"B_IX_457_p0072_1": "B_IX_457_p0073_1"}        # the page, and the gallows photographed again from near
RUECK = ["todesstrafe", "leibstrafe", "verweisung"]
SYS = """Du liest Texte aus den Berner Turmbüchern (Verhörprotokolle und Urteile der Berner Obrigkeit, 17. Jahrhundert, frühneuhochdeutsch, maschinell gelesen, mit Lesefehlern).

Am Rand der Handschrift stehen Zeichen neben Urteilen. Im TEXT steht [[ZEICHEN n]] dort, wo ein Zeichen steht; was es zeigt, weisst du nicht, und du sollst nicht raten. Bestimme zu jedem Zeichen das Urteil, zu dem es gehört: meist das Urteil über die Person, deren Abschnitt neben oder unmittelbar nach dem Zeichen beginnt, manchmal das eben beendete. Mehrere Zeichen können zum selben Urteil gehören.

Nenne dann alle Strafen, die dieses Urteil über diese Person wirklich verhängt, nach dem TEXT:
verweisung (Land, Stadt oder Gebiet verboten, mit dem Eid verwiesen, bandisiert) | ruten (mit Ruten ausgestrichen, geschwungen, gestäupt) | brandmarken (mit dem Brand, Zeichen, Bären gezeichnet) | pranger (Pranger, Halseisen, Lasterstein, Schandpfahl, öffentlich vorgestellt) | verstuemmeln (Ohr, Zunge, Finger, Hand) | enthaupten | haengen | raedern | verbrennen (auch der Leichnam) | ertraenken | ausstellen (Kopf oder Körper nach dem Tod aufgesteckt, aufs Rad geflochten, an den Galgen) | schellenwerk | kriegsdienst (auch Galeere) | haft | busse (Geld, Kosten) | abbitte (Widerruf, Abbitte, Kniefall) | freilassung | andere
Nur, was vollstreckt werden soll: Wurde eine Strafe gemildert, zählt die endgültige; Drohungen für den Wiederholungsfall und frühere Strafen zählen nicht. Steht kein Urteil über diese Person im TEXT, ist "strafen" leer und "urteil" false. Erfinde nichts.

Antworte mit genau einer Zeile JSON ohne weiteren Text:
{"urteile": [{"zeichen": [Nummern], "person": Name oder null, "strafen": [Kennungen], "gemildert": ursprüngliche Strafe als Kennung, wenn das Urteil gemildert wurde, sonst null, "beleg": die entscheidenden Worte des Urteils wörtlich aus TEXT, höchstens 25 Wörter, oder null, "urteil": true | false}, …]}
Jedes Zeichen kommt genau einmal vor."""


def rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def geometry(volumes: set[str]) -> dict[str, dict]:
    out = {}
    for f in (ROOT / "readings" / "lines").glob("*.jsonl"):
        if f.stem.replace(" ", "_") in volumes:
            out |= {r["key"]: r for r in rows(f)}
    return out


def beside(page: dict, box: list[int]) -> int | None:
    """The text line a drawing stands beside: on its height, rather to its right (the marks stand left of their text)."""
    x0, y0, x1, y1 = box
    best, n = None, -1
    for poly, text in zip(page["poly"], page["text"]):
        if not text.strip():
            continue
        n += 1
        if not poly:
            continue
        a, b, c, d = min(poly[::2]), min(poly[1::2]), max(poly[::2]), max(poly[1::2])
        mid = (b + d) / 2
        dy = max(0, y0 - mid, mid - y1)
        right = (a + c) / 2 > (x0 + x1) / 2
        cost = 2 * dy + (max(0, a - x1) if right else max(0, x0 - c) + 1500)
        if best is None or cost < best[0]:
            best = (cost, n)
    return best[1] if best else None


def place(finds: Path) -> None:
    from PIL import Image, ImageOps
    from rapidfuzz import fuzz

    found = json.loads(finds.read_text(encoding="utf-8"))
    geo = geometry({re.sub(r"_p\d+$", "", k) for k, _, _ in found})
    spans = defaultdict(list)
    for e in rows(ROOT / "entries" / "entries.jsonl"):
        for k, a, b in e["spans"]:
            spans[k].append((a, b, e["id"]))
    text = {r["key"]: re.sub(r"\W+", " ", r["text"].lower()) for r in rows(ROOT / "readings" / "transkribus-bestand.jsonl")}
    for old in (DIR / "bilder").glob("*.jpg"):
        old.unlink()
    out, seen = [], defaultdict(list)
    for k, box, arten in sorted(found, key=lambda f: (f[0], f[1][1], f[1][0])):
        im = ImageOps.exif_transpose(Image.open(ROOT / "_ingest" / "pages" / f"{k}.jpg")).convert("RGB")
        s = 10000 / im.width
        b = [round(v * s) for v in box]
        line = beside(geo[k], b) if k in geo else None
        entry = next((e for a, z, e in spans[k] if line is not None and a <= line <= z), None)
        n = len(seen[k]) + 1
        rec = {"id": f"{k}_{n}", "key": k, "box": b, "arten": arten, "entry": entry, "line": line, "doppel": None}
        prev = f"{k[:-4]}{int(k[-4:]) - 1:04d}"
        if len(text.get(k, "")) > 150 and fuzz.ratio(text[k], text.get(prev, "")) > 70:      # the opening photographed twice
            same = [r for r in seen[prev] if set(r["arten"]) & set(arten) and abs(r["box"][1] - b[1]) < 1200 and not r.get("_t")]
            if same:
                r = min(same, key=lambda r: abs(r["box"][1] - b[1]) + abs(r["box"][0] - b[0]))
                rec["doppel"], r["_t"] = r["doppel"] or r["id"], True
        rec["doppel"] = CLOSEUP.get(rec["id"], rec["doppel"])
        seen[k].append(rec)
        out.append(rec)
        m = max(12, round(.12 * max(box[2] - box[0], box[3] - box[1])))
        c = im.crop((max(0, box[0] - m), max(0, box[1] - m), min(im.width, box[2] + m), min(im.height, box[3] + m)))
        c.thumbnail((700, 700))
        c.save(DIR / "bilder" / f"{rec['id']}.jpg", quality=84, optimize=True)
    FINDS.write_text("".join(json.dumps({a: v for a, v in r.items() if a != "_t"}, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    print(len(out), "drawings on", len(seen), "pages;", sum(r["doppel"] is not None for r in out), "seen twice;",
          sum(r["entry"] is None for r in out), "without an entry;", Counter(a for r in out for a in r["arten"]))


def texts() -> list[dict]:
    """Per entry with drawings the text to send: the entry with its marks, the other parts of the case, the entry after it."""
    import entries as E
    from ner_entries import window
    from ner_opus import digest

    best = {r["key"]: r["text"] for r in rows(ROOT / "readings" / "beste.jsonl") if r["text"].strip()}
    gt = {p["key"] for p in E.pages() if p["status"] == "GT"}
    with (ROOT / "readings" / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt |= {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    assert not gt & set(best), "Ground Truth page in the best reading"
    lines = E.page_lines("transkribus-bestand,joint")
    es = rows(ROOT / "entries" / "entries.jsonl")
    at = {e["id"]: i for i, e in enumerate(es)}
    case = {}
    for c in rows(ROOT / "entries" / "faelle.jsonl"):
        for p in c["parts"]:
            case.setdefault(p.split("#")[0], set()).update(q.split("#")[0] for q in c["parts"])
    marks = defaultdict(list)
    for r in rows(FINDS):
        if r["entry"] and not r["doppel"]:
            marks[r["entry"]].append(r)

    def body(e: dict, ms: list[dict]) -> str:
        parts = []
        for key, a, b in e["spans"]:
            here = [(i, r) for i, r in enumerate(ms, 1) if r["key"] == key]
            tags = "".join(f"[[ZEICHEN {i}]]" for i, _ in here)
            if key not in best:
                parts.append(tags + "[Seite fehlt]" if key in gt else tags)
                continue
            ln = [x for x, _ in lines[key]]
            s, t = window(ln, best[key], a, b)
            txt = best[key][s:t]
            for i, r in sorted(here, key=lambda x: -x[1]["line"]):
                p = min(max(window(ln, best[key], r["line"], r["line"])[0] - s, 0), len(txt))
                txt = f"{txt[:p]}[[ZEICHEN {i}]]{txt[p:]}"
            parts.append(txt.strip("\n"))
        return "\n".join(p for p in parts if p)

    out = []
    for eid, ms in marks.items():
        e = es[at[eid]]
        main = body(e, ms)
        first, last = main.find("[[ZEICHEN"), main.rfind("[[ZEICHEN")
        main = ("[…]" if first > 6000 else "") + main[max(0, first - 6000):last + 9000]
        others = sorted(case.get(eid, set()) - {eid}, key=at.get)
        near = [x for x in others if abs(at[x] - at[eid]) <= 12][-4:]
        nxt = es[at[eid] + 1] if at[eid] + 1 < len(es) and es[at[eid] + 1]["volume"] == e["volume"] else None
        more = [f"### WEITERER TEXT DESSELBEN FALLS\n{body(es[at[x]], [])[-4000:]}" for x in near]
        if nxt and nxt["id"] not in near:
            more.append(f"### FOLGENDER EINTRAG (gehört meist zu einem anderen Fall)\n{body(nxt, [])[:2500]}")
        plain = re.sub(r"\[\[ZEICHEN \d+\]\]|\[Seite fehlt\]", "", main).strip()
        if len(plain) < 40 and not near:
            continue            # nothing but Ground Truth or an empty reading
        msg = "\n\n".join([f"TEXT (Band {e['volume']}):\n{main}"] + more)
        out.append({"id": eid, "text": msg, "digest": digest(msg + " ".join(r["id"] for r in ms)), "marks": [r["id"] for r in ms]})
    return out


def ask(parallel: int, limit: int) -> None:
    from faelle import MODEL, claude, run
    from regest_opus import quote

    known = {s["id"] for s in json.loads(VOC.read_text(encoding="utf-8"))["strafen"]}
    done = {r["id"]: r["digest"] for r in rows(ANSWERS)}
    todo = [t for t in texts() if done.get(t["id"]) != t["digest"]]
    print(len(todo), "entries to ask")

    def work(t: dict):
        d = claude(SYS, t["text"])
        a = d["result"]
        x = json.loads(a[a.index("{"):a.rindex("}") + 1])
        ids = sorted(n for u in x["urteile"] for n in u["zeichen"])
        assert ids == list(range(1, len(t["marks"]) + 1)), f"{t['id']}: marks {ids} of {len(t['marks'])}"
        us = [{"zeichen": [t["marks"][n - 1] for n in u["zeichen"]], "person": u.get("person"),
               "strafen": [s for s in u["strafen"] if s in known], "gemildert": u.get("gemildert") if u.get("gemildert") in known else None,
               "beleg": quote(u.get("beleg"), re.sub(r"\[\[ZEICHEN \d+\]\]", "", t["text"])), "urteil": bool(u["urteil"])} for u in x["urteile"]]
        return [{"id": t["id"], "digest": t["digest"], "model": MODEL, "urteile": us}], ANSWERS, d.get("total_cost_usd") or 0

    run(todo[:limit] if limit else todo, work, parallel)


def groups(blind: bool = False) -> list[dict]:
    """One group per sentence with all its drawings, picture and text side by side; blind: without what was looked up."""
    voc = json.loads(VOC.read_text(encoding="utf-8"))
    means = {a["id"]: set(a["strafen"]) for a in voc["arten"]}
    shown = set().union(*means.values())
    es = {e["id"]: e for e in rows(ROOT / "entries" / "entries.jsonl")}
    finds = {r["id"]: r for r in rows(FINDS) if not r["doppel"]}
    ans = {r["id"]: r["urteile"] for r in rows(ANSWERS)}
    seen = {r["zeichen"][0]: r for r in ([] if blind else rows(SEEN))}
    taken = {z for r in seen.values() for z in r["zeichen"]}
    assert taken <= set(finds), taken - set(finds)
    by = defaultdict(list)
    for r in finds.values():
        by[r["entry"] or r["key"]].append(r["id"])
    out = []
    for eid, ids in by.items():
        us = [u | {"zeichen": [z for z in u["zeichen"] if z in finds]} for u in ans.get(eid, [])]
        own = [r for r in seen.values() if r["zeichen"][0] in ids]           # looked up on the image: groups of their own
        same = {tuple(sorted(u["zeichen"])): u for u in us}
        us = [u | {"zeichen": [z for z in u["zeichen"] if z not in taken]} for u in us]
        us = [u for u in us if u["zeichen"]]
        for r in own:
            u = same.get(tuple(sorted(r["zeichen"])), {})
            us.append({"zeichen": r["zeichen"], "person": r.get("person") or u.get("person"), "strafen": r["strafen"], "urteil": True,
                       "gemildert": r.get("gemildert"), "beleg": None if r.get("beleg") is False else u.get("beleg"), "entry": r.get("entry"), "befund": r["befund"], "bild": True})
        rest = [i for i in ids if i not in taken | {z for u in us for z in u["zeichen"]}]
        if rest:
            us.append({"zeichen": rest, "person": None, "strafen": [], "gemildert": None, "beleg": None, "urteil": False})
        for u in us:
            g = {"id": u["zeichen"][0], "entry": u.get("entry") or (eid if eid in es else None), "zeichen": u["zeichen"], "person": u["person"],
                 "arten": [a["id"] for a in voc["arten"] if any(a["id"] in finds[z]["arten"] for z in u["zeichen"])],
                 "text": u["strafen"] if u["urteil"] else [], "gemildert": u.get("gemildert"), "beleg": u["beleg"],
                 "befund": u.get("befund", ""), "bild": u.get("bild", False)}
            pic, txt = [means[a] for a in g["arten"] if means[a]], set(g["text"])
            if not txt or not pic:
                g["stand"] = "ohne"
            elif any(not m & txt for m in pic):
                g["stand"] = "anders"
            else:
                g["stand"] = "gleich" if not (txt & shown) - set().union(*pic) else "mehr"
            out.append(g)
    return sorted(out, key=lambda g: g["id"])


def build(out: Path) -> None:
    if not FINDS.exists():
        return
    voc = json.loads(VOC.read_text(encoding="utf-8"))
    es = {e["id"]: e for e in rows(ROOT / "entries" / "entries.jsonl")}
    finds = {r["id"]: r for r in rows(FINDS)}
    gs = groups()
    vols = defaultdict(lambda: {"n": 0, "years": []})
    data = []
    for g in gs:
        e = es.get(g["entry"]) or {}
        vol = re.sub(r"_p\d+$", "", finds[g["id"]]["key"]).replace("_", " ")
        vols[vol]["n"] += len(g["zeichen"])
        if e.get("year"):
            vols[vol]["years"].append(e["year"])
        data.append({"id": g["id"], "band": vol, "jahr": e.get("year"), "titel": g["person"] or e.get("title") or "", "arten": g["arten"],
                     "text": g["text"], "daten": [s for s in e.get("sanktionen") or [] if s != "unbekannt"], "stand": g["stand"],
                     **{k: g[k] for k in ("gemildert", "beleg", "befund", "bild") if g.get(k)},
                     "bilder": [{"id": z, "key": finds[z]["key"], "arten": finds[z]["arten"], "w": finds[z]["box"][2] - finds[z]["box"][0],
                                 "h": finds[z]["box"][3] - finds[z]["box"][1]} for z in g["zeichen"]]})
    tax = json.loads((ROOT / "taxonomy" / "delikte.json").read_text(encoding="utf-8"))
    pics = [r for r in finds.values() if not r["doppel"]]
    ys = sorted(y for v in vols.values() for y in v["years"])
    grob = {x["id"]: x["grob"] for x in voc["strafen"]}
    sense = {a["id"]: {grob[x] for x in a["strafen"]} for a in voc["arten"]}
    drawn = defaultdict(set)            # entry -> the kinds of sentence its drawings stand for
    for g in gs:
        for a in g["arten"]:
            drawn[g["entry"]] |= sense[a]
    count = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for e in es.values():
        for x in set(e.get("sanktionen") or []) & set(RUECK):
            count[e["volume"]][x][0] += x in drawn[e["id"]]
            count[e["volume"]][x][1] += 1
    baende = [{"v": v, "n": x["n"], "s": count[v], "jahre": "–".join(map(str, sorted({min(x["years"]), max(x["years"])}))) if x["years"] else ""} for v, x in sorted(vols.items())]
    before = Counter(g["stand"] for g in groups(blind=True))
    before = [before["gleich"] + before["mehr"], before["gleich"] + before["mehr"] + before["anders"]]
    (out / "zeichen.json").write_text(json.dumps({"arten": voc["arten"], "strafen": voc["strafen"], "sanktionen": {d["id"]: d["label"] for d in tax["sanktionen"]},
                                                  "gruppen": data, "baende": baende, "rueck": RUECK, "bilder": len(pics), "doppel": len(finds) - len(pics), "blind": before,
                                                  "von": ys[0] if ys else None, "bis": ys[-1] if ys else None},
                                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["datei", "seite", "x0", "y0", "x1", "y1", "bild", "eintrag", "jahr", "person", "strafen_text", "strafen_eintrag", "stand", "beleg", "befund", "doppel_von"])
    of = {z: g for g in gs for z in g["zeichen"]}
    for r in finds.values():
        g = of.get(r["id"]) or of.get(r["doppel"]) or {}
        e = es.get(r["entry"]) or {}
        w.writerow([f"{r['id']}.jpg", r["key"], *r["box"], " ".join(r["arten"]), r["entry"] or "", e.get("year") or "", g.get("person") or "",
                    " ".join(g.get("text", [])), " ".join(e.get("sanktionen") or []), g.get("stand", ""), g.get("beleg") or "", g.get("befund", ""), r["doppel"] or ""])
    table = "﻿" + buf.getvalue()
    (out / "zeichnungen.csv").write_text(table, encoding="utf-8")
    (out / "zeichnungen").mkdir(exist_ok=True)
    with zipfile.ZipFile(out / "zeichnungen.zip", "w", zipfile.ZIP_STORED) as z:
        z.writestr("zeichnungen.csv", table)
        for r in finds.values():
            f = DIR / "bilder" / f"{r['id']}.jpg"
            z.write(f, f"bilder/{f.name}")
            (out / "zeichnungen" / f.name).write_bytes(f.read_bytes())
    print(f"{len(pics)} drawings in {len(gs)} groups:", dict(Counter(g["stand"] for g in gs)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["place", "ask", "build"])
    ap.add_argument("finds", nargs="?", type=Path)
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "place":
        place(a.finds)
    elif a.cmd == "ask":
        ask(a.parallel, a.limit)
    else:
        build(ROOT / "site" / "data")
