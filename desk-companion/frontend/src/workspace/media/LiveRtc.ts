/** The peer carries outbound media. Alice plays the authenticated, checked
 * sideband audio only. Never wire the unfiltered remote track to a speaker. */
export interface RtcTicket {
  token: string;
  expires_in: number;
  video: boolean;
}

export class LiveRtc {
  private pc = new RTCPeerConnection({ iceServers: [] });
  private audio = this.pc.addTransceiver("audio", { direction: "sendrecv" });
  private camera?: RTCRtpTransceiver;
  private events = this.pc.createDataChannel("oai-events", {
    negotiated: true,
    id: 4,
  });
  private stopped = false;
  private started = false;
  private expiry = 0;
  private key = "";
  private output?: MediaStreamAudioDestinationNode;
  private next = 0;
  private quiet = 0;
  private timer?: ReturnType<typeof setTimeout>;
  private direct = false;
  private identified = false;
  video = false;

  constructor() {
    const codecs = RTCRtpSender.getCapabilities?.("video")?.codecs;
    if (codecs?.some((codec) => codec.mimeType.toLowerCase() === "video/h264"))
      this.camera = this.pc.addTransceiver("video", { direction: "sendonly" });
    this.pc.ontrack = (event) => {
      event.track.enabled = false;
    };
  }

  get token() {
    return !this.stopped && this.expiry > Date.now() ? this.key : "";
  }

  async prepare(request: (sdp: string) => Promise<RtcTicket>) {
    await this.pc.setLocalDescription(await this.pc.createOffer());
    if (this.pc.iceGatheringState !== "complete")
      await new Promise<void>((resolve, reject) => {
        const deadline = setTimeout(
          () => reject(new Error("ICE_TIMEOUT")),
          4000,
        );
        this.pc.onicegatheringstatechange = () => {
          if (this.pc.iceGatheringState !== "complete") return;
          clearTimeout(deadline);
          this.pc.onicegatheringstatechange = null;
          resolve();
        };
      });
    const sdp = this.pc.localDescription?.sdp;
    if (this.stopped || !sdp) return;
    const ticket = await request(sdp);
    if (this.stopped) return;
    this.key = ticket.token;
    this.expiry = Date.now() + ticket.expires_in * 1000;
    this.video = Boolean(this.camera && ticket.video);
    // There is no SDP answer, remote connection, microphone or camera yet.
  }

  async connect(
    answer: string,
    context: AudioContext,
    mic: MediaStream,
    bufferedSpeech: () => boolean,
    transmitting: () => void,
    identify: (sessionId: string) => void,
    fail: () => void,
  ) {
    if (this.stopped || this.started) throw new Error("VOICE_RTC_FAILED");
    this.started = true;
    const broken = () => {
      if (!this.stopped) fail();
    };
    let sending: Promise<void> | undefined;
    const enable = () =>
      (sending ??= (async () => {
        if (this.stopped) return;
        // RTP can be ready before the data channel. Do not hold the speaker's
        // first sentence while waiting for the desk's private tool channel.
        this.direct = !bufferedSpeech();
        if (!this.direct) this.output = context.createMediaStreamDestination();
        const track = (this.output?.stream ?? mic).getAudioTracks()[0];
        if (!track || track.readyState !== "live") throw new Error();
        await this.audio.sender.replaceTrack(track);
        if (!this.stopped) transmitting();
      })());
    this.pc.onconnectionstatechange = () => {
      if (this.pc.connectionState === "failed") broken();
      if (this.pc.connectionState === "connected") void enable().catch(broken);
    };
    this.events.onclose = broken;
    this.events.onerror = broken;
    let received = false;
    this.events.onmessage = async (e) => {
      try {
        const event = JSON.parse(e.data);
        if (event.type === "session.closed" || event.type === "error") {
          if (this.stopped) this.dispose();
          else broken();
          return;
        }
        if (this.stopped || event.type !== "session.started" || received)
          return;
        received = true;
        if (!event.session?.id || event.session.model !== "gpt-live-1.2")
          throw new Error("VOICE_MODEL_MISMATCH");
        await enable();
        if (!this.stopped) {
          identify(event.session.id);
          this.identified = true;
        }
      } catch {
        broken();
      }
    };
    await this.pc.setRemoteDescription({ type: "answer", sdp: answer });
  }

  /** In an early-start turn preserve the captured PCM timeline. Skip only
   * sustained, near-digital silence when behind, as in LiveAudioInput. */
  push(frame: ArrayBuffer) {
    const out = this.output;
    if (this.stopped || this.direct || !out) return;
    const ctx = out.context;
    const pcm = new Int16Array(frame);
    let energy = 0,
      peak = 0;
    for (const x of pcm) {
      energy += x * x;
      peak = Math.max(peak, Math.abs(x));
    }
    this.quiet =
      peak <= 384 && energy <= pcm.length * 4096 ? this.quiet + pcm.length : 0;
    if (this.quiet > 9600 && this.next - ctx.currentTime > 0.16) return;
    if (this.next - ctx.currentTime > 12)
      throw new Error("VOICE_INPUT_BACKLOG");
    const buf = ctx.createBuffer(1, pcm.length, 16000);
    const samples = buf.getChannelData(0);
    for (let i = 0; i < samples.length; i++) samples[i] = pcm[i] / 32768;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(out);
    src.onended = () => src.disconnect();
    const at = Math.max(this.next, ctx.currentTime + 0.025);
    src.start(at);
    this.next = at + buf.duration;
  }

  async publish(track: MediaStreamTrack | null) {
    if (!this.started || !this.video || !this.camera || this.stopped)
      throw new Error("VOICE_VISION_NOT_READY");
    await this.camera.sender.replaceTrack(track);
    if (this.stopped) throw new Error("VOICE_VISION_NOT_READY");
  }

  private dispose() {
    clearTimeout(this.timer);
    this.pc.onicegatheringstatechange = null;
    this.pc.onconnectionstatechange = null;
    this.events.onclose = this.events.onmessage = this.events.onerror = null;
    this.pc.close();
  }

  close() {
    if (this.stopped) return;
    this.stopped = true;
    this.key = "";
    this.output?.stream.getTracks().forEach((t) => t.stop());
    this.audio.sender.track?.stop();
    this.camera?.sender.track?.stop();
    if (!this.started || this.events.readyState !== "open")
      return this.dispose();
    // Before a session ID reaches the desk only this peer can close it.
    if (!this.identified) {
      try {
        this.events.send(JSON.stringify({ type: "session.close" }));
      } catch {
        this.dispose();
        return;
      }
    }
    // Keep the control transport for session.closed after capture has
    // stopped. The desk independently drains the authoritative receipt.
    this.timer = setTimeout(() => this.dispose(), 12000);
  }
}
