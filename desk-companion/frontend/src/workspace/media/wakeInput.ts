/** A running, already-authorized Web Audio capture graph, owned by exactly one listener. */
export interface WakeInput {
  context: AudioContext;
  detectedAt: number;
  stream: MediaStream;
  capture: AudioWorkletNode;
  input: MediaStreamAudioSourceNode;
  mute: GainNode;
  voiceTicket?: string;
  cue?: string;
}
export type TakeWakeInput = () => WakeInput | undefined;

/** Short local acknowledgement on the already-unlocked output. No synthetic microphone input. */
export function acknowledgeWake(context: AudioContext) {
  if (context.state !== "running") return;
  const tone = context.createOscillator();
  const gain = context.createGain();
  const start = context.currentTime;
  tone.frequency.setValueAtTime(540, start);
  tone.frequency.exponentialRampToValueAtTime(740, start + 0.1);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(0.045, start + 0.018);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.13);
  tone.connect(gain).connect(context.destination);
  tone.onended = () => {
    tone.disconnect();
    gain.disconnect();
  };
  tone.start(start);
  tone.stop(start + 0.14);
}
