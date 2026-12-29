import { LocalCapture } from "../media/localCapture.ts";
import { microphoneConstraints } from "../media/microphone.ts";

import type { TakeWakeInput, WakeInput } from "../media/wakeInput.ts";
type WakeEvent =
  | { type: "starting" | "ready" | "quiet" | "no_input" | "error" }
  | { type: "wake"; takeInput: TakeWakeInput };
/** Microphone PCM goes only to the connected desk's local keyword detector. */
export class WakeAudio {
  private capture = new LocalCapture();
  private context: AudioContext | null = null;
  private input: MediaStreamAudioSourceNode | null = null;
  private node: AudioWorkletNode | null = null;
  private mute: GainNode | null = null;
  private socket: WebSocket | null = null;
  private stopped = false;
  private started = false;
  private ready = false;
  private signal: "starting" | "ready" | "quiet" | "no_input" = "starting";
  private signalTimer: ReturnType<typeof setInterval> | null = null;
  private lastSignal = 0;
  private lastFrame = 0;
  private timedCapture = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private emit: (event: WakeEvent) => void;
  constructor(emit: (event: WakeEvent) => void) {
    this.emit = emit;
  }
  async start(ticket: () => Promise<string>, endpoint: string, handoffLanguage?: string) {
    if (this.started || this.stopped) return;
    this.started = true;
    try {
      const context = new AudioContext();
      this.context = context;
      const stream = await this.capture.start({
        audio: microphoneConstraints(),
        video: false,
      });
      if (!stream || this.stopped) return;
      // An already-authorized capture also permits Web Audio to resume on
      // browsers that suspend a fresh AudioContext after page reload.
      this.timer = setTimeout(() => this.fail(), 5000);
      await context.resume();
      if (this.stopped) return;
      if (this.timer) clearTimeout(this.timer);
      this.timer = null;
      await context.audioWorklet.addModule("/audio-capture.js");
      if (this.stopped) return;
      this.node = new AudioWorkletNode(context, "desk-capture");
      this.input = context.createMediaStreamSource(stream);
      this.mute = context.createGain();
      this.mute.gain.value = 0;
      this.input
        .connect(this.node)
        .connect(this.mute)
        .connect(context.destination);
      // Local-only preroll covers ticket and model startup. Start cloud capture
      // at the later keyword handover as usual, never from this buffer.
      const preroll: ArrayBuffer[] = [];
      let prerollBytes = 0;
      let recovered = false;
      let resumeAt: number | null = null;
      const recover = () => {
        if (this.stopped) return;
        if (recovered || !this.ready || !stream.active) {
          this.fail();
          return;
        }
        // Keep this authorized microphone, but discard the old detector and
        // all sound during the gap. A new keyword is required to start Live.
        recovered = true;
        this.releaseSocket();
        this.signal = "starting";
        this.timedCapture = false;
        this.emit({ type: "starting" });
        this.timer = setTimeout(() => {
          if (this.stopped) return;
          if (!stream.active) return this.fail();
          void connect().catch(() => this.fail());
        }, 750);
      };
      const trimPreroll = (bytes: number) => {
        while (prerollBytes > bytes && preroll.length)
          prerollBytes -= preroll.shift()!.byteLength;
      };
      const forward = (pcm: ArrayBuffer) => {
        const socket = this.socket;
        if (this.stopped || socket?.readyState !== WebSocket.OPEN) return;
        if (socket.bufferedAmount > 96000) {
          recover();
          return;
        }
        socket.send(pcm);
        this.lastFrame = performance.now();
        const samples = new Int16Array(pcm);
        if (samples.some((value) => Math.abs(value - samples[0]) > 3)) {
          if (this.signal !== "ready") {
            this.signal = "ready";
            this.emit({ type: "ready" });
          }
          this.lastSignal = this.lastFrame;
        } else if (this.signal === "starting" || this.signal === "no_input") {
          this.signal = "quiet";
          this.emit({ type: "quiet" });
        }
      };
      this.node.port.onmessage = (
        event: MessageEvent<
          ArrayBuffer | { pcm: ArrayBuffer; end_context_time?: number }
        >,
      ) => {
        if (this.stopped) return;
        const pcm =
          event.data instanceof ArrayBuffer ? event.data : event.data.pcm;
        if (!pcm?.byteLength) return;
        if (recovered && !this.ready) return;
        if (resumeAt !== null) {
          // A suspended tab may deliver old worklet messages after reconnect.
          const end = event.data instanceof ArrayBuffer ? undefined : event.data.end_context_time;
          if (end === undefined || !Number.isFinite(end)) return this.fail();
          if (end - pcm.byteLength / 32000 < resumeAt) return;
          resumeAt = null;
        }
        this.timedCapture =
          !(event.data instanceof ArrayBuffer) &&
          Number.isFinite(event.data.end_context_time);
        if (this.ready) forward(pcm);
        else {
          preroll.push(pcm);
          prerollBytes += pcm.byteLength;
          trimPreroll(64000);
        }
      };
      const connect = async () => {
        this.timer = setTimeout(() => this.fail(), 15000);
        const value = await ticket();
        if (this.stopped) return;
        if (!stream.active) return this.fail();
        this.listen(endpoint, value, recover, (ms) => {
          if (recovered) resumeAt = context.currentTime;
          trimPreroll(Math.min(2000, Math.max(0, ms)) * 32);
          for (const pcm of preroll) forward(pcm);
          preroll.length = 0;
          prerollBytes = 0;
        }, handoffLanguage);
      };
      await connect();
    } catch {
      if (!this.stopped) this.fail();
    }
  }
  private listen(
    endpoint: string,
    value: string,
    recover: () => void,
    flush: (ms: number) => void,
    handoffLanguage?: string,
  ) {
    const socket = new WebSocket(endpoint);
    this.socket = socket;
    socket.onopen = () => {
      if (this.socket === socket)
        socket.send(JSON.stringify({ ticket: value, handoff_language: handoffLanguage }));
    };
    socket.onmessage = (message) => {
      if (this.socket !== socket) return;
      try {
        const event = JSON.parse(message.data);
        if (event.type === "ready" && !this.ready) {
          this.ready = true;
          if (this.timer) clearTimeout(this.timer);
          this.timer = null;
          this.watchSignal();
          const ms = Number.isFinite(event.preroll_ms) ? event.preroll_ms : 0;
          flush(ms);
        } else if (event.type === "wake" && this.ready) {
          // The receiver can take this exact live graph synchronously. Everything
          // else, including the local recognition socket, is released either way.
          try {
            const ticket = handoffLanguage && typeof event.voice_ticket === "string"
              && /^[a-zA-Z0-9_-]{32,96}$/.test(event.voice_ticket) ? event.voice_ticket : undefined;
            const cue = ticket && typeof event.cue === "string" && event.cue.length <= 128000
              ? event.cue : undefined;
            this.emit({ type: "wake", takeInput: () => this.takeInput(ticket, cue) });
          } finally {
            this.stop();
          }
        } else if (event.type === "error") this.fail();
      } catch {
        this.fail();
      }
    };
    // The browser delivers the close code after the error event. A server
    // refusal, normal close or failed handshake must never trigger a retry.
    socket.onclose = (event) => {
      if (this.socket !== socket) return;
      if ([1006, 1011, 1012, 1013].includes(event?.code)) recover();
      else this.fail();
    };
  }
  private watchSignal() {
    this.lastSignal = this.lastFrame = performance.now();
    this.signalTimer = setInterval(() => {
      if (this.stopped) return;
      const now = performance.now();
      const track = this.input?.mediaStream?.getAudioTracks()[0];
      const silent = now - this.lastSignal >= 4000;
      const missing =
        now - this.lastFrame >= 4000 ||
        track?.muted ||
        track?.readyState === "ended";
      const next = missing ? "no_input" : silent ? "quiet" : this.signal;
      if (next !== this.signal && (next === "quiet" || next === "no_input")) {
        this.signal = next;
        this.emit({ type: next });
      }
    }, 1000);
  }
  private takeInput(voiceTicket?: string, cue?: string): WakeInput | undefined {
    if (
      this.stopped ||
      !this.ready ||
      !this.timedCapture ||
      !this.context ||
      !this.input ||
      !this.node ||
      !this.mute
    )
      return;
    const stream = this.capture.takeStream();
    if (!stream) return;
    const input = {
      voiceTicket, cue,
      context: this.context,
      detectedAt: this.context.currentTime,
      stream,
      capture: this.node,
      input: this.input,
      mute: this.mute,
    };
    this.node.port.onmessage = null;
    this.context = null;
    this.input = null;
    this.node = null;
    this.mute = null;
    return input;
  }
  private fail() {
    if (this.stopped) return;
    this.stop();
    this.emit({ type: "error" });
  }
  private releaseSocket() {
    this.ready = false;
    if (this.signalTimer) clearInterval(this.signalTimer);
    this.signalTimer = null;
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    if (this.socket) {
      this.socket.onopen = null;
      this.socket.onmessage = null;
      this.socket.onerror = null;
      this.socket.onclose = null;
      this.socket.close();
      this.socket = null;
    }
  }
  stop() {
    if (this.stopped) return;
    this.stopped = true;
    this.releaseSocket();
    this.capture.stop();
    this.input?.disconnect();
    this.mute?.disconnect();
    if (this.node) {
      this.node.port.onmessage = null;
      this.node.port.close();
      this.node.disconnect();
    }
    void this.context?.close().catch(() => {});
    this.input = null;
    this.mute = null;
    this.node = null;
    this.context = null;
  }
}
