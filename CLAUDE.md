# CLAUDE.md

Home-Assistant-Integration „Zuhause“ (Domain `zuhause`, per HACS installierbar): Übersicht über die eigenen Integrationen (Energy Hub, Solar, Dimplex, Raumklima, Portier, MOVA Cockpit) mit Sprung in ihre Panels. Entstanden aus der Vorlage `hubelbubel/ha-integration-vorlage`. Beschreibung für Nutzer: `README.md`.

## Aufbau

- `geraet/kacheln.py`: Kacheln und Gesamtlage aus Zuständen (`Z`), ohne HA. Texte und Schwellen stehen hier.
- `sammler.py`: findet die Entitäten der anderen Integrationen über das Entitätsregister (Plattform + unique_id `{entry_id}_{key}`) und deren Einstellungen. Ändert eine Integration Schlüssel oder unique_id, hier nachziehen.
- `coordinator.py`: rechnet alle 30 s für `sensor.zuhause_lage`; `websocket_api.py` (`zuhause/uebersicht`) rechnet frisch.
- `frontend/zuhause-panel.js`: Panel ohne Build, Design „Anthrazit & Gold“ (Tokens wie `ha-mova-vacuum-card/frontend/src/design.ts`, gemeinsam ändern). Reine Funktionen als `export function`, getestet in `tests/panel.test.mjs`. `LAGEN` im Panel und in `kacheln.py` gleich (Test).
- `tests_gemeinsam/`: alle eigenen Integrationen zusammen in einem HA (README „Gemeinsamer Test“), auch von der CI der anderen Repos aufgerufen (`.github/workflows/gemeinsam.yml`). Umbenennen über Repos hinweg: erst Zuhause beide Namen verstehen lassen, dann die Quelle ändern.
- `dev/preview.html` + `dev/preview-data.json` (aus `dev/preview_data.py`), `dev/screenshot.py`: Vorschau mit Beispieldaten. Der Sandkasten zeigt nur den leeren Zustand, weil die anderen Integrationen dort fehlen.

## Wer und wie

- Der Nutzer arbeitet vom Handy aus. Claude Code läuft in der Cloud und erreicht weder sein Home Assistant noch seine Geräte.
- Rückmeldungen von der echten Anlage kommen als Diagnose-Datei oder Screenshot im Chat. Daraus werden Testdaten.
- Neue Funktionen zum Ausprobieren erst als Beta-Version (`0.2.0b1`), stabile Version nach seiner Rückmeldung.
- Keine Pull Requests: Änderungen direkt auf `main`. Gepusht wird erst nach ausdrücklichem „pushen“.
- Screenshots nur schicken, wenn der Nutzer danach fragt (Projektanweisung); selbst ansehen zur Kontrolle ist richtig.

## Sprache und Stil

- Alles deutsch: Texte, README, Kommentare, Docstrings, Testnamen, Commit-Messages. Bezeichner im Code und Zustandsschlüssel der Entitäten englisch oder deutsch ohne Umlaute, immer klein mit Unterstrich.
- README sachlich, Schwellen und Bereiche als Tabellen mit echten Zahlen. Ganz oben der Hinweis „Nutzung auf eigene Gefahr“.

## Regeln für Home Assistant

- Einrichtung nur über die Oberfläche (`config_flow`), mit Prüfung vor dem Anlegen und Neu-Konfigurieren (`reconfigure`). Keine YAML-Konfiguration.
- Gerätelogik in einer eigenen Bibliothek ohne HA-Importe (`geraet/`); für Core müsste sie auf PyPI.
- `DataUpdateCoordinator`, `entry.runtime_data`, `has_entity_name`, Namen über `translation_key`, auch der Gerätename. Unique ID aus einer Seriennummer, wenn das Gerät eine liefert.
- Fehler als `UpdateFailed` bzw. `HomeAssistantError` mit `translation_key`. Zähler mit `TOTAL_INCREASING` behalten ihren Wert bei Ausfall (`RestoreSensor`).
- Selten Gebrauchtes `entity_registry_enabled_default=False`, Technisches `EntityCategory.DIAGNOSTIC`, Einstellungen `EntityCategory.CONFIG`, `PARALLEL_UPDATES` je Plattform.
- Diagnose mit geschwärzten Zugangsdaten. `quality_scale.yaml` ehrlich halten.
- Teilt sich das Gerät eine Verbindung mit anderen (Modbus), die gemeinsame Verbindung von HA nutzen (`homeassistant.components.modbus.async_get_unit`).

## Feste Abläufe

- **Texte** nur in `dev/build_translations.py`, dann `python dev/build_translations.py` und alle JSON committen. Ein Test prüft das.
- **Testbibliotheken:** CI und `dev/setup.sh` installieren die `.lock`-Datei. Änderungen nur in der `.txt`, dann `bash dev/sperren.sh` und beide committen; das setzt auch die Version von hassfest in der CI.
- **Diagnose:** `diagnose.py` ist der gemeinsame Teil aller Integrationen (Abschrift aus `ha-integration-vorlage`, dort getestet, gemeinsam ändern), `diagnostics.py` ergänzt die eigenen Teile. Der Nutzer schickt nur diese Datei: Neue Zustände und Quellen dort aufnehmen. Teile als `lambda`, weil sie erst bei geladenem Eintrag gerechnet werden.
- **Icon:** Motiv in `dev/brand.py`, dann `python dev/brand.py` und `brand/` committen.
- **Version** in `const.py`, `manifest.json` und README „Stand“, dazu „## x.y.z – TT.MM.JJJJ“ in `CHANGELOG.md` mit Punkten für Nutzer (deutsch, ohne Interna). Die CI legt daraus das Release an.
- **Sandkasten:** `dev/sandbox.json` beschreibt Simulator (falls nötig), Eingaben im Config-Flow und die Seiten für Screenshots.

## Prüfen (vor jedem Commit)

```bash
pytest tests -q && node --test tests/*.mjs
pytest tests_gemeinsam -q -n auto
ruff check custom_components tests tests_gemeinsam dev && ruff format --check custom_components && mypy
python dev/screenshot.py /tmp/shots
python dev/ha_sandbox.py /tmp/ha-shots
```

Grüne Tests heißen nicht „funktioniert an der Anlage“. Sag dem Nutzer, was er an der echten Anlage prüfen soll.
