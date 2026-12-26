# Berner Turmbücher (Daten, Lesungen, Viewer)

Prototyp der [Digital Humanities der Universität Bern](https://www.dh.unibe.ch/) für die Suche in
den Berner Turmbüchern und ihre inhaltliche Erschliessung. Die Turmbücher (Staatsarchiv des Kantons
Bern, B IX 422–509, 16.–18. Jahrhundert) halten Verhöre, Geständnisse und Urteile der Berner
Obrigkeit fest. Sie sind im Projekt [«The Flow»](https://flow-project.net/) aufgenommen und in der
Transkribus-Sammlung 187323 («StABE_Turmbücher_DH_flow», 89 Dokumente, 13 089 Seiten) bearbeitet
worden.

Viewer: <https://dhbern.github.io/turmbuecher-data/> (abgeleitet aus dem der
[St. Galler Missiven](https://github.com/DHBern/sg-missiven-data) und der
[Thuner Missiven](https://github.com/DHBern/thun-missiven-data)).

## Stand (24.12.2026)

- **Alle 89 Bände** sind eingelesen (13 089 Seiten, 11 010 mit Text, 839 in Transkribus als Ground
  Truth markiert), darunter der Band «Henzi» (in Transkribus «Henzi_duplicated»).
- **Einträge:** Alle Bände sind maschinell in 9 411 Einträge gegliedert; 9 343 davon haben Datum,
  Titel (Delikt und Person), Kurzregest, Delikte und Ausgang (`scripts/entries.py`, zuerst mit dem offenen Modell
  Qwen3.8-27B auf dem GPUStack der Universität Bern, Vokabular in `taxonomy/delikte.json`,
  erweiterbar nach `taxonomy/README.md`). Alles ungeprüfte Maschinenentwürfe. Bände ohne Text in
  Transkribus (B IX 498–500, 502–505 u. a.) sind auf der gemeinsamen Lesung gegliedert.
  - **Ersatzmodell:** Bei 16 langen Einträgen geriet Qwen3.8 in eine Schleife bis zur
    Token-Grenze und lieferte keine Beschreibung. Diese sind am 19.11.2026 mit dem offenen Modell
    gpt-oss-120b (gleicher Prompt, `reasoning_effort: low`) beschrieben:
    `TB_LLM_MODEL=gpt-oss-120b python scripts/entries.py extract`. Jeder Eintrag nennt das Modell,
    das ihn beschrieben hat (Viewer, `entries/entries.jsonl`, TEI-Kopf). Bei 4 davon ist die
    Maschinenlesung so schlecht, dass auch gpt-oss kein Regest gibt (Titel «Vorwurf unklar»):
    B IX 422 Nr. 38, B IX 442 Nr. 0, B IX 457 Nr. 20 und 74.
  - **Vergleich mit der besten Lesung (24.12.2026):** Claude Opus 5.6 (geschlossenes Modell) hat die
    Erschliessung von 8 674 Einträgen mit der besten Lesung verglichen und neu gefasst
    (`scripts/regest_opus.py`, `entries/revision.jsonl`; die erste Fassung bleibt in
    `entries/extract.jsonl`). Nach seinem Urteil war sie bei 28 % im Kern falsch (Person, Vorwurf oder
    Hergang), bei 70 % in einzelnen Angaben; was falsch war, steht in `revision.jsonl`, nicht beim Regest. Neu sind Beruf und Alter
    der Personen. 586 Einträge ganz auf Seiten mit Ground Truth behalten die erste Fassung, weil diese
    Seiten nicht an Claude gehen; bei 229 fehlten ihm einzelne Seiten. `schnitt` nennt 669 Einträge mit
    mehreren Fällen und 960 Bruchstücke: Die Eintragsgrenzen selbst sind nicht überarbeitet.
  - Die übrigen Einträge ohne Regest sind leere Seiten, Register und Titelblätter.
- **Jahre** gelten nur innerhalb der Laufzeit ihres Bandes: für B IX 422–492 laut Archivkatalog des
  Staatsarchivs (`taxonomy/bandjahre.json`), sonst laut Titel oder aus den gelesenen Jahren und den
  Nachbarbänden erschlossen. Ein Jahr, das genau 50 oder 100 Jahre daneben liegt oder sich in der
  Zehnerziffer unterscheidet (nur wenn genau ein Jahr passt), wird berichtigt, ein anderes verworfen.
  Wo gelesenes Jahr und Laufzeit nicht übereinstimmen, trägt der Eintrag einen Vermerk (im Viewer
  und im TEI); `entries/datierung_vermerke.md` listet sie, Band für Band und Eintrag für Eintrag.
- **Karte:** Herkunft der Beschuldigten und genannte Orte, mit Filter nach Zeitraum und Delikt
  (`site/map.js`, Kartengrund swisstopo). 1 317 Orte sind über die Ortssuche von swisstopo verknüpft
  (`scripts/places.py`, `register/orte.json`), das sind 57 % der Ortsnennungen; verknüpft wird nur,
  wo der ganze Name auf genau einen Schweizer Ort passt. Ältere Namen stehen in
  `taxonomy/ortsnamen.json` und lassen sich dort ergänzen; `taxonomy/kein_ort.json` nennt Wirtshäuser,
  Gebäude, Regionen und fremde Städte, die nicht mit gleichnamigen Weilern verknüpft werden.
- **Register:** Personen, Orte, Delikte (`site/register.js`, `scripts/register.py`). Das
  Personenregister fasst die Nennungen zu 33 401 Namensformen zusammen (keine identifizierten
  Personen). 158 davon tragen Vorschläge aus dem Historischen Lexikon der Schweiz, 65 als
  «wahrscheinlich» (einzige Person des Namens, Vornamen stimmen, zur Zeit am Leben, Bezug zu Bern);
  drei davon sind über Lebensdaten in der Personendatei der Sammlung Schweizerischer Rechtsquellen
  bestätigt. 770 Gemeinden sind über ihre BFS-Nummer mit Wikidata, HLS, GND und GeoNames verbunden.
  Die Normdatentabellen liegen in `register/normdaten/`.
- **Personen** (`scripts/personen.py`, `register/personen_register.json`, im Viewer Register →
  Personen): Für 693 Einträge auf Seiten mit Ground Truth hat qwen3.8 die Personen mit Herkunft, Amt, Rolle
  und Beziehungen gelesen (`entries/personen_extract.jsonl`); die Namen stehen in der Schreibung der Ground
  Truth, der Seitentext selbst bleibt zurückgehalten. Für die übrigen 8 562 Einträge kommen sie aus der
  Erschliessung nach der besten Lesung (Vermerk «Erschliessung»: Rolle, Herkunft, Beruf), ergänzt um
  weitere Namen aus der Namenerkennung (Vermerk «Namenerkennung»: nur Name und, wo sie direkt dabeisteht,
  Herkunft). Zusammen ergeben 50 338 Nennungen mit Vor- und Familien- oder Beinamen 36 065 Personen.
  Zusammengeführt wird nur, was die Quelle selbst verbindet: derselbe Name im selben Eintrag oder in seiner
  Fortsetzung, oder derselbe Name mit derselben Herkunft höchstens 15 Jahre auseinander (5 420 Personen
  stehen in mehr als einem Eintrag). Abgeglichen wird mit SSRQ, Königsfelden, den St. Galler und
  Thuner Missiven, Bullinger und QSG nach den Regeln von
  [Vernetzte Vormoderne](https://github.com/thodel/vernetzte-vormoderne) (`vv/link.py`): 2 714 Personen
  haben Vorschläge, 340 davon «wahrscheinlich». Es sind Vorschläge, keine Identifizierungen. Neu bauen:
  `scripts/personen.py texts`, `extract` (GPUStack), `build --vv ../vernetzte-vormoderne`.
- **Mehrfach** (`scripts/mehrfach.py`, `register/mehrfach.json`, im Viewer Register → Mehrfach): Wer kommt
  in mehr als einem Fall vor? 1 346 Paare von Beschuldigten mit ähnlichem Namen, höchstens 40 Jahre
  auseinander, hat Claude Opus 5.6 anhand der Erschliessung verglichen (Name, Herkunft, Delikt, Regest; nicht
  am Bild und ohne Seitentext, auch bei Einträgen auf Seiten mit Ground Truth). 493 Personen sind
  sicher verbunden, 180 davon standen in mindestens zwei Verfahren als Beschuldigte vor
  Gericht; 173 Verbindungen sind wahrscheinlich. 164 Verfahren sind in 341 Fällen mehrfach
  überliefert, vor allem in B IX 473 und 474 (`register/verfahren.jsonl`): Die Auswertung zählt sie einmal, also
  4 824 statt 5 001 Fälle; `entries/faelle.jsonl` bleibt unverändert. Zusammengelegt wird nur, wo die gemeinsame
  Person beide Male beschuldigt ist und auch die übrigen Beschuldigten und die Delikte zusammenpassen.
  Alle 173 Zusammenlegungen hat Claude am 26.12.2026 nochmals einzeln anhand der Regesten gelesen, im Zweifel
  am Seitentext (nicht am Bild, nicht von einem Menschen geprüft): 160 blieben unverändert, bei 8 ist offen, ob es dasselbe
  Verfahren ist, bei 5 ist es ein eigenes (`register/verfahren_pruefung.jsonl`). Diese 13 Fälle zählen getrennt.
  Ungeprüfte Vorschläge, keine Identifizierungen.
- **Dittlingerturm** (`scripts/dittlingerturm.py`): Der Turm heisst in Regesten und Ortsregister einheitlich
  so; die Lesungen behalten die Schreibung der Quelle (Bittlingers, Pittlingers, Tittlingers …).
- **TEI:** eine Datei pro Band (`scripts/tei_export.py`, beim Bau nach `site/data/tei/`), gültig
  gegen TEI-All: Einträge mit Text, Zeilenverweisen ins Bild, den Auszeichnungen aus Transkribus
  und der maschinellen Erschliessung (`@resp`, `@cert`); Herausgebende und Mitarbeitende aus
  `taxonomy/verantwortliche.json`. Der Viewer bietet den Download je Band und je Eintrag.
- **Bild und Strafe** (`scripts/zeichnungen.py`, `zeichnungen/`, im Viewer «Bild und Strafe»): 410 Zeichnungen am Rand
  der Urteile (Schwurhand, Rute, Schwert, Galgen …) aus 20 Bänden, ausgeschnitten und mit der Strafe im Text daneben
  verglichen. Allein aus der Lesung stimmen 245 von 265 Urteilen überein, nach Kontrolle am Bild 347 von 352. Verfahren,
  Lücken und Abweichungen: [zeichnungen/README.md](zeichnungen/README.md).
- **Fälle** (`scripts/faelle.py`, `entries/faelle.jsonl`): Ein Verfahren steht oft in mehreren Einträgen,
  und ein Eintrag kann mehrere Verfahren enthalten. Claude Opus 5.6 hat darum 668 Sammeleinträge anhand der
  besten Lesung in ihre Verfahren zerlegt (`entries/teile.jsonl`) und danach die Teile anhand der Regesten
  verbunden (`entries/faelle_antworten.jsonl`); wo Seiten mit Ground Truth beteiligt sind, entscheidet eine
  Namensregel. Aus 9 273 Einträgen werden so 5 001 Fälle, 3 400 davon mit einem einzigen Eintrag oder Teil.
  Fälle reichen nicht über einen Band hinaus. Ungeprüft; in einer gelesenen Stichprobe waren die
  Verbindungen fast durchweg richtig. Neu bauen: `scripts/faelle.py split`, `ask`, `build`.
- **Deliktvokabular, Version 2** (25.12.2026, `taxonomy/delikte.json`): neu sind Sachbeschädigung,
  Kindesaussetzung, Suizid und Suizidversuch, Flucht und Gefangenenbefreiung, falsches Zeugnis. Claude Opus 5.6
  hat sie anhand der Regesten nachgetragen (`scripts/nachlabeln.py`, `entries/nachlabel.jsonl`), in 560 Einträgen.
  Gefragt wurde nur, wo das Regest ein passendes Stichwort enthält oder «Sonstiges» stand; in einer Probe der
  übrigen fehlte eine neue Kategorie bei 3 von 360. Die 669 Einträge ohne Vergleich mit der besten Lesung
  (meist Ground Truth) tragen noch Version 1.
- **Auswertung** (`site/analysis.js`): ein Sankey-Diagramm (Zeitraum, Vorwurf, weitere Vorwürfe oder Ausgang) und fünf Fragen (Überlieferung, Vorwürfe, Beschuldigte, Verfahren, Ausgang),
  gezählt nach Fällen, auf Wunsch nach Einträgen; Anteile mit Grundlage und 95-%-Bereich, Filter in der
  Adresse, Tabellen und CSV. Berufe sind nach Stichwörtern gruppiert (`taxonomy/berufe.json`).
- **Nur Maschinenlesung bis 1. Juli 2027:** Die Ground Truth (von Hand geprüfte Transkriptionen
  aus «The Flow» und den Lehrveranstaltungen) wird am 1. Juli 2027 veröffentlicht. Bis dahin wird
  von Transkribus nur Text übernommen, der die unveränderte Ausgabe eines Erkennungsmodells ist
  (Abgleich mit der jüngsten HTR-Fassung jeder Seite in den Sammlungen 89729 und 63705); auf
  Ground-Truth-Seiten und von Hand korrigierten Seiten steht die HTR-Fassung oder nur die Lesung
  der eigenen Modelle (`scripts/vorbehalt.py` → `readings/vorbehalt.tsv`). Seiten, die in 187323
  leer sind, übernehmen die Maschinenlesung der älteren Sammlungen (z. B. B IX 505). Liste der Bände
  mit Ground Truth: [`ground-truth/`](ground-truth/README.md).
  Als Ground Truth zählt seit dem 17.12.2026 nur, was nachweislich von Hand korrigiert ist
  (`scripts/gt_pruefung.py`): 888 der 1 935 in Transkribus markierten Seiten; 1 043 sind die
  (nahezu) unveränderte Ausgabe eines Erkennungsmodells. Welcher Text gezeigt wird, hat sich
  dadurch nicht geändert.
- **Lesungen:** der maschinelle Text aus Transkribus (`transkribus-bestand`) und vier Lesungen
  eigener Modelle auf allen 13 089 Seiten (17.11.2026, asteraix): Qwen3.5-4B Kurrent und olmOCR 2
  7B Kurrent lesen ganze Seiten, TrOCR Turmbücher und TrOCR Kurrent 16./17. Jh. die Zeilen aus
  Transkribus. Sie sind zu einer gemeinsamen Lesung zusammengeführt (`scripts/joint_reading.py`):
  ein Wort ändert sich nur, wo zwei andere Leser übereinstimmen; abgeschnittene Lesungen und
  solche in einer Schleife zählen nicht.
  - **Messung (17.11.2026)** auf 100 handkorrigierten Ground-Truth-Seiten, CER normalisiert:
    gemeinsame Lesung 12,6 %, HTR aus Transkribus 14,0 %, TrOCR Kurrent 15,0 %, Seitenmodelle
    62–82 % (Schleifen; Median ~32 %). TrOCR Turmbücher (5,0 %) ist auf diesen Seiten trainiert und
    damit kein Mass; ohne diese Stimme liegt die gemeinsame Lesung bei 13,9 %.
  - **Vergleich mit geschlossenen Modellen (01.12.2026)**, nicht im Viewer, da keine offenen
    Modelle; dieselben Seiten (99, auf einer las Argon nichts), CER normalisiert: Gemini Carbon
    15,0 %, Gemini Argon 16,2 %. Die beiden weichen in 14,6 % der Zeichen voneinander ab. Eine
    nach derselben Regel konsolidierte Lesung (Carbon als Rückgrat; Argon, HTR, TrOCR Kurrent und
    olmOCR stimmen ab) liegt bei 13,7 %; Argon und Carbon als zusätzliche Stimmen der gemeinsamen
    Lesung senken diese von 13,9 % auf 13,0 %. Claude Fable 5.2 (über Claude Code, das Bild mit
    dessen Lesewerkzeug übergeben): 17,0 %, im Median pro Seite mit 11,8 % aber vor allen
    anderen; auf 7 Seiten gibt es weniger als 70 % des Textes wieder, auf den übrigen 93 liegt es
    bei 13,4 % (HTR 13,7 %, Carbon 14,7 %). Mit Argon, Carbon und Fable als zusätzlichen Stimmen
    liegt die gemeinsame Lesung bei 12,4 %.
  - **TrOCR Turmbücher auf Ground-Truth-Seiten zurückgehalten** (19.11.2026): Weil das Modell auf
    der Ground Truth trainiert ist und sie fast wörtlich wiedergibt, ist seine Lesung auf den
    1 909 als Ground Truth markierten Seiten entfernt und zählt dort nicht für die gemeinsame Lesung
    (`scripts/vorbehalt_lesungen.py`, nach `collect_readings.py`, vor `joint_reading.py`).
- **Beste Lesung mit Claude** (01.–24.12.2026): Claude Fable 5.2, Claude Opus 5.5 und Claude Opus 5.6
  (geschlossene Modelle von Anthropic, über Claude Code) haben alle 12 201 Seiten **ohne** Ground Truth
  gelesen (Stand je Band: `readings/STAND.md`). Daraus entsteht die beste Lesung
  (`readings/beste.jsonl`, Aufruf in `scripts/joint_reading.py`):
  - Auf 12 145 Seiten ist es die Korrektur durch ein Modell (Opus 5.6 7262, Opus 5.5 4282, Fable 601):
    Es bekommt Bild, Arbeitstext und die Lesungen der offenen Modelle und gibt den Arbeitstext am Bild
    korrigiert zurück (`scripts/read_fable.py`, `readings/claude-*-korrektur.jsonl`).
  - Gemessen auf 100 Testseiten (24.12.2026): Opus 5.6 6,4 % Zeichenfehler (normalisiert; Median je Seite
    3,4 %), HTR 14,0 %. Eine Zusammenführung aller Lesungen ohne Bild war nicht besser. Die Korrekturen
    von Opus 5.5 und Fable sind nicht gemessen.
  - Die 1702 Seiten, die Fable bis zum 21.12.2026 nur aus dem Bild gelesen hatte
    (`readings/claude-fable-5-2.jsonl`), hat Opus 5.6 am 24.12.2026 neu gelesen.
  - 56 Seiten sind leer, fast leer oder unlesbar (Einbände, Durchschlag, ein unscharfes Bild) und haben
    keine beste Lesung. Bemerkungen der Modelle («The page is blank …») stehen in `note`, nicht im Text
    (`scripts/claude_kommentare.py`, vor `joint_reading.py`).

  Der Viewer zeigt die beste Lesung zuerst, wo es sie gibt, und kennzeichnet die Claude-Modelle als
  geschlossen; daneben bleiben alle offenen Lesungen sichtbar. Ground-Truth-Seiten werden keinem
  Claude-Modell gegeben. Die regelmässigen Läufe (`scripts/weekly_fable.sh`, `scripts/sunday_fable.py`,
  `scripts/check_fable.sh`, `scripts/opus_run.py`) sind seit dem 24.12.2026 abgestellt.
- **Text und Bild sind Zeile für Zeile verknüpft** (Zeilenumrisse aus Transkribus).
- **Personen, Orte, Organisationen und Daten** sind seit dem 24.12.2026 auf allen Seiten der besten
  Lesung ausgezeichnet (`entities/beste.jsonl`, rund 210 000 Namen und Daten): Claude Opus 5.6
  (geschlossenes Modell) liest den Text, unser eigener Tagger `dh-unibe/turmbuecher-ner-v1` unabhängig
  davon; wo sie sich widersprechen, entscheidet Opus in einem zweiten Blick. `by` sagt, wer den Namen
  erkannt hat, `norm` ist die heutige Form. **Ungeprüft, die Qualität ist noch nicht gemessen.** Auf den
  Ground-Truth-Seiten arbeitet nur der eigene Tagger, auf der veröffentlichten zusammengeführten Lesung
  (`entities/joint.jsonl`). Die älteren Auszeichnungen aus Transkribus bleiben daneben stehen.
- **Bilder:** Der Viewer lädt sie seit dem 14.12.2026 von `tei.dh.unibe.ch/turmbuecher/` (JPEG mit
  3000 Pixeln an der langen Seite und Vorschaubilder, ohne Metadaten; nginx-Eintrag in
  `ops/nginx-turmbuecher-images.conf`), weil `files.transkribus.eu` anonyme IIIF-Abrufe seither mit
  403 ablehnt. Ohne `img` in `site/config.json` lädt er wieder über IIIF. Die Bilder sind gemeinfrei;
  die Vorlagen liegen im Staatsarchiv des Kantons Bern (StABE), B IX 422–509. In diesem Repository
  liegen keine Bilder.

## Inhalt

| Pfad | Inhalt |
|---|---|
| `readings/pages.tsv` | alle Seiten in Signaturfolge: Schlüssel, Band, Seite, Bildgrösse, Status in Transkribus, Zeilen, Zeilen mit Text, Bildkennung (`tk`) |
| `readings/<lesung>.jsonl` | eine Zeile pro Seite: `key`, `text` (eine Zeile pro Textzeile) |
| `readings/lines/<band>.jsonl` | Zeilengeometrie pro Seite: Umriss, Text und Regionstyp jeder Zeile |
| `readings/units.tsv` | die Einheiten des Viewers: Einträge mit ihren Seiten und Zeilenbereichen |
| `entries/` | Eintragsgrenzen (`segments.jsonl`), Antworten des Modells (`extract.jsonl`), die Einträge (`entries.jsonl`) |
| `entries/revision.jsonl` | Vergleich der ersten Erschliessung mit der besten Lesung (Claude Opus 5.6, `scripts/regest_opus.py`): Befund, was falsch war, neue Fassung |
| `regests/drafts.jsonl` | Titel und Regest pro Eintrag (Maschinenentwurf) |
| `taxonomy/delikte.json` | Deliktvokabular (vorläufig) |
| `readings/readers.json` | wer jede Lesung ist, mit Vorbehalten |
| `entities/<lesung>.jsonl` | Auszeichnungen als Zeichenbereiche des Seitentexts |
| `ner/` | die Antworten dahinter: Opus (`opus.jsonl`), eigener Tagger (`flair.jsonl`), zweiter Blick (`zweiter_blick.jsonl`) |
| `entries/namen.jsonl` | Personen (mit Herkunft) und Orte pro Eintrag, aus den Auszeichnungen |
| `scripts/ner_opus.py`, `ner_flair.py`, `ner_merge.py`, `ner_entries.py` | Namenerkennung in dieser Reihenfolge; danach `places.py`, `register.py`, `personen.py build` |
| `ops/ingest_transkribus.py` | holt Metadaten und PAGE-XML aus Transkribus (läuft auf tei; nur lesend; ohne Benutzernamen) |
| `scripts/import_transkribus.py` | macht daraus `readings/` und `entities/` |
| `scripts/build_site.py` | baut `site/data/` für den Viewer |
| `site/` | der Viewer (ohne Build-Schritt); alle Texte in `site/i18n/de.json` |

## Bauen

```
python -m venv .venv && .venv/bin/pip install lxml rapidfuzz
.venv/bin/python scripts/import_transkribus.py <manifest.jsonl> <pagexml-Ordner>
.venv/bin/python scripts/build_site.py
python -m http.server --directory site
```

## Weitere Sprache

Eine Datei `site/i18n/<kürzel>.json` mit denselben Schlüsseln wie `de.json` anlegen und das Kürzel
in `site/config.json` unter `langs` eintragen. Fehlende Schlüssel fallen auf Deutsch zurück.

## Verantwortliche

Herausgegeben von Tobias Hodel, Dominic Weber, Jonas Widmer, Anna Funk, Myrjam Hostettler und Christa Schneider
(Universität Bern). Mitarbeit im Projekt «The Flow»: Angela Huang, Silke Schwandt, Serena Tolino,
Sefer Korkmaz, Christopher Kuhlmann, Inga Lange, Dana Meyer, Bart Holterman, Mohamed Ilyes
Mechentel, Melvin Wilde, Judith Neubauer, Vivien Popken.

## Lizenz

Daten und Texte: CC BY-SA 4.0 (`LICENSE`).
