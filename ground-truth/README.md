# Ground Truth der Berner Turmbücher

Stand 17.12.2026. Die Ground Truth – von Hand geprüfte Transkriptionen – wird am **1. Juli 2027** veröffentlicht. Bis dahin zeigen Viewer, Daten und TEI auf diesen Seiten nur maschinelle Lesungen.

**62 Bände** enthalten zusammen **888 Seiten** Ground Truth: in Transkribus so markiert und nachweislich von Hand korrigiert. Markiert heisst Status GT, DONE oder FINAL in einer der Sammlungen 187323 «StABE_Turmbücher_DH_flow», 215878 «StABE_Turmbücher_DH_flow_GT», 89729 «StABE_Turmbücher_DH», 63705 «StABE_Turmbücher», in irgendeiner Fassung, oder Teil eines Trainings-/Validierungssets. Seiten werden über ihr Bild zugeordnet. Seitenzahlen = Bildnummer im Transkribus-Dokument der Sammlung 187323.

**Prüfung der Markierungen** (`../scripts/gt_pruefung.py`, Ergebnis je Seite in `pruefung.tsv`): Von 1935 markierten Seiten sind 888 von Hand korrigiert, 1043 tragen die (nahezu) unveränderte Ausgabe eines Erkennungsmodells und 4 haben in der markierten Fassung keinen Text. Die Modellläufe sind fast alle nur über ein Trainingsset der Sammlung 89729 als Ground Truth markiert; sie zählen hier seit dem 17.12.2026 nicht mehr. Weitere 131 Seiten sind bearbeitet, aber nicht als Ground Truth markiert (`korrigiert`); ihr Text bleibt ebenfalls zurückgehalten, bis ihn jemand geprüft hat.

| Band | GT-Seiten | Seiten im Band | Seiten | markiert in (Seiten) |
|---|---:|---:|---|---|
| B IX 422 | 61 | 127 | 1–54, 68, 112–117 | 187323 (61); 89729 (14); 89729 (Trainingsset) (16) |
| B IX 423 | 23 | 122 | 2–7, 20–26, 59–67, 89 | 187323 (23); 89729 (6); 89729 (Trainingsset) (7) |
| B IX 424 | 10 | 127 | 3–12 | 187323 (10); 63705 (10); 63705 (Trainingsset) (9); 89729 (10); 89729 (Trainingsset) (4) |
| B IX 425 | 12 | 133 | 3–9, 67–70, 83 | 187323 (12); 89729 (7); 89729 (Trainingsset) (2) |
| B IX 426 | 4 | 127 | 101–104 | 187323 (4) |
| B IX 427 | 12 | 80 | 1–12 | 187323 (12) |
| B IX 428 | 6 | 190 | 61–63, 66–68 | 187323 (6); 89729 (6) |
| B IX 429 | 13 | 322 | 207–219 | 187323 (13); 63705 (13); 63705 (Trainingsset) (13); 89729 (13); 89729 (Trainingsset) (2) |
| B IX 431 | 17 | 177 | 3–8, 74–75, 119–126, 172 | 187323 (16); 63705 (16); 63705 (Trainingsset) (8); 89729 (16); 89729 (Trainingsset) (6) |
| B IX 432 | 15 | 142 | 66–70, 75–84 | 187323 (15); 63705 (5); 63705 (Trainingsset) (5); 89729 (5); 89729 (Trainingsset) (2) |
| B IX 433 | 3 | 132 | 56–58 | 187323 (3) |
| B IX 434 | 12 | 211 | 41–43, 45–47, 86–88, 98–100 | 187323 (11); 63705 (4); 63705 (Trainingsset) (1); 89729 (3); 89729 (Trainingsset) (2) |
| B IX 435 | 10 | 184 | 4–10, 168–170 | 187323 (10); 63705 (7); 63705 (Trainingsset) (6); 89729 (7); 89729 (Trainingsset) (2) |
| B IX 436 | 2 | 171 | 1–2 | 63705 (2); 63705 (Trainingsset) (2); 89729 (2); 89729 (Trainingsset) (1) |
| B IX 437 | 15 | 233 | 27–36, 136–140 | 187323 (15); 89729 (6); 89729 (Trainingsset) (3) |
| B IX 438 | 8 | 185 | 4–7, 73–76 | 187323 (8); 63705 (4); 63705 (Trainingsset) (4); 89729 (4); 89729 (Trainingsset) (2) |
| B IX 439 | 2 | 182 | 120–121 | 187323 (2) |
| B IX 440 | 28 | 177 | 17–19, 30–31, 50–57, 66–69, 105–110, 142, 151–153, 155 | 187323 (28); 89729 (Trainingsset) (2) |
| B IX 441 | 7 | 169 | 29–31, 64–67 | 187323 (7) |
| B IX 442 | 10 | 157 | 1–10 | 187323 (10) |
| B IX 444 | 9 | 114 | 1–3, 12–15, 23, 27 | 187323 (7); 63705 (7); 63705 (Trainingsset) (7); 89729 (4); 89729 (Trainingsset) (2) |
| B IX 445 | 5 | 159 | 63, 77–78, 120–121 | 187323 (5) |
| B IX 446 | 8 | 121 | 1–2, 5, 8–10, 56–57 | 187323 (8); 63705 (2); 89729 (2); 89729 (Trainingsset) (1) |
| B IX 447 | 15 | 124 | 1–15 | 187323 (15); 89729 (15); 89729 (Trainingsset) (6) |
| B IX 448 | 37 | 131 | 7, 9, 29–31, 34–39, 55, 95–119 | 187323 (35); 63705 (8); 63705 (Trainingsset) (3); 89729 (Trainingsset) (8) |
| B IX 449 | 6 | 156 | 1–4, 107–108 | 187323 (6) |
| B IX 450 | 24 | 170 | 86–87, 102–104, 111–123, 130–132, 141, 147–148 | 187323 (24); 89729 (Trainingsset) (2) |
| B IX 451 | 13 | 180 | 5–7, 53–55, 67–73 | 187323 (13) |
| B IX 452 | 25 | 194 | 2–5, 46–48, 54–60, 73–75, 92, 112–113, 129–132, 148 | 187323 (25); 89729 (9); 89729 (Trainingsset) (4) |
| B IX 453 | 21 | 187 | 30–39, 120–122, 160–165, 170–171 | 187323 (21); 89729 (8) |
| B IX 454 | 12 | 72 | 3–13, 41 | 187323 (12); 89729 (Trainingsset) (1) |
| B IX 455 | 1 | 73 | 67 | 187323 (1) |
| B IX 456 | 7 | 78 | 2, 8, 35–38, 51 | 187323 (7); 89729 (Trainingsset) (1) |
| B IX 457 | 15 | 73 | 3–8, 15–18, 26, 38, 51, 64–65 | 187323 (15); 89729 (5); 89729 (Trainingsset) (4) |
| B IX 458 | 67 | 144 | 1–2, 8–9, 26–29, 32, 34–37, 40, 42, 44–47, 49, 53–54, 56–58, 60–63, 69–72, 76–83, 86–89, 92–96, 100–106, 108–112, 123–127 | 187323 (44); 63705 (3); 63705 (Trainingsset) (2); 89729 (49); 89729 (Trainingsset) (18) |
| B IX 459 | 2 | 87 | 39, 41 | 187323 (2) |
| B IX 460 | 24 | 142 | 1–12, 17, 53–54, 64–67, 70, 75–77, 92 | 187323 (24); 63705 (12); 63705 (Trainingsset) (12); 89729 (19); 89729 (Trainingsset) (7) |
| B IX 461 | 34 | 208 | 1–3, 66–68, 72–78, 105–117, 161–162, 172–174, 177–179 | 187323 (34); 63705 (12); 63705 (Trainingsset) (11); 89729 (12); 89729 (Trainingsset) (4) |
| B IX 462 | 11 | 167 | 54–59, 146–147, 161–163 | 187323 (11); 89729 (Trainingsset) (1) |
| B IX 463 | 24 | 179 | 1–6, 24, 36–38, 55–56, 65–73, 117–119 | 187323 (24); 63705 (6); 63705 (Trainingsset) (6); 89729 (17); 89729 (Trainingsset) (7) |
| B IX 464 | 44 | 211 | 1–3, 63–68, 71–74, 81–91, 112–120, 136–137, 189–195, 198–199 | 187323 (44); 63705 (2); 63705 (Trainingsset) (2); 89729 (2); 89729 (Trainingsset) (10) |
| B IX 465 | 15 | 186 | 2–5, 37–38, 147–155 | 187323 (15); 63705 (4); 89729 (13); 89729 (Trainingsset) (5) |
| B IX 467 | 8 | 179 | 9–11, 14–15, 115–117 | 187323 (8); 89729 (8); 89729 (Trainingsset) (3) |
| B IX 468 | 16 | 206 | 14, 97–100, 115–125 | 187323 (16); 63705 (1); 63705 (Trainingsset) (1); 89729 (16); 89729 (Trainingsset) (3) |
| B IX 469 | 19 | 139 | 1–4, 7–14, 16, 95–97, 134–136 | 187323 (6); 63705 (13); 63705 (Trainingsset) (13); 89729 (16); 89729 (Trainingsset) (3) |
| B IX 470 | 9 | 99 | 2, 4, 6, 8, 10, 12, 41, 88–89 | 187323 (9); 89729 (7); 89729 (Trainingsset) (2) |
| B IX 471 | 14 | 81 | 61–69, 71–75 | 187323 (14); 89729 (Trainingsset) (1) |
| B IX 472 | 20 | 103 | 25–30, 50–54, 87–93, 100–101 | 187323 (18); 89729 (13); 89729 (Trainingsset) (1) |
| B IX 473 | 2 | 92 | 56, 82 | 187323 (2) |
| B IX 474 | 2 | 111 | 45–46 | 187323 (2) |
| B IX 475 | 18 | 67 | 31–35, 40–50, 57–58 | 187323 (16); 63705 (16); 63705 (Trainingsset) (16); 89729 (16); 89729 (Trainingsset) (10) |
| B IX 476 | 11 | 138 | 89–99 | 187323 (11); 89729 (6); 89729 (Trainingsset) (1) |
| B IX 477 | 10 | 62 | 2–11 | 187323 (10); 89729 (Trainingsset) (1) |
| B IX 478 | 2 | 99 | 1–2 | 187323 (2) |
| B IX 479 | 17 | 29 | 2–12, 22–27 | 187323 (17); 63705 (11); 63705 (Trainingsset) (11); 89729 (17); 89729 (Trainingsset) (6) |
| B IX 480 | 4 | 72 | 20, 35–37 | 187323 (4) |
| B IX 481 | 11 | 44 | 4–14 | 187323 (11); 63705 (11); 63705 (Trainingsset) (11); 89729 (11); 89729 (Trainingsset) (3) |
| B IX 482 | 7 | 67 | 57–63 | 187323 (7); 89729 (7) |
| B IX 483 | 2 | 115 | 83–84 | 187323 (2) |
| B IX 484 | 10 | 68 | 3–10, 14, 63 | 187323 (10); 89729 (Trainingsset) (2) |
| B IX 485 | 16 | 156 | 8–9, 19–26, 140–145 | 187323 (16); 89729 (14); 89729 (Trainingsset) (4) |
| B IX 507 | 1 | 143 | 2 | 89729 (1) |

Maschinenlesbar: `baende.tsv`; seitengenau: `../readings/vorbehalt.tsv` (Spalte `ground_truth`).
