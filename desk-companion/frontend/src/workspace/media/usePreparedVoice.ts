import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, request } from "../../api";
import { LiveRtc, type RtcTicket } from "./LiveRtc";

/** One tab, one idle, unactivated peer. Taking it transfers ownership to VoiceAudio. */
export function usePreparedVoice(
  enabled: boolean,
  language: string,
  revision?: string,
) {
  const waiting = useRef<LiveRtc | null>(null);
  const [prepared, setPrepared] = useState(false);
  useEffect(() => {
    if (
      !enabled ||
      typeof RTCPeerConnection === "undefined" ||
      typeof RTCRtpSender === "undefined"
    )
      return;
    let cancelled = false;
    let attempts = 0;
    let renew: ReturnType<typeof setTimeout> | undefined;
    const prepare = async () => {
      if (
        cancelled ||
        waiting.current ||
        document.visibilityState !== "visible"
      )
        return;
      let peer: LiveRtc | undefined;
      try {
        peer = new LiveRtc();
        waiting.current = peer;
        let lifetime = 0;
        await peer.prepare(async (sdp) => {
          const t = await request<RtcTicket>("/voice/webrtc", {
            method: "POST",
            body: JSON.stringify({ language, sdp }),
          });
          lifetime = t.expires_in;
          return t;
        });
        if (waiting.current !== peer || cancelled) return;
        if (!peer.token) throw new Error("VOICE_PREPARE_FAILED");
        attempts = 0;
        setPrepared(true);
        const saved = peer;
        renew = setTimeout(
          () => {
            if (waiting.current !== saved) return;
            waiting.current = null;
            setPrepared(false);
            saved.close();
            void prepare();
          },
          Math.max(10, lifetime - 10) * 1000,
        );
      } catch (error) {
        peer?.close();
        if (cancelled || !peer || waiting.current !== peer) return;
        waiting.current = null;
        // Failure before activation leaves the original voice path available.
        if (
          error instanceof ApiError &&
          [401, 403, 422, 429].includes(error.status)
        )
          return;
        if (attempts < 2) {
          renew = setTimeout(() => void prepare(), attempts++ ? 30000 : 5000);
        }
      }
    };
    const visible = () => {
      if (!document.hidden) void prepare();
    };
    const release = () => {
      clearTimeout(renew);
      setPrepared(false);
      waiting.current?.close();
      waiting.current = null;
    };
    void prepare();
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("pagehide", release);
    window.addEventListener("pageshow", visible);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("pagehide", release);
      window.removeEventListener("pageshow", visible);
      release();
    };
  }, [enabled, language, revision]);
  const takePreparedVoice = useCallback(() => {
    const peer = waiting.current;
    waiting.current = null;
    setPrepared(false);
    if (peer?.token) return peer;
    peer?.close();
    return undefined;
  }, []);
  return { takePreparedVoice, prepared: enabled && prepared };
}
