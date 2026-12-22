#!/usr/bin/env python3
"""Erzeugt dev/preview-data.json aus dem Rechenkern (drei Fälle: hinweis, ok, stoerung).

Aufruf:  python dev/preview_data.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "kacheln", ROOT / "custom_components/zuhause/geraet/kacheln.py"
)
assert spec and spec.loader
k = importlib.util.module_from_spec(spec)
sys.modules["kacheln"] = k
spec.loader.exec_module(k)
Z = k.Z


def fall(fault: str = "none", bad: str = "lueften") -> dict[str, object]:
    kacheln = [
        k.energie(
            {
                "pv": Z("4250"),
                "haus": Z("820"),
                "netz": Z("-2900"),
                "akku_soc": Z("76"),
                "modus": Z("boost", {"reason": "PV-Überschuss 2,9 kW seit 12 min"}),
                "problem": Z("off"),
            },
            {},
        ),
        k.solar(
            {
                "leistung": Z("4250"),
                "heute": Z("12.4"),
                "optimierer": Z("16", {"gesamt": 16}),
                "status": Z("am_netz"),
                "problem": Z("off"),
            }
        ),
        k.waerme(
            {
                "status": Z("heating"),
                "sperre": Z("none"),
                "stoerung": Z(fault),
                "vorlauf": Z("34.5"),
                "warmwasser": Z("48"),
                "speicher": Z("61"),
                "aussen": Z("3.2"),
            }
        ),
        k.raumklima(
            [
                Z(bad, name="Bad"),
                Z("gut", name="Wohnzimmer"),
                Z("gut", name="Schlafzimmer"),
                Z("trocken", name="Büro"),
            ]
        ),
        k.haustuer({"von": Z("Anna"), "um": Z("2026-12-18T12:05:00+00:00"), "fehlversuche": Z("0")}),
        k.sauger([k.Roboter("MOVA E40", Z("docked"), 100)]),
    ]
    lage, satz = k.gesamt(kacheln)
    return {"version": "0.1.4", "lage": lage, "satz": satz, "kacheln": [x.als_dict() for x in kacheln]}


if __name__ == "__main__":
    out = {"hinweis": fall(), "ok": fall(bad="gut"), "stoerung": fall("n17_1", "schimmelgefahr")}
    (ROOT / "dev/preview-data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
