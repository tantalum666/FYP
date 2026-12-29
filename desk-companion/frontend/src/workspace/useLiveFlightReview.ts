import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import {
  getFlightCheckout,
  selectFlightSource,
  type LiveCheckout,
} from "./LiveFlightCheckout";
import type { ConversationTurn, ReplyAnchor } from "./conversationTranscript";

type Review = { chat: string; task?: string; view: LiveCheckout; anchor?: ReplyAnchor };
const markerKey = "desk-owner-flight-review";

export function useLiveFlightReview(
  chat: RefObject<string | undefined>,
  task: string | undefined,
  owner: boolean | undefined,
  visible: boolean,
  available: boolean,
  saved?: ConversationTurn,
) {
  const [current, setCurrent] = useState<Review | null>(null);
  const epoch = useRef(0);
  const received = useRef(0);
  const clear = useCallback(() => {
    epoch.current++;
    setCurrent(null);
    sessionStorage.removeItem(markerKey);
  }, []);
  const receive = useCallback(
    (conversation: string, view: LiveCheckout, anchor?: ReplyAnchor) => {
      received.current++;
      setCurrent({ chat: conversation, task, view, anchor });
    },
    [task],
  );
  useEffect(() => {
    if (!owner || !visible || !available || !current || current.chat !== chat.current || current.task !== task)
      return;
    const { id } = current.view;
    if (id) sessionStorage.setItem(markerKey, JSON.stringify({
      chat: current.chat, task, id, anchor: current.anchor,
    }));
    else sessionStorage.removeItem(markerKey);
  }, [owner, visible, available, current, chat, task]);
  const linkHistory = useCallback((id: string, historyId: string) => {
    setCurrent(prior => prior?.anchor?.id === id
      ? { ...prior, anchor: { ...prior.anchor, historyId } } : prior);
  }, []);
  useEffect(() => {
    window.addEventListener("desk:session", clear);
    window.addEventListener("desk:auth-required", clear);
    if (owner !== undefined && (!owner || !visible)) clear();
    if (owner && visible && available) {
      const generation = epoch.current;
      const alreadyReceived = received.current;
      try {
        const marker = JSON.parse(sessionStorage.getItem(markerKey) ?? "null") ??
          (!task && saved?.flightReview && saved.at && !alreadyReceived
            ? { ...saved.flightReview, anchor: { id: saved.id, at: saved.at } }
            : null);
        if (
          marker?.id &&
          marker?.chat &&
          marker.task === task &&
          (!chat.current || chat.current === marker.chat)
        ) {
          void getFlightCheckout(marker.chat, marker.id)
            .then((view) => {
              if (
                generation !== epoch.current ||
                alreadyReceived !== received.current ||
                (chat.current && chat.current !== marker.chat)
              )
                return;
              chat.current = marker.chat;
              const anchor = marker.anchor?.id != null && Number.isFinite(Date.parse(marker.anchor.at))
                ? marker.anchor as ReplyAnchor
                : view.id && view.opened_at
                  ? { id: `flight-review:${view.id}`, at: view.opened_at } : undefined;
              receive(marker.chat, view, anchor);
            })
            .catch(() => {});
        }
      } catch {
        /* A damaged or expired marker has no authority to restore a review. */
      }
    }
    return () => {
      epoch.current++;
      window.removeEventListener("desk:session", clear);
      window.removeEventListener("desk:auth-required", clear);
    };
  }, [owner, visible, available, task, chat, receive, clear, saved]);
  const select = useCallback(
    async (source: { proposal_id?: string; job_id?: string }, anchor: ReplyAnchor) => {
      const generation = epoch.current;
      const alreadyReceived = received.current;
      const reply = await selectFlightSource(chat.current, task, source);
      if (generation !== epoch.current || alreadyReceived !== received.current) return false;
      chat.current = reply.conversation_id;
      receive(reply.conversation_id, reply.live_flight_checkout, anchor);
      return true;
    },
    [chat, task, receive],
  );
  const update = useCallback(
    (original: string, next: LiveCheckout) => {
      if (!original || original !== chat.current) return;
      setCurrent((prior) =>
        prior?.chat === original &&
        prior.task === task &&
        prior.view.id === next.id &&
        (next.version ?? 0) >= (prior.view.version ?? 0)
          ? { ...prior, view: next }
          : prior,
      );
    },
    [chat, task],
  );
  return { current, clear, select, receive, update, linkHistory };
}
