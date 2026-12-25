# Zeichnungen neben den Urteilen

Am Rand vieler Urteile steht eine Zeichnung: Schwurhand, Rute, Schwert, Galgen, Rad, Feuer, Halseisen, Kettenring.
Hier liegen 423 Ausschnitte von 274 Aufnahmen aus 20 Bänden (B IX 457–483, 1605–1677). 13 davon sind Zweitaufnahmen
derselben Zeichnung; es bleiben 410 Zeichnungen bei 365 Urteilen. Im Viewer: Reiter «Bild und Strafe», dort auch alle
Bilder als ZIP.

| Datei | Inhalt |
|---|---|
| `zeichnungen.jsonl` | Seite, Kasten (Zehntausendstel der Bildbreite), Art, Eintrag, Zeile, Zweitaufnahme |
| `bilder/` | ein JPG je Zeichnung |
| `pruefung.jsonl` | Strafen, die der Text neben dem Zeichen nennt (Claude Opus 5.6, nur Text) |
| `bild.jsonl` | 126 Urteile, die am Bild oder im Regest nachgelesen wurden; geht `pruefung.jsonl` vor |
| `vokabular.json` | Arten, Strafen und welches Zeichen für welche Strafe steht |

## So wurden sie gefunden

1. Freistehende Tintenformen aller 13 089 Aufnahmen, beschrieben mit DINOv2, getrennt mit einem kleinen Klassifikator.
2. Ein Detektor (YOLO11n) auf ganzen Seiten, zweimal nachtrainiert, für B IX 457–484 zusätzlich in höherer Auflösung.
3. Claude Opus 5.6 hat jeden Kandidaten am Bild bestätigt, benannt oder verworfen, auch auf den Seiten mit Ground Truth.

Nicht gezählt sind Federschwünge, durchscheinende Zeichnungen der Rückseite und **blosse Sternchen**: Sie stehen in
B IX 457, 458 und 461 neben ganz verschiedenen Urteilen und sind Merkzeichen.

### Wie vollständig?

Einzelne Zeichnungen fehlen vermutlich. Geprüft wurde so:

| Durchsicht am Bild | Seiten | Nachträge |
|---|---|---|
| Zufallsstichprobe ohne Fund, B IX 457–483 | 48 | 0 |
| alle Seiten mit Fund, zweiter Blick | 268 | 27 |
| Seiten ohne Fund, deren Text das Schallenwerk nennt (B IX 460–484) | 200 | 4 |
| übrige Seiten von B IX 472, 477, 478, 479, 482 | 268 | 3 |
| Seiten ohne Fund mit Leib-, Todesstrafe oder Verweisung, übrige Bände mit Funden | 975 | 4 |

Die Nachträge sind eingearbeitet. Nicht einzeln angesehen sind rund 790 Seiten dieser Bände ohne solche Strafe. In den
Bänden ohne Fund hat nur das Verfahren gesucht.

## Bild und Strafe

Das Modell erhielt den Text mit einer Marke an der Stelle des Zeichens, aber nicht, was es zeigt. Von 265 so gelesenen
Urteilen nannten 245 (92 %) die gezeichnete Strafe. Wo das nicht zutraf oder der Text fehlte (vor allem auf Seiten mit
Ground Truth), wurde das Urteil am Bild nachgelesen, manchmal im Regest; der Befund sagt es. Diese Kontrolle kannte die
Zeichnung. Danach sind es 347 von 352.

| Zeichnung | steht für | Urteile | davon mit dieser Strafe |
|---|---|---|---|
| Schwurhand | Verweisung mit dem Eid | 200 | 199 |
| Rute | Auspeitschen | 84 | 82 |
| «B» | Brandzeichen | 4 | 4 |
| Halseisen, Kette, Ring | Halseisen, Pranger | 14 | 14 |
| Säule | Pranger | 3 | 3 |
| Schwert | Enthaupten | 59 | 59 |
| Galgen | Hängen, Ausstellen des Kopfs | 20 | 19 |
| Rad | Rädern, Körper aufs Rad | 8 | 8 |
| Feuer | Verbrennen | 12 | 11 |
| Kettenring | Schellenwerk | 23 | 23 |

Fünf Abweichungen bleiben:

- **B IX 457, Hanns Claus (1607):** grosser Galgen und die Bemerkung, er hätte ihn verdient; das Urteil lautet auf Ruten,
  Brandzeichen und Verweisung.
- **B IX 463, Bendicht Wienig und Margret Rappiri (1624):** Hand und Rute; der Text nennt nur die Verweisung.
- **B IX 463, Petter Höuwer (1624):** Rad und Feuer; der Text nennt nur das Rad.
- **B IX 476, Samuel Frey (1653):** Hand für den Eid, mit dem er sich an den Hausarrest band.

Zu 13 Zeichen gibt es kein Urteil, oder sie sind kein Strafzeichen (Zeigehände, Eid von Zeugen).

Der Text der Seiten mit Ground Truth bleibt zurückgehalten; zu ihnen stehen hier nur Strafen und ein kurzer Befund.

## Neu bauen

    python scripts/zeichnungen.py place finds.json   # [[Seite, [x0, y0, x1, y1] in Pixeln, [Arten]], …]
    python scripts/zeichnungen.py ask                # fragt nur geänderte Einträge
    python scripts/zeichnungen.py build              # läuft auch in scripts/build_site.py
