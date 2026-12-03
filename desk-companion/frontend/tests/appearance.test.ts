import assert from "node:assert/strict";
import test from "node:test";
import {
  APPEARANCE_KEY,
  MODELS,
  readAppearance,
  saveAppearance,
} from "../src/companion/appearance.ts";

test("Alice original is the default; rejected-study preferences cannot recolor it", (t) => {
  const old = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  const values = new Map([
    [
      "desk.a1.complete-vrm.v1",
      JSON.stringify({ model: "shino", palette: "silver", headRatio: 0.96 }),
    ],
  ]);
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: { getItem: (k: string) => values.get(k) ?? null },
  });
  t.after(() => {
    if (old) Object.defineProperty(globalThis, "localStorage", old);
    else Reflect.deleteProperty(globalThis, "localStorage");
  });
  assert.deepEqual(readAppearance(), {
    model: "alice",
    palette: "original",
    headRatio: 1,
    iris: "original",
    expressionStrength: 1,
    mouthStrength: 1,
    gazeStrength: 1,
  });
  assert.equal(MODELS.alice.file, "/avatars/alice/alice-ready.vrm");
  values.set(
    APPEARANCE_KEY,
    JSON.stringify({ model: "victoria", palette: "silver", headRatio: 2 }),
  );
  assert.deepEqual(readAppearance(), {
    model: "victoria",
    palette: "silver",
    headRatio: 1.08,
    iris: "original",
    expressionStrength: 1,
    mouthStrength: 1,
    gazeStrength: 1,
  });
  values.set(
    APPEARANCE_KEY,
    JSON.stringify({
      model: "alice",
      palette: "charcoal",
      iris: "green",
      headRatio: 1.03,
      expressionStrength: 8,
      mouthStrength: 0,
      gazeStrength: 0.7,
    }),
  );
  assert.deepEqual(readAppearance(), {
    model: "alice",
    palette: "charcoal",
    iris: "green",
    headRatio: 1.03,
    expressionStrength: 1.25,
    mouthStrength: 0.5,
    gazeStrength: 0.7,
  });
  values.set(APPEARANCE_KEY, '{"model":"__proto__"}');
  assert.equal(readAppearance().model, "alice");
  values.set(APPEARANCE_KEY, "bad-json");
  assert.equal(readAppearance().model, "alice");
  assert.equal(saveAppearance(readAppearance()), false);
});
