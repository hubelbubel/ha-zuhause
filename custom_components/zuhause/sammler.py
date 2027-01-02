"""Sammelt die Zustände der eigenen Integrationen und macht daraus Kacheln.

Die Entitäten findet die Übersicht über das Entitätsregister (Plattform und unique_id), so
spielen umbenannte Entitäts-IDs keine Rolle. Werte, die eine Integration nur auswählt (etwa die
Netzleistung im Energy Hub), kommen aus deren Einstellungen.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .geraet import kacheln as k

QUELLEN = ("energy_hub", "solar", "dimplex_wpm", "raumklima", "portier", "mova_cockpit")

# Name in der Kachel → Einstellung der Integration, die eine Entität nennt
_ENERGIE = {
    "pv": "ent_pv_power",
    "haus": "ent_house_power",
    "netz": "ent_grid_power",
    "akku_soc": "ent_battery_soc",
    "akku": "ent_battery_power",
}
_SOLAR = {"leistung": "ent_pv_power", "heute": "ent_pv_energy_today"}


def _z(hass: HomeAssistant, entity_id: str | None) -> k.Z | None:
    if not entity_id or (state := hass.states.get(entity_id)) is None:
        return None
    return k.Z(state.state, dict(state.attributes), str(state.attributes.get("friendly_name", "")))


def _eintrag(hass: HomeAssistant, domain: str) -> ConfigEntry | None:
    entries = [e for e in hass.config_entries.async_entries(domain) if not e.disabled_by]
    return entries[0] if entries else None


def _einstellungen(entry: ConfigEntry) -> dict[str, Any]:
    return {**entry.data, **entry.options}


def _eigene(hass: HomeAssistant, plattform: str, domain: str, unique_id: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(domain, plattform, unique_id)


def _geraetename(hass: HomeAssistant, device_id: str | None) -> str:
    device = dr.async_get(hass).async_get(device_id) if device_id else None
    return (device.name_by_user or device.name or "") if device else ""


def energie(hass: HomeAssistant, entry: ConfigEntry) -> k.Kachel:
    opt = _einstellungen(entry)
    eid = entry.entry_id
    werte = {
        **{name: _z(hass, opt[key]) for name, key in _ENERGIE.items() if opt.get(key)},
        "modus": _z(hass, _eigene(hass, "energy_hub", "sensor", f"{eid}_mode")),
        "problem": _z(hass, _eigene(hass, "energy_hub", "binary_sensor", f"{eid}_problem")),
    }
    return k.energie(
        werte,
        {
            "grid_sign": str(opt.get("grid_sign", "import_positive")),
            "battery_sign": str(opt.get("battery_sign", "discharge_positive")),
        },
    )


def solar(hass: HomeAssistant, entry: ConfigEntry) -> k.Kachel:
    opt = _einstellungen(entry)
    eid = entry.entry_id
    return k.solar(
        {
            **{name: _z(hass, opt.get(key)) for name, key in _SOLAR.items()},
            "optimierer": _z(hass, _eigene(hass, "solar", "sensor", f"{eid}_optimierer")),
            "status": _z(hass, _eigene(hass, "solar", "sensor", f"{eid}_status")),
            "problem": _z(hass, _eigene(hass, "solar", "binary_sensor", f"{eid}_problem")),
        }
    )


_DIMPLEX = {
    "status": "status",
    "sperre": "lock",
    "stoerung": "fault",
    "vorlauf": "flow_temperature",
    "warmwasser": "hot_water_temperature",
    "speicher": "regenerative_temperature",
    "aussen": "outdoor_temperature",
}


def waerme(hass: HomeAssistant, entry: ConfigEntry) -> k.Kachel:
    eid = entry.entry_id
    return k.waerme(
        {
            name: _z(hass, _eigene(hass, "dimplex_wpm", "sensor", f"{eid}_{key}"))
            for name, key in _DIMPLEX.items()
        }
    )


def raumklima(hass: HomeAssistant) -> k.Kachel:
    raeume: list[k.Z] = []
    for e in er.async_get(hass).entities.values():
        if e.platform != "raumklima" or e.domain != "sensor" or not e.unique_id.endswith("_status"):
            continue
        if e.disabled_by or (z := _z(hass, e.entity_id)) is None:
            continue
        raeume.append(k.Z(z.state, z.attributes, _geraetename(hass, e.device_id) or z.name))
    return k.raumklima(raeume)


def haustuer(hass: HomeAssistant, entry: ConfigEntry) -> k.Kachel:
    eid = entry.entry_id
    return k.haustuer(
        {
            name: _z(hass, _eigene(hass, "portier", domain, f"{eid}_{key}"))
            for name, domain, key in (
                ("von", "sensor", "zuletzt_von"),
                ("um", "sensor", "zuletzt_um"),
                ("fehlversuche", "sensor", "fehlversuche"),
                ("anlage", "alarm_control_panel", "alarmanlage"),
            )
        }
    )


def sauger(hass: HomeAssistant) -> k.Kachel:
    """Roboter: Geräte mit Entitäten von MOVA Cockpit; Zustand und Akku liefert das Add-on."""
    reg = er.async_get(hass)
    geraete = {
        e.device_id for e in reg.entities.values() if e.platform == "mova_cockpit" and e.device_id
    }
    roboter = []
    for device_id in sorted(geraete):
        eintraege = er.async_entries_for_device(reg, device_id)
        vacuum = next((e.entity_id for e in eintraege if e.domain == "vacuum"), None)
        akku = next(
            (
                e.entity_id
                for e in eintraege
                if e.domain == "sensor" and (e.device_class or e.original_device_class) == "battery"
            ),
            None,
        )
        zustand = _z(hass, vacuum)
        stand = k.zahl(_z(hass, akku))
        if stand is None and zustand is not None:
            stand = k.zahl(k.Z(str(zustand.attributes.get("battery_level", ""))))
        roboter.append(k.Roboter(_geraetename(hass, device_id), zustand, stand))
    return k.sauger(roboter)


def sammeln(hass: HomeAssistant) -> list[k.Kachel]:
    """Kacheln aller eingerichteten eigenen Integrationen, in fester Reihenfolge."""
    out: list[k.Kachel] = []
    if entry := _eintrag(hass, "energy_hub"):
        out.append(energie(hass, entry))
    if entry := _eintrag(hass, "solar"):
        out.append(solar(hass, entry))
    if entry := _eintrag(hass, "dimplex_wpm"):
        out.append(waerme(hass, entry))
    if _eintrag(hass, "raumklima"):
        out.append(raumklima(hass))
    if entry := _eintrag(hass, "portier"):
        out.append(haustuer(hass, entry))
    if _eintrag(hass, "mova_cockpit"):
        out.append(sauger(hass))
    return out


def quellen(hass: HomeAssistant) -> list[str]:
    """Entitäten, die in den Kacheln stecken können, für die Diagnose."""
    out: list[str | None] = []
    for domain, felder in (("energy_hub", _ENERGIE), ("solar", _SOLAR)):
        if entry := _eintrag(hass, domain):
            opt = _einstellungen(entry)
            out += [opt.get(key) for key in felder.values()]
    reg = er.async_get(hass)
    geraete = set()
    for e in reg.entities.values():
        if e.platform == "mova_cockpit" and e.device_id:
            geraete.add(e.device_id)
        elif (
            (e.platform == "energy_hub" and e.unique_id.endswith(("_mode", "_problem")))
            or (
                e.platform == "solar"
                and e.unique_id.endswith(("_optimierer", "_status", "_problem"))
            )
            or (
                e.platform == "dimplex_wpm"
                and e.domain == "sensor"
                and e.unique_id.endswith(tuple(f"_{key}" for key in _DIMPLEX.values()))
            )
            or (e.platform == "raumklima" and e.unique_id.endswith("_status"))
            or (
                e.platform == "portier"
                and e.unique_id.endswith(("_zuletzt_um", "_fehlversuche", "_alarmanlage"))
            )
        ):
            out.append(e.entity_id)
    for device_id in sorted(geraete):
        out += [
            e.entity_id
            for e in er.async_entries_for_device(reg, device_id)
            if e.domain == "vacuum" or (e.device_class or e.original_device_class) == "battery"
        ]
    return [e for e in out if e]
