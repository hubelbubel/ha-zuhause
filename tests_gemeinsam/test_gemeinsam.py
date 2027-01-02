"""Zusammenspiel der eigenen Integrationen: Schlüssel, Attribute und Texte passen zueinander."""

from __future__ import annotations

from datetime import timedelta
import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_mqtt_message,
    async_fire_time_changed,
    async_mock_service,
)

from .conftest import REPOS, SMART_GRID_REGISTER, STOERUNG_REGISTER, Haus


async def _weiter(hass: HomeAssistant, sekunden: int = 61) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=sekunden))
    await hass.async_block_till_done(wait_background_tasks=True)


async def _kacheln(hass: HomeAssistant, hass_ws_client: Any) -> dict[str, dict[str, Any]]:
    """Die Übersicht, wie sie das Panel „Zuhause“ bekommt."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "zuhause/uebersicht"})
    antwort = await client.receive_json()
    assert antwort["success"], antwort
    return {k["key"]: k for k in antwort["result"]["kacheln"]}


async def test_alle_starten_ohne_fehler(
    hass: HomeAssistant, haus: Haus, caplog: pytest.LogCaptureFixture
) -> None:
    assert set(haus.eintraege) == set(REPOS)
    for domain, eintrag in haus.eintraege.items():
        assert eintrag.state is ConfigEntryState.LOADED, domain
    meldungen = [
        f"{r.name}: {r.getMessage()}"
        for r in (*caplog.get_records("setup"), *caplog.records)
        if r.levelno >= logging.WARNING
        and (
            any(d in r.name for d in REPOS)
            or (r.levelno >= logging.ERROR and any(d in r.getMessage() for d in REPOS))
        )
    ]
    assert meldungen == []
    eigene = [i.issue_id for i in ir.async_get(hass).issues.values() if i.domain in REPOS]
    assert eigene == []


async def test_seitenleiste_und_spruenge(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    """Jede Kachel springt in ein Panel, das es gibt."""
    panels = hass.data["frontend_panels"]
    for key, kachel in (await _kacheln(hass, hass_ws_client)).items():
        assert kachel["pfad"].strip("/").split("?")[0] in panels, key


async def test_kacheln_zeigen_echte_werte(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    """Ein umbenannter Schlüssel fällt hier als fehlender Wert auf."""
    kacheln = await _kacheln(hass, hass_ws_client)
    assert {key: k["lage"] for key, k in kacheln.items()} == dict.fromkeys(
        ("energie", "solar", "waerme", "raumklima", "haustuer", "sauger"), "ok"
    )
    werte = {key: {w["name"]: w["wert"] for w in k["werte"]} for key, k in kacheln.items()}
    assert werte["energie"] == {"Dach": 3120.0, "Haus": 820.0, "Einspeisung": 2900.0, "Akku": 76.0}
    assert werte["solar"] == {"Jetzt": 3120.0, "Heute": 8.4}
    assert werte["waerme"] == {"Vorlauf": 28.4, "Warmwasser": 50.4, "Speicher": 58.3, "Außen": 2.5}
    assert werte["raumklima"] == {"Bad": "gut", "Flur": "gut"}
    assert werte["haustuer"]["Zuletzt"] and werte["haustuer"]["Um"]
    assert werte["sauger"] == {"Robbi": 100.0}
    assert kacheln["energie"]["satz"].startswith("Normalbetrieb: ")
    assert kacheln["solar"]["satz"] == "Wechselrichter speist ein."
    assert kacheln["waerme"]["satz"] == "Heizt."
    assert hass.states.get("sensor.zuhause_lage").state == "ok"


async def test_stoerung_der_waermepumpe_kommt_ueberall_an(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    haus.wpm.holding[STOERUNG_REGISTER] = 1
    await haus.eintraege["dimplex_wpm"].runtime_data.async_refresh()
    await hass.async_block_till_done()
    kachel = (await _kacheln(hass, hass_ws_client))["waerme"]
    assert (kachel["lage"], kachel["satz"]) == ("stoerung", "Störung N17.1.")
    regler = haus.eintraege["energy_hub"].runtime_data
    await regler.async_evaluate()
    assert "fault" in regler._since


async def test_problem_des_energy_hub_steht_in_zuhause(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    """Zuhause zeigt den Klartext aus dem Energy Hub, nicht nur die Farbe."""
    hass.states.async_remove("sensor.netz")
    regler = haus.eintraege["energy_hub"].runtime_data
    await regler.async_evaluate()
    await hass.async_block_till_done()
    assert regler.problems
    kachel = (await _kacheln(hass, hass_ws_client))["energie"]
    assert kachel["lage"] == "warnung"
    assert kachel["meldungen"] == regler.problems
    assert kachel["satz"] == regler.problems[0]


async def test_problem_von_solar_steht_in_zuhause(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    haus.wechselrichter.holding[1028] = 5
    await haus.eintraege["solar"].runtime_data.async_refresh()
    await hass.async_block_till_done()
    kachel = (await _kacheln(hass, hass_ws_client))["solar"]
    assert kachel["lage"] == "warnung"
    assert kachel["satz"].startswith("Wechselrichter meldet: ")


@pytest.mark.parametrize(
    ("modus", "register"), [("boost", 11), ("strong", 13), ("setback", 12), ("normal", 10)]
)
async def test_energy_hub_stellt_die_waermepumpe(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any, modus: str, register: int
) -> None:
    """Die Vorgabe kommt mit den Standardnamen des Energy Hub im Register des WPM an."""
    vorher = "boost" if modus == "normal" else "normal"
    for ziel in (vorher, modus):
        await hass.services.async_call(
            "energy_hub", "set_override", {"mode": ziel, "minutes": 60}, blocking=True
        )
    await hass.async_block_till_done()
    assert haus.wpm.holding[SMART_GRID_REGISTER] == register
    zustand = hass.states.get(haus.entity_id(hass, "sensor", "energy_hub", "mode"))
    assert zustand.state == modus
    assert not zustand.attributes["dry_run"]
    kachel = (await _kacheln(hass, hass_ws_client))["energie"]
    assert "Regler unbekannt" not in kachel["satz"]


async def test_alarm_von_portier_steht_in_zuhause(
    hass: HomeAssistant, haus: Haus, hass_ws_client: Any
) -> None:
    portier = haus.eintraege["portier"].runtime_data
    anlage = portier.anlage
    hass.states.async_set("binary_sensor.flur", "off", {"device_class": "motion"})
    melder = {"binary_sensor.flur": True}
    anlage.einstellen({"aktiv": True, "testbetrieb": False, "melder": melder, "verzoegerung": 0})
    portier.einstellungen_geaendert()
    await hass.async_block_till_done()
    kachel = (await _kacheln(hass, hass_ws_client))["haustuer"]
    assert (kachel["lage"], kachel["werte"][-1]["wert"]) == ("ok", "unscharf")
    await anlage.scharf_schalten(None)
    anlage._ausloesen()
    await hass.async_block_till_done()
    kachel = (await _kacheln(hass, hass_ws_client))["haustuer"]
    assert (kachel["lage"], kachel["satz"]) == ("stoerung", "Alarm ausgelöst!")
    await anlage.unscharf_schalten(None)


async def test_wandschalter_schaltet_neben_allen_anderen(hass: HomeAssistant, haus: Haus) -> None:
    """Zigbee2MQTT und der Roboter teilen sich MQTT; der Tastendruck kommt trotzdem an."""
    licht = async_mock_service(hass, "light", "toggle")
    ieee = "0x0000000001700001"
    geraet = {
        "ieee_address": ieee,
        "friendly_name": "Flur",
        "disabled": False,
        "definition": {"model": "PTM 215Z"},
    }
    async_fire_mqtt_message(hass, "zigbee2mqtt/bridge/devices", json.dumps([geraet]))
    await hass.async_block_till_done()
    aktion = {"action": "light.toggle", "target": {"entity_id": ["light.flur"]}}
    zentrale = haus.eintraege["schalter"].runtime_data
    await zentrale.async_belegen(ieee, "1", "einfach", {"aktionen": [aktion]})
    for action in ("press_1", "release_1"):
        async_fire_mqtt_message(hass, "zigbee2mqtt/Flur", json.dumps({"action": action}))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data["entity_id"] for c in licht] == [["light.flur"]]


async def test_zuhause_kennt_alle_zustaende(hass: HomeAssistant, haus: Haus) -> None:
    """Neue Zustände einer Integration brauchen einen Text in Zuhause."""
    from custom_components.raumklima.klima import Stufe
    from custom_components.zuhause.geraet import kacheln as k

    def optionen(domain: str, key: str) -> set[str]:
        zustand = hass.states.get(haus.entity_id(hass, "sensor", domain, key))
        return set(zustand.attributes["options"])

    assert optionen("energy_hub", "mode") <= set(k.MODUS)
    assert optionen("dimplex_wpm", "status") <= set(k.WP_STATUS)
    assert optionen("dimplex_wpm", "lock") - {"none", "fault"} <= set(k.WP_SPERRE)
    assert optionen("solar", "status") - {"anderer"} <= set(k.SOLAR_STATUS)
    assert {s.value for s in Stufe} == set(k.STUFEN)


async def test_energy_hub_versteht_die_namen_der_waermepumpe(
    hass: HomeAssistant, haus: Haus
) -> None:
    """Warmwasser und Regenerativ-Sperre erkennt der Energy Hub an den Schlüsseln von Dimplex."""
    from custom_components.energy_hub import const as c, logic

    def optionen(key: str) -> list[str]:
        zustand = hass.states.get(haus.entity_id(hass, "sensor", "dimplex_wpm", key))
        return list(zustand.attributes["options"])

    assert [o for o in optionen("status") if logic.is_hot_water(o)] == ["hot_water"]
    sperren = logic.lock_values(str(c.DEFAULTS[c.CONF_LOCK_REGEN_VALUE]))
    assert [o for o in optionen("lock") if o in sperren] == ["regenerative"]


async def test_solar_uebernimmt_anordnung_vom_energy_hub(hass: HomeAssistant, haus: Haus) -> None:
    """Solar liest beim ersten Start die Kacheln aus der Speicherdatei des Energy Hub."""
    from custom_components.energy_hub import const as c
    from custom_components.solar import const as s
    from custom_components.solar.coordinator import _energy_hub_grid

    assert c.DOMAIN == s.ENERGY_HUB_DOMAIN
    regler = haus.eintraege["energy_hub"].runtime_data
    assert regler._store.key == s.ENERGY_HUB_STORE
    datei = Path(hass.config.path("gemeinsam-energy-hub.json"))
    inhalt = json.dumps({"data": {**regler._data, "pv_grid": {"A1": [0, 1]}}}, default=str)
    try:
        await hass.async_add_executor_job(datei.write_text, inhalt)
        assert await hass.async_add_executor_job(_energy_hub_grid, datei) == {"A1": [0, 1]}
    finally:
        await hass.async_add_executor_job(datei.unlink, True)


async def test_diagnose_von_zuhause_nennt_alle(
    hass: HomeAssistant, haus: Haus, hass_client: Any
) -> None:
    from pytest_homeassistant_custom_component.components.diagnostics import (
        get_diagnostics_for_config_entry,
    )

    eintrag: MockConfigEntry = haus.eintraege["zuhause"]
    ergebnis = await get_diagnostics_for_config_entry(hass, hass_client, eintrag)
    assert not [k for k, v in ergebnis.items() if isinstance(v, dict) and "fehler" in v]
    # Schalter hat keine Kachel in Zuhause
    for domain in set(REPOS) - {"zuhause", "schalter"}:
        (zeile,) = ergebnis["eigene_integrationen"][domain]
        assert zeile["zustand"] == "loaded", domain
        assert zeile["entitaeten"], domain


async def test_neu_laden_und_entladen(hass: HomeAssistant, haus: Haus, hass_ws_client: Any) -> None:
    """Jede Integration lässt sich im laufenden Betrieb neu laden, danach stimmen die Kacheln."""
    for domain, eintrag in haus.eintraege.items():
        assert await hass.config_entries.async_reload(eintrag.entry_id), domain
        await hass.async_block_till_done()
    await _weiter(hass)
    kacheln = await _kacheln(hass, hass_ws_client)
    assert {k["lage"] for k in kacheln.values()} == {"ok"}
    for domain, eintrag in reversed(haus.eintraege.items()):
        assert await hass.config_entries.async_unload(eintrag.entry_id), domain
    await hass.async_block_till_done()
