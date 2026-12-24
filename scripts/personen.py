"""Person register of the Berner Turmbücher, from the best texts there are.

    python scripts/personen.py texts      # entry texts → _ingest/personen/texts.jsonl (not in git)
    python scripts/personen.py extract    # persons per entry (qwen3.8) → entries/personen_extract.jsonl
    python scripts/personen.py build      # → register/personen_register.json

**Which entries.** Every entry with at least one page that is marked as Ground
Truth in Transkribus or has a reading by Claude Fable
(``readings/claude-fable-5-2.jsonl``). More than half of the marked pages turned
out to be plain model output (``scripts/gt_pruefung.py``, 17.12.2026); their
entries stay in the register, as ``maschine``, until Fable has read them. Its text is put
together page by page from the best text of that page:

* ``gt`` — the checked Ground Truth (``_ingest/vorbehalt/gt_fassungen.jsonl``
  where the corrected version stands in another collection, else
  ``_ingest/pagexml``). Tobias Hodel decided on 14.12.2026 that the person names read
  there are published now, although the Ground Truth itself stays withheld until
  1.7.2027 (``scripts/vorbehalt.py``): only names, origins, offices and roles
  leave this script, never the page text;
* ``fable`` — the best reading (``readings/beste.jsonl``: the joint reading with
  Fable as a further vote);
* ``maschine`` — elsewhere a recognition run: on wrongly marked pages the latest
  one in 187323, on all others the published text the entry was cut from.

Entries are cut by line numbers of the published text. Where the Ground Truth has
other lines, the cut is carried over by aligning the two
texts character by character and snapping to the nearest line break.

**Extraction.** One call per entry to qwen3.8-27b (scripts/llm.py, open model on
the University of Bern's GPUStack): every person named, in the spelling of the
source, with given name, surname, origin, office or trade, role and the
relations the text states (wife of, son of, servant of). Answers are kept per
text fingerprint, so an entry is asked again only when its text changes.

**All entries without Ground Truth behind them** come from two sources. First the persons of the description compared
with the best reading (``entries/revision.jsonl``, scripts/regest_opus.py): name, role, origin, office;
basis ``erschliessung``, no relations. Then the names marked on their pages that this list does not
have (a name at least 75 % alike counts as a spelling of the listed person; ``entries/namen.jsonl``, scripts/ner_entries.py): name, and origin where the text gives it
directly after the name; role ``genannt``, basis ``auszeichnung``.

**Register.** ``build`` groups the mentions into persons, conservatively: two
mentions are one person only when the folded full name is the same and
* they stand in the same entry or in an entry and its continuation, or
* the folded origin is the same (and given) and the years lie at most
  ``SAME_YEARS`` apart.
Everything else stays apart: two men called Hans Müller are two records unless
the source ties them together. The folding and the name key are those of
vernetzte-vormoderne (``vv/common.py``), so the joint index blocks these
persons as it blocks its other sources.

**Matching.** With ``--vv <checkout of thodel/vernetzte-vormoderne>`` the build
compares every person with the registers there (SSRQ, Königsfelden, St. Galler
and Thuner Missiven, Bullinger) by the joint index's own rules
(``vv/link.py:person_pair``): ``wahrscheinlich`` = a form identical after folding,
attestation years that fit one life, and a shared place or first years at most
10 apart; ``möglich`` = surname and first given name agree and the years fit (a
record without years counts only with a shared place). Nothing is merged: every
match is a candidate with its rule, never an identity (docs/verknuepfung.md
there: «merge only when certain»).
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rapidfuzz.distance import Levenshtein

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

WORK = ROOT / "_ingest" / "personen"
TEXTS = WORK / "texts.jsonl"
EXTRACT = ROOT / "entries" / "personen_extract.jsonl"
OUT = ROOT / "register" / "personen_register.json"
WORKERS = 4
MAX_CHARS = 12000
SAME_YEARS = 15
SITE = "https://dhbern.github.io/turmbuecher-data/"

SYSTEM = """Du erschliesst die Personen in einem Eintrag aus einem Berner Turmbuch (Verhörprotokolle der Berner Obrigkeit, 16.–18. Jahrhundert, frühneuhochdeutsch). Der Text kann Lesefehler enthalten; lies über sie hinweg, aber erfinde nichts.

Nenne JEDE Person, die mit Namen genannt ist (auch Zeugen, Opfer, Amtsleute, Angehörige, Dienstherren), einmal; dieselbe Person mit verschiedenen Schreibweisen ist eine Person. Personen ohne Namen («ein Knecht», «die Frau») nur, wenn der Text sie über eine genannte Person bestimmt («des Hans Müllers Frau»).

Antworte nur mit JSON: {"personen": [{
 "name": voller Name, wie er im Text steht (Schreibung der Quelle, nur Gross-/Kleinschreibung angeglichen),
 "formen": [weitere Schreibweisen derselben Person im Text],
 "vorname": Vorname(n) wie im Text oder null,
 "nachname": Familienname bzw. Beiname wie im Text oder null,
 "geschlecht": "m" | "w" | "u",
 "herkunft": Herkunftsort wie im Text («von Signauw») ohne «von», oder null,
 "beruf": Beruf, Amt oder Stand wie im Text, oder null,
 "rolle": "beschuldigt" | "opfer" | "zeuge" | "amtsperson" | "angehoerig" | "andere",
 "beziehungen": [{"art": "ehefrau" | "ehemann" | "witwe" | "sohn" | "tochter" | "vater" | "mutter" | "bruder" | "schwester" | "knecht" | "magd" | "meister" | "andere", "von": Name der anderen Person}]
}]}
Ohne Personen: {"personen": []}"""


# ---------- inputs ----------
def jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def tsv(name: str) -> list[dict]:
    with (ROOT / "readings" / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def gt_keys() -> set[str]:
    return {r["key"] for r in tsv("vorbehalt.tsv") if (r.get("ground_truth") or "").strip()}


def lines_of(name: str) -> dict[str, list[str]]:
    return {r["key"]: r["text"].split("\n") for r in jsonl(ROOT / "readings" / f"{name}.jsonl")
            if (r.get("text") or "").strip()}


def carry_cut(src: list[str], dst: list[str], a: int, b: int) -> list[str]:
    """Lines a..b of ``src`` as they stand in ``dst`` (another text of the same page)."""
    if len(src) == len(dst):
        return dst[a:b + 1]
    s, d = "\n".join(src), "\n".join(dst)
    start = sum(len(x) + 1 for x in src[:a])
    end = sum(len(x) + 1 for x in src[:b + 1]) - 1
    m = [0] * (len(s) + 1)          # position in s → position in d
    for tag, i1, i2, j1, j2 in Levenshtein.opcodes(s, d):
        for k in range(i1, i2 + 1):
            m[k] = j1 + (min(k - i1, j2 - j1) if tag != "insert" else 0)
    ds, de = m[start], m[min(end, len(s))]
    ds = d.rfind("\n", 0, ds + 1) + 1 if a else 0                     # snap to line starts / ends
    if b + 1 >= len(src):
        de = len(d)
    else:
        nl = d.find("\n", max(de - 1, ds))
        de = len(d) if nl < 0 else nl
    return d[ds:de].split("\n")


# ---------- texts ----------
def texts(args) -> None:
    import vorbehalt as V
    gt = gt_keys()
    marked = {r["key"] for r in tsv("vorbehalt.tsv") if r["gt_in"]}
    other = {r["key"]: r["lines"] for r in jsonl(ROOT / "_ingest" / "vorbehalt" / "gt_fassungen.jsonl")}
    own = lambda k: [x for x in V.text_of(ROOT / "_ingest" / "pagexml" / f"{k}.xml").split("\n") if x]     # noqa: E731
    fable = {r["key"] for r in jsonl(ROOT / "readings" / "claude-fable-5-2.jsonl")}
    pub = lines_of("transkribus-bestand")
    joint = lines_of("joint")
    beste = lines_of("beste")
    years = {}
    out = []
    for e in jsonl(ROOT / "entries" / "entries.jsonl"):
        if e.get("kind") in ("leer", "register", "titel"):
            continue
        keys = [k for k, _, _ in e["spans"]]
        if not any(k in marked or k in fable for k in keys):
            continue
        parts, basis = [], collections.Counter()
        for key, a, b in e["spans"]:
            base = pub.get(key) or joint.get(key) or []
            if key in gt:
                parts += carry_cut(base, other.get(key) or own(key), a, b)
                basis["gt"] += 1
            elif key in beste and len(beste[key]) == len(base):
                parts += beste[key][a:b + 1]
                basis["fable"] += 1
            else:
                run = own(key) if key in marked else []
                parts += carry_cut(base, run, a, b) if run else base[a:b + 1]
                basis["maschine"] += 1
        text = "\n".join(x for x in parts if x.strip())
        years[e["id"]] = e.get("year")
        out.append({"id": e["id"], "volume": e["volume"], "year": e.get("year"), "fortsetzung": bool(e.get("fortsetzung")),
                    "basis": dict(basis), "sha": sha(text), "text": text})
    WORK.mkdir(parents=True, exist_ok=True)
    with TEXTS.open("w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    c = collections.Counter(next(iter(r["basis"])) if len(r["basis"]) == 1 else "gemischt" for r in out)
    print(f"{len(out)} entries → {TEXTS.relative_to(ROOT)}; basis: {dict(c)}")


# ---------- extract ----------
def parse_answer(llm, raw: str) -> dict:
    """The model's JSON; failing that, the same without trailing commas; failing
    that, every complete person object up to where a long answer broke off or
    began to repeat itself (duplicates dropped)."""
    try:
        return llm.parse_json(raw)
    except ValueError:
        pass
    raw = re.sub(r",(\s*[\]}])", r"\1", re.sub(r"<think>.*?</think>", "", raw, flags=re.S))
    try:
        return llm.parse_json(raw)
    except ValueError:
        pass
    i = raw.find("[", raw.find('"personen"'))
    if i < 0:
        raise ValueError("no personen list")
    dec, out, seen = json.JSONDecoder(), [], set()
    i += 1
    while True:
        j = raw.find("{", i)
        if j < 0:
            break
        try:
            obj, i = dec.raw_decode(raw, j)
        except json.JSONDecodeError:
            break
        k = json.dumps(obj, sort_keys=True, ensure_ascii=False)
        if isinstance(obj, dict) and k not in seen:
            seen.add(k)
            out.append(obj)
    if not out:
        raise ValueError("nothing salvageable")
    return {"personen": out, "salvaged": True}


def extract(args) -> None:
    import llm
    rows = jsonl(TEXTS)
    have = {r["sha"] for r in jsonl(EXTRACT) if "error" not in r}
    todo = [r for r in rows if r["sha"] not in have and r["text"].strip()]
    if args.limit:
        todo = todo[:args.limit]
    lock, n = threading.Lock(), [0, 0]
    print(f"{len(rows)} entries, {len(todo)} to ask ({llm.MODEL})", flush=True)

    def one(r: dict) -> None:
        text = r["text"] if len(r["text"]) <= MAX_CHARS else r["text"][:MAX_CHARS] + "\n[…]"
        try:
            ans = parse_answer(llm, llm.chat(SYSTEM, f"EINTRAG ({r['volume']}):\n{text}", args.max_tokens))
            if not isinstance(ans, dict) or not isinstance(ans.get("personen"), list):
                raise ValueError("no personen list")
            rec = {"id": r["id"], "sha": r["sha"], "basis": r["basis"], "model": llm.MODEL, "personen": ans["personen"],
                   **({"salvaged": True} if ans.get("salvaged") else {})}
        except Exception as exc:  # noqa: BLE001
            rec, n[1] = None, n[1] + 1
            print(f"  {r['id']}: {repr(exc)[:150]}", file=sys.stderr, flush=True)
        with lock:
            if rec:
                with EXTRACT.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n[0] += 1
            if n[0] % 50 == 0:
                print(f"extract: {n[0]}/{len(todo)} ({n[1]} failed)", flush=True)

    with ThreadPoolExecutor(args.workers) as ex:
        list(ex.map(one, todo))
    print(f"extract: {len(todo)} asked, {n[1]} failed", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("texts")
    x = sub.add_parser("extract")
    x.add_argument("--limit", type=int, default=0)
    x.add_argument("--workers", type=int, default=WORKERS)
    x.add_argument("--max-tokens", type=int, default=3000, help="raise for long entries whose answer was cut off")
    b = sub.add_parser("build")
    b.add_argument("--vv", type=Path, default=None, help="checkout of thodel/vernetzte-vormoderne")
    args = ap.parse_args()
    {"texts": texts, "extract": extract, "build": build}[args.cmd](args)


# ---------- build ----------
TITLES = re.compile(r"^(?:herr[n]?|her|meister|mr\.?|junker|jungkher|frau|fr\.|sant|st\.|gro[sß]+w(?:e[iy]bel)?[:.]?|"
                    r"gr\.|weibel|we[iy]bel|venner|seckelm(?:eister)?[:.]?|schulthei[sß]+|landvogt|vogt)\s+", re.I)

PARTICLE = re.compile(r"(?:vonn?|vom|v\.|de|du|des|zu[mr]?|zů[mr]?|am|im|jm|in der|uff?|ab)\s", re.I)


def clean_name(s) -> str:
    s = " ".join(str(s or "").replace("¬", "").split())
    while True:
        t = TITLES.sub("", s)
        if t == s:
            return s
        s = t


def same_person_form(form: str, name: str, fold, forenames=frozenset()) -> bool:
    """A further spelling the model gives is kept only when it shares a folded word other than a
    common forename with the name or comes close to it as a whole (a stray word such as
    «winckhöüff» is not, nor «Heinrich Cuntz» for «Heinrich Mihrt»)."""
    if not form or form == name:
        return False
    fw, nw = set(fold(form).split()), set(fold(name).split())
    return bool((fw & nw) - forenames) or Levenshtein.normalized_similarity(fold(form), fold(name)) >= 0.7


def vv_tools(path: Path):
    """fold, name_key, person_pair and the sources of the joint index (vernetzte-vormoderne)."""
    sys.path.insert(0, str(path))
    from vv.common import NORM, SOURCES, fold, name_key, read_jsonl
    from vv.link import BLOCK_MAX, person_pair
    return fold, name_key, person_pair, BLOCK_MAX, {s: read_jsonl(NORM / s / "persons.jsonl") for s in SOURCES if s != "turm"}


class Union:
    def __init__(self, n: int):
        self.p = list(range(n))

    def find(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def join(self, a: int, b: int) -> None:
        self.p[self.find(a)] = self.find(b)


def build(args) -> None:
    vv = args.vv or Path.home() / "Repos" / "vernetzte-vormoderne"
    fold, name_key, person_pair, block_max, others = vv_tools(vv)
    texts = {r["id"]: r for r in jsonl(TEXTS)}
    # without Ground Truth behind it, the revised description (best reading) is the better source
    revised = {r["id"] for r in jsonl(ROOT / "entries" / "revision.jsonl")}
    ext = {}
    for r in jsonl(EXTRACT):                      # latest answer per entry whose text is unchanged
        if r["id"] in texts and r["sha"] == texts[r["id"]]["sha"] and ("gt" in texts[r["id"]]["basis"] or r["id"] not in revised):
            ext[r["id"]] = r

    # forenames: words the model gave as a first name at least five times
    given = collections.Counter(fold(str(p.get("vorname") or "")).split()[0] for r in ext.values() for p in r["personen"]
                                if isinstance(p, dict) and fold(str(p.get("vorname") or "")).strip())
    forenames = frozenset(w for w, n in given.items() if n >= 5)

    # mentions
    M, skipped = [], collections.Counter()
    for eid, r in ext.items():
        t = texts[eid]
        for p in r["personen"]:
            if not isinstance(p, dict):
                continue
            name = clean_name(p.get("name"))
            last = clean_name(p.get("nachname"))
            if not name or not last or len(name.split()) < 2:
                skipped["ohne Familien- oder Beinamen"] += 1
                continue
            full = fold(name)
            if not full or len(full) < 4:
                skipped["zu kurz"] += 1
                continue
            M.append({"entry": eid, "volume": t["volume"], "year": t["year"], "cont": t["fortsetzung"],
                      "name": name, "forms": [f for f in map(clean_name, p.get("formen") or []) if same_person_form(f, name, fold, forenames)],
                      "full": full, "origin": clean_name(p.get("herkunft")), "office": clean_name(p.get("beruf")),
                      "role": p.get("rolle") or "andere", "sex": p.get("geschlecht") or "u",
                      "rel": [x for x in p.get("beziehungen") or [] if isinstance(x, dict) and x.get("von")],
                      "basis": next(iter(t["basis"])) if len(t["basis"]) == 1 else "gemischt"})

    # all other entries: the persons of the revised description, then the further names marked on their pages
    more = {r["id"]: r["per"] for r in jsonl(ROOT / "entries" / "namen.jsonl")}
    n_tagged = 0
    for e in jsonl(ROOT / "entries" / "entries.jsonl"):
        told = (e.get("personen") or []) if e.get("revision") else []
        if e["id"] in ext or e.get("kind") in ("leer", "register", "titel") or not (told or e["id"] in more):
            continue
        n_tagged += 1
        listed = {name_key(clean_name(p["name"])) for p in told}
        found = [(p["name"], p.get("herkunft"), p) for p in told]
        near = collections.defaultdict(list)    # the source's spelling of a person the description lists: a form, not a second person
        for form, origin in more.get(e["id"], []):
            name = clean_name(form)
            if name_key(name) in listed:
                continue
            best = max(((Levenshtein.normalized_similarity(fold(name), fold(clean_name(p["name"]))), i) for i, p in enumerate(told)), default=(0, 0))
            if best[0] >= 0.75:
                near[best[1]].append(name)
            else:
                found.append((form, origin, None))
        for i, (form, origin, p) in enumerate(found):
            name = clean_name(form)
            # «von Erlach» names a family, «Hans, v. Tärni» a list entry: no person to follow
            if not all(name_key(name)) or len(fold(name)) < 4 or "," in name or PARTICLE.match(name):
                skipped["ohne Familien- oder Beinamen"] += 1
                continue
            M.append({"entry": e["id"], "volume": e["volume"], "year": e.get("year"), "cont": bool(e.get("fortsetzung")),
                      "name": name, "forms": [f for f in near[i] if f != name] if p else [], "full": fold(name), "origin": clean_name(origin), "office": clean_name(p.get("beruf")) if p else "",
                      "role": p["rolle"] if p else "genannt", "sex": p["geschlecht"] if p else "u", "rel": [],
                      "basis": "erschliessung" if p else "auszeichnung"})

    # group: same folded name in one entry, in a continuation of the same volume, or with the same origin nearby
    u = Union(len(M))
    by_full = collections.defaultdict(list)
    for i, m in enumerate(M):
        by_full[m["full"]].append(i)
    reasons = collections.Counter()
    for full, idx in by_full.items():
        for x in range(len(idx)):
            for y in range(x + 1, len(idx)):
                a, b = M[idx[x]], M[idx[y]]
                if a["entry"] == b["entry"]:
                    why = "eintrag"
                elif a["volume"] == b["volume"] and (a["cont"] or b["cont"]) and a["year"] and b["year"] and abs(a["year"] - b["year"]) <= 2:
                    why = "fortsetzung"
                elif (a["origin"] and fold(a["origin"]) == fold(b["origin"]) and a["year"] and b["year"]
                      and abs(a["year"] - b["year"]) <= SAME_YEARS):
                    why = "herkunft"
                else:
                    continue
                if u.find(idx[x]) != u.find(idx[y]):
                    reasons[why] += 1
                u.join(idx[x], idx[y])
    groups = collections.defaultdict(list)
    for i in range(len(M)):
        groups[u.find(i)].append(M[i])

    persons = {}
    for ms in groups.values():
        ms.sort(key=lambda m: (m["year"] or 9999, m["entry"]))
        names = collections.Counter(m["name"] for m in ms)
        forms = sorted(set(names) | {f for m in ms for f in m["forms"]})
        # the id comes from a mention the model extracted, if there is one: adding tagged names keeps old ids
        head = min(ms, key=lambda m: m["basis"] in ("erschliessung", "auszeichnung"))
        # … and for a described person the source's spelling, which the tagged name had its id from
        spelt = fold(head["forms"][0]) if head["basis"] == "erschliessung" and head["forms"] else head["full"]
        pid = "tb-" + sha(head["entry"] + "|" + spelt)[:10]
        if pid in persons:
            pid = "tb-" + sha(head["entry"] + "|" + head["full"] + "|2")[:10]
        ys = [m["year"] for m in ms if m["year"]]
        persons[pid] = {
            "id": pid, "name": names.most_common(1)[0][0], "forms": forms,
            "years": [min(ys), max(ys)] if ys else None,
            "sex": collections.Counter(m["sex"] for m in ms).most_common(1)[0][0],
            "roles": dict(collections.Counter(m["role"] for m in ms)),
            "places": sorted({m["origin"] for m in ms if m["origin"]}),
            "offices": sorted({m["office"] for m in ms if m["office"]}),
            "entries": sorted({m["entry"] for m in ms}),
            "basis": dict(collections.Counter(m["basis"] for m in ms)),
            "_ms": ms,
        }
    # relations, resolved to persons of the same entry where the name matches
    in_entry = collections.defaultdict(dict)
    for pid, p in persons.items():
        for m in p["_ms"]:
            in_entry[m["entry"]][m["full"]] = pid
    for pid, p in persons.items():
        rel = []
        for m in p["_ms"]:
            for x in m["rel"]:
                other = in_entry[m["entry"]].get(fold(clean_name(x["von"])))
                rel.append({"art": x.get("art") or "andere", "von": clean_name(x["von"]), **({"id": other} if other and other != pid else {}),
                            "entry": m["entry"]})
        p["relations"] = rel

    # candidates in the joint index's registers
    blocks = collections.defaultdict(list)
    for src, recs in others.items():
        for r in recs:
            k = name_key(r["name"])
            if k[0] and k[1]:
                blocks[k].append(r)
            for f in r.get("forms") or []:
                kf = name_key(f)
                if kf != k and kf[0] and kf[1]:
                    blocks[kf].append(r)
    # a form whose surname-ish part is a common forename («Hans Jacob», «Hans Rudolff») names nobody in
    # particular: it is shown in the register but not matched against the other projects
    grades, big, bare = collections.Counter(), 0, 0
    for p in persons.values():
        forms = [f for f in p["forms"] if not set(name_key(f)[0].split()) <= forenames]
        p["match_forms"] = forms                 # the forms the joint index may match on (vernetzte-vormoderne)
        if not forms:
            bare += 1
            p["cands"] = []
            p.pop("_ms", None)
            continue
        keys = {name_key(f) for f in forms} - {("", "")}
        seen, cands = set(), []
        for k in keys:
            blk = blocks.get(k, [])
            if len(blk) > block_max:
                big += 1
                continue
            for r in blk:
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                me = {"forms": forms, "years": p["years"], "places": p["places"]}
                g = person_pair(me, r)
                if not g:
                    continue
                grade, rule = g
                if grade == "möglich" and "jahre" not in rule and not (set(map(fold, p["places"])) & set(map(fold, r.get("places") or []))):
                    continue                     # no years on one side and no shared place: too weak
                cands.append({"id": r["id"], "source": r["source"], "label": r["name"], "years": r.get("years"),
                              "grade": grade, "rule": rule, "url": r.get("url"),
                              **({"ids": r["ids"]} if r.get("ids") else {})})
                grades[(r["source"], grade)] += 1
        cands.sort(key=lambda c: (c["grade"] != "wahrscheinlich", c["source"], c["label"]))
        p["cands"] = cands
        del p["_ms"]

    out = {"version": 1, "stand": __import__("datetime").date.today().isoformat(),
           "regeln": {"same_years": SAME_YEARS, "vv": "thodel/vernetzte-vormoderne vv/link.py:person_pair"},
           "zaehlung": {"erwaehnungen": len(M), "personen": len(persons), "eintraege": len(ext) + n_tagged, "eintraege_erschliessung_auszeichnung": n_tagged,
                        "uebersprungen": dict(skipped), "zusammengefuehrt": dict(reasons),
                        "kandidaten": {f"{s}:{g}": n for (s, g), n in sorted(grades.items())},
                        "personen_mit_kandidat": sum(1 for p in persons.values() if p["cands"]),
                        "grosse_bloecke": big, "nur_vornamen_ohne_abgleich": bare},
           "persons": dict(sorted(persons.items(), key=lambda kv: (*name_key(kv[1]["name"]), kv[0])))}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["zaehlung"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
