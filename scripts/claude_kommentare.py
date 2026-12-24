"""Take the model's own remarks out of the Claude readings.

    python scripts/claude_kommentare.py

On blank pages and covers Claude often answered with an English sentence («The page is
blank …») instead of nothing, on a few pages with a remark before or after the text. Such
lines move from ``text`` to ``note``; a page that is only a remark gets an empty text and
``blank: true``. One Opus correction per page is kept: of several the last that is
not ``short``. Run it before scripts/joint_reading.py; running it again changes nothing.
"""
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parent.parent / "readings"
FILES = ["claude-fable-5-2", "claude-fable-5-2-korrektur", "claude-opus-5-5-korrektur", "claude-opus-5-6-korrektur"]
EN = re.compile(r"\b(the|this|is|with|not|image|page|text|was|which|could|from|working|writing|transcribe|transcription|no|of|are|some|both|against)\b", re.I)
# pages whose photo is out of focus: what a model gives there is not a reading
UNREADABLE = {"B_IX_466_p0045"}


def remark(line: str) -> bool:
    return len({w.lower() for w in EN.findall(line)}) >= 4


def main() -> None:
    for f in FILES:
        path, last, n, blank = R / f"{f}.jsonl", {}, 0, []
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            lines = r["text"].split("\n")
            said = [x for x in lines if remark(x)]
            if said:
                n += 1
                r["text"] = "\n".join(x for x in lines if not remark(x)).strip("\n")
                r["note"] = "\n".join(said)
                if not r["text"].strip():
                    r["blank"], r["short"] = True, False
                    blank.append(r["key"])
            if r["key"] in UNREADABLE:
                r["short"] = True
                r.pop("blank", None)
            old = last.get(r["key"])
            if old is None or not r.get("short") or old.get("short"):
                last.pop(r["key"], None)
                last[r["key"]] = r
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in last.values()), encoding="utf-8")
        print(f"{f}: {len(last)} pages, {n} with remarks, {len(blank)} of them blank")


if __name__ == "__main__":
    main()
