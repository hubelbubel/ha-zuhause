// Tests der Panel-Funktionen. Aufruf:  node --test tests/*.mjs
process.env.TZ = "Europe/Berlin";
globalThis.HTMLElement = class {};
globalThis.customElements = { get: () => undefined, define: () => {} };

import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "node:test";

const m = await import("../custom_components/zuhause/frontend/zuhause-panel.js");
const NOW = new Date("2026-12-18T14:30:00+01:00").getTime();

test("fmtZahl: Watt ab 1000 als kW, Grad und kWh mit einer Stelle", () => {
  assert.equal(m.fmtZahl(850, "W"), "850 W");
  assert.equal(m.fmtZahl(4250, "W"), "4,3 kW");
  assert.equal(m.fmtZahl(12.34, "kWh"), "12,3 kWh");
  assert.equal(m.fmtZahl(48, "°C"), "48,0 °C");
  assert.equal(m.fmtZahl(76.4, "%"), "76 %");
  assert.equal(m.fmtZahl(null, "W"), "–");
});

test("fmtZeit: gerade eben, Minuten, heute, gestern", () => {
  assert.equal(m.fmtZeit("2026-12-18T14:29:30+01:00", NOW), "gerade eben");
  assert.equal(m.fmtZeit("2026-12-18T14:05:00+01:00", NOW), "vor 25 min");
  assert.equal(m.fmtZeit("2026-12-18T08:15:00+01:00", NOW), "08:15");
  assert.equal(m.fmtZeit("2026-12-17T18:30:00+01:00", NOW), "gestern 18:30");
  assert.match(m.fmtZeit("2026-12-15T07:00:00+01:00", NOW), /15\.12\. 07:00$/);
  assert.equal(m.fmtZeit(null, NOW), "–");
});

test("fmtWert nach Art", () => {
  assert.equal(m.fmtWert({ art: "text", wert: "16/16" }), "16/16");
  assert.equal(m.fmtWert({ art: "text", wert: null }), "–");
  assert.equal(m.fmtWert({ art: "zahl", wert: 3, einheit: "" }), "3");
});

test("gruss nach Tageszeit", () => {
  assert.equal(m.gruss(new Date("2026-12-18T07:00:00+01:00")), "Guten Morgen");
  assert.equal(m.gruss(new Date("2026-12-18T13:00:00+01:00")), "Guten Tag");
  assert.equal(m.gruss(new Date("2026-12-18T21:00:00+01:00")), "Guten Abend");
});

test("zaehlung zählt nur gemeldete Bereiche", () => {
  const k = (lage) => ({ lage });
  assert.equal(m.zaehlung([k("ok"), k("ok"), k("aus")]), "2 von 3 Bereichen melden sich, alle unauffällig.");
  assert.equal(m.zaehlung([k("ok"), k("warnung"), k("hinweis")]), "2 von 3 Bereichen brauchen Aufmerksamkeit.");
  assert.equal(m.zaehlung([]), "");
});

test("sprungziel lässt nur eigene Pfade zu", () => {
  assert.equal(m.sprungziel("/energy-hub?tab=overview"), "/energy-hub?tab=overview");
  assert.equal(m.sprungziel("/dimplex-wpm"), "/dimplex-wpm");
  assert.equal(m.sprungziel("https://example.com"), null);
  assert.equal(m.sprungziel("//example.com"), null);
  assert.equal(m.sprungziel("javascript:alert(1)"), null);
});

test("jede Lage hat Text und Farbe", () => {
  for (const key of ["ok", "hinweis", "warnung", "stoerung", "aus"]) {
    assert.ok(m.LAGEN[key].text && m.LAGEN[key].farbe);
  }
});

test("Kopf: reicht unter die Statusleiste und bleibt beim Scrollen darunter", () => {
  const css = readFileSync(new URL("../custom_components/zuhause/frontend/zuhause-panel.js", import.meta.url), "utf8");
  const kopf = css.match(/^\.bar \{[^}]*\}/m)[0];
  assert.match(kopf, /--oben: var\(--safe-area-inset-top, 0px\)/);
  assert.match(kopf, /margin-top: calc\(-1 \* var\(--oben\)\); padding: var\(--oben\) /);
});
