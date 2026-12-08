// English-locale smoke tests for both bundled Fuelio dashboard cards.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

function loadCard(path, type) {
  const source = readFileSync(path, "utf8");
  const classes = new Map();
  class FakeElement {
    attachShadow() {
      this.shadowRoot = { innerHTML: "", addEventListener: () => {} };
      return this.shadowRoot;
    }
  }
  const sandbox = vm.createContext({
    HTMLElement: FakeElement,
    customElements: {
      get: (name) => classes.get(name),
      define: (name, klass) => classes.set(name, klass),
    },
    window: { customCards: [] },
    document: { documentElement: { lang: "en-US" } },
    navigator: { language: "en-US" },
  });
  new vm.Script(source, { filename: path }).runInContext(sandbox);
  assert.ok(classes.has(type), `Expected custom element ${type}`);
  return new (classes.get(type))();
}

const desktop = loadCard("custom_components/fuelio/www/ha-fuelio-card.js", "ha-fuelio-card");
desktop.setConfig({ entity: "sensor.test_monthly_cost_breakdown", title: "Fuelio" });
assert.match(desktop.shadowRoot.innerHTML, /Loading Fuelio/);
assert.doesNotMatch(desktop.shadowRoot.innerHTML, /Läser Fuelio/);

const mobile = loadCard("custom_components/fuelio/www/ha-fuelio-mobile-card.js", "ha-fuelio-mobile-card");
mobile.setConfig({ entity: "sensor.test_monthly_cost_breakdown", title: "Fuelio" });
assert.match(mobile.shadowRoot.innerHTML, /Loading Fuelio/);
assert.doesNotMatch(mobile.shadowRoot.innerHTML, /Läser Fuelio/);

const en = JSON.parse(readFileSync("custom_components/fuelio/www/i18n/en.json", "utf8"));
const sv = JSON.parse(readFileSync("custom_components/fuelio/www/i18n/sv.json", "utf8"));
assert.deepEqual(Object.keys(en.strings).sort(), Object.keys(sv.strings).sort());
assert.ok(Object.keys(en.strings).length > 120, "desktop and mobile keys have been migrated");
const helper = readFileSync("custom_components/fuelio/www/fuelio-i18n.js", "utf8");
const { createTranslator } = await import("data:text/javascript;charset=utf-8," + encodeURIComponent(helper));
const translator = createTranslator(sv, en, "en-US");
assert.equal(translator.t("expenses.details"), "Itemized expenses");
assert.equal(translator.html("<div>Årsöversikt · Mätarställning</div>"), "<div>Annual overview · Odometer</div>");
assert.equal(createTranslator(sv, en, "sv-SE").t("expenses.details"), "Specificerade utgifter");
assert.equal(createTranslator(sv, en, "fr-FR").t("expenses.details"), "Itemized expenses");
for (const path of ["custom_components/fuelio/www/ha-fuelio-card.js", "custom_components/fuelio/www/ha-fuelio-mobile-card.js"]) {
  const script = readFileSync(path, "utf8");
  assert.doesNotMatch(script, /EN_REPLACEMENTS/);
  assert.match(script, /fuelio-i18n\.js/);
}
console.log("PASS: English locale is applied to both Fuelio cards");
