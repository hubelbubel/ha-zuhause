/*
 * Zuhause – Übersicht über die eigenen Integrationen, Panel für die Seitenleiste von Home Assistant.
 * Reines JavaScript ohne Build-Schritt und ohne externe Abhängigkeiten, Design „Anthrazit & Gold“
 * (Tokens wie ha-mova-vacuum-card/frontend/src/design.ts, gemeinsam ändern).
 *
 * Oben steht die Lage über alles, darunter eine Kachel je Integration. Ein Tippen öffnet deren Panel.
 * Die Kacheln rechnet die Integration (zuhause/uebersicht), das Panel zeigt nur.
 * Rechenfunktionen sind mit Node getestet (tests/panel.test.mjs).
 */

const DOMAIN = "zuhause";
const SVG_NS = "http://www.w3.org/2000/svg";

const nf0 = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const tfTime = new Intl.DateTimeFormat("de-DE", { hour: "2-digit", minute: "2-digit" });
const tfDay = new Intl.DateTimeFormat("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" });
const tfHead = new Intl.DateTimeFormat("de-DE", { weekday: "long", day: "numeric", month: "long" });
const isNum = (v) => typeof v === "number" && Number.isFinite(v);

export const LAGEN = {
  ok: { text: "In Ordnung", farbe: "var(--ds-ok)" },
  hinweis: { text: "Hinweis", farbe: "var(--ds-info)" },
  warnung: { text: "Warnung", farbe: "var(--ds-warn)" },
  stoerung: { text: "Störung", farbe: "var(--ds-error)" },
  aus: { text: "Keine Daten", farbe: "var(--ds-text-3)" },
};

/** Zahl mit Einheit: W ab 1000 als kW, kWh und °C mit einer Stelle, % ganz. */
export function fmtZahl(wert, einheit) {
  if (!isNum(wert)) return "–";
  if (einheit === "W") return Math.abs(wert) < 1000 ? `${nf0.format(wert)} W` : `${nf1.format(wert / 1000)} kW`;
  if (einheit === "kWh" || einheit === "°C") return `${nf1.format(wert)} ${einheit}`;
  if (einheit === "%") return `${nf0.format(wert)} %`;
  return einheit ? `${nf0.format(wert)} ${einheit}` : nf0.format(wert);
}

/** Zeitpunkt kurz: „gerade eben“, „vor 12 min“, „14:05“ (heute), „gestern 18:30“, sonst Tag und Uhrzeit. */
export function fmtZeit(iso, now = Date.now()) {
  const t = Date.parse(iso ?? "");
  if (!Number.isFinite(t)) return "–";
  const min = Math.round((now - t) / 60000);
  if (min >= 0 && min < 2) return "gerade eben";
  if (min >= 0 && min < 60) return `vor ${min} min`;
  const d = new Date(t);
  const heute = new Date(now);
  heute.setHours(0, 0, 0, 0);
  const tag = new Date(t);
  tag.setHours(0, 0, 0, 0);
  const diff = Math.round((heute - tag) / 86400000);
  if (diff === 0) return tfTime.format(d);
  if (diff === 1) return `gestern ${tfTime.format(d)}`;
  return `${tfDay.format(d)} ${tfTime.format(d)}`;
}

/** Ein Kernwert als Text. */
export function fmtWert(w, now = Date.now()) {
  if (w.art === "zeit") return fmtZeit(w.wert, now);
  if (w.art === "text") return w.wert === null || w.wert === undefined || w.wert === "" ? "–" : String(w.wert);
  return fmtZahl(w.wert, w.einheit);
}

/** Gruß nach Tageszeit. */
export function gruss(now = new Date()) {
  const h = now.getHours();
  if (h < 5) return "Gute Nacht";
  if (h < 11) return "Guten Morgen";
  if (h < 18) return "Guten Tag";
  return "Guten Abend";
}

/** Anzahl auffälliger Kacheln als kurzer Text, für die Zeile unter der Lage. */
export function zaehlung(kacheln) {
  const aktiv = kacheln.filter((k) => k.lage !== "aus");
  const auff = aktiv.filter((k) => ["hinweis", "warnung", "stoerung"].includes(k.lage));
  if (!kacheln.length) return "";
  if (!auff.length) return `${aktiv.length} von ${kacheln.length} Bereichen melden sich, alle unauffällig.`;
  return `${auff.length} von ${aktiv.length} Bereichen brauchen Aufmerksamkeit.`;
}

/** Sprungziel einer Kachel: nur eigene Pfade der Oberfläche, nie fremde Adressen. */
export function sprungziel(pfad) {
  return typeof pfad === "string" && /^\/[a-z0-9-]+(\?[a-z0-9=&_-]*)?$/i.test(pfad) ? pfad : null;
}

export const TOKENS = `
:host {
  --ds-bg: #151412; --ds-surface: #1f1e1b; --ds-surface-2: #2a2925; --ds-surface-3: #353430;
  --ds-line: rgba(255, 248, 235, 0.08); --ds-glass: rgba(42, 41, 37, 0.72);
  --ds-text: #f5f2eb; --ds-text-2: #bdb7ab; --ds-text-3: #8d887e;
  --ds-gold: #edc96e; --ds-gold-soft: rgba(237, 201, 110, 0.16); --ds-gold-text: #edc96e; --ds-on-gold: #1d1b16;
  --ds-ok: #7cc59a; --ds-warn: #e9a95a; --ds-error: #e8735f; --ds-info: #8bb8dc;
  --ds-radius-l: 24px; --ds-radius-m: 16px; --ds-radius-s: 12px; --ds-pill: 999px; --ds-gap: 12px;
  --ds-shadow: 0 8px 24px rgba(0, 0, 0, 0.35); --ds-blur: blur(18px) saturate(140%);
  --ds-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
}
:host([hell]) {
  --ds-bg: #f3efe6; --ds-surface: #fffdf8; --ds-surface-2: #ece6da; --ds-surface-3: #e0d9cb;
  --ds-line: rgba(40, 34, 20, 0.1); --ds-glass: rgba(255, 253, 248, 0.78);
  --ds-text: #1f1d19; --ds-text-2: #5c574d; --ds-text-3: #7a7468;
  --ds-gold: #e2b54d; --ds-gold-soft: rgba(201, 150, 40, 0.16); --ds-gold-text: #8a6410; --ds-on-gold: #1f1d19;
  --ds-ok: #2f8a57; --ds-warn: #b86a12; --ds-error: #c2412d; --ds-info: #2f6f9f;
  --ds-shadow: 0 6px 20px rgba(60, 45, 15, 0.12);
}
`;

const HA_BRIDGE = `
:host {
  --primary-color: var(--ds-gold); --text-primary-color: var(--ds-on-gold);
  --primary-background-color: var(--ds-bg); --secondary-background-color: var(--ds-surface-2);
  --card-background-color: var(--ds-surface); --primary-text-color: var(--ds-text);
  --secondary-text-color: var(--ds-text-2); --divider-color: var(--ds-line);
}
`;

/** Linien-Icons der Kacheln (24×24, Strich wie in den anderen Panels). */
const ICON = {
  energie: '<path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z"/>',
  solar: '<path d="M3 18h18M5.5 18l2-9h9l2 9"/><path d="M8.6 13.5h6.8M12 9v9"/><path d="M12 2.5v2M5.5 5l1.3 1.3M18.5 5l-1.3 1.3"/>',
  waerme: '<path d="M12 21a5 5 0 0 0 3-9V5a3 3 0 0 0-6 0v7a5 5 0 0 0 3 9z"/><path d="M12 9v8"/>',
  raumklima: '<path d="M12 3.5s-5.5 6.2-5.5 10a5.5 5.5 0 0 0 11 0c0-3.8-5.5-10-5.5-10z"/><path d="M9.5 14.5a2.5 2.5 0 0 0 2.5 2.5"/>',
  haustuer: '<path d="M6 21V4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21"/><path d="M4 21h16"/><circle cx="14.5" cy="12.5" r="1"/>',
  sauger: '<circle cx="12" cy="13" r="7.5"/><circle cx="12" cy="13" r="2.2"/><path d="M8 7.5h8"/>',
};

function icon(key) {
  const span = document.createElement("span");
  span.className = "ico";
  span.innerHTML = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[key] ?? '<circle cx="12" cy="12" r="8"/>'}</svg>`;
  return span;
}

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

function s(tag, attrs, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) el.setAttribute(k, v);
  for (const child of children.flat()) if (child) el.append(child);
  return el;
}

/** Plastisches Haus für den Kopf: warmes Fensterlicht, Leuchtring in der Farbe der Lage. */
export function hausBild(lage) {
  const farbe = (LAGEN[lage] ?? LAGEN.aus).farbe;
  const id = "z" + Math.random().toString(36).slice(2, 7);
  return s("svg", { viewBox: "0 0 160 120", class: "haus", "aria-hidden": "true" },
    s("defs", {},
      s("linearGradient", { id: `${id}w`, x1: "0", y1: "0", x2: "1", y2: "1" },
        s("stop", { offset: "0", "stop-color": "var(--ds-surface-3)" }), s("stop", { offset: "1", "stop-color": "var(--ds-surface-2)" })),
      s("linearGradient", { id: `${id}d`, x1: "0", y1: "0", x2: "0", y2: "1" },
        s("stop", { offset: "0", "stop-color": "#4a463f" }), s("stop", { offset: "1", "stop-color": "#2b2925" })),
      s("radialGradient", { id: `${id}g` },
        s("stop", { offset: "0", "stop-color": farbe, "stop-opacity": "0.45" }), s("stop", { offset: "1", "stop-color": farbe, "stop-opacity": "0" })),
      s("linearGradient", { id: `${id}l`, x1: "0", y1: "0", x2: "0", y2: "1" },
        s("stop", { offset: "0", "stop-color": "#ffe2a0" }), s("stop", { offset: "1", "stop-color": "#e9b45a" }))),
    s("ellipse", { cx: "80", cy: "70", rx: "78", ry: "50", fill: `url(#${id}g)` }),
    s("ellipse", { cx: "80", cy: "108", rx: "58", ry: "5", fill: "rgba(0,0,0,.25)" }),
    s("path", { d: "M34 58 80 24l46 34v48H34z", fill: `url(#${id}w)`, stroke: "var(--ds-line)" }),
    s("path", { d: "M26 62 80 20l54 42", fill: "none", stroke: `url(#${id}d)`, "stroke-width": "9", "stroke-linecap": "round", "stroke-linejoin": "round" }),
    s("path", { d: "M58 39 80 23l22 16", fill: "none", stroke: "var(--ds-gold)", "stroke-width": "2.2", "stroke-linecap": "round", opacity: ".85" }),
    s("rect", { x: "46", y: "66", width: "20", height: "16", rx: "2.5", fill: `url(#${id}l)` }),
    s("rect", { x: "94", y: "66", width: "20", height: "16", rx: "2.5", fill: `url(#${id}l)`, opacity: ".8" }),
    s("rect", { x: "72", y: "78", width: "16", height: "28", rx: "2.5", fill: "#3a362f" }),
    s("circle", { cx: "84.5", cy: "92", r: "1.4", fill: "var(--ds-gold)" }),
    s("circle", { cx: "128", cy: "30", r: "6", fill: farbe, stroke: "var(--ds-surface)", "stroke-width": "3" }));
}

const STYLE = `
${TOKENS}
${HA_BRIDGE}
:host {
  display: flex; flex-direction: column; min-height: 100vh; background: var(--ds-bg); color: var(--ds-text);
  font-family: var(--ha-font-family-body, Roboto, system-ui, sans-serif); font-size: 15px; line-height: 1.45;
  -webkit-font-smoothing: antialiased;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
/* Home Assistant rückt das Panel um die Statusleiste des Handys ein (--oben). Der Kopf reicht bis unter sie,
   sonst schöbe er sich beim Scrollen hinter Uhr und Notch. */
.bar { --oben: var(--safe-area-inset-top, 0px); position: sticky; top: 0; z-index: 5; display: flex; align-items: center; gap: 4px; min-height: calc(var(--header-height, 56px) + var(--oben)); margin-top: calc(-1 * var(--oben)); padding: var(--oben) 12px 0;
  background: var(--ds-glass); -webkit-backdrop-filter: var(--ds-blur); backdrop-filter: var(--ds-blur); }
.bar h1 { flex: 1; margin: 0 0 0 8px; font-size: 20px; font-weight: 600; letter-spacing: -0.01em; }
.bar .datum { color: var(--ds-text-2); font-size: 13px; padding-right: 8px; }
main { flex: 1; width: 100%; max-width: 1140px; margin: 0 auto; padding: 12px 24px 32px; }
.hero { display: flex; align-items: center; gap: 18px; padding: 20px 22px; border-radius: var(--ds-radius-l); background: var(--ds-surface); }
.hero .text { flex: 1; min-width: 0; }
.hero .gruss { margin: 0; color: var(--ds-text-2); font-size: 14px; }
.hero h2 { margin: 2px 0 6px; font-size: 28px; line-height: 1.18; font-weight: 600; letter-spacing: -0.02em; text-wrap: balance; }
.hero p.zahl { margin: 0; color: var(--ds-text-2); font-size: 14px; }
.haus { flex: none; width: 150px; height: auto; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: var(--ds-gap); margin-top: 16px; }
a.kachel { position: relative; display: flex; flex-direction: column; gap: 10px; min-width: 0; padding: 18px 18px 16px; border-radius: var(--ds-radius-l);
  background: var(--ds-surface); color: inherit; text-decoration: none; border: 1px solid transparent;
  transition: transform .2s var(--ds-ease), border-color .2s; -webkit-tap-highlight-color: transparent; }
a.kachel:hover { border-color: var(--ds-line); }
a.kachel:active { transform: scale(.985); }
a.kachel:focus-visible { outline: 2px solid var(--ds-gold); outline-offset: 2px; }
a.kachel.aus { opacity: .6; }
.kopf { display: flex; align-items: center; gap: 10px; }
.ico { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--ds-gold-soft); color: var(--ds-gold-text); flex: none; }
.kopf h3 { flex: 1; margin: 0; font-size: 17px; font-weight: 600; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: var(--ds-pill); background: var(--ds-surface-2); font-size: 12px; font-weight: 600; color: var(--ds-text-2); white-space: nowrap; }
.chip i { width: 8px; height: 8px; border-radius: 50%; background: var(--farbe); }
.kachel:not(.ok):not(.aus) .chip { background: color-mix(in srgb, var(--farbe) 16%, transparent); color: var(--ds-text); }
.satz { margin: 0; font-size: 15px; color: var(--ds-text); }
.werte { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 8px; margin: 0; }
.werte div { min-width: 0; padding: 10px 12px; border-radius: var(--ds-radius-m); background: var(--ds-surface-2); }
.werte dt { color: var(--ds-text-2); font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.werte dd { margin: 1px 0 0; font-size: 18px; font-weight: 600; letter-spacing: -0.01em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pfeil { position: absolute; top: 22px; right: 18px; color: var(--ds-text-3); display: none; }
.leer { margin-top: 16px; padding: 18px 22px; border-radius: var(--ds-radius-l); background: var(--ds-surface); color: var(--ds-text-2); }
.fehler { margin-top: 16px; padding: 12px 14px; border-radius: var(--ds-radius-s); background: color-mix(in srgb, var(--ds-error) 13%, transparent); }
@media (max-width: 600px) {
  main { padding: 8px 12px 24px; }
  .hero { padding: 16px; gap: 12px; }
  .hero h2 { font-size: 22px; }
  .haus { width: 96px; }
  .grid { grid-template-columns: 1fr; }
  .bar .datum { display: none; }
}
`;

class ZuhausePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._daten = null;
    this._letzte = 0;
  }

  set hass(hass) {
    this._hass = hass;
    this.toggleAttribute("hell", hass?.themes?.darkMode === false);
    if (!this._built) this._build();
    if (this._menu) this._menu.hass = hass;
    // Zustände ändern sich laufend; höchstens alle 5 s neu fragen
    if (Date.now() - this._letzte > 5000) this._laden();
  }

  set narrow(value) {
    this._narrow = value;
    if (this._menu) this._menu.narrow = value;
  }

  connectedCallback() {
    this._takt = setInterval(() => this._laden(), 30000);
  }

  disconnectedCallback() {
    clearInterval(this._takt);
  }

  async _laden() {
    if (!this._hass?.callWS || this._laeuft) return;
    this._laeuft = true;
    this._letzte = Date.now();
    try {
      this._daten = await this._hass.callWS({ type: `${DOMAIN}/uebersicht` });
      this.$.fehler.hidden = true;
    } catch (err) {
      this.$.fehler.textContent = `Die Übersicht antwortet nicht: ${err?.message || err}`;
      this.$.fehler.hidden = false;
    } finally {
      this._laeuft = false;
    }
    this._render();
  }

  _navigate(event) {
    event.preventDefault();
    history.pushState(null, "", event.currentTarget.getAttribute("href"));
    window.dispatchEvent(new CustomEvent("location-changed", { bubbles: true, composed: true }));
  }

  _build() {
    this._built = true;
    const root = this.shadowRoot;
    this._menu = document.createElement("ha-menu-button");
    this.$ = {
      datum: h("span", { class: "datum" }),
      hero: h("div", { class: "hero" }),
      grid: h("div", { class: "grid" }),
      leer: h("div", { class: "leer", hidden: true }, "Kacheln erscheinen, sobald Energy Hub, Solar, Dimplex, Raumklima, Portier oder MOVA Cockpit eingerichtet sind."),
      fehler: h("div", { class: "fehler", hidden: true }),
    };
    root.append(
      h("style", {}, STYLE),
      h("div", { class: "bar" }, this._menu, h("h1", {}, "Zuhause"), this.$.datum),
      h("main", {}, this.$.hero, this.$.fehler, this.$.grid, this.$.leer),
    );
    this._render();
  }

  _render() {
    if (!this._built) return;
    const now = new Date();
    this.$.datum.textContent = tfHead.format(now);
    const d = this._daten;
    const kacheln = d?.kacheln ?? [];
    const lage = d?.lage ?? "aus";
    this.$.hero.replaceChildren(
      h("div", { class: "text" },
        h("p", { class: "gruss" }, gruss(now)),
        h("h2", {}, d ? d.satz : "Übersicht wird geladen …"),
        h("p", { class: "zahl" }, zaehlung(kacheln))),
      hausBild(lage),
    );
    this.$.leer.hidden = !d || kacheln.length > 0;
    this.$.grid.replaceChildren(...kacheln.map((k) => this._kachel(k, now.getTime())));
  }

  _kachel(k, now) {
    const l = LAGEN[k.lage] ?? LAGEN.aus;
    const ziel = sprungziel(k.pfad);
    return h("a", {
      class: `kachel ${k.lage}`, href: ziel ?? "#", style: `--farbe: ${l.farbe}`,
      onclick: (e) => (ziel ? this._navigate(e) : e.preventDefault()),
      "aria-label": `${k.titel}: ${l.text}. ${k.satz}`,
    },
      h("div", { class: "kopf" }, icon(k.key), h("h3", {}, k.titel), h("span", { class: "chip" }, h("i"), l.text)),
      h("p", { class: "satz" }, k.satz),
      k.werte.length ? h("dl", { class: "werte" }, ...k.werte.map((w) => h("div", {}, h("dt", {}, w.name), h("dd", {}, fmtWert(w, now))))) : null,
    );
  }
}

if (typeof customElements !== "undefined" && !customElements.get("zuhause-panel")) {
  customElements.define("zuhause-panel", ZuhausePanel);
}
