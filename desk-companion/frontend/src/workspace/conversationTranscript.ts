import {
  needsOwnerReview,
  orderKey,
  orderStatus,
  type CommerceReview,
} from "./commercePresentation.ts";
import type { Translate } from "../types";
import type { InitiativeFinding } from "./InitiativeMessages";

export type ConversationTurn = {
  id: number | string;
  role: "user" | "assistant";
  body: string;
  at?: string;
  kind?: string;
  jobId?: string;
  historyId?: string;
  browserProposal?: string;
  siteReview?: { id: string; chat: string };
  hotelReview?: { id: string; chat: string };
  tripPlan?: import("./TripPlan").TravelPlan;
  personalPlan?: import("./personalPlan").PersonalPlan;
  scheduleOptions?: import("./personalPlan").ScheduleOptions;
  flightReview?: { id: string; chat: string };
  hotelQuote?: string;
  offerNotice?: string;
  catalogHandle?: import("./RealShopResults").CatalogHandle;
  turn_work?: import("./TurnWork").TurnWork;
  orderKey?: string;
  orderVersion?: number;
  catchUpRef?: string;
  deskVision?: boolean;
  commerceChat?: string;
  googleRefreshEpoch?: number;
  approvalTask?: string | null;
  approvalSummary?: string;
  dayFocus?: import("./DayFocus").Focus;
  choices?: import("./commercePresentation").FlightAlternatives;
  voiceSession?: string;
  voiceGroup?: number;
  files?: Array<{ id: string; name: string }>;
};

/** Rehydrate a card at its original message even if several replies followed it. */
export function withSavedTurns(saved: ConversationTurn[], current: ConversationTurn[]) {
  const key = (turn: ConversationTurn) => turn.historyId ?? turn.id;
  const positions = new Map(saved.map(turn => [key(turn), turn]));
  const blocks = new Map<string | number, ConversationTurn[]>();
  let pending: ConversationTurn[] = [];
  // A local-only turn (e.g. opening purchase history) belongs immediately
  // before its next saved neighbour. A restored card replaces only its own row.
  for (const turn of current) {
    const original = positions.get(key(turn));
    if (!original) {
      pending.push(turn);
      continue;
    }
    const replacement = turn.catalogHandle && !turn.body
      ? { ...original, catalogHandle: turn.catalogHandle, commerceChat: turn.commerceChat }
      : turn;
    blocks.set(key(turn), [...pending, replacement]);
    pending = [];
  }
  return [...saved.flatMap(turn => blocks.get(key(turn)) ?? [turn]), ...pending];
}

export type ReplyAnchor = Pick<
  ConversationTurn,
  "id" | "voiceSession" | "voiceGroup" | "historyId"
> & { at: string };

export function spokenReplyAnchor(session: string, group?: number): ReplyAnchor {
  const at = new Date().toISOString();
  return group !== undefined && Number.isSafeInteger(group) && group >= 0
    ? { id: `voice:${session}:${group}:assistant`, at, voiceSession: session, voiceGroup: group }
    : { id: `review:${crypto.randomUUID()}`, at };
}

/** Find or place the reply associated with a tool receipt. */
export function placeCardAtReply(
  turns: ConversationTurn[],
  anchor: ReplyAnchor | undefined,
  undatedReceiptId?: string,
) {
  if (!anchor && undatedReceiptId) {
    // Early clients stored only a login-scoped booking identifier. Keep an
    // issued ticket visible before later messages without inventing a time.
    const reply: ConversationTurn = { id: "receipt:" + undatedReceiptId, role: "assistant", body: "" };
    return { turns: [reply, ...turns], reply };
  }
  if (!anchor) return { turns, reply: undefined };
  const existing = turns.find((turn) => turn.role === "assistant" && (
    turn.id === anchor.id ||
    (anchor.historyId && (turn.id === anchor.historyId || turn.historyId === anchor.historyId))
  ));
  if (existing) return { turns, reply: existing };

  const question = anchor.voiceSession === undefined ? -1 : turns.findIndex((turn) =>
    turn.role === "user" && turn.voiceSession === anchor.voiceSession && turn.voiceGroup === anchor.voiceGroup
  );
  const at = question >= 0 ? turns[question].at ?? anchor.at : anchor.at;
  const timestamp = Date.parse(at);
  if (!Number.isFinite(timestamp)) return { turns, reply: undefined };
  const later = turns.findIndex((turn) => {
    const time = turn.at ? Date.parse(turn.at) : Number(turn.id);
    return time > timestamp;
  });
  const index = question >= 0 ? question + 1 : later < 0 ? turns.length : later;
  const reply: ConversationTurn = {
    ...anchor, at, role: "assistant", body: "",
  };
  return { turns: [...turns.slice(0, index), reply, ...turns.slice(index)], reply };
}

type TimelineItem = { turn: ConversationTurn } | { finding: InitiativeFinding };
export function conversationWithFindings(turns: ConversationTurn[], findings: InitiativeFinding[]): TimelineItem[] {
  const byTime = [...findings].sort((a, b) => (a.created_at || "").localeCompare(b.created_at || ""));
  const rows: TimelineItem[] = [];
  let next = 0;
  for (const turn of turns) {
    const at = turn.at ? Date.parse(turn.at) : typeof turn.id === "number" ? turn.id : 0;
    while (next < byTime.length && Date.parse(byTime[next].created_at || "") < at) {
      rows.push({finding: byTime[next++]});
    }
    rows.push({turn});
  }
  return rows.concat(byTime.slice(next).map(finding => ({finding})));
}

/** Streaming Live text updates a speaker turn; playback never owns its history. */
export function appendLiveTranscript(
  previous: ConversationTurn[],
  session: string,
  fragment: { role?: string; text?: string; caption_group?: number; caption_replace?: boolean },
): ConversationTurn[] {
  const group = fragment.caption_group;
  if (!Number.isSafeInteger(group) || group! < 0 || !fragment.text)
    return previous;
  const role = fragment.role === "user" ? "user" : "assistant";
  const peers = previous.filter((turn) => turn.voiceSession === session);
  if (
    peers.length &&
    group! < Math.min(...peers.map((turn) => turn.voiceGroup!))
  )
    return previous;
  const id = `voice:${session}:${group}:${role}`;
  const existing = previous.findIndex((turn) => turn.id === id);
  if (existing >= 0)
    return previous.map((turn, index) =>
      index === existing
        ? { ...turn, body: (fragment.caption_replace && role === "assistant" ? fragment.text! : turn.body + fragment.text).slice(0, 8000) }
        : turn,
    );
  const turn: ConversationTurn = {
    id,
    at: new Date().toISOString(),
    role,
    body: fragment.text.slice(0, 8000),
    voiceSession: session,
    voiceGroup: group,
  };
  const index = previous.findIndex(
    (item) =>
      item.voiceSession === session &&
      (item.voiceGroup! > group! ||
        (item.voiceGroup === group &&
          role === "user" &&
          item.role === "assistant")),
  );
  const next = [...previous];
  next.splice(index < 0 ? next.length : index, 0, turn);
  return next.slice(-40);
}

export function latestAssistantReply(turns: ConversationTurn[], current?: ConversationTurn[]): string {
  const latest = turns.at(-1);
  // Saving the current reply must not make the preview jump back to a
  // previous local-only turn. Never preview a restored private conversation.
  if (current && !current.some(turn => turn.id === latest?.id)) return "";
  return latest?.role === "assistant" ? latest.approvalSummary ?? latest.body : "";
}

export function asksApprovalStatus(text: string) {
  return /^(?:what needs my approval|(?:现在)?有什么需要我确认)\s*[？?。.!！]*$/i.test(text.trim());
}

/** Replace a just-shown pending result in place. Keep later user turns and never
 * repeat a transition received by both restoration and the foreground refresh. */
export function appendOrderUpdates(
  previous: ConversationTurn[],
  updates: CommerceReview[],
  chat: string,
  t: Translate,
): ConversationTurn[] {
  const next = [...previous];
  for (const row of updates) {
    const key = orderKey(row),
      id = `order/${key}/${row.version}`;
    if (next.some((turn) => turn.id === id)) continue;
    const turn: ConversationTurn = {
      id,
      role: "assistant",
      kind: "order_update",
      body: orderStatus(row, t),
      orderKey: key,
      orderVersion: row.version,
      commerceChat: chat,
    };
    if (next.at(-1)?.orderKey === key && next.at(-1)?.commerceChat === chat)
      next[next.length - 1] = turn;
    else next.push(turn);
  }
  return next.slice(-40);
}

/** A passive receipt can arrive while a person is about to accept a different
 * fare. Keep that review in place until the next deliberate conversation turn. */
export function focusedOrderTurn(
  turns: ConversationTurn[],
  rows: CommerceReview[],
) {
  const latest = turns.filter((turn) => turn.kind !== "quiet_catch_up").at(-1);
  if (latest?.kind !== "order_update") return latest;
  const pending = new Set(
    rows
      .filter(needsOwnerReview)
      .map(orderKey),
  );
  for (let i = turns.length - 1; i >= 0; i--) {
    const turn = turns[i];
    if (turn.kind === "quiet_catch_up") continue;
    if (turn.choices || (turn.orderKey && pending.has(turn.orderKey)))
      return turn;
    if (turn.kind !== "order_update") break;
  }
  return latest;
}

export function showOrderOnHome(row: CommerceReview, turn: ConversationTurn | undefined, allowPassive: boolean) {
  return (allowPassive && !row.quiet_update) ||
    (turn?.orderKey === orderKey(row) && turn.orderVersion === row.version);
}
