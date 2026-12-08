/* Shared browser-side Fuelio translations. English fallback for unsupported locales. */
const CATALOG_ROOT = "/fuelio/i18n";
const loading = new Map();

async function catalog(lang) {
  if (!loading.has(lang)) {
    loading.set(lang, fetch(`${CATALOG_ROOT}/${lang}.json`, { cache: "no-store" }).then((response) => {
      if (!response.ok) throw new Error(`Fuelio locale ${lang}: HTTP ${response.status}`);
      return response.json();
    }));
  }
  return loading.get(lang);
}

export function createTranslator(sv, en, language) {
  const languageCode = String(language || "en").toLowerCase().split("-")[0];
  const selected = languageCode === "sv" ? sv : en;
  const source = sv?.strings || {};
  const english = en?.strings || {};
  const translation = selected?.strings || english;
  // Compatibility bridge for existing Swedish UI templates; new features use
  // explicit t("section.key") keys. Never place translations back in the cards.
  // Sort longest labels first to avoid partial replacement collisions.
  const substitutions = Object.keys(source)
    .filter((key) => key.startsWith("ui.") && source[key] && english[key])
    .map((key) => [source[key], translation[key] || english[key]])
    .sort((a, b) => b[0].length - a[0].length);
  function t(key, fallback = "") {
    return translation[key] ?? english[key] ?? fallback ?? key;
  }
  function html(input) {
    let output = String(input ?? "");
    if (languageCode === "sv") {
      return output.replaceAll("Uncategorized", t("expenses.uncategorized", "Okategoriserat"))
        .replaceAll("Other categories", "Övriga kategorier");
    }
    for (const [from, to] of substitutions) {
      if (from !== to) output = output.replaceAll(from, to);
    }
    return output;
  }
  return Object.freeze({ t, html });
}

export async function loadTranslator(language) {
  const english = await catalog("en");
  const swedish = await catalog("sv");
  return createTranslator(swedish, english, language);
}
