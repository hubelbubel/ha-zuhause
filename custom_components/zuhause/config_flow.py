"""Einrichtung: nichts einzugeben, die Übersicht findet die Integrationen selbst."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
import probatio

from .const import DOMAIN
from .sammler import QUELLEN

TITLE = "Zuhause"


class ZuhauseConfigFlow(ConfigFlow, domain=DOMAIN):
    """Legt den einen Eintrag an und nennt, welche Integrationen gefunden wurden."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={})
        gefunden = [d for d in QUELLEN if self.hass.config_entries.async_entries(d)]
        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema({}),
            description_placeholders={"gefunden": str(len(gefunden))},
        )
