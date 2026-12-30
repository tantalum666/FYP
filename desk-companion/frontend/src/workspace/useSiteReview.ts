import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, request } from "../api";

export type Offer = {
  title: string;
  seller: string;
  currency: string;
  total_minor: number;
  unit_minor?: number;
  extra_minor?: number;
  platform?: string;
  place?: string;
  market?: string;
  terms?: string[];
  url?: string;
};
export type SiteView = {
  id: string;
  version: number;
  demo: boolean;
  source: string;
  label: string;
  kind: "product" | "stay";
  state:
    | "offers"
    | "handoff"
    | "review"
    | "checking"
    | "unverified"
    | "confirmed"
    | "expired"
    | "declined";
  query?: {
    product?: string;
    quantity: number;
    color?: string;
    size?: string;
    city?: string;
    hotel?: string;
    checkin?: string;
    checkout?: string;
    adults: number;
    rooms: number;
  };
  expires: string;
  selected?: Offer;
  offers?: Offer[];
  changed?: boolean;
  issue?: string;
  retry_seconds?: number;
  search_url?: string;
  focus?: number;
  unit_only?: boolean;
  comparison?: { zh: string; en: string };
  receipt?: { number: string; paid: boolean };
};
type Action = "review" | "confirm" | "check" | "decline" | "refresh";

export function useSiteReview(
  review: { id: string; chat: string },
  earlier: boolean,
) {
  const { id, chat } = review;
  const path = "/assistant/site-offers/" + id;
  const [view, setView] = useState<SiteView>();
  const [busy, setBusy] = useState<Action>();
  const [issue, setIssue] = useState<string>();
  const [tooLate, setTooLate] = useState(false);
  const [retryAfter, setRetryAfter] = useState("");
  const sending = useRef(false);
  const seq = useRef(0);
  const refresh = useCallback(async () => {
    if (sending.current) return;
    const n = ++seq.current;
    try {
      const next = await request<SiteView>(
        path + "?conversation_id=" + encodeURIComponent(chat),
      );
      if (n !== seq.current || next.id !== id) return;
      setView((current) =>
        current && current.version > next.version ? current : next,
      );
      setIssue(undefined);
    } catch (e) {
      if (n === seq.current) {
        setView(undefined);
        setIssue(e instanceof ApiError ? e.code : "offline");
      }
    }
  }, [path, id, chat]);
  useEffect(() => {
    const resume = () => {
      if (!document.hidden) void refresh();
    };
    document.addEventListener("visibilitychange", resume);
    window.addEventListener("online", resume);
    return () => {
      seq.current++;
      document.removeEventListener("visibilitychange", resume);
      window.removeEventListener("online", resume);
    };
  }, [refresh]);
  useEffect(() => {
    void refresh();
  }, [refresh, earlier]);
  useEffect(() => {
    const ms = Math.ceil((view?.retry_seconds || 0) * 1000);
    if (ms <= 0) {
      setRetryAfter("");
      return;
    }
    setRetryAfter(new Date(Date.now() + ms).toLocaleTimeString());
    // This only re-enables an explicit action. No polling and no auto-submit.
    const timer = window.setTimeout(
      () => setRetryAfter(""),
      Math.min(ms, 86_400_000),
    );
    return () => window.clearTimeout(timer);
  }, [view]);
  useEffect(() => {
    if (!view || !["offers", "handoff", "review"].includes(view.state)) return;
    const left = Date.parse(view.expires) - Date.now();
    if (!Number.isFinite(left) || left <= 0) {
      setTooLate(true);
      return;
    }
    const timer = window.setTimeout(() => setTooLate(true), left);
    return () => window.clearTimeout(timer);
  }, [view]);

  async function act(action: Action, number?: number) {
    if (
      !view ||
      !view.demo ||
      sending.current ||
      (action === "confirm" && !view.selected)
    )
      return;
    const n = ++seq.current;
    setBusy(action);
    sending.current = true;
    setIssue(undefined);
    try {
      const next = await request<SiteView>(path, {
        method: "POST",
        body: JSON.stringify({
          conversation_id: chat,
          version: view.version,
          action,
          number,
          ...(action === "confirm" && view.selected
            ? {
                total_minor: view.selected.total_minor,
                currency: view.selected.currency,
                confirm_demo: true,
              }
            : {}),
        }),
      });
      if (n === seq.current && next.id === id && next.version >= view.version)
        setView(next);
    } catch (e) {
      if (n !== seq.current) return;
      setIssue(e instanceof ApiError ? e.code : "offline");
      if (
        action === "confirm" ||
        (e instanceof ApiError && [401, 403, 404, 409].includes(e.status))
      )
        setView(undefined);
    } finally {
      sending.current = false;
      setBusy(undefined);
    }
  }

  return { view, busy, issue, tooLate, retryAfter, refresh, act };
}
