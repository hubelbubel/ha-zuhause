"""Einrichtung, Sensor „Lage“, Websocket und Diagnose in einem echten Home Assistant."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from .conftest import eigene


async def test_ohne_andere_integrationen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert loaded.state is ConfigEntryState.LOADED
    state = hass.states.get("sensor.zuhause_lage")
    assert state.state == "aus"
    assert state.attributes["satz"] == "Keine der eigenen Integrationen gefunden."


async def test_alle_kacheln(
    hass: HomeAssistant, anlage: dict[str, MockConfigEntry], loaded: MockConfigEntry, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "zuhause/uebersicht"})
    res = (await client.receive_json())["result"]
    kacheln = {k["key"]: k for k in res["kacheln"]}
    assert list(kacheln) == ["energie", "solar", "waerme", "raumklima", "haustuer", "sauger"]
    assert res["lage"] == "hinweis"
    assert res["satz"] == "Raumklima: Bad: lüften."

    energie = kacheln["energie"]
    assert energie["lage"] == "ok"
    assert energie["satz"] == "Normalbetrieb: Überschuss reicht noch nicht."
    assert [(w["name"], w["wert"]) for w in energie["werte"]] == [
        ("Dach", 4250.0),
        ("Haus", 820.0),
        ("Einspeisung", 2900.0),
        ("Akku", 76.0),
    ]
    assert energie["pfad"] == "/energy-hub?tab=overview"

    assert kacheln["solar"]["satz"] == "Wechselrichter speist ein."
    assert kacheln["solar"]["werte"][2]["wert"] == "16/16"
    assert kacheln["waerme"]["satz"] == "Heizt."
    assert [w["wert"] for w in kacheln["waerme"]["werte"]] == [34.5, 48.0, 61.0, 3.2]
    assert kacheln["raumklima"]["werte"][0] == {
        "name": "Bad",
        "wert": "lüften",
        "einheit": "",
        "art": "text",
        "entity_id": None,
    }
    assert kacheln["haustuer"]["satz"] == "Zuletzt geöffnet von Anna."
    assert kacheln["sauger"]["satz"] == "In der Station."
    assert kacheln["sauger"]["werte"][0]["wert"] == 100.0


async def test_lage_folgt_den_zustaenden(
    hass: HomeAssistant,
    anlage: dict[str, MockConfigEntry],
    loaded: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    assert hass.states.get("sensor.zuhause_lage").state == "hinweis"
    eigene(hass, anlage["dimplex_wpm"], "sensor", "fault", "n17_1")
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.zuhause_lage")
    assert state.state == "stoerung"
    assert state.attributes["auffaellig"] == ["waerme", "raumklima"]
    assert state.attributes["satz"].startswith("Wärme: Störung N17.1")


async def test_umbenannte_entitaet_wird_gefunden(
    hass: HomeAssistant, anlage: dict[str, MockConfigEntry], loaded: MockConfigEntry, hass_ws_client
) -> None:
    from homeassistant.helpers import entity_registry as er

    reg = er.async_get(hass)
    alt = reg.async_get_entity_id(
        "sensor", "dimplex_wpm", f"{anlage['dimplex_wpm'].entry_id}_status"
    )
    reg.async_update_entity(alt, new_entity_id="sensor.wp_status")
    hass.states.async_set("sensor.wp_status", "hot_water")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "zuhause/uebersicht"})
    res = (await client.receive_json())["result"]
    waerme = next(k for k in res["kacheln"] if k["key"] == "waerme")
    assert waerme["satz"] == "Bereitet Warmwasser."


async def test_panel_und_entladen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert "zuhause" in hass.data["frontend_panels"]
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED
    assert "zuhause" not in hass.data["frontend_panels"]


async def test_diagnose(
    hass: HomeAssistant, anlage: dict[str, MockConfigEntry], loaded: MockConfigEntry, hass_client
) -> None:
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert not [k for k, v in result.items() if isinstance(v, dict) and "fehler" in v]
    assert result["uebersicht"]["lage"] == "hinweis"
    assert len(result["uebersicht"]["kacheln"]) == 6


async def test_diagnose_nennt_tote_verweise(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_client
) -> None:
    hass.states.async_set("sensor.netz", "5")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Wallbox",
                "triggers": {"trigger": "state", "entity_id": "sensor.netz"},
                "conditions": "{{ states('sensor.pv_power') | float(0) > 0 }}",
                "actions": {"action": "switch.turn_on"},
            }
        },
    )
    await hass.async_block_till_done()
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    (auto,) = result["alle_automationen"]
    assert auto["benutzt"] == ["sensor.netz", "sensor.pv_power"]
    assert auto["fehlt"] == ["sensor.pv_power"]
