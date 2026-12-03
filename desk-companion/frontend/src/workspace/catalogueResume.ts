import { request } from "../api";
import type { ConversationTurn } from "./conversationTranscript";
import type { CatalogHandle } from "./RealShopResults";

const storageKey = "desk.public-shop-review";
interface Marker {
  token: string;
  chat: string;
  task: string | null;
  expires: number;
  turn: string | number;
}

export function forgetCatalogue() {
  try {
    sessionStorage.removeItem(storageKey);
  } catch {
    /* storage unavailable */
  }
}

export function rememberCatalogue(
  offer: CatalogHandle,
  chat: string,
  task: string | undefined,
  turn: string | number,
) {
  const expires = Math.min(
    Date.parse(offer.expires),
    Date.parse(offer.observed_at) + 9 * 60000,
  );
  if (!Number.isFinite(expires) || expires <= Date.now()) return;
  try {
    sessionStorage.setItem(
      storageKey,
      JSON.stringify({
        token: offer.token,
        chat,
        task: task ?? null,
        expires,
        turn,
      }),
    );
  } catch {
    /* The current page still has its result. */
  }
}

export async function restoreCatalogue(
  task: string | undefined,
  signal: AbortSignal,
) {
  let marker: Marker;
  try {
    marker = JSON.parse(sessionStorage.getItem(storageKey) ?? "null");
  } catch {
    return;
  }
  if (!marker || marker.task !== (task ?? null)) return;
  if (
    typeof marker.token !== "string" ||
    !/^[a-f0-9]{32}$/.test(marker.token) ||
    typeof marker.chat !== "string" ||
    !Number.isFinite(marker.expires) ||
    marker.expires <= Date.now() ||
    !["number", "string"].includes(typeof marker.turn)
  ) {
    forgetCatalogue();
    return;
  }
  try {
    const value = await request<CatalogHandle>(
      "/assistant/shopify-catalog/" +
        marker.token +
        "?conversation_id=" +
        encodeURIComponent(marker.chat),
      { signal },
    );
    if (
      signal.aborted ||
      value.token !== marker.token ||
      Date.parse(value.expires) <= Date.now()
    )
      return;
    const { token, query, observed_at, expires } = value;
    return {
      id: marker.turn,
      role: "assistant",
      body: "",
      at: observed_at,
      commerceChat: marker.chat,
      catalogHandle: { token, query, observed_at, expires },
    } satisfies ConversationTurn;
  } catch (e) {
    if (
      !signal.aborted &&
      [401, 403, 404, 409, 410].includes((e as { status?: number }).status ?? 0)
    )
      forgetCatalogue();
  }
}
