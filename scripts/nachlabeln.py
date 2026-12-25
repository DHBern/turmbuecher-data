"""New categories of offence added to the entries that were compared with the best reading (Claude Opus 5.6).

    python scripts/nachlabeln.py --sample 6    # six calls spread over the volumes, answers printed and not kept
    python scripts/nachlabeln.py --sample 6 --rest    # the same among those the keywords pass over
    python scripts/nachlabeln.py               # every entry and part not asked yet under this vocabulary version
    python scripts/entries.py build            # takes the answers over; then faelle.py build

``entries.py relabel`` does this with qwen from the page text for the first descriptions. Here the model gets the
regest and the offences an entry has, and only says where one of the categories added since (``seit`` in
taxonomy/delikte.json) applies, and which older one it replaces. Asked are the entries filed under «sonstiges» or «unklar» and those whose
regest has one of the keywords in HINT (a wide net: most of them get no new category). Never page text; entries wholly on pages with
Ground Truth (those without ``revision``) are not sent and keep their older labels.
Entries of several proceedings are asked as a whole and part by part (entries/teile.jsonl).

entries/nachlabel.jsonl: {"id": entry or part, "digest": of the regest, "vorher", "delikte", "tax", "model"}; the latest
line per id wins, and it counts only as long as the regest is the same.
"""

from __future__ import annotations

import argparse
import json
import re

import entries as E
import faelle as F

OUT = E.ENT / "nachlabel.jsonl"
SIZE = 45
NEW = [d for d in E.TAX["delikte"] if int(d.get("seit") or 1) == E.VERSION]
HINT = re.compile(r"""ausgebr|ausbr|ausbrech|entfl[oi]h|entkam|entkomm|entwich|entweich|entronn|entrinn|entrann|entrunn|entkäm|\bbrach(?:en)?\b[^.]{0,90}\baus\b|entwi|entfloh|ausgerissen|durchgebr|entsprung|entwisch|flucht|befrei|losmach
    |zeug(?:nis|en|e|in|enaus\w*)?\b|falsch\w*\s+(?:aus|an|be|vater)|fälschlich|zu\s+unrecht|vater\s+(?:an|ge|be)|anderen\s+vater|vaterschaft|zugeschr|zuschr|schrieb\b[^.]{0,120}\bzu\b|(?:richtigen|wahren|falschen|rechten)\s+(?:kinds)?vater|unschuldig|bezicht|beschuldigte|anschuldig|angeklagt|anklag|nicht\s+beweis|unwahr|gelogen|lüge|belaste|erlogen|erfunden|angestiftet|verleumd|meineid
    |(?:umbring|umzubring|entleib|verzweif|anhäng)|selbst\s?(?:mord|tötung|töt|umbring|umzubring|entleib)|sui[cz]id|das\s+leben\s+(?:zu\s+)?nehm|(?:sich|selbst)\s[^.]{0,50}(?:erhäng|ertränk|erstech|umbring|umzubring|töten|zu\s+entleib|erschiess)|erhängt
    |ausgesetzt|aussetz|(?:kind|säugling|knäblein|töchterlein|knabe)\w*[^.]{0,80}(?:zurück|verl[ai]e?ss|liegen|gelegt|stehen)
    |beschädig|zerstör|zerschl|zerschn|zerbr|zerriss|zerhau|verwüst|eingeschl|einschl|umgehau|umgeworf|umgest|frevel|mutwill|abgehau|abgeschn|verstümm|schaden|herunterger|abgeriss|niederger""", re.I | re.X)
SYS = """Du prüfst die Delikt-Zuordnung von Einträgen aus den Berner Turmbüchern (Verhörprotokolle und Urteile der Berner Obrigkeit, 16.–18. Jahrhundert). Das Vokabular ist um Kategorien erweitert worden. Zu jedem Eintrag bekommst du die Nummer, die bisherigen Delikte und das Regest.

NEUE KATEGORIEN:
%s

Zu falschzeugnis gehört auch, wer vor der Obrigkeit einen falschen Kindsvater angibt.
Trage eine neue Kategorie nur ein, wenn das Regest sie als Vorwurf gegen eine beschuldigte Person oder als Geständnis nennt, auch neben anderen Vorwürfen. Nicht einzutragen:
- flucht: blosses Weglaufen vor der Verhaftung, vom Dienst, von der Familie, aus dem Kriegsdienst; Rückkehr trotz Verweisung (urfehdebruch); wenn nur ein anderer geflohen ist; Einbruch in ein Haus.
- falschzeugnis: Lügen gegenüber Angehörigen oder im Alltag; Leugnen, wechselnde Aussagen oder der Widerruf früher genannter Mittäter im eigenen Verhör; Beleidigungen und Gerüchte unter Privaten (ehrverletzung); gebrochene Eide (urfehdebruch).
- suizid: Drohungen gegen andere; Todesurteile.
- kindesaussetzung: Tötung eines Kindes (kindstoetung); Verlassen von Frau und Kindern durch den Vater, wenn die Kinder bei der Mutter bleiben (bigamie).
- sachbeschaedigung: Aufbrechen von Türen, Schlössern oder Behältern beim Diebstahl; Brandstiftung; Holz schlagen, um es mitzunehmen.

Antworte mit einer Zeile JSON für jeden Eintrag, bei dem eine neue Kategorie zutrifft: {"nr": Nummer, "plus": [neue Kennungen], "minus": [bisherige Delikte, die nur diesen Vorwurf meinten und durch die neue Kategorie ersetzt sind, etwa sonstiges; meist leer], "zuerst": true, wenn die neue Kategorie der wichtigste Vorwurf ist, sonst false}
Zu den übrigen Einträgen schreibst du nichts. Schliesse mit der Zeile {"geprueft": Anzahl der Einträge}.""" % "\n".join(f"- {d['id']}: {d['label']} ({d['hinweis']})" for d in NEW)


def labels() -> dict[str, dict]:
    return E.latest(OUT, "id")


def items() -> list[dict]:
    """Entries and parts with a comparison: {"id", "regest", "vorher"}."""
    out = {e["id"]: e for e in E.jsonl(E.ENT / "entries.jsonl")
           if e.get("revision") and e.get("regest") and e["kind"] not in ("register", "leer", "titel")}
    for es in F.entries().values():
        out |= {e["id"]: e for e in es if e.get("revision")}
    return [{"id": i, "regest": e["regest"], "vorher": F.before(e)} for i, e in out.items()]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--rest", action="store_true", help="the entries without a keyword")
    ap.add_argument("--parallel", type=int, default=20)
    a = ap.parse_args()
    known = {d["id"] for d in NEW}
    done = {(r["id"], r["digest"]) for r in E.jsonl(OUT) if r["tax"] == E.VERSION} if OUT.exists() else set()
    todo = [e for e in items() if (e["id"], E.sha(e["regest"])) not in done]
    todo = [e for e in todo if a.rest != bool({"sonstiges", "unklar"} & set(e["vorher"]) or not e["vorher"] or HINT.search(e["regest"]))]
    jobs = [todo[i:i + SIZE] for i in range(0, len(todo), SIZE)]
    if a.sample:
        jobs = jobs[::max(1, len(jobs) // a.sample)][:a.sample]
    print(f"{sum(map(len, jobs))} entries and parts in {len(jobs)} calls", flush=True)

    def work(job):
        d = F.claude(SYS, "\n\n".join(f"{n} | {', '.join(e['vorher']) or 'unklar'} | {re.sub(r'\s+', ' ', e['regest'])}" for n, e in enumerate(job, 1)))
        rows = [json.loads(x.strip().rstrip(",")) for x in d["result"].splitlines() if x.strip().startswith("{")]
        assert rows and rows[-1].get("geprueft") == len(job), f"not all checked: {rows[-1:]}"
        said = {int(x["nr"]): x for x in rows[:-1]}
        assert set(said) <= set(range(1, len(job) + 1)), "unknown number"
        out = []
        for n, e in enumerate(job, 1):
            x = said.get(n, {})
            plus = [o for o in x.get("plus") or [] if o in known]
            keep = [o for o in e["vorher"] if o not in plus and not (plus and (o in (x.get("minus") or []) or o == "unklar"))]
            new = plus + keep if x.get("zuerst") else keep + plus
            out.append({"id": e["id"], "digest": E.sha(e["regest"]), "vorher": e["vorher"], "delikte": new, "tax": E.VERSION, "model": F.MODEL})
            if a.sample and plus:
                print(f"\n{e['id']} {e['vorher']} -> {new}\n  {e['regest']}", flush=True)
        return [] if a.sample else out, OUT, d["total_cost_usd"]

    F.run(jobs, work, a.parallel)


if __name__ == "__main__":
    main()
