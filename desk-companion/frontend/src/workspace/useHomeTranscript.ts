import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import { request } from "../api";
import type { ConversationTurn } from "./conversationTranscript";

type Snapshot = {
  enabled: boolean;
  generation: number;
  live_id: string | null;
  older_cursor?: string | null;
  turns: ConversationTurn[];
};

/** Only the authenticated desk retains history. A late response cannot restore hidden text. */
export function useHomeTranscript(
  enabled: boolean,
  generation: number | undefined,
  liveId: RefObject<string | undefined>,
) {
  const [saved, setSaved] = useState<ConversationTurn[]>([]);
  const [login, setLogin] = useState(0);
  const [failed, setFailed] = useState(false);
  const [older, setOlder] = useState<string | null>(null);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const requestVersion = useRef(0);
  const inFlight = useRef(false);
  const clear = useCallback(() => {
    requestVersion.current++;
    inFlight.current = false;
    setSaved([]);
    setOlder(null);
    setFailed(false);
    setLoadingOlder(false);
  }, []);
  useEffect(() => {
    const reset = () => {
      clear();
      setLogin((n) => n + 1);
    };
    window.addEventListener("desk:session", reset);
    return () => window.removeEventListener("desk:session", reset);
  }, [clear]);
  const load = useCallback(
    async (before?: string) => {
      if (!enabled || generation === undefined || inFlight.current) return;
      const token = requestVersion.current;
      inFlight.current = true;
      if (before) setLoadingOlder(true);
      try {
        const snapshot = await request<Snapshot>(
          "/assistant/continuity" +
            (before ? "?before=" + encodeURIComponent(before) : ""),
        );
        if (
          requestVersion.current !== token ||
          !snapshot.enabled ||
          snapshot.generation !== generation
        )
          return;
        setSaved((old) =>
          before ? withSavedTurns(snapshot.turns, old) : snapshot.turns,
        );
        setOlder(snapshot.older_cursor ?? null);
        setFailed(false);
        if (!before && !liveId.current && snapshot.live_id)
          liveId.current = snapshot.live_id;
      } catch {
        if (requestVersion.current === token) setFailed(true);
      } finally {
        if (requestVersion.current === token) {
          inFlight.current = false;
          setLoadingOlder(false);
        }
      }
    },
    [enabled, generation, liveId],
  );
  useEffect(() => {
    clear();
    void load();
    return () => {
      requestVersion.current++;
      inFlight.current = false;
    };
  }, [clear, load, login]);
  const remember = useCallback(
    (rows: ConversationTurn[]) => {
      if (enabled) setSaved((old) => withSavedTurns(old, rows));
    },
    [enabled],
  );
  return {
    saved: enabled ? saved : [],
    remember,
    failed: enabled && failed,
    retry: () => void load(older ?? undefined),
    older: enabled && !!older,
    loadingOlder,
    loadOlder: () => {
      if (older) void load(older);
    },
  };
}

export function withSavedTurns(
  saved: ConversationTurn[],
  current: ConversationTurn[],
) {
  const live = new Set(current.map((turn) => turn.historyId ?? turn.id));
  return [
    ...saved.filter((turn) => !live.has(turn.historyId ?? turn.id)),
    ...current,
  ];
}
