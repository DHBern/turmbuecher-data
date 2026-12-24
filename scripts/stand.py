"""Overview of the readings: which pages each reader has read, and what is still open.

    python scripts/stand.py            # writes readings/STAND.md

Per volume: pages, Ground-Truth pages (never sent to Fable, scripts/read_fable.py),
pages without Ground Truth, the pages each reader has read, and the pages without
Ground Truth that no Claude model (Fable, Opus) has read yet. A page counts as read when the
reader has a record for it, also an empty one (a blank page). Rebuilt by scripts/weekly_fable.sh after every Fable run.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "readings"
OPEN_READERS = ["transkribus-bestand", "qwen3.5-4b-german-kurrent-xvi-xix-page-v1",
                "olmocr2-7b-german-kurrent-xvi-xix-blb-page-px4m-native-v1",
                "trocr-towerbooks-tklines", "trocr-kurrent-xvi-xvii-tklines"]
FABLE = ["claude-fable-5-2", "claude-fable-5-2-korrektur", "claude-opus-5-5-korrektur",
         "claude-opus-5-6-korrektur"]
SHORT = {"transkribus-bestand": "Transkribus", "qwen3.5-4b-german-kurrent-xvi-xix-page-v1": "Qwen3.5-4B",
         "olmocr2-7b-german-kurrent-xvi-xix-blb-page-px4m-native-v1": "olmOCR 2",
         "trocr-towerbooks-tklines": "TrOCR Turmb.", "trocr-kurrent-xvi-xvii-tklines": "TrOCR Kurrent",
         "claude-fable-5-2": "Fable (nur Bild)", "claude-fable-5-2-korrektur": "Fable (Bild + Lesungen)",
         "claude-opus-5-5-korrektur": "Opus 5.5 (Bild + Lesungen)",
         "claude-opus-5-6-korrektur": "Opus 5.6 (Bild + Lesungen)"}


def read(name: str) -> set[str]:
    f = R / f"{name}.jsonl"
    if not f.exists():
        return set()
    out = set()
    for line in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        out.add(r["key"])
    return out


def main() -> None:
    with (R / "pages.tsv").open(encoding="utf-8") as fh:
        pages = list(csv.DictReader(fh, delimiter="\t"))
    with (R / "vorbehalt.tsv").open(encoding="utf-8") as fh:
        gt = {r["key"] for r in csv.DictReader(fh, delimiter="\t") if (r.get("ground_truth") or "").strip()}
    gt |= {p["key"] for p in pages if p["status"] == "GT"}
    readers = OPEN_READERS + FABLE
    got = {n: read(n) for n in readers}
    fable_any = got["claude-fable-5-2"] | got["claude-fable-5-2-korrektur"]
    claude_any = fable_any | got["claude-opus-5-5-korrektur"] | got["claude-opus-5-6-korrektur"]
    vols: dict[str, list[dict]] = defaultdict(list)
    for p in pages:
        vols[p["volume"]].append(p)

    cols = ["Band", "Seiten", "GT", "ohne GT"] + [SHORT[n] for n in readers] + ["Claude offen"]
    rows, tot = [], Counter()
    first_open = None
    for v in vols:                      # the order of pages.tsv, which Fable follows
        ps = vols[v]; keys = {p["key"] for p in ps}; nogt = keys - gt
        c = {"Seiten": len(keys), "GT": len(keys & gt), "ohne GT": len(nogt)}
        for n in readers:
            c[SHORT[n]] = len(keys & got[n])
        c["Claude offen"] = len(nogt - claude_any)
        if c["Claude offen"] and first_open is None:
            first_open = v
        tot.update(c)
        rows.append([v] + [c[k] for k in cols[1:]])
    rows.append(["**Alle**"] + [f"**{tot[k]}**" for k in cols[1:]])

    nogt_all = tot["ohne GT"]
    md = [f"# Stand der Lesungen ({date.today():%d.%m.%Y})", "",
          f"{tot['Seiten']} Seiten in {len(vols)} Bänden, davon {tot['GT']} mit Ground Truth "
          f"(bis 1.7.2027 zurückgehalten, nie an Fable geschickt) und {nogt_all} ohne.", "",
          f"- **Eigene offene Modelle:** Qwen3.5-4B, olmOCR 2 und beide TrOCR haben alle Seiten gelesen "
          f"(TrOCR nur dort mit Text, wo Transkribus Zeilen hat); Transkribus-Text gibt es für {tot['Transkribus']} Seiten.",
          f"- **Claude Fable** (geschlossenes Modell) hat {len(fable_any - gt)} der {nogt_all} Seiten ohne GT gelesen "
          f"({100 * len(fable_any - gt) / nogt_all:.1f} %): {tot[SHORT['claude-fable-5-2']]} nur aus dem Bild, "
          f"{tot[SHORT['claude-fable-5-2-korrektur']]} aus Bild und bisherigen Lesungen (Korrektur des Arbeitstexts).",
          f"- **Claude Opus** (geschlossenes Modell) hat seit dem 23.12.2026 "
          f"{len((got['claude-opus-5-5-korrektur'] | got['claude-opus-5-6-korrektur']) - gt)} "
          f"(Opus 5.5: {len(got['claude-opus-5-5-korrektur'] - gt)}, Opus 5.6: {len(got['claude-opus-5-6-korrektur'] - gt)}) "
          "der Seiten, die Fable noch nicht gelesen hatte, auf dieselbe Weise korrigiert.",
          f"- **Von keinem Claude-Modell gelesen: {tot['Claude offen']} Seiten**"
          + (f", als nächstes ab {first_open}." if first_open else "."),
          "- Fable liest wöchentlich (Montag 07:00, 300 Seiten) und sonntags den Rest des Wochenkontingents, "
          "Band für Band in der Reihenfolge von `pages.tsv`.", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    md += ["", "Erzeugt von `scripts/stand.py`."]
    (R / "STAND.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:8]))


if __name__ == "__main__":
    main()
