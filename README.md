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
| Energie | Energy Hub | Dach, Haus, Bezug oder Einspeisung, Akku %; was der Regler tut und warum | `/energy-hub?tab=overview` |
| Solar | Solar | Leistung jetzt, Ertrag heute, Optimierer gemeldet (z. B. 16/16) | `/solar?tab=now` |
| Wärme | Dimplex Wärmepumpe | Zustand, Vorlauf, Warmwasser, Kamin-Speicher, Außen | `/dimplex-wpm` |
| Raumklima | Raumklima | ernsteste Räume zuerst, bis zu vier; Räume ohne Daten zuletzt | `/raumklima` |
| Haustür | Portier | wer zuletzt kam und wann, Fehlversuche | `/portier` |
| Sauger | MOVA Cockpit | Zustand und Akku je Roboter (vom Add-on MOVA Local) | `/mova-cockpit` |

## Lage

| Lage | Wann (Beispiele) |
|---|---|
| In Ordnung | nichts auffällig |
| Hinweis | Raum soll gelüftet werden oder ist feucht, Fehlversuche am Leser, Roboter pausiert, WPM nicht erreichbar |
| Warnung | Problem-Sensor von Energy Hub oder Solar ist an (z. B. Optimierer meldet nichts), Schimmel droht |
| Störung | Störung der Wärmepumpe (Register 105 ≠ 0), Schimmelgefahr, Roboter meldet Fehler |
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
- Die Diagnose (Gerät → Diagnose herunterladen) enthält die Kacheln, wie sie gerade aussehen.

## Entwicklung

```bash
bash dev/setup.sh && source .venv/bin/activate   # macht der Sitzungsstart von selbst
pytest tests -q && node --test tests/*.mjs
ruff check custom_components tests dev && ruff format --check custom_components && mypy
python dev/preview_data.py && python dev/screenshot.py /tmp/shots   # Vorschau mit Beispieldaten
python dev/ha_sandbox.py /tmp/ha-shots                               # echtes HA
```

## Stand

Version 0.1.1. 21 Python-Tests und 7 Node-Tests. An der Anlage noch nicht geprüft.
