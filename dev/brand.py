#!/usr/bin/env python3
"""Zeichen der Integration. Die Zeichnung in svg() für jede Integration neu gestalten.

Erzeugt docs/logo.svg, docs/logo-dark.svg und brand/icon.png, dark_icon.png (+@2x).
Aufruf: python dev/brand.py  (Playwright + Chrome/Chromium)
"""

from __future__ import annotations

from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

DOMAIN = "zuhause"
LIGHT = {"ink": "#1f1d19", "accent": "#c9962a", "window": "#e2b54d"}
DARK = {"ink": "#f5f2eb", "accent": "#edc96e", "window": "#edc96e"}


def svg(c: dict[str, str], size: int = 256) -> str:
    """Haus mit Dach in Gold, zwei hellen Fenstern und Tür."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{size}" height="{size}">'
        f'<path d="M56 116v108h144V116" fill="none" stroke="{c["ink"]}" stroke-width="16" '
        'stroke-linejoin="round"/>'
        f'<path d="M28 128 128 40l100 88" fill="none" stroke="{c["accent"]}" stroke-width="20" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<rect x="82" y="134" width="30" height="26" rx="5" fill="{c["window"]}"/>'
        f'<rect x="144" y="134" width="30" height="26" rx="5" fill="{c["window"]}"/>'
        f'<path d="M110 224v-38a18 18 0 0 1 36 0v38" fill="none" stroke="{c["ink"]}" stroke-width="14"/>'
        "</svg>"
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "custom_components" / DOMAIN / "brand"
    out.mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "logo.svg").write_text(svg(LIGHT) + "\n")
    (root / "docs" / "logo-dark.svg").write_text(svg(DARK) + "\n")
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome and Path("/opt/pw-browsers/chromium").exists():
        chrome = "/opt/pw-browsers/chromium"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        for name, palette in (("icon", LIGHT), ("dark_icon", DARK)):
            for px, suffix in ((256, ""), (512, "@2x")):
                page = browser.new_page(viewport={"width": px, "height": px})
                page.set_content(f'<body style="margin:0;background:transparent">{svg(palette, px)}</body>')
                page.screenshot(
                    path=str(out / f"{name}{suffix}.png"),
                    omit_background=True,
                    clip={"x": 0, "y": 0, "width": px, "height": px},
                )
                page.close()
        browser.close()
    print("ok")


if __name__ == "__main__":
    main()
