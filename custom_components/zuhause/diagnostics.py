"""Diagnose-Download: die Übersicht, der Stand der eigenen Integrationen und ein Verzeichnis.

Das Verzeichnis listet alle Entitäten und Automationen des Hauses ohne Werte. Damit lassen sich
Namen nachschlagen, die für eine andere Integration gebraucht werden. Personen, Handys und
Kalender fehlen darin.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import VERSION
from .coordinator import ZuhauseConfigEntry, uebersicht
from .diagnose import PRIVAT, async_diagnose, genannte_entitaeten
from .sammler import QUELLEN, quellen

_OHNE_PLATTFORM = frozenset({"mobile_app"})
_KEIN_WERT = ("unavailable", "unknown")


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZuhauseConfigEntry
) -> dict[str, Any]:
    """Alles für Fragen zur Übersicht und zum Zusammenspiel der Integrationen."""
    return await async_diagnose(
        hass,
        entry,
        VERSION,
        {
            "uebersicht": lambda: uebersicht(hass).als_dict(),
            "eigene_integrationen": lambda: _integrationen(hass),
            "eintraege": lambda: _eintraege(hass),
            "alle_automationen": lambda: _automationen(hass),
            "verzeichnis": lambda: _verzeichnis(hass),
        },
        quellen=lambda: quellen(hass),
        protokoll=QUELLEN,
        # Namen von der Haustür stehen in der Kachel von Portier
        ersetzen=_namen(hass),
    )


def _namen(hass: HomeAssistant) -> dict[str, str]:
    """Wer zuletzt geöffnet hat (Portier) und die Bewohner, durch Platzhalter ersetzt."""
    namen = [s.name for s in hass.states.async_all("person")]
    for e in er.async_get(hass).entities.values():
        if e.platform == "portier" and e.unique_id.endswith("_zuletzt_von"):
            state = hass.states.get(e.entity_id)
            if state is not None and state.state not in _KEIN_WERT:
                namen.append(state.state)
    return {name: f"Person {i}" for i, name in enumerate(dict.fromkeys(namen), 1)}


def _integrationen(hass: HomeAssistant) -> dict[str, Any]:
    """Je eigener Integration: Zustand und Entitäten ohne Wert."""
    registry = er.async_get(hass)
    out: dict[str, Any] = {}
    for domain in QUELLEN:
        zeilen = []
        for e in hass.config_entries.async_entries(domain):
            ids = [
                x.entity_id
                for x in er.async_entries_for_config_entry(registry, e.entry_id)
                if x.disabled_by is None
            ]
            zeilen.append(
                {
                    "zustand": e.state,
                    "grund": e.reason,
                    "deaktiviert": e.disabled_by,
                    "entitaeten": len(ids),
                    "ohne_wert": [
                        i for i in ids if (s := hass.states.get(i)) is None or s.state in _KEIN_WERT
                    ],
                }
            )
        out[domain] = zeilen or "nicht eingerichtet"
    return out


def _eintraege(hass: HomeAssistant) -> list[str]:
    """Alle Integrationen des Hauses mit Zustand, ohne Titel (dort stehen oft Namen)."""
    return sorted(
        f"{e.domain}: {e.state.value}" + (f" ({e.reason})" if e.reason else "")
        for e in hass.config_entries.async_entries()
        if e.domain not in _OHNE_PLATTFORM
    )


def _automationen(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Alle Automationen mit ihren Entitäten; zeigt doppelte Steuerungen und tote Verweise."""
    registry = er.async_get(hass)
    komponente: Any = hass.data.get("automation")
    out = []
    for state in hass.states.async_all("automation"):
        objekt = komponente.get_entity(state.entity_id) if komponente else None
        benutzt = sorted(
            # Ohne Punkt: Registry-IDs, die der Editor bei Geräteauslösern einträgt
            e
            for e in genannte_entitaeten(objekt)
            if "." in e and e.split(".", 1)[0] not in PRIVAT
        )
        out.append(
            {
                "entity_id": state.entity_id,
                "name": state.name,
                "zustand": state.state,
                "zuletzt": state.attributes.get("last_triggered"),
                "benutzt": benutzt,
                "fehlt": [
                    e
                    for e in benutzt
                    if hass.states.get(e) is None and registry.async_get(e) is None
                ],
            }
        )
    return out


def _verzeichnis(hass: HomeAssistant) -> list[str]:
    """Jede Entität in einer Zeile: ID | Name | Plattform | Einheit | Geräteklasse."""
    registry = er.async_get(hass)
    out = []
    for state in hass.states.async_all():
        eintrag = registry.async_get(state.entity_id)
        plattform = eintrag.platform if eintrag else ""
        if state.domain in PRIVAT or plattform in _OHNE_PLATTFORM:
            continue
        felder = (
            state.entity_id,
            state.name,
            plattform,
            state.attributes.get("unit_of_measurement"),
            state.attributes.get("device_class"),
        )
        zeile = " | ".join(str(f or "–") for f in felder)
        out.append(zeile + (" | ohne Wert" if state.state in _KEIN_WERT else ""))
    return sorted(out)
