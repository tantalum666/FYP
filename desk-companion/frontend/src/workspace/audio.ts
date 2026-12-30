import { encodeVoiceImage } from "./vision.ts";
import { microphoneConstraints } from "./media/microphone.ts";
import type { LiveRtc } from "./media/LiveRtc.ts";
import { acknowledgeWake, type TakeWakeInput } from "./media/wakeInput.ts";
import { OutputMeter } from "../companion/output.ts";
import {
  CaptureTimeline,
  PlaybackSchedule,
  renderedAt,
  hasCaptureSpeech,
  type PendingPlaybackMark,
  type TurnMeasurement,
} from "./voice-timing.ts";

const LIVE_UPLOAD_LIMIT = 64000;

export interface VoiceEvent extends Partial<TurnMeasurement> {
  turn_work?: import("./TurnWork").TurnWork;
  history_ids?: [string,string];
  live_flight_checkout?: import("./LiveFlightCheckout").LiveCheckout;
  site_review?: import("./useSiteReview").SiteView;
  hotel_checkout?: import("./HotelSandboxCheckout").HotelCheckout;
  catalog_handle?: import("./RealShopResults").CatalogHandle;
  watch_draft?: import("./PriceWatches").PriceAlertDraft;
  shopping_order?: import("./commercePresentation").SandboxShop;
  message?: string;
  caption_group?: number;
  caption_replace?: boolean;
  start_ms?: number;
  end_ms?: number;
  continuous?: boolean;
  sdp?: string;
  transport?: "webrtc" | "websocket";
  cloud_standby?: boolean;
  activity?: "hotel" | "flight" | "catalog" | "merchant" | "review" | "alerts" | "trip" | "plan";
  personal_plan?: import("./personalPlan").PersonalPlan;
  schedule_options?: import("./personalPlan").ScheduleOptions;
  trip_plan?: import("./TripPlan").TravelPlan;
  video?: boolean;
  request_id?: number;
  input_markers?: boolean;
  playback_timeout_receipt?: boolean;
  server_turn_wait?: boolean;
  mode?: "text" | "voice";
  conversation_id?: string;
  input_kind?: "text";
  reason?: string;
  audio_id?: number;
  after_tool?: boolean;
  tool_round?: number;
  remaining_ms?: number;
  input_end_ms?: number | null;
  captured_input_end_ms?: number | null;
  timeout_ms?: number;
  type: string;
  state?: string;
  code?: string;
  text?: string;
  role?: string;
  audio?: string;
  sample_rate?: number;
  final?: boolean;
  active?: boolean;
  count?: number;
}

export class VoiceAudio {
  private rtc?: LiveRtc;
  private rtcSending = false;
  private rtcBound = false;
  private pendingMarkers: string[] = [];
  private context: AudioContext | null = null;
  private meter: OutputMeter | null = null;
  private stream: MediaStream | null = null;
  private socket: WebSocket | null = null;
  private sources = new Set<AudioBufferSourceNode>();
  private playbackSchedule = new PlaybackSchedule();
  private captureTimeline = new CaptureTimeline();
  private turn: {
    id: number;
    end: number;
    endpoint: string;
    first: boolean;
    playedToolRound: number;
    expectedToolRound: number;
    qualified: boolean;
  } | null = null;
  private marks: PendingPlaybackMark[] = [];
  private markTimer: ReturnType<typeof setInterval> | null = null;
  private turnTimer: ReturnType<typeof setTimeout> | null = null;
  private completedTurnId: number | undefined;
  private ready = false;
  private continuous = false;
  private interruptPending = false;
  private inputMarkers = false;
  private timeoutReceipt = false;
  private serverTurnWait = false;
  private started = false;
  private capture: AudioWorkletNode | null = null;
  private inputNode: MediaStreamAudioSourceNode | null = null;
  private muteNode: GainNode | null = null;
  private connectTimer: ReturnType<typeof setTimeout> | null = null;
  private completedTurn = false;
  private stopped = false;
  private audioSent = false;
  private mode: "text" | "voice" = "voice";
  private captureGeneration = 0;
  private wakeBoundary: number | null = null;
  private wakeCue: "off" | "requested" | "played" = "off";
  private pendingCapture: Array<{ pcm: ArrayBuffer; endAt: number }> = [];
  private pendingCaptureBytes = 0;
  private pendingSpeech = false;
  private startupUpload: { bytes: number; expires: number } | null = null;
  private readyWaiters: Array<{
    resolve: () => void;
    reject: (e: Error) => void;
  }> = [];
  private visionActive = false;
  private visionGeneration = 0;
  private allowVideo?: (approved: boolean) => void;
  private visionStream: MediaStream | null = null;
  private visionVideo: HTMLVideoElement | null = null;
  private visionTimer: ReturnType<typeof setTimeout> | null = null;
  private lastImage = 0;
  private onEvent: (event: VoiceEvent) => void;
  constructor(onEvent: (event: VoiceEvent) => void) {
    this.onEvent = onEvent;
  }
  async start(
    getTicket: () => Promise<string>,
    language: string,
    endpoint: string,
    options: {
      mode?: "text" | "voice";
      conversationId?: string;
      taskId?: string;
      wakeTriggered?: boolean;
      rtc?: LiveRtc;
      cloudStandby?: boolean;
      takeWakeInput?: TakeWakeInput;
    } = {},
  ) {
    if (this.started || this.stopped) return;
    this.started = true;
    this.rtc = options.rtc;
    this.mode = options.mode ?? "voice";
    if (options.wakeTriggered && this.mode === "voice") this.wakeCue = "requested";
    let directTicket: string | undefined;
    try {
      if (this.mode === "voice") {
        const handoff = options.wakeTriggered ? options.takeWakeInput?.() : undefined;
        if (handoff) {
          this.context = handoff.context; this.stream = handoff.stream;
          this.wakeBoundary = handoff.detectedAt;
          this.inputNode = handoff.input; this.capture = handoff.capture; this.muteNode = handoff.mute;
          this.bindCapture();
          directTicket = handoff.voiceTicket;
          // The exact selected greeting can arrive with the authenticated
          // keyword event. This is audio feedback only. Never mark Live ready.
          if (directTicket && handoff.cue) {
            this.receive({ type: "wake_cue", sample_rate: 24000, audio: handoff.cue });
          } else acknowledgeWake(this.context);
        } else await this.prepareCapture(options.wakeTriggered === true);
        if (!this.stopped && this.stream) this.onEvent({ type: "capture_ready" });
      }
      if (this.stopped) return;
      // Permission may take as long as the user needs. Bound network/setup work
      // only after it is granted; cancellation is checked after every await.
      this.clearConnectTimer();
      this.connectTimer = setTimeout(
        () => this.fail("VOICE_CONNECT_TIMEOUT"),
        10000,
      );
      const ticket = directTicket ?? await getTicket();
      if (this.stopped) {
        this.close();
        return;
      }
      const socket = new WebSocket(endpoint);
      this.socket = socket;
      socket.onopen = () => {
        if (!this.stopped && this.socket === socket)
          socket.send(
            JSON.stringify({
              ticket,
              language,
              mode: this.mode,
              conversation_id: options.conversationId,
              task_id: options.taskId,
              prebuffer_ms: 5000,
              ...(this.rtc?.token ? { rtc: this.rtc.token } : {}),
              ...(options.cloudStandby ? { cloud_standby: true } : {}),
              ...(this.wakeCue !== "off"
                ? { wake_triggered: true, wake_cue: true }
                : {}),
            }),
          );
      };
      this.bindCapture();
      socket.onmessage = (raw) => {
        if (this.stopped || this.socket !== socket) return;
        try {
          const event = JSON.parse(raw.data) as VoiceEvent;
          if (
            !event ||
            typeof event !== "object" ||
            typeof event.type !== "string"
          )
            throw new Error("VOICE_INVALID_MESSAGE");
          this.receive(event);
        } catch (error) {
          const code = error instanceof Error ? error.message : "";
          this.fail(
            [
              "AUDIO_CONNECTION_SLOW",
              "VOICE_INVALID_AUDIO",
              "VOICE_OUTPUT_MODE_MISMATCH",
            ].includes(code)
              ? code
              : "VOICE_INVALID_MESSAGE",
          );
        }
      };
      socket.onerror = () => this.fail("VOICE_CONNECTION_FAILED");
      socket.onclose = () => {
        if (this.stopped) return;
        this.close();
        this.onEvent({ type: "closed" });
      };
    } catch (error) {
      if (this.stopped) return;
      this.close();
      throw error;
    }
  }
  private async prepareCapture(afterWake = false) {
    const generation = ++this.captureGeneration;
    const context = this.context ?? new AudioContext();
    this.context = context;
    if (!afterWake) await context.resume();
    if (this.stopped || generation !== this.captureGeneration) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: microphoneConstraints(),
      video: false,
    });
    if (this.stopped || generation !== this.captureGeneration) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    this.stream = stream;
    this.clearConnectTimer();
    this.connectTimer = setTimeout(
      () => this.fail("VOICE_CONNECT_TIMEOUT"),
      10000,
    );
    // A wake event is not a click. Restore the previously authorized capture
    // before resuming Web Audio, so autoplay policy does not strand the handover.
    if (afterWake) await context.resume();
    if (this.stopped || generation !== this.captureGeneration) return;
    await context.audioWorklet.addModule("/audio-capture.js");
    if (this.stopped || generation !== this.captureGeneration) return;
    const capture = new AudioWorkletNode(context, "desk-capture");
    this.capture = capture;
    const input = context.createMediaStreamSource(stream);
    const mute = context.createGain();
    this.inputNode = input;
    this.muteNode = mute;
    mute.gain.value = 0;
    input.connect(capture).connect(mute).connect(context.destination);
    this.bindCapture();
  }
  private bindCapture() {
    const capture = this.capture,
      context = this.context;
    if (!capture || !context) return;
    capture.port.onmessage = (
      event: MessageEvent<
        ArrayBuffer | { pcm: ArrayBuffer; end_context_time: number }
      >,
    ) => {
      if (this.stopped || this.mode !== "voice") return;
      const pcm =
        event.data instanceof ArrayBuffer ? event.data : event.data.pcm;
      if (this.wakeBoundary !== null) {
        // A queued pre-detection worklet event can arrive after switching listeners.
        if (event.data instanceof ArrayBuffer || !Number.isFinite(event.data.end_context_time) ||
            event.data.end_context_time - pcm.byteLength / 32000 < this.wakeBoundary) return;
        this.wakeBoundary = null;
      }
      const endAt =
        performance.now() +
        (event.data instanceof ArrayBuffer
          ? 0
          : (event.data.end_context_time - context.currentTime) * 1000);
      if ((!this.ready && !this.rtcSending) || this.socket?.readyState !== WebSocket.OPEN) {
        this.pendingSpeech ||= hasCaptureSpeech(pcm);
        this.pendingCapture.push({ pcm, endAt });
        this.pendingCaptureBytes += pcm.byteLength;
        // Keep a short silent preroll while the provider warms up. Silence
        // alone must not exhaust the five-second speech buffer before the
        // separate ten-second connection deadline has elapsed.
        if (!this.pendingSpeech) {
          while (
            this.pendingCaptureBytes > 16000 &&
            this.pendingCapture.length > 1
          )
            this.pendingCaptureBytes -=
              this.pendingCapture.shift()!.pcm.byteLength;
        }
        // After the local cue the caller can answer immediately. Keep this
        // post-wake speech up to the existing ten-second connection deadline.
        // The desk still enforces the time since connect plus its original
        // five-second pre-connection allowance and paces provider uploads.
        if (this.pendingCaptureBytes > (this.rtc || this.wakeCue === "played" ? 320000 : 160000)) {
          this.fail("VOICE_CONNECT_TIMEOUT");
          return;
        }
        return;
      }
      this.sendCapture(pcm, endAt);
    };
  }
  private marker(message: string) {
    if (this.rtcSending && !this.rtcBound) {
      if (this.pendingMarkers.length < 100) this.pendingMarkers.push(message);
    } else this.socket?.send(message);
  }
  private sendCapture(pcm: ArrayBuffer, endAt: number, buffered = false) {
    const socket = this.socket;
    if (this.stopped || (!this.ready && !this.rtcSending) || socket?.readyState !== WebSocket.OPEN)
      return;
    const burst = this.wakeCue === "played" ? 480000 : 320000;
    const queued = socket.bufferedAmount;
    if (this.startupUpload &&
        (queued <= LIVE_UPLOAD_LIMIT || performance.now() >= this.startupUpload.expires))
      this.startupUpload = null;
    const limit = buffered ? burst : Math.min(burst, LIVE_UPLOAD_LIMIT + (this.startupUpload?.bytes ?? 0));
    if (queued > limit) {
      this.fail("AUDIO_CONNECTION_SLOW");
      return;
    }
    const boundary = this.captureTimeline.observe(pcm, endAt);
    if (this.inputMarkers && this.captureTimeline.speechStarted)
      this.marker(JSON.stringify({ type: "input_started" }));
    if (!this.turn && this.captureTimeline.voiced && this.turnTimer !== null) {
      clearTimeout(this.turnTimer);
      this.turnTimer = null;
    }
    if (!this.continuous && !this.turn && boundary) {
      const end = this.captureTimeline.endpoint(this.captureTimeline.lastVoiceStreamMs, endAt);
      if (this.turnTimer !== null) clearTimeout(this.turnTimer);
      this.turnTimer = setTimeout(
        () => this.fail("VOICE_TURN_TIMEOUT"),
        Math.max(0, 10000 - (performance.now() - end.at)),
      );
    }
    if (this.rtcSending) {
      try { this.rtc?.push(pcm); }
      catch { this.fail("VOICE_INPUT_BACKLOG"); return; }
    } else {
      let binary = "";
      for (const value of new Uint8Array(pcm))
        binary += String.fromCharCode(value);
      socket.send(JSON.stringify({ type: "audio", audio: btoa(binary) }));
    }
    this.audioSent = true;
    if (boundary)
      this.marker(
        JSON.stringify({
          type: "input_ended",
          input_end_ms: this.captureTimeline.lastVoiceStreamMs,
        }),
      );
  }
  private receive(event: VoiceEvent) {
    if (event.type === "interrupted") this.interruptPending = false;
    if (this.interruptPending && (
      event.type === "audio" || event.type === "turn_complete" ||
      (event.type === "transcript" && event.role === "assistant")
    )) return;
    if (event.type === "vision" && this.rtc) {
      // A delayed acknowledgement must never restart a cancelled share.
      if (event.active && event.request_id === this.visionGeneration)
        this.allowVideo?.(true);
      return;
    }
    if (event.type === "rtc_answer") {
      const rtc = this.rtc;
      const socket = this.socket;
      const activation = performance.now();
      let trackMs: number | undefined;
      if (!rtc || !event.sdp || !this.context || !this.stream || !socket)
        return this.fail("VOICE_RTC_FAILED");
      const fail = () => {
        if (this.rtc === rtc && !this.stopped) this.fail("VOICE_RTC_FAILED");
      };
      void rtc.connect(event.sdp, this.context, this.stream, () => this.pendingSpeech, () => {
        if (this.stopped || this.rtc !== rtc || socket.readyState !== WebSocket.OPEN) return;
        this.inputMarkers = this.continuous = this.rtcSending = true;
        trackMs = Math.round(performance.now() - activation);
        this.flushCapture();
        this.onEvent({ type: "rtc_media" });
      }, id => {
        if (this.stopped || this.rtc !== rtc || socket.readyState !== WebSocket.OPEN) return;
        socket.send(JSON.stringify({ type: "rtc_started", id, track_ms: trackMs }));
        this.rtcBound = true;
        for (const item of this.pendingMarkers.splice(0)) socket.send(item);
      }, fail).catch(fail);
      return;
    }
    if (event.type === "wake_cue") {
      if (this.wakeCue === "requested" && !this.ready && this.mode === "voice"
        && typeof event.audio === "string" && event.audio.length <= 128000 && event.sample_rate === 24000) {
        this.wakeCue = "played";
        this.play(event.audio, event.sample_rate, event);
      }
      return;
    }
    if (event.type === "ready") {
      if (event.transport !== "webrtc" && this.rtc) {
        this.rtc.close();
        this.rtc = undefined;
      }
      if ((event.transport === "webrtc") !== this.rtcSending)
        return this.fail("VOICE_RTC_FAILED");
      this.continuous = event.continuous === true;
      this.inputMarkers = event.input_markers === true;
      this.timeoutReceipt = event.playback_timeout_receipt === true;
      this.serverTurnWait = this.continuous && event.server_turn_wait === true;
      if (event.mode) this.mode = event.mode;
      this.ready = true;
      this.clearConnectTimer();
      const before = this.socket?.bufferedAmount ?? 0;
      this.flushCapture();
      if (this.stopped) return;
      // A worklet callback can run before the socket drains the ready burst.
      // Exempt only bytes just queued here, for at most one second. New audio
      // still has its normal limit and the total cannot exceed the burst cap.
      const added = (this.socket?.bufferedAmount ?? 0) - before;
      this.startupUpload = added > LIVE_UPLOAD_LIMIT
        ? { bytes: added, expires: performance.now() + 1000 }
        : null;
      this.readyWaiters.splice(0).forEach((waiter) => waiter.resolve());
    }
    if (event.type === "interrupted") {
      this.clearPlayback();
      this.clearTurn();
    }
    if (event.type === "turn_listening" && event.reason === "speech_resumed" &&
        this.serverTurnWait && this.turn?.id === event.turn_id) {
      this.clearTurn();
    }
    if (event.type === "turn_waiting" && Number.isSafeInteger(event.turn_id)) {
      if (this.turn?.id !== event.turn_id) {
        if (!this.continuous) this.clearPlayback();
        this.clearTurn();
        const end =
          event.input_kind === "text"
            ? { at: performance.now(), source: "text_submit" }
            : this.captureTimeline.endpoint(
                this.serverTurnWait ? event.captured_input_end_ms ?? event.input_end_ms : event.input_end_ms,
                performance.now(),
              );
        this.turn = {
          id: event.turn_id!,
          end: end.at,
          endpoint: end.source,
          first: false,
          playedToolRound: 0,
          expectedToolRound: 0,
          qualified: false,
        };
        // A suspended output context cannot turn an enqueued packet into a reply.
        if (!this.serverTurnWait) {
          this.turnTimer = setTimeout(
            () => this.fail("VOICE_TURN_TIMEOUT"),
            Math.max(0, 10000 - (performance.now() - end.at)),
          );
        }
      }
    }
    if (event.type === "turn_work_wait") {
      if (!this.turn || event.turn_id !== this.turn.id || !Number.isSafeInteger(event.tool_round) ||
          event.tool_round! < this.turn.expectedToolRound || !Number.isFinite(event.remaining_ms)) return;
      const turn = this.turn;
      // A duplicate result cannot revoke playback already measured for this revision.
      if (event.tool_round! > turn.expectedToolRound || !turn.qualified) {
        turn.expectedToolRound = event.tool_round!;
        turn.qualified = false;
        if (this.turnTimer !== null) clearTimeout(this.turnTimer);
        if (!this.serverTurnWait)
          this.turnTimer = setTimeout(() => this.fail("VOICE_TURN_TIMEOUT"),
            Math.max(0, Math.min(30000, event.remaining_ms!)));
      }
    }
    if (event.type === "audio") {
      if (this.mode === "text") throw new Error("VOICE_OUTPUT_MODE_MISMATCH");
      if (typeof event.audio !== "string")
        throw new Error("VOICE_INVALID_AUDIO");
      if (event.turn_id !== undefined && event.turn_id !== this.turn?.id)
        return;
      this.play(event.audio, event.sample_rate ?? 24000, event);
    }
    if (event.type === "turn_review" && event.turn_id === this.turn?.id) {
      // An actual review card is a response requiring the owner's next action.
      // It is not evidence that the email was sent or that speech has played.
      if (this.turnTimer !== null) clearTimeout(this.turnTimer);
      this.turnTimer = null;
    }
    // Provider completion can arrive seconds before the queued audio ends.
    if (event.type === "turn_complete") {
      if (event.turn_id !== undefined && event.turn_id !== this.turn?.id)
        return;
      if (event.mode === "text" || this.mode === "text") {
        this.clearTurn();
        this.onEvent(event);
        return;
      }
      this.completedTurnId = event.turn_id;
      this.completedTurn = true;
      this.finishPlayback();
      return;
    }
    if (
      event.type === "state" &&
      event.state === "listening" &&
      this.sources.size
    )
      return;
    if (
      event.type === "turn_timing" &&
      this.turn &&
      event.turn_id === this.turn.id
    ) {
      // Backend decides whether a post-tool frame is required for this turn.
      if (event.response_started &&
          (event.tool_rounds === undefined || event.tool_rounds >= this.turn.expectedToolRound)) {
        this.turn.qualified = true;
        // Pre-tool filler audio does not clear either deadline.
        if (this.turnTimer !== null) clearTimeout(this.turnTimer);
        this.turnTimer = null;
        if (!this.sources.size && this.completedTurnId === this.turn.id)
          this.clearTurn();
      }
    }
    this.onEvent(event);
    if (event.type === "error" || event.type === "ended") this.close();
  }
  private flushCapture() {
    const pending = this.pendingCapture;
    this.pendingCapture = [];
    this.pendingCaptureBytes = 0;
    this.pendingSpeech = false;
    for (const frame of pending)
      this.sendCapture(frame.pcm, frame.endAt, true);
  }
  private waitReady() {
    if (this.stopped)
      return Promise.reject(new Error("VOICE_CONNECTION_FAILED"));
    if (this.ready) return Promise.resolve();
    return new Promise<void>((resolve, reject) =>
      this.readyWaiters.push({ resolve, reject }),
    );
  }
  async sendText(text: string) {
    await this.waitReady();
    if (
      !text.trim() ||
      text.length > 3000 ||
      this.socket?.readyState !== WebSocket.OPEN
    )
      throw new Error("INVALID_TEXT");
    this.socket.send(JSON.stringify({ type: "text", text }));
    this.audioSent = true; // An explicit input also admits opt-in image sharing.
  }
  refreshContext() {
    if (this.ready && this.socket?.readyState === WebSocket.OPEN)
      this.socket.send(JSON.stringify({ type: "context_refresh" }));
  }
  async setMode(mode: "text" | "voice") {
    await this.waitReady();
    if (this.mode === mode) return;
    this.ready = false;
    this.clearPlayback();
    this.clearTurn();
    this.mode = mode;
    if (mode === "text") this.stopCapture();
    else {
      try {
        await this.prepareCapture();
      } catch (error) {
        this.stopCapture();
        this.mode = "text";
        this.ready = true;
        throw error;
      }
    }
    if (this.stopped) return;
    this.clearConnectTimer();
    this.connectTimer = setTimeout(
      () => this.fail("VOICE_CONNECT_TIMEOUT"),
      10000,
    );
    this.socket?.send(JSON.stringify({ type: "mode", mode }));
    await this.waitReady();
  }
  private stopCapture() {
    this.wakeBoundary = null;
    this.startupUpload = null;
    this.captureGeneration++;
    this.pendingCapture = [];
    this.pendingCaptureBytes = 0;
    this.pendingSpeech = false;
    this.inputNode?.disconnect();
    this.muteNode?.disconnect();
    this.inputNode = null;
    this.muteNode = null;
    if (this.capture) {
      this.capture.port.onmessage = null;
      this.capture.port.close();
      this.capture.disconnect();
      this.capture = null;
    }
    this.stream?.getTracks().forEach((track) => track.stop());
    this.stream = null;
  }
  private clearConnectTimer() {
    if (this.connectTimer !== null) clearTimeout(this.connectTimer);
    this.connectTimer = null;
  }
  private fail(code: string) {
    if (this.stopped) return;
    if (this.timeoutReceipt && code === "VOICE_TURN_TIMEOUT" && this.socket?.readyState === WebSocket.OPEN) {
      // Give the desk a content-free reason before closing the transport.
      this.socket.send(JSON.stringify({ type: "playback_timeout", turn_id: this.turn?.id }));
    }
    this.close();
    this.onEvent({ type: "error", code });
  }
  private finishPlayback() {
    if (this.stopped || !this.completedTurn || this.sources.size) return;
    this.completedTurn = false;
    this.playbackSchedule.reset();
    if (this.socket?.readyState === WebSocket.OPEN)
      this.socket.send(
        JSON.stringify({
          type: "playback_ended",
          turn_id: this.completedTurnId,
        }),
      );
    this.onEvent({ type: "turn_complete", turn_id: this.completedTurnId });
    if (this.turn?.qualified) this.clearTurn();
  }
  private play(encoded: string, rate: number, event: VoiceEvent) {
    const context = this.context;
    if (!context) return;
    if (encoded.length > 640000) throw new Error("VOICE_INVALID_AUDIO");
    const raw = atob(encoded),
      bytes = Uint8Array.from(raw, (c) => c.charCodeAt(0));
    const pcm = new DataView(bytes.buffer),
      length = bytes.length / 2;
    if (rate !== 24000 || !length || bytes.length % 2 || length > 240000)
      throw new Error("VOICE_INVALID_AUDIO");
    const buffer = context.createBuffer(1, length, rate),
      values = buffer.getChannelData(0);
    let firstSound = -1;
    for (let i = 0; i < length; i++) {
      values[i] = pcm.getInt16(i * 2, true) / 32768;
      if (firstSound < 0 && Math.abs(values[i]) >= 0.001) firstSound = i;
    }
    // Realtime providers can generate an ordinary calendar answer much faster
    // than it plays. Bound queued PCM to 30 seconds (about 2.9 MB float32),
    // including the incoming chunk, without cutting off an eight-second reply.
    const scheduled = this.playbackSchedule.reserve(
      context.currentTime,
      buffer.duration,
      event.type === "wake_cue",
    );
    const source = context.createBufferSource();
    source.buffer = buffer;
    this.meter ??= new OutputMeter(context);
    source.connect(this.meter.input);
    this.meter.start();
    this.sources.add(source);
    source.onended = () => {
      this.sources.delete(source);
      if (!this.sources.size) this.meter?.reset();
      this.finishPlayback();
    };
    source.start(scheduled);
    if (
      firstSound >= 0 &&
      event.turn_id !== undefined &&
      event.audio_id !== undefined
    ) {
      this.marks.push({
        turn: event.turn_id,
        audio: event.audio_id,
        at: scheduled + firstSound / rate,
        toolRound: event.after_tool ? event.tool_round ?? 1 : 0,
      });
      this.markTimer ??= setInterval(() => this.measurePlayback(), 20);
    }
  }
  private measurePlayback() {
    const context = this.context,
      turn = this.turn;
    if (!context || !turn) return;
    const pending: PendingPlaybackMark[] = [];
    for (const mark of this.marks) {
      if (mark.turn !== turn.id) continue;
      const stamp = renderedAt(context, mark.at, performance.now());
      if (!stamp) {
        pending.push(mark);
        continue;
      }
      const elapsed = stamp.at - turn.end;
      if (elapsed < 0) continue; // Clock disagreement is not a zero-ms response.
      if (turn.first && mark.toolRound <= turn.playedToolRound) continue;
      turn.first = true;
      turn.playedToolRound = Math.max(turn.playedToolRound, mark.toolRound);
      if (this.socket?.readyState === WebSocket.OPEN)
        this.socket.send(
          JSON.stringify({
            type: "playback_started",
            turn_id: turn.id,
            audio_id: mark.audio,
            elapsed_ms: elapsed,
            timing_source: stamp.source,
            endpoint_source: turn.endpoint,
          }),
        );
    }
    if (
      !this.sources.size &&
      this.completedTurnId === turn.id &&
      this.socket?.readyState === WebSocket.OPEN
    )
      this.socket.send(
        JSON.stringify({ type: "playback_ended", turn_id: turn.id }),
      );
    this.marks = pending;
    if (!pending.length && this.markTimer !== null) {
      clearInterval(this.markTimer);
      this.markTimer = null;
    }
  }
  private clearTurn() {
    if (this.turnTimer !== null) clearTimeout(this.turnTimer);
    if (this.markTimer !== null) clearInterval(this.markTimer);
    this.turnTimer = null;
    this.markTimer = null;
    this.marks = [];
    this.turn = null;
  }
  interrupt(keepListening = false) {
    this.clearPlayback();
    this.clearTurn();
    if (this.socket?.readyState === WebSocket.OPEN && !this.interruptPending) {
      this.interruptPending = keepListening && this.continuous;
      this.socket.send(JSON.stringify({ type: "interrupt",
        ...(this.interruptPending ? { continue_listening: true } : {}) }));
    }
  }
  private visionReady() {
    return (
      !this.stopped &&
      this.ready &&
      this.audioSent &&
      this.socket?.readyState === WebSocket.OPEN
    );
  }
  private sendImage(image: string) {
    if (!this.visionReady() || !this.socket)
      throw new Error("VOICE_VISION_NOT_READY");
    if (performance.now() - this.lastImage < 1000 && this.lastImage !== 0)
      throw new Error("VOICE_IMAGE_RATE_LIMIT");
    if (this.socket.bufferedAmount > 64000)
      throw new Error("AUDIO_CONNECTION_SLOW");
    if (!this.visionActive) {
      this.socket.send(JSON.stringify({ type: "vision_start" }));
      this.visionActive = true;
    }
    this.socket.send(JSON.stringify({ type: "image", image }));
    this.lastImage = performance.now();
  }
  shareCameraFrame(video: HTMLVideoElement) {
    if (!this.visionReady() || video.readyState < 2)
      throw new Error("VOICE_VISION_NOT_READY");
    this.stopVision();
    try {
      this.sendImage(
        encodeVoiceImage(video, video.videoWidth, video.videoHeight),
      );
    } finally {
      this.stopVision();
    }
  }
  async shareImage(file: File) {
    if (!this.visionReady()) throw new Error("VOICE_VISION_NOT_READY");
    if (
      !/^image\/(jpeg|png|webp)$/.test(file.type) ||
      file.size > 4 * 1024 * 1024
    )
      throw new Error("INVALID_VOICE_IMAGE");
    this.stopVision();
    const generation = this.visionGeneration;
    const image = await createImageBitmap(file);
    try {
      if (generation !== this.visionGeneration || !this.visionReady()) return;
      this.sendImage(encodeVoiceImage(image, image.width, image.height));
      // A still image is sent once. Previously sent content stays in session context.
      this.stopVision();
    } finally {
      image.close();
    }
  }
  async shareScreen() {
    if (!this.visionReady() || !navigator.mediaDevices?.getDisplayMedia)
      throw new Error("VOICE_VISION_NOT_READY");
    this.stopVision();
    const generation = this.visionGeneration;
    const stream = await navigator.mediaDevices.getDisplayMedia({
      video: { frameRate: { ideal: 1, max: 1 } },
      audio: false,
    });
    if (generation !== this.visionGeneration || !this.visionReady()) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    this.visionStream = stream;
    const video = document.createElement("video");
    this.visionVideo = video;
    video.muted = true;
    video.playsInline = true;
    video.srcObject = stream;
    try {
      await video.play();
    } catch (error) {
      this.stopVision();
      throw error;
    }
    if (generation !== this.visionGeneration || !this.visionReady()) {
      this.stopVision();
      return;
    }
    for (const track of stream.getTracks())
      track.onended = () => this.stopVision();
    this.onEvent({ type: "vision", active: true });
    const frame = () => {
      if (generation !== this.visionGeneration || !this.visionReady()) return;
      if (video.readyState >= 2 && video.videoWidth && video.videoHeight) {
        try {
          this.sendImage(
            encodeVoiceImage(video, video.videoWidth, video.videoHeight),
          );
        } catch (error) {
          if (
            !(error instanceof Error) ||
            error.message !== "VOICE_IMAGE_RATE_LIMIT"
          ) {
            this.onEvent({
              type: "vision_error",
              code:
                error instanceof Error
                  ? error.message
                  : "VOICE_IMAGE_UNAVAILABLE",
            });
            this.stopVision();
            return;
          }
        }
      }
      this.visionTimer = setTimeout(frame, 1000);
    };
    frame();
  }
  async shareLiveVideo(stream: MediaStream) {
    const rtc = this.rtc;
    const track = stream.getVideoTracks()[0];
    if (!rtc?.video || !this.ready || this.stopped || this.visionActive ||
        this.socket?.readyState !== WebSocket.OPEN || track?.readyState !== "live" || document.hidden)
      throw new Error("VOICE_VISION_NOT_READY");
    const generation = ++this.visionGeneration;
    this.visionStream = stream;
    this.visionActive = true;
    track.onended = () => { if (this.visionStream === stream) this.stopVision(); };
    try {
      // Wait for the desk to restrict writes before sending even one frame.
      await new Promise<void>((resolve, reject) => {
        const expired = setTimeout(() => this.allowVideo?.(false), 4000);
        this.allowVideo = (approved) => {
          clearTimeout(expired);
          this.allowVideo = undefined;
          if (approved) resolve();
          else reject(new Error("VOICE_VISION_NOT_READY"));
        };
        this.socket!.send(JSON.stringify({ type: "vision_start", request_id: generation }));
      });
      if (generation !== this.visionGeneration || this.stopped || document.hidden ||
          track.readyState !== "live") throw new Error("VOICE_VISION_NOT_READY");
      await rtc.publish(track);
      if (generation !== this.visionGeneration || this.stopped || document.hidden)
        throw new Error("VOICE_VISION_NOT_READY");
      this.onEvent({ type: "vision", active: true });
    } catch (error) {
      if (generation === this.visionGeneration) this.stopVision();
      throw error;
    }
  }
  stopVision() {
    this.visionGeneration++;
    this.allowVideo?.(false);
    if (this.visionTimer) clearTimeout(this.visionTimer);
    this.visionTimer = null;
    this.visionStream?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    this.visionStream = null;
    if (this.rtc && this.visionActive) void this.rtc.publish(null).catch(() => {});
    if (this.visionVideo) {
      this.visionVideo.pause();
      this.visionVideo.srcObject = null;
      this.visionVideo = null;
    }
    if (this.visionActive && this.socket?.readyState === WebSocket.OPEN)
      this.socket.send(JSON.stringify({ type: "vision_stop" }));
    this.visionActive = false;
    this.onEvent({ type: "vision", active: false });
  }
  private clearPlayback() {
    this.completedTurn = false;
    this.completedTurnId = undefined;
    this.meter?.reset();
    for (const source of this.sources) {
      source.onended = null;
      try {
        source.stop();
      } catch {
        /* already ended */
      }
    }
    this.sources.clear();
    this.playbackSchedule.reset();
  }
  close() {
    this.stopped = true;
    this.ready = false;
    this.clearConnectTimer();
    this.clearTurn();
    this.readyWaiters
      .splice(0)
      .forEach((waiter) => waiter.reject(new Error("VOICE_CONNECTION_FAILED")));
    this.stopCapture();
    this.stopVision();
    this.rtc?.close();
    this.rtc = undefined;
    this.rtcSending = false;
    this.rtcBound = false;
    this.pendingMarkers = [];
    this.clearPlayback();
    if (this.socket) {
      const socket = this.socket;
      if (
        socket.readyState === WebSocket.OPEN &&
        this.continuous &&
        this.playbackSchedule.packets > 0
      )
        socket.send(
          JSON.stringify({
            type: "playback_report",
            ...this.playbackSchedule.report(),
          }),
        );
      this.socket = null;
      socket.onopen = null;
      socket.onmessage = null;
      socket.onerror = null;
      socket.onclose = null;
      socket.close();
    }
    this.meter?.close();
    this.meter = null;
    if (this.context) {
      void this.context.close().catch(() => {});
      this.context = null;
    }
  }
}
