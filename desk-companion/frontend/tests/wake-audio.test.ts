import assert from "node:assert/strict";
import test from "node:test";
import { VoiceAudio } from "../src/workspace/audio.ts";
import { WakeAudio } from "../src/workspace/wake/WakeAudio.ts";
function fixtures(pending?: Promise<MediaStream>) {
  const prior = {
    context: globalThis.AudioContext,
    worklet: globalThis.AudioWorkletNode,
    socket: globalThis.WebSocket,
    media: navigator.mediaDevices,
  };
  let stopped = 0,
    closedContext = 0,
    tickets = 0;
  const stream = {
    active: true,
    getTracks: () => [{ stop: () => stopped++ }],
  } as unknown as MediaStream;
  let worklet: any;
  const sockets: any[] = [];
  class Context {
    currentTime = 10;
    destination = {};
    audioWorklet = {
      addModule: async (path: string) =>
        assert.equal(path, "/audio-capture.js"),
    };
    resume() {
      return Promise.resolve();
    }
    close() {
      closedContext++;
      return Promise.resolve();
    }
    createMediaStreamSource() {
      return { connect: (x: any) => x, disconnect() {} };
    }
    createGain() {
      return { gain: { value: 1 }, connect: (x: any) => x, disconnect() {} };
    }
  }
  class Worklet {
    port: any = { onmessage: null, close() {} };
    connect(x: any) {
      return x;
    }
    disconnect() {}
    constructor() {
      worklet = this;
    }
  }
  class Socket {
    static OPEN = 1;
    readyState = 1;
    bufferedAmount = 0;
    sent: any[] = [];
    onopen: any;
    onmessage: any;
    onerror: any;
    onclose: any;
    url: string;
    constructor(url: string) {
      this.url = url;
      sockets.push(this);
    }
    send(value: any) {
      this.sent.push(value);
    }
    close() {
      this.readyState = 3;
    }
  }
  Object.defineProperty(globalThis, "AudioContext", {
    configurable: true,
    value: Context,
  });
  Object.defineProperty(globalThis, "AudioWorkletNode", {
    configurable: true,
    value: Worklet,
  });
  Object.defineProperty(globalThis, "WebSocket", {
    configurable: true,
    value: Socket,
  });
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: () => pending ?? Promise.resolve(stream) },
  });
  return {
    stream,
    sockets,
    worklet: () => worklet,
    counts: () => ({ stopped, closedContext, tickets }),
    ticket: async () => {
      tickets++;
      return "local-ticket";
    },
    restore: () => {
      Object.defineProperty(globalThis, "AudioContext", {
        configurable: true,
        value: prior.context,
      });
      Object.defineProperty(globalThis, "AudioWorkletNode", {
        configurable: true,
        value: prior.worklet,
      });
      Object.defineProperty(globalThis, "WebSocket", {
        configurable: true,
        value: prior.socket,
      });
      Object.defineProperty(navigator, "mediaDevices", {
        configurable: true,
        value: prior.media,
      });
    },
  };
}
test("wake channel sends no PCM until ready, and releases unclaimed capture after a single wake callback", async () => {
  const f = fixtures(),
    events: any[] = [];
  const wake = new WakeAudio((event) =>
    events.push({ event, stopped: f.counts().stopped }),
  );
  try {
    await wake.start(f.ticket, "ws://127.0.0.1:8861/api/wake/ws");
    const ws = f.sockets[0];
    ws.onopen();
    const callback = ws.onmessage;
    f.worklet().port.onmessage({ data: { pcm: new ArrayBuffer(1280) } });
    assert.equal(ws.sent.length, 1);
    assert.equal(JSON.parse(ws.sent[0]).ticket, "local-ticket");
    ws.onmessage({ data: JSON.stringify({ type: "ready" }) });
    f.worklet().port.onmessage({ data: { pcm: new ArrayBuffer(1280) } });
    assert.ok(ws.sent[1] instanceof ArrayBuffer);
    assert.ok(!events.some((e) => e.event.type === "ready"));
    f.worklet().port.onmessage({
      data: { pcm: new Int16Array([47, -31]).buffer },
    });
    assert.equal(events.filter((e) => e.event.type === "ready").length, 1);
    callback({ data: JSON.stringify({ type: "wake" }) });
    callback({ data: JSON.stringify({ type: "wake" }) });
    assert.equal(events.filter((x) => x.event.type === "wake").length, 1);
    assert.equal(f.counts().stopped, 1);
    assert.equal(ws.readyState, 3);
    assert.equal(f.counts().closedContext, 1);
  } finally {
    wake.stop();
    f.restore();
  }
});
test("the local detector receives recent startup audio once, within its advertised limit", async () => {
  const f = fixtures();
  const wake = new WakeAudio(() => {});
  try {
    await wake.start(f.ticket, "ws://localhost/api/wake/ws");
    const ws = f.sockets[0];
    ws.onopen();
    for (let i = 0; i < 65; i++) {
      f.worklet().port.onmessage({ data: { pcm: new Int16Array(640).fill(i).buffer } });
    }
    assert.equal(ws.sent.length, 1);
    ws.onmessage({ data: JSON.stringify({ type: "ready", preroll_ms: 1000 }) });
    const samples = ws.sent.slice(1);
    assert.equal(samples.length, 25);
    assert.equal(new Int16Array(samples[0])[0], 40);
    assert.equal(new Int16Array(samples.at(-1))[0], 64);
    assert.equal(f.sockets.length, 1);
  } finally {
    wake.stop();
    f.restore();
  }
});

test("closing a pending wake permission request never obtains a ticket or reconnects", async () => {
  let resolve!: (s: MediaStream) => void;
  const pending = new Promise<MediaStream>((r) => (resolve = r));
  const f = fixtures(pending),
    events: any[] = [];
  const wake = new WakeAudio((e) => events.push(e));
  try {
    const starting = wake.start(f.ticket, "ws://127.0.0.1:8861/api/wake/ws");
    await Promise.resolve();
    wake.stop();
    resolve(f.stream);
    await starting;
    assert.deepEqual(f.counts(), { stopped: 1, closedContext: 1, tickets: 0 });
    assert.equal(f.sockets.length, 0);
    assert.deepEqual(events, []);
  } finally {
    wake.stop();
    f.restore();
  }
});
test("a local disconnect before readiness releases capture without retry", async () => {
  const f = fixtures(),
    events: any[] = [];
  const wake = new WakeAudio((e) => events.push(e));
  try {
    await wake.start(f.ticket, "ws://127.0.0.1:8861/api/wake/ws");
    f.sockets[0].onclose();
    assert.deepEqual(events, [{ type: "error" }]);
    assert.equal(f.counts().stopped, 1);
    assert.equal(f.sockets.length, 1);
  } finally {
    wake.stop();
    f.restore();
  }
});

test("a dropped local listener recovers once on the same microphone with a fresh ticket", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = fixtures(), events: string[] = [];
  const wake = new WakeAudio(e => events.push(e.type));
  try {
    const url = "ws://localhost/api/wake/ws";
    await wake.start(async () => (await f.ticket()) + f.counts().tickets, url);
    const first = f.sockets[0], worklet = f.worklet();
    const ready = { data: '{"type":"ready","preroll_ms":2000}' };
    const keyword = { data: '{"type":"wake"}' };
    const sound = (end = 10.1) => worklet.port.onmessage({
      data: { pcm: new Int16Array(640).map((_, i) => i % 2 ? 90 : -30).buffer, end_context_time: end },
    });
    const late = first.onmessage;
    first.onopen();
    first.onmessage(ready);
    sound();
    first.onerror?.();
    first.onclose({ code: 1006 });
    assert.deepEqual(events, ["ready", "starting"]);
    sound();
    t.mock.timers.tick(1000);
    for (let i = 0; i < 4; i++) await Promise.resolve();
    const next = f.sockets[1];
    assert.equal(next.url, url);
    assert.equal(first.readyState, 3);
    assert.equal(f.worklet(), worklet);
    assert.deepEqual(f.counts(), { stopped: 0, closedContext: 0, tickets: 2 });
    next.onopen();
    assert.notEqual(next.sent[0], first.sent[0]);
    next.onmessage(ready);
    assert.equal(next.sent.length, 1); // Never replay audio from the interruption.
    late(keyword);
    sound(9.98); // Captured before reconnect but delivered late by the worklet.
    sound(10.02); // This frame straddles the new detector boundary.
    assert.equal(next.sent.length, 1);
    sound();
    assert.deepEqual(events, ["ready", "starting", "ready"]);
    assert.equal(next.sent.length, 2);
    next.onmessage(keyword);
    assert.deepEqual(events, ["ready", "starting", "ready", "wake"]);
    assert.equal(f.counts().stopped, 1);
  } finally {
    wake.stop();
    f.restore();
  }
});

test("a second interruption or a failed authorization ends wake recovery", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  for (const code of [1000, 1008, 1012, 1013]) {
    const f = fixtures(), events: string[] = [];
    const wake = new WakeAudio(e => events.push(e.type));
    try {
      const ticket = async () => {
        const value = await f.ticket();
        if (code === 1013 && f.counts().tickets > 1) throw new Error("OWNER_REQUIRED");
        return value;
      };
      await wake.start(ticket, "ws://localhost/api/wake/ws");
      const ready = { data: '{"type":"ready"}' };
      f.sockets[0].onmessage(ready);
      f.sockets[0].onclose({ code });
      t.mock.timers.tick(1000);
      for (let i = 0; i < 5; i++) await Promise.resolve();
      if (code === 1012) {
        f.sockets[1].onmessage(ready);
        f.sockets[1].onclose({ code });
      }
      t.mock.timers.tick(30000);
      await Promise.resolve();
      assert.equal(f.counts().tickets, code === 1000 || code === 1008 ? 1 : 2);
      assert.equal(f.counts().stopped, 1);
      assert.equal(events.at(-1), "error");
      assert.ok(!events.includes("wake"));
    } finally {
      wake.stop();
      f.restore();
    }
  }
});

test("turning listening off while a backed up local socket is restarting cancels recovery", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const f = fixtures(), events: string[] = [];
  const wake = new WakeAudio(e => events.push(e.type));
  try {
    await wake.start(f.ticket, "ws://localhost/api/wake/ws");
    f.sockets[0].onmessage({ data: '{"type":"ready"}' });
    f.sockets[0].bufferedAmount = 96001;
    f.worklet().port.onmessage({ data: new Int16Array(640).buffer });
    assert.deepEqual(events, ["starting"]);
    wake.stop();
    t.mock.timers.tick(30000);
    await Promise.resolve();
    assert.deepEqual(f.counts(), { stopped: 1, closedContext: 1, tickets: 1 });
    assert.equal(f.sockets.length, 1);
    assert.deepEqual(events, ["starting"]);
  } finally {
    wake.stop();
    f.restore();
  }
});

test("an ended microphone or a stale ticket cannot restart a cancelled local listener", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  for (const abort of ["ended", "while_authorizing"]) {
    const f = fixtures(), events: string[] = [];
    const wake = new WakeAudio(e => events.push(e.type));
    let resolve!: (value: string) => void;
    const pending = new Promise<string>(done => { resolve = done; });
    try {
      let count = 0;
      await wake.start(() => ++count === 1 ? f.ticket() : pending, "ws://localhost/api/wake/ws");
      f.sockets[0].onmessage({ data: '{"type":"ready"}' });
      f.sockets[0].onclose({ code: 1006 });
      if (abort === "ended") Object.defineProperty(f.stream, "active", { value: false });
      t.mock.timers.tick(1000);
      assert.equal(count, abort === "ended" ? 1 : 2);
      if (abort === "while_authorizing") wake.stop();
      resolve("stale");
      await Promise.resolve();
      assert.equal(f.sockets.length, 1);
      assert.equal(f.counts().stopped, 1);
      assert.ok(!events.includes("wake"));
    } finally {
      wake.stop();
      f.restore();
    }
  }
});

test("handover owns one graph and forwards only complete post-keyword packets", async () => {
  const f = fixtures();
  const voice = new VoiceAudio(() => {});
  let start: Promise<void> | undefined;
  const wake = new WakeAudio((event) => {
    if (event.type === "wake")
      start = voice.start(
        async () => "voice-ticket",
        "zh",
        "ws://localhost/api/voice/ws",
        {
          wakeTriggered: true,
          takeWakeInput: event.takeInput,
        },
      );
  });
  try {
    await wake.start(f.ticket, "ws://localhost/api/wake/ws");
    const local = f.sockets[0];
    local.onopen();
    local.onmessage({ data: JSON.stringify({ type: "ready" }) });
    f.worklet().port.onmessage({
      data: { pcm: new Int16Array(640).buffer, end_context_time: 9.96 },
    });
    local.onmessage({ data: JSON.stringify({ type: "wake" }) });
    await start;
    assert.equal(f.sockets.length, 2);
    assert.equal(f.counts().stopped, 0);
    const live = f.sockets[1];
    live.onopen();
    assert.equal(JSON.parse(live.sent[0]).wake_triggered, true);
    const pcm = (v: number) => new Int16Array(640).fill(v).buffer;
    const port = f.worklet().port;
    port.onmessage({ data: { pcm: pcm(10), end_context_time: 9.9 } });
    port.onmessage({ data: { pcm: pcm(20), end_context_time: 10.01 } });
    port.onmessage({ data: { pcm: pcm(30), end_context_time: 10.08 } });
    live.onmessage({ data: JSON.stringify({ type: "ready", mode: "voice" }) });
    const sent = live.sent
      .map((raw: string) => JSON.parse(raw))
      .filter((x: any) => x.type === "audio");
    assert.equal(sent.length, 1);
    assert.equal(
      new DataView(
        Uint8Array.from(atob(sent[0].audio), (c) => c.charCodeAt(0)).buffer,
      ).getInt16(0, true),
      30,
    );
    voice.close();
    assert.equal(f.counts().stopped, 1);
    assert.equal(f.counts().closedContext, 1);
  } finally {
    wake.stop();
    voice.close();
    f.restore();
  }
});

test("legacy untimed audio reopens capture after detection instead of transferring an unbounded preroll", async () => {
  const f = fixtures();
  let claimed = false;
  const listener = new WakeAudio((e) => {
    if (e.type === "wake") claimed = !!e.takeInput();
  });
  try {
    await listener.start(f.ticket, "ws://localhost/api/wake/ws");
    const socket = f.sockets[0];
    socket.onopen();
    socket.onmessage({ data: '{"type":"ready"}' });
    f.worklet().port.onmessage({ data: new ArrayBuffer(1280) });
    socket.onmessage({ data: '{"type":"wake"}' });
    assert.equal(claimed, false);
    assert.equal(f.counts().stopped, 1);
  } finally {
    listener.stop();
    f.restore();
  }
});
