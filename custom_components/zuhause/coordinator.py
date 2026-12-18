"""Rechnet die Übersicht alle 30 s neu, für den Sensor „Lage“."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN, SCAN_INTERVAL
from .geraet import kacheln as k
from .sammler import sammeln

_LOGGER = logging.getLogger(__name__)

type ZuhauseConfigEntry = ConfigEntry[ZuhauseCoordinator]


@dataclass(frozen=True)
class Uebersicht:
    """Lage über alles, ein Satz und die Kacheln."""

    lage: str
    satz: str
    kacheln: list[k.Kachel]

    def als_dict(self) -> dict[str, object]:
        return {
            "lage": self.lage,
            "satz": self.satz,
            "kacheln": [x.als_dict() for x in self.kacheln],
        }


def uebersicht(hass: HomeAssistant) -> Uebersicht:
    """Übersicht jetzt, aus den aktuellen Zuständen."""
    kacheln = sammeln(hass)
    lage, satz = k.gesamt(kacheln)
    return Uebersicht(lage, satz, kacheln)


class ZuhauseCoordinator(DataUpdateCoordinator[Uebersicht]):
    """Liest nichts selbst, fasst nur die Zustände der anderen Integrationen zusammen."""

    config_entry: ZuhauseConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ZuhauseConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL
        )

    async def _async_update_data(self) -> Uebersicht:
        return uebersicht(self.hass)
