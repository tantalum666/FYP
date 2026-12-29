import assert from "node:assert/strict";
import test from "node:test";
import { Articulation, mouthLevel, mouthShape, subscribePlayback } from "../src/companion/output.ts";
test("mouth ignores expired/future and nonfinite speaker samples", () => {
  assert.ok(Math.abs(mouthLevel({ level: 0.1, at: 1000 }, 1000) - 0.7) < 1e-12);
  assert.equal(mouthLevel({ level: 9, at: 1000 }, 1100), 1);
  assert.equal(mouthLevel({ level: 0.1, at: 1000 }, 1300), 0);
  assert.equal(mouthLevel({ level: 0.1, at: 1400 }, 1300), 0);
  assert.equal(mouthLevel({ level: NaN, at: 1000 }, 1100), 0);
  assert.equal(mouthLevel({ level: -1, at: 1000 }, 1100), 0);
});
test("vowel motion is bounded, varies with speaker energy and closes on stop", () => {
  const spectrum = new Float32Array(512).fill(-Infinity);
  assert.equal(mouthShape(spectrum, 50), "open");
  spectrum[8] = -12;
  assert.equal(mouthShape(spectrum, 50), "round");
  spectrum[40] = -15;
  assert.equal(mouthShape(spectrum, 50), "wide");
  spectrum[14] = -3;
  assert.equal(mouthShape(spectrum, 50), "open");
  const lips = new Articulation();
  const { opening } = lips.sample(1, "round", 1/30);
  assert.ok(opening > 0 && opening < 0.5);
  for (let i = 0; i < 100; ++i) {
    const frame = lips.sample(1, i%2 ? "wide" : "round", 1/30);
    assert.ok(frame.round + frame.wide <= 1 && frame.opening <= 1);
  }
  assert.deepEqual(lips.sample(0, undefined, 1/30), { opening: 0, round: 0, wide: 0 });
});

test("the delayed volume-only echo cannot erase this page's shape or reopen a stopped mouth", (t) => {
  const target = new EventTarget();
  let remote: { onmessage?: (event: { data: unknown }) => void } = {};
  const original = { window: globalThis.window, BroadcastChannel: globalThis.BroadcastChannel };
  Object.assign(globalThis, { window: target, BroadcastChannel: class {
    onmessage?: (event: { data: unknown }) => void;
    constructor() { remote = this; }
    close() {}
  }});
  t.after(() => { Object.assign(globalThis, original); });
  const seen: unknown[] = [];
  const dispose = subscribePlayback(sample => seen.push(sample));
  const first = { at: 1500, shape: "wide", level: 0.25 };
  target.dispatchEvent(Object.assign(new Event("desk:avatar-playback"), { detail: first }));
  remote.onmessage?.({ data: { at: 1500, level: 0.25 } });
  target.dispatchEvent(Object.assign(new Event("desk:avatar-playback"), { detail: { at: 1530, level: 0 } }));
  remote.onmessage?.({ data: first });
  remote.onmessage?.({ data: { at: 1550, level: 0.1, shape: "wide" } });
  dispose();
  assert.deepEqual(seen, [first, { at: 1530, level: 0 }, { at: 1550, level: 0.1 }]);
});
test("presentation bridge accepts bounded shape only and removes listeners on disposal", () => {
  const beforeWindow = globalThis.window,
    beforeChannel = globalThis.BroadcastChannel;
  const eventTarget = new EventTarget();
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: eventTarget,
  });
  Object.defineProperty(globalThis, "BroadcastChannel", {
    configurable: true,
    value: undefined,
  });
  const received: unknown[] = [];
  try {
    const dispose = subscribePlayback((s) => received.push(s));
    const send = (detail: unknown) => {
      const e = new Event("desk:avatar-playback");
      Object.assign(e, { detail });
      eventTarget.dispatchEvent(e);
    };
    send({ level: 0.05, at: 1234, transcript: "never accepted" });
    send({ level: NaN, at: 1234 });
    send({ level: "1", at: 1234 });
    send(null);
    assert.deepEqual(received, [{ level: 0.05, at: 1234 }]);
    dispose();
    send({ level: 0.2, at: 1250 });
    assert.equal(received.length, 1);
  } finally {
    Object.defineProperty(globalThis, "window", {
      configurable: true,
      value: beforeWindow,
    });
    Object.defineProperty(globalThis, "BroadcastChannel", {
      configurable: true,
      value: beforeChannel,
    });
  }
});
