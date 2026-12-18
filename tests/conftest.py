"""Gemeinsame Fixtures: echtes Home Assistant, die anderen Integrationen als Einträge mit Zuständen."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.zuhause.const import DOMAIN


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Die Integration aus custom_components laden."""


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, data={}, title="Zuhause")


@pytest.fixture
async def loaded(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def eigene(  # noqa: PLR0917
    hass: HomeAssistant,
    quelle: MockConfigEntry,
    domain: str,
    key: str,
    state: str,
    attrs: dict[str, Any] | None = None,
    *,
    unique_id: str | None = None,
    device_id: str | None = None,
) -> str:
    """Legt eine Entität einer anderen Integration im Register an und setzt ihren Zustand."""
    e = er.async_get(hass).async_get_or_create(
        domain,
        quelle.domain,
        unique_id or f"{quelle.entry_id}_{key}",
        config_entry=quelle,
        device_id=device_id,
        suggested_object_id=f"{quelle.domain}_{key}",
    )
    hass.states.async_set(e.entity_id, state, attrs or {})
    return e.entity_id


@pytest.fixture
def anlage(hass: HomeAssistant) -> dict[str, MockConfigEntry]:
    """Alle sechs Integrationen wie beim Nutzer, mit ruhigen Werten."""
    out: dict[str, MockConfigEntry] = {}

    hub = MockConfigEntry(
        domain="energy_hub",
        data={},
        options={
            "ent_pv_power": "sensor.pv_power",
            "ent_house_power": "sensor.haus",
            "ent_grid_power": "sensor.netz",
            "ent_battery_soc": "sensor.akku_soc",
            "grid_sign": "import_positive",
        },
    )
    hub.add_to_hass(hass)
    out["energy_hub"] = hub
    hass.states.async_set("sensor.pv_power", "4250")
    hass.states.async_set("sensor.haus", "820")
    hass.states.async_set("sensor.netz", "-2900")
    hass.states.async_set("sensor.akku_soc", "76")
    hass.states.async_set("sensor.pv_today", "12.4")
    eigene(
        hass,
        hub,
        "sensor",
        "mode",
        "normal",
        {"reason": "Überschuss reicht noch nicht.", "dry_run": False},
    )
    eigene(hass, hub, "binary_sensor", "problem", "off")

    solar = MockConfigEntry(
        domain="solar",
        data={},
        options={"ent_pv_power": "sensor.pv_power", "ent_pv_energy_today": "sensor.pv_today"},
    )
    solar.add_to_hass(hass)
    out["solar"] = solar
    eigene(hass, solar, "sensor", "optimierer", "16", {"gesamt": 16, "ausgefallen": []})
    eigene(hass, solar, "sensor", "status", "am_netz")
    eigene(hass, solar, "binary_sensor", "problem", "off", {"probleme": []})

    wpm = MockConfigEntry(domain="dimplex_wpm", data={})
    wpm.add_to_hass(hass)
    out["dimplex_wpm"] = wpm
    for key, value in {
        "status": "heating",
        "lock": "none",
        "fault": "none",
        "flow_temperature": "34.5",
        "hot_water_temperature": "48",
        "regenerative_temperature": "61",
        "outdoor_temperature": "3.2",
    }.items():
        eigene(hass, wpm, "sensor", key, value)

    klima = MockConfigEntry(domain="raumklima", data={})
    klima.add_to_hass(hass)
    out["raumklima"] = klima
    dev = dr.async_get(hass)
    for raum, stufe in (("Bad", "lueften"), ("Wohnzimmer", "gut"), ("Schlafzimmer", "gut")):
        d = dev.async_get_or_create(
            config_entry_id=klima.entry_id, identifiers={("raumklima", raum)}, name=raum
        )
        eigene(hass, klima, "sensor", "status", stufe, unique_id=f"{raum}_status", device_id=d.id)

    portier = MockConfigEntry(domain="portier", data={})
    portier.add_to_hass(hass)
    out["portier"] = portier
    eigene(hass, portier, "sensor", "zuletzt_von", "Anna")
    eigene(hass, portier, "sensor", "zuletzt_um", "2026-12-18T13:05:00+00:00")
    eigene(hass, portier, "sensor", "fehlversuche", "0")

    mova = MockConfigEntry(domain="mova_cockpit", data={})
    mova.add_to_hass(hass)
    out["mova_cockpit"] = mova
    addon = MockConfigEntry(domain="mqtt", data={})
    addon.add_to_hass(hass)
    robo = dev.async_get_or_create(
        config_entry_id=addon.entry_id, identifiers={("mqtt", "mova_local_1")}, name="Robbi"
    )
    eigene(
        hass,
        mova,
        "sensor",
        "naechster_lauf",
        "unknown",
        unique_id="did1_naechster_lauf",
        device_id=robo.id,
    )
    v = er.async_get(hass).async_get_or_create(
        "vacuum", "mqtt", "robbi_vac", device_id=robo.id, config_entry=addon
    )
    hass.states.async_set(v.entity_id, "docked", {"battery_level": 100})
    return out
