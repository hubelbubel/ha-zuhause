"""Alle eigenen Integrationen zusammen in einem echten Home Assistant.

Die anderen Repos liegen neben diesem (oder in dem Ordner aus der Umgebungsvariable
`INTEGRATIONEN`). Ihre Ordner unter custom_components werden in einen gemeinsamen Ordner
verlinkt, so lädt Home Assistant sie wie nach einer Installation über HACS. Nachgestellt sind nur
die Geräte: Wärmepumpe und Wechselrichter als Modbus-Simulator, Roboter als MQTT-Gerät, Portier
und MOVA Hub im Demo-Modus, Zigbee2MQTT als MQTT-Meldungen.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
from types import MappingProxyType, ModuleType
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest

HIER = Path(__file__).resolve().parents[1]
ORDNER = Path(os.environ.get("INTEGRATIONEN") or HIER.parent).resolve()
REPOS = {
    "energy_hub": "ha-energy-hub",
    "solar": "ha-solar",
    "dimplex_wpm": "ha-dimplex-wpm",
    "raumklima": "ha-raumklima",
    "portier": "ha-portier",
    "mova_cockpit": "ha-mova-vacuum-card",
    "schalter": "ha-schalter",
    "zuhause": HIER.name,
}


def _repo(domain: str) -> Path:
    return HIER if domain == "zuhause" else ORDNER / REPOS[domain]


def _verlinken() -> tempfile.TemporaryDirectory[str]:
    """Ein Ordner custom_components mit allen Integrationen, vorn im Suchpfad."""
    fehlt = [
        REPOS[d]
        for d in REPOS
        if not (_repo(d) / "custom_components" / d / "manifest.json").is_file()
    ]
    if fehlt:
        pytest.exit(f"Es fehlen Repos in {ORDNER}: {', '.join(fehlt)}", returncode=2)
    tmp = tempfile.TemporaryDirectory(prefix="gemeinsam-")
    ziel = Path(tmp.name) / "custom_components"
    ziel.mkdir()
    (ziel / "__init__.py").touch()
    for domain in REPOS:
        (ziel / domain).symlink_to(_repo(domain) / "custom_components" / domain)
    sys.path.insert(0, tmp.name)
    return tmp


_GEMEINSAM = _verlinken()

# Erst jetzt, damit Home Assistant und die Tests den gemeinsamen Ordner nehmen
import custom_components  # noqa: E402

assert custom_components.__file__ == str(
    Path(_GEMEINSAM.name) / "custom_components" / "__init__.py"
)

from homeassistant.config_entries import ConfigSubentry  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.helpers import device_registry as dr, entity_registry as er  # noqa: E402
from homeassistant.setup import async_setup_component  # noqa: E402
from homeassistant.util import dt as dt_util  # noqa: E402
from modbus_connection.mock import MockModbusConnection, MockModbusUnit  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402


def _aus_datei(name: str, pfad: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, pfad)
    assert spec and spec.loader
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


WPM_WERTE = _aus_datei("wpm_werte", _repo("dimplex_wpm") / "tests" / "sample.py")
SMART_GRID_REGISTER = 374
STOERUNG_REGISTER = 105


def _u32(wert: int) -> list[int]:
    return [wert >> 16, wert & 0xFFFF]


# Wechselrichter: am Netz, 3120 W an PV1, heute 8,4 kWh
WR_WERTE: dict[int, int | list[int]] = {
    1028: 2,
    1156: 5001,
    1412: [6124, 510, 312, 0, 0, 0],
    1668: _u32(840),
    1670: _u32(142103),
    1672: _u32(620),
    1674: _u32(98765),
    1676: _u32(90),
    1678: _u32(31234),
    1680: _u32(310),
    1682: _u32(54321),
}


@dataclass
class Haus:
    """Die eingerichteten Einträge und die Geräte dahinter."""

    eintraege: dict[str, MockConfigEntry]
    wpm: MockModbusUnit
    wechselrichter: MockModbusUnit

    def entity_id(self, hass: HomeAssistant, art: str, domain: str, key: str) -> str:
        """Entität einer eigenen Integration über den Schlüssel, nicht über den Namen."""
        entity_id = er.async_get(hass).async_get_entity_id(
            art, domain, f"{self.eintraege[domain].entry_id}_{key}"
        )
        assert entity_id, f"{domain} hat keine Entität {art} mit dem Schlüssel {key}"
        return entity_id


@pytest.fixture(autouse=True)
def umgebung(recorder_mock: Any, enable_custom_integrations: Any) -> None:
    """Recorder läuft, die Integrationen kommen aus dem gemeinsamen Ordner."""


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Verzögertes Speichern (`Store`) darf am Ende noch ausstehen."""
    return True


@pytest.fixture
def wpm() -> MockModbusUnit:
    unit = MockModbusConnection().for_unit(1)
    WPM_WERTE.load(unit)
    return unit


@pytest.fixture
def wechselrichter() -> MockModbusUnit:
    unit = MockModbusConnection().for_unit(1)
    for adresse, wert in WR_WERTE.items():
        unit.holding[adresse] = wert
    return unit


@pytest.fixture(autouse=True)
def modbus(wpm: MockModbusUnit, wechselrichter: MockModbusUnit) -> Generator[None]:
    """Statt echter Verbindungen bekommen Dimplex und Solar je ihren Simulator."""

    def ersatz(unit: MockModbusUnit) -> Any:
        @asynccontextmanager
        async def temporaer(hass: HomeAssistant, params: Any, unit_id: int) -> AsyncIterator[Any]:
            yield unit

        return temporaer

    with (
        patch("custom_components.dimplex_wpm.async_get_unit", return_value=wpm),
        patch("custom_components.dimplex_wpm.config_flow.async_get_temporary_unit", ersatz(wpm)),
        patch("custom_components.solar.async_get_unit", return_value=wechselrichter),
        patch(
            "custom_components.solar.config_flow.async_get_temporary_unit", ersatz(wechselrichter)
        ),
    ):
        yield


def _messwerte(hass: HomeAssistant) -> None:
    """Netz, Akku und Raumsensoren, wie sie andere Integrationen liefern."""
    leistung = {
        "unit_of_measurement": "W",
        "device_class": "power",
        "state_class": "measurement",
    }
    hass.states.async_set("sensor.netz", "-2900", leistung)
    hass.states.async_set("sensor.akku", "600", leistung)
    hass.states.async_set("sensor.akku_soc", "76", {"unit_of_measurement": "%"})
    for name, t, rf in (("aussen", 3, 85), ("bad", 22, 45), ("flur", 21, 45)):
        hass.states.async_set(
            f"sensor.{name}_t",
            str(t),
            {"unit_of_measurement": "°C", "device_class": "temperature"},
        )
        hass.states.async_set(
            f"sensor.{name}_rf", str(rf), {"unit_of_measurement": "%", "device_class": "humidity"}
        )


def _roboter(hass: HomeAssistant) -> None:
    """Roboter mit Sauger und Akku, wie ihn das Add-on MOVA Local über MQTT anlegt."""
    mqtt = hass.config_entries.async_entries("mqtt")[0]
    geraet = dr.async_get(hass).async_get_or_create(
        config_entry_id=mqtt.entry_id,
        identifiers={("mqtt", "mova_local_1001")},
        name="Robbi",
        manufacturer="MOVA",
    )
    registry = er.async_get(hass)
    for art, key, zustand, klasse in (
        ("vacuum", "vacuum", "docked", None),
        ("sensor", "battery", "100", "battery"),
    ):
        e = registry.async_get_or_create(
            art,
            "mqtt",
            f"mova_local_1001_{key}",
            suggested_object_id=f"robbi_{key}",
            device_id=geraet.id,
            config_entry=mqtt,
            original_device_class=klasse,
        )
        hass.states.async_set(e.entity_id, zustand, {"friendly_name": f"Robbi {key}"})


def _raum(name: str) -> dict[str, Any]:
    key = name.lower()
    return ConfigSubentry(
        data=MappingProxyType(
            {
                "temperatur": f"sensor.{key}_t",
                "feuchte": f"sensor.{key}_rf",
                "daemmung": "gedaemmt",
                "korrektur": 0,
                "empfaenger": [],
            }
        ),
        subentry_id=f"id_{key}",
        subentry_type="raum",
        title=name,
        unique_id=None,
    ).as_dict()


@pytest.fixture
async def haus(
    hass: HomeAssistant,
    wpm: MockModbusUnit,
    wechselrichter: MockModbusUnit,
    mqtt_mock: Any,
    freezer: FrozenDateTimeFactory,
) -> AsyncIterator[Haus]:
    """Alle Integrationen eingerichtet. Der Energy Hub nutzt die Entitäten von Solar und Dimplex."""
    from custom_components.raumklima.const import STANDARD

    await hass.config.async_update(language="de", time_zone="Europe/Berlin")
    # Feste Uhrzeit: Die Demo von Portier kennt kurz vor 8 Uhr Fehlversuche am Leser
    freezer.move_to(dt_util.now().replace(hour=14, minute=0, second=0))
    assert await async_setup_component(hass, "http", {})
    _messwerte(hass)
    _roboter(hass)
    haus = Haus({}, wpm, wechselrichter)

    async def einrichten(domain: str, **kw: Any) -> None:
        eintrag = MockConfigEntry(domain=domain, title=domain, **kw)
        eintrag.add_to_hass(hass)
        assert await hass.config_entries.async_setup(eintrag.entry_id), domain
        await hass.async_block_till_done()
        haus.eintraege[domain] = eintrag

    await einrichten(
        "dimplex_wpm", data={"type": "tcp", "host": "192.0.2.50", "port": 502, "unit_id": 1}
    )
    await einrichten(
        "solar",
        unique_id="solar",
        version=1,
        minor_version=2,
        data={"host": "192.0.2.20", "port": 502, "unit_id": 1},
    )

    def solar(key: str) -> str:
        return haus.entity_id(hass, "sensor", "solar", key)

    def dimplex(key: str, art: str = "sensor") -> str:
        return haus.entity_id(hass, art, "dimplex_wpm", key)

    await einrichten(
        "energy_hub",
        options={
            "surplus_source": "grid",
            "ent_grid_power": "sensor.netz",
            "ent_battery_power": "sensor.akku",
            "ent_battery_soc": "sensor.akku_soc",
            "ent_pv_power": solar("azzurro_pv_leistung"),
            "ent_flow": dimplex("flow_temperature"),
            "ent_dhw": dimplex("hot_water_temperature"),
            "ent_outdoor": dimplex("outdoor_temperature"),
            "ent_storage": dimplex("regenerative_temperature"),
            "ent_status": dimplex("status"),
            "ent_lock": dimplex("lock"),
            "ent_fault": dimplex("fault"),
            "ent_compressor": dimplex("compressor_1", "binary_sensor"),
            "ent_smart_grid": dimplex("smart_grid", "select"),
            "actuator": "smart_grid",
        },
    )
    await einrichten(
        "raumklima",
        data={"aussen_temperatur": "sensor.aussen_t", "aussen_feuchte": "sensor.aussen_rf"},
        options=dict(STANDARD),
        subentries_data=[_raum("Bad"), _raum("Flur")],
    )
    await einrichten("portier", unique_id="demo", data={"device_id": "demo"})
    await einrichten("mova_cockpit", data={"url": "demo"})
    await einrichten("schalter", data={"basis": "zigbee2mqtt"})
    await einrichten("zuhause", data={})
    yield haus
    for eintrag in reversed(haus.eintraege.values()):
        if eintrag.state.recoverable:
            await hass.config_entries.async_unload(eintrag.entry_id)
    await hass.async_block_till_done()
