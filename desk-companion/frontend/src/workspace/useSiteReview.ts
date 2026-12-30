import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, request } from "../api";
import type { OwnerRecord } from "./buyerRecord";

export type Offer = {
  open_record?: string | null;
  card_only?: boolean;
  title: string;
  seller: string;
  currency: string;
  total_minor: number | null;
  site?: string;
  item_code?: string;
  units?: number;
  options?: { color?: string; size?: string };
  basis?: "index" | "web" | "link" | "catalog" | "sandbox";
  citation?: string;
  citation_host?: string;
  variants?: boolean;
  condition?: "new" | "used" | "open_box" | "refurbished";
  unit_minor?: number;
  listed_units?: number | null;
  extra_minor?: number;
  platform?: string;
  place?: string;
  market?: string;
  terms?: string[];
  url?: string;
};
export type SiteView = {
  trial_offer?: { currency: string; amount: number; task_id: string | null };
  owner_checkout?: OwnerRecord;
  id: string;
  version: number;
  demo: boolean;
  source: string;
  label: string;
  market?: string;
  market_test?: boolean;
  can_simulate?: boolean;
  native_test?: boolean;
  test_requested?: boolean;
  can_rehearse?: boolean;
  listing?: Offer;
  item_url?: string;
  kind: "product" | "stay";
  state:
    | "original"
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
  receipt?: {
    number: string;
    paid: boolean;
    phase?: "ordered" | "shipped" | "delivered" | "failed";
    total_minor?: number;
    held_minor?: number;
    captured_minor?: number;
    fee_minor?: number;
  };
};
export type Action =
  | "review"
  | "confirm"
  | "check"
  | "decline"
  | "refresh"
  | "test"
  | "handoff"
  | "trial";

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

  async function act(action: Action, number?: number, units?: number) {
    if (
      !view ||
      (!view.demo &&
        !(action === "test" && view.can_rehearse) &&
        !(
          action === "handoff" &&
          view.market &&
          !view.test_requested &&
          !view.native_test
        )) ||
      sending.current ||
      (action === "confirm" && !view.selected)
    )
      return;
    const n = ++seq.current;
    setBusy(action);
    sending.current = true;
    setIssue(undefined);
    const item =
      (action === "test" || action === "handoff") && number
        ? view.offers?.[number - 1]
        : action === "confirm" && view.market_test
          ? view.selected
          : undefined;
    try {
      if (
        action === "trial" &&
        view.trial_offer &&
        view.market_test &&
        view.selected
      ) {
        const quote = view.trial_offer;
        const picked = view.selected;
        const { record } = await request<{ record: OwnerRecord }>(
          path + "/trial/start",
          {
            method: "POST",
            body: JSON.stringify({
              conversation_id: chat,
              version: view.version,
              task_id: quote.task_id,
              item: [picked.site, picked.market, picked.item_code].join("/"),
              units: picked.units,
              total: quote.amount,
              currency: quote.currency,
              test_checkout: true,
            }),
          },
        );
        if (
          n === seq.current &&
          record.id === id &&
          record.version > view.version &&
          record.trial
        ) {
          setView({
            id,
            version: record.version,
            label: record.label,
            kind: "product",
            demo: false,
            source: "owner_checkout",
            state: "original",
            expires: view.expires,
            owner_checkout: record,
          });
        }
        return;
      }
      const next = await request<SiteView>(path, {
        method: "POST",
        body: JSON.stringify({
          conversation_id: chat,
          version: view.version,
          action,
          number,
          ...(item
            ? {
                item: [item.site, item.market, item.item_code].join("/"),
                units: units ?? item.units,
              }
            : {}),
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
        action === "trial" ||
        (e instanceof ApiError && [401, 403, 404, 409].includes(e.status))
      )
        setView(undefined);
    } finally {
      sending.current = false;
      setBusy(undefined);
    }
  }

  const reads = useRef(0);
  useEffect(() => {
    // Only read the original test reference. No automatic submission, even
    // after timeout, reconnect, a stale tab, or a lost creation response.
    if (
      busy ||
      issue ||
      !view?.market_test ||
      earlier ||
      !(
        view.state === "checking" ||
        (view.state === "confirmed" &&
          ["ordered", "shipped"].includes(view.receipt?.phase ?? ""))
      )
    )
      return;
    const wait = [3000, 5000, 8000, 12000, 20000][reads.current];
    if (!wait) return;
    const timer = window.setTimeout(() => {
      if (document.hidden || !navigator.onLine) return;
      reads.current += 1;
      void act("check");
    }, wait);
    return () => clearTimeout(timer);
  }, [busy, issue, view, earlier]);
  function updateBuyer(next: OwnerRecord) {
    setView((old) =>
      old?.id === next.id && old.version <= next.version
        ? { ...old, version: next.version, owner_checkout: next }
        : old,
    );
  }
  return { view, busy, issue, tooLate, retryAfter, refresh, act, updateBuyer };
}
