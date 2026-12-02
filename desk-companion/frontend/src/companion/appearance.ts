export const APPEARANCE_KEY = "desk.companion.complete-vrm.v2";
export const APPEARANCE_EVENT = "desk:complete-vrm-choice";
export const MODELS = {
  alice: {
    name: "AliceChan · 制服款",
    nameEn: "AliceChan · Uniform",
    file: "/avatars/alice/alice-ready.vrm",
  },
  shino: {
    name: "Shino · 长发款",
    nameEn: "Shino · Long hair",
    file: "/avatars/open-models/shino-ready.vrm",
  },
  victoria: {
    name: "Victoria · 卷发款",
    nameEn: "Victoria · Wavy hair",
    file: "/avatars/open-models/victoria-ready.vrm",
  },
} as const;
export const HAIR = {
  original: null,
  silver: ["#b7b3c6", "#858196"],
  chestnut: ["#986f59", "#765140"],
  charcoal: ["#58535d", "#383640"],
} as const;
export const EYES = {
  original: null,
  hazel: ["#b39b72", "#857246"],
  green: ["#92b6a1", "#658473"],
  blue: ["#9baed5", "#7187b1"],
} as const;
export const appearanceRanges = {
  headRatio: [0.92, 1.08],
  expressionStrength: [0.4, 1.25],
  mouthStrength: [0.5, 1.4],
  gazeStrength: [0, 1.25],
} as const;
export type NumericAppearance = keyof typeof appearanceRanges;
export type Appearance = {
  model: keyof typeof MODELS;
  palette: keyof typeof HAIR;
  iris: keyof typeof EYES;
} & Record<NumericAppearance, number>;
export const DEFAULT_APPEARANCE: Appearance = {
  model: "alice",
  palette: "original",
  iris: "original",
  headRatio: 1,
  expressionStrength: 1,
  mouthStrength: 1,
  gazeStrength: 1,
};
function bounded(key: NumericAppearance, value: unknown) {
  const [min, max] = appearanceRanges[key];
  return typeof value === "number" && Number.isFinite(value)
    ? Math.max(min, Math.min(max, value))
    : DEFAULT_APPEARANCE[key];
}
export function readAppearance(): Appearance {
  try {
    const value = JSON.parse(
      localStorage.getItem(APPEARANCE_KEY) ?? "null",
    ) as Partial<Appearance> | null;
    if (!value?.model || !Object.hasOwn(MODELS, value.model))
      return { ...DEFAULT_APPEARANCE };
    return {
      model: value.model,
      palette:
        value.palette && Object.hasOwn(HAIR, value.palette)
          ? value.palette
          : "original",
      iris:
        value.iris && Object.hasOwn(EYES, value.iris) ? value.iris : "original",
      headRatio: bounded("headRatio", value.headRatio),
      expressionStrength: bounded(
        "expressionStrength",
        value.expressionStrength,
      ),
      mouthStrength: bounded("mouthStrength", value.mouthStrength),
      gazeStrength: bounded("gazeStrength", value.gazeStrength),
    };
  } catch {
    return { ...DEFAULT_APPEARANCE };
  }
}
export function saveAppearance(value: Appearance): boolean {
  try {
    localStorage.setItem(APPEARANCE_KEY, JSON.stringify(value));
    window.dispatchEvent(new Event(APPEARANCE_EVENT));
    return true;
  } catch {
    return false;
  }
}
