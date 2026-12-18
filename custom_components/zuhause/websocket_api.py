"""WebSocket-Schnittstelle für das Panel."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import probatio

from .const import DOMAIN, VERSION
from .coordinator import uebersicht


@callback
def async_register(hass: HomeAssistant) -> None:
    """Meldet die Befehle an."""
    websocket_api.async_register_command(hass, ws_uebersicht)


@websocket_api.websocket_command({probatio.Required("type"): f"{DOMAIN}/uebersicht"})
@callback
def ws_uebersicht(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Lage, Satz und Kacheln, frisch aus den aktuellen Zuständen."""
    connection.send_result(msg["id"], {"version": VERSION, **uebersicht(hass).als_dict()})
