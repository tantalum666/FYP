import assert from "node:assert/strict";
import test from "node:test";
import { VoiceAudio } from "../src/workspace/audio.ts";
import { LiveRtc } from "../src/workspace/media/LiveRtc.ts";

function camera() {
  const track = {
    readyState: "live",
    stop() {
      this.readyState = "ended";
    },
  };
  const stream = {
    getVideoTracks: () => [track],
    getTracks: () => [track],
  } as unknown as MediaStream;
  return { stream, track };
}

test("no live frame until the desk acknowledges this share, even after an old approval", async (t) => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "document");
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    value: { hidden: false },
  });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "document", original);
    else Reflect.deleteProperty(globalThis, "document");
  });
  const activated: boolean[] = [];
  const video: MediaStreamTrack[] = [];
  const sent: { request_id?: number; type: string }[] = [];
  const engine = new VoiceAudio((e) => {
    if (e.type === "vision") activated.push(!!e.active);
  });
  const socket = {
    readyState: 1,
    send: (raw: string) => sent.push(JSON.parse(raw)),
    close() {},
  };
  const rtc = {
    video: true,
    publish: async (track: MediaStreamTrack | null) => {
      if (track) video.push(track);
    },
    close() {},
  };
  Object.assign(engine, { socket, ready: true, rtc });
  function acknowledge(id: number | undefined) {
    (engine as any).receive({ type: "vision", active: true, request_id: id });
  }
  const a = camera(),
    b = camera();
  const old = engine.shareLiveVideo(a.stream);
  assert.equal(sent[0].type, "vision_start");
  assert.deepEqual(video, []);
  engine.stopVision();
  await assert.rejects(old, /NOT_READY/);
  assert.equal(a.track.readyState, "ended");
  const next = engine.shareLiveVideo(b.stream);
  acknowledge(sent[0].request_id);
  await Promise.resolve();
  assert.deepEqual(video, []);
  assert.ok(!activated.includes(true));
  acknowledge(sent.at(-1)?.request_id);
  await next;
  assert.equal(video.length, 1);
  assert.equal(video[0], b.track);
  assert.equal(activated.at(-1), true);
  engine.close();
  assert.equal(b.track.readyState, "ended");
  assert.equal(activated.at(-1), false);
});

test("the idle offer has no remote answer or live tracks and cannot revive after shutdown", async (t) => {
  const pcKey = "RTCPeerConnection",
    senderKey = "RTCRtpSender";
  const globals = new Map(
    [pcKey, senderKey].map(
      (k) => [k, Object.getOwnPropertyDescriptor(globalThis, k)] as const,
    ),
  );
  t.after(() => {
    for (const [key, original] of globals) {
      if (original) Object.defineProperty(globalThis, key, original);
      else Reflect.deleteProperty(globalThis, key);
    }
  });
  let closed = 0;
  const calls: string[] = [];
  class PC {
    iceGatheringState = "complete";
    localDescription?: { sdp: string };
    createOffer() {
      return { sdp: "only-an-offer" };
    }
    addTransceiver(kind: string) {
      calls.push("add:" + kind);
      return {
        sender: {
          replaceTrack() {
            calls.push("publish");
          },
        },
      };
    }
    createDataChannel(_: string, options: object) {
      assert.deepEqual(options, { negotiated: true, id: 4 });
      return {};
    }
    setLocalDescription(o: { sdp: string }) {
      this.localDescription = o;
    }
    setRemoteDescription() {
      calls.push("answer");
    }
    close() {
      closed++;
    }
  }
  Object.defineProperty(globalThis, pcKey, { configurable: true, value: PC });
  Object.defineProperty(globalThis, senderKey, {
    configurable: true,
    value: {
      getCapabilities: () => ({ codecs: [{ mimeType: "video/H264" }] }),
    },
  });
  const peer = new LiveRtc();
  let arrived!: () => void, release!: () => void;
  const pending = new Promise<void>((resolve) => {
    arrived = resolve;
  });
  const answer = new Promise<void>((resolve) => {
    release = resolve;
  });
  const preparatory = peer.prepare(async (sdp) => {
    assert.equal(sdp, "only-an-offer");
    arrived();
    await answer;
    return { token: "unused", expires_in: 120, video: true };
  });
  await pending;
  peer.close();
  release();
  await preparatory;
  assert.equal(peer.token, "");
  assert.equal(peer.video, false);
  assert.equal(closed, 1);
  assert.deepEqual(calls, ["add:audio", "add:video"]);
});
