import { request, write } from "../api";

type PushStatus = { id: string | null; state: "active" | "expired" | "disabled" | "unknown" | "unavailable" };
const renewing = "desk.push-renewal";
const lockName = "desk-browser-push";

export function supportsBrowserPush() {
  return "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
}

export function browserPushStatus(subscription: PushSubscription): Promise<PushStatus> {
  return request<PushStatus>("/push/subscriptions/lookup", {
    method: "POST",
    body: JSON.stringify({ endpoint: subscription.endpoint }),
  });
}

export async function browserPushKey() {
  return (await request<{ public_key: string | null }>("/push")).public_key;
}

async function withPushLock<T>(action: () => Promise<T>): Promise<T> {
  return navigator.locks ? navigator.locks.request(lockName, action) : action();
}

async function savePush(
  worker: ServiceWorkerRegistration, key: string,
  subscription?: PushSubscription | null, expiredEndpoint?: string,
) {
  const bytes = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
  const existingKey = subscription?.options.applicationServerKey;
  if (subscription && (!existingKey || new Uint8Array(existingKey).join() !== bytes.join())) {
    await subscription.unsubscribe();
    subscription = null;
  }
  subscription ??= await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes });
  if (subscription.endpoint === expiredEndpoint) throw new Error("PUSH_ENDPOINT_EXPIRED");
  const values = subscription.toJSON();
  const saved = await write<{ id: string }>("/push/subscriptions", {
    endpoint: subscription.endpoint,
    p256dh: values.keys?.p256dh,
    auth: values.keys?.auth,
  });
  localStorage.removeItem(renewing);
  return saved.id;
}

export async function setBrowserPush(key: string, enabled: boolean) {
  return withPushLock(async () => {
    const worker = await navigator.serviceWorker.getRegistration();
    if (!worker?.active) return null;
    const subscription = await worker.pushManager.getSubscription();
    const status = subscription && await browserPushStatus(subscription);
    if (enabled) {
      if (status?.state === "expired") {
        await subscription?.unsubscribe();
        return savePush(worker, key, null, subscription?.endpoint);
      }
      return savePush(worker, key, subscription);
    }
    localStorage.removeItem(renewing);
    if (status?.id) {
      await write("/push/subscriptions/" + encodeURIComponent(status.id) + "/revocations", {});
    }
    await subscription?.unsubscribe();
    return null;
  });
}

export async function recoverBrowserPush(isCurrent: () => boolean) {
  if (!supportsBrowserPush() || Notification.permission !== "granted") return;
  await withPushLock(async () => {
    const worker = await navigator.serviceWorker.getRegistration();
    if (!worker?.active || !isCurrent()) return;
    let subscription = await worker.pushManager.getSubscription();
    const status = subscription && await browserPushStatus(subscription);
    if (status?.state === "active") {
      localStorage.removeItem(renewing);
      return;
    }
    // A stale endpoint is eligible only if the desk recorded its previous opt-in
    // and the push provider subsequently expired it. Never renew a user's opt-out.
    if (status?.state !== "expired" && localStorage.getItem(renewing) !== "yes") return;
    if (status?.state === "disabled" || !isCurrent()) return;
    const key = await browserPushKey();
    if (!key || !isCurrent() || Notification.permission !== "granted") return;
    const expiredEndpoint = status?.state === "expired" ? subscription?.endpoint : undefined;
    if (expiredEndpoint) {
      // A fresh subscription is needed. Saving the old endpoint alone would
      // leave it registered with the desk but rejected by the push service.
      localStorage.setItem(renewing, "yes");
      await subscription?.unsubscribe();
      subscription = null;
    }
    if (isCurrent()) await savePush(worker, key, subscription, expiredEndpoint);
  });
}
