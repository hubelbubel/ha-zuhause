"""Kacheln der Übersicht aus den Zuständen der eigenen Integrationen.

Jede Funktion bekommt fertig gesammelte Zustände (`Z`: Zustand und Attribute einer Entität,
None wenn es sie nicht gibt) und liefert eine `Kachel`. Home Assistant kommt hier nicht vor.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
import math
from typing import Any

OK = "ok"
HINWEIS = "hinweis"
WARNUNG = "warnung"
STOERUNG = "stoerung"
AUS = "aus"
LAGEN = (OK, HINWEIS, WARNUNG, STOERUNG, AUS)
_RANG = {AUS: 0, OK: 1, HINWEIS: 2, WARNUNG: 3, STOERUNG: 4}

EINHEIT = "unit_of_measurement"
NICHT_DA = frozenset({"unavailable", "unknown", "none", ""})


@dataclass(frozen=True)
class Z:
    """Zustand einer Entität."""

    state: str
    attributes: Mapping[str, Any] = field(default_factory=dict)
    name: str = ""


@dataclass(frozen=True)
class Wert:
    """Ein Kernwert der Kachel. `art`: zahl, text oder zeit (ISO, das Panel formatiert)."""

    name: str
    wert: float | str | None
    einheit: str = ""
    art: str = "zahl"
    entity_id: str | None = None


@dataclass(frozen=True)
class Kachel:
    """Eine Kachel: Lage, ein Satz, bis zu vier Werte, Sprungziel."""

    key: str
    titel: str
    lage: str
    satz: str
    werte: list[Wert]
    pfad: str
    meldungen: list[str] = field(default_factory=list)

    def als_dict(self) -> dict[str, Any]:
        return asdict(self)


def schlimmer(a: str, b: str) -> str:
    """Die ernstere von zwei Lagen."""
    return a if _RANG[a] >= _RANG[b] else b


def zahl(z: Z | None) -> float | None:
    """Zahl aus einem Zustand, None bei fehlend oder nicht verfügbar."""
    if z is None or z.state in NICHT_DA:
        return None
    try:
        wert = float(z.state)
    except ValueError:
        return None
    return wert if math.isfinite(wert) else None


def watt(z: Z | None) -> float | None:
    """Leistung in W; Sensoren in kW oder MW werden umgerechnet."""
    wert = zahl(z)
    if wert is None or z is None:
        return None
    return wert * {"kW": 1000.0, "MW": 1_000_000.0}.get(str(z.attributes.get(EINHEIT)), 1.0)


def kwh(z: Z | None) -> float | None:
    """Energie in kWh; Sensoren in Wh oder MWh werden umgerechnet."""
    wert = zahl(z)
    if wert is None or z is None:
        return None
    return wert * {"Wh": 0.001, "MWh": 1000.0}.get(str(z.attributes.get(EINHEIT)), 1.0)


def text(z: Z | None) -> str | None:
    if z is None or z.state in NICHT_DA:
        return None
    return z.state


def an(z: Z | None) -> bool:
    return z is not None and z.state == "on"


def _w(name: str, wert: float | str | None, einheit: str = "", art: str = "zahl") -> Wert:
    return Wert(name, wert, einheit, art)


# --- Energie (Energy Hub) ---------------------------------------------------------------

MODUS = {
    "normal": "Normalbetrieb",
    "boost": "Wärmepumpe angehoben",
    "strong": "Wärmepumpe stark angehoben",
    "setback": "Wärmepumpe abgesenkt",
}


def energie(e: Mapping[str, Z | None], vorzeichen: Mapping[str, str]) -> Kachel:
    """Energy Hub: Dach, Haus, Netz, Akku und was der Regler gerade tut.

    `e` hat die Schlüssel pv, haus, netz, akku, akku_soc, modus, problem. `vorzeichen` sind die
    Einstellungen grid_sign (import_positive/export_positive) und battery_sign
    (discharge_positive/charge_positive) aus dem Energy Hub. Ohne eigenen Sensor für das Haus
    ergibt es sich aus Dach, Bezug und Akku; fehlt davon ein Wert, bleibt es weg. Was im Energy
    Hub nicht eingestellt ist, steht nicht in `e`.
    """
    netz = watt(e.get("netz"))
    if netz is not None and vorzeichen.get("grid_sign") == "export_positive":
        netz = -netz
    pv, haus = watt(e.get("pv")), watt(e.get("haus"))
    akku = watt(e["akku"]) if "akku" in e else 0.0
    if akku is not None and vorzeichen.get("battery_sign") == "charge_positive":
        akku = -akku
    if "haus" not in e and pv is not None and netz is not None and akku is not None:
        haus = max(0.0, pv + netz + akku)
    werte = [_w("Dach", pv, "W")]
    if haus is not None or "haus" in e:
        werte.append(_w("Haus", haus, "W"))
    if netz is not None:
        werte.append(_w("Bezug" if netz >= 0 else "Einspeisung", abs(netz), "W"))
    if (soc := zahl(e.get("akku_soc"))) is not None:
        werte.append(_w("Akku", soc, "%"))
    modus = e.get("modus")
    satz = MODUS.get(text(modus) or "", "Regler unbekannt")
    if modus is not None and (grund := modus.attributes.get("reason")):
        satz = f"{satz}: {grund}"
    if modus is not None and modus.attributes.get("dry_run"):
        satz += " (Probebetrieb)"
    lage = OK
    meldungen: list[str] = []
    if an(e.get("problem")):
        lage = WARNUNG
        meldungen = [str(p) for p in (e["problem"].attributes.get("problems") or [])]  # type: ignore[union-attr]
        if meldungen:
            satz = meldungen[0]
    if text(modus) is None and all(w.wert is None for w in werte):
        lage, satz = AUS, "Keine Werte vom Energy Hub."
    return Kachel("energie", "Energie", lage, satz, werte, "/energy-hub?tab=overview", meldungen)


# --- Solar ------------------------------------------------------------------------------

SOLAR_STATUS = {
    "wartet": "wartet",
    "prueft": "prüft",
    "am_netz": "speist ein",
    "notstrom": "im Notstrom",
    "fehler_behebbar": "meldet einen Fehler",
    "fehler_dauerhaft": "meldet einen Dauerfehler",
    "update": "macht ein Update",
    "selbstladung": "lädt selbst",
}


def solar(s: Mapping[str, Z | None]) -> Kachel:
    """Solar: Leistung jetzt, Ertrag heute, Optimierer gemeldet. Schlüssel: leistung, heute,
    optimierer, status, problem."""
    leistung = watt(s.get("leistung"))
    werte = [_w("Jetzt", leistung, "W"), _w("Heute", kwh(s.get("heute")), "kWh")]
    opt = s.get("optimierer")
    if (n := zahl(opt)) is not None and opt is not None:
        gesamt = opt.attributes.get("gesamt")
        werte.append(_w("Optimierer", f"{int(n)}/{gesamt}" if gesamt else str(int(n)), "", "text"))
    lage, meldungen = OK, []
    problem = s.get("problem")
    if an(problem) and problem is not None:
        lage = WARNUNG
        meldungen = [_solar_meldung(str(p)) for p in problem.attributes.get("probleme") or []]
    if meldungen:
        satz = meldungen[0]
    elif leistung is None:
        satz = "Keine Leistung gemeldet."
        lage = schlimmer(lage, HINWEIS) if s.get("leistung") is not None else AUS
    elif leistung < 5:
        satz = "Das Dach ruht."
    else:
        satz = f"Wechselrichter {SOLAR_STATUS.get(text(s.get('status')) or '', 'liefert')}."
    return Kachel("solar", "Solar", lage, satz, werte, "/solar?tab=now", meldungen)


def _solar_meldung(code: str) -> str:
    art, _, rest = code.partition(":")
    if art == "optimierer_aus":
        return f"Optimierer {rest} meldet nichts."
    if art == "wechselrichter_fehler":
        return f"Wechselrichter meldet: {rest}" if rest else "Wechselrichter meldet einen Fehler."
    return code


# --- Wärme (Dimplex) --------------------------------------------------------------------

WP_STATUS = {
    "off": "Aus",
    "heating": "Heizt",
    "pool": "Schwimmbad",
    "hot_water": "Bereitet Warmwasser",
    "cooling": "Kühlt",
    "defrost": "Taut ab",
    "flow_monitoring": "Durchflussüberwachung",
    "mode_switch_delay": "Umschaltverzögerung",
    "locked": "Gesperrt",
}
WP_SPERRE = {
    "utility_lock": "EVU-Sperre",
    "grid_load": "Netzlast",
    "external_lock": "externe Sperre",
    "minimum_standstill": "Mindeststandzeit",
    "switching_cycle": "Schaltspielsperre",
    "regenerative": "Regenerativ",
    "hot_water_reheating": "Warmwasser-Nacherwärmung",
    "flow_rate": "Volumenstrom",
    "function_check": "Funktionskontrolle",
    "limit_high_temperature": "Einsatzgrenze Hochtemperatur",
    "system_check": "Systemkontrolle",
    "cooling_switch_delay": "Umschaltung auf Kühlen verzögert",
    "pump_prerun": "Pumpenvorlauf",
    "soft_starter": "Sanftanlasser",
    "flow": "Durchfluss",
    "limit_heat_pump": "Einsatzgrenze Wärmepumpe",
    "high_pressure": "Hochdruck",
    "low_pressure": "Niederdruck",
    "limit_heat_source": "Einsatzgrenze Wärmequelle",
    "system_limit": "Systemgrenze",
    "primary_circuit_load": "Last Primärkreis",
    "inverter": "Inverter",
    "warm_up": "Aufwärmen",
    "evd_initialisation": "Einspritzventil startet",
    "second_generator_released": "2. Wärmeerzeuger freigegeben",
}


def waerme(w: Mapping[str, Z | None]) -> Kachel:
    """Dimplex: Zustand, Vorlauf, Warmwasser, Kamin-Speicher, Außen. Schlüssel: status, sperre,
    stoerung, vorlauf, warmwasser, speicher, aussen."""
    werte = [
        _w("Vorlauf", zahl(w.get("vorlauf")), "°C"),
        _w("Warmwasser", zahl(w.get("warmwasser")), "°C"),
    ]
    if w.get("speicher") is not None:
        werte.append(_w("Speicher", zahl(w.get("speicher")), "°C"))
    werte.append(_w("Außen", zahl(w.get("aussen")), "°C"))
    status = text(w.get("status"))
    stoerung = text(w.get("stoerung"))
    if stoerung and stoerung != "none":
        return Kachel(
            "waerme",
            "Wärme",
            STOERUNG,
            f"Störung {stoerung.upper().replace('_', '.')}.",
            werte,
            "/dimplex-wpm",
            [f"Störung {stoerung}"],
        )
    if status is None:
        lage = AUS if w.get("status") is None else HINWEIS
        return Kachel("waerme", "Wärme", lage, "Keine Verbindung zum WPM.", werte, "/dimplex-wpm")
    satz = WP_STATUS.get(status, status)
    sperre = text(w.get("sperre"))
    if sperre and sperre not in ("none", "fault") and sperre in WP_SPERRE:
        satz += f", {WP_SPERRE[sperre]}"
    return Kachel("waerme", "Wärme", OK, satz + ".", werte, "/dimplex-wpm")


# --- Raumklima --------------------------------------------------------------------------

STUFEN = {
    "gut": ("gut", OK),
    "trocken": ("trocken", OK),
    "zulassen": ("Fenster zu lassen", OK),
    "lueften": ("lüften", HINWEIS),
    "feucht": ("feucht", HINWEIS),
    "schimmel_droht": ("Schimmel droht", WARNUNG),
    "schimmelgefahr": ("Schimmelgefahr", STOERUNG),
    "keine_daten": ("keine Daten", AUS),
}
# Räume ohne Daten stehen hinten, sonst verdecken sie die ernsten
_STUFE_RANG = ["keine_daten", *(s for s in STUFEN if s != "keine_daten")]


def raumklima(raeume: Sequence[Z]) -> Kachel:
    """Raumklima: ernsteste Räume zuerst. `raeume`: Status-Sensor je Raum, `name` = Raum."""
    bekannt = [r for r in raeume if r.state in STUFEN]
    bekannt.sort(key=lambda r: -_STUFE_RANG.index(r.state))
    lage = AUS
    for r in bekannt:
        lage = schlimmer(lage, STUFEN[r.state][1])
    # Das Gerät heißt „Raumklima Bad“, auf der Kachel reicht „Bad“
    namen = {id(r): r.name.removeprefix("Raumklima ") for r in bekannt}
    werte = [_w(namen[id(r)], STUFEN[r.state][0], "", "text") for r in bekannt[:4]]
    auffaellig = [r for r in bekannt if STUFEN[r.state][1] in (HINWEIS, WARNUNG, STOERUNG)]
    if not bekannt:
        satz = "Keine Räume eingerichtet."
    elif auffaellig:
        teile = [f"{namen[id(r)]}: {STUFEN[r.state][0]}" for r in auffaellig[:2]]
        mehr = len(auffaellig) - 2
        satz = ", ".join(teile) + (f" und {mehr} weitere" if mehr > 0 else "") + "."
    else:
        satz = "Alle Räume im grünen Bereich."
    return Kachel("raumklima", "Raumklima", lage, satz, werte, "/raumklima")


# --- Haustür (Portier) ------------------------------------------------------------------


# Zustand der Alarmanlage von Portier: Name, dazu Lage und Satz, wenn sie etwas zu melden hat
ANLAGE = {
    "disarmed": ("unscharf", OK, ""),
    "arming": ("wird scharf", OK, ""),
    "armed_away": ("scharf", OK, ""),
    "pending": ("prüft", WARNUNG, "Die Alarmanlage prüft, gleich kommt Alarm."),
    "triggered": ("Alarm", STOERUNG, "Alarm ausgelöst!"),
}


def haustuer(p: Mapping[str, Z | None]) -> Kachel:
    """Portier: wer zuletzt kam und wann, Fehlversuche, Alarmanlage. Schlüssel: von, um,
    fehlversuche, anlage. Ein Alarm geht allem anderen vor."""
    von = text(p.get("von"))
    um = text(p.get("um"))
    fehl = zahl(p.get("fehlversuche")) or 0
    werte = [_w("Zuletzt", von or "–", "", "text"), _w("Um", um, "", "zeit")]
    lage = OK if p.get("von") is not None or p.get("um") is not None else AUS
    satz = f"Zuletzt geöffnet von {von}." if von else "Noch niemand erkannt."
    if fehl:
        werte.append(_w("Fehlversuche", fehl))
        lage = HINWEIS
        satz = f"{int(fehl)} Fehlversuch{'e' if fehl != 1 else ''} am Leser."
    anlage = p.get("anlage")
    if anlage is not None and anlage.state in ANLAGE:
        name, anlage_lage, anlage_satz = ANLAGE[anlage.state]
        werte.append(_w("Anlage", name, "", "text"))
        if anlage_satz:
            lage, satz = anlage_lage, anlage_satz
            if anlage.attributes.get("testbetrieb"):
                lage, satz = HINWEIS, f"{satz} (Testbetrieb)"
    return Kachel("haustuer", "Haustür", lage, satz, werte, "/portier")


# --- Sauger (MOVA) ----------------------------------------------------------------------

SAUGER = {
    "cleaning": ("reinigt", OK),
    "docked": ("in der Station", OK),
    "idle": ("bereit", OK),
    "paused": ("pausiert", HINWEIS),
    "returning": ("fährt zurück", OK),
    "error": ("Fehler", STOERUNG),
}


@dataclass(frozen=True)
class Roboter:
    """Ein Roboter: Zustand der vacuum-Entität und Akku in %."""

    name: str
    zustand: Z | None
    akku: float | None = None


def sauger(roboter: Sequence[Roboter]) -> Kachel:
    """MOVA: Zustand und Akku je Roboter."""
    lage, saetze, werte = AUS, [], []
    for r in roboter:
        st = text(r.zustand)
        wort, lg = SAUGER.get(st or "", (st or "nicht erreichbar", HINWEIS if r.zustand else AUS))
        lage = schlimmer(lage, lg)
        saetze.append(f"{r.name} {wort}" if len(roboter) > 1 else wort[:1].upper() + wort[1:])
        werte.append(_w(r.name, r.akku, "%"))
    satz = (", ".join(saetze) + ".") if saetze else "Kein Roboter gefunden."
    return Kachel("sauger", "Sauger", lage, satz, werte[:4], "/mova-cockpit")


# --- Gesamt -----------------------------------------------------------------------------


def gesamt(kacheln: Sequence[Kachel]) -> tuple[str, str]:
    """Lage und Satz über alles: die ernsteste Lage, die auffälligen Kacheln mit ihrem Satz."""
    lage = OK
    for k in kacheln:
        if k.lage != AUS:
            lage = schlimmer(lage, k.lage)
    auffaellig = sorted(
        (k for k in kacheln if k.lage in (HINWEIS, WARNUNG, STOERUNG)), key=lambda k: -_RANG[k.lage]
    )
    if not kacheln:
        return AUS, "Keine der eigenen Integrationen gefunden."
    if all(k.lage == AUS for k in kacheln):
        return AUS, "Noch keine Werte von den Integrationen."
    if not auffaellig:
        return OK, "Alles in Ordnung."
    return lage, " ".join(f"{k.titel}: {k.satz}" for k in auffaellig[:3])
