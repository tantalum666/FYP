import type { Language } from "./types";

/** A kiosk start URL seeds the first visit, never overwrites a saved choice. */
export function interfaceLanguage(fallback: Language = "en"): Language {
  const query = new URLSearchParams(location.search);
  const device = query.get("surface") === "device";
  const saved = localStorage.getItem(device ? "desk.device.language.v1" : "desk.language");
  if (saved === "zh" || saved === "en") return saved;
  const initial = query.get("lang");
  return initial === "zh" || initial === "en" ? initial : fallback;
}
