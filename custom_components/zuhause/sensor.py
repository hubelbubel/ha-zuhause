"""Sensor „Lage“: ok, Hinweis, Warnung oder Störung über alle Integrationen, Satz im Attribut."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, VERSION
from .coordinator import ZuhauseConfigEntry, ZuhauseCoordinator
from .geraet.kacheln import LAGEN

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZuhauseConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LageSensor(entry.runtime_data)])


class LageSensor(CoordinatorEntity[ZuhauseCoordinator], SensorEntity):
    """Ernsteste Lage aller Kacheln; für Automationen und Benachrichtigungen."""

    _attr_has_entity_name = True
    _attr_translation_key = "lage"
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator: ZuhauseCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_options = list(LAGEN)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_lage"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            translation_key="zuhause",
            entry_type=DeviceEntryType.SERVICE,
            sw_version=VERSION,
        )

    @property
    def native_value(self) -> str:
        return self.coordinator.data.lage

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "satz": data.satz,
            "auffaellig": [
                x.key for x in data.kacheln if x.lage in ("hinweis", "warnung", "stoerung")
            ],
        }
