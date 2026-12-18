"""Diagnose-Download: die Übersicht, wie sie gerade aussieht."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import ZuhauseConfigEntry, uebersicht


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZuhauseConfigEntry
) -> dict[str, Any]:
    return uebersicht(hass).als_dict()
