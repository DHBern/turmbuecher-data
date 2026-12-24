"""The names of the entity recognition per entry → entries/namen.jsonl.

    python scripts/ner_entries.py

entities/*.jsonl marks names on pages; an entry is a run of lines of the published text
(entries/entries.jsonl, ``spans``). The cut is carried over to the text the names were marked
on (as in scripts/personen.py, carry_cut). A name belongs to the entry in which it begins.
Output: {"id", "per": [[form in the source, origin or null], …], "orte": [normalised form, …]},
each form once (names turned round and without the genitive -s, see person_name()). The origin is the place marked directly after the name with «von», «v.», «us», «de»
between them and nothing else («Hans Müller von Belp»), in its normalised form.
scripts/places.py and scripts/register.py read it next to the persons and places of the entries.
"""
import json
import re
from pathlib import Path

from rapidfuzz.distance import Levenshtein

ROOT = Path(__file__).resolve().parent.parent

FROM = re.compile(r"[\s,]*(?:von|vonn|vo\u0304|v\.?|vß|vs|us|uß|auß|aus|de|d')[\s¬]*", re.I)


def jsonl(p: str) -> list[dict]:
    return [json.loads(x) for x in (ROOT / p).open(encoding="utf-8")]


def window(src: list[str], text: str, a: int, b: int) -> tuple[int, int]:
    """Lines a..b of ``src`` as a stretch of characters in ``text``."""
    dst = text.split("\n")
    if a <= 0 and b + 1 >= len(src):
        return 0, len(text)
    if len(src) == len(dst):
        s = sum(len(x) + 1 for x in dst[:a])
        return s, s + sum(len(x) + 1 for x in dst[a:b + 1])
    s = "\n".join(src)
    marks = [sum(len(x) + 1 for x in src[:a]), min(len(s), sum(len(x) + 1 for x in src[:b + 1]))]
    got = [0, len(text)]
    for tag, i1, i2, j1, j2 in Levenshtein.opcodes(s, text):
        for n, m in enumerate(marks):
            if i1 <= m <= i2 and i2 > i1:
                got[n] = j1 + min(m - i1, j2 - j1)
    start = text.rfind("\n", 0, got[0] + 1) + 1 if a > 0 else 0
    if b + 1 >= len(src):
        return start, len(text)
    end = text.rfind("\n", 0, got[1] + 1) + 1
    return start, max(start, end)


def form(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[¬=-]\s*\n\s*", "", text).replace("\n", " ")).strip(" .,;:")


def person_name(e: dict) -> str:
    """The person's name as the source spells it, in the order forename, surname and without the genitive -s,
    where the normalised form says so: «Küpfer, Daniel» → «Daniel Küpfer», «Hans Tilliers» → «Hans Tillier»."""
    s, n = form(e["text"]), e.get("norm") or ""
    if not n:
        return s
    if s.count(",") == 1:
        last, first = (x.strip() for x in s.split(","))
        turned = f"{first} {last}"
        near = Levenshtein.normalized_similarity
        if first and last and near(turned.lower(), n.lower()) > near(s.replace(",", "").lower(), n.lower()):
            s = turned
    if len(s.split()) > 1 and s[-1] == "s" and s[-2:] != "ss" and n[-1] not in "szßx":
        s = s[:-1]
    return s


def main() -> None:
    texts, ents = {}, {}
    for name in ("joint", "beste"):
        read = {r["key"]: r["text"] for r in jsonl(f"readings/{name}.jsonl")}
        for r in jsonl(f"entities/{name}.jsonl"):
            texts[r["key"]], ents[r["key"]] = read[r["key"]], r["entities"]
    base = {r["key"]: r["text"].split("\n") for f in ("joint", "transkribus-bestand") for r in jsonl(f"readings/{f}.jsonl")
            if (r.get("text") or "").strip()}
    n = [0, 0, 0]
    with (ROOT / "entries" / "namen.jsonl").open("w", encoding="utf-8") as fh:
        for e in jsonl("entries/entries.jsonl"):
            per, orte = {}, {}
            for key, a, b in e["spans"]:
                if key not in ents:
                    continue
                s, t = window(base.get(key, [""]), texts[key], a, b)
                for i, x in enumerate(ents[key]):
                    if not s <= x["start"] < t:
                        continue
                    if x["type"] == "place":
                        orte[x.get("norm") or form(x["text"])] = 1
                    elif x["type"] == "per":
                        y = ents[key][i + 1] if i + 1 < len(ents[key]) else None
                        near = y and y["type"] == "place" and FROM.fullmatch(texts[key][x["end"]:y["start"]])
                        per[person_name(x)] = per.get(person_name(x)) or (y.get("norm") or form(y["text"]) if near else None)
            if per or orte:
                fh.write(json.dumps({"id": e["id"], "per": list(per.items()), "orte": list(orte)}, ensure_ascii=False) + "\n")
                n = [n[0] + 1, n[1] + len(per), n[2] + len(orte)]
    print(f"{n[0]} entries, {n[1]} person forms, {n[2]} place forms")


if __name__ == "__main__":
    main()
