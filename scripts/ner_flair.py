"""Named entities with our own tagger dh-unibe/turmbuecher-ner-v1 (Flair), on a machine with flair.

    python ner_flair.py pages.jsonl out.jsonl [part parts]      # pages.jsonl: {"key", "text"}

Words broken with ¬ at the end of a line are joined for the tagger. Windows of 60 words with
15 words of context on either side. Output per page: {"key", "digest", "entities": [{"t", "a": [line, column], "b", "s": score}]}.
"""
import hashlib
import json
import re
import sys

import flair
import torch
from huggingface_hub import hf_hub_download

flair.device = torch.device("cpu")
torch.set_num_threads(9)
from flair.data import Sentence  # noqa: E402
from flair.models import SequenceTagger  # noqa: E402

W = re.compile(r"\w+[\u0300-\u036f\w]*|[^\w\s]")


def words(lines: list[str]) -> list[list]:
    toks: list[list] = []
    for i, line in enumerate(lines):
        for m in W.finditer(line):
            if m.group() == "¬":
                if toks and toks[-1][1][-1][0] == i:
                    toks[-1][2] = True
                continue
            if toks and toks[-1][2] and toks[-1][1][-1][0] == i - 1:
                toks[-1][0] += m.group()
                toks[-1][1].append((i, m.start(), m.end()))
                toks[-1][2] = False
            else:
                toks.append([m.group(), [(i, m.start(), m.end())], False])
    return toks


def main() -> None:
    src, out = sys.argv[1:3]
    part, parts = (int(x) for x in sys.argv[3:5]) if len(sys.argv) > 4 else (0, 1)
    pages = [json.loads(x) for x in open(src, encoding="utf-8")][part::parts]
    tagger = SequenceTagger.load(hf_hub_download("dh-unibe/turmbuecher-ner-v1", "pytorch_model.bin"))
    with open(out, "w", encoding="utf-8") as fh:
        for n in range(0, len(pages), 20):
            batch = []
            for p in pages[n:n + 20]:
                toks = words(p["text"].split("\n"))
                batch += [(p["key"], toks, a, max(0, a - 15), Sentence([w[0] for w in toks[max(0, a - 15):a + 75]]))
                          for a in range(0, len(toks), 60)]
            tagger.predict([b[4] for b in batch], mini_batch_size=32)
            ents: dict[str, list] = {p["key"]: [] for p in pages[n:n + 20]}
            for key, toks, a, lo, st in batch:
                for sp in st.get_spans(tagger.label_type):
                    i0, i1 = lo + sp.tokens[0].idx - 1, lo + sp.tokens[-1].idx - 1
                    if a <= i0 < a + 60:
                        q = [x for w in toks[i0:i1 + 1] for x in w[1]]
                        ents[key].append({"t": sp.tag, "a": [q[0][0], q[0][1]], "b": [q[-1][0], q[-1][2]], "s": round(sp.score, 3)})
            for p in pages[n:n + 20]:
                fh.write(json.dumps({"key": p["key"], "digest": hashlib.sha256(p["text"].encode()).hexdigest()[:12],
                                     "entities": ents[p["key"]]}, ensure_ascii=False) + "\n")
            fh.flush()


if __name__ == "__main__":
    main()
