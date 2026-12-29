export interface PlaybackSample {
  level: number;
  at: number;
  shape?: MouthShape;
}
type MouthShape = "open" | "round" | "wide";

/** A coarse animation cue from the relative peaks of speaker output.
 * It does not identify words or turn sound into a phonetic transcript. */
export function mouthShape(bands: Float32Array, hzPerBin: number): MouthShape {
  if (!Number.isFinite(hzPerBin) || hzPerBin <= 0) return "open";
  let bass = -Infinity, middle = -Infinity, bright = -Infinity;
  for (let i = 1; i < bands.length && i * hzPerBin < 3500; i++) {
    const frequency = i * hzPerBin, value = bands[i];
    if (frequency < 200 || !Number.isFinite(value)) continue;
    if (frequency < 510) bass = Math.max(bass, value);
    else if (frequency < 1120) middle = Math.max(middle, value);
    else if (frequency > 1570) bright = Math.max(bright, value);
  }
  if (bright > Math.max(bass, middle) - 10) return "wide";
  if (middle < bass - 5 && bright < bass - 18) return "round";
  return "open";
}

/** Keep the sum of the resident vowel weights within the original opening. */
export class Articulation {
  private opening = 0;
  private round = 0;
  private wide = 0;

  sample(level: number, shape: MouthShape | undefined, elapsed: number) {
    const dt = Math.min(Math.max(elapsed, 0), 0.05);
    const blend = level > 0 ? 1 - Math.exp(-18 * dt) : 1;
    this.opening += (level - this.opening) * blend;
    this.round += ((shape === "round" ? 0.78 : 0) - this.round) * blend;
    this.wide += ((shape === "wide" ? 0.65 : 0) - this.wide) * blend;
    return { opening: this.opening, round: this.round, wide: this.wide };
  }
}
export function mouthLevel(sample: PlaybackSample, now: number) {
  return Number.isFinite(sample.level) &&
    Number.isFinite(sample.at) &&
    now - sample.at >= 0 &&
    now - sample.at < 300
    ? Math.max(0, Math.min(1, sample.level * 7))
    : 0;
}
const EVENT = "desk:avatar-playback";
const CHANNEL = "desk.avatar.playback.v1";
export function subscribePlayback(receive: (sample: PlaybackSample) => void) {
  let latestLocal = -Infinity;
  const accept = (value: unknown, local = false) => {
    if (!value || typeof value !== "object") return;
    const s = value as PlaybackSample;
    if (
      typeof s.level === "number" &&
      typeof s.at === "number" &&
      Number.isFinite(s.level) &&
      Number.isFinite(s.at)
    ) {
      // The meter and viewer have separate BroadcastChannel instances in
      // this window. Ignore the delayed copy of a sample (including reset).
      if (!local && s.at <= latestLocal) return;
      if (local) latestLocal = s.at;
      const shape = local &&
        (s.shape === "round" || s.shape === "wide" || s.shape === "open") ? s.shape : null;
      receive({ level: s.level, at: s.at, ...(shape ? { shape } : {}) });
    }
  };
  const local = (e: Event) => accept((e as CustomEvent).detail, true);
  window.addEventListener(EVENT, local);
  const channel =
    typeof BroadcastChannel === "undefined"
      ? null
      : new BroadcastChannel(CHANNEL);
  if (channel) channel.onmessage = (e) => accept(e.data);
  return () => {
    window.removeEventListener(EVENT, local);
    channel?.close();
  };
}
/** Only measures scheduled speaker output. Never connects to microphone input. */
export class OutputMeter {
  readonly input: AnalyserNode;
  private values = new Float32Array(1024);
  private spectrum = new Float32Array(512);
  private hzPerBin: number;
  private timer: ReturnType<typeof setInterval> | null = null;
  private channel =
    typeof BroadcastChannel === "undefined"
      ? null
      : new BroadcastChannel(CHANNEL);
  constructor(context: AudioContext) {
    this.input = context.createAnalyser();
    this.input.fftSize = this.values.length;
    this.input.smoothingTimeConstant = 0.32;
    this.hzPerBin = context.sampleRate / this.input.fftSize;
    this.input.connect(context.destination);
  }
  private emit(level: number, shape?: MouthShape) {
    const sample = { level, at: Date.now() };
    // Shape is local to this renderer. Other views still receive only level and time.
    window.dispatchEvent(new CustomEvent(EVENT, { detail: { ...sample, shape } }));
    this.channel?.postMessage(sample);
  }
  start() {
    if (this.timer) return;
    this.timer = setInterval(() => {
      this.input.getFloatTimeDomainData(this.values);
      let sum = 0;
      for (const n of this.values) sum += n * n;
      const level = Math.sqrt(sum / this.values.length);
      if (level < 0.007 || !this.input.getFloatFrequencyData) return this.emit(level);
      this.input.getFloatFrequencyData(this.spectrum);
      this.emit(level, mouthShape(this.spectrum, this.hzPerBin));
    }, 40);
  }
  reset() {
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    this.emit(0);
  }
  close() {
    this.reset();
    this.input.disconnect();
    this.channel?.close();
    this.channel = null;
  }
}
