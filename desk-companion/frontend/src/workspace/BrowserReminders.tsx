import { useEffect, useState } from "react";
import { errorText } from "../api";
import type { Translate } from "../types";
import { browserPushKey, browserPushStatus, setBrowserPush, supportsBrowserPush } from "./browserPush";

export function BrowserReminders({ t }: { t: Translate }) {
  const [key, setKey] = useState<string | null>(null);
  const [id, setId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const supported = supportsBrowserPush();

  useEffect(() => {
    if (!supported) return;
    let current = true;
    async function read() {
      const publicKey = await browserPushKey();
      const worker = await navigator.serviceWorker.getRegistration();
      const subscription = await worker?.pushManager.getSubscription();
      const stored = publicKey && subscription && await browserPushStatus(subscription);
      if (current) {
        setKey(publicKey);
        setId(stored ? stored.id : null);
      }
    }
    void read().catch(e => { if (current) setError(e); });
    return () => { current = false; };
  }, [supported]);

  if (!supported || (!key && !error)) return null;
  async function toggle() {
    if (!key || busy) return;
    setBusy(true);
    setError(null);
    try {
      const enabled = !id;
      if (enabled && await Notification.requestPermission() !== "granted") {
        throw new Error(t(
          "Allow notifications for this site in your browser settings.",
          "请在浏览器的网站设置中允许通知。",
        ));
      }
      const next = await setBrowserPush(key, enabled);
      if (enabled && !next) {
        throw new Error(t(
          "Reopen Alice so this browser can receive notifications.",
          "请重新打开 Alice，完成本浏览器的提醒设置。",
        ));
      }
      setId(next);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <button type="button" className="secondary" disabled={busy || !key} onClick={() => void toggle()}>
        {id
          ? t("Turn off reminders when Alice is closed", "关闭页面后不提醒")
          : t("Notify me when Alice is closed", "关闭 Alice 页面后也提醒我")}
      </button>
      {!!error && <p role="alert">{error instanceof Error ? error.message : errorText(error, t)}</p>}
    </div>
  );
}
