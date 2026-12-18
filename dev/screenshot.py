#!/usr/bin/env python3
"""Rendert die Vorschau (dev/preview.html) auf Handy und Tablet und meldet Konsolenfehler.

Aufruf:  python dev/screenshot.py /tmp/shots
"""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GROESSEN = {"handy": (390, 844), "tablet": (820, 1180)}
FAELLE = ("hinweis", "ok", "stoerung")


class _Still(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        """Kein Protokoll je Anfrage."""


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots")
    out.mkdir(parents=True, exist_ok=True)
    handler = partial(_Still, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fehler: list[str] = []
    with sync_playwright() as p:
        chrome = shutil.which("google-chrome") or shutil.which("chromium")
        if not chrome and Path("/opt/pw-browsers/chromium").exists():
            chrome = "/opt/pw-browsers/chromium"
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        for name, (w, h) in GROESSEN.items():
            for fall in FAELLE:
                for theme in ("dark", "light"):
                    page = browser.new_page(viewport={"width": w, "height": h})
                    page.on("console", lambda m: m.type == "error" and fehler.append(m.text))
                    page.on("pageerror", lambda e: fehler.append(str(e)))
                    url = f"http://127.0.0.1:{server.server_port}/dev/preview.html?lage={fall}&theme={theme}"
                    page.goto(url)
                    page.wait_for_timeout(400)
                    page.screenshot(path=str(out / f"{name}-{fall}-{theme}.png"), full_page=True)
                    page.close()
        browser.close()
    server.shutdown()
    for f in fehler:
        print("Konsolenfehler:", f)
    print(f"Bilder in {out}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
