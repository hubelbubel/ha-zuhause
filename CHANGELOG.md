# Änderungen

## 0.1.7 – 02.01.2027

- Die Kachel „Haustür“ zeigt die Alarmanlage von Portier, wenn sie eingeschaltet ist: unscharf, scharf oder Alarm. Ein ausgelöster Alarm steht rot ganz oben in der Übersicht, im Testbetrieb nur als Hinweis.

## 0.1.6 – 02.01.2027

- Behoben: Meldete ein einzelner Sensor eine unsinnige Zahl („nan“), fiel die ganze Übersicht aus. Jetzt fehlt nur dieser Wert.

## 0.1.5 – 27.12.2026

- Behoben: In der iPhone-App verschwand der Kopf mit Titel und Menüknopf beim Scrollen hinter der Statusleiste. Er bleibt jetzt darunter stehen.

## 0.1.4 – 22.12.2026

- Behoben: Die Kachel „Wärme“ nennt jetzt jeden Grund, wenn die Wärmepumpe gesperrt ist, etwa Pumpenvorlauf, Einsatzgrenze oder Hochdruck. Bisher stand bei 18 der 25 Gründe nur „Gesperrt“.

## 0.1.3 – 22.12.2026

- Behoben: Auf der Kachel „Energie“ blieb „Haus“ leer, wenn im Energy Hub kein Sensor für den Hausverbrauch eingestellt ist. Jetzt ergibt er sich aus Dach, Netz und Akku.
- Die Kachel „Raumklima“ nennt die Räume ohne vorangestelltes „Raumklima“.
- Die Diagnose-Datei zeigt je Automation auch Entitäten, die nur in Vorlagen stehen, und nennt solche, die es nicht mehr gibt.

## 0.1.2 – 22.12.2026

- Die Diagnose-Datei zeigt jetzt das ganze Zusammenspiel: Zustand jeder eigenen Integration, alle Automationen mit den Entitäten, die sie benutzen, und ein Verzeichnis aller Entitäten ohne Werte. Personen, Handys und Kalender fehlen darin.
- Dazu gehören jetzt: alle eigenen und gewählten Entitäten mit Werten, der Verlauf der letzten 48 Stunden, Tageswerte der letzten 14 Tage, Automationen, die diese Entitäten benutzen, und Warnungen und Fehler aus dem Protokoll von Home Assistant.
- Gewählte Entitäten, die es nicht mehr gibt, stehen mit ähnlich heißenden Vorschlägen darin.
- Die Datei lässt sich auch herunterladen, wenn die Einrichtung gerade scheitert. Adressen, Zugangsdaten und Standort sind geschwärzt.

## 0.1.1 – 22.12.2026

- Behoben: Meldet der Energy Hub ein Problem, steht es jetzt im Klartext auf der Kachel. Bisher war sie nur orange, ohne Grund.
- Behoben: Räume ohne Daten standen vor Räumen mit Schimmelgefahr und konnten sie verdecken.
- Sensoren in kW und Wh werden richtig umgerechnet.

## 0.1.0 – 18.12.2026

- Erste Version: Panel „Zuhause“ mit einer Kachel je eigener Integration (Energie, Solar, Wärme, Raumklima, Haustür, Sauger), Lage über alles und Sprung in die Panels.
- Sensor „Lage“ für Automationen und Benachrichtigungen.
