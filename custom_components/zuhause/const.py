"""Konstanten der Integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "zuhause"
VERSION: Final = "0.1.0"
SCAN_INTERVAL: Final = timedelta(seconds=30)

PANEL_URL: Final = "zuhause"
PANEL_TITLE: Final = "Zuhause"
PANEL_ICON: Final = "mdi:home-heart"
STATIC_URL: Final = "/zuhause_static"
