"""One name for one tower of Bern: the Dittlingerturm.

It stood by the Heiliggeistkirche and served as a prison. The scribes write «Bittlingers» or «Pittlingers Thurn» until about
1590 and «Dittlingers» or «Tittlingers Thurn» from 1609 on; in B IX 434 the same prisoners are heard in the one and the
other (Niclaus Gilliard, Jacob Perret). It is not Peterlingen (Payerne), which the books call «Petterlingen».
Readings keep the scribe's form; the names of places and the regests say «Dittlingerturm» (Tobias Hodel, 25.12.2026).
"""

from __future__ import annotations

import re

NAME = "Dittlingerturm"
_TOWER = r"(?:[BPDT][iy]t{1,2}l(?:ing(?:er|en|e)?s?|iger?s?|ingfos))[\s-]*(?:t(?:h)?ur[mn]+)"
_REGEST = [(re.compile(rf"\b{a}\s+{_TOWER}\b(?=\s+gelegt)", re.I), b) for a, b in ((r"in", "in den"),)] + [
    (re.compile(rf"\b([Ii])n\s+{_TOWER}\b", re.I), r"\1m"),
    (re.compile(rf"\bbei\s+{_TOWER}\b", re.I), "beim"),
    (re.compile(rf"\baus\s+{_TOWER}\b", re.I), "aus dem"),
]
_PLAIN = re.compile(rf"\b{_TOWER}\b", re.I)
# the words on the page, joined and in lower case: «biettlingersthüm», «bittennyngersthurnn», «dittlingersjtemthurnn»
_PAGE = re.compile(r"(?:\w{0,5}[iyÿe]+[pbt]*t(?:l|en)?[iyÿ]?n*[iyÿ]?g\w{0,4}|bipilingers|bittlen)t+h?[uůüe][rm]\w{0,2}")
# whole place names of entries read before the towers were known, checked on the page
BY_HAND = {"B_IX_434_e0048": "Bittlingfos thurn", "B_IX_439_e0085": "Bittlingen", "B_IX_448_e0062": "Pittligerschn"}


def text(s: str) -> str:
    """The regest or office with the tower under its one name."""
    for rx, to in _REGEST:
        s = rx.sub(lambda m, to=to: f"{m.expand(to)} {NAME}", s)
    return _PLAIN.sub(NAME, s)


def place(name: str) -> str:
    return NAME if _PLAIN.fullmatch(name.strip()) else name


def on_page(words: str, norm: str) -> bool:
    """A place marked on a page is this tower: by its normalised form or by the words themselves."""
    return bool(_PLAIN.fullmatch(norm.strip()) or (not norm and _PAGE.fullmatch(words)))


def entry(ident: str, x: dict) -> dict:
    """The fields of one entry (scripts/entries.py) under the one name."""
    old = BY_HAND.get(ident)
    if old:
        x["regest"] = re.sub(rf"\bin {re.escape(old)}(?=\s)", f"im {NAME}", x["regest"])
    x["regest"] = text(x["regest"])
    orte = [NAME if o == old else place(o) for o in x["orte"]]
    x["orte"] = [o for i, o in enumerate(orte) if o != NAME or NAME not in orte[:i]]
    for p in x["personen"]:
        if p.get("beruf"):
            p["beruf"] = text(p["beruf"])
    return x
