![Hue Segment Optimizer – 18 logische Pixel, gruppiert in 3, 5 und 7 Kanäle](docs/channels.svg)

[English guide](docs/EN.md) · [Messdaten](docs/RESULTS.md) · [Mitmachen](CONTRIBUTING.md) · [MIT](LICENSE)

# Hue Segment Optimizer

**Wie viele Bereiche deines Hue Flux kannst du wirklich getrennt ansteuern?** Das Python-Programm liest die Zuordnung auf deiner Hue Bridge aus, vergleicht virtuelle Positionen und zeigt das Ergebnis direkt am Strip.

Ein ungekürzter **Hue Flux mit 3 m an einer weißen Bridge V2** lieferte zunächst drei Entertainment-Kanäle. Mit anderen Positionspunkten im virtuellen Raum bekam jedes seiner sieben Segmente einen eigenen Kanal. In der Grafik steht jede Zahl im Farbfeld für die Anzahl logischer Pixel dieses Kanals. [Versuchsaufbau und Koordinaten](docs/RESULTS.md)

## Was bringt mir das?

- **Lauflicht für eine Lichtvoute.** Das Licht baut sich in drei Sekunden auf, bleibt zwei Sekunden stehen und läuft in drei Sekunden zurück. Größere Segmente bekommen mehr Zeit. Weiche Übergänge verbinden die Abschnitte.
- **Fehlersuche.** Der Farbtest zeigt, welche Abschnitte gemeinsam leuchten. So erkennst du, warum ein Lauflicht an manchen Stellen springt.
- **Eigene Animationen.** Die Ausgabe enthält Kanalnummern, Segmentindizes und Pixelbereiche. In `levels()` kannst du den zeitlichen Verlauf verändern.

Die sieben Kanäle gelten für das getestete Gerät. Die Bridge entscheidet über die Gruppierung. Einzelne physische LEDs lassen sich damit nicht auswählen. Virtuell optimierte Positionen können bei TV-Synchronisation räumlich falsch wirken. Verwende dafür deinen ursprünglichen Bereich.

## In wenigen Schritten zum ersten Test

Du brauchst Python 3.11 oder neuer, eine Hue Bridge mit lokalem Zugriff und einen gekoppelten Flux. Erstelle in der Hue-App einen Entertainment-Bereich **nur mit diesem Strip**. Beende Hue Sync und laufende Effekte.

Lade das Projekt über **Code → Download ZIP** herunter und entpacke es oder klone es mit Git. Öffne ein Terminal im Projektordner.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe hue_flux.py
```

**Linux und macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python hue_flux.py
```

1. Gib die IPv4-Adresse deiner Bridge ein. Drücke bei der ersten Kopplung kurz die große Taste und bestätige im Terminal mit Enter.
2. Wähle Strip und gegebenenfalls Bereich **per Nummer**. Lies die aktuelle Kanalzahl ab.
3. Gib `PRESET` ein. Die Bridge prüft die beiden Positionspunkte aus dem 3-m-Versuch in einem neuen Bereich.
4. Bei einer Verbesserung speichert `BEHALTEN` diesen Bereich. Enter verwirft ihn. Der ursprüngliche Bereich bleibt bestehen.
5. Starte `TEST` zur Sichtprüfung oder `LAUF` für die Endlosschleife. **Strg+C** beendet den Stream und fordert den vorherigen statischen Lichtzustand wieder an.

Wenn das Preset nicht reicht, starte das Programm erneut und wähle `DEEP`. Bereits gespeicherte Bereiche erscheinen bei der nächsten Auswahl.

## Befehle

| Eingabe | Wirkung |
| --- | --- |
| `PRESET` | Eine erprobte Position testen. Schnellster Einstieg für den 3-m-Flux. |
| `SCAN` | Zehn symmetrische Positionen vergleichen. |
| `DEEP` / `DEEP500` | Bis zu 250 bzw. 500 Positionen adaptiv prüfen. Plane mehrere Minuten ein. |
| `TEST` | Je Kanal fünf Sekunden, dann alle Farben zusammen, anschließend REST-Vergleich, sofern unterstützt. |
| `REST` | Fünf Farbpunkte für fünf Sekunden bei gemeinsamer Helligkeit. |
| `LAUF` | Warmes Lauflicht bis Strg+C. |

Für den Direktstart ersetze die Beispiel-IP und den Bereichsnamen durch deine Werte. Unter Windows ohne aktivierte Umgebung verwende statt `python` den Interpreter aus dem Installationsschritt.

```bash
python hue_flux.py --bridge 192.0.2.10 --area "Mein Flux" --reverse
```

`--reverse` kehrt die Laufrichtung um. Ohne `--area` öffnet sich das Menü. Alternativ zu `--bridge` kannst du `HUE_BRIDGE` setzen. Für Diagnose und Positionssuche genügt die Python-Standardbibliothek. Streaming benötigt [hue-entertainment](https://pypi.org/project/hue-entertainment/0.6.2/).

## Was ändert sich an der Bridge?

Die Suche legt einen separaten Bereich an und verändert nur dessen virtuelle Positionen. Sie endet vorzeitig, sobald alle gemeldeten Segmente eigene Kanäle haben. Ohne Bestätigung versucht das Programm, den erzeugten Bereich zu entfernen. Bei Stromausfall, Netzwerkabbruch oder hartem Beenden kann ein Bereich namens `Flux Deep …` oder `Flux Scan …` übrig bleiben. Prüfe in diesem Fall die Hue-App. Ein veränderter oder aktiver Bereich wird vorsichtshalber nicht gelöscht.

**Datenschutz.** Kopple nur im vertrauenswürdigen LAN. Beim ersten REST-Kontakt merkt sich das Skript das Bridge-Zertifikat. Die Schlüssel liegen lokal im Klartext unter `%LOCALAPPDATA%\.hue-flux` bzw. `~/.hue-flux`. Teile diese Dateien nie. Prüfe bei einem Zertifikatswechsel zuerst die Bridge-Identität, bevor du mit `--pair` neu koppelst.

## Häufige Fragen

**Keine Verbindung?** Prüfe die Bridge-IP und die Erreichbarkeit aus deinem VLAN. REST nutzt TCP 443, der Stream zusätzlich UDP 2100. Eine Portfreigabe ins Internet ist unnötig.

**Warum sind die Abschnitte unterschiedlich lang?** Das Testgerät meldet 2, 2, 3, 4, 3, 2 und 2 logische Pixel. Die Optimierung trennt die Kanäle, die Segmentgrenzen bleiben erhalten.

**Zwei Strips mit eigenen Controllern?** Diese Version unterstützt einen Strip pro Bereich. Ein durchgehender Lauf über mehrere Controller braucht eine gemeinsame Kanalzuordnung, eine Montagerichtung pro Strip und eine Prüfung auf gemeinsam genutzte Kanäle. Zwei getrennte Sieben-Kanal-Ergebnisse garantieren keine 14 Kanäle im gemeinsamen Bereich.

**Rückkehr zur normalen Beleuchtung?** Strg+C drücken, bis zum Ende der Ausgabe warten und bei Bedarf die gewünschte Szene in der Hue-App aufrufen. Bei einer unterbrochenen Verbindung kann der vorherige Zustand nicht garantiert werden.

Unabhängiges Community-Projekt ohne Verbindung zu Signify. [Fehler melden oder Messung beitragen](https://github.com/CRSLEE/Hue-Segment-Optimizer/issues).
