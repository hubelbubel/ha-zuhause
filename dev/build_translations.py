#!/usr/bin/env python3
"""Erzeugt strings.json, translations/de.json und translations/en.json aus einer Quelle.

Aufruf (im Hauptordner):  python dev/build_translations.py
Texte nur hier ändern; die JSON-Dateien sind generiert. Jeder Text ist (deutsch, englisch).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DOMAIN = "zuhause"
ROOT = Path(__file__).parents[1] / "custom_components" / DOMAIN

T = tuple[str, str]

CONFIG: dict[str, Any] = {
    "step": {
        "user": {
            "title": ("Zuhause einrichten", "Set up Zuhause"),
            "description": (
                "Die Übersicht zeigt eine Kachel je eigener Integration (Energy Hub, Solar, Dimplex, "
                "Raumklima, Portier, MOVA Cockpit). Gefunden: {gefunden}. Fehlende kommen später "
                "von selbst dazu.",
                "The overview shows one tile per own integration (Energy Hub, Solar, Dimplex, "
                "Raumklima, Portier, MOVA Cockpit). Found: {gefunden}. Missing ones appear later "
                "on their own.",
            ),
        },
    },
    "abort": {
        "single_instance_allowed": ("Zuhause ist schon eingerichtet.", "Zuhause is already set up."),
    },
}
DEVICE: dict[str, T] = {"zuhause": ("Zuhause", "Zuhause")}
LAGE: dict[str, T] = {
    "ok": ("In Ordnung", "OK"),
    "hinweis": ("Hinweis", "Notice"),
    "warnung": ("Warnung", "Warning"),
    "stoerung": ("Störung", "Fault"),
    "aus": ("Keine Daten", "No data"),
}


def pick(value: Any, lang: int) -> Any:
    """Wählt aus (deutsch, englisch) rekursiv eine Sprache."""
    if isinstance(value, tuple):
        return value[lang]
    if isinstance(value, dict):
        return {k: pick(v, lang) for k, v in value.items()}
    return value


def build(lang: int) -> dict[str, Any]:
    return {
        "config": pick(CONFIG, lang),
        "device": {k: {"name": v[lang]} for k, v in DEVICE.items()},
        "entity": {
            "sensor": {
                "lage": {
                    "name": ("Lage", "Status")[lang],
                    "state": {k: v[lang] for k, v in LAGE.items()},
                    "state_attributes": {
                        "satz": {"name": ("Satz", "Sentence")[lang]},
                        "auffaellig": {"name": ("Auffällig", "Attention")[lang]},
                    },
                }
            }
        },
    }


def main() -> None:
    dump = lambda d: json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "translations").mkdir(exist_ok=True)
    (ROOT / "strings.json").write_text(dump(build(1)))
    (ROOT / "translations" / "en.json").write_text(dump(build(1)))
    (ROOT / "translations" / "de.json").write_text(dump(build(0)))


if __name__ == "__main__":
    main()
