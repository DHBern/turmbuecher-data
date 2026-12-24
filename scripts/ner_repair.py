"""Second try for the names of ner/opus.jsonl that were not found where the model put them (``lost``).

Used by scripts/ner_merge.py. Two slips account for most: class and text in swapped columns, and a
line break in the wrong place (the second part stands on the same line, or a marginal line lies between).
A name is taken only where its parts stand literally in the text, near the line given, and no other name is.
"""
import re

CLASSES = {"PER": "PER", "LOC": "LOC", "ORG": "ORG", "DATE": "DATE", "DAT": "DATE"}


def repair(rec: dict, text: str) -> tuple[dict, int, int]:
    lines = text.split("\n")
    at = [0]
    for x in lines:
        at.append(at[-1] + len(x) + 1)
    taken = [(at[e["a"][0]] + e["a"][1], at[e["b"][0]] + e["b"][1]) for e in rec["entities"]]
    ents, left = list(rec["entities"]), 0
    for w in rec.get("lost", []):
        w = [*w, "", "", ""]
        cls, form = (w[1], w[2]) if w[1].strip() in CLASSES else (w[2], w[1])
        parts = [re.escape(p.strip()) for p in form.split("|") if p.strip()]
        ok = False
        if cls.strip() in CLASSES and parts and w[0].strip().isdigit() and int(w[0]) <= len(lines) + 1:
            li = min(int(w[0]), len(lines)) - 1
            rx = re.compile(r"\s*(?:\n[^\n]{0,12})?\s*".join(parts))
            lo, hi = at[max(0, li - 2)], at[min(len(lines), li + 5)]
            hits = [m for m in rx.finditer(text, lo, hi) if all(m.end() <= a or b <= m.start() for a, b in taken)]
            if hits:
                m = min(hits, key=lambda m: abs(m.start() - at[max(li, 0)]))
                pos = []
                for o in (m.start(), m.end()):
                    i = text.count("\n", 0, o)
                    pos.append([i, o - at[i]])
                ents.append({"t": CLASSES[cls.strip()], "a": pos[0], "b": pos[1], "n": w[3].strip()})
                taken.append((m.start(), m.end()))
                ok = True
        left += not ok
    return {**rec, "entities": ents}, len(ents) - len(rec["entities"]), left
