"""Rechenkern: Kacheln aus Zuständen, ohne Home Assistant."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from custom_components.zuhause.geraet import kacheln as k

Z = k.Z


def test_energie_vorzeichen_export_positiv_und_probebetrieb() -> None:
    kachel = k.energie(
        {"netz": Z("1500"), "modus": Z("boost", {"reason": "PV-Überschuss 3 kW", "dry_run": True})},
        {"grid_sign": "export_positive"},
    )
    assert ("Einspeisung", 1500.0) in [(w.name, w.wert) for w in kachel.werte]
    assert kachel.satz == "Wärmepumpe angehoben: PV-Überschuss 3 kW (Probebetrieb)"


def test_energie_haus_ohne_eigenen_sensor() -> None:
    e = {"pv": Z("900"), "netz": Z("300"), "akku": Z("200")}
    haus = lambda e, v: {w.name: w.wert for w in k.energie(e, v).werte}.get("Haus")  # noqa: E731
    assert haus(e, {}) == 1400
    assert haus(e, {"battery_sign": "charge_positive"}) == 1000
    assert haus({**e, "akku": Z("unavailable")}, {}) is None
    assert haus({**e, "haus": Z("1234")}, {}) == 1234


def test_raumklima_ohne_vorsatz() -> None:
    kachel = k.raumklima([Z("lueften", name="Raumklima Badezimmer")])
    assert (kachel.werte[0].name, kachel.satz) == ("Badezimmer", "Badezimmer: lüften.")


def test_energie_problem_ist_warnung() -> None:
    kachel = k.energie({"modus": Z("normal"), "problem": Z("on", {"problems": ["Netz fehlt."]})}, {})
    assert kachel.lage == k.WARNUNG
    assert (kachel.satz, kachel.meldungen) == ("Netz fehlt.", ["Netz fehlt."])


def test_solar_optimierer_aus_und_nacht() -> None:
    kachel = k.solar(
        {
            "leistung": Z("1200"),
            "optimierer": Z("15", {"gesamt": 16}),
            "problem": Z("on", {"probleme": ["optimierer_aus:A7"]}),
        }
    )
    assert kachel.lage == k.WARNUNG
    assert kachel.satz == "Optimierer A7 meldet nichts."
    assert kachel.werte[2].wert == "15/16"
    assert k.solar({"leistung": Z("0")}).satz == "Das Dach ruht."


def test_waerme_stoerung_und_keine_verbindung() -> None:
    assert k.waerme({"status": Z("heating"), "stoerung": Z("n17_2")}).lage == k.STOERUNG
    keine = k.waerme({"status": Z("unavailable")})
    assert (keine.lage, keine.satz) == (k.HINWEIS, "Keine Verbindung zum WPM.")
    assert (
        k.waerme({"status": Z("locked"), "sperre": Z("utility_lock")}).satz
        == "Gesperrt, EVU-Sperre."
    )
    assert (
        k.waerme({"status": Z("locked"), "sperre": Z("pump_prerun")}).satz
        == "Gesperrt, Pumpenvorlauf."
    )
    # ohne Kamin-Speicher keine Speicher-Kachel
    assert [w.name for w in k.waerme({"status": Z("off")}).werte] == [
        "Vorlauf",
        "Warmwasser",
        "Außen",
    ]


def test_raumklima_ernsteste_zuerst() -> None:
    raeume = [
        Z("gut", name="Küche"),
        Z("schimmelgefahr", name="Keller"),
        Z("feucht", name="Bad"),
        Z("lueften", name="Flur"),
    ]
    kachel = k.raumklima(raeume)
    assert kachel.lage == k.STOERUNG
    assert [w.name for w in kachel.werte] == ["Keller", "Bad", "Flur", "Küche"]
    assert kachel.satz == "Keller: Schimmelgefahr, Bad: feucht und 1 weitere."
    assert k.raumklima([]).lage == k.AUS


def test_raumklima_ohne_daten_verdeckt_nichts() -> None:
    raeume = [Z("keine_daten", name=f"Raum {i}") for i in range(4)]
    kachel = k.raumklima([*raeume, Z("schimmelgefahr", name="Keller")])
    assert kachel.werte[0].name == "Keller"
    assert kachel.satz == "Keller: Schimmelgefahr."


def test_einheiten_kw_und_wh() -> None:
    kw = {"unit_of_measurement": "kW"}
    kachel = k.solar({"leistung": Z("3.2", kw), "heute": Z("8400", {"unit_of_measurement": "Wh"})})
    assert [round(w.wert, 3) for w in kachel.werte] == [3200, 8.4]
    assert k.energie({"netz": Z("-1.5", kw)}, {}).werte[1].wert == 1500


@pytest.mark.parametrize("wert", ["nan", "inf", "-inf"])
def test_unsinnige_zahl_zaehlt_wie_keine(wert: str) -> None:
    """„nan“ von einem einzigen Sensor darf die Übersicht nicht ausfallen lassen."""
    assert k.solar({"leistung": Z(wert), "optimierer": Z(wert)}).satz == "Keine Leistung gemeldet."
    assert k.haustuer({"fehlversuche": Z(wert)}).lage == k.AUS


def test_haustuer_alarm_geht_vor() -> None:
    def kachel(zustand: str, **attrs: object) -> k.Kachel:
        anlage = Z(zustand, attrs)
        return k.haustuer({"von": Z("Anna"), "fehlversuche": Z("2"), "anlage": anlage})

    alarm = kachel("triggered", testbetrieb=False)
    assert (alarm.lage, alarm.satz) == (k.STOERUNG, "Alarm ausgelöst!")
    assert [w.name for w in alarm.werte] == ["Zuletzt", "Um", "Fehlversuche", "Anlage"]
    assert kachel("triggered", testbetrieb=True).lage == k.HINWEIS
    assert "Testbetrieb" in kachel("triggered", testbetrieb=True).satz
    assert kachel("pending").lage == k.WARNUNG
    scharf = kachel("armed_away")
    assert (scharf.satz, scharf.werte[-1].wert) == ("2 Fehlversuche am Leser.", "scharf")
    # Ausgeschaltete Anlage: kein Wert
    assert [w.name for w in kachel("unavailable").werte] == ["Zuletzt", "Um", "Fehlversuche"]


def test_haustuer_fehlversuche() -> None:
    kachel = k.haustuer({"von": Z("unknown"), "um": Z("unknown"), "fehlversuche": Z("3")})
    assert (kachel.lage, kachel.satz) == (k.HINWEIS, "3 Fehlversuche am Leser.")


def test_sauger_zwei_roboter_und_fehler() -> None:
    kachel = k.sauger([k.Roboter("Oben", Z("cleaning"), 64), k.Roboter("Unten", Z("error"), 12)])
    assert kachel.lage == k.STOERUNG
    assert kachel.satz == "Oben reinigt, Unten Fehler."


def test_gesamt_ignoriert_aus_und_ordnet_nach_ernst() -> None:
    a = k.Kachel("a", "Solar", k.HINWEIS, "Optimierer A7 meldet nichts.", [], "/solar")
    b = k.Kachel("b", "Wärme", k.STOERUNG, "Störung N17.1.", [], "/dimplex-wpm")
    c = k.Kachel("c", "Sauger", k.AUS, "Kein Roboter gefunden.", [], "/mova-cockpit")
    assert k.gesamt([a, b, c]) == (
        k.STOERUNG,
        "Wärme: Störung N17.1. Solar: Optimierer A7 meldet nichts.",
    )
    assert k.gesamt([c]) == (k.AUS, "Noch keine Werte von den Integrationen.")
    assert k.gesamt([a.__class__("d", "X", k.OK, "", [], "/x"), c]) == (k.OK, "Alles in Ordnung.")


def test_lagen_im_panel_gleich() -> None:
    js = (
        Path(__file__).parents[1] / "custom_components/zuhause/frontend/zuhause-panel.js"
    ).read_text()
    block = js[js.index("export const LAGEN") : js.index("};", js.index("export const LAGEN"))]
    assert tuple(re.findall(r"^\s+(\w+): \{", block, re.MULTILINE)) == k.LAGEN
