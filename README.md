# Zuhause

Übersicht über die eigenen Home-Assistant-Integrationen auf einer Seite: oben ein Satz, ob alles in Ordnung ist, darunter eine Kachel je Bereich. Ein Tippen auf die Kachel öffnet das Panel der Integration.

> [!WARNING]
> **Nutzung auf eigene Gefahr.** Privates, inoffizielles Projekt. Für Probleme, Fehlfunktionen oder Schäden an Geräten, Anlagen, Gebäuden oder anderen Dingen, die durch die Nutzung entstehen, wird keine Haftung und keine Verantwortung übernommen. Es gilt die MIT-Lizenz ohne jede Gewährleistung (siehe `LICENSE`).

## Installation

1. HACS → Benutzerdefinierte Repositories → `https://github.com/hubelbubel/ha-zuhause`, Typ „Integration“.
2. „Zuhause“ herunterladen, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „Zuhause“. Es gibt nichts einzugeben.

Danach steht „Zuhause“ in der Seitenleiste. Entfernen: Integration löschen, dann in HACS entfernen.

## Kacheln

Eine Kachel erscheint nur, wenn die Integration eingerichtet ist. Die Entitäten findet Zuhause über das Entitätsregister (Plattform und unique_id); umbenannte Entitäts-IDs stören also nicht. Werte, die eine Integration nur auswählt, kommen aus deren Einstellungen.

| Kachel | Integration | Kernwerte | Sprung nach |
|---|---|---|---|
| Energie | Energy Hub | Dach, Haus (ohne eigenen Sensor aus Dach, Netz und Akku), Bezug oder Einspeisung, Akku %; was der Regler tut und warum | `/energy-hub?tab=overview` |
| Solar | Solar | Leistung jetzt, Ertrag heute, Optimierer gemeldet (z. B. 16/16) | `/solar?tab=now` |
| Wärme | Dimplex Wärmepumpe | Zustand, Vorlauf, Warmwasser, Kamin-Speicher, Außen | `/dimplex-wpm` |
| Raumklima | Raumklima | ernsteste Räume zuerst, bis zu vier; Räume ohne Daten zuletzt | `/raumklima` |
| Haustür | Portier | wer zuletzt kam und wann, Fehlversuche, Alarmanlage (wenn eingeschaltet) | `/portier` |
| Sauger | MOVA Cockpit | Zustand und Akku je Roboter (vom Add-on MOVA Hub) | `/mova-cockpit` |

## Lage

| Lage | Wann (Beispiele) |
|---|---|
| In Ordnung | nichts auffällig |
| Hinweis | Raum soll gelüftet werden oder ist feucht, Fehlversuche am Leser, Roboter pausiert, WPM nicht erreichbar |
| Warnung | Problem-Sensor von Energy Hub oder Solar ist an (z. B. Optimierer meldet nichts), Schimmel droht, Alarmanlage prüft eine Bewegung oder die Tür |
| Störung | Störung der Wärmepumpe (Register 105 ≠ 0), Schimmelgefahr, Roboter meldet Fehler, Alarm der Alarmanlage (im Testbetrieb nur Hinweis) |
| Keine Daten | Integration eingerichtet, aber ohne Werte; zählt nicht zur Gesamtlage |

Die Gesamtlage ist die ernsteste Lage aller Kacheln; der Satz oben nennt bis zu drei auffällige Bereiche.

## Entität

| Entität | Zustand | Attribute |
|---|---|---|
| `sensor.zuhause_lage` | `ok`, `hinweis`, `warnung`, `stoerung`, `aus` | `satz`, `auffaellig` (Liste der Bereiche) |

Sie wird alle 30 s neu berechnet und eignet sich für Benachrichtigungen. Das Panel fragt höchstens alle 5 s neu.

## Grenzen

- Zuhause liest nur, es schaltet nichts.
- Die Panels von Dimplex, Raumklima, Portier und MOVA öffnen sich am ersten Reiter.
- Die Diagnose-Datei zeigt das Zusammenspiel, siehe unten.

## Entwicklung

```bash
bash dev/setup.sh && source .venv/bin/activate   # macht der Sitzungsstart von selbst
pytest tests -q && node --test tests/*.mjs
pytest tests_gemeinsam -q -n auto               # alle Integrationen zusammen, siehe unten
ruff check custom_components tests tests_gemeinsam dev && ruff format --check custom_components && mypy
python dev/preview_data.py && python dev/screenshot.py /tmp/shots   # Vorschau mit Beispieldaten
python dev/ha_sandbox.py /tmp/ha-shots                               # echtes HA
```

### Gemeinsamer Test

`tests_gemeinsam/` startet Energy Hub, Solar, Dimplex, Raumklima, Portier, MOVA Cockpit, Schalter und Zuhause zusammen in einem Home Assistant. Wärmepumpe und Wechselrichter sind Modbus-Simulatoren. Die anderen Repos müssen neben diesem liegen oder in dem Ordner aus der Umgebungsvariable `INTEGRATIONEN`.

| Geprüft wird | Beispiel |
|---|---|
| Start ohne Warnung, neu laden, entladen | jede Integration im Betrieb der anderen |
| Werte und Meldungen auf den Kacheln | Problem des Energy Hub steht im Klartext in Zuhause |
| Zustände mit Text | jeder Sperrgrund der Wärmepumpe |
| Vorgaben an die Wärmepumpe | „Anheben“ im Energy Hub schreibt 11 in Register 374 |

Jedes der sieben Repos ruft den Test in seiner CI auf (`.github/workflows/gemeinsam.yml`): der gepushte Stand mit `main` der anderen. Schlägt er fehl, entsteht kein Release. Beim Umbenennen eines Schlüssels muss Zuhause deshalb zuerst den alten und den neuen Namen verstehen.

## Diagnose

Die Diagnose-Datei (Einstellungen → Geräte & Dienste → Zuhause → ⋮ → Diagnose herunterladen) reicht für eine Fehlersuche ohne weitere Angaben:

| Inhalt | Umfang |
|---|---|
| Zuhause | Kacheln, Zustand der eigenen Integrationen, alle Automationen mit benutzten Entitäten, Verzeichnis aller Entitäten ohne Werte |
| Entitäten | eigene und gewählte mit Zustand, Attributen und Gerät; fehlende mit ähnlichen Namen |
| Verlauf | 48 Stunden, Zahlen als Viertelstunden-Mittel, höchstens 80 Entitäten |
| Statistik | Tageswerte der letzten 14 Tage |
| Automationen, Skripte | die eine dieser Entitäten benutzen, mit Konfiguration |
| Protokoll | Warnungen und Fehler seit dem Start von Home Assistant, höchstens 30 |

Geschwärzt sind IP- und MAC-Adressen, Zugangsdaten, E-Mail-Adressen und Standort; Personen, Handys und Kalender fehlen im Verzeichnis. Vor dem Veröffentlichen, etwa in einem Issue, trotzdem durchsehen: Der Verlauf zeigt, wann jemand zu Hause war.

## Stand

Version 0.1.7. 28 Python-Tests, 8 Node-Tests und 17 gemeinsame Tests. An der Anlage noch nicht geprüft.
